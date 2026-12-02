import cv2
from PIL import Image,ImageDraw
from pathlib import Path
src=Path(r"C:\ComfyUI-CPU\00 - PROJETO DARIUS\06 - BRANCH - DARIUSTRAP\release1.1.mp4")
out=Path(r"C:\ComfyUI-CPU\00 - PROJETO DARIUS\03 - TESTES E REVISOES\analise_transRef\origem_11a14_contato.jpg")
cap=cv2.VideoCapture(str(src))
fps=cap.get(cv2.CAP_PROP_FPS); frames=[343,350,360,370,380,390,400,410,420]
tiles=[]
for n in frames:
 cap.set(cv2.CAP_PROP_POS_FRAMES,n); ok,bgr=cap.read()
 if not ok: continue
 rgb=cv2.cvtColor(bgr,cv2.COLOR_BGR2RGB); im=Image.fromarray(rgb); im.thumbnail((480,270))
 tile=Image.new("RGB",(500,305),(12,12,12)); tile.paste(im,((500-im.width)//2,25))
 ImageDraw.Draw(tile).text((10,7),f"frame {n} | {n/fps:.3f}s",fill="white")
 tiles.append(tile)
sheet=Image.new("RGB",(1500,915),(0,0,0))
for i,t in enumerate(tiles): sheet.paste(t,((i%3)*500,(i//3)*305))
sheet.save(out,quality=94); cap.release(); print(out)
