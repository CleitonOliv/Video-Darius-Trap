import cv2, numpy as np, subprocess, shutil, json, os
from pathlib import Path
ROOT = Path(r"C:\ComfyUI-CPU\00 - PROJETO DARIUS")
BRANCH = ROOT / "06 - BRANCH - DARIUSTRAP"
SRC = BRANCH / "master.MP4"
OUT = BRANCH / "release1.1_zoom_glitch.mp4"
TMP = BRANCH / "release1.1.__render_tmp__.mp4"
LOG = BRANCH / "release1.1_zoom_glitch.log"
FPS = 30000 / 1001
START = round(11.0 * FPS)
END = round(12.48 * FPS)
PEAK = round(((11.0 + 12.48) / 2) * FPS)
EXPECTED = 630
# Pequenos flashes de glitch, sem blocos grandes nem visual de transicao.
GLITCH_FRAMES = {round(t * FPS) for t in (11.18, 11.22, 11.72, 11.76, 12.18, 12.22)}
def smooth(x):
    x = float(np.clip(x, 0.0, 1.0))
    return x*x*(3.0-2.0*x)
def zoom_strength(n):
    if n < START or n > END: return 0.0
    if n <= PEAK: return smooth((n-START)/max(1, PEAK-START))
    return smooth((END-n)/max(1, END-PEAK))
def apply(frame, n):
    s = zoom_strength(n)
    if s > 0:
        h,w = frame.shape[:2]
        z = 1.0 + 0.06*s
        nw,nh = int(w/z),int(h/z)
        x0,y0=(w-nw)//2,(h-nh)//2
        frame=cv2.resize(frame[y0:y0+nh,x0:x0+nw],(w,h),interpolation=cv2.INTER_LANCZOS4)
    if n in GLITCH_FRAMES:
        h,w=frame.shape[:2]
        b,g,r=cv2.split(frame)
        shift=4 if n%2==0 else 6
        b=cv2.warpAffine(b,np.float32([[1,0,-shift],[0,1,0]]),(w,h),borderMode=cv2.BORDER_REFLECT)
        r=cv2.warpAffine(r,np.float32([[1,0,shift],[0,1,0]]),(w,h),borderMode=cv2.BORDER_REFLECT)
        out=cv2.merge((b,g,r))
        rng=np.random.default_rng(7000+n)
        # Apenas uma ou duas linhas horizontais curtas por flash.
        for _ in range(2):
            y=int(rng.integers(0,h-3)); bh=int(rng.integers(2,5))
            x=int(rng.integers(0,w-180)); width=int(rng.integers(100,300))
            dx=int(rng.choice([-1,1])*rng.integers(12,35))
            out[y:y+bh,x:x+width]=np.roll(frame[y:y+bh,x:x+width],dx,axis=1)
        frame=out
    return frame
def main():
    if not SRC.is_file(): raise FileNotFoundError(SRC)
    ffmpeg,ffprobe=shutil.which('ffmpeg'),shutil.which('ffprobe')
    if not ffmpeg or not ffprobe: raise RuntimeError('ffmpeg/ffprobe ausentes no PATH')
    cap=cv2.VideoCapture(str(SRC))
    if not cap.isOpened(): raise RuntimeError('Nao abriu master.MP4')
    w,h=int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    total=int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    if total!=EXPECTED or (w,h)!=(1920,1080):
        cap.release(); raise RuntimeError(f'Fonte inesperada: {total} frames, {w}x{h}; original de saida mantido')
    if TMP.exists(): TMP.unlink()
    cmd=[ffmpeg,'-y','-hide_banner','-loglevel','error','-f','rawvideo','-pix_fmt','bgr24','-s',f'{w}x{h}','-r','30000/1001','-i','pipe:0','-map','0:v:0','-an','-c:v','libx264','-preset','veryfast','-crf','18','-pix_fmt','yuv420p','-movflags','+faststart',str(TMP)]
    count=0
    with LOG.open('w',encoding='utf-8') as log:
        proc=subprocess.Popen(cmd,stdin=subprocess.PIPE,stderr=log)
        try:
            while True:
                ok,fr=cap.read()
                if not ok: break
                if START<=count<=END or count in GLITCH_FRAMES: fr=apply(fr,count)
                proc.stdin.write(fr.tobytes()); count+=1
            proc.stdin.close(); rc=proc.wait()
        except Exception:
            proc.kill(); proc.wait(); raise
        finally: cap.release()
    if count!=EXPECTED or rc!=0: raise RuntimeError(f'Render falhou frames={count} ffmpeg={rc}; saida anterior preservada')
    subprocess.run([ffmpeg,'-v','error','-i',str(TMP),'-f','null','-'],check=True)
    meta=json.loads(subprocess.check_output([ffprobe,'-v','error','-show_entries','format=duration,size:stream=codec_type,codec_name,width,height,r_frame_rate,nb_frames','-of','json',str(TMP)],text=True))
    v=next((s for s in meta['streams'] if s['codec_type']=='video'),{})
    if int(v.get('nb_frames',0))!=EXPECTED or int(v.get('width',0))!=w or int(v.get('height',0))!=h or any(s['codec_type']=='audio' for s in meta['streams']):
        raise RuntimeError('Validacao falhou; saida anterior preservada')
    os.replace(TMP,OUT)
    print('SUBSTITUIDO:',OUT)
    print('DURACAO: 21.021s | FRAMES: 630 | 1920x1080 | 29.97 FPS')
    print('ZOOM: pulso suave ate 6%, entre 11.000s e 12.480s')
    print('GLITCH: 6 flashes curtos e esporadicos; RGB discreto + linhas pequenas; sem fragmentos grandes/pixelizacao de transicao')
    print('AUDIO: removido | FULL_DECODE: OK')
    print('METADATA:',json.dumps(meta))
    print('LOG:',LOG)
if __name__=='__main__': main()

