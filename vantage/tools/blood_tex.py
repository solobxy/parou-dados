# Manchas de sangue para os impactos (procedurais, originais): blood_splat_1..3.png (mancha na parede/chão)
# e blood_drop.png (gota para as partículas). python3 tools/blood_tex.py
import os, random, math
import numpy as np
from PIL import Image, ImageFilter
dst = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "game", "assets", "fx")
S = 256
def splat(seed):
    rnd = random.Random(seed)
    a = np.zeros((S, S), np.float32)
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    c = S / 2
    # núcleo irregular: soma de círculos
    for _ in range(14):
        r = rnd.uniform(18, 42); ox = rnd.gauss(0, 14); oy = rnd.gauss(0, 14)
        a = np.maximum(a, (r - np.hypot(xx - c - ox, yy - c - oy)) / 6.0)
    # salpicos: gotas em raios, maiores perto do centro, com rasto
    for _ in range(rnd.randint(9, 14)):
        ang = rnd.uniform(0, math.tau); d0 = rnd.uniform(40, 70)
        for k in range(rnd.randint(2, 5)):
            d = d0 + k * rnd.uniform(14, 26); r = max(2.0, 10 - k * 2.2 + rnd.uniform(-1, 1))
            px = c + math.cos(ang) * d; py = c + math.sin(ang) * d
            if d > S / 2 - 8: break
            a = np.maximum(a, (r - np.hypot(xx - px, yy - py)) / 2.0)
    a = np.clip(a, 0, 1)
    img = Image.fromarray((a * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.2))
    al = np.asarray(img).astype(np.float32) / 255
    # cor: vermelho escuro, mais escuro no meio (sangue espesso), bordas um pouco mais claras
    core = np.clip(1 - np.hypot(xx - c, yy - c) / (S * 0.35), 0, 1)
    r = 0.42 - 0.18 * core; g = 0.03 + 0.01 * (1 - core); b = 0.03
    rgb = np.stack([r * np.ones_like(al), g * np.ones_like(al), b * np.ones_like(al)], 2)
    out = np.concatenate([rgb, (al * 0.95)[..., None]], 2)
    return Image.fromarray((out * 255).astype(np.uint8), "RGBA")
for i in range(3):
    splat(11 + i * 7).save(os.path.join(dst, "blood_splat_%d.png" % (i + 1)), optimize=True)
# gota: círculo suave
yy, xx = np.mgrid[0:64, 0:64].astype(np.float32)
al = np.clip((26 - np.hypot(xx - 32, yy - 32)) / 6, 0, 1)
out = np.stack([0.55 * np.ones_like(al), 0.04 * np.ones_like(al), 0.04 * np.ones_like(al), al], 2)
Image.fromarray((out * 255).astype(np.uint8), "RGBA").save(os.path.join(dst, "blood_drop.png"), optimize=True)
print("OK")
