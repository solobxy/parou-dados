#!/usr/bin/env python3
"""VANTAGE - gerador do mapa VERGE (greybox). Fonte única do mapa: escreve game/data/map_verge.json
e uma vista de cima em tools/out/verge.png para rever o desenho.

Coordenadas: metros, Y para cima, +X leste, +Z sul (os defensores nascem a norte, Z negativo).
O mapa é desenhado como espaços abertos (retângulos) numa grelha de 1 m; tudo o resto vira parede.
Depois juntam-se as células em caixas (greedy) para o servidor (colisão, tiros) e o cliente (desenho).
"""
import json, os, sys

X0, X1, Z0, Z1 = -46, 46, -42, 42
WALL_H = 6.0
EDGE_H = 9.0

# materiais (o cliente dá cor/brilho a cada um)
M_FLOOR, M_WALL, M_TRIM, M_CRATE, M_METAL, M_SITE_A, M_SITE_B, M_ATK, M_DEF, M_PLAT, M_MID = range(11)

# zonas abertas: (nome, x0, z0, x1, z1, material do chão)  — ordem importa (a primeira ganha o chão)
OPEN = [
    ("Attacker Spawn", -10, 26, 10, 38, M_ATK),
    ("Defender Spawn", -12, -40, 12, -29, M_DEF),
    ("A Site", -42, -27, -16, -5, M_SITE_A),
    ("B Site", 16, -25, 42, -2, M_SITE_B),
    ("A Lobby", -40, 3, -26, 13, M_FLOOR),
    ("A Main", -37, -5, -30, 3, M_FLOOR),
    ("A Main", -37, 13, -30, 31, M_FLOOR),
    ("Attacker Side A", -37, 25, -10, 31, M_FLOOR),
    ("B Lobby", 26, 6, 40, 15, M_FLOOR),
    ("B Main", 31, -2, 38, 6, M_FLOOR),
    ("B Main", 31, 15, 38, 31, M_FLOOR),
    ("Attacker Side B", 10, 25, 38, 31, M_FLOOR),
    ("Mid", -9, -17, 9, 13, M_MID),
    ("Mid Bottom", -4, 13, 4, 26, M_FLOOR),
    ("Mid Top", -4, -29, 4, -17, M_FLOOR),
    ("A Link", -16, -17, -9, -11, M_FLOOR),
    ("B Link", 9, -5, 16, 1, M_FLOOR),
    ("A Rotate", -28, -36, -12, -29, M_FLOOR),
    ("A Door", -26, -29, -20, -27, M_FLOOR),
    ("B Rotate", 12, -36, 26, -29, M_FLOOR),
    ("B Door", 16, -29, 22, -25, M_FLOOR),
    ("Mid Window", -16, 2, -9, 6, M_FLOOR),   # beco de mid para A lobby (curto, fechado ao fundo)
    ("Mid Window", -26, 2, -16, 5, M_FLOOR),
]

boxes = []   # [x0,y0,z0,x1,y1,z1,mat]
def box(x0, y0, z0, x1, y1, z1, m):
    boxes.append([round(min(x0, x1), 3), round(min(y0, y1), 3), round(min(z0, z1), 3),
                  round(max(x0, x1), 3), round(max(y0, y1), 3), round(max(z0, z1), 3), m])

# grelha de 1 m: zona aberta (índice em OPEN) ou -1
W, D = X1 - X0, Z1 - Z0
grid = [[-1] * W for _ in range(D)]
for i, (_, x0, z0, x1, z1, _m) in enumerate(OPEN):
    for z in range(z0, z1):
        for x in range(x0, x1):
            if grid[z - Z0][x - X0] == -1:
                grid[z - Z0][x - X0] = i

def greedy(pred):
    """junta células que cumprem pred(x,z) em retângulos máximos (linhas primeiro)"""
    used = [[False] * W for _ in range(D)]
    out = []
    for gz in range(D):
        for gx in range(W):
            if used[gz][gx] or not pred(gx, gz):
                continue
            w = 1
            while gx + w < W and not used[gz][gx + w] and pred(gx + w, gz):
                w += 1
            h = 1
            while gz + h < D and all((not used[gz + h][gx + k]) and pred(gx + k, gz + h) for k in range(w)):
                h += 1
            for dz in range(h):
                for dx in range(w):
                    used[gz + dz][gx + dx] = True
            out.append((gx + X0, gz + Z0, gx + X0 + w, gz + Z0 + h))
    return out

# paredes: o que não é aberto. Junto à borda são mais altas.
for (x0, z0, x1, z1) in greedy(lambda gx, gz: grid[gz][gx] == -1):
    edge = x0 == X0 or z0 == Z0 or x1 == X1 or z1 == Z1
    box(x0, 0, z0, x1, EDGE_H if edge else WALL_H, z1, M_WALL)
# chão: uma laje por zona/material
for i, o in enumerate(OPEN):
    for (x0, z0, x1, z1) in greedy(lambda gx, gz, i=i: grid[gz][gx] == i):
        box(x0, -1, z0, x1, 0, z1, o[5])

def crate(cx, cz, sx, sz, h, m=M_CRATE, y=0.0):
    box(cx - sx / 2, y, cz - sz / 2, cx + sx / 2, y + h, cz + sz / 2, m)

def stairs(x0, z0, x1, z1, top, axis, step_h=0.2, m=M_PLAT):
    """escada maciça de (x0,z0) a (x1,z1); sobe ao longo de 'axis' ('+x','-x','+z','-z') até 'top'."""
    n = int(round(top / step_h))
    for k in range(n):
        h = (k + 1) * step_h
        f = k / n
        if axis == '+x':   box(x0 + (x1 - x0) * f, 0, z0, x1, h, z1, m)
        elif axis == '-x': box(x0, 0, z0, x1 - (x1 - x0) * f, h, z1, m)
        elif axis == '+z': box(x0, 0, z0 + (z1 - z0) * f, x1, h, z1, m)
        else:              box(x0, 0, z0, x1, h, z1 - (z1 - z0) * f, m)

# ---------------- A SITE ----------------
# Heaven: plataforma a 2.6 m no canto noroeste, escada para leste, parapeito com aberturas
PLAT = 2.6
box(-42, 0, -27, -31, PLAT, -20, M_PLAT)
stairs(-31, -27, -25.6, -24, PLAT, '-x')            # sobe para oeste até à plataforma
box(-42, PLAT, -20.3, -36, PLAT + 1.0, -20, M_TRIM)  # parapeito (deixa abertura -36..-33)
box(-33, PLAT, -20.3, -31, PLAT + 1.0, -20, M_TRIM)
# cobertura no site
crate(-28, -14, 2.4, 2.4, 2.0)                      # "default" (caixa grande)
crate(-28, -14, 1.2, 1.2, 1.0, M_CRATE, 2.0)        # caixa em cima (espreitar por cima)
crate(-21, -19, 2.0, 2.0, 1.0)                       # caixa baixa (agachar)
crate(-21.5, -9, 1.6, 3.2, 1.6, M_METAL)            # barreira junto a A main
crate(-38, -9.5, 2.2, 2.2, 2.2)                      # canto de A main
crate(-35, -14.5, 1.2, 1.2, 1.0)                     # caixa pequena (salto)
box(-17.6, 0, -24, -16, 2.4, -21, M_METAL)           # pilar perto de A link
# ---------------- B SITE ----------------
crate(28, -14, 3.0, 3.0, 2.2)                        # caixa grande central
crate(30.3, -14.6, 1.6, 1.6, 1.0)                    # degrau para subir à caixa
crate(21, -8, 2.0, 2.0, 1.0)                         # caixa baixa à entrada do link
crate(36.5, -20.5, 2.6, 3.2, 2.4, M_METAL)           # canto de trás
box(16, 0, -14.5, 18.5, 3.0, -12.5, M_METAL)         # pilar (B link)
crate(36, -5, 2.0, 2.0, 1.6)                         # entrada de B main
# plataforma baixa em B (1 m) junto à parede de trás, com degraus
box(23, 0, -25, 31, 1.0, -22, M_PLAT)
stairs(31, -25, 33.4, -22, 1.0, '-x')
# ---------------- MID ----------------
crate(0, -2, 2.6, 2.6, 2.0)                          # caixa de mid
crate(-1.6, 6, 1.2, 1.2, 1.0)
box(5.5, 0, -12, 7.5, 3.2, -10, M_METAL)             # pilar em mid top
crate(-6.5, -14.5, 1.6, 1.6, 1.0)
box(-9, 0, 9.5, -6, 1.2, 13, M_TRIM)                 # muro baixo em mid bottom
# ---------------- MAINS / LOBBIES ----------------
crate(-33, 7, 2.0, 2.0, 1.6)                         # A lobby
crate(-28.5, 11, 1.2, 1.2, 1.0)
crate(33, 10, 2.0, 2.0, 1.0)                         # B lobby
crate(38, 13.4, 1.6, 1.6, 2.0)
crate(-33.5, 20, 1.4, 1.4, 1.0)                      # A main longa
crate(34.5, 22, 1.4, 1.4, 1.0)                       # B main longa
# spawns: caixas de cobertura baixas
crate(-6, 31, 2.0, 1.2, 1.0, M_METAL)
crate(6, 31, 2.0, 1.2, 1.0, M_METAL)
crate(-7, -34, 2.0, 1.2, 1.0, M_METAL)
crate(7, -34, 2.0, 1.2, 1.0, M_METAL)

meta = {
    "name": "VERGE",
    "bounds": [X0, Z0, X1, Z1],
    "spawns": {
        "atk": [[-6, 0, 35, 0], [-2, 0, 35, 0], [2, 0, 35, 0], [6, 0, 35, 0], [0, 0, 37, 0]],   # x, y, z, yaw (0 = olhar para -Z, norte)
        "def": [[-6, 0, -37, 3.14159], [-2, 0, -37, 3.14159], [2, 0, -37, 3.14159], [6, 0, -37, 3.14159], [0, 0, -39, 3.14159]],
    },
    "buy": {"atk": [-10, 26, 10, 38], "def": [-12, -40, 12, -29]},
    "sites": {"A": [-41, -26, -17, -6], "B": [17, -24, 41, -3]},
    "orbs": [[-12.5, 0, 4], [12.5, 0, -2]],
    "zones": [[o[0], o[1], o[2], o[3], o[4]] for o in OPEN],
}

out = {"version": 1, "meta": meta, "boxes": boxes}
here = os.path.dirname(os.path.abspath(__file__))
dst = os.path.join(here, "..", "game", "data", "map_verge.json")
with open(dst, "w") as f:
    json.dump(out, f, separators=(",", ":"))
print(f"{len(boxes)} caixas -> {os.path.relpath(dst)}")

# vista de cima (para rever o desenho)
try:
    from PIL import Image, ImageDraw
    S = 10
    img = Image.new("RGB", (W * S, D * S), (20, 22, 26))
    dr = ImageDraw.Draw(img)
    cols = {M_FLOOR: (92, 96, 104), M_SITE_A: (120, 92, 92), M_SITE_B: (92, 104, 128), M_ATK: (128, 80, 80),
            M_DEF: (80, 110, 128), M_MID: (100, 100, 92), M_PLAT: (150, 150, 120), M_CRATE: (170, 130, 80),
            M_METAL: (120, 140, 160), M_TRIM: (200, 200, 200), M_WALL: (40, 42, 48)}
    for b in sorted(boxes, key=lambda b: b[4]):
        x0, y0, z0, x1, y1, z1, m = b
        if m == M_WALL:
            continue
        dr.rectangle([(x0 - X0) * S, (z0 - Z0) * S, (x1 - X0) * S - 1, (z1 - Z0) * S - 1], fill=cols.get(m, (255, 0, 255)))
    for name, x0, z0, x1, z1, _ in OPEN:
        dr.text(((x0 - X0) * S + 4, (z0 - Z0) * S + 3), name, fill=(255, 255, 255))
    for team, pts in meta["spawns"].items():
        for p in pts:
            dr.ellipse([(p[0] - X0) * S - 4, (p[2] - Z0) * S - 4, (p[0] - X0) * S + 4, (p[2] - Z0) * S + 4],
                       fill=(255, 80, 80) if team == "atk" else (80, 200, 255))
    os.makedirs(os.path.join(here, "out"), exist_ok=True)
    img.save(os.path.join(here, "out", "verge.png"))
except ImportError:
    pass
