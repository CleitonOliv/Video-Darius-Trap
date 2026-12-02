import cv2
import numpy as np
import subprocess
import shutil
import hashlib
import json
from pathlib import Path

ROOT = Path(r"C:\ComfyUI-CPU\00 - PROJETO DARIUS")
BRANCH = ROOT / "06 - BRANCH - DARIUSTRAP"
ANALYSIS = ROOT / "03 - TESTES E REVISOES" / "analise_transRef"
FRAMES_OUT = ROOT / "07 - MATERIAIS SELECIONADOS" / "03 - IMAGENS" / "bug e transição" / "frames_corrigidos_v2"
SRC = BRANCH / "release.mp4"
OUT = BRANCH / "release1.1_corrigido_v4.mp4"
LOG = ANALYSIS / "release1.1_corrigido.ffmpeg.log"

FPS = 30000 / 1001
FIRST = 343
LAST = 373
EXPECTED = 993

def smoothstep(x):
    x = float(np.clip(x, 0.0, 1.0))
    return x * x * (3.0 - 2.0 * x)

def envelope(n):
    # Efeito curto de 11.443s a 12.445s: entrada e saída suaves.
    rise = 0.88 + 0.12 * smoothstep((n - FIRST) / 3.0)
    fall = 1.0 - smoothstep((n - 364.0) / (LAST - 364.0))
    return float(np.clip(min(rise, fall), 0.0, 1.0))

def shift_channel(ch, dx):
    h, w = ch.shape
    mat = np.float32([[1, 0, dx], [0, 1, 0]])
    return cv2.warpAffine(ch, mat, (w, h), flags=cv2.INTER_LINEAR,
                          borderMode=cv2.BORDER_REFLECT)

def apply_effect(frame, n):
    strength = envelope(n)
    if strength <= 0.001:
        return frame

    h, w = frame.shape[:2]
    original = frame.copy()
    # Harmoniza o trecho com a paleta escura verde/azulada da abertura.
    lab = cv2.cvtColor(original, cv2.COLOR_BGR2LAB).astype(np.float32)
    lab[:, :, 0] *= (1.0 - 0.13 * strength)
    lab[:, :, 1] -= 1.7 * strength
    lab[:, :, 2] -= 1.8 * strength
    graded = cv2.cvtColor(np.clip(lab, 0, 255).astype(np.uint8), cv2.COLOR_LAB2BGR)
    original = cv2.addWeighted(original, 1.0 - 0.72 * strength, graded, 0.72 * strength, 0)
    b, g, r = cv2.split(original)

    # Aberração cromática progressiva, sem trocar ou misturar tomadas.
    dx = max(1, int(round(11.0 * strength)))
    out = cv2.merge((shift_channel(b, -dx), g, shift_channel(r, dx)))

    # Rasgos horizontais discretos, sempre recortados do MESMO frame.
    rng = np.random.default_rng(44000 + n)
    bands = 4 + int(round(3 * strength))
    for _ in range(bands):
        bh = int(rng.integers(5, max(7, int(24 + 38 * strength))))
        y = int(rng.integers(0, max(1, h - bh)))
        shift = int(rng.integers(-1, 2) * round(24 + 48 * strength))
        strip = original[y:y+bh].copy()
        if shift:
            strip = np.roll(strip, shift, axis=1)
        alpha = 0.48 + 0.30 * strength
        out[y:y+bh] = cv2.addWeighted(out[y:y+bh], 1.0-alpha, strip, alpha, 0)

    # Pequenos blocos deslocados; sem inserir frames de outra cena.
    if strength > 0.30:
        for _ in range(2 + int(strength > 0.78)):
            bh = int(rng.integers(10, 34))
            bw = int(rng.integers(120, 520))
            y = int(rng.integers(0, h - bh))
            x = int(rng.integers(0, w - bw))
            dx_block = int(rng.integers(-1, 2) * round(18 + 42 * strength))
            patch = original[y:y+bh, x:x+bw].copy()
            out[y:y+bh, x:x+bw] = np.roll(patch, dx_block, axis=1)

    # Micro-jitter somente no pico; amplitude baixa para não gerar flash.
    if 0.60 < strength:
        jx = int(rng.integers(-1, 2))
        if jx:
            mat = np.float32([[1, 0, jx], [0, 1, 0]])
            out = cv2.warpAffine(out, mat, (w, h), flags=cv2.INTER_LINEAR,
                                 borderMode=cv2.BORDER_REFLECT)
    return out

def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024*1024), b""):
            h.update(chunk)
    return h.hexdigest()

def main():
    if not SRC.is_file():
        raise FileNotFoundError(SRC)
    if OUT.exists():
        raise FileExistsError(f"Destino já existe; não será sobrescrito: {OUT}")

    cap = cv2.VideoCapture(str(SRC))
    if not cap.isOpened():
        raise RuntimeError(f"Não abriu: {SRC}")
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = cap.get(cv2.CAP_PROP_FPS)
    if total != EXPECTED:
        raise RuntimeError(f"Contagem inesperada: {total}; esperado {EXPECTED}")

    ffmpeg = shutil.which("ffmpeg")
    ffprobe = shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:
        raise RuntimeError("ffmpeg/ffprobe não encontrados no PATH")

    cmd = [
        ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{w}x{h}",
        "-r", "30000/1001", "-i", "pipe:0",
        "-i", str(SRC), "-map", "0:v:0", "-map", "1:a:0?",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
        "-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags", "+faststart",
        str(OUT)
    ]

    FRAMES_OUT.mkdir(parents=True, exist_ok=True)
    sample_frames = {343, 350, 357, 362, 367, 373}
    samples_written = []
    with LOG.open("w", encoding="utf-8") as log:
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=log)
        count = 0
        try:
            while True:
                ok, frame = cap.read()
                if not ok:
                    break
                if FIRST <= count <= LAST:
                    frame = apply_effect(frame, count)
                    if count in sample_frames:
                        sample = FRAMES_OUT / f"efeito_paleta_v4_frame_{count}.png"
                        cv2.imwrite(str(sample), frame)
                        samples_written.append(str(sample))
                proc.stdin.write(frame.tobytes())
                count += 1
            proc.stdin.close()
            rc = proc.wait()
        except Exception:
            proc.kill()
            proc.wait()
            raise
        finally:
            cap.release()

    if count != EXPECTED:
        raise RuntimeError(f"Frames lidos: {count}; esperados {EXPECTED}")
    if rc != 0:
        raise RuntimeError(f"FFmpeg retornou {rc}; consulte {LOG}")

    # Verificação de decodificação integral e áudio idêntico ao original.
    subprocess.run([ffmpeg, "-v", "error", "-i", str(OUT), "-f", "null", "-"],
                   check=True)
    def audio_hash(p):
        r = subprocess.run([ffmpeg, "-v", "error", "-i", str(p), "-map", "0:a:0",
                            "-f", "streamhash", "-hash", "sha256", "-"],
                           capture_output=True, text=True, check=True)
        return r.stdout.strip() or r.stderr.strip()

    meta = json.loads(subprocess.check_output([
        ffprobe, "-v", "error", "-show_entries",
        "format=duration,size:stream=codec_name,codec_type,width,height,r_frame_rate,nb_frames",
        "-of", "json", str(OUT)], text=True))
    print("SOURCE_SHA256:", sha256(SRC))
    print("OUTPUT_SHA256:", sha256(OUT))
    print("OUTPUT:", OUT)
    print("SIZE_BYTES:", OUT.stat().st_size)
    print("FRAMES:", count, "| EFFECT_FRAMES:", f"{FIRST}-{LAST}",
          "| EFFECT_TIME:", f"{FIRST/FPS:.3f}s-{(LAST+1)/FPS:.3f}s")
    print("AUDIO_IDENTICAL:", audio_hash(SRC) == audio_hash(OUT))
    print("FULL_DECODE: OK")
    print("METADATA:", json.dumps(meta, ensure_ascii=False))
    print("SAMPLES:", *samples_written, sep="\n")

if __name__ == "__main__":
    main()




