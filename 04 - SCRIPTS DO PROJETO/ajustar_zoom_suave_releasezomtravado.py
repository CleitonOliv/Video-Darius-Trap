import hashlib, json, os, subprocess
from pathlib import Path

ROOT = Path(r"C:\ComfyUI-CPU\00 - PROJETO DARIUS")
BRANCH = ROOT / "06 - BRANCH - DARIUSTRAP"
TARGET = BRANCH / "releasezomtravado.mp4"
SOURCE = BRANCH / "master.mp4"
OUTDIR = ROOT / "05 - VIDEOS E RENDERS - TESTES" / "RENDERIZADOS"
OUTPUT = OUTDIR / "releasezomtravado_render.mp4"
TEMP = BRANCH / "releasezomtravado_render_tmp.mp4"
TEST = BRANCH / "releasezomtravado_test_tmp.mp4"
FPS_TEXT = "30000/1001"
FPS = 30000 / 1001
EXPECTED_FRAMES = 630
EXPECTED_DURATION = 21.021
START, END = 1.0, 13.0
PERIOD = 4.0

def run(args):
    return subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          text=True, encoding="utf-8", errors="replace")

def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for b in iter(lambda: f.read(1024 * 1024), b""):
            h.update(b)
    return h.hexdigest().upper()

def probe(path):
    p = run(["ffprobe", "-v", "error", "-count_frames", "-show_entries",
             "format=duration,size:stream=index,codec_type,codec_name,width,height,avg_frame_rate,nb_read_frames,sample_rate,channels",
             "-of", "json", str(path)])
    if p.returncode:
        raise RuntimeError(p.stdout[-4000:])
    return json.loads(p.stdout)

for p in (TARGET, SOURCE):
    if not p.is_file():
        raise SystemExit("ERRO: arquivo necessário ausente: " + str(p))
OUTDIR.mkdir(parents=True, exist_ok=True)
TEMP.unlink(missing_ok=True)
TEST.unlink(missing_ok=True)

target_hash_before = sha(TARGET)
source_hash_before = sha(SOURCE)
src = probe(SOURCE)
vsrc = next((s for s in src["streams"] if s.get("codec_type") == "video"), {})
asrc = next((s for s in src["streams"] if s.get("codec_type") == "audio"), None)
duration = float(src.get("format", {}).get("duration", 0))
if (vsrc.get("width") != 1920 or vsrc.get("height") != 1080
    or vsrc.get("avg_frame_rate") != FPS_TEXT
    or int(vsrc.get("nb_read_frames", 0)) != EXPECTED_FRAMES
    or abs(duration - EXPECTED_DURATION) > 0.08):
    raise SystemExit("ABORTADO: propriedades inesperadas na master: " + json.dumps(src))

# Uma senoide completa a cada 4 s: 3 ciclos exatos entre 00:01 e 00:13.
# Derivada zero nos extremos: aproximação/afastamento sem mudança brusca de direção.
elapsed = f"mod(max(0,on/{FPS:.12f}-{START:.6f}),{PERIOD:.6f})"
zoom = f"(1.1075-0.1075*cos(2*PI*{elapsed}/{PERIOD:.6f}))"
pulse = f"(({zoom}-1.0)/0.215)"
pan_x = f"(8.0*sin(2*PI*{elapsed}/{PERIOD:.6f}))"
pan_y = f"(4.0*cos(2*PI*{elapsed}/{PERIOD:.6f}))"
x = f"(iw*0.505-iw/zoom/2+{pan_x})"
y = f"(ih*0.525-ih/zoom/2+{pan_y})"

graph = (
    "[0:v]split=2[base][pulsein];"
    f"[pulsein]zoompan=z='{zoom}':x='{x}':y='{y}':d=1:s=1920x1080:fps={FPS_TEXT},setsar=1[fx];"
    f"[base][fx]overlay=enable='gte(t,{START})*lt(t,{END})':shortest=1,"
    "setsar=1,format=yuvj420p[vout]"
)

print("ALVO DE REFERÊNCIA:", TARGET)
print("FONTE DE RENDER:", SOURCE)
print("Curva senoidal contínua: 3 ciclos / período 4,0 s / pico 1,215x.")
print("Efeito de 00:01 até antes de 00:13; 00:13 em diante sem zoom.")
print("Destino:", OUTPUT)
print("Nenhum backup será criado; o arquivo-alvo de teste será preservado.")

print("Executando teste de 2 segundos...")
tr = run(["ffmpeg", "-hide_banner", "-y", "-i", str(SOURCE), "-t", "2", "-an",
          "-filter_complex", graph, "-map", "[vout]", "-frames:v", "60",
          "-c:v", "libx264", "-preset", "ultrafast", "-crf", "18",
          "-pix_fmt", "yuvj420p", str(TEST)])
if tr.returncode or not TEST.is_file() or TEST.stat().st_size < 100000:
    TEST.unlink(missing_ok=True)
    raise SystemExit("TESTE FALHOU; nenhum arquivo final foi criado:\n" + tr.stdout[-4000:])
dec = run(["ffmpeg", "-v", "error", "-i", str(TEST), "-f", "null", "-"])
TEST.unlink(missing_ok=True)
if dec.returncode:
    raise SystemExit("DECODIFICAÇÃO DO TESTE FALHOU:\n" + dec.stdout[-3000:])
print("Teste aprovado. Renderizando vídeo completo...")

cmd = ["ffmpeg", "-hide_banner", "-y", "-i", str(SOURCE),
       "-map", "0:a:0?", "-map_metadata", "0", "-map_chapters", "0",
       "-filter_complex", graph, "-map", "[vout]",
       "-c:v", "libx264", "-preset", "slow", "-crf", "14",
       "-pix_fmt", "yuvj420p", "-color_range", "pc", "-profile:v", "high",
       "-r", FPS_TEXT, "-fps_mode", "cfr", "-c:a", "copy",
       "-movflags", "+faststart", str(TEMP)]
render = run(cmd)
print(render.stdout[-6000:])
if render.returncode or not TEMP.is_file() or TEMP.stat().st_size < 1000000:
    TEMP.unlink(missing_ok=True)
    raise SystemExit("RENDER FALHOU; arquivo-alvo e saída anterior preservados.")

out = probe(TEMP)
vout = next((s for s in out["streams"] if s.get("codec_type") == "video"), {})
aout = next((s for s in out["streams"] if s.get("codec_type") == "audio"), None)
if (vout.get("width") != 1920 or vout.get("height") != 1080
    or vout.get("avg_frame_rate") != FPS_TEXT
    or int(vout.get("nb_read_frames", 0)) != EXPECTED_FRAMES
    or abs(float(out["format"]["duration"]) - EXPECTED_DURATION) > 0.08
    or (asrc is not None and (aout is None or aout.get("codec_name") != asrc.get("codec_name")))
    or (asrc is None and aout is not None)):
    TEMP.unlink(missing_ok=True)
    raise SystemExit("VALIDAÇÃO DE PROPRIEDADES FALHOU: " + json.dumps(out))

dec = run(["ffmpeg", "-v", "error", "-i", str(TEMP), "-f", "null", "-"])
if dec.returncode:
    TEMP.unlink(missing_ok=True)
    raise SystemExit("DECODIFICAÇÃO INTEGRAL FALHOU:\n" + dec.stdout[-3000:])
if sha(TARGET) != target_hash_before or sha(SOURCE) != source_hash_before:
    TEMP.unlink(missing_ok=True)
    raise SystemExit("ABORTADO: arquivo de teste ou master mudou durante o render.")

# Atualiza o render padronizado após validar integralmente o novo arquivo.
# Substitui apenas a versão anterior do render; não cria backup.
os.replace(TEMP, OUTPUT)
print("SUCESSO: render final salvo.")
print("INFO:", json.dumps(out, ensure_ascii=False))
print("SHA256 OUTPUT:", sha(OUTPUT))
print("SHA256 TESTE PRESERVADO:", sha(TARGET))
print("SHA256 MASTER PRESERVADA:", sha(SOURCE))
print("release.mp4 e feature.mp4 não foram alterados.")
