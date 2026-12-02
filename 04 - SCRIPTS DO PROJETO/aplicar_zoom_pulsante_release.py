import json
import os
import subprocess
from pathlib import Path

PROJECT = Path(r"C:\ComfyUI-CPU\00 - PROJETO DARIUS")
BRANCH = PROJECT / "06 - BRANCH - DARIUSTRAP"
SOURCE = BRANCH / "release.mp4"
TEMP = BRANCH / "release_zoom_clean_rendering.mp4"
MASTER = BRANCH / "master.mp4"

if not SOURCE.is_file() or not MASTER.is_file():
    raise SystemExit("ERRO: release.mp4 ou master.mp4 não encontrado.")
if TEMP.exists():
    TEMP.unlink()

FPS = 30000 / 1001
CYCLE = 9.2

# Zoom Pulse clean: sem motion blur, sem tmix, sem shake e sem filtros
# de suavização. Apenas escala animada com easing cossenoidal.
# Picos fortes e recuos rítmicos conforme a referência.
keys = [
    (0.00, 1.000),
    (0.55, 1.055),
    (1.30, 1.155),
    (1.70, 1.205),
    (2.00, 1.145),
    (2.30, 1.065),
    (2.70, 1.115),
    (3.15, 1.255),
    (3.70, 1.075),
    (4.00, 1.115),
    (5.00, 1.245),
    (5.30, 1.225),
    (6.00, 1.045),
    (6.30, 1.125),
    (6.85, 1.255),
    (7.00, 1.230),
    (7.80, 1.080),
    (8.30, 1.135),
    (9.20, 1.000),
]

t = f"mod(on/{FPS:.12f},{CYCLE:.6f})"
zexpr = f"{keys[-1][1]:.6f}"
for (ta, za), (tb, zb) in reversed(list(zip(keys[:-1], keys[1:]))):
    u = f"(({t}-{ta:.6f})/{(tb-ta):.6f})"
    eased = f"(0.5-0.5*cos(PI*{u}))"
    segment = f"({za:.6f}+({zb-za:.6f})*{eased})"
    zexpr = f"if(lt({t},{tb:.6f}),{segment},{zexpr})"

# Ponto de ancoragem fixo no centro. Nenhum deslocamento ou rotação:
# o movimento fica limpo e a imagem não ganha blur artificial.
xexpr = "(iw-iw/zoom)/2"
yexpr = "(ih-ih/zoom)/2"
vf = (
    f"zoompan=z='{zexpr}':x='{xexpr}':y='{yexpr}':"
    f"d=1:s=1920x1080:fps=30000/1001,"
    "setsar=1,format=yuvj420p"
)

cmd = [
    "ffmpeg", "-hide_banner", "-y", "-i", str(SOURCE),
    "-map", "0:v:0", "-map", "0:a:0?",
    "-vf", vf,
    "-c:v", "libx264", "-preset", "slow", "-crf", "14",
    "-pix_fmt", "yuvj420p", "-color_range", "pc",
    "-profile:v", "high",
    "-r", "30000/1001", "-fps_mode", "cfr",
    "-c:a", "copy", "-movflags", "+faststart",
    str(TEMP)
]

print("RENDER CLEAN: Zoom Pulse sem qualquer desfoque ou tremor.")
print("Escala máxima: 1.255x (25,5%); ancoragem central; easing cossenoidal.")
print("Preservando faixa de cor full-range e áudio original.")
run = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
print(run.stdout[-9000:])
if run.returncode != 0 or not TEMP.is_file() or TEMP.stat().st_size < 1_000_000:
    raise SystemExit(f"FALHA no render (código {run.returncode}); release atual preservada.")

probe = subprocess.run(
    ["ffprobe", "-v", "error", "-show_entries",
     "format=duration,size:stream=codec_type,codec_name,width,height,pix_fmt,color_range,avg_frame_rate,sample_rate,channels",
     "-of", "json", str(TEMP)],
    capture_output=True, text=True
)
if probe.returncode != 0:
    raise SystemExit("FALHA no ffprobe; release atual preservada.")
info = json.loads(probe.stdout)
streams = info.get("streams", [])
video = next((s for s in streams if s.get("codec_type") == "video"), {})
audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
duration = float(info.get("format", {}).get("duration", 0))
if (video.get("width") != 1920 or video.get("height") != 1080
        or abs(duration - 21.021) > 0.08
        or video.get("color_range") != "pc"
        or video.get("avg_frame_rate") != "30000/1001"):
    raise SystemExit(f"VALIDAÇÃO DE VÍDEO FALHOU: {info}; release atual preservada.")
if audio is None or audio.get("codec_name") != "pcm_s16be":
    raise SystemExit(f"VALIDAÇÃO DO ÁUDIO FALHOU: {info}; release atual preservada.")

decode = subprocess.run(
    ["ffmpeg", "-v", "error", "-i", str(TEMP), "-f", "null", "-"],
    capture_output=True, text=True
)
if decode.returncode != 0:
    raise SystemExit("FALHA na decodificação integral; release atual preservada: " + decode.stderr[-3000:])

# Sem backup: substitui diretamente apenas depois da validação integral.
os.replace(TEMP, SOURCE)
print("SUCESSO: release.mp4 atualizada com Zoom Pulse clean.")
print("VALIDAÇÃO:", json.dumps(info, ensure_ascii=False))
print("master.mp4 e feature.mp4 não foram modificadas.")
