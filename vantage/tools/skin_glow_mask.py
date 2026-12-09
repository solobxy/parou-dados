# Máscara de brilho (canal R do ORM) de um modelo de skin já empacotado, pela cor do albedo: acendem só os píxeis
# claros e saturados dentro das gamas de matiz dadas (ex.: fissuras douradas, circuitos laranja, gume violeta).
# python3 -I tools/skin_glow_mask.py <chave> <matiz_min>:<matiz_max>[,<min>:<max>...] [sat_min=0.5] [val_min=0.7]
#   matiz em graus (0 vermelho, 30 laranja, 50 dourado, 280 violeta, 310 magenta)
# -> reescreve game/assets/weapons/<chave>_orm.png (G e B ficam iguais)
import os, sys
import numpy as np
from PIL import Image, ImageFilter

key, ranges = sys.argv[1], [tuple(float(x) for x in r.split(":")) for r in sys.argv[2].split(",")]
smin = float(sys.argv[3]) if len(sys.argv) > 3 else 0.5
vmin = float(sys.argv[4]) if len(sys.argv) > 4 else 0.7
wdir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "game", "assets", "weapons")
orm = np.asarray(Image.open(os.path.join(wdir, key + "_orm.png")).convert("RGB")).astype(np.float32) / 255.0
alb = Image.open(os.path.join(wdir, key + "_a.png")).convert("HSV").resize(orm.shape[1::-1], Image.LANCZOS)
h, s, v = [c.astype(np.float32) for c in np.moveaxis(np.asarray(alb), 2, 0)]
h = h / 255.0 * 360.0; s /= 255.0; v /= 255.0
inh = np.zeros_like(h, bool)
for a, b in ranges: inh |= (h >= a) & (h <= b)
m = inh * np.clip((s - smin) / 0.2, 0, 1) * np.clip((v - vmin) / 0.15, 0, 1)
m = np.asarray(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.0))).astype(np.float32) / 255.0
orm[..., 0] = m
Image.fromarray((orm * 255 + 0.5).astype(np.uint8)).save(os.path.join(wdir, key + "_orm.png"), optimize=True)
print("ok", key, "brilho %.2f%%" % (m.mean() * 100))
