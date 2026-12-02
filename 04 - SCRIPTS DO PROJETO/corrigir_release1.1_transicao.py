import cv2, numpy as np, subprocess, shutil, hashlib, json, os
from pathlib import Path

ROOT=Path(r"C:\ComfyUI-CPU\00 - PROJETO DARIUS")
SRC=ROOT/"06 - BRANCH - DARIUSTRAP"/"release1.1.mp4"
TMP=ROOT/"06 - BRANCH - DARIUSTRAP"/"release1.1_corrigido_tmp.mp4"
EXPECTED_SHA="90cba485e4beb4b226967e2c205ed30b5ed1c72f22d3d6fe3b944f68c3dAB0b2".lower()
EXPECTED_FRAMES=993
FPS_TEXT="30000/1001"
FIRST,LAST=343,420
BAD_FRAME,REPLACEMENT_FRAME=389,390

def sha(path):
 h=hashlib.sha256()
 with open(path,"rb") as f:
  for block in iter(lambda:f.read(4*1024*1024),b""): h.update(block)
 return h.hexdigest()

def smooth(a,b,x):
 t=max(0.0,min(1.0,(x-a)/(b-a)))
 return t*t*(3-2*t)

def shift_channel(ch,dx):
 M=np.float32([[1,0,dx],[0,1,0]])
 return cv2.warpAffine(ch,M,(ch.shape[1],ch.shape[0]),flags=cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT)

def apply_clean_glitch(frame,n):
 h,w=frame.shape[:2]
 rise=smooth(FIRST,370,n)
 fall=1.0-smooth(402,LAST,n)
 intensity=max(0.0,min(1.0,rise*fall))
 if intensity<=0: return frame
 # RGB split only: no color grade reset and no frame blending.
 dx=int(round(5.0*intensity))
 b,g,r=cv2.split(frame)
 out=cv2.merge((shift_channel(b,-dx),g,shift_channel(r,dx)))
 # Fixed, controlled horizontal tears from the CURRENT frame only.
 # No previous-frame ghosts, random blocks, wraparound or duplicated fragments.
 if 384<=n<=399:
  envelope=max(0.0,np.sin(np.pi*(n-384)/15.0))
  bands=((0.22,22),(0.47,28),(0.73,24))
  for j,(center,height) in enumerate(bands):
   y=max(0,min(h-height,int(center*h-height/2)))
   phase=(n-384)*0.72+j*1.37
   amount=int(round(24.0*envelope*np.sin(phase)))
   if amount:
    strip=out[y:y+height].copy()
    M=np.float32([[1,0,amount],[0,1,0]])
    out[y:y+height]=cv2.warpAffine(strip,M,(w,height),flags=cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT)
 return out

def probe(path,ffprobe):
 raw=subprocess.check_output([ffprobe,"-v","error","-show_entries","format=duration,size:stream=codec_name,codec_type,width,height,r_frame_rate,sample_rate,channels","-of","json",str(path)],text=True)
 return json.loads(raw)

def audio_hash(path,ffmpeg):
 r=subprocess.run([ffmpeg,"-v","error","-i",str(path),"-map","0:a:0","-f","streamhash","-hash","sha256","-"],capture_output=True,text=True,check=True)
 return r.stdout.strip() or r.stderr.strip()

def main():
 if not SRC.exists(): raise FileNotFoundError(SRC)
 original_sha=sha(SRC)
 if original_sha!=EXPECTED_SHA:
  raise RuntimeError(f"Origem mudou desde a inspeção. SHA atual={original_sha}; esperado={EXPECTED_SHA}. Abortado sem alterar o vídeo.")
 ffmpeg=shutil.which("ffmpeg")
 ffprobe=shutil.which("ffprobe")
 if not ffmpeg or not ffprobe: raise RuntimeError(f"FFmpeg/FFprobe não encontrados. ffmpeg={ffmpeg}, ffprobe={ffprobe}")
 cap=cv2.VideoCapture(str(SRC))
 if not cap.isOpened(): raise RuntimeError("Não abriu o vídeo de origem.")
 w=int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)); h=int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
 total=int(cap.get(cv2.CAP_PROP_FRAME_COUNT)); fps=cap.get(cv2.CAP_PROP_FPS)
 if total!=EXPECTED_FRAMES or abs(fps-30000/1001)>0.01 or (w,h)!=(1920,1080):
  raise RuntimeError(f"Metadados inesperados: {w}x{h}, fps={fps}, frames={total}")
 # The isolated one-frame shot at frame 389 is replaced by the following continuous shot.
 probe_cap=cv2.VideoCapture(str(SRC))
 probe_cap.set(cv2.CAP_PROP_POS_FRAMES,REPLACEMENT_FRAME)
 ok,replacement=probe_cap.read()
 probe_cap.release()
 if not ok: raise RuntimeError("Não foi possível ler o quadro 390 para remover o flash.")
 cmd=[ffmpeg,"-y","-hide_banner","-loglevel","error",
      "-f","rawvideo","-pix_fmt","bgr24","-s",f"{w}x{h}","-r",FPS_TEXT,"-i","pipe:0",
      "-i",str(SRC),"-map","0:v:0","-map","1:a:0?",
      "-c:v","libx264","-preset","medium","-crf","18","-pix_fmt","yuv420p",
      "-c:a","copy","-movflags","+faststart",str(TMP)]
 proc=subprocess.Popen(cmd,stdin=subprocess.PIPE,stderr=subprocess.PIPE)
 count=0
 try:
  while True:
   ok,frame=cap.read()
   if not ok: break
   if count==BAD_FRAME: frame=replacement.copy()
   if FIRST<=count<=LAST: frame=apply_clean_glitch(frame,count)
   proc.stdin.write(frame.tobytes())
   count+=1
  proc.stdin.close()
  stderr=proc.stderr.read().decode("utf-8","replace")
  rc=proc.wait()
 except Exception:
  proc.kill(); proc.wait(); cap.release()
  raise
 cap.release()
 if count!=EXPECTED_FRAMES: raise RuntimeError(f"Frames processados {count}; esperado {EXPECTED_FRAMES}")
 if rc!=0: raise RuntimeError(f"FFmpeg falhou ({rc}): {stderr}")
 if not TMP.exists() or TMP.stat().st_size<1000000: raise RuntimeError("Arquivo temporário ausente ou pequeno.")
 # Verify before replacing the requested release.
 src_meta=probe(SRC,ffprobe); out_meta=probe(TMP,ffprobe)
 src_audio=audio_hash(SRC,ffmpeg); out_audio=audio_hash(TMP,ffmpeg)
 if src_audio!=out_audio: raise RuntimeError("Áudio divergiu; origem preservada.")
 out_streams=out_meta.get("streams",[])
 video=next((s for s in out_streams if s.get("codec_type")=="video"),{})
 if video.get("width")!=1920 or video.get("height")!=1080 or video.get("r_frame_rate")!="30000/1001":
  raise RuntimeError(f"Metadados de vídeo divergiram: {video}")
 # Full decode test.
 subprocess.run([ffmpeg,"-v","error","-i",str(TMP),"-f","null","-"],check=True)
 new_sha=sha(TMP)
 # Only now replace release1.1.mp4; no intermediate file is left as the release.
 os.replace(TMP,SRC)
 print("RESULTADO=CORRIGIDO")
 print("ARQUIVO=",SRC)
 print("SHA256_ANTES=",original_sha)
 print("SHA256_DEPOIS=",new_sha)
 print("FRAMES=",count,"FPS=",fps,"RESOLUCAO=",f"{w}x{h}")
 print("QUADRO_FLASH=",BAD_FRAME,"substituido por quadro",REPLACEMENT_FRAME)
 print("TRANSICAO=",f"frames {FIRST}-{LAST}","sem ghost de quadro anterior, sem blocos aleatorios, sem np.roll")
 print("AUDIO_IDENTICO=",src_audio==out_audio)
 print("DECODIFICACAO_COMPLETA=OK")
 print("TAMANHO_FINAL=",SRC.stat().st_size)
 print("METADADOS=",json.dumps(out_meta,ensure_ascii=False))
if __name__=="__main__": main()
