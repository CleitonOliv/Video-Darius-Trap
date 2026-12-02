import cv2, numpy as np
p=r"C:\ComfyUI-CPU\00 - PROJETO DARIUS\06 - BRANCH - DARIUSTRAP\release1.1.mp4"
c=cv2.VideoCapture(p); prev=None
for n in range(375,401):
 c.set(cv2.CAP_PROP_POS_FRAMES,n); ok,f=c.read()
 if not ok: continue
 small=cv2.resize(f,(320,180))
 if prev is not None:
  d=np.mean(np.abs(small.astype(np.int16)-prev.astype(np.int16)))
  print(n,round(d,2))
 prev=small
c.release()
