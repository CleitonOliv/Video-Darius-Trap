import subprocess,shutil,json,hashlib
from pathlib import Path
root=Path(r"C:\ComfyUI-CPU\00 - PROJETO DARIUS")
src=root/"06 - BRANCH - DARIUSTRAP"/"release1.1.mp4"
out=root/"06 - BRANCH - DARIUSTRAP"/"release1.1_transicao_v2.mp4"
ff=shutil.which("ffmpeg"); fp=shutil.which("ffprobe")
def audio_hash(p):
 r=subprocess.run([ff,"-v","error","-i",str(p),"-map","0:a:0","-f","streamhash","-hash","sha256","-"],capture_output=True,text=True,check=True)
 return r.stdout.strip() or r.stderr.strip()
def meta(p):
 return json.loads(subprocess.check_output([fp,"-v","error","-show_entries","format=duration,size:stream=codec_name,codec_type,width,height,sample_rate,channels,r_frame_rate","-of","json",str(p)],text=True))
print("SRC_SHA256",hashlib.sha256(src.read_bytes()).hexdigest())
print("OUT_SHA256",hashlib.sha256(out.read_bytes()).hexdigest())
print("AUDIO_SRC",audio_hash(src))
print("AUDIO_OUT",audio_hash(out))
print("AUDIO_IDENTICO",audio_hash(src)==audio_hash(out))
print("META_SRC",json.dumps(meta(src),ensure_ascii=False))
print("META_OUT",json.dumps(meta(out),ensure_ascii=False))
