from PIL import Image,ImageOps,ImageDraw
from pathlib import Path
root=Path(r"C:\ComfyUI-CPU\00 - PROJETO DARIUS\07 - MATERIAIS SELECIONADOS\03 - IMAGENS")
for folder,out in [(root/"frames transi", "comparacao_frames_referencia.jpg"),(root/"bug e transição","comparacao_frames_bug.jpg")]:
    files=sorted(folder.glob("frame_transição*.png"),key=lambda p:int(p.stem.replace("frame_transição","")))
    thumbs=[]
    for p in files:
        im=Image.open(p).convert("RGB")
        im.thumbnail((480,270))
        tile=Image.new("RGB",(500,305),(15,15,15))
        tile.paste(im,((500-im.width)//2,25))
        d=ImageDraw.Draw(tile); d.text((10,7),p.name,fill="white")
        thumbs.append(tile)
    cols=2; rows=(len(thumbs)+cols-1)//cols
    sheet=Image.new("RGB",(cols*500,rows*305),(0,0,0))
    for i,t in enumerate(thumbs): sheet.paste(t,((i%cols)*500,(i//cols)*305))
    dest=root/".."/".."/"03 - TESTES E REVISOES"/"analise_transRef"/out
    sheet.save(dest,quality=92)
    print(f"{folder}: {len(files)} frames -> {dest}")
