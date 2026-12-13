#!/usr/bin/env python3
"""TURF - mapa LOTA (porto de pesca do norte de Portugal: lota, conserveira, cais e vielas dos pescadores). Planta
própria, desenhada de raiz nesta grelha: não decalca nenhum mapa do Valorant nem do CS. Segue docs/map_design.md
(2 sites, 3 caminhos, meio ligado aos dois sites, rotação segura dos defensores pelo spawn).

Pergunta de desenho (gancho do mapa): A QUE DISTÂNCIA QUERES LUTAR? Cada caminho foi feito para uma distância de
combate: o Long Quay para o A é um cais comprido e aberto ao longo do muro do mar (linhas de vista de 45+ m, caminho de
espingarda e de sniper); o meio passa por dentro da Lota, o pavilhão coberto do leilão do peixe (pilares e bancas,
combate a meia distância); o caminho do B são as vielas dos pescadores, estreitas e cheias de esquinas (nenhuma linha
de vista acima de 25 m: caçadeiras e SMG). Escolher o caminho é escolher a arma. Sem portas nem teleportes.

Coordenadas: metros, Y para cima, +X leste, +Z sul. Defensores a norte (Z negativo), atacantes a sul. O mar fica a
oeste (água a -1,2 m, atrás de um muro de granito que não se salta).
O mapa é pintado numa grelha de 0,5 m (parede, chão a um nível, bloco maciço com topo, degraus); depois as células
iguais juntam-se em caixas (greedy). As caixas nunca se sobrepõem (verificado no fim): sem faces sobrepostas (z-fighting).

Uso: python3 tools/gen_map_lota.py   -> game/data/map_lota.json e tools/out/lota.png (vista de cima)
"""
import json, math, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from map_scale import escalar

# escala horizontal à saída (tools/map_scale.py): a planta é desenhada nas medidas originais e encolhida em X e Z
# para a escala do Valorant (13/12), tirando colunas e filas repetidas; as alturas e os detalhes não mudam
ESCALA = 0.78

RES = 0.5
X0, X1, Z0, Z1 = -62.0, 62.0, -80.0, 40.0
NX, NZ = int((X1 - X0) / RES), int((Z1 - Z0) / RES)
WALL_H, EDGE_H = 6.5, 9.0
SEA = -1.2        # nível da água (o cais fica a 0)
SEAWALL = 1.5     # muro do mar: acima do que um salto (mesmo agachado) alcança, abaixo dos olhos (vê-se o mar)
TERRACE = 1.0     # site B: terraço de pedra no canto (altura do site)
ROOF_Y0, ROOF_Y1 = 4.8, 5.1   # telhado da Lota (acima dos 4,6 m de onde a vista de cima das ferramentas procura o chão)
CAP = 0.15

(M_FLOOR, M_WALL, M_TRIM, M_CRATE, M_METAL, M_SITE_A, M_SITE_B, M_ATK, M_DEF, M_PLAT, M_MID,
 M_WATER, M_ROOF, M_HULL) = range(14)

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
floor(-11, -76, 11, -64, M_DEF)                 # Defender Spawn (Ice House: fábrica de gelo)
floor(-12, 24, 12, 36, M_ATK)                   # Attacker Spawn (Fish Market)
# --- rotação segura dos defensores (pelos lados do spawn) ---
# (10/12, equilíbrio: docs/map_design.md «Balance») as retomas entravam todas pelo lado leste dos sites, por portas em
# funil, e quem segurava a spike atrás do barco (A) ou das redes (B) via-as chegar; agora o A Link entra a meio do lado
# norte do A (atrás do barco) e o B Link tem duas portas, no canto e a meio do lado norte: dois ângulos para retomar
floor(-46, -74, -11, -66)                       # A Link
floor(-46, -66, -42, -64)                       #   entra a meio do lado norte do site A
floor(11, -74, 42, -66)                         # B Link
floor(30, -66, 34, -64)                         #   entra no canto noroeste do site B
floor(38, -66, 42, -64)                         #   e a meio do lado norte
# --- sites ---
floor(-58, -64, -30, -26, M_SITE_A)             # A Site (Pier Head): cabeça do cais, aberta, mar a oeste
floor(30, -64, 56, -32, M_SITE_B)               # B Site (Net Yard): pátio fechado das redes
floor(48, -64, 56, -56, M_SITE_B, TERRACE)      #   Terrace: terraço de pedra a 1 m no canto nordeste
# --- caminho A (longa distância): estaleiro e cais comprido e direito ao longo do muro do mar ---
floor(-46, 24, -12, 36)                         # Boatyard (lobby A)
floor(-46, -26, -34, 24)                        # Long Quay
wall(-40, -30, -30, -23)                        # Quay Gate: o cais aperta para 6 m (x -46..-40) à entrada do A
# --- meio (meia distância): praça, Lota coberta e as duas salas que dão para os sites ---
floor(-3, 16, 3, 24)                            # Arch (spawn atacante -> praça)
floor(-14, 0, 14, 16)                           # Square (praça do mercado)
floor(-11, -6, -7, 0)                           # portas da Lota (fora do eixo do arco: sem linha reta spawn-spawn)
floor(7, -6, 11, 0)
floor(-14, -36, 14, -6, M_MID)                  # Lota (pavilhão do leilão, com telhado)
floor(-16, -32, -14, -26)                       #   porta oeste -> Salt Store
floor(14, -32, 16, -26)                         #   porta leste -> Net Loft
floor(-2, -38, 2, -36)                          #   porta norte -> Ice Chute
floor(-28, -40, -16, -22)                       # Salt Store (armazém do sal; dá para o A)
floor(-30, -40, -28, -34)                       #   porta para o site A
floor(16, -40, 28, -22)                         # Net Loft (armazém das redes; dá para o B)
floor(28, -42, 30, -36)                         #   porta para o site B
# Ice Chute: os defensores chegam ao meio (porta norte da Lota) em cotovelo, sem linha reta para o spawn
floor(-2, -52, 2, -38)
floor(-2, -56, 9, -52)
floor(5, -64, 9, -56)
# --- caminho B (curta distância): vielas de 4 m com esquinas a cada 16-18 m ---
floor(12, 24, 26, 36)                           # Fish Steps (lobby B)
wall(17, 28, 26, 36)                            #   casas: o lobby faz cotovelo (sem linha de vista do fundo para a viela)
floor(20, 6, 24, 24)                            # Alleys: Rua Nova (norte)
floor(20, 2, 40, 6)                             #   Rua das Redes (leste)
floor(36, -6, 40, 2)                            #   Travessa (norte), em S: corta a linha de vista da rua para o largo
floor(30, -10, 40, -6)
floor(30, -14, 34, -10)
floor(30, -18, 50, -14)                         #   Largo (leste)
floor(46, -32, 50, -18)                         # B Gate: última viela, entra no site B pelo sul
# --- silhueta: conserveira alta entre o spawn e o A, armazém alto do lado do B ---
wall(-28, -62, -16, -44, 9.0)                   # Cannery (Conserveira)
wall(16, -62, 28, -46, 8.0)

# bordas do mapa mais altas
for j in range(NZ):
    for i in range(NX):
        if grid[j][i][0] == 'W' and (i < 2 or j < 2 or i >= NX - 2 or j >= NZ - 2):
            grid[j][i] = ('W', EDGE_H)

# --- o mar: água a -1,2 m e muro de granito (1,5 m) ao longo do cais, do estaleiro e da cabeça do cais ---
# a água não tem chão: cair ao mar é morrer (o servidor mata abaixo de -20 m, a spike volta ao cais); o cliente desenha
# a superfície (meta.sea) por baixo de todas as lajes do chão, por isso só se vê onde não há chão
paint(-62, -64, -59, -26, ('V',))
paint(-62, -26, -47, 36, ('V',))
SEAWALLS = [(-59, -64, -58, -27), (-59, -27, -46, -26), (-47, -26, -46, 36)]
for r in SEAWALLS: solid(*r, SEAWALL, M_TRIM)

# remate de pedra na beira do terraço (o chão não desenha os lados): célula elevada com vizinho mais baixo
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
# escadas do terraço (depois do remate, para os degraus não virarem remate)
stairs(48, -56, 52, -54, 0.0, TERRACE, '-z', 2)     # sobe para norte, do lado do pátio
stairs(46, -64, 48, -60, 0.0, TERRACE, '+x', 2)     # sobe para leste, do lado do B Link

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


def touches_sea(a, b, c, d):
    """o retângulo de paredes encosta ao mar (dentro do mapa ou na borda oeste, com o mar lá fora)?"""
    if a <= X0 + 1e-6: return True
    i0, i1, j0, j1 = ci(a), ci(c), cj(b), cj(d)
    for j in range(j0 - 1, j1 + 1):
        for i in range(i0 - 1, i1 + 1):
            if 0 <= i < NX and 0 <= j < NZ and grid[j][i][0] == 'V': return True
    return False


for k, rects in greedy(lambda c: None if c[0] == 'V' else c).items():
    for (a, b, c, d) in rects:
        if k[0] == 'W':
            box(a, 0, b, c, k[1], d, M_WALL)
            if touches_sea(a, b, c, d): box(a, SEA - 1.0, b, c, 0, d, M_WALL)   # alicerce até debaixo de água
        elif k[0] == 'F': box(a, min(-1.0, k[1] - 1.0), b, c, k[1], d, k[2])
        else:
            top, mat, cap = k[1], k[2], k[3]
            if cap is None: box(a, -1, b, c, top, d, mat)
            else:
                box(a, -1, b, c, top - CAP, d, mat)
                box(a, top - CAP, b, c, top, d, cap)

# face do cais por baixo do muro do mar, até à água (sem frestas entre o muro e a água)
for (a, b, c, d) in SEAWALLS: box(a, SEA - 1.0, b, c, -1.0, d, M_TRIM)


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


# ---------------- A SITE (Pier Head): a traineira (marco), o guindaste, cabeços de amarração ----------------
# Boat: traineira em cima do berço (cobertura grande). Casco em três camadas, mais largas e compridas para cima (a forma
# do barco): fundo vermelho, costado azul, borda branca; casa do leme branca à popa e mastro à proa
crate(-50, -45.5, 3.0, 8.0, 0.9, M_METAL)
box(-52.2, 0.9, -50.5, -47.8, 2.0, -40.5, M_HULL)
box(-52.5, 2.0, -51.5, -47.5, 2.45, -40.0, M_HULL)
box(-52.5, 2.45, -51.5, -47.5, 2.6, -40.0, M_TRIM)
box(-51.5, 2.6, -44.5, -48.5, 4.6, -41.0, M_TRIM)
box(-50.25, 2.6, -51.0, -49.75, 7.5, -50.5, M_METAL)
crate(-34, -58, 3.0, 3.0, 1.8, M_METAL)          # Crane: base do guindaste (ferro vermelho)
box(-34.75, 1.8, -58.75, -33.25, 13.0, -57.25, M_METAL)   # torre do guindaste (marco, vê-se do mapa todo)
box(-52.0, 12.0, -58.5, -35.0, 12.8, -57.5, M_METAL)      # lança do guindaste por cima do site (fora do alcance)
crate(-55.5, -60, 1.6, 1.6, 1.0)                 # caixas de peixe no canto do mar
crate(-55.5, -58.2, 1.2, 1.2, 1.6)
crate(-40, -33, 2.0, 2.0, 1.0)                   # junto ao Quay Gate (do lado do site)
crate(-37.5, -33, 1.2, 1.2, 1.6, M_METAL)
crate(-34, -44, 2.4, 1.6, 1.8, M_METAL)          # máquina do gelo, ao lado da porta do Salt Store
crate(-41, -52, 1.4, 1.4, 1.0)                   # caixa no meio do site
for z in (-62.0, -36.0, -30.0):                   # cabeços de amarração (granito, cobertura baixa)
    crate(-57.25, z, 0.5, 0.5, 0.7, M_TRIM)
# ---------------- B SITE (Net Yard) ----------------
crate(40, -46, 7.0, 1.0, 1.8, M_CRATE)           # Racks: estendal das redes (cobertura alta e fina)
crate(37, -56, 2.4, 2.4, 1.0)                    # caixas junto à porta do B Link
crate(37, -54.1, 1.4, 1.4, 1.6)
crate(50, -46, 2.4, 3.2, 1.6, M_METAL)           # Tanks: tanques do peixe
crate(53.5, -35, 2.0, 2.0, 1.0)                  # canto sul (junto ao B Gate)
crate(33, -39, 1.6, 1.6, 1.6, M_METAL)           # junto à porta do Net Loft
crate(44, -60, 1.4, 1.4, 1.0)
crate(52, -61, 1.6, 1.6, 1.0, M_CRATE, y=TERRACE)   # no terraço
# ---------------- MEIO: Lota (pilares e bancas), praça ----------------
for px in (-6.0, 6.0):                            # pilares da Lota (até ao telhado)
    for pz in (-26.0, -16.0):
        box(px - 0.5, 0.0, pz - 0.5, px + 0.5, ROOF_Y0, pz + 0.5, M_TRIM)
crate(0, -21, 4.0, 4.0, 2.4, M_PLAT)             # Podium: o posto do leiloeiro no centro (corta as diagonais)
crate(-9.5, -21, 1.2, 4.0, 1.0, M_METAL)         # bancas de inox do peixe
crate(9.5, -21, 1.2, 4.0, 1.0, M_METAL)
crate(-1, -32, 4.0, 1.2, 1.0, M_METAL)
crate(0, -10, 4.0, 1.2, 1.0, M_METAL)
crate(-11, -33, 1.6, 1.6, 1.6)                   # caixas de peixe empilhadas nos cantos
crate(11, -9, 1.6, 1.6, 1.6)
crate(-5, 9, 2.0, 2.0, 1.0)                      # Square: caixas e um quiosque
crate(7, 11, 2.4, 1.6, 1.6, M_METAL)
crate(-11, 3, 1.4, 1.4, 1.0)
crate(-22, -36, 2.0, 2.0, 1.6)                   # Salt Store: montes de sal (caixas)
crate(-20, -26, 1.6, 1.6, 1.0)
crate(22, -36, 2.0, 2.0, 1.6)                    # Net Loft: fardos de redes
crate(20.5, -26, 1.6, 1.6, 1.0)
crate(0, -45, 1.4, 1.4, 1.0, M_METAL)            # Ice Chute
# ---------------- CAMINHOS ----------------
crate(-30, 29, 6.0, 2.4, 1.8, M_HULL)            # Boatyard: barco no berço
crate(-20, 32, 1.6, 1.6, 1.0)
crate(-40.5, 31, 2.0, 2.0, 1.6)
crate(-37, 10, 2.0, 5.0, 2.6, M_METAL)           # Long Quay: contentor encostado aos armazéns (nicho para esperar)
crate(-41, -6, 1.6, 1.6, 1.0)                    # caixas de peixe a meio do cais
crate(-35.5, -16, 1.2, 1.2, 1.6, M_METAL)
for z in (16.0, 2.0, -12.0):                      # cabeços de amarração ao longo do muro do mar
    crate(-45.25, z, 0.5, 0.5, 0.7, M_TRIM)
crate(15.5, 33, 2.0, 2.0, 1.0)                     # Fish Steps
crate(20.7, 20, 1.4, 2.0, 1.8)
crate(23.3, 13, 1.4, 2.4, 1.8)                   # vielas: pilha de caixas de peixe encostada (parte a diagonal da rua), bidões
crate(26, 3, 1.2, 1.2, 1.6, M_METAL)
crate(39, -4, 1.2, 1.2, 1.0)
crate(30.8, -9.2, 1.2, 1.2, 1.0)
crate(48.8, -24, 1.0, 1.4, 1.6, M_METAL)
# spawns: cobertura baixa
crate(-6, 26, 2.0, 1.2, 1.0, M_METAL)
crate(6, 26, 2.0, 1.2, 1.0, M_METAL)
crate(-7, -66, 2.0, 1.2, 1.0, M_METAL)
crate(-1, -66, 2.0, 1.2, 1.0, M_METAL)

# telhado da Lota em quatro faixas com claraboias entre elas (luz a entrar no pavilhão); só por cima do pavilhão
for z0, z1 in ((-36.0, -31.0), (-29.0, -23.0), (-19.0, -13.0), (-11.0, -6.0)):
    box(-14.0, ROOF_Y0, z0, 14.0, ROOF_Y1, z1, M_ROOF)
# fora do mapa (só para ver): molhe e farol no mar
box(-118.0, SEA, -170.0, -110.0, 1.4, -44.0, M_TRIM)         # molhe (quebra-mar)
box(-116.0, 1.4, -50.0, -112.0, 15.0, -46.0, M_TRIM)        # farol (torre branca)
box(-116.5, 15.0, -50.5, -111.5, 17.5, -45.5, M_METAL)      # lanterna (vermelha)

# ---------------- verificação: nenhuma sobreposição de volumes ----------------
def overlap(a, b):
    return all(a[k] < b[k + 3] - 1e-6 and b[k] < a[k + 3] - 1e-6 for k in range(3))
bad = [(i, j) for i in range(len(boxes)) for j in range(i + 1, len(boxes)) if overlap(boxes[i], boxes[j])]
if bad:
    for i, j in bad[:10]: print("SOBREPOSTAS", boxes[i], boxes[j])
    sys.exit(1)

# ============================================================ meta
CALLOUTS = [
    ["Defender Spawn", 0, -70], ["Attacker Spawn", 0, 30],
    ["A Site", -40, -48], ["Boat", -50, -38.5], ["Crane", -37, -60], ["Quay Gate", -43, -25], ["A Link", -22, -70],
    ["B Site", 44, -52], ["Terrace", 52, -59], ["Racks", 40, -42], ["Tanks", 53.5, -46], ["B Link", 22, -70],
    ["Lota", -4, -21], ["Square", 0, 8], ["Arch", 0, 20], ["Ice Chute", 0, -47], ["Salt Store", -22, -31], ["Net Loft", 22, -31],
    ["Boatyard", -24, 30], ["Long Quay", -40, 2], ["Fish Steps", 14.5, 30], ["Alleys", 22, 12], ["Largo", 40, -16], ["B Gate", 48, -27],
]

def spawn_pts(c, yaw):
    return [[c[0] + ox, 0, c[1] + oz, round(yaw, 4)] for ox, oz in [(-4, -2), (4, -2), (-4, 2), (4, 2), (0, 0)]]

meta = {
    "name": "LOTA",
    "theme": "lota",
    "hook": "Pick your range: every lane is built for one fight distance. The Long Quay to A runs straight along the sea "
            "wall (35 m+ sightlines, a rifle and sniper lane), mid goes through the Lota, the covered fish-auction hall "
            "(pillars and stalls, mid-range), and the fishermen's alleys to B turn every 12-14 m (no sightline over "
            "20 m, shotgun and SMG range). Choosing a lane is choosing a gun. No doors, no teleporters.",
    "bounds": [X0, Z0, X1, Z1],
    "spawns": {"atk": spawn_pts((0, 30), 0.0), "def": spawn_pts((0, -70), math.pi)},
    "buy": {"atk": [-12, 24, 12, 36], "def": [-11, -76, 11, -64]},
    "sites": {"A": [-56, -56, -36, -38], "B": [38, -54, 54, -38]},
    "orbs": [[-40, 0, -2], [28, 0, 4]],
    "callouts": CALLOUTS,
    "heights": [{"id": "Terrace", "box": [48, TERRACE - 0.15, -64, 56, TERRACE, -56]}],
    "doors": [],
    "sea": SEA,        # altura da água (o cliente desenha o mar; não tem colisão)
    # pontos dos bots (o servidor usa isto em vez dos nomes genéricos): [callout, dx, dz, altura]
    "bots": {
        "A": {"entry": [["Quay Gate", 0, 0], ["Salt Store", -4, -6]], "hold": [["A Site", 2, -4], ["Crane", -3, 3], ["Boat", 0, -16]], "look": "Quay Gate"},
        "B": {"entry": [["B Gate", 0, 0], ["Net Loft", 4, -6]], "hold": [["B Site", 2, -4], ["Terrace", -1, 0, TERRACE], ["Racks", 0, -4]], "look": "B Gate"},
        "mid": {"hold": [["Lota", -2, -10], ["Ice Chute", 0, 2]], "look": "Square"},
    },
}
out = {"version": 2, "meta": meta, "boxes": boxes}
here = os.path.dirname(os.path.abspath(__file__))
# MAP_OUT: escrever noutro sítio (variantes para medir o equilíbrio sem mexer em game/data)
dst = os.environ.get("MAP_OUT") or os.path.join(here, "..", "game", "data", "map_lota.json")
json.dump(escalar(out, ESCALA), open(dst, "w"), separators=(",", ":"))
print(f"{len(boxes)} caixas, {X1 - X0:.0f} x {Z1 - Z0:.0f} m antes da escala -> {os.path.relpath(dst)}")

# ============================================================ vista de cima
try:
    from PIL import Image, ImageDraw
    S = 8
    img = Image.new("RGB", (int((X1 - X0) * S), int((Z1 - Z0) * S)), (24, 26, 30))
    dr = ImageDraw.Draw(img)
    cols = {M_FLOOR: (150, 146, 136), M_SITE_A: (120, 128, 132), M_SITE_B: (170, 150, 118), M_ATK: (150, 120, 100), M_DEF: (100, 125, 140),
            M_MID: (150, 160, 160), M_CRATE: (185, 140, 85), M_METAL: (176, 85, 58), M_TRIM: (170, 170, 165), M_PLAT: (200, 180, 120),
            M_WATER: (40, 90, 110), M_ROOF: (90, 96, 100), M_HULL: (50, 95, 160)}
    inb = lambda b: b[0] >= X0 - 1e-6 and b[3] <= X1 + 1e-6 and b[2] >= Z0 - 1e-6 and b[5] <= Z1 + 1e-6
    for b in sorted(boxes, key=lambda b: b[4]):
        if not inb(b) or b[6] == M_ROOF: continue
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
    img.save(os.path.join(here, "out", "lota.png"))
except ImportError:
    pass
