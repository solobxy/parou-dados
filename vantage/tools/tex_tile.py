# Torna contínua nas bordas uma textura pintada gerada (Meshy text-to-image): corta a moldura que o gerador às vezes
# deixa e tira a componente periódica da imagem (decomposição periódica + suave de Moisan, por FFT): as bordas passam a
# continuar-se sem misturar duas cópias (sem fantasmas nem juntas a meio). Guarda a 512 px em game/assets/tex/<nome>.jpg.
# python3 tools/tex_tile.py origem.png nome [margem=0.06] [destino.jpg] [--sat=1.0]
# --sat=0.15: tira quase toda a cor e centra-a em cinzento neutro (texturas usadas com a cor por cima, como o betão
# dos remates: a cor vem do tema, a textura só dá o detalhe).
import sys, os
import numpy as np
from PIL import Image

opts = [a for a in sys.argv[1:] if a.startswith("--")]
args = [a for a in sys.argv[1:] if not a.startswith("--")]
sat = 1.0
for o in opts:
	if o.startswith("--sat="): sat = float(o[6:])
src, name = args[0], args[1]
margin = float(args[2]) if len(args) > 2 else 0.06
im = Image.open(src).convert("RGB")
w, h = im.size
m = int(min(w, h) * margin)
im = im.crop((m, m, w - m, h - m)).resize((1024, 1024), Image.LANCZOS)
u = np.asarray(im).astype(np.float64)
M, N = u.shape[:2]
out = np.empty_like(u)
q = np.arange(M).reshape(-1, 1); r = np.arange(N).reshape(1, -1)
den = 2 * np.cos(2 * np.pi * q / M) + 2 * np.cos(2 * np.pi * r / N) - 4
den[0, 0] = 1.0
for c in range(3):
	a = u[..., c]
	v = np.zeros_like(a)
	v[0, :] += a[-1, :] - a[0, :]; v[-1, :] += a[0, :] - a[-1, :]
	v[:, 0] += a[:, -1] - a[:, 0]; v[:, -1] += a[:, 0] - a[:, -1]
	S = np.fft.fft2(v) / den
	S[0, 0] = 0.0
	out[..., c] = a - np.real(np.fft.ifft2(S))
if sat < 1.0:
	lum = (out * [0.299, 0.587, 0.114]).sum(2, keepdims=True)
	chroma = out - lum
	out = lum + (chroma - chroma.mean((0, 1))) * sat   # sem tom médio (cinzento neutro), variação de cor reduzida
o = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8)).resize((512, 512), Image.LANCZOS)
dst = args[3] if len(args) > 3 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "game", "assets", "tex", name + ".jpg")
o.save(dst, quality=90)
print(name, "ok", dst)
