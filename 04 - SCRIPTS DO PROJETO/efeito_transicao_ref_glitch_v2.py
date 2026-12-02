import cv2, numpy as np, subprocess, json, hashlib
from pathlib import Path
from PIL import Image, ImageDraw

ROOT=Path(r"C:\ComfyUI-CPU\00 - PROJETO DARIUS")
BRANCH=ROOT/"06 - BRANCH - DARIUSTRAP"
ANALYSIS=ROOT/"03 - TESTES E REVISOES"/"analise_transRef"
BUG=ROOT/"07 - MATERIAIS SELECIONADOS"/"03 - IMAGENS"/"bug e transição"
SRC=BRANCH/"release1.1.mp4"
SEG=ANALYSIS/"transicao_v2_segmento.avi"
PREVIEW=ANALYSIS/"preview_transicao_v2.mp4"
OUT=BRANCH/"release1.1_transicao_v2.mp4"
FRAMES_OUT=BUG/"frames_corrigidos_v2"
START, END, CUT = 343, 421, 389
FPS=30000/1001

def shift(ch,dx):
    return cv2.warpAffine(ch,np.float32([[1,0,dx],[0,1,0]]),(ch.shape[1],ch.shape[0]),
                          flags=cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT)

def mix(a,b,alpha):
    return cv2.addWeighted(a,1-alpha,b,alpha,0)

def effect(cur, old, future, n):
    h,w=cur.shape[:2]
    out=cur.copy()
    # RGB split limitado e breve: não altera balanço de branco nem aplica tint global.
    if 384 <= n <= 401:
        if n < CUT: strength=(n-384)/5
        else: strength=max(0,(401-n)/12)
        dx=max(1,int(round(4*strength)))
        b,g,r=cv2.split(out)
        out=cv2.merge((shift(b,-dx),g,shift(r,dx)))
    # Antecipação da próxima tomada: segunda imagem entra antes do corte.
    if 384 <= n < CUT and future is not None:
        a=0.02+0.10*((n-384)/5.0)
        out=mix(out,future,float(min(.26,a)))
    # Após o corte, mantém uma imagem residual da tomada anterior e deixa-a desaparecer.
    if CUT <= n <= 399 and old is not None:
        t=(n-CUT)/10.0
        a=0.16*((1-t)**1.35)
        out=mix(out,old,float(max(0,a)))
    # Rasgos horizontais: recortes da tomada anterior aparecem em faixas sobre a nova.
    if 386 <= n <= 399 and old is not None:
        fade=min(1.0,(n-386)/3.0, max(0.0,(400-n)/4.0))
        rng=np.random.default_rng(12031+n)
        bands=2 + int(3*fade)
        for j in range(bands):
            bh=int(rng.integers(16, max(24,int(42+42*fade))))
            y=int(rng.integers(0,max(1,h-bh)))
            dx=int(rng.integers(-1,2)* (18+int(55*fade)))
            src_y=max(0,min(h-bh,y+int(rng.integers(-18,19))))
            strip=old[src_y:src_y+bh].copy()
            if dx: strip=np.roll(strip,dx,axis=1)
            alpha=.72*fade
            out[y:y+bh]=cv2.addWeighted(out[y:y+bh],1-alpha,strip,alpha,0)
    # Pequena fragmentação em blocos, concentrada no pico do corte.
    if 388 <= n <= 395:
        fade=max(0,1-abs(n-391.5)/4.5)
        rng=np.random.default_rng(771+n)
        for _ in range(2):
            bh=int(rng.integers(12,42)); bw=int(rng.integers(100,360))
            y=int(rng.integers(0,h-bh)); x=int(rng.integers(0,w-bw))
            dx=int(rng.integers(-1,2)*(12+int(28*fade)))
            patch=out[y:y+bh,x:x+bw].copy()
            out[y:y+bh,x:x+bw]=np.roll(patch,dx,axis=1)
    # Jitter global mínimo, só no instante de impacto.
    if 389 <= n <= 393:
        rng=np.random.default_rng(900+n)
        dx=int(rng.integers(-2,3)); dy=int(rng.integers(-1,2))
        M=np.float32([[1,0,dx],[0,1,dy]])
        out=cv2.warpAffine(out,M,(w,h),flags=cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT)
    return out

def main():
    cap=cv2.VideoCapture(str(SRC))
    if not cap.isOpened(): raise RuntimeError(f"Não abriu {SRC}")
    w=int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)); h=int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps=cap.get(cv2.CAP_PROP_FPS)
    cap.set(cv2.CAP_PROP_POS_FRAMES,START)
    frames=[]
    for n in range(START,END):
        ok,fr=cap.read()
        if not ok: raise RuntimeError(f"Falha ao ler frame {n}")
        frames.append(fr)
    cap.release()
    old=frames[CUT-START-1].copy()
    future=frames[CUT-START].copy()
    processed=[]
    for i,fr in enumerate(frames):
        n=START+i
        processed.append(effect(fr,old if n>=CUT else None,future if n<CUT else None,n))
    writer=cv2.VideoWriter(str(SEG),cv2.VideoWriter_fourcc(*"FFV1"),fps,(w,h))
    if not writer.isOpened(): raise RuntimeError("Não abriu FFV1")
    for fr in processed: writer.write(fr)
    writer.release()
    # Amostras corrigidas ficam em subpasta nova; as 9 capturas originais são preservadas.
    FRAMES_OUT.mkdir(parents=True,exist_ok=True)
    sample_idx=[0,20,38,44,47,50,54,60,68,76]
    for k,i in enumerate(sample_idx,1):
        cv2.imwrite(str(FRAMES_OUT/f"frame_corrigido_{k:02d}.png"),processed[i])
    # Preview H.264 do trecho apenas.
    ffmpeg=r"C:\Program Files\FFmpeg\bin\ffmpeg.exe"
    import shutil
    ffmpeg=shutil.which("ffmpeg") or ffmpeg
    if not Path(ffmpeg).exists() and shutil.which("ffmpeg") is None: raise RuntimeError("ffmpeg não encontrado")
    cmd=[ffmpeg,"-y","-hide_banner","-loglevel","error","-i",str(SEG),"-an","-c:v","libx264","-preset","veryfast","-crf","18","-pix_fmt","yuv420p",str(PREVIEW)]
    subprocess.run(cmd,check=True)
    # Aplica o segmento processado na posição exata sem tocar no áudio original.
    offset=START/fps
    fc=f"[1:v]setpts=PTS+{offset:.9f}/TB[fx];[0:v][fx]overlay=eof_action=pass:shortest=0:format=auto[v]"
    cmd=[ffmpeg,"-y","-hide_banner","-loglevel","error","-i",str(SRC),"-i",str(SEG),
         "-filter_complex",fc,"-map","[v]","-map","0:a?","-c:v","libx264","-preset","medium","-crf","17",
         "-pix_fmt","yuv420p","-c:a","copy","-movflags","+faststart",str(OUT)]
    subprocess.run(cmd,check=True)
    # Verificação estrutural e decodificação integral.
    probe=shutil.which("ffprobe")
    meta=subprocess.check_output([probe,"-v","error","-show_entries","format=duration,size:stream=codec_name,codec_type,width,height,r_frame_rate,sample_rate,channels","-of","json",str(OUT)],text=True)
    subprocess.run([ffmpeg,"-v","error","-i",str(OUT),"-f","null","-"],check=True)
    print("SEGMENTO:",SEG,"bytes",SEG.stat().st_size)
    print("PREVIEW:",PREVIEW,"bytes",PREVIEW.stat().st_size)
    print("SAIDA:",OUT,"bytes",OUT.stat().st_size)
    print("FRAMES_CORRIGIDOS:",FRAMES_OUT,"total",len(list(FRAMES_OUT.glob("*.png"))))
    print("METADADOS:",meta)
    print("AUDIO_ORIGINAL_PRESERVADO: stream 0:a copiado sem recodificação")
    print("DECODIFICACAO_COMPLETA: OK")
if __name__=="__main__": main()
