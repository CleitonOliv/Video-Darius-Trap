import cv2, numpy as np, subprocess, shutil, json, os
from pathlib import Path

ROOT=Path(r"C:\ComfyUI-CPU\00 - PROJETO DARIUS")
BR=ROOT/"06 - BRANCH - DARIUSTRAP"
SRC=BR/"master.MP4"
OUT=BR/"release1.1_ceu_preview.mp4"
TMP=BR/"release1.1_ceu_preview_tmp.mp4"
LOG=BR/"release1.1_ceu_preview.log"
FPS=30000/1001
START=round(11.0*FPS); END=round(12.48*FPS); PEAK=round(((11+12.48)/2)*FPS)
GLITCH={round(t*FPS) for t in (11.18,11.22,11.72,11.76,12.18,12.22)}
def smooth(x):
    x=float(np.clip(x,0,1)); return x*x*(3-2*x)
def zoom_strength(n):
    if n<START or n>END: return 0.0
    if n<=PEAK: return smooth((n-START)/max(1,PEAK-START))
    return smooth((END-n)/max(1,END-PEAK))
def base_fx(frame,n):
    s=zoom_strength(n)
    if s>0:
        h,w=frame.shape[:2]; z=1+0.06*s; nw,nh=int(w/z),int(h/z)
        x0,y0=(w-nw)//2,(h-nh)//2
        frame=cv2.resize(frame[y0:y0+nh,x0:x0+nw],(w,h),interpolation=cv2.INTER_LANCZOS4)
    if n in GLITCH:
        h,w=frame.shape[:2]; b,g,r=cv2.split(frame); shift=4 if n%2==0 else 6
        b=cv2.warpAffine(b,np.float32([[1,0,-shift],[0,1,0]]),(w,h),borderMode=cv2.BORDER_REFLECT)
        r=cv2.warpAffine(r,np.float32([[1,0,shift],[0,1,0]]),(w,h),borderMode=cv2.BORDER_REFLECT)
        out=cv2.merge((b,g,r)); rng=np.random.default_rng(7000+n)
        for _ in range(2):
            y=int(rng.integers(0,h-3)); bh=int(rng.integers(2,5))
            x=int(rng.integers(0,w-180)); width=int(rng.integers(100,300))
            dx=int(rng.choice([-1,1])*rng.integers(12,35))
            out[y:y+bh,x:x+width]=np.roll(frame[y:y+bh,x:x+width],dx,axis=1)
        frame=out
    return frame
h,w=1080,1920
Y,X=np.mgrid[0:h,0:w]
# Areas of actual visible sky: upper left and upper right, keeping the subject's head clear.
left=((X<280)&(Y<240))
right=((X>1450)&(Y<210))
region=(left|right).astype(np.uint8)*255
# Feather only the mask boundary; keep the color confined to the sky regions.
region=cv2.GaussianBlur(region,(0,0),sigmaX=60,sigmaY=60)
def purple_sky(frame):
    hsv=cv2.cvtColor(frame,cv2.COLOR_BGR2HSV)
    H,S,V=cv2.split(hsv)
    # Exclude green foliage; tint the dark sky continuously rather than producing speckled color.
    foliage=((H>=25)&(H<=110)&(S>55)).astype(np.uint8)
    mask=(region.astype(np.float32)/255.0)*(1.0-foliage.astype(np.float32))
    # Deep violet night-sky grade, preserving the original light variation.
    purple=np.zeros_like(frame)
    purple[:,:,0]=np.clip(70 + V*0.10,0,105)
    purple[:,:,1]=np.clip(12 + V*0.04,0,35)
    purple[:,:,2]=np.clip(78 + V*0.12,0,120)
    a=(mask*0.42)[:,:,None]
    return np.clip(frame.astype(np.float32)*(1-a)+purple.astype(np.float32)*a,0,255).astype(np.uint8)
def main():
    if not SRC.exists(): raise FileNotFoundError(SRC)
    ff=shutil.which("ffmpeg"); fp=shutil.which("ffprobe")
    cap=cv2.VideoCapture(str(SRC))
    if not cap.isOpened(): raise RuntimeError("NÃ£o abriu master.MP4")
    w0=int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)); h0=int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)); total=int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    if (w0,h0,total)!=(1920,1080,630): raise RuntimeError(f"Fonte inesperada {(w0,h0,total)}")
    cmd=[ff,"-y","-hide_banner","-loglevel","error","-f","rawvideo","-pix_fmt","bgr24","-s","1920x1080","-r","30000/1001","-i","pipe:0","-an","-c:v","libx264","-preset","veryfast","-crf","18","-pix_fmt","yuv420p","-movflags","+faststart",str(TMP)]
    count=0
    with LOG.open("w",encoding="utf-8") as log:
        p=subprocess.Popen(cmd,stdin=subprocess.PIPE,stderr=log)
        try:
            while True:
                ok,fr=cap.read()
                if not ok: break
                fr=base_fx(fr,count)
                fr=purple_sky(fr)
                p.stdin.write(fr.tobytes()); count+=1
            p.stdin.close(); rc=p.wait()
        except:
            p.kill(); p.wait(); raise
        finally: cap.release()
    if count!=630 or rc: raise RuntimeError(f"Render falhou: frames={count}, ffmpeg={rc}")
    subprocess.run([ff,"-v","error","-i",str(TMP),"-f","null","-"],check=True)
    meta=json.loads(subprocess.check_output([fp,"-v","error","-show_entries","format=duration,size:stream=codec_type,width,height,nb_frames,r_frame_rate","-of","json",str(TMP)],text=True))
    os.replace(TMP,OUT)
    print("PREVIEW:",OUT); print("FRAMES:",count); print("META:",json.dumps(meta)); print("LOG:",LOG)
if __name__=="__main__": main()





