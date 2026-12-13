#!/usr/bin/env python3
"""TURF - mapa SALINA (salinas na cratera de um vulcão velho na ilha do Sal, Cabo Verde: o fundo da cratera cheio de
tanques de sal e de salmoura turquesa e rosa, montes de sal branco, o teleférico antigo que levava o sal por cima da
borda, a passagem cortada na rocha, casas pintadas de cores claras). Planta própria, desenhada de raiz nesta grelha:
não decalca nenhum mapa do Valorant nem do CS. Dois sites, três caminhos (docs/map_design.md).

Pergunta de desenho (gancho do mapa): SALTAS OU DÁS A VOLTA? O fundo da cratera (as salinas) fica 2,8 m abaixo da
borda. Da borda salta-se para baixo em qualquer sítio das beiras (depressa e a direito, sem dano), mas não se volta a
subir: só pelas Escadas do Sal (do meio para o A) e pela rampa do Corte (dos defensores). Saltar é rápido e compromete:
quem está em baixo não pode voltar atrás e é visto de cima. O B fica em baixo, nas salinas, entre montes de sal; o A
fica em cima, no terreiro da fábrica do sal. Os atacantes chegam ao meio (o Miradouro, Overlook) por cima e só descem às salinas a saltar
(West Drop para o Brine, East Drop em frente ao B): quem vai pelo meio fica lá em baixo até subir ao A pelas Escadas
do Sal ou entrar no B; quem quer ficar em cima dá a volta pelos caminhos de fora. Os defensores
descem ao B pelo Corte (rampa) ou saltam da estação do teleférico (Cableway) por cima do B. Sem portas nem teleportes.

Coordenadas: metros, Y para cima, +X leste, +Z sul. Defensores a norte (Z negativo), atacantes a sul.
A borda (quase todo o mapa) fica a 0 m e as salinas a -2,8 m (PAN): assim os topos das caixas na borda não confundem os
bots (a grelha deles prefere chão abaixo de 0,5 m) e nada fica suspenso por cima das salinas abaixo de 2 m.
O mapa é pintado numa grelha de 0,5 m; depois as células iguais juntam-se em caixas (greedy). As caixas nunca se
sobrepõem (verificado no fim). Todas as lajes e paredes descem até PAN - 1 (as faces das beiras ficam cheias).

Uso: python3 tools/gen_map_salina.py   -> game/data/map_salina.json e tools/out/salina.png (vista de cima)
"""
import json, math, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from map_scale import escalar

# escala horizontal à saída (tools/map_scale.py): a planta é desenhada nas medidas originais e encolhida em X e Z
# para a escala do Valorant (13/12), tirando colunas e filas repetidas; as alturas e os detalhes não mudam
ESCALA = 0.72

RES = 0.5
X0, X1, Z0, Z1 = -72.0, 72.0, -76.0, 46.0
NX, NZ = int((X1 - X0) / RES), int((Z1 - Z0) / RES)
WALL_H, EDGE_H = 6.5, 9.0
PAN = -2.8          # fundo da cratera (salinas)
POOL = PAN - 0.1    # tanques de salmoura (10 cm mais fundos)
BOT = PAN - 1.0     # base de todas as lajes e paredes
RAIL = 1.5          # parapeitos do Miradouro e da estação do teleférico (não se saltam, vê-se por cima)
CAP = 0.15

(M_FLOOR, M_WALL, M_TRIM, M_CRATE, M_METAL, M_SITE_A, M_SITE_B, M_ATK, M_DEF, M_PLAT, M_MID,
 M_PINK, M_ROOF, M_BRINE, M_SITE_C, M_SALT) = range(16)

# célula: ('W', altura) parede | ('F', nível, material) chão | ('S', topo, material, tampa) bloco maciço/degrau
grid = [[('W', WALL_H) for _ in range(NX)] for _ in range(NZ)]


def ci(x): return int(round((x - X0) / RES))
def cj(z): return int(round((z - Z0) / RES))
def cx(i): return X0 + i * RES
def cz(j): return Z0 + j * RES


def paint(x0, z0, x1, z1, cell):
    for j in range(max(0, cj(z0)), min(NZ, cj(z1))):
        for i in range(max(0, ci(x0)), min(NX, ci(x1))):
            grid[j][i] = cell


def floor(x0, z0, x1, z1, mat=M_FLOOR, lvl=0.0): paint(x0, z0, x1, z1, ('F', lvl, mat))
def pan(x0, z0, x1, z1, mat=M_MID): floor(x0, z0, x1, z1, mat, PAN)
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
# --- spawns (na borda, a 0 m) ---
floor(-12, -74, 12, -62, M_DEF)                 # Defender Spawn (Salt Office: a casa da administração)
floor(-14, 30, 14, 42, M_ATK)                   # Attacker Spawn (Bus Stop: a praça da aldeia, fora da cratera)
# --- defensores: corredores por trás ---
floor(-40, -68, -12, -62)                       # Works Hall (para o A, na borda)
floor(-40, -62, -34, -58)                       #   entra no A pelo canto nordeste
floor(12, -68, 40, -62)                         # East Hall (para o Corte e para a estação do teleférico)
floor(34, -62, 40, -58)                         #   sobe à estação
floor(14, -58, 40, -48)                         # Cableway: estação do teleférico, na borda por cima do B (salta-se para o B)
# --- A (em cima): terreiro da fábrica do sal ---
floor(-66, -58, -34, -26, M_SITE_A)             # A Site (Salt Works)
floor(-62, -26, -54, -2)                        # A Main (entra no A pelo sul)
floor(-68, -2, -42, 28)                         # Dunes (areia e sal, aberto)
floor(-50, 30, -14, 40)                         # A Lobby
floor(-50, 28, -42, 30)
floor(-34, -30, -20, -26)                       # A Short (corredor do A até ao topo das Escadas do Sal)
# --- a cratera (em baixo, -2,8 m) ---
pan(-12, -40, 12, -8)                           # Brine (o meio: tanques de salmoura)
pan(12, -24, 14, -8)                            #   ligação ao South Pans
pan(14, -24, 42, -8)                            # South Pans (as salinas em frente ao B)
pan(14, -48, 42, -28, M_SITE_B)                 # B Site (Salt Heaps), entre montes de sal
pan(34, -28, 40, -24, M_SITE_B)                 #   Salt Gate: a passagem das salinas do sul para o B
pan(6, -56, 18, -48)                            # Cutting: o fundo do corte na rocha (dos defensores), dá para o B
pan(-6, -56, 6, -50)                            #   Tunnel: passagem do fundo do Corte para o Brine (por trás, a oeste)
pan(-12, -56, -6, -40)
stairs(12, -64, 18, -56, PAN, 0.0, '-z', 8)     #   rampa do Corte (sobe para norte, até ao East Hall)
stairs(-20, -30, -12, -26, PAN, 0.0, '-x', 8)   # Salt Stairs: do Brine sobe-se para o A Short (a oeste)
# tanques de salmoura (turquesa e rosa), 10 cm mais fundos, com crosta de sal à volta
for (x0, z0, x1, z1, m) in ((-10, -46, -3, -39, M_BRINE), (3, -46, 10, -39, M_PINK), (-10, -30, -3, -24, M_PINK),
                            (3, -30, 10, -24, M_BRINE), (16, -21, 23, -14, M_BRINE), (33, -21, 40, -14, M_PINK)):
    floor(x0, z0, x1, z1, m, POOL)
# --- meio dos atacantes (em cima): o Miradouro por cima da cratera ---
floor(-12, -8, 42, -2)                          # Overlook: a borda sul da cratera (salta-se para o Brine e o South Pans)
floor(-4, -2, 2, 16)                            # Kiosk (da praça ao Miradouro)
floor(-4, 16, 10, 22)
floor(4, 22, 10, 30)
# --- B Main (em cima, a leste) e a rampa para o B ---
floor(14, 30, 52, 40)                           # B Lobby
floor(44, -2, 54, 30)                           # Salt Road
floor(44, -38, 52, -2)                          # B Main
stairs(42, -38, 50, -32, PAN, 0.0, '+x', 8)     # B Ramp: desce para oeste, entra no B pelo lado leste
wall(-45, -43, -39, -37, 3.6)                   # Salt Shed: barracão no lado leste do A (tapa a vista do A Short para o fundo)

# bordas do mapa mais altas
for j in range(NZ):
    for i in range(NX):
        if grid[j][i][0] == 'W' and (i < 2 or j < 2 or i >= NX - 2 or j >= NZ - 2):
            grid[j][i] = ('W', EDGE_H)

# beiras: célula de chão com um vizinho mais baixo (que não seja degrau) vira remate maciço (o chão não desenha os
# lados). Na borda é rocha vulcânica; no fundo (à volta dos tanques) é crosta de sal.
def top_of(c):
    return c[1] if c[0] in ('F', 'S') else None
rim = []
for j in range(NZ):
    for i in range(NX):
        c = grid[j][i]
        if c[0] != 'F': continue
        for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            ii, jj = i + di, j + dj
            if 0 <= ii < NX and 0 <= jj < NZ:
                t = top_of(grid[jj][ii])
                if t is not None and t < c[1] - 0.01 and not (grid[jj][ii][0] == 'S' and grid[jj][ii][2] == M_PLAT):
                    rim.append((i, j, c[1])); break
for i, j, t in rim: grid[j][i] = ('S', t, M_SALT if t < PAN + 0.01 else M_TRIM, None)
# parapeito do Miradouro (1,5 m) com duas aberturas para saltar: West Drop (para o Brine) e East Drop (para o South
# Pans, em frente ao B)
solid(2, -8, 34, -7.5, RAIL, M_TRIM)
solid(40, -8, 42, -7.5, RAIL, M_TRIM)
# guarda da estação do teleférico (1,5 m) com uma abertura de 6 m para saltar para o B
solid(14, -48.5, 27, -48, RAIL, M_METAL)
solid(31, -48.5, 42, -48, RAIL, M_METAL)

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
        if k[0] == 'W':
            # rocha vulcânica até à borda (0 m) e a parede pintada daí para cima: no fundo da cratera vê-se a rocha da
            # cratera com as casas por cima; na borda a parede é igual às dos outros mapas (janelas, cornijas)
            box(a, BOT, b, c, 0.0, d, M_TRIM)
            box(a, 0.0, b, c, k[1], d, M_WALL)
        elif k[0] == 'F': box(a, BOT, b, c, k[1], d, k[2])
        else:
            top, mat, cap = k[1], k[2], k[3]
            if cap is None: box(a, BOT, b, c, top, d, mat)
            else:
                box(a, BOT, b, c, top - CAP, d, mat)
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


HEAPS = []
def heap(x, z, s=4.0, h=3.0):
    """monte de sal (pirâmide em três degraus, branca): cobertura alta no fundo da cratera"""
    y = crate(x, z, s, s, h * 0.45, M_SALT)
    y = crate(x, z, s * 0.7, s * 0.7, h * 0.33, M_SALT, y=y)
    crate(x, z, s * 0.38, s * 0.38, h * 0.22, M_SALT, y=y)
    HEAPS.append([x, z, s, h])


def pylon(x, z, top=8.0):
    """poste do teleférico (treliça de ferro): pilar fino e braço em cima"""
    lv = level_at(x, z)
    box(x - 0.5, lv, z - 0.5, x + 0.5, top, z + 0.5, M_METAL)
    box(x - 2.2, top, z - 0.3, x + 2.2, top + 0.4, z + 0.3, M_METAL)


# ---------------- A SITE (Salt Works): terreiro da fábrica, sacos de sal, moinho, tapete ----------------
crate(-50, -44, 6.0, 2.4, 2.4, M_METAL)          # Grinder: moinho do sal (cobertura alta no meio)
crate(-60, -50, 2.4, 2.4, 1.6)                   # sacos de sal no canto noroeste
crate(-60, -47.6, 1.4, 1.4, 1.0)
crate(-40, -34, 2.0, 2.0, 1.6)                   # junto ao A Short
crate(-40, -31.4, 1.2, 1.2, 1.0)
crate(-56, -32, 2.4, 1.6, 1.0)                   # carrinho de mão no sul do site
crate(-44, -55, 1.6, 1.6, 1.6, M_METAL)          # quadro elétrico junto à descida do Works Hall
crate(-64, -36, 1.6, 3.2, 1.6)                   # paletes encostadas a oeste
# ---------------- B SITE (Salt Heaps): montes de sal, vagonete, poste do teleférico ----------------
heap(22, -42)
heap(32, -34, 4.0, 3.2)
heap(22, -34, 3.0, 2.4)
crate(38, -44, 2.4, 1.6, 1.6, M_METAL)           # vagonete do sal
crate(18, -30, 1.6, 1.6, 1.0)
crate(30, -30, 2.4, 1.6, 1.6, M_CRATE)           # sacos de sal à frente do Salt Gate (cobertura de quem plantou)
pylon(30, -44)
# ---------------- MEIO: Brine (tanques), South Pans, Overlook ----------------
heap(0, -20, 3.0, 2.4)                           # monte de sal no meio do Brine
crate(-6, -34, 2.4, 1.6, 1.6, M_CRATE, y=PAN)    # sacos de sal
crate(6, -44, 1.6, 1.6, 1.0, M_CRATE, y=PAN)
crate(28, -16, 2.4, 1.6, 1.6, M_METAL, y=PAN)    # carrinho no South Pans
pylon(0, -30)
crate(-8, -5, 1.6, 1.6, 1.0)                     # Overlook: banco do miradouro
crate(30, -5, 2.0, 1.2, 1.0, M_METAL)
# ---------------- CAMINHOS ----------------
crate(-30, 35, 5.0, 2.4, 1.6, M_METAL)           # A Lobby: carrinha das salinas
crate(-44, 38, 1.6, 1.6, 1.0)
crate(-56, 18, 3.0, 2.0, 1.2, M_SALT)            # Dunes: dunas de areia (baixas)
crate(-48, 8, 2.4, 2.4, 1.6, M_CRATE)
crate(-60, 2, 2.0, 2.0, 1.0, M_SALT)
# equilíbrio (13/12): à escala nova os atacantes morriam nas Dunes a caminho do A; duas pilhas de caixas dão cobertura
crate(-50, 0, 2.4, 1.6, 1.6, M_CRATE)            # Dunes: caixas a meio
crate(-58, -14, 1.4, 1.4, 1.0)                   # A Main
crate(-56, -6, 2.4, 1.6, 1.6, M_CRATE)           # A Main: caixas à boca das Dunes
crate(24, 38, 2.0, 2.0, 1.0)                     # B Lobby
crate(48, 18, 1.6, 1.6, 1.6, M_METAL)            # Salt Road
crate(50, -20, 1.4, 1.4, 1.0)                    # B Main
crate(0, 8, 1.4, 1.4, 1.0)                       # Kiosk
crate(-3, -66, 2.0, 1.2, 1.0, M_METAL)           # spawns: cobertura baixa
crate(3, -66, 2.0, 1.2, 1.0, M_METAL)
crate(-6, 34, 2.0, 1.2, 1.0, M_METAL)
crate(6, 38, 2.0, 1.2, 1.0, M_METAL)
crate(22, -54, 2.4, 1.6, 1.4, M_METAL)           # Cableway: guincho do teleférico
# arco do Corte (por cima do fundo do Corte, a 2 m: passa-se por baixo e os bots não o tomam por chão)
box(6.0, 2.1, -56.0, 18.0, 3.4, -55.0, M_TRIM)

# fora do mapa (só para ver): o Monte (cone vulcânico castanho) a norte, o cabo do teleférico por cima da cratera
for k, (w, h) in enumerate(((120.0, 10.0), (90.0, 10.0), (62.0, 10.0), (36.0, 8.0), (16.0, 5.0))):
    y = sum(q[1] for q in ((120.0, 10.0), (90.0, 10.0), (62.0, 10.0), (36.0, 8.0), (16.0, 5.0))[:k])
    box(-20.0 - w / 2, y, -190.0 - w / 2, -20.0 + w / 2, y + h, -190.0 + w / 2, M_TRIM)
box(29.8, 8.4, -58.0, 30.2, 8.7, -2.0, M_METAL)    # cabo do teleférico (do Cableway ao Overlook, a 8 m)
for z in (-40.0, -26.0, -14.0):
    box(29.5, 6.7, z - 0.4, 30.5, 8.4, z + 0.4, M_METAL)   # vagonetas suspensas no cabo

# ---------------- verificação: nenhuma sobreposição de volumes ----------------
def overlap(a, b):
    return all(a[k] < b[k + 3] - 1e-6 and b[k] < a[k + 3] - 1e-6 for k in range(3))
bad = [(i, j) for i in range(len(boxes)) for j in range(i + 1, len(boxes)) if overlap(boxes[i], boxes[j])]
if bad:
    for i, j in bad[:10]: print("SOBREPOSTAS", boxes[i], boxes[j])
    sys.exit(1)

# ============================================================ meta
CALLOUTS = [
    ["Defender Spawn", 0, -71], ["Attacker Spawn", 0, 32.5],
    ["A Site", -50, -36], ["Grinder", -50, -47], ["Salt Shed", -42, -35.5], ["A Main", -58, -12], ["A Short", -28, -28], ["Works Hall", -26, -65],
    ["Salt Stairs", -16, -28], ["West Drop", -2, -6], ["East Drop", 37, -6], ["Tunnel", -9, -46],
    ["B Site", 28, -38], ["Heaps", 22, -36], ["Salt Gate", 37, -26], ["B Ramp", 46, -35], ["Cableway", 26, -52], ["Cutting", 12, -52],
    ["B Main", 48, -20], ["Salt Road", 49, 12], ["B Lobby", 30, 36],
    ["Brine", 0, -26], ["South Pans", 22, -16], ["Overlook", 18, -5], ["Kiosk", -1, 6],
    ["A Lobby", -32, 38], ["Dunes", -54, 12], ["East Hall", 26, -65],
]

def spawn_pts(c, yaw):
    return [[c[0] + ox, 0, c[1] + oz, round(yaw, 4)] for ox, oz in [(-4, -2), (4, -2), (-4, 2), (4, 2), (0, 0)]]

meta = {
    "name": "SALINA",
    "theme": "salina",
    "hook": "Drop or walk around? The salt pans in the old crater lie 2.8 m below the rim. You can drop off the rim almost "
            "anywhere along its edges (fast, straight, no damage) but you cannot climb back: the only ways up are the Salt "
            "Stairs (mid to A) and the Cutting ramp (defenders). Dropping is quick and commits you, and from the pans you "
            "are seen from above. B is down in the pans among the salt heaps; A is up on the rim at the salt works.",
    "bounds": [X0, Z0, X1, Z1],
    "spawns": {"atk": spawn_pts((0, 32.5), 0.0), "def": spawn_pts((0, -71), math.pi)},
    "buy": {"atk": [-14, 30, 14, 42], "def": [-12, -74, 12, -62]},
    "sites": {"A": [-62, -53, -40, -31], "B": [18, -46, 36, -32]},
    "orbs": [[-56, 0, 12], [0, PAN, -36], [48, 0, 10]],
    "callouts": CALLOUTS,
    "pan": PAN,
    "siteY": {"A": 0.0, "B": PAN},     # altura do chão de cada site (os bots plantam e desarmam a essa altura)
    "drops": True,
    "heights": [{"id": "Cableway", "box": [14, -0.15, -58, 40, 0.0, -48]}],
    "doors": [],
    "heaps": HEAPS,
    # pontos dos bots: [callout, dx, dz, altura]
    "bots": {
        "A": {"entry": [["A Main", 0, 0], ["A Short", 0, 0]], "hold": [["Grinder", 2, -3], ["A Site", -13, -14], ["Salt Shed", 0, -9]], "look": "A Main"},
        "B": {"entry": [["Salt Gate", 0, 0, PAN], ["B Ramp", 0, 0]], "hold": [["Heaps", 0, -8.5, PAN], ["Cableway", -6, 2], ["Cutting", 2, 4, PAN]], "look": "Salt Gate"},
        "mid": {"hold": [["Brine", 0, -6, PAN], ["Cutting", -3, 0, PAN]], "look": "Brine"},
    },
}
out = {"version": 2, "meta": meta, "boxes": boxes}
here = os.path.dirname(os.path.abspath(__file__))
dst = os.path.join(here, "..", "game", "data", "map_salina.json")
json.dump(escalar(out, ESCALA), open(dst, "w"), separators=(",", ":"))
print(f"{len(boxes)} caixas, {X1 - X0:.0f} x {Z1 - Z0:.0f} m antes da escala, {len(HEAPS)} montes de sal -> {os.path.relpath(dst)}")

# ============================================================ vista de cima
try:
    from PIL import Image, ImageDraw
    S = 8
    img = Image.new("RGB", (int((X1 - X0) * S), int((Z1 - Z0) * S)), (24, 26, 30))
    dr = ImageDraw.Draw(img)
    cols = {M_FLOOR: (176, 158, 130), M_SITE_A: (170, 160, 140), M_SITE_B: (225, 225, 220), M_ATK: (160, 120, 100),
            M_DEF: (100, 125, 140), M_MID: (215, 218, 214), M_CRATE: (185, 140, 85), M_METAL: (140, 80, 50),
            M_TRIM: (110, 80, 62), M_PLAT: (200, 180, 120), M_ROOF: (90, 96, 100), M_BRINE: (80, 190, 185),
            M_PINK: (225, 160, 165), M_SALT: (245, 245, 240)}
    inb = lambda b: b[0] >= X0 - 1e-6 and b[3] <= X1 + 1e-6 and b[2] >= Z0 - 1e-6 and b[5] <= Z1 + 1e-6
    for b in sorted(boxes, key=lambda b: b[4]):
        if not inb(b) or b[6] == M_ROOF or b[1] > 2.0: continue
        if b[6] == M_WALL and b[4] < 10: continue
        col = cols.get(b[6], (60, 60, 60))
        k = 0.55 + 0.45 * min(1.0, max(0.0, (b[4] - PAN) / 5.0))
        col = tuple(int(c * k) for c in col)
        dr.rectangle([(b[0] - X0) * S, (b[2] - Z0) * S, max((b[0] - X0) * S, (b[3] - X0) * S - 1), max((b[2] - Z0) * S, (b[5] - Z0) * S - 1)], fill=col)
    for r in meta["sites"].values():
        dr.rectangle([(r[0] - X0) * S, (r[1] - Z0) * S, (r[2] - X0) * S, (r[3] - Z0) * S], outline=(255, 220, 0))
    for n, x, z in CALLOUTS: dr.text(((x - X0) * S - 20, (z - Z0) * S - 5), n, fill=(255, 255, 255))
    for t, pts in meta["spawns"].items():
        for p in pts: dr.ellipse([(p[0] - X0) * S - 4, (p[2] - Z0) * S - 4, (p[0] - X0) * S + 4, (p[2] - Z0) * S + 4], fill=(255, 80, 80) if t == "atk" else (80, 200, 255))
    os.makedirs(os.path.join(here, "out"), exist_ok=True)
    img.save(os.path.join(here, "out", "salina.png"))
except ImportError:
    pass
