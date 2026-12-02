import hashlib
import json
import os
import subprocess
from pathlib import Path

PROJECT = Path(r"C:\ComfyUI-CPU\00 - PROJETO DARIUS")
BRANCH = PROJECT / "06 - BRANCH - DARIUSTRAP"
MASTER = BRANCH / "master.mp4"
FEATURE = BRANCH / "feature.mp4"
SOURCE = MASTER
RELEASE = BRANCH / "release.mp4"
TEMP = BRANCH / "release_zoom_pulse_render_tmp.mp4"
TEST = BRANCH / "release_zoom_pulse_test_tmp.mp4"
REVIEW_DIR = PROJECT / "02 - FRAMES E MASCARAS" / "REVIEW"
REVIEW = REVIEW_DIR / "release_sickomode_zoom_pulse_review.jpg"

FPS = "30000/1001"
FPS_FLOAT = 30000 / 1001
CYCLE = 9.2
EXPECTED_DURATION = 21.021
EXPECTED_FRAMES = 630

def run(args):
    return subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          text=True, encoding="utf-8", errors="replace")

def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest().upper()

def probe(path):
    p = run([
        "ffprobe", "-v", "error", "-count_frames",
        "-show_entries",
        "format=duration,size:stream=index,codec_type,codec_name,width,height,pix_fmt,color_range,avg_frame_rate,nb_read_frames,sample_rate,channels",
        "-of", "json", str(path)
    ])
    if p.returncode:
        raise RuntimeError("ffprobe falhou:\n" + p.stdout[-4000:])
    return json.loads(p.stdout)

if not SOURCE.is_file() or not RELEASE.is_file() or not MASTER.is_file() or not FEATURE.is_file():
    raise SystemExit("ERRO: release.mp4, master.mp4 ou feature.mp4 não encontrado.")
if not REVIEW_DIR.is_dir():
    raise SystemExit("ERRO: pasta REVIEW não encontrada.")
for p in (TEMP, TEST):
    if p.exists():
        p.unlink()

source_hash = sha256(SOURCE)
master_hash_before = sha256(MASTER)
feature_hash_before = sha256(FEATURE)
if source_hash != master_hash_before:
    raise SystemExit("ABORTADO: release.mp4 não é idêntica à master.mp4 no início. Nenhum arquivo foi alterado.")

src_info = probe(SOURCE)
src_video = next((s for s in src_info.get("streams", []) if s.get("codec_type") == "video"), {})
src_audio = next((s for s in src_info.get("streams", []) if s.get("codec_type") == "audio"), None)
if (src_video.get("width") != 1920 or src_video.get("height") != 1080
        or src_video.get("avg_frame_rate") != FPS
        or abs(float(src_info.get("format", {}).get("duration", 0)) - EXPECTED_DURATION) > 0.08):
    raise SystemExit("ABORTADO: propriedades inesperadas na release original: " + json.dumps(src_info))

# Curva temporal de referência (9,2 s): avanço, recuo rápido e novo avanço.
# O pico fica em 1,215x (21,5%); easing cossenoidal evita trancos.
keys = [
    (0.00, 1.000),
    (0.55, 1.035),
    (1.30, 1.115),
    (1.70, 1.175),
    (1.90, 1.175),
    (2.00, 1.150),
    (2.30, 1.045),
    (2.70, 1.090),
    (3.15, 1.215),
    (3.70, 1.055),
    (4.00, 1.105),
    (5.00, 1.215),
    (5.30, 1.190),
    (6.00, 1.040),
    (6.30, 1.095),
    (6.85, 1.215),
    (7.00, 1.185),
    (7.80, 1.065),
    (8.30, 1.105),
    (9.20, 1.000),
]
ct = f"mod(on/{FPS_FLOAT:.12f},{CYCLE:.6f})"
z = f"{keys[-1][1]:.6f}"
for (ta, za), (tb, zb) in reversed(list(zip(keys[:-1], keys[1:]))):
    u = f"(({ct}-{ta:.6f})/{(tb-ta):.6f})"
    if zb < za:
        ease = f"(1-pow(1-{u},3))"
    else:
        ease = f"(0.5-0.5*cos(PI*{u}))"
    segment = f"({za:.6f}+({zb-za:.6f})*{ease})"
    z = f"if(lt({ct},{tb:.6f}),{segment},{z})"

# zoompan faz o recorte dinâmico quadro a quadro; o ponto focal fica
# um pouco abaixo do centro para manter Darius e a pessoa no quadro.
pulse = "min(1,max(0,(zoom-1.0)/0.215))"
pan_x = f"(8.0*sin(2*PI*{ct}/1.35)*{pulse})"
pan_y = f"(4.0*cos(2*PI*{ct}/1.70)*{pulse})"
x = f"(iw*0.505-iw/zoom/2+{pan_x})"
y = f"(ih*0.525-ih/zoom/2+{pan_y})"
filter_graph = (
    "[0:v]split=2[base][pulsein];"
    f"[pulsein]zoompan=z='{z}':x='{x}':y='{y}':"
    f"d=1:s=1920x1080:fps={FPS},setsar=1[fx];"
    "[base][fx]overlay=enable='lt(t,13)':shortest=1,"
    "setsar=1,format=yuvj420p[vout]"
)

print("INÍCIO: Zoom Pulse inspirado no trecho SICKO MODE (01:18–01:28).")
print("Ciclo 9,2 s; escala máxima 121,5%; ponto focal em 50,5% x 52,5%.")
print("EFEITO ATIVO SOMENTE ENTRE 00:00 E 00:13; após 00:13, imagem original.")
print("Sem motion blur, sem mistura de frames e sem filtros de suavização.")
print("Pan discreto de até 8 px na horizontal e 4 px na vertical.")
print("Testando primeiro 2 segundos antes do render completo.")

test_cmd = [
    "ffmpeg", "-hide_banner", "-y", "-i", str(SOURCE), "-t", "2",
    "-an", "-filter_complex", filter_graph, "-map", "[vout]", "-frames:v", "60",
    "-c:v", "libx264", "-preset", "ultrafast", "-crf", "18",
    "-pix_fmt", "yuvj420p", str(TEST)
]
test = run(test_cmd)
if test.returncode != 0 or not TEST.is_file() or TEST.stat().st_size < 100_000:
    raise SystemExit("FALHA no teste do filtro; release original preservada:\n" + test.stdout[-5000:])
test_decode = run(["ffmpeg", "-v", "error", "-i", str(TEST), "-f", "null", "-"])
TEST.unlink(missing_ok=True)
if test_decode.returncode != 0:
    raise SystemExit("FALHA ao decodificar o teste; release original preservada:\n" + test_decode.stdout[-3000:])
print("TESTE DO FILTRO: aprovado.")

cmd = [
    "ffmpeg", "-hide_banner", "-y", "-i", str(SOURCE),
    "-map", "0:a:0?",
    "-map_metadata", "0", "-map_chapters", "0",
    "-filter_complex", filter_graph, "-map", "[vout]", 
    "-c:v", "libx264", "-preset", "slow", "-crf", "14",
    "-pix_fmt", "yuvj420p", "-color_range", "pc",
    "-profile:v", "high", "-r", FPS, "-fps_mode", "cfr",
    "-c:a", "copy", "-movflags", "+faststart",
    str(TEMP)
]
render = run(cmd)
print(render.stdout[-9000:])
if render.returncode != 0 or not TEMP.is_file() or TEMP.stat().st_size < 1_000_000:
    raise SystemExit("FALHA no render completo; release original preservada.")

out_info = probe(TEMP)
out_video = next((s for s in out_info.get("streams", []) if s.get("codec_type") == "video"), {})
out_audio = next((s for s in out_info.get("streams", []) if s.get("codec_type") == "audio"), None)
duration = float(out_info.get("format", {}).get("duration", 0))
frames = int(out_video.get("nb_read_frames", 0))
if (out_video.get("width") != 1920 or out_video.get("height") != 1080
        or out_video.get("avg_frame_rate") != FPS
        or frames != EXPECTED_FRAMES or abs(duration - EXPECTED_DURATION) > 0.08
        or out_video.get("color_range") != "pc"):
    raise SystemExit("VALIDAÇÃO DE VÍDEO FALHOU; release original preservada: " + json.dumps(out_info))
if src_audio is not None:
    if out_audio is None or out_audio.get("codec_name") != src_audio.get("codec_name"):
        raise SystemExit("VALIDAÇÃO DE ÁUDIO FALHOU; release original preservada: " + json.dumps(out_info))
elif out_audio is not None:
    raise SystemExit("ÁUDIO inesperado no render; release original preservada.")

decode = run(["ffmpeg", "-v", "error", "-i", str(TEMP), "-f", "null", "-"])
if decode.returncode != 0:
    raise SystemExit("FALHA na decodificação integral; release original preservada:\n" + decode.stdout[-3000:])

review_cmd = [
    "ffmpeg", "-hide_banner", "-y", "-i", str(TEMP),
    "-vf", "fps=1,scale=480:-2:flags=lanczos,tile=4x6:margin=10:padding=10",
    "-frames:v", "1", "-q:v", "2", str(REVIEW)
]
review = run(review_cmd)
if review.returncode != 0 or not REVIEW.is_file() or REVIEW.stat().st_size < 20_000:
    raise SystemExit("FALHA ao gerar review; release original preservada:\n" + review.stdout[-3000:])

if sha256(MASTER) != master_hash_before or sha256(FEATURE) != feature_hash_before:
    raise SystemExit("ABORTADO: master ou feature mudou durante o processo. Release original preservada.")

os.replace(TEMP, RELEASE)
print("SUCESSO: release.mp4 substituída diretamente após validação.")
print("INFO:", json.dumps(out_info, ensure_ascii=False))
print("SHA256 release nova:", sha256(RELEASE))
print("SHA256 master preservada:", sha256(MASTER))
print("SHA256 feature preservada:", sha256(FEATURE))
print("REVIEW:", REVIEW)
print("O arquivo master.mp4 e feature.mp4 permaneceram intactos.")
