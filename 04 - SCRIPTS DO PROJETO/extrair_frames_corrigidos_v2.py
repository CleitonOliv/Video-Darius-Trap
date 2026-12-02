import cv2, numpy as np
from pathlib import Path
from PIL import Image,ImageDraw
root=Path(r"C:\ComfyUI-CPU\00 - PROJETO DARIUS")
avi=root/"03 - TESTES E REVISOES"/"analise_transRef"/"transicao_v2_segmento.avi"
outdir=root/"07 - MATERIAIS SELECIONADOS"/"03 - IMAGENS"/"bug e transição"/"frames_corrigidos_v2"
outdir.mkdir(parents=True,exist_ok=True)
cap=cv2.VideoCapture(str(avi)); fps=cap.get(cv2.CAP_PROP_FPS)
samples=[0,10,20,30,38,44,50,58,66,77]
tiles=[]
for k,n in enumerate(samples,1):
 cap.set(cv2.CAP_PROP_POS_FRAMES,n); ok,bgr=cap.read()
 if not ok: continue
 rgb=cv2.cvtColor(bgr,cv2.COLOR_BGR2RGB)
 Image.fromarray(rgb).save(outdir/f"frame_corrigido_{k:02d}.png")
 im=Image.fromarray(rgb); im.thumbnail((480,270))
 tile=Image.new("RGB",(500,305),(12,12,12)); tile.paste(im,((500-im.width)//2,25))
 ImageDraw.Draw(tile).text((10,7),f"frame {n} | {n/fps:.3f}s",fill="white"); tiles.append(tile)
sheet=Image.new("RGB",(1500,915),(0,0,0))
for i,t in enumerate(tiles): sheet.paste(t,((i%3)*500,(i//3)*305))
dest=root/"03 - TESTES E REVISOES"/"analise_transRef"/"transicao_v2_contato.jpg"
sheet.save(dest,quality=94); cap.release()
print("FRAMES:",len(list(outdir.glob("*.png"))),outdir)
print("CONTATO:",dest)
