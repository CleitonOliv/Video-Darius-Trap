import cv2
import numpy as np
import math
from pathlib import Path

SOURCE = Path(r"C:\ComfyUI-CPU\00 - PROJETO DARIUS\06 - BRANCH - DARIUSTRAP\release1.1.mp4")
OUT_AVI = Path(r"C:\ComfyUI-CPU\00 - PROJETO DARIUS\03 - TESTES E REVISOES\analise_transRef\preview_efeito_lossless.avi")
START_FRAME = 315
END_FRAME = 450
FX_FIRST = 343
FX_LAST = 420
FPS = 30000 / 1001

def clamp(v, lo=0.0, hi=1.0):
    return max(lo, min(hi, v))

def smooth(a, b, x):
    t = clamp((x-a)/(b-a))
    return t*t*(3-2*t)

def shift_channel(ch, dx, dy=0):
    M = np.float32([[1, 0, dx], [0, 1, dy]])
    return cv2.warpAffine(ch, M, (ch.shape[1], ch.shape[0]), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)

def apply_glitch(frame, prev, n):
    rise = smooth(FX_FIRST, 360, n)
    fall = 1.0 - smooth(397, FX_LAST, n)
    pulses = max(
        0.92 * math.exp(-((n-360)/3.2)**2),
        0.62 * math.exp(-((n-384)/2.3)**2),
        0.78 * math.exp(-((n-389)/2.0)**2)
    )
    intensity = clamp((0.10 + 0.55*rise + pulses) * fall)
    if n == FX_LAST:
        intensity = 0.0

    b, g, r = cv2.split(frame)
    dx = int(round(2 + 10*intensity))
    dy = int(round(1 + 3*intensity))
    r2 = shift_channel(r, dx, 0)
    b2 = shift_channel(b, -dx, dy)
    out = cv2.merge((b2, g, r2))

    # Eco temporal curto, mais forte nos cortes reais da própria cena.
    if prev is not None and intensity > 0.02:
        ghost = 0.04 + 0.15*intensity
        out = cv2.addWeighted(out, 1.0-ghost, prev, ghost, 0)

    # Pequenos deslocamentos horizontais em faixas, com largura e posição variáveis.
    h, w = out.shape[:2]
    out = out.copy()
    rng = np.random.default_rng(n * 7919 + 23)
    bands = int(1 + round(5*intensity))
    for _ in range(bands):
        band_h = int(rng.integers(5, max(7, int(22 + 58*intensity))))
        y = int(rng.integers(0, max(1, h-band_h)))
        offset = int(rng.integers(-1, 2) * (5 + round(38*intensity)))
        out[y:y+band_h] = np.roll(out[y:y+band_h], offset, axis=1)

    # Dois rasgos RGB estreitos, pontuais, inspirados nas linhas da referência.
    if intensity > 0.28:
        for _ in range(1 + int(intensity > 0.72)):
            y = int(rng.integers(0, h-5))
            bh = int(rng.integers(3, 9))
            strip = out[y:y+bh].copy()
            out[y:y+bh] = np.roll(strip, int(rng.choice([-1, 1]) * (12 + 34*intensity)), axis=1)

    # Tremor global discreto apenas nos picos.
    if intensity > 0.55:
        jx = int(rng.integers(-2, 3))
        jy = int(rng.integers(-1, 2))
        M = np.float32([[1, 0, jx], [0, 1, jy]])
        out = cv2.warpAffine(out, M, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)

    # Pulso de contraste leve nos pontos de impacto, sem estourar a imagem.
    if intensity > 0.65:
        gain = 1.0 + 0.045*intensity
        out = np.clip(out.astype(np.float32)*gain, 0, 255).astype(np.uint8)
    return out

def main():
    cap = cv2.VideoCapture(str(SOURCE))
    if not cap.isOpened():
        raise RuntimeError(f"Não abriu a origem: {SOURCE}")
    cap.set(cv2.CAP_PROP_POS_FRAMES, START_FRAME)
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    writer = cv2.VideoWriter(str(OUT_AVI), cv2.VideoWriter_fourcc(*"FFV1"), FPS, (width, height))
    if not writer.isOpened():
        raise RuntimeError("Não foi possível abrir o codificador FFV1.")
    prev = None
    count = 0
    for n in range(START_FRAME, END_FRAME):
        ok, frame = cap.read()
        if not ok:
            break
        processed = apply_glitch(frame, prev, n) if FX_FIRST <= n <= FX_LAST else frame
        writer.write(processed)
        prev = frame
        count += 1
    writer.release()
    cap.release()
    print(f"Frames escritos: {count}; faixa de preview: {START_FRAME}-{END_FRAME-1}; efeito: {FX_FIRST}-{FX_LAST}")
    print(f"Saída: {OUT_AVI}; bytes: {OUT_AVI.stat().st_size}")

if __name__ == "__main__":
    main()
