from pathlib import Path
p=Path(r"C:\ComfyUI-CPU\00 - PROJETO DARIUS\04 - SCRIPTS DO PROJETO\efeito_transicao_ref_glitch_v2.py")
s=p.read_text(encoding="utf-8-sig")
s=s.replace("a=0.04+0.22*((n-384)/5.0)","a=0.02+0.10*((n-384)/5.0)")
s=s.replace("a=0.38*((1-t)**1.35)","a=0.16*((1-t)**1.35)")
p.write_text(s,encoding="utf-8")
print("Parâmetros ajustados: antecipação global máxima 12%; eco após o corte máximo 16%.")
