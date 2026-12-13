#!/usr/bin/env python3
"""TURF - mapa ADEGA (quinta do vinho do Douro: lagar de granito, armazém dos tonéis, tanoaria, cais do rio com o barco
rabelo, vinha em socalcos de xisto). Planta própria, desenhada de raiz nesta grelha: não decalca nenhum mapa do
Valorant nem do CS. Dois sites, três caminhos, como os outros mapas (docs/map_design.md).

Pergunta de desenho (gancho do mapa): ABRES UMA PORTA NOVA? Cada site tem uma parede de tábuas velhas (as Tábuas) virada
para uma sala do meio (a Tanoaria para o A, o Engarrafamento para o B). Começam fechadas em todas as rondas, param as
balas e partem-se com tiros ou com a faca (400 de vida: meio carregador de espingarda, ~1 s de fogo). Partida, a
parede vira uma terceira entrada no site, mais funda do que a porta normal do meio (o A Link / B Link), e fica aberta
até ao fim da ronda. Partir faz barulho e gasta balas: dá informação a quem defende. Os defensores também a podem
abrir para ter uma rotação e um retake mais curtos pelo meio. Sem portas mecânicas nem teleportes.

Os dois sites são diferentes: o A (Lagar) é um pátio aberto com o lagar de granito (plataforma de 1 m), a prensa e a
latada; o B (Tonéis) é o armazém dos tonéis, meio coberto, com tonéis de 4 m em filas (lutas de perto) e o mezanino da
prova a 2,6 m. Os caminhos de fora também: para o A a vinha aberta (Vines), para o B o túnel do comboio (Tunnel) e a
plataforma da estação (Platform).

Coordenadas: metros, Y para cima, +X leste, +Z sul. Defensores a norte (Z negativo), atacantes a sul (o rio Douro
atrás do cais dos atacantes, sem chão: cair à água é morrer, como o mar do LOTA).
O mapa é pintado numa grelha de 0,5 m (parede, chão, bloco maciço, água); depois as células iguais juntam-se em caixas
(greedy). As caixas nunca se sobrepõem (verificado no fim).

Uso: python3 tools/gen_map_adega.py   -> game/data/map_adega.json e tools/out/adega.png (vista de cima)
"""
import json, math, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from map_scale import escalar

# escala horizontal à saída (tools/map_scale.py): a planta é desenhada nas medidas originais e encolhida em X e Z
# para a escala do Valorant (13/12), tirando colunas e filas repetidas; as alturas e os detalhes não mudam
ESCALA = 0.75

RES = 0.5
X0, X1, Z0, Z1 = -72.0, 72.0, -70.0, 58.0
NX, NZ = int((X1 - X0) / RES), int((Z1 - Z0) / RES)
WALL_H, EDGE_H = 6.5, 9.0
RIVER = -1.2        # nível da água do Douro (o cais fica a 0)
RIVERWALL = 1.5     # muro do cais: não se salta (como o muro do mar do LOTA)
LAGAR = 1.0         # tanque de granito do lagar (A), plataforma
LOFT = 2.6          # mezanino da prova (B)
BOARD_H = 3.0       # altura das Tábuas (lintel por cima)
BOARD_HP = 400
ROOF_Y0, ROOF_Y1 = 5.4, 5.7
CAP = 0.15

(M_FLOOR, M_WALL, M_TRIM, M_CRATE, M_METAL, M_SITE_A, M_SITE_B, M_ATK, M_DEF, M_PLAT, M_MID,
 M_WATER, M_ROOF, M_OAK, M_SITE_C, M_VINE) = range(16)

# célula: ('W', altura) parede | ('F', nível, material) chão | ('S', topo, material, tampa) bloco | ('V',) água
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
def water(x0, z0, x1, z1): paint(x0, z0, x1, z1, ('V',))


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
floor(-12, -64, 12, -52, M_DEF)                 # Defender Spawn (Manor: o terreiro da casa da quinta, no alto)
floor(-14, 32, 14, 44, M_ATK)                   # Attacker Spawn (Quay: o cais do rio)
floor(-22, 44, 22, 47)                          #   beira do cais
water(-22, 47.5, 22, Z1)                        #   o rio Douro (sem chão)
# --- rotação dos defensores por trás dos sites ---
floor(-40, -60, -12, -54)                       # West Hall (corredor da casa para o A)
floor(-42, -54, -36, -48)                       #   desce para o canto nordeste do A
floor(12, -60, 40, -54)                         # East Hall
floor(36, -54, 40, -48)                         #   desce para o canto noroeste do B
# --- sites ---
floor(-64, -48, -34, -16, M_SITE_A)             # A Site (Lagar): pátio aberto do lagar
floor(34, -48, 62, -16, M_SITE_B)               # B Site (Vat Hall): armazém dos tonéis, meio coberto
# --- meio: Terreiro, Tanoaria (A), Engarrafamento (B), Adega (defensores), Arco (atacantes) ---
floor(-12, -16, 12, 4, M_MID)                   # Courtyard (Terreiro)
floor(-33.5, -32, -16, -14)                     # Cooperage (Tanoaria)
floor(-33.5, -42, -28, -32)                     #   Cask Room: passagem da Tanoaria até às Tábuas (beco sem saída fechadas)
floor(-16, -16, -12, -12)                       #   porta do Terreiro para a Tanoaria
floor(16, -32, 33.5, -14)                       # Bottling (Engarrafamento)
floor(28, -42, 33.5, -32)                       #   Crate Room: passagem do Engarrafamento até às Tábuas
floor(12, -16, 16, -12)                         #   porta do Terreiro para o Engarrafamento
floor(-34, -20, -33.5, -16)                     # A Link: porta da Tanoaria para o canto sudeste do A
floor(33.5, -20, 34, -16)                       # B Link: porta do Engarrafamento para o canto sudoeste do B
floor(-34, -41, -33.5, -38)                     # A Boards (parede de tábuas, partível): dá para o fundo do A
floor(33.5, -41, 34, -38)                       # B Boards: dá para o fundo do B, junto aos tonéis
floor(2, -52, 8, -36)                           # Cellar (Adega): os defensores descem para o meio
floor(-4, -36, 8, -30)                          #   cotovelo
floor(-4, -30, 2, -16)                          #   sai no norte do Terreiro
floor(4, 4, 10, 22)                             # Arch (atacantes -> Terreiro)
floor(-12, 22, 10, 26)
floor(-12, 26, -6, 32)
# --- caminho A (oeste): átrio, vinha, A Main ---
floor(-46, 32, -14, 42)                         # A Lobby
floor(-46, 18, -38, 32)                         #   Lane
floor(-66, -4, -38, 18)                         # Vines (vinha em latada, aberta)
floor(-58, -16, -50, -4)                        # A Main (entra no A pelo sul)
# --- caminho B (leste): átrio, túnel do comboio, plataforma da estação, B Main ---
floor(14, 32, 50, 42)                           # B Lobby
floor(44, 4, 52, 32)                            # Tunnel (túnel da linha do Douro, coberto)
floor(44, -8, 64, 4)                            # Platform (plataforma da estação)
floor(52, -16, 60, -8)                          # B Main (entra no B pelo sul)

# --- alturas ---
solid(-50, -40, -42, -35, LAGAR, M_TRIM)        # Lagar: tanque de granito (1 m), sobe-se pelos degraus
stairs(-42, -40, -40, -35, 0.0, LAGAR, '-x', 2)
floor(54, -48, 62, -40, M_PLAT, LOFT)           # Loft: mezanino da prova no canto nordeste do B
stairs(54, -40, 56, -32, 0.0, LOFT, '-z', 8)    # escada encostada (sobe para norte)

# bordas do mapa mais altas
for j in range(NZ):
    for i in range(NX):
        if grid[j][i][0] == 'W' and (i < 2 or j < 2 or i >= NX - 2 or j >= NZ - 2):
            grid[j][i] = ('W', EDGE_H)
# muro do cais (depois das bordas): entre o chão do cais e a água
solid(-22, 47, 22, 47.5, RIVERWALL, M_TRIM)

# remate de pedra na beira do mezanino (célula elevada com vizinho mais baixo que não seja degrau)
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


def touches_water(a, b, c, d):
    i0, i1, j0, j1 = ci(a), ci(c), cj(b), cj(d)
    for j in range(j0 - 1, j1 + 1):
        for i in range(i0 - 1, i1 + 1):
            if 0 <= i < NX and 0 <= j < NZ and grid[j][i][0] == 'V': return True
    return False


for k, rects in greedy(lambda c: None if c[0] == 'V' else c).items():
    for (a, b, c, d) in rects:
        if k[0] == 'W':
            box(a, 0, b, c, k[1], d, M_WALL)
            if touches_water(a, b, c, d): box(a, RIVER - 1.0, b, c, 0, d, M_WALL)   # alicerce até debaixo de água
        elif k[0] == 'F': box(a, min(-1.0, k[1] - 1.0), b, c, k[1], d, k[2])
        else:
            top, mat, cap = k[1], k[2], k[3]
            if cap is None: box(a, -1, b, c, top, d, mat)
            else:
                box(a, -1, b, c, top - CAP, d, mat)
                box(a, top - CAP, b, c, top, d, cap)
box(-22, RIVER - 1.0, 47, 22, -1.0, 47.5, M_TRIM)          # face do cais por baixo do muro, até à água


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


def barrel_stack(x, z, n=2, along='x'):
    """pipas deitadas em fila (caixas escuras de carvalho com aros de ferro): cobertura de 1,4 m"""
    w = 1.4 * n
    sx, sz = (w, 1.4) if along == 'x' else (1.4, w)
    crate(x, z, sx, sz, 1.4, M_OAK)


VINES = []
def vine(x0, z0, x1, z1, h=1.1):
    """fileira de vinha em latada baixa (1,1 m): esconde quem está agachado, não quem está de pé"""
    crate((x0 + x1) / 2, (z0 + z1) / 2, x1 - x0, z1 - z0, h, M_VINE)
    VINES.append([x0, z0, x1, z1])


# ---------------- A SITE (Lagar): tanque de granito, prensa, pipas, latada ----------------
crate(-48.5, -38.0, 2.0, 2.0, 1.2, M_OAK, y=LAGAR)          # dorna em cima do lagar (cobertura para quem lá sobe)
crate(-56, -30, 2.4, 2.4, 2.6, M_OAK)                     # Press: prensa de vara (viga e peso de granito)
box(-56.3, 2.6, -36.0, -55.7, 3.0, -24.0, M_OAK)          #   vara da prensa (suspensa, passa-se por baixo)
barrel_stack(-61, -44, 2, 'z')                            # pipas no canto noroeste
crate(-38, -26, 2.0, 2.0, 1.6)                            # caixas junto ao A Link
crate(-38, -23.4, 1.2, 1.2, 1.0)
barrel_stack(-58, -20, 2)                                 # pipas junto ao A Main
crate(-51, -21, 2.0, 1.6, 1.6)                            # caixas à saída do A Main (abrigo para entrar no site)
crate(-44, -45, 1.6, 1.6, 1.6, M_METAL)                   # bomba do vinho junto à descida do West Hall
crate(-50, -26, 1.4, 1.4, 1.0)                            # caixa baixa no meio
# latada: postes finos e ripas a 3 m por cima do lado sul do pátio (sombra, não tapa o caminho)
for px in (-62.0, -52.0, -42.0):
    for pz in (-24.0, -18.0):
        crate(px, pz, 0.3, 0.3, 3.0, M_OAK)
for pz in (-24.0, -18.0):
    box(-62.3, 3.0, pz - 0.15, -41.7, 3.2, pz + 0.15, M_OAK)
for k in range(9):
    px = -61.5 + k * 2.4
    box(px, 3.2, -25.0, px + 0.5, 3.35, -17.0, M_VINE)
# ---------------- B SITE (Tonéis): tonéis de 4 m em filas, mezanino da prova ----------------
for (vx, vz) in ((44, -44), (40, -30), (50, -26), (52, -38)):
    crate(vx, vz, 3.4, 3.4, 4.0, M_OAK)                   # Vats: tonéis (cobertura alta, lutas de perto)
    for hy in (0.5, 3.3):                                  # arcos de ferro à volta (só se veem: 4 cm de saliência)
        x0, x1, z0, z1 = vx - 1.7, vx + 1.7, vz - 1.7, vz + 1.7
        box(x0 - 0.04, hy, z0 - 0.04, x1 + 0.04, hy + 0.12, z0, M_METAL)
        box(x0 - 0.04, hy, z1, x1 + 0.04, hy + 0.12, z1 + 0.04, M_METAL)
        box(x0 - 0.04, hy, z0, x0, hy + 0.12, z1, M_METAL)
        box(x1, hy, z0, x1 + 0.04, hy + 0.12, z1, M_METAL)
crate(45, -36, 2.0, 2.0, 1.0)                             # caixas de garrafas no corredor dos tonéis
crate(43, -22, 2.0, 2.0, 1.6)                             # caixas junto ao B Link
crate(58, -26, 2.4, 1.6, 1.6, M_METAL)                    # bomba de trasfega
crate(37, -20, 1.4, 1.4, 1.0)                             # junto ao B Link
crate(60, -18, 1.6, 1.6, 1.6)                             # junto ao B Main
crate(58.5, -46.5, 1.4, 1.4, 1.0, M_OAK, y=LOFT)          # barril no mezanino
# telhado do armazém por cima da metade norte do B (o sul é pátio)
box(34.0, ROOF_Y0, -48.0, 62.0, ROOF_Y1, -36.0, M_ROOF)
for px in (40.0, 48.0):                                    # pilares do telhado
    box(px - 0.4, 0.0, -36.4, px + 0.4, ROOF_Y0, -35.6, M_TRIM)
# ---------------- MEIO ----------------
crate(0, -4, 2.4, 2.4, 1.1, M_TRIM)                        # Well: poço de granito no meio do Terreiro
box(-0.15, 1.1, -5.0, 0.15, 2.6, -4.7, M_OAK)              #   cegonha do poço (postes e travessa)
box(-0.15, 1.1, -3.3, 0.15, 2.6, -3.0, M_OAK)
box(-0.15, 2.6, -5.0, 0.15, 2.8, -3.0, M_OAK)
barrel_stack(-8, 1, 2)                                    # pipas no Terreiro
crate(8, -12, 2.0, 2.0, 1.6)
crate(6, 1, 1.4, 1.4, 1.0)
crate(9.5, -1.5, 2.0, 1.6, 1.6)                          # caixas à saída do Arco (abrigo para entrar no Terreiro)
crate(-25, -22, 3.0, 2.0, 1.0, M_OAK)                     # Cooperage: banca do tanoeiro
barrel_stack(-20, -29, 2)
crate(-30, -17, 1.4, 1.4, 1.6, M_OAK)
crate(24, -24, 2.4, 1.6, 1.6, M_METAL)                    # Bottling: máquina de engarrafar
crate(20, -30, 1.6, 1.6, 1.0)
crate(30, -17, 1.4, 1.4, 1.6)
crate(4, -48, 1.2, 1.2, 1.0, M_OAK)                       # Cellar
# ---------------- CAMINHOS ----------------
crate(-30, 37, 6.0, 2.4, 1.6, M_OAK)                      # A Lobby: carroça das pipas
crate(-42, 39, 1.6, 1.6, 1.0)
for k, z in enumerate((14.0, 9.0, 4.0, -1.0)):            # Vines: fileiras de vinha (este-oeste, desencontradas)
    if k % 2 == 0: vine(-64, z, -52, z + 0.6)
    else: vine(-56, z, -44, z + 0.6)
crate(-42, 12, 1.6, 1.6, 1.6, M_CRATE)                    # cestos da vindima
crate(-54, -10, 1.4, 1.4, 1.0)                            # A Main
crate(30, 37, 2.0, 2.0, 1.0)                              # B Lobby
crate(44, 39, 1.6, 1.6, 1.6, M_METAL)
crate(48, 20, 1.4, 1.4, 1.0)                              # Tunnel
crate(60, -2, 3.0, 1.6, 1.2, M_METAL)                     # Platform: carrinho das malas
crate(48, 0, 1.4, 1.4, 1.6)
crate(50.5, 1.2, 2.4, 1.6, 1.6, M_CRATE)                 # malas à saída do túnel (abrigo para sair)
crate(45.5, -5, 1.6, 1.6, 1.0)
# spawns: cobertura baixa
crate(-6, 36, 2.0, 1.2, 1.0, M_METAL)
crate(6, 40, 2.0, 1.2, 1.0, M_METAL)
crate(-3, -60, 2.0, 1.2, 1.0, M_METAL)
crate(3, -60, 2.0, 1.2, 1.0, M_METAL)
# telhado do túnel (o túnel da linha do comboio é coberto)
box(44.0, 4.2, 4.0, 52.0, 4.6, 32.0, M_ROOF)

# Tábuas: paredes de tábuas partíveis (caixas dinâmicas do servidor, meta.doors com kind "boards") e o lintel por cima
DOORS = []
for did, x0, x1, nx in (("A", -34.0, -33.5, 1), ("B", 33.5, 34.0, -1)):
    box(x0, BOARD_H, -41.0, x1, WALL_H, -38.0, M_WALL)
    DOORS.append({"id": did, "kind": "boards", "box": [x0, 0.0, -41.0, x1, BOARD_H, -38.0], "hp": BOARD_HP, "n": [nx, 0]})

# fora do mapa (só para ver): a outra margem do Douro, socalcos de xisto com vinha a subir a encosta
for k in range(7):
    z0 = 84.0 + k * 7.0
    top = 1.0 + k * 3.2
    box(-140.0, RIVER, z0, 140.0, top, z0 + 7.0, M_WALL if k % 2 else M_TRIM)
    for q in range(-136, 136, 4):
        box(q, top, z0 + 1.0, q + 2.6, top + 1.1, z0 + 1.6, M_VINE)
        box(q + 1.0, top, z0 + 4.0, q + 3.6, top + 1.1, z0 + 4.6, M_VINE)
# o barco rabelo atracado no rio, à vista do cais (casco escuro, popa alta, vela enrolada)
box(-16.0, RIVER, 61.0, 8.0, 0.2, 64.0, M_OAK)
box(-17.5, RIVER, 61.6, -16.0, 0.9, 63.4, M_OAK)
box(8.0, RIVER, 61.6, 9.6, 1.6, 63.4, M_OAK)
box(-3.6, 0.2, 62.3, -3.0, 5.2, 62.9, M_OAK)                 # mastro
box(-9.0, 5.2, 62.4, 3.0, 5.6, 62.8, M_TRIM)                 # verga com a vela enrolada
box(-3.6, 5.6, 62.3, -3.0, 7.0, 62.9, M_OAK)
box(-14.0, 0.2, 61.4, -10.0, 1.4, 63.6, M_CRATE)             # pipas a bordo
for q in (-9.0, -6.0, 0.0, 3.0):
    box(q, 0.2, 61.6, q + 2.0, 1.0, 63.4, M_OAK)

# ---------------- verificação: nenhuma sobreposição de volumes ----------------
def overlap(a, b):
    return all(a[k] < b[k + 3] - 1e-6 and b[k] < a[k + 3] - 1e-6 for k in range(3))
bad = [(i, j) for i in range(len(boxes)) for j in range(i + 1, len(boxes)) if overlap(boxes[i], boxes[j])]
if bad:
    for i, j in bad[:10]: print("SOBREPOSTAS", boxes[i], boxes[j])
    sys.exit(1)

# ============================================================ meta
CALLOUTS = [
    ["Defender Spawn", 0, -58], ["Attacker Spawn", 0, 38],
    ["A Site", -50, -30], ["Lagar", -44.5, -37.5], ["Press", -56, -33], ["A Main", -54, -12], ["A Link", -36, -18],
    ["A Boards", -31, -39.5], ["Pump", -41, -45], ["Cask Room", -31, -35], ["West Hall", -26, -57], ["Pergola", -48, -20],
    ["B Site", 48, -30], ["Vats", 44, -40], ["Loft", 58, -44], ["B Main", 56, -12], ["B Link", 36, -18],
    ["B Boards", 31, -39.5], ["Crate Room", 31, -35], ["East Hall", 26, -57],
    ["Courtyard", 0, 0], ["Well", 0, -7], ["Cooperage", -24, -27], ["Bottling", 24, -28], ["Cellar", 5, -44], ["Arch", 7, 16],
    ["A Lobby", -30, 34], ["Vines", -52, 6], ["Lane", -42, 25], ["B Lobby", 32, 34], ["Tunnel", 48, 16], ["Platform", 56, -3],
]

def spawn_pts(c, yaw):
    return [[c[0] + ox, 0, c[1] + oz, round(yaw, 4)] for ox, oz in [(-4, -2), (4, -2), (-4, 2), (4, 2), (0, 0)]]

meta = {
    "name": "ADEGA",
    "theme": "adega",
    "hook": "Open a new door? Each site has a wall of old boards facing a mid room (the Cooperage for A, Bottling for B). "
            "They are shut every round, stop bullets and break under fire or the knife (400 hp: half a rifle magazine). "
            "Broken, the wall is a third way into the site, deeper than the normal mid door, until the round ends. "
            "Breaking it is loud and costs bullets, so defenders hear it coming; defenders can break it too, for a "
            "shorter rotation and retake through mid.",
    "bounds": [X0, Z0, X1, Z1],
    "spawns": {"atk": spawn_pts((0, 38), 0.0), "def": spawn_pts((0, -58), math.pi)},
    "buy": {"atk": [-14, 32, 14, 44], "def": [-12, -64, 12, -52]},
    "sites": {"A": [-60, -44, -40, -22], "B": [38, -42, 58, -20]},
    "orbs": [[-52, 0, 10], [0, 0, 6], [48, 0, -4]],
    "callouts": CALLOUTS,
    "sea": RIVER,
    "heights": [{"id": "Lagar", "box": [-50, LAGAR - 0.15, -40, -42, LAGAR, -35]},
                {"id": "Loft", "box": [54, LOFT - 0.15, -48, 62, LOFT, -40]}],
    "doors": DOORS,
    "vines": VINES,
    # pontos dos bots: [callout, dx, dz, altura]
    "bots": {
        "A": {"entry": [["A Main", 0, 0], ["A Link", 0, 0]], "hold": [["Press", 0, 0], ["Pump", -4.5, -1.5], ["A Site", -11.5, -17.5]], "look": "A Main"},
        "B": {"entry": [["B Main", 0, 0], ["B Link", 0, 0]], "hold": [["Vats", 0, -6.5], ["B Site", 10, 1.5], ["B Site", -3, 5.5]], "look": "B Main"},
        "mid": {"hold": [["Well", 0, -6], ["Cellar", 0, 6]], "look": "Courtyard"},
    },
}
out = {"version": 2, "meta": meta, "boxes": boxes}
here = os.path.dirname(os.path.abspath(__file__))
dst = os.path.join(here, "..", "game", "data", "map_adega.json")
json.dump(escalar(out, ESCALA), open(dst, "w"), separators=(",", ":"))
print(f"{len(boxes)} caixas, {X1 - X0:.0f} x {Z1 - Z0:.0f} m antes da escala, {len(DOORS)} paredes de tábuas -> {os.path.relpath(dst)}")

# ============================================================ vista de cima
try:
    from PIL import Image, ImageDraw
    S = 8
    img = Image.new("RGB", (int((X1 - X0) * S), int((Z1 - Z0) * S)), (24, 26, 30))
    dr = ImageDraw.Draw(img)
    cols = {M_FLOOR: (150, 146, 136), M_SITE_A: (150, 140, 128), M_SITE_B: (170, 150, 120), M_ATK: (150, 120, 100),
            M_DEF: (100, 125, 140), M_MID: (160, 150, 130), M_CRATE: (185, 140, 85), M_METAL: (80, 110, 130),
            M_TRIM: (120, 118, 112), M_PLAT: (200, 180, 120), M_ROOF: (90, 96, 100), M_OAK: (110, 70, 45), M_VINE: (80, 140, 60)}
    for j in range(NZ):
        for i in range(NX):
            if grid[j][i][0] == 'V':
                dr.rectangle([i * RES * S, j * RES * S, (i + 1) * RES * S - 1, (j + 1) * RES * S - 1], fill=(40, 80, 90))
    inb = lambda b: b[0] >= X0 - 1e-6 and b[3] <= X1 + 1e-6 and b[2] >= Z0 - 1e-6 and b[5] <= Z1 + 1e-6
    for b in sorted(boxes, key=lambda b: b[4]):
        if not inb(b) or b[6] == M_ROOF or b[1] > 2.0: continue
        if b[6] == M_WALL and b[4] < 10: continue
        col = cols.get(b[6], (60, 60, 60))
        k = 0.6 + 0.4 * min(1.0, max(0.0, b[4] / 3.0))
        col = tuple(int(c * k) for c in col)
        dr.rectangle([(b[0] - X0) * S, (b[2] - Z0) * S, max((b[0] - X0) * S, (b[3] - X0) * S - 1), max((b[2] - Z0) * S, (b[5] - Z0) * S - 1)], fill=col)
    for d in DOORS:
        b = d["box"]
        dr.rectangle([(b[0] - X0) * S, (b[2] - Z0) * S, (b[3] - X0) * S, (b[5] - Z0) * S], fill=(220, 90, 60))
    for r in meta["sites"].values():
        dr.rectangle([(r[0] - X0) * S, (r[1] - Z0) * S, (r[2] - X0) * S, (r[3] - Z0) * S], outline=(255, 220, 0))
    for n, x, z in CALLOUTS: dr.text(((x - X0) * S - 20, (z - Z0) * S - 5), n, fill=(255, 255, 255))
    for t, pts in meta["spawns"].items():
        for p in pts: dr.ellipse([(p[0] - X0) * S - 4, (p[2] - Z0) * S - 4, (p[0] - X0) * S + 4, (p[2] - Z0) * S + 4], fill=(255, 80, 80) if t == "atk" else (80, 200, 255))
    os.makedirs(os.path.join(here, "out"), exist_ok=True)
    img.save(os.path.join(here, "out", "adega.png"))
except ImportError:
    pass
