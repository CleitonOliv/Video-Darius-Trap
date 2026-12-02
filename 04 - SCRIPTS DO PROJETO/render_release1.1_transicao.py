import cv2
import numpy as np
import math
import subprocess
from pathlib import Path

SOURCE = Path(r"C:\ComfyUI-CPU\00 - PROJETO DARIUS\06 - BRANCH - DARIUSTRAP\release1.1.mp4")
OUTPUT = Path(r"C:\ComfyUI-CPU\00 - PROJETO DARIUS\06 - BRANCH - DARIUSTRAP\release1.1_com_transicao.mp4")
LOG = OUTPUT.with_suffix(".ffmpeg.log")
FX_FIRST, FX_LAST = 343, 420
EXPECTED_FRAMES = 993
FPS_TEXT = "30000/1001"

def clamp(v, lo=0.0, hi=1.0):
    return max(lo, min(hi, v))

def smooth(a, b, x):
    t = clamp((x-a)/(b-a))
    return t*t*(3-2*t)

def shift_channel(ch, dx, dy=0):
    M = np.float32([[1, 0, dx], [0, 1, dy]])
    return cv2.warpAffine(ch, M, (ch.shape[1], ch.shape[0]), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)

def apply_glitch(frame, prev, n):
    rise = smooth(FX_FIRST, 360, n)
    fall = 1.0 - smooth(397, FX_LAST, n)
    pulses = max(
        0.92 * math.exp(-((n-360)/3.2)**2),
        0.62 * math.exp(-((n-384)/2.3)**2),
        0.78 * math.exp(-((n-389)/2.0)**2)
    )
    intensity = clamp((0.10 + 0.55*rise + pulses) * fall)
    if n == FX_LAST:
        intensity = 0.0

    b, g, r = cv2.split(frame)
    dx = int(round(2 + 10*intensity))
    dy = int(round(1 + 3*intensity))
    out = cv2.merge((shift_channel(b, -dx, dy), g, shift_channel(r, dx, 0)))

    if prev is not None and intensity > 0.02:
        ghost = 0.04 + 0.15*intensity
        out = cv2.addWeighted(out, 1.0-ghost, prev, ghost, 0)

    h, w = out.shape[:2]
    out = out.copy()
    rng = np.random.default_rng(n * 7919 + 23)
    bands = int(1 + round(5*intensity))
    for _ in range(bands):
        band_h = int(rng.integers(5, max(7, int(22 + 58*intensity))))
        y = int(rng.integers(0, max(1, h-band_h)))
        offset = int(rng.integers(-1, 2) * (5 + round(38*intensity)))
        out[y:y+band_h] = np.roll(out[y:y+band_h], offset, axis=1)

    if intensity > 0.28:
        for _ in range(1 + int(intensity > 0.72)):
            y = int(rng.integers(0, h-5))
            bh = int(rng.integers(3, 9))
            out[y:y+bh] = np.roll(out[y:y+bh], int(rng.choice([-1, 1]) * (12 + 34*intensity)), axis=1)

    if intensity > 0.55:
        jx = int(rng.integers(-2, 3))
        jy = int(rng.integers(-1, 2))
        M = np.float32([[1, 0, jx], [0, 1, jy]])
        out = cv2.warpAffine(out, M, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)

    if intensity > 0.65:
        out = np.clip(out.astype(np.float32)*(1.0 + 0.045*intensity), 0, 255).astype(np.uint8)
    return out

def main():
    if OUTPUT.exists():
        raise FileExistsError(f"Destino já existe; não vou sobrescrever: {OUTPUT}")
    cap = cv2.VideoCapture(str(SOURCE))
    if not cap.isOpened():
        raise RuntimeError(f"Não abriu a origem: {SOURCE}")
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    if total != EXPECTED_FRAMES:
        raise RuntimeError(f"Contagem inesperada: {total}; esperados {EXPECTED_FRAMES}")
    cmd = [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{width}x{height}",
        "-r", FPS_TEXT, "-i", "pipe:0",
        "-i", str(SOURCE),
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "libx264", "-preset", "medium", "-crf", "18",
        "-pix_fmt", "yuv420p", "-c:a", "copy",
        "-movflags", "+faststart", str(OUTPUT)
    ]
    with LOG.open("w", encoding="utf-8") as log:
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=log)
        prev = None
        count = 0
        try:
            while True:
                ok, frame = cap.read()
                if not ok:
                    break
                if FX_FIRST <= count <= FX_LAST:
                    frame = apply_glitch(frame, prev, count)
                proc.stdin.write(frame.tobytes())
                prev = frame.copy()
                count += 1
                if count % 100 == 0:
                    print(f"Frames processados: {count}/{total}", flush=True)
            proc.stdin.close()
            rc = proc.wait()
        except Exception:
            proc.kill()
            proc.wait()
            raise
        finally:
            cap.release()
        if count != EXPECTED_FRAMES:
            raise RuntimeError(f"Frames lidos: {count}; esperados {EXPECTED_FRAMES}")
        if rc != 0:
            raise RuntimeError(f"FFmpeg terminou com código {rc}; consulte {LOG}")
    print(f"RENDER CONCLUÍDO: {OUTPUT}", flush=True)
    print(f"Tamanho: {OUTPUT.stat().st_size} bytes; frames: {count}; efeito nos frames {FX_FIRST}-{FX_LAST}", flush=True)

if __name__ == "__main__":
    main()
