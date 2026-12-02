
import cv2, numpy as np, subprocess, shutil, json, hashlib
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(r"C:\ComfyUI-CPU\00 - PROJETO DARIUS")
BRANCH = ROOT / "06 - BRANCH - DARIUSTRAP"
ANALYSIS = ROOT / "03 - TESTES E REVISOES" / "analise_transRef" / "feature_glitch_zoom_v1"
SRC = BRANCH / "feature.mp4"
OUT = BRANCH / "feature_glitch_zoom_v1.mp4"
LOG = ANALYSIS / "render_feature.log"
FIRST, PEAK, LAST = 343, 359, 373
EXPECTED = 630
FPS = 30000 / 1001

def smooth(x):
    x = float(np.clip(x, 0, 1))
    return x*x*(3-2*x)

def envelope(n):
    if n < FIRST or n > LAST:
        return 0.0
    if n <= PEAK:
        return 0.34 + 0.66*smooth((n-FIRST)/(PEAK-FIRST))
    return smooth((LAST-n)/(LAST-PEAK))

def warp_channel(ch, dx):
    h,w = ch.shape
    M = np.float32([[1,0,dx],[0,1,0]])
    return cv2.warpAffine(ch, M, (w,h), flags=cv2.INTER_LINEAR,
                          borderMode=cv2.BORDER_REFLECT)

def apply(frame, n):
    s = envelope(n)
    if s <= 0:
        return frame
    h,w = frame.shape[:2]
    # Zoom progressivo no centro: chega a +6% no pico e retorna suavemente.
    zoom = 1.0 + 0.06*s
    if zoom > 1.0001:
        nw, nh = int(w/zoom), int(h/zoom)
        x0, y0 = (w-nw)//2, (h-nh)//2
        frame = cv2.resize(frame[y0:y0+nh, x0:x0+nw], (w,h), interpolation=cv2.INTER_LANCZOS4)
    base = frame.copy()
    rng = np.random.default_rng(913000+n)
    b,g,r = cv2.split(base)
    split = int(round(7 + 15*s))
    out = cv2.merge((warp_channel(b,-split), g, warp_channel(r,split)))

    # Faixas largas deslocadas, usando pixels do próprio instante.
    count = 7 + int(round(13*s))
    for j in range(count):
        bh = int(rng.integers(8, max(12,int(18+54*s))))
        y = int(rng.integers(0,h-bh))
        dx = int(rng.choice([-1,1]) * rng.integers(35,max(40,int(90+190*s))))
        strip = np.roll(base[y:y+bh].copy(),dx,axis=1)
        out[y:y+bh] = cv2.addWeighted(out[y:y+bh],0.22,strip,0.78,0)

    # Fragmentos maiores e claramente deslocados.
    blocks = 5 + int(round(10*s))
    for j in range(blocks):
        bh = int(rng.integers(14,max(18,int(28+76*s))))
        bw = int(rng.integers(90,max(110,int(180+440*s))))
        y = int(rng.integers(0,h-bh))
        x = int(rng.integers(0,w-bw))
        dx = int(rng.choice([-1,1])*rng.integers(25,max(30,int(70+160*s))))
        dy = int(rng.choice([-1,0,1])*int(5+24*s))
        sx = int(np.clip(x+dx,0,w-bw))
        sy = int(np.clip(y+dy,0,h-bh))
        patch = base[sy:sy+bh,sx:sx+bw].copy()
        out[y:y+bh,x:x+bw] = cv2.addWeighted(out[y:y+bh,x:x+bw],0.12,patch,0.88,0)

    # Pixelização localizada semelhante a blocos de corrupção digital.
    if s > 0.30:
        for j in range(4+int(10*s)):
            bh = int(rng.integers(24,max(28,int(50+90*s))))
            bw = int(rng.integers(55,max(65,int(100+220*s))))
            y = int(rng.integers(0,h-bh))
            x = int(rng.integers(0,w-bw))
            roi = base[y:y+bh,x:x+bw]
            small = cv2.resize(roi,(max(4,bw//12),max(3,bh//8)),interpolation=cv2.INTER_AREA)
            pix = cv2.resize(small,(bw,bh),interpolation=cv2.INTER_NEAREST)
            out[y:y+bh,x:x+bw] = cv2.addWeighted(out[y:y+bh,x:x+bw],0.30,pix,0.70,0)

    # Riscos e pequenos recortes deslocados do mesmo frame.
    for j in range(10+int(18*s)):
        y = int(rng.integers(0,h-3))
        x = int(rng.integers(0,w-60))
        width = int(rng.integers(25,max(30,int(70+190*s))))
        if rng.random() < 0.55:
            out[y:y+3,x:x+width] = base[y:y+3,x:x+width]
        else:
            yy = int(np.clip(y+rng.integers(-10,11),0,h-3))
            out[y:y+3,x:x+width] = np.roll(base[yy:yy+3,x:x+width],int(rng.integers(-30,31)),axis=1)

    if s > 0.72:
        dx = int(rng.choice([-3,-2,2,3]))
        M = np.float32([[1,0,dx],[0,1,0]])
        out = cv2.warpAffine(out,M,(w,h),flags=cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT)
    return out

def sha(path):
    h=hashlib.sha256()
    with open(path,"rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):
            h.update(chunk)
    return h.hexdigest()

def audio_hash(path, ffmpeg):
    p=subprocess.run([ffmpeg,"-v","error","-i",str(path),"-map","0:a:0",
                      "-f","streamhash","-hash","sha256","-"],
                     capture_output=True,text=True,check=True)
    return (p.stdout+p.stderr).strip()

def main():
    if not SRC.is_file(): raise FileNotFoundError(SRC)
    if OUT.exists(): raise FileExistsError(f"Não vou sobrescrever: {OUT}")
    ANALYSIS.mkdir(parents=True,exist_ok=True)
    ffmpeg=shutil.which("ffmpeg"); ffprobe=shutil.which("ffprobe")
    if not ffmpeg or not ffprobe: raise RuntimeError("ffmpeg/ffprobe ausentes no PATH")
    cap=cv2.VideoCapture(str(SRC))
    if not cap.isOpened(): raise RuntimeError(f"Não abriu {SRC}")
    w=int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)); h=int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    total=int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    fps=cap.get(cv2.CAP_PROP_FPS)
    if total != EXPECTED: raise RuntimeError(f"Vídeo tem {total} frames; esperado {EXPECTED}")
    cmd=[ffmpeg,"-y","-hide_banner","-loglevel","error",
         "-f","rawvideo","-pix_fmt","bgr24","-s",f"{w}x{h}",
         "-r","30000/1001","-i","pipe:0","-i",str(SRC),
         "-map","0:v:0","-map","1:a:0?","-c:v","libx264",
         "-preset","veryfast","-crf","18","-pix_fmt","yuv420p",
         "-c:a","aac","-b:a","320k","-map_metadata","1","-movflags","+faststart",str(OUT)]
    samples=[]
    sample_ids=[343,347,351,355,359,363,367,371,373]
    with open(LOG,"w",encoding="utf-8") as log:
        proc=subprocess.Popen(cmd,stdin=subprocess.PIPE,stderr=log)
        n=0
        try:
            while True:
                ok,fr=cap.read()
                if not ok: break
                if FIRST <= n <= LAST:
                    fr=apply(fr,n)
                    if n in sample_ids:
                        fp=ANALYSIS/f"feature_frame_{n:04d}.png"
                        cv2.imwrite(str(fp),fr); samples.append(fp)
                proc.stdin.write(fr.tobytes())
                n+=1
            proc.stdin.close()
            rc=proc.wait()
        except Exception:
            proc.kill(); proc.wait(); raise
        finally:
            cap.release()
    if n != EXPECTED: raise RuntimeError(f"Leu {n} frames; esperado {EXPECTED}")
    if rc != 0: raise RuntimeError(f"FFmpeg falhou ({rc}); consulte {LOG}")
    subprocess.run([ffmpeg,"-v","error","-i",str(OUT),"-f","null","-"],check=True)
    # O áudio PCM original é convertido para AAC para compatibilidade MP4.
    audio_probe=json.loads(subprocess.check_output([ffprobe,"-v","error","-select_streams","a:0","-show_entries","stream=codec_name","-of","json",str(OUT)],text=True))
    if not audio_probe.get("streams"): raise RuntimeError("Áudio ausente no resultado")
    meta=json.loads(subprocess.check_output([ffprobe,"-v","error","-show_entries",
        "format=duration,size:stream=codec_name,codec_type,width,height,r_frame_rate,nb_frames",
        "-of","json",str(OUT)],text=True))
    # Folha de contato para revisão rápida.
    thumbs=[]
    for fp in samples:
        im=Image.open(fp).convert("RGB"); im.thumbnail((480,270))
        thumbs.append((fp.name,im.copy()))
    sheet=Image.new("RGB",(960, (len(thumbs)+1)//2*300),(12,12,12))
    draw=ImageDraw.Draw(sheet)
    for i,(name,im) in enumerate(thumbs):
        x=(i%2)*480; y=(i//2)*300
        sheet.paste(im,(x,y+24)); draw.text((x+8,y+5),name,fill="white")
    contact=ANALYSIS/"contato_feature_glitch_zoom_v1.jpg"
    sheet.save(contact,quality=92)
    print("SOURCE:",SRC)
    print("SOURCE_SHA256:",sha(SRC))
    print("OUTPUT:",OUT)
    print("OUTPUT_SHA256:",sha(OUT))
    print("SIZE_BYTES:",OUT.stat().st_size)
    print("EFFECT_RANGE:",FIRST,"-",LAST,"frames |",f"{FIRST/FPS:.3f}s","-",f"{(LAST+1)/FPS:.3f}s")
    print("AUDIO_PRESERVED_AS:",audio_probe["streams"][0]["codec_name"])
    print("FULL_DECODE: OK")
    print("METADATA:",json.dumps(meta,ensure_ascii=False))
    print("CONTACT:",contact)
    print("LOG:",LOG)

if __name__=="__main__": main()
