#!/usr/bin/env python3
"""TURF - mapa LUMEN (bairro de uma vila mediterrânica ao fim da tarde: o velho cinema Cine Lumen no meio, o largo da
fonte com a escadaria da igreja no A, a antiga fábrica de candeeiros no B). Planta própria, desenhada de raiz nesta
grelha: não decalca nenhum mapa do Valorant nem do CS. Dois sites, três caminhos, como os outros mapas
(docs/map_design.md).

Pergunta de desenho (gancho do mapa): FECHAS O CINEMA? O cinema (Cinema) é a sala do meio e o único sítio do meio que
dá diretamente para os dois sites: por um corredor de saída de cada lado (A Exit, B Exit) que acaba numa persiana de
aço (A Shutter, B Shutter) com o interruptor do lado do site. Aberto, é o ataque mais curto a cada site e também a
rotação e o retake mais curtos dos defensores. Fechar uma persiana obriga quem tomou o meio a dar a volta pelas ruas de
fora ou a partir a persiana a tiro (500 de vida, barulho), mas também corta a rotação de quem defende: fechar o cinema
é trocar a rotação rápida por um site mais seguro. Do largo à frente do cinema (Square) há ainda os atalhos para as
ruas de fora (Arches para o A, Tiles para o B): ganhar o meio dá informação e flancos mesmo com as persianas fechadas.

Os sites são diferentes: o A (largo da fonte) é aberto, com a fonte no meio, o quiosque e a escadaria da igreja a 1,2 m
ao longo do lado norte (Steps); o B (fábrica de candeeiros) é meio coberto, com o torno (Lathe), caixas de candeeiros
e o cais de carga a 1,2 m ao longo da parede leste (Dock). As ruas de fora também: para o A a rua da roupa estendida
(Laundry, comprida e aberta) e a praça da cisterna (Cistern); para o B a Ropewalk e a garagem coberta (Garage), de perto.

Coordenadas: metros, Y para cima, +X leste, +Z sul. Defensores a norte (Z negativo, o convento), atacantes a sul.
O mapa é pintado numa grelha de 0,5 m (parede, chão, bloco maciço); depois as células iguais juntam-se em caixas
(greedy). As caixas nunca se sobrepõem (verificado no fim). Materiais e cores: os do tema "lumen" em src/game/level.gd.

Uso: python3 tools/gen_map_lumen.py   -> game/data/map_lumen.json e tools/out/lumen.png (vista de cima)
"""
import json, math, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from map_scale import escalar

# escala horizontal à saída (tools/map_scale.py): a planta é desenhada nas medidas originais e encolhida em X e Z
# para a escala do Valorant (13/12), tirando colunas e filas repetidas; as alturas e os detalhes não mudam
ESCALA = 0.75

RES = 0.5
X0, X1, Z0, Z1 = -64.0, 64.0, -68.0, 62.0
NX, NZ = int((X1 - X0) / RES), int((Z1 - Z0) / RES)
WALL_H, EDGE_H = 6.5, 9.0
STEPS = 1.2         # escadaria da igreja (A)
DOCK = 1.2          # cais de carga da fábrica (B)
DOOR_H = 4.0        # passagem das persianas (lintel por cima)
DOOR_HP = 500
ROOF_Y0, ROOF_Y1 = 5.4, 5.7
CAP = 0.15

# materiais do tema lumen (level.gd MATS)
(M_FLOOR, M_WALL, M_TRIM, M_CRATE, M_METAL, M_SITE_A, M_SITE_B, M_ATK, M_DEF, M_PLAT, M_MID) = range(11)

# célula: ('W', altura) parede | ('F', nível, material) chão | ('S', topo, material, tampa) bloco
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


def stairs(x0, z0, x1, z1, lo, hi, axis, n, mat=M_PLAT):
    """n degraus de lo a hi (exclusivo dos dois) ao longo de axis ('+x' sobe para +X, etc.) dentro do retângulo."""
    L = (x1 - x0) if axis in ('+x', '-x') else (z1 - z0)
    d = L / n
    assert abs(d / RES - round(d / RES)) < 1e-6, f"degraus de {d} m não caem na grelha de {RES} m"
    for k in range(n):
        top = round(lo + (hi - lo) * (k + 1) / (n + 1), 3)
        cell = ('S', top, mat, None)
        if axis == '+x': paint(x0 + k * d, z0, x0 + (k + 1) * d, z1, cell)
        elif axis == '-x': paint(x1 - (k + 1) * d, z0, x1 - k * d, z1, cell)
        elif axis == '+z': paint(x0, z0 + k * d, x1, z0 + (k + 1) * d, cell)
        else: paint(x0, z1 - (k + 1) * d, x1, z1 - k * d, cell)


# ============================================================ PLANTA
# --- spawns ---
floor(-10, -62, 10, -50, M_DEF)                 # Defender Spawn (o claustro do convento, no alto da vila)
floor(-12, 44, 12, 60, M_ATK)                   # Attacker Spawn (a estação, em baixo; 4 m mais funda: equilíbrio à escala nova)
# --- rotação dos defensores por trás dos sites ---
floor(-56, -60, -10, -54)                       # Cloister (galeria do convento para o A)
floor(-33, -54, -29, -50)                       #   desce para o lado norte do A
floor(-38, -50, -24, -47)                       #   corredor por trás do site (do site não se vê o Cloister)
floor(-38, -47, -35, -46)                       #   porta do meio (atrás da fonte)
floor(-27, -47, -24, -46)                       #   porta do canto nordeste
floor(-54, -54, -48, -52)                       #   Church: segunda entrada, pela igreja, para o adro (Steps)
floor(10, -60, 54, -54)                         # Lemon Grove (pomar de limoeiros para o B)
floor(34, -54, 38, -48)                         #   desce para o lado norte do B
floor(27, -48, 44, -45)                         #   corredor por trás do site (do site não se vê o Lemon Grove)
floor(27, -45, 31, -44)                         #   porta do canto noroeste (atrás do torno)
floor(40, -45, 44, -44)                         #   porta do meio
floor(48, -54, 52, -52)                         #   Loading Bay: segunda entrada, para o cais (Dock)
# --- sites ---
floor(-54, -46, -24, -18, M_SITE_A)             # A Site: largo da fonte, aberto
floor(24, -44, 52, -20, M_SITE_B)               # B Site: pátio da fábrica de candeeiros, meio coberto
# --- meio: o cinema, a porta dos artistas (defensores), o largo do cinema (atacantes) ---
floor(-9, -50, -3, -30)                         # Stage Door: os defensores descem por trás do ecrã
floor(-9, -30, 10, -24)                         #   cotovelo (corta a linha de vista do spawn)
floor(4, -24, 10, -14)                          #   entra no cinema pelo canto nordeste
floor(-12, -14, 12, 2, M_MID)                   # Cinema (sala coberta)
floor(-7, 2, -1, 4, M_MID)                      # Box Office: porta sul do cinema
floor(-12, 4, 12, 14, M_MID)                    # Square: largo do cinema
floor(3, 24, 9, 44)                             # Poster Lane: os atacantes sobem para o largo
floor(-6, 18, 9, 24)                            #   cotovelo (sem linha direta do spawn para o cinema)
floor(-6, 14, 0, 18)
floor(-30, -10, -12, -4)                        # A Exit: saída lateral do cinema para o A
floor(-30, -18, -24, -10)                       #   sobe para a A Shutter (sul do A)
floor(12, -10, 30, -4)                          # B Exit
floor(24, -20, 30, -10)                         #   sobe para a B Shutter (sul do B)
# --- caminho A (oeste): átrio, rua da roupa, praça da cisterna, A Main ---
floor(-42, 44, -12, 54)                         # A Lobby
floor(-42, 4, -34, 44)                          # Laundry (rua comprida com roupa estendida)
floor(-62, -12, -34, 4)                         # Cistern (praça da cisterna, aberta: lutas de longe)
floor(-52, -18, -44, -12)                       # A Main (entra no A pelo sul)
floor(-34, 4, -12, 8)                           # Arches: atalho do largo do cinema para a rua do A
# --- caminho B (leste): átrio, Ropewalk, garagem coberta, B Main ---
floor(12, 44, 42, 57)                           # B Lobby (largo: luta aberta à saída do spawn)
floor(36, 10, 42, 44)                           # Ropewalk
floor(36, -10, 54, 10)                          # Garage (coberta)
floor(44, -20, 52, -10)                         # B Main (entra no B pelo sul)
floor(12, 10, 36, 14)                           # Tiles: atalho do largo do cinema para a rua do B (oficina de azulejos)

# --- alturas ---
floor(-54, -46, -42, -41, M_TRIM, STEPS)        # Steps: escadaria/adro da igreja ao longo do lado norte do A
stairs(-42, -46, -40.5, -41, 0.0, STEPS, '-x', 3, M_TRIM)
stairs(-54, -52, -48, -50, 0.0, STEPS, '+z', 4, M_TRIM)   # escada da igreja (vem do Cloister)
floor(-54, -50, -48, -46, M_TRIM, STEPS)        #   porta da igreja para o adro
floor(48, -44, 52, -30, M_PLAT, DOCK)           # Dock: cais de carga ao longo da parede leste do B
stairs(48, -52, 52, -50, 0.0, DOCK, '+z', 4)    #   escada da Loading Bay (vem do Lemon Grove)
floor(48, -50, 52, -44, M_PLAT, DOCK)

# --- aros das persianas (1 m de parede de cada lado da passagem de 4 m) ---
wall(-30, -18.5, -29, -17.5); wall(-25, -18.5, -24, -17.5)     # A Shutter
wall(24, -20.5, 25, -19.5); wall(29, -20.5, 30, -19.5)         # B Shutter

# --- marcos fora do caminho: campanário da igreja (A) e chaminé da fábrica (B) ---
wall(-46, -53, -40, -48, 17.0)
wall(54, -42, 57, -39, 14.0)

# bordas do mapa mais altas
for j in range(NZ):
    for i in range(NX):
        if grid[j][i][0] == 'W' and grid[j][i][1] == WALL_H and (i < 2 or j < 2 or i >= NX - 2 or j >= NZ - 2):
            grid[j][i] = ('W', EDGE_H)

# remate de pedra na beira das alturas (célula elevada com vizinho mais baixo que não seja degrau)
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
                if t is not None and t < c[1] - 0.01 and grid[jj][ii][0] != 'S':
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
        elif k[0] == 'F': box(a, min(-1.0, k[1] - 1.0), b, c, k[1], d, k[2])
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


# ---------------- A SITE (largo da fonte): fonte, quiosque, escadaria da igreja ----------------
crate(-40, -31, 3.4, 3.4, 0.6, M_TRIM)                     # Fountain: tanque de pedra (cobertura baixa no meio)
box(-41.5, 0.6, -32.5, -38.5, 1.0, -29.5, M_METAL)         #   água (lâmina teal dentro do rebordo)
box(-41.7, 0.6, -32.7, -38.3, 1.0, -32.5, M_TRIM)          #   rebordo
box(-41.7, 0.6, -29.5, -38.3, 1.0, -29.3, M_TRIM)
box(-41.7, 0.6, -32.5, -41.5, 1.0, -29.5, M_TRIM)
box(-38.5, 0.6, -32.5, -38.3, 1.0, -29.5, M_TRIM)
box(-40.3, 1.0, -31.3, -39.7, 2.0, -30.7, M_TRIM)          #   coluna
box(-40.8, 2.0, -31.8, -39.2, 2.15, -30.2, M_TRIM)         #   taça
box(-40.15, 2.15, -31.15, -39.85, 2.6, -30.85, M_TRIM)     #   remate
crate(-49, -30, 2.4, 2.4, 2.6, M_METAL)                    # Kiosk: quiosque de jornais (cobertura alta)
box(-50.6, 2.6, -31.6, -47.4, 2.8, -28.4, M_METAL)         #   aba do telhado do quiosque
crate(-47, -22, 2.0, 1.6, 1.6)                             # caixas à saída do A Main (abrigo para entrar)
crate(-33, -23, 2.0, 2.0, 1.6)                             # caixas junto à A Shutter
crate(-31, -38, 1.6, 1.6, 1.0)                             # banco de pedra/caixa baixa junto ao canto nordeste
crate(-29, -43, 1.6, 1.6, 1.6)                             # junto à descida do Cloister
crate(-36, -26, 1.4, 1.4, 1.0)                             # vasos baixos a meio
crate(-51, -40, 1.4, 1.4, 1.0)                             # junto aos degraus (debaixo da escadaria)
crate(-50.5, -43.5, 1.6, 1.6, 1.0, M_CRATE, y=STEPS)       # floreira em cima da escadaria (cobertura para quem lá sobe)
# ---------------- B SITE (fábrica de candeeiros): torno, caixas, cais de carga ----------------
crate(35, -39, 3.0, 2.0, 2.0, M_METAL)                     # Lathe: torno grande (cobertura alta debaixo do telhado)
crate(41, -30, 2.4, 2.4, 1.6)                              # Lanterns: pilha de caixas de candeeiros
crate(41, -27.6, 1.2, 1.2, 1.0)
crate(31, -28, 1.6, 1.6, 1.0)                              # junto à B Shutter (baixa)
crate(46, -23, 2.0, 1.6, 1.6)                              # caixas à saída do B Main
crate(28, -42, 1.6, 1.6, 1.6)                              # canto noroeste, junto à descida do Lemon Grove
crate(44, -40, 1.6, 1.6, 1.0, M_METAL)                     # bancada de soldar
crate(50.5, -41.5, 1.4, 1.4, 1.0, M_CRATE, y=DOCK)         # caixa em cima do cais
crate(50, -30.5, 4.0, 1.0, 1.4, M_TRIM, y=DOCK)            # parapeito no topo sul do cais (de pé espreita-se, agachado não)
# telhado da fábrica por cima da metade norte do B (o sul é pátio)
box(24.0, ROOF_Y0, -44.0, 52.0, ROOF_Y1, -35.0, M_TRIM)
for px in (32.0, 42.0):                                    # pilares do telhado
    box(px - 0.4, 0.0, -35.4, px + 0.4, ROOF_Y0, -34.6, M_TRIM)
# ---------------- MEIO: o cinema ----------------
box(-12.0, ROOF_Y0, -14.0, 12.0, ROOF_Y1, 2.0, M_TRIM)     # telhado do cinema
for px, pz in ((-7.0, -9.0), (7.0, -9.0), (-7.0, -2.0), (7.0, -2.0)):
    crate(px, pz, 0.8, 0.8, ROOF_Y0, M_TRIM)               # pilares
crate(-6.5, -5.5, 5.0, 1.0, 0.9, M_PLAT)                    # Seats: filas de cadeiras de madeira (baixas, com corredores)
crate(5.5, -5.5, 5.0, 1.0, 0.9, M_PLAT)
crate(-1.0, -9.5, 5.0, 1.0, 0.9, M_PLAT)
box(-10.5, 1.0, -13.98, 2.5, 4.6, -13.9, M_TRIM)           # o ecrã pintado na parede norte (só se vê)
crate(-10, -12, 1.6, 1.6, 1.6)                             # bobinas e caixas no canto
crate(-10, 0.5, 1.6, 1.4, 1.0)
# ---------------- largo do cinema e atalhos ----------------
crate(5, 8, 1.8, 1.8, 2.2, M_METAL)                         # Square: candeeiro grande / quiosque de bilhetes
box(-8.5, 3.2, 4.0, 0.5, 3.45, 5.6, M_METAL)                # marquise do cinema por cima da Box Office
crate(-6, 11, 2.0, 1.4, 1.0)
crate(9.5, 12.5, 1.6, 1.4, 1.6)
crate(-22, 6, 1.6, 1.6, 1.0)                                # Arches
crate(24, 12, 1.4, 1.4, 1.6)                                # Tiles: paletes de azulejos
crate(6, 30, 1.4, 1.4, 1.0)                                 # Poster Lane
# ---------------- CAMINHOS ----------------
crate(-28, 50, 5.0, 2.0, 1.6, M_METAL)                     # A Lobby: carrinha de entregas
crate(-38, 46, 1.6, 1.6, 1.0)
crate(-37, 30, 1.6, 1.6, 1.6)                               # Laundry: cestos e caixas desencontrados
for k, lz in enumerate((38.0, 31.0, 24.0, 17.0, 10.0)):    # Laundry: estendais de lado a lado, por cima da cabeça
    box(-42.0, 3.55, lz - 0.02, -34.0, 3.6, lz + 0.02, M_TRIM)          #   corda
    for q in range(3):                                                  #   lençóis pendurados (cores alternadas)
        sx = -41.6 + q * 2.4 + (k % 2) * 0.6
        box(sx, 2.9, lz - 0.03, sx + 1.6, 3.55, lz + 0.03, M_METAL if (q + k) % 2 else M_CRATE)
crate(-39.5, 18, 1.6, 1.6, 1.0)
crate(-36.5, 9, 1.6, 1.6, 1.6)
crate(-48, -9, 2.6, 2.6, 1.1, M_TRIM)                       # Cistern: boca da cisterna (pedra)
crate(-58, -10, 1.6, 1.6, 1.6)
crate(-38, -9, 2.0, 1.6, 1.6)
crate(-46, -14, 1.4, 1.4, 1.0)                              # A Main
crate(30, 55.5, 2.0, 2.0, 1.0)                              # B Lobby
crate(40.5, 47, 1.6, 1.6, 1.6, M_METAL)
crate(39, 26, 1.4, 1.4, 1.0)                                # Ropewalk
crate(46, 1, 5.0, 2.4, 1.4, M_METAL)                        # Garage: carro velho
crate(51, 7, 1.6, 1.6, 1.6)
crate(39, -6, 2.0, 1.6, 1.6)
crate(50, -13, 1.4, 1.4, 1.0)                               # B Main
box(36.0, 4.2, -10.0, 54.0, 4.6, 10.0, M_TRIM)              # telhado da garagem
# spawns: cobertura baixa
crate(-9, 47, 2.0, 1.2, 1.0, M_METAL)
crate(9, 53, 2.0, 1.2, 1.0, M_METAL)
crate(-3, -60, 2.0, 1.2, 1.0, M_METAL)
crate(3, -60, 2.0, 1.2, 1.0, M_METAL)

# Persianas: portas mecânicas (caixas dinâmicas do servidor, meta.doors) com o interruptor do lado do site e o lintel
DOORS = []
for did, x0, x1, zc, swx in (("A", -29.0, -25.0, -18.0, -29.5), ("B", 25.0, 29.0, -20.0, 29.5)):
    box(x0, DOOR_H, zc - 0.5, x1, WALL_H, zc + 0.5, M_WALL)
    DOORS.append({"id": did, "box": [x0, 0.0, zc - 0.25, x1, DOOR_H, zc + 0.25], "sw": [swx, 1.25, zc - 0.55],
                  "n": [0, -1], "hp": DOOR_HP})

# ---------------- verificação: nenhuma sobreposição de volumes ----------------
def overlap(a, b):
    return all(a[k] < b[k + 3] - 1e-6 and b[k] < a[k + 3] - 1e-6 for k in range(3))
bad = [(i, j) for i in range(len(boxes)) for j in range(i + 1, len(boxes)) if overlap(boxes[i], boxes[j])]
if bad:
    for i, j in bad[:10]: print("SOBREPOSTAS", boxes[i], boxes[j])
    sys.exit(1)

# ============================================================ meta
CALLOUTS = [
    ["Defender Spawn", 0, -56], ["Attacker Spawn", 0, 54],
    ["A Site", -38, -26], ["Fountain", -40, -35.5], ["Kiosk", -49, -26.5], ["Steps", -47, -43.5], ["Church Door", -51, -56], ["A Main", -48, -15],
    ["A Shutter", -27, -21.5], ["A Exit", -22, -7], ["Cloister", -24, -57], ["Church", -30, -36],
    ["B Site", 36, -30], ["Lathe", 35, -42.5], ["Lanterns", 44.5, -30], ["Dock", 50, -36], ["Loading Bay", 50, -57], ["B Main", 48, -15],
    ["B Shutter", 27, -23.5], ["B Exit", 20, -7], ["Lemon Grove", 24, -57],
    ["Cinema", 0, -2], ["Screen", -3, -12], ["Backstage", -6, -40], ["Stage Door", 7, -19], ["Box Office", -4, 3], ["Square", -3, 8],
    ["Poster Lane", 6, 32], ["Arches", -26, 6], ["Tiles", 28, 12],
    ["A Lobby", -30, 47], ["Laundry", -38, 24], ["Cistern", -50, -3], ["B Lobby", 26, 50], ["Ropewalk", 39, 32],
    ["Garage", 44, -5],
]

def spawn_pts(c, yaw):
    return [[c[0] + ox, 0, c[1] + oz, round(yaw, 4)] for ox, oz in [(-4, -2), (4, -2), (-4, 2), (4, 2), (0, 0)]]

meta = {
    "name": "LUMEN",
    "theme": "lumen",
    "hook": "Shut the cinema? The old Cine Lumen in mid is the only room that leads straight into both sites, through a "
            "side exit that ends in a steel shutter (switch on the site side). Open, it is the shortest attack on each "
            "site and the defenders' fastest rotation and retake. Shut, attackers who took mid must go round by the "
            "outer streets or shoot the shutter down (loud), but the defenders lose their fast rotation too.",
    "bounds": [X0, Z0, X1, Z1],
    "spawns": {"atk": spawn_pts((0, 54), 0.0), "def": spawn_pts((0, -56), math.pi)},
    "buy": {"atk": [-12, 48, 12, 60], "def": [-10, -62, 10, -50]},
    "sites": {"A": [-50, -40, -28, -22], "B": [28, -40, 46, -24]},
    "orbs": [[-56, 0, -4], [50, 0, -4]],
    "callouts": CALLOUTS,
    "heights": [{"id": "Steps", "box": [-54, STEPS - 0.15, -50, -42, STEPS, -41]},
                {"id": "Dock", "box": [48, DOCK - 0.15, -50, 52, DOCK, -30]}],
    "doors": DOORS,
    # pontos dos bots: [callout, dx, dz, altura]
    "bots": {
        "A": {"entry": [["A Main", 0, 0], ["A Shutter", 0, 0]], "hold": [["Kiosk", 0, -6], ["Fountain", 0, -1], ["Church", 0, 0]], "look": "A Main"},
        "B": {"entry": [["B Main", 0, 0], ["B Shutter", 0, 0]], "hold": [["Lathe", 4, 0], ["Dock", 0, -2, DOCK], ["B Shutter", 4, -8]], "look": "B Main"},
        "mid": {"hold": [["Stage Door", 0, -1], ["Backstage", 0, 12]], "look": "Cinema"},
    },
}
out = {"version": 2, "meta": meta, "boxes": boxes}
here = os.path.dirname(os.path.abspath(__file__))
dst = os.path.join(here, "..", "game", "data", "map_lumen.json")
json.dump(escalar(out, ESCALA), open(dst, "w"), separators=(",", ":"))
print(f"{len(boxes)} caixas, {X1 - X0:.0f} x {Z1 - Z0:.0f} m antes da escala, {len(DOORS)} persianas -> {os.path.relpath(dst)}")

# ============================================================ vista de cima
try:
    from PIL import Image, ImageDraw
    S = 8
    img = Image.new("RGB", (int((X1 - X0) * S), int((Z1 - Z0) * S)), (24, 26, 30))
    dr = ImageDraw.Draw(img)
    cols = {M_FLOOR: (150, 146, 136), M_SITE_A: (176, 128, 106), M_SITE_B: (140, 142, 146), M_ATK: (150, 120, 100),
            M_DEF: (100, 125, 140), M_MID: (160, 150, 130), M_CRATE: (185, 140, 85), M_METAL: (80, 140, 135),
            M_TRIM: (200, 195, 180), M_PLAT: (200, 160, 110)}
    inb = lambda b: b[0] >= X0 - 1e-6 and b[3] <= X1 + 1e-6 and b[2] >= Z0 - 1e-6 and b[5] <= Z1 + 1e-6
    for b in sorted(boxes, key=lambda b: b[4]):
        if not inb(b) or b[1] > 2.0: continue
        if b[6] == M_WALL and b[4] < 10: continue
        col = cols.get(b[6], (60, 60, 60))
        k = 0.6 + 0.4 * min(1.0, max(0.0, b[4] / 3.0))
        col = tuple(int(c * k) for c in col)
        dr.rectangle([(b[0] - X0) * S, (b[2] - Z0) * S, max((b[0] - X0) * S, (b[3] - X0) * S - 1), max((b[2] - Z0) * S, (b[5] - Z0) * S - 1)], fill=col)
    for d in DOORS:
        b = d["box"]
        dr.rectangle([(b[0] - X0) * S, (b[2] - Z0) * S, (b[3] - X0) * S, (b[5] - Z0) * S], fill=(60, 200, 190))
    for r in meta["sites"].values():
        dr.rectangle([(r[0] - X0) * S, (r[1] - Z0) * S, (r[2] - X0) * S, (r[3] - Z0) * S], outline=(255, 220, 0))
    for n, x, z in CALLOUTS: dr.text(((x - X0) * S - 20, (z - Z0) * S - 5), n, fill=(255, 255, 255))
    for t, pts in meta["spawns"].items():
        for p in pts: dr.ellipse([(p[0] - X0) * S - 4, (p[2] - Z0) * S - 4, (p[0] - X0) * S + 4, (p[2] - Z0) * S + 4], fill=(255, 80, 80) if t == "atk" else (80, 200, 255))
    os.makedirs(os.path.join(here, "out"), exist_ok=True)
    img.save(os.path.join(here, "out", "lumen.png"))
except ImportError:
    pass
