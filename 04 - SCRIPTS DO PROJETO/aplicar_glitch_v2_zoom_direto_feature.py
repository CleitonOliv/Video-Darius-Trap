import cv2, numpy as np, subprocess, shutil, json, os
from pathlib import Path

ROOT = Path(r"C:\ComfyUI-CPU\00 - PROJETO DARIUS")
BRANCH = ROOT / "06 - BRANCH - DARIUSTRAP"
SRC = BRANCH / "feature.mp4"
TMP = BRANCH / "feature.__render_tmp__.mp4"
LOG = BRANCH / "feature_glitch_apply.log"
FPS = 30000 / 1001
FIRST, PEAK, LAST = 343, 359, 373
EXPECTED = 630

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

    # Zoom pulsante sincronizado ao pico do glitch (+6%).
    zoom = 1.0 + 0.06*s
    nw, nh = max(2,int(w/zoom)), max(2,int(h/zoom))
    x0, y0 = (w-nw)//2, (h-nh)//2
    frame = cv2.resize(frame[y0:y0+nh, x0:x0+nw], (w,h),
                       interpolation=cv2.INTER_LANCZOS4)
    base = frame.copy()
    rng = np.random.default_rng(913000+n)

    # Separação RGB forte, igual à versão 2.
    b,g,r = cv2.split(base)
    split = int(round(7 + 15*s))
    out = cv2.merge((warp_channel(b,-split), g, warp_channel(r,split)))

    # Faixas largas deslocadas do próprio frame.
    count = 7 + int(round(13*s))
    for _ in range(count):
        bh = int(rng.integers(8, max(12,int(18+54*s))))
        y = int(rng.integers(0,h-bh))
        dx = int(rng.choice([-1,1]) * rng.integers(35,max(40,int(90+190*s))))
        strip = np.roll(base[y:y+bh].copy(),dx,axis=1)
        out[y:y+bh] = cv2.addWeighted(out[y:y+bh],0.22,strip,0.78,0)

    # Fragmentos retangulares grandes e deslocados.
    blocks = 5 + int(round(10*s))
    for _ in range(blocks):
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

    # Pixelização localizada.
    if s > 0.30:
        for _ in range(4+int(10*s)):
            bh = int(rng.integers(24,max(28,int(50+90*s))))
            bw = int(rng.integers(55,max(65,int(100+220*s))))
            y = int(rng.integers(0,h-bh))
            x = int(rng.integers(0,w-bw))
            roi = base[y:y+bh,x:x+bw]
            small = cv2.resize(roi,(max(4,bw//12),max(3,bh//8)),interpolation=cv2.INTER_AREA)
            pix = cv2.resize(small,(bw,bh),interpolation=cv2.INTER_NEAREST)
            out[y:y+bh,x:x+bw] = cv2.addWeighted(out[y:y+bh,x:x+bw],0.30,pix,0.70,0)

    # Linhas de corrupção digital e recortes do mesmo instante.
    for _ in range(10+int(18*s)):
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
        out = cv2.warpAffine(out,M,(w,h),flags=cv2.INTER_LINEAR,
                             borderMode=cv2.BORDER_REFLECT)
    return out

def main():
    if not SRC.is_file():
        raise FileNotFoundError(SRC)
    if TMP.exists():
        TMP.unlink()
    ffmpeg, ffprobe = shutil.which("ffmpeg"), shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:
        raise RuntimeError("ffmpeg/ffprobe não encontrados no PATH")
    cap = cv2.VideoCapture(str(SRC))
    if not cap.isOpened():
        raise RuntimeError(f"Não abriu {SRC}")
    w,h = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    if total != EXPECTED:
        cap.release()
        raise RuntimeError(f"feature tem {total} frames; esperado {EXPECTED}; cancelado sem alterar o original")
    cmd = [ffmpeg,"-y","-hide_banner","-loglevel","error",
           "-f","rawvideo","-pix_fmt","bgr24","-s",f"{w}x{h}",
           "-r","30000/1001","-i","pipe:0","-i",str(SRC),
           "-map","0:v:0","-map","1:a:0?","-c:v","libx264",
           "-preset","veryfast","-crf","18","-pix_fmt","yuv420p",
           "-c:a","aac","-b:a","320k","-map_metadata","1","-movflags","+faststart",
           str(TMP)]
    count = 0
    with LOG.open("w",encoding="utf-8") as log:
        proc = subprocess.Popen(cmd,stdin=subprocess.PIPE,stderr=log)
        try:
            while True:
                ok,fr = cap.read()
                if not ok:
                    break
                if FIRST <= count <= LAST:
                    fr = apply(fr,count)
                proc.stdin.write(fr.tobytes())
                count += 1
            proc.stdin.close()
            rc = proc.wait()
        except Exception:
            proc.kill()
            proc.wait()
            raise
        finally:
            cap.release()
    if count != EXPECTED or rc != 0:
        raise RuntimeError(f"Render falhou: frames={count}, ffmpeg={rc}; original mantido; log={LOG}")
    subprocess.run([ffmpeg,"-v","error","-i",str(TMP),"-f","null","-"],check=True)
    meta = json.loads(subprocess.check_output([ffprobe,"-v","error","-show_entries",
        "format=duration,size:stream=codec_name,codec_type,width,height,r_frame_rate,nb_frames",
        "-of","json",str(TMP)],text=True))
    v = next((s for s in meta["streams"] if s["codec_type"]=="video"),{})
    if int(v.get("nb_frames",0)) != EXPECTED or int(v.get("width",0)) != w or int(v.get("height",0)) != h:
        raise RuntimeError("Validação de vídeo falhou; original mantido")
    if not any(s["codec_type"]=="audio" for s in meta["streams"]):
        raise RuntimeError("Áudio ausente; original mantido")
    os.replace(TMP,SRC)
    print("SUBSTITUIDO DIRETAMENTE:",SRC)
    print("FRAMES:",count,"| RESOLUCAO:",f"{w}x{h}","| FPS: 29.97")
    print("EFEITO:",f"{FIRST/FPS:.3f}s a {(LAST+1)/FPS:.3f}s",
          "| ZOOM MAXIMO: 6% | GLITCH: intensidade da release1.1_glitch_ref_v2")
    print("AUDIO: presente (AAC 320 kb/s)")
    print("FULL_DECODE: OK")
    print("METADATA:",json.dumps(meta,ensure_ascii=False))
    print("LOG:",LOG)

if __name__ == "__main__":
    main()
