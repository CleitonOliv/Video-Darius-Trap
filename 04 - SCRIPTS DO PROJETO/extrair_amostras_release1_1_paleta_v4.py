import cv2
from PIL import Image, ImageDraw
from pathlib import Path

ROOT=Path(r"C:\ComfyUI-CPU\00 - PROJETO DARIUS")
video=ROOT/"06 - BRANCH - DARIUSTRAP"/"release1.1_corrigido_v4.mp4"
imgroot=ROOT/"07 - MATERIAIS SELECIONADOS"/"03 - IMAGENS"
bugdir=next(p for p in imgroot.iterdir() if p.is_dir() and "transi" in p.name.lower())
outdir=bugdir/"frames_corrigidos_v2"
outdir.mkdir(parents=True,exist_ok=True)
cap=cv2.VideoCapture(str(video))
samples=[343,350,357,362,367,373]
thumbs=[]
for n in samples:
    cap.set(cv2.CAP_PROP_POS_FRAMES,n)
    ok,frame=cap.read()
    if not ok: raise RuntimeError(f"Falha no frame {n}")
    rgb=cv2.cvtColor(frame,cv2.COLOR_BGR2RGB)
    dest=outdir/f"efeito_paleta_v4_frame_{n}.png"
    Image.fromarray(rgb).save(dest)
    im=Image.fromarray(rgb); im.thumbnail((480,270))
    tile=Image.new("RGB",(500,305),(10,10,10))
    tile.paste(im,((500-im.width)//2,25))
    ImageDraw.Draw(tile).text((10,7),dest.name,fill="white")
    thumbs.append(tile)
cap.release()
sheet=Image.new("RGB",(1000,((len(thumbs)+1)//2)*305),(0,0,0))
for i,im in enumerate(thumbs): sheet.paste(im,((i%2)*500,(i//2)*305))
contact=ROOT/"03 - TESTES E REVISOES"/"analise_transRef"/"release1.1_corrigido_v4_contato.jpg"
sheet.save(contact,quality=92)
print("AMOSTRAS:",outdir)
print("CONTATO:",contact)
print("SALVAS:",len(thumbs))



