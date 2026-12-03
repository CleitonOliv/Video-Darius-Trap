from PIL import Image
import numpy as np
src = Image.open(r'C:\ComfyUI-CPU\00 - PROJETO DARIUS\07 - MATERIAIS SELECIONADOS\03 - IMAGENS\raio.webp').convert('RGB')
a = np.asarray(src).astype(np.float32)
# Luminance and color intensity isolate the bright lightning from the dark checkerboard.
lum = 0.2126*a[:,:,0] + 0.7152*a[:,:,1] + 0.0722*a[:,:,2]
mx = a.max(axis=2)
mn = a.min(axis=2)
sat = mx - mn
# Smooth alpha ramp: dark background removed, fine bright branches retained.
alpha = np.clip((lum - 34.0) / 82.0, 0.0, 1.0)
alpha = np.maximum(alpha, np.clip((sat - 28.0) / 105.0, 0.0, 0.34))
alpha = np.power(alpha, 1.12)
# Recolor the bolt to restrained icy blue-white; preserve brighter cores.
strength = np.clip((lum - 35.0) / 150.0, 0.0, 1.0)
blue = np.stack((150 + 75*strength, 190 + 55*strength, 225 + 30*strength), axis=2)
# Slight violet tint remains in midtones, white core at peak.
violet = np.stack((180 + 65*strength, 160 + 70*strength, 230 + 25*strength), axis=2)
mix = np.clip((sat - 30.0) / 150.0, 0.0, 0.28)[:,:,None]
rgb = np.clip(blue*(1-mix) + violet*mix, 0, 255).astype(np.uint8)
rgba = np.dstack((rgb, (alpha*255).astype(np.uint8)))
Image.fromarray(rgba, 'RGBA').save(r'C:\ComfyUI-CPU\00 - PROJETO DARIUS\07 - MATERIAIS SELECIONADOS\03 - IMAGENS\raio_recortado.png')
print('PNG transparente criado:', Image.open(r'C:\ComfyUI-CPU\00 - PROJETO DARIUS\07 - MATERIAIS SELECIONADOS\03 - IMAGENS\raio_recortado.png').size)
