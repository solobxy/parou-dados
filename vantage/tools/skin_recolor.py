# Corrige a cor de um material num modelo de skin já empacotado: o Meshy tira a luz do albedo e o ouro fica bege
# (lê-se como prata). Os píxeis dentro da gama de matiz/saturação/valor passam para a matiz e saturação dadas e o
# canal metálico (B do ORM) fica no valor dado.
# python3 -I tools/skin_recolor.py <chave> <matiz_min>:<matiz_max> <sat_min>:<sat_max> <val_min> <matiz_nova> <sat_nova> <metal> [ganho_val=1.05] [soma_val=0] [val_max=1]
#   matiz_nova -1 mantém a matiz; sat_nova -1 mantém a saturação; ganho/soma clareiam (ex.: níquel e latão que o Meshy deixou escuros)
#   ex.: ouro: python3 -I tools/skin_recolor.py vanguard_regalia 28:70 0.08:0.75 0.45 44 0.72 1.0
import os, sys
import numpy as np
from PIL import Image

key = sys.argv[1]
h0, h1 = map(float, sys.argv[2].split(":")); s0, s1 = map(float, sys.argv[3].split(":"))
v0 = float(sys.argv[4]); hn = float(sys.argv[5]) / 360.0; sn = float(sys.argv[6]); mn = float(sys.argv[7])
gain = float(sys.argv[8]) if len(sys.argv) > 8 else 1.05; add = float(sys.argv[9]) / 255.0 if len(sys.argv) > 9 else 0.0
vmax = float(sys.argv[10]) if len(sys.argv) > 10 else 1.01
wdir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "game", "assets", "weapons")
pa = os.path.join(wdir, key + "_a.png"); po = os.path.join(wdir, key + "_orm.png")
hsv = np.asarray(Image.open(pa).convert("RGB").convert("HSV")).astype(np.float32) / 255.0
h, s, v = hsv[..., 0] * 360.0, hsv[..., 1], hsv[..., 2]
m = (h >= h0) & (h <= h1) & (s >= s0) & (s <= s1) & (v >= v0) & (v <= vmax)
hsv[..., 0] = np.where(m & (hn >= 0), hn, hsv[..., 0])
hsv[..., 1] = np.where(m & (sn >= 0), np.maximum(s, sn), s)
hsv[..., 2] = np.where(m, np.clip(v * gain + add, 0, 1), v)
Image.fromarray((hsv * 255 + 0.5).astype(np.uint8), "HSV").convert("RGB").save(pa, optimize=True)
orm = np.asarray(Image.open(po).convert("RGB")).astype(np.float32) / 255.0
mo = np.asarray(Image.fromarray(m.astype(np.uint8) * 255).resize(orm.shape[1::-1], Image.BILINEAR)).astype(np.float32) / 255.0
orm[..., 2] = orm[..., 2] * (1 - mo) + mn * mo
orm[..., 1] = orm[..., 1] * (1 - mo) + np.minimum(orm[..., 1], 0.3) * mo
Image.fromarray((orm * 255 + 0.5).astype(np.uint8)).save(po, optimize=True)
print("ok", key, "%.1f%% recolorido" % (m.mean() * 100))
