#!/usr/bin/env python3
"""TURF - mapa KILN (olaria / fábrica de tijolo). Planta própria, desenhada de raiz nesta grelha: não decalca nenhum
mapa do Valorant nem do CS. Segue docs/map_design.md (2 sites, 3 caminhos, meio ligado aos dois sites, rotação segura
dos defensores pelo spawn).

Pergunta de desenho (gancho do mapa): QUEM MANDA NO GANTRY? Um passadiço de carga a 2,8 m (o Gantry) liga o site A ao
site B por cima do meio (Drying Yard). É a rotação rápida dos defensores (~10 s contra ~12 s pelo spawn), mas está
virado para o meio e tem uma escada no centro: quem ganha o meio pode cortar essa rotação ou subir ao Gantry e entrar
por cima em qualquer site. O meio vale a pena para os dois lados por causa do Gantry; não há portas (não respondem a
esta pergunta).

Coordenadas: metros, Y para cima, +X leste, +Z sul. Defensores a norte (Z negativo), atacantes a sul.
O mapa é pintado numa grelha de 0,5 m (parede, chão a um nível, bloco maciço com topo, degraus); depois as células
iguais juntam-se em caixas (greedy). As caixas nunca se sobrepõem (verificado no fim): sem faces sobrepostas (z-fighting).

Uso: python3 tools/gen_map_kiln.py   -> game/data/map_kiln.json e tools/out/kiln.png (vista de cima)
"""
import json, math, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from map_scale import escalar

# escala horizontal à saída (tools/map_scale.py): a planta é desenhada nas medidas originais e encolhida em X e Z
# para a escala do Valorant (13/12), tirando colunas e filas repetidas; as alturas e os detalhes não mudam
ESCALA = 0.72

RES = 0.5
X0, X1, Z0, Z1 = -62.0, 62.0, -78.0, 40.0
NX, NZ = int((X1 - X0) / RES), int((Z1 - Z0) / RES)
WALL_H, EDGE_H = 6.5, 9.0
DOCK = 1.2        # site B: cais de carga elevado (site alto); o A fica ao nível do chão (site baixo)
GANTRY = 2.8      # passadiço (abaixo dos 3,2 m que a grelha dos bots aceita como chão)
CAP = 0.15        # tábuas por cima dos blocos com tampa

M_FLOOR, M_WALL, M_TRIM, M_CRATE, M_METAL, M_SITE_A, M_SITE_B, M_ATK, M_DEF, M_PLAT, M_MID = range(11)
FLOOR_MATS = {M_FLOOR, M_SITE_A, M_SITE_B, M_ATK, M_DEF, M_MID}

# célula: ('W', altura) parede | ('F', nível, material) chão | ('S', topo, material, tampa) bloco maciço/degrau
grid = [[('W', WALL_H) for _ in range(NX)] for _ in range(NZ)]


def ci(x): return int(round((x - X0) / RES))
def cj(z): return int(round((z - Z0) / RES))
def cx(i): return X0 + i * RES
def cz(j): return Z0 + j * RES


def paint(x0, z0, x1, z1, cell):
    for j in range(cj(z0), cj(z1)):
        for i in range(ci(x0), ci(x1)):
            grid[j][i] = cell


def floor(x0, z0, x1, z1, mat=M_FLOOR, lvl=0.0): paint(x0, z0, x1, z1, ('F', lvl, mat))
def wall(x0, z0, x1, z1, h=WALL_H): paint(x0, z0, x1, z1, ('W', h))
def solid(x0, z0, x1, z1, top, mat=M_TRIM, cap=None): paint(x0, z0, x1, z1, ('S', top, mat, cap))


def stairs(x0, z0, x1, z1, lo, hi, axis, n, mat=M_PLAT):
    """n degraus de lo a hi (exclusivo dos dois) ao longo de axis ('+x' sobe para +X, etc.) dentro do retângulo."""
    L = (x1 - x0) if axis in ('+x', '-x') else (z1 - z0)
    d = L / n
    assert abs(d / RES - round(d / RES)) < 1e-6, f"degraus de {d} m não caem na grelha de {RES} m"
    for k in range(n):
        top = round(lo + (hi - lo) * (k + 1) / (n + 1), 3)
        if axis == '+x': solid(x0 + k * d, z0, x0 + (k + 1) * d, z1, top, mat)
        elif axis == '-x': solid(x1 - (k + 1) * d, z0, x1 - k * d, z1, top, mat)
        elif axis == '+z': solid(x0, z0 + k * d, x1, z0 + (k + 1) * d, top, mat)
        else: solid(x0, z1 - (k + 1) * d, x1, z1 - k * d, top, mat)


# ============================================================ PLANTA
# --- spawns ---
floor(-11, -74, 11, -62, M_DEF)                 # Defender Spawn (Furnace Hall)
floor(-12, 22, 12, 36, M_ATK)                   # Attacker Spawn (Quarry Gate)
# --- rotação segura dos defensores (pelos lados do spawn) ---
floor(-34, -71, -11, -63)                       # A Flue
floor(-34, -63, -30, -60)                       #   porta para o site A
floor(11, -71, 34, -63)                         # B Flue
floor(30, -63, 34, -60)                         #   porta para o cais B (escada)
# --- sites ---
floor(-58, -60, -30, -28, M_SITE_A)             # A Site (baixo): pátio do forno
floor(30, -60, 58, -28, M_SITE_B, DOCK)         # B Site: cais de carga a 1,2 m (alto)
# --- meio ---
floor(-18, -42, 18, -16, M_MID)                 # Drying Yard
floor(5, 8, 12, 22)                             # Mid Gate (sai do spawn atacante a leste do centro)...
floor(-3, 2, 12, 8)                             #   ...vira a oeste (sem linha reta do Gantry para o spawn)...
floor(-3, -16, 3, 2)                            #   ...e entra no meio pelo centro
# --- ligações do meio aos sites ---
floor(-34, -28, -18, -20)                       # Glaze Room (meio -> A)
floor(18, -28, 34, -20)                         # Press Room (meio -> B)
# --- caminho A: pátios em escada (curvas que partem as linhas de vista) ---
floor(-30, 24, -12, 34)                         # Clay Yard (lobby A)
floor(-40, 4, -24, 26)                          # Kiln Row
floor(-50, -28, -36, 8)                         # Brick Lane
# --- caminho B: corredor comprido e direito ao longo da linha férrea (linha de vista longa) ---
floor(12, 24, 40, 34)                           # Pallets (lobby B)
floor(38, -28, 48, 30)                          # Rail Cut

# --- estreitamentos (chokes) antes de cada entrada ---
wall(-50, -28, -45, -22)                        # Brick Lane fica com 9 m e depois 4 m à entrada do A
wall(-40, -28, -36, -22)
wall(43, -28, 48, -22)                          # Rail Cut: entrada do B com 5 m (x 38..43)
wall(-18, -42, -14, -36)                        # cantos do meio junto ao Gantry (abrigam a escada)
wall(14, -42, 18, -36)

# --- Gantry: passadiço maciço (betão com tábuas) por cima da frente norte do meio ---
solid(-30, -46, 30, -42, GANTRY, M_TRIM, M_PLAT)
# parapeito do lado do meio (1 m), com aberturas para espreitar e para a escada do centro
for a, b in ((-30, -20), (-12, -2.5), (2.5, 12), (20, 30)):
    solid(a, -42.5, b, -42, GANTRY + 1.0, M_TRIM)
# tremonha a meio do Gantry (cobertura de quem sobe pela escada do centro), metade norte
solid(-1.5, -46, 1.5, -44.5, GANTRY + 1.8, M_METAL)
# escada do meio para o Gantry (sobe para norte)
stairs(-2, -42, 2, -36, 0.0, GANTRY, '-z', 6)
# escadas nas pontas: para o chão do site A e para o cais do B
stairs(-33, -46, -30, -42, 0.0, GANTRY, '+x', 6)   # degraus de 0,5 m (escada íngreme de fábrica)
stairs(30, -46, 31.5, -42, DOCK, GANTRY, '-x', 3)
# --- acessos ao cais B (sobe 1,2 m) ---
stairs(30, -63, 34, -60, 0.0, DOCK, '+z', 3)    # B Flue -> cais
stairs(30, -28, 34, -26, 0.0, DOCK, '-z', 2)    # Press Room -> cais
stairs(38, -28, 43, -26, 0.0, DOCK, '-z', 2)    # Rail Cut -> cais

# --- edifícios mais altos (silhueta): Kiln Hall entre o spawn e o Gantry ---
wall(-30, -62, 30, -46, 8.0)

# bordas do mapa mais altas
for j in range(NZ):
    for i in range(NX):
        if grid[j][i][0] == 'W' and (i < 2 or j < 2 or i >= NX - 2 or j >= NZ - 2):
            grid[j][i] = ('W', EDGE_H)

# remate de betão na beira do cais (o chão não desenha os lados): célula do cais com vizinho mais baixo
def top_of(c):
    return c[1] if c[0] in ('F', 'S') else None
rim = []
for j in range(NZ):
    for i in range(NX):
        c = grid[j][i]
        if c[0] != 'F' or c[1] <= 0: continue
        for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            ii, jj = i + di, j + dj
            if 0 <= ii < NX and 0 <= jj < NZ:
                t = top_of(grid[jj][ii])
                if t is not None and t < c[1] - 0.01 and not (grid[jj][ii][0] == 'S' and grid[jj][ii][2] == M_PLAT):
                    rim.append((i, j, c[1])); break
for i, j, t in rim: grid[j][i] = ('S', t, M_TRIM, None)

# ============================================================ caixas
boxes = []
def box(x0, y0, z0, x1, y1, z1, m):
    boxes.append([round(x0, 3), round(y0, 3), round(z0, 3), round(x1, 3), round(y1, 3), round(z1, 3), m])


def greedy(key):
    used = [[False] * NX for _ in range(NZ)]
    out = {}
    for j in range(NZ):
        for i in range(NX):
            if used[j][i]: continue
            k = key(grid[j][i])
            if k is None: continue
            w = 1
            while i + w < NX and not used[j][i + w] and key(grid[j][i + w]) == k: w += 1
            h = 1
            while j + h < NZ and all(not used[j + h][i + q] and key(grid[j + h][i + q]) == k for q in range(w)): h += 1
            for dj in range(h):
                for di in range(w): used[j + dj][i + di] = True
            out.setdefault(k, []).append((cx(i), cz(j), cx(i + w), cz(j + h)))
    return out


for k, rects in greedy(lambda c: c).items():
    for (a, b, c, d) in rects:
        if k[0] == 'W': box(a, 0, b, c, k[1], d, M_WALL)
        elif k[0] == 'F': box(a, -1, b, c, k[1], d, k[2])
        else:
            top, mat, cap = k[1], k[2], k[3]
            if cap is None: box(a, -1, b, c, top, d, mat)
            else:
                box(a, -1, b, c, top - CAP, d, mat)
                box(a, top - CAP, b, c, top, d, cap)


def level_at(x, z):
    c = grid[cj(z)][ci(x)]
    return c[1] if c[0] == 'F' else None


def crate(x, z, sx, sz, h, m=M_CRATE, y=None):
    """caixa de cobertura pousada no chão (verifica que está toda em cima de chão do mesmo nível)"""
    x0, x1, z0, z1 = x - sx / 2, x + sx / 2, z - sz / 2, z + sz / 2
    lv = level_at(x, z) if y is None else y
    if y is None:
        for j in range(cj(z0), cj(z1)):
            for i in range(ci(x0), ci(x1)):
                c = grid[j][i]
                assert c[0] == 'F' and abs(c[1] - lv) < 1e-6, f"caixa fora do chão em ({x}, {z})"
    box(x0, lv, z0, x1, lv + h, z1, m)
    return lv + h


# ---------------- A SITE (baixo): o forno (marco) e a chaminé ----------------
crate(-45, -48, 6.0, 4.0, 3.0, M_TRIM)          # Kiln: forno de tijolo, cobertura grande no meio do site
crate(-45, -50.75, 1.6, 1.5, 1.0, M_METAL)      # boca do forno (tampa de ferro, espreita-se por cima)
crate(-55.5, -57.5, 2.0, 2.0, 16.0, M_WALL)     # Chimney: chaminé de 16 m no canto (vê-se de todo o mapa)
crate(-38, -56, 2.2, 2.2, 1.6)                  # paletes (canto da porta do A Flue)
crate(-38, -54.3, 1.2, 1.2, 1.0)
crate(-53, -36, 2.4, 2.4, 2.2, M_METAL)         # Ash Pit: cinzeiro de ferro (saída do Brick Lane)
crate(-35, -32, 1.8, 1.8, 1.0)                  # junto à entrada do Glaze Room
crate(-46, -38.5, 1.4, 1.4, 1.0)
# ---------------- B SITE (alto, cais) ----------------
crate(46, -48, 6.0, 2.4, 2.6, M_METAL)          # Container no cais
crate(41.5, -45.5, 1.6, 1.6, 1.0)
crate(54, -56, 2.4, 2.4, 2.2)                   # paletes no canto
crate(54, -53.6, 1.2, 1.2, 1.0)
crate(37, -57, 1.6, 1.6, 1.6)                   # junto à escada do B Flue
crate(46.5, -33, 1.8, 1.8, 1.0)                 # Dock Edge (por cima do Rail Cut)
crate(36.5, -33.5, 1.4, 2.6, 1.6, M_METAL)      # carrinho de carga junto ao Press Room
# ---------------- MEIO ----------------
crate(-8, -28, 3.2, 1.0, 1.8, M_CRATE)          # Racks: estendais de tijolo cru (cobertura alta e fina)
crate(8, -23, 3.2, 1.0, 1.8, M_CRATE)
crate(-1, -21, 2.0, 2.0, 1.0)                   # paletes no centro
crate(10.5, -38, 1.6, 1.6, 1.0)                 # pé da escada (lado B)
crate(-10.5, -34, 1.6, 1.6, 1.6, M_METAL)
crate(8.5, 15, 1.4, 1.4, 1.0)                   # Mid Gate
crate(1.5, -4, 1.4, 1.4, 1.6, M_METAL)
# ---------------- CAMINHOS ----------------
crate(-22, 28, 2.0, 2.0, 1.6)                   # Clay Yard
crate(-27, 31.5, 1.4, 1.4, 1.0)
crate(-30, 14, 2.4, 1.6, 1.6, M_METAL)          # Kiln Row
crate(-37, 9, 1.4, 1.4, 1.0)
crate(-43, -6, 1.8, 1.8, 1.0)                   # Brick Lane
crate(-38.2, -16, 1.4, 1.4, 1.6, M_METAL)
crate(24, 26, 2.0, 2.0, 1.0)                    # Pallets
crate(31, 31, 2.4, 1.6, 1.6)
crate(45.5, 12, 1.6, 3.0, 1.6, M_METAL)         # Rail Cut (vagonetes)
crate(40.5, -8, 1.6, 3.0, 1.6, M_METAL)
crate(-27, -24, 1.4, 1.4, 1.0)                  # Glaze Room
crate(24, -25, 1.6, 1.6, 1.6, M_METAL)          # Press Room (prensa)
# spawns: cobertura baixa
crate(-6, 24, 2.0, 1.2, 1.0, M_METAL)
crate(6, 24, 2.0, 1.2, 1.0, M_METAL)
crate(-7, -64, 2.0, 1.2, 1.0, M_METAL)
crate(7, -64, 2.0, 1.2, 1.0, M_METAL)

# ---------------- verificação: nenhuma sobreposição de volumes ----------------
def overlap(a, b):
    return all(a[k] < b[k + 3] - 1e-6 and b[k] < a[k + 3] - 1e-6 for k in range(3))
bad = [(i, j) for i in range(len(boxes)) for j in range(i + 1, len(boxes)) if overlap(boxes[i], boxes[j])]
if bad:
    for i, j in bad[:10]: print("SOBREPOSTAS", boxes[i], boxes[j])
    sys.exit(1)

# ============================================================ meta
def ctr(r): return [round((r[0] + r[2]) / 2, 2), round((r[1] + r[3]) / 2, 2)]
CALLOUTS = [
    ["Defender Spawn", 0, -68], ["Attacker Spawn", 0, 29],
    ["A Site", -46, -54], ["Kiln", -45, -44.5], ["Chimney", -52, -57], ["Ash Pit", -52, -32], ["A Flue", -22, -67],
    ["B Site", 46, -54], ["Container", 46, -44.5], ["Dock Edge", 42, -31], ["B Flue", 22, -67],
    ["Gantry", -12, -44], ["Gantry Stairs", 0, -34], ["Drying Yard", 0, -24], ["Racks", -8, -30], ["Mid Gate", 4, 5],
    ["Glaze Room", -27, -22], ["Press Room", 27, -22],
    ["Clay Yard", -20, 29], ["Kiln Row", -32, 18], ["Brick Lane", -43, -2], ["Pallets", 24, 29], ["Rail Cut", 43, 0],
]

def spawn_pts(c, yaw):
    return [[c[0] + ox, 0, c[1] + oz, round(yaw, 4)] for ox, oz in [(-4, -2), (4, -2), (-4, 2), (4, 2), (0, 0)]]

meta = {
    "name": "KILN",
    "theme": "kiln",
    "hook": "Who holds the Gantry? A 2.8 m loading gantry links A and B over the defender edge of mid. It is the defenders' "
            "fast rotation (about 8 s against 10.5 s through spawn) but it faces mid and has a stair in the middle, so "
            "taking mid lets attackers cut that rotation or climb up and enter either site from above. No doors.",
    "bounds": [X0, Z0, X1, Z1],
    "spawns": {"atk": spawn_pts((0, 29), 0.0), "def": spawn_pts((0, -68), math.pi)},
    "buy": {"atk": [-12, 22, 12, 36], "def": [-11, -74, 11, -62]},
    "sites": {"A": [-54, -56, -38, -40], "B": [38, -56, 54, -40]},
    "orbs": [[-32, 0, 16], [8, 0, -30]],
    "callouts": CALLOUTS,
    "heights": [{"id": "Gantry", "box": [-30, GANTRY - CAP, -46, 30, GANTRY, -42]}],
    "doors": [],
    "siteY": {"A": 0.0, "B": DOCK},     # altura do chão de cada site (destinos dos bots)
    # pontos dos bots (o servidor usa isto em vez dos nomes genéricos): [callout, dx, dz]
    "bots": {
        "A": {"entry": [["Brick Lane", 0, -16], ["Glaze Room", 0, 0]], "hold": [["A Site", 3, 4], ["Kiln", 0, -6], ["Ash Pit", 4, -4]], "look": "Brick Lane"},
        "B": {"entry": [["Rail Cut", -2, -20], ["Press Room", 0, 0]], "hold": [["B Site", -3, 4, DOCK], ["Container", 0, -5, DOCK], ["Dock Edge", 0, -4, DOCK]], "look": "Rail Cut"},
        "mid": {"hold": [["Gantry", 4, 0, GANTRY], ["Gantry", 22, 0, GANTRY]], "look": "Drying Yard"},
    },
}
out = {"version": 2, "meta": meta, "boxes": boxes}
here = os.path.dirname(os.path.abspath(__file__))
# MAP_OUT: escrever noutro sítio (variantes para medir o equilíbrio sem mexer em game/data)
dst = os.environ.get("MAP_OUT") or os.path.join(here, "..", "game", "data", "map_kiln.json")
json.dump(escalar(out, ESCALA), open(dst, "w"), separators=(",", ":"))
print(f"{len(boxes)} caixas, {X1 - X0:.0f} x {Z1 - Z0:.0f} m antes da escala -> {os.path.relpath(dst)}")

# ============================================================ vista de cima
try:
    from PIL import Image, ImageDraw
    S = 8
    img = Image.new("RGB", (int((X1 - X0) * S), int((Z1 - Z0) * S)), (24, 26, 30))
    dr = ImageDraw.Draw(img)
    cols = {M_FLOOR: (92, 96, 104), M_SITE_A: (150, 96, 80), M_SITE_B: (110, 118, 140), M_ATK: (130, 84, 84), M_DEF: (84, 112, 130),
            M_MID: (104, 104, 96), M_CRATE: (185, 140, 85), M_METAL: (120, 140, 160), M_TRIM: (170, 170, 165), M_PLAT: (200, 180, 120)}
    for b in sorted(boxes, key=lambda b: b[4]):
        if b[6] == M_WALL and b[4] < 10: continue
        col = cols.get(b[6], (60, 60, 60))
        k = 0.6 + 0.4 * min(1.0, max(0.0, b[4] / 3.0))
        col = tuple(int(c * k) for c in col)
        dr.rectangle([(b[0] - X0) * S, (b[2] - Z0) * S, (b[3] - X0) * S - 1, (b[5] - Z0) * S - 1], fill=col)
    for r in meta["sites"].values():
        dr.rectangle([(r[0] - X0) * S, (r[1] - Z0) * S, (r[2] - X0) * S, (r[3] - Z0) * S], outline=(255, 220, 0))
    for n, x, z in CALLOUTS: dr.text(((x - X0) * S - 20, (z - Z0) * S - 5), n, fill=(255, 255, 255))
    for t, pts in meta["spawns"].items():
        for p in pts: dr.ellipse([(p[0] - X0) * S - 4, (p[2] - Z0) * S - 4, (p[0] - X0) * S + 4, (p[2] - Z0) * S + 4], fill=(255, 80, 80) if t == "atk" else (80, 200, 255))
    os.makedirs(os.path.join(here, "out"), exist_ok=True)
    img.save(os.path.join(here, "out", "kiln.png"))
except ImportError:
    pass
