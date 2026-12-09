# Marcas de bala (procedurais, originais): bullet_hole_1..3.png. Buraco escuro ao meio, rebordo lascado claro (lê-se em
# paredes escuras), fissuras finas e um halo de pó. Também tracer_trail.png (rasto do traçante: risco fino e suave,
# mais forte do lado do alvo). python3 tools/bullet_hole_tex.py
import os, random, math
import numpy as np
from PIL import Image, ImageFilter, ImageDraw

dst = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "game", "assets", "fx")
S = 256
C = S / 2


def ang_noise(rnd, n=7):
    # ruído só do ângulo (bordas irregulares): soma de senos com fases ao calhas
    k = [(rnd.randint(2, 11), rnd.uniform(0, math.tau), rnd.uniform(0.3, 1.0)) for _ in range(n)]
    tot = sum(a for _, _, a in k)
    return lambda th: sum(a * np.sin(f * th + p) for f, p, a in k) / tot


def hole(seed):
    rnd = random.Random(seed)
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    dx, dy = xx - C, yy - C
    r = np.hypot(dx, dy) / C           # 0 no centro, 1 na borda do quadrado
    th = np.arctan2(dy, dx)
    n1, n2 = ang_noise(rnd), ang_noise(rnd, 9)
    r_hole = 0.29 + 0.045 * n1(th)     # buraco
    r_rim = 0.56 + 0.11 * n2(th)       # rebordo lascado
    # camadas: cor (rgb) e alfa
    rgb = np.zeros((S, S, 3), np.float32)
    al = np.zeros((S, S), np.float32)
    # halo de pó (escuro, fraco)
    halo = np.clip(1.0 - (r - r_rim) / 0.3, 0, 1) * (r > r_rim)
    rgb[:] = (0.16, 0.15, 0.14)
    al = np.maximum(al, halo * 0.28)
    # rebordo: claro por fora, a escurecer para dentro (sombra da cratera)
    rim = (r <= r_rim) & (r > r_hole)
    u = np.clip((r - r_hole) / np.maximum(1e-3, r_rim - r_hole), 0, 1)
    grain = np.asarray(Image.effect_noise((S, S), 40).filter(ImageFilter.GaussianBlur(0.8))).astype(np.float32) / 255.0
    light = (0.30 + 0.48 * u ** 0.6) * (0.85 + 0.3 * (grain - 0.5))
    for c, tint in enumerate((1.0, 0.97, 0.92)):
        rgb[..., c] = np.where(rim, light * tint, rgb[..., c])
    al = np.where(rim, 0.92 - 0.12 * u, al)
    # buraco: quase preto, opaco
    inner = r <= r_hole
    rgb[inner] = (0.025, 0.022, 0.02)
    al = np.where(inner, 1.0, al)
    img = Image.fromarray((np.concatenate([np.clip(rgb, 0, 1), al[..., None]], 2) * 255).astype(np.uint8), "RGBA")
    # fissuras: linhas finas escuras a sair do rebordo, com uma linha clara ao lado (luz na aresta)
    d = ImageDraw.Draw(img)
    for _ in range(rnd.randint(3, 5)):
        a = rnd.uniform(0, math.tau)
        rr = 0.55 * C
        pts = [(C + math.cos(a) * rr, C + math.sin(a) * rr)]
        for k in range(rnd.randint(2, 4)):
            a += rnd.uniform(-0.22, 0.22)
            rr += rnd.uniform(9, 14)
            if rr > 0.97 * C: break
            pts.append((C + math.cos(a) * rr, C + math.sin(a) * rr))
        # fina e a afinar para a ponta
        for k in range(len(pts) - 1):
            w = 3 if k == 0 else 2
            d.line([pts[k], pts[k + 1]], fill=(20, 18, 16, 210 - 40 * k), width=w)
    # lascas: pequenos pedaços claros soltos à volta do rebordo
    for _ in range(rnd.randint(5, 9)):
        a = rnd.uniform(0, math.tau); rr = rnd.uniform(0.66, 0.86) * C; s2 = rnd.uniform(2.5, 5.0)
        x, y = C + math.cos(a) * rr, C + math.sin(a) * rr
        d.ellipse([x - s2, y - s2, x + s2, y + s2], fill=(170, 164, 154, 170))
    img = img.filter(ImageFilter.GaussianBlur(0.6))
    return img


for i in range(3):
    hole(31 + i * 13).save(os.path.join(dst, "bullet_hole_%d.png" % (i + 1)), optimize=True)
# rasto do traçante: 32x256, gaussiana estreita na largura; ao longo (v=0 é o lado do alvo) vai de 1 a 0,25
yy, xx = np.mgrid[0:256, 0:32].astype(np.float32)
across = np.exp(-((xx - 15.5) / 2.2) ** 2) + 0.25 * np.exp(-((xx - 15.5) / 6.0) ** 2)
along = 0.25 + 0.75 * (1.0 - yy / 255.0) ** 1.4
ends = np.clip(yy / 10.0, 0, 1) * np.clip((255 - yy) / 24.0, 0, 1)
al = np.clip(across * along * ends, 0, 1)
out = np.stack([np.ones_like(al), np.ones_like(al), np.ones_like(al), al], 2)
Image.fromarray((out * 255).astype(np.uint8), "RGBA").save(os.path.join(dst, "tracer_trail.png"), optimize=True)
print("OK")
