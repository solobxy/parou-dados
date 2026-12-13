#!/usr/bin/env python3
"""TURF - mapa BRUMA (quinta de chá nos Açores: socalcos de chá, fábrica do chá, casa da pesagem, império do Espírito
Santo, basalto negro e paredes caiadas, nevoeiro da serra). Planta própria, desenhada de raiz nesta grelha: não decalca
nenhum mapa do Valorant nem do CS. É o primeiro mapa com TRÊS sites (A, B e C), como os mapas de três sites do Valorant:
mesma estrutura, escala e ritmo (docs/map_design.md), rotações mais curtas entre sites vizinhos.

Pergunta de desenho (gancho do mapa): DE PÉ OU AGACHADO? Os pés de chá são sebes de 1,35 m: de pé (olhos a 1,62 m)
vê-se por cima de todas e também se é visto; agachado (1,3 m) fica-se escondido mas às cegas. O caminho do C (os
Socalcos) e o site C (as Fileiras) são feitos destas sebes, e há algumas no pátio do meio: cada luta nas fileiras é a
escolha entre informação e segurança. O A (a Fábrica) é o contrário: paredes, máquinas e cobertura inteira (lutas de
perto). Sem portas nem teleportes.

Estrutura de três sites: A a oeste, B ao centro (logo à frente do spawn dos defensores), C a leste; 5 caminhos dos
atacantes (A Long, A Short pela Sala dos Rolos, B Main pelo pátio, C Short pelo Armazém dos Cestos, C Long pelos
Socalcos); o meio (Pátio dos Cestos) liga aos três sites. Os defensores rodam por trás, pelos dois corredores do spawn
(West Hall e East Hall): rotação entre vizinhos mais curta do que nos mapas de dois sites, e A <-> C pelo spawn.

Coordenadas: metros, Y para cima, +X leste, +Z sul. Defensores a norte (Z negativo), atacantes a sul.
O mapa é pintado numa grelha de 0,5 m (parede, chão a um nível, bloco maciço com topo, degraus); depois as células
iguais juntam-se em caixas (greedy). As caixas nunca se sobrepõem (verificado no fim): sem faces sobrepostas (z-fighting).

Uso: python3 tools/gen_map_bruma.py   -> game/data/map_bruma.json e tools/out/bruma.png (vista de cima)
"""
import json, math, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from map_scale import escalar

# escala horizontal à saída (tools/map_scale.py): a planta é desenhada nas medidas originais e encolhida em X e Z
# para a escala do Valorant (13/12), tirando colunas e filas repetidas; as alturas e os detalhes não mudam
ESCALA = 0.7

RES = 0.5
X0, X1, Z0, Z1 = -80.0, 80.0, -92.0, 48.0
NX, NZ = int((X1 - X0) / RES), int((Z1 - Z0) / RES)
WALL_H, EDGE_H = 6.5, 9.0
HEDGE = 1.35      # sebes de chá: acima de quem está agachado (1,3 m), abaixo dos olhos de pé (1,62 m)
ROWS_UP = 1.0     # site C: socalco de cima (Upper Rows) a 1 m
ROOF_Y0, ROOF_Y1 = 4.8, 5.1   # telhado da casa da pesagem (por cima do B)
CAP = 0.15

(M_FLOOR, M_WALL, M_TRIM, M_CRATE, M_METAL, M_SITE_A, M_SITE_B, M_ATK, M_DEF, M_PLAT, M_MID,
 M_UNUSED11, M_ROOF, M_CHAPEL, M_SITE_C, M_HEDGE) = range(16)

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
floor(-14, -86, 14, -74, M_DEF)                 # Defender Spawn (Manor: a casa da quinta, no alto)
floor(-18, 30, 18, 42, M_ATK)                   # Attacker Spawn (Lower Gate: o portão de baixo)
# --- rotação dos defensores por trás dos sites ---
floor(-62, -82, -14, -74)                       # West Hall
floor(-40, -74, -34, -64)                       #   desce para o canto nordeste do A
floor(-58, -74, -52, -64)                       #   e a meio do lado norte (como a porta do meio do C): duas entradas para retomar o A
floor(14, -82, 62, -74)                         # East Hall
floor(34, -74, 40, -64)                         #   desce para o canto noroeste do C
floor(50, -74, 56, -64)                         #   e para o meio das fileiras: duas entradas para retomar o C
floor(-20, -74, -14, -62)                       # B Stairs: duas descidas dos corredores para o B, uma de cada lado
floor(14, -74, 20, -62)                         #   (as rotações A <-> B e B <-> C ficam iguais)
# --- sites ---
floor(-70, -64, -34, -30, M_SITE_A)             # A Site (Factory): pátio da fábrica do chá, máquinas e paredes
floor(-20, -62, 20, -32, M_SITE_B)              # B Site (Weigh House): pátio da pesagem, meio coberto
floor(34, -64, 70, -30, M_SITE_C)               # C Site (Tea Rows): fileiras de chá ao ar livre
floor(58, -64, 70, -56, M_SITE_C, ROWS_UP)      #   Upper Rows: socalco de cima a 1 m, canto nordeste
# --- caminho A Long (oeste): lobby, estrada e cisterna ---
floor(-50, 32, -18, 42)                         # A Lobby
floor(-56, -2, -46, 42)                         # A Long (estrada da quinta)
floor(-62, -12, -46, -2)                        # Cistern (desvio para oeste)
floor(-62, -30, -52, -12)                       # A Main (entra no A pelo sul)
# --- meio: arco, Pátio dos Cestos, B Main em cotovelo, Sala dos Rolos (A Short) e Armazém dos Cestos (C Short) ---
floor(6, 14, 12, 30)                            # Arch (spawn atacante -> pátio, fora do eixo)
floor(-18, -4, 14, 14, M_MID)                   # Basket Yard (pátio do meio)
floor(-18, -22, -12, -4)                        # B Main (sul)
floor(-18, -22, 12, -16)                        #   Weigh Lane (cotovelo para leste)
floor(6, -32, 12, -22)                          #   B Main (norte): entra no B pelo canto sudeste
floor(-24, -2, -18, 4)                          # porta oeste do pátio
floor(-38, -14, -24, 4)                         # Rolling Room (sala dos rolos)
floor(-38, -30, -34, -14)                       #   A Short: entra no A pelo canto sudeste
floor(14, -2, 20, 4)                            # porta leste do pátio
floor(20, -14, 36, 4)                           # Basket Store (armazém dos cestos)
floor(32, -30, 36, -14)                         #   C Short: entra no C pelo canto sudoeste
# --- caminho C Long (leste): os Socalcos, cheios de sebes de chá ---
floor(18, 32, 46, 42)                           # C Lobby
floor(42, -30, 58, 42)                          # Terraces (Socalcos)

# A Link e C Link (10/12, equilíbrio): ligações em cotovelo de cada site de fora para o cimo da escada do B. Dão uma
# segunda entrada para retomar o A e o C (antes todas as retomas vinham pela mesma porta do corredor, em funil) e as
# rotações A <-> B e B <-> C passam a ~8 s por elas
for sx in (-1, 1):
    xa, xb = sorted((sx * 34, sx * 26)); floor(xa, -58, xb, -54)
    xa, xb = sorted((sx * 30, sx * 26)); floor(xa, -68, xb, -54)
    xa, xb = sorted((sx * 30, sx * 20)); floor(xa, -68, xb, -64)

# abrigos baixos encostados à parede norte dos sites de fora, entre as duas portas dos defensores: cobertura para retomar
wall(-51.5, -64, -47.5, -60, 3.5)                   # A: Boiler House (casa da caldeira)
wall(40, -64, 49, -60, 3.5)                     # C: Pickers' Shed (abrigo dos apanhadores; 4 m mais comprido para oeste: equilíbrio, 13/12)
wall(42, -34, 49, -30)                          # C Gate: a boca dos Socalcos aperta para 9 m à entrada do C
wall(-56, -34, -52, -30)                        # A Main: a boca do A aperta para 6 m (o A era o site mais fácil de tomar)

# bordas do mapa mais altas
for j in range(NZ):
    for i in range(NX):
        if grid[j][i][0] == 'W' and (i < 2 or j < 2 or i >= NX - 2 or j >= NZ - 2):
            grid[j][i] = ('W', EDGE_H)

# remate de basalto na beira do socalco de cima (o chão não desenha os lados): célula elevada com vizinho mais baixo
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
# escadas do socalco (depois do remate, para os degraus não virarem remate)
stairs(60, -56, 64, -54, 0.0, ROWS_UP, '-z', 2)     # sobe para norte, do lado das fileiras
stairs(56, -64, 58, -60, 0.0, ROWS_UP, '+x', 2)     # sobe para leste, do lado da descida do East Hall

# Chapel: o império (marco do C) entra na parede leste: bloco de 5 m com a fachada pintada virada para as fileiras
solid(70, -50, 76, -42, 5.0, M_CHAPEL)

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


HEDGES = []
def hedge(x0, z0, x1, z1):
    """sebe de chá (retângulo em planta, 1,35 m): guardada para o teste da pergunta do mapa"""
    crate((x0 + x1) / 2, (z0 + z1) / 2, x1 - x0, z1 - z0, HEDGE, M_HEDGE)
    HEDGES.append([x0, z0, x1, z1])


# ---------------- A SITE (Factory): máquinas do chá, secador, chaminé de basalto ----------------
crate(-58, -50, 6.0, 2.4, 1.2, M_METAL)          # Rollers: linha das máquinas de enrolar (baixa: só esconde agachado; alta dava
                                                 # aos atacantes um sítio seguro para segurar a spike contra as duas portas)
crate(-60.5, -57, 3.0, 3.0, 2.6, M_METAL)        # Dryer: secador (tambor) à frente da porta do meio (cobertura para retomar)
crate(-66, -38, 2.4, 2.4, 1.6)                   # caixas de chá no canto sudoeste
crate(-66, -40.4, 1.4, 1.4, 1.0)
crate(-40, -36, 2.0, 2.0, 1.0)                   # junto ao A Short (do lado do site)
crate(-42.2, -36, 1.4, 1.4, 1.6, M_METAL)
crate(-50, -42, 1.6, 1.6, 1.0)
crate(-64, -60, 1.6, 1.6, 1.6)                   # canto noroeste
box(-70.0, 0.0, -64.0, -67.0, 15.0, -61.0, M_TRIM)   # Chimney: chaminé de basalto no canto (marco, vê-se de longe)
# ---------------- B SITE (Weigh House): plataforma da balança, pilares e telhado ----------------
crate(0, -44, 4.0, 4.0, 1.2, M_PLAT)             # Scales: plataforma da balança no centro (corta as diagonais)
crate(-14, -42, 2.4, 1.6, 1.6, M_METAL)          # carrinho dos cestos
crate(-12, -58, 1.6, 1.6, 1.0)                   # cestos empilhados nos cantos
crate(14, -56, 2.0, 2.0, 1.6)
crate(16, -42, 1.4, 1.4, 1.0)
crate(-5, -36, 1.6, 1.2, 1.0)
for px in (-8.0, 8.0):                            # pilares da casa da pesagem (até ao telhado)
    pz = -54.0
    box(px - 0.5, 0.0, pz - 0.5, px + 0.5, ROOF_Y0, pz + 0.5, M_TRIM)
# ---------------- C SITE (Tea Rows): fileiras de sebes de chá, império, socalco de cima ----------------
hedge(38, -36, 46, -35)                          # fileiras (este-oeste, desencontradas, 3 m entre elas)
hedge(50, -36, 56, -35)
hedge(42, -41, 50, -40)
hedge(54, -41, 62, -40)
hedge(38, -46, 46, -45)
hedge(50, -46, 58, -45)
hedge(44, -51, 52, -50)
hedge(56, -51, 64, -50)
hedge(36, -56, 42, -55)
hedge(46, -56, 54, -55)
crate(66, -42, 2.4, 2.4, 1.6, M_CRATE)           # cestos dos apanhadores
crate(60, -46, 2.4, 1.6, 1.6, M_METAL)           # Tea Cart: carroça do chá (cobertura dura no meio das fileiras)
# equilíbrio (13/12): o C era o site mais fácil depois da escala nova; duas carroças de chá dão cobertura a quem o guarda e retoma
crate(41, -52, 2.4, 1.6, 1.6, M_METAL)           # Tea Cart (oeste)
crate(52, -57, 2.4, 1.6, 1.6, M_METAL)           # Tea Cart (norte, junto ao Pickers' Shed)
crate(41, -48, 1.6, 1.6, 1.6, M_CRATE)           # cestos junto às fileiras de oeste
crate(38, -61, 2.0, 2.0, 1.0)                    # junto à descida do East Hall
crate(64, -61, 1.6, 1.6, 1.0, M_CRATE, y=ROWS_UP) # no socalco de cima
# Chapel: império do Espírito Santo (marco do C) encostado à parede leste, fachada pintada
box(70.0, 5.0, -49.0, 76.0, 6.2, -43.0, M_TRIM)
box(70.0, 6.2, -47.0, 71.5, 8.0, -45.0, M_CHAPEL)
box(69.85, 0.0, -47.0, 70.0, 2.6, -45.0, M_TRIM)        # porta de basalto na fachada
box(70.6, 8.0, -46.15, 70.9, 9.4, -45.85, M_TRIM)       # cruz no campanário
box(70.6, 8.7, -46.6, 70.9, 9.0, -46.15, M_TRIM)
box(70.6, 8.7, -45.85, 70.9, 9.0, -45.4, M_TRIM)
# ---------------- MEIO: Pátio dos Cestos (cestos e algumas sebes), Sala dos Rolos, Armazém dos Cestos ----------------
hedge(-10, 2, -2, 3)                             # sebes do pátio (a pergunta do mapa chega ao meio)
hedge(2, 7, 10, 8)
crate(-6, 10, 2.0, 2.0, 1.0)                     # cestos
crate(8, -1, 2.4, 1.6, 1.6, M_METAL)             # carroça da apanha
crate(-11, -1, 1.4, 1.4, 1.0)
crate(-30, -8, 2.4, 2.4, 1.6, M_METAL)           # Rolling Room: máquina de enrolar
crate(-27, 1, 1.6, 1.6, 1.0)
crate(-34, -2, 1.4, 1.4, 1.6)
crate(28, -8, 2.0, 2.0, 1.6)                     # Basket Store: pilhas de cestos
crate(24, 0, 1.6, 1.6, 1.0)
crate(33, -4, 1.4, 1.4, 1.0)
crate(-15, -12, 1.2, 1.2, 1.0, M_METAL)          # B Main
crate(9.5, -26, 1.2, 1.2, 1.6)
# ---------------- CAMINHOS ----------------
crate(-30, 37, 6.0, 2.4, 1.8, M_METAL)           # A Lobby: carroça do chá
crate(-44, 39, 2.0, 2.0, 1.0)
crate(-51, 12, 2.0, 5.0, 2.6, M_METAL)           # A Long: depósito de água (nicho para esperar)
crate(-48, 0, 1.6, 1.6, 1.0)
crate(-58, -6, 3.0, 3.0, 1.2, M_TRIM)            # Cistern: tanque de basalto
crate(-56, -22, 1.4, 1.4, 1.6)
crate(28, 39, 2.0, 2.0, 1.0)                     # C Lobby
crate(40, 34, 1.6, 1.6, 1.6)
for k, z in enumerate((32.0, 23.0, 14.0, 5.0, -4.0, -13.0, -22.0)):   # Terraces: sebes desencontradas a cada 9 m
    if k % 2 == 0: hedge(42, z, 51, z + 1)       # (9 m cada, sobrepõem-se 2 m no meio: agachado não se vê ao longe)
    else: hedge(49, z, 58, z + 1)
crate(55, 38, 1.4, 1.4, 1.0)
# spawns: cobertura baixa
crate(-6, 32, 2.0, 1.2, 1.0, M_METAL)
crate(6, 38, 2.0, 1.2, 1.0, M_METAL)
crate(-3, -77, 2.0, 1.2, 1.0, M_METAL)
crate(3, -77, 2.0, 1.2, 1.0, M_METAL)

# telhado da casa da pesagem em três faixas com claraboias (só a metade norte do B, por cima da balança)
for z0, z1 in ((-62.0, -58.0), (-56.5, -52.0)):
    box(-16.0, ROOF_Y0, z0, 16.0, ROOF_Y1, z1, M_ROOF)
# fora do mapa (só para ver): criptomérias escuras atrás da casa da quinta e da fábrica
# (tronco e copa em andares, cada vez mais estreitos: a silhueta em cone das criptomérias açorianas)
for k, (tx, tz) in enumerate(((-70, -100), (-52, -104), (-30, -98), (-8, -106), (14, -100), (36, -104), (58, -98), (76, -106),
                               (-92, -60), (-94, -20), (92, -70), (94, -30), (-90, 20), (92, 14))):
    hk = 1.0 + (k % 3) * 0.18
    box(tx - 0.5, 0.0, tz - 0.5, tx + 0.5, 4.0 * hk, tz + 0.5, M_CRATE)
    y = 4.0 * hk
    for w, h in ((6.0, 4.0), (4.6, 4.0), (3.2, 3.6), (1.8, 3.0), (0.8, 1.6)):
        box(tx - w / 2, y, tz - w / 2, tx + w / 2, y + h * hk, tz + w / 2, M_HEDGE)
        y += h * hk

# ---------------- verificação: nenhuma sobreposição de volumes ----------------
def overlap(a, b):
    return all(a[k] < b[k + 3] - 1e-6 and b[k] < a[k + 3] - 1e-6 for k in range(3))
bad = [(i, j) for i in range(len(boxes)) for j in range(i + 1, len(boxes)) if overlap(boxes[i], boxes[j])]
if bad:
    for i, j in bad[:10]: print("SOBREPOSTAS", boxes[i], boxes[j])
    sys.exit(1)

# ============================================================ meta
CALLOUTS = [
    ["Defender Spawn", 0, -82], ["Attacker Spawn", 0, 38],
    ["A Site", -54, -46], ["Rollers", -58, -54], ["Dryer", -60.5, -60], ["Chimney", -66, -58], ["A Main", -57, -26],
    ["A Short", -36, -22], ["West Hall", -28, -78],
    ["B Site", 0, -38], ["Scales", 0, -41], ["Weigh House", 0, -57], ["B Stairs", 17, -68], ["B Main", -15, -9], ["Weigh Lane", 0, -19],
    ["C Site", 52, -48], ["Tea Cart", 60, -44], ["Upper Rows", 62, -58.5], ["Chapel", 67, -46], ["C Short", 34, -22], ["C Main", 50, -26.5], ["East Hall", 28, -78],
    ["Basket Yard", 0, 5], ["Arch", 9, 22], ["Rolling Room", -31, -4], ["Basket Store", 28, -5],
    ["A Lobby", -36, 35], ["A Long", -51, 24], ["Cistern", -54, -7], ["C Lobby", 32, 36], ["Terraces", 50, 10],
]

def spawn_pts(c, yaw):
    return [[c[0] + ox, 0, c[1] + oz, round(yaw, 4)] for ox, oz in [(-4, -2), (4, -2), (-4, 2), (4, 2), (0, 0)]]

meta = {
    "name": "BRUMA",
    "theme": "bruma",
    "hook": "Stand or crouch? The tea bushes are 1.35 m hedges: standing, your eyes (1.62 m) clear every row and you see "
            "far, but you are seen; crouched (1.3 m) you vanish behind them, but you are blind. The C lane (the Terraces) "
            "and C site (the Tea Rows) are made of these rows and mid has a few, so every fight in the rows is a choice "
            "between information and safety. A, the Factory, is the opposite: walls and machines, close fights. Three "
            "sites, no doors, no teleporters.",
    "bounds": [X0, Z0, X1, Z1],
    "spawns": {"atk": spawn_pts((0, 38), 0.0), "def": spawn_pts((0, -82), math.pi)},
    "buy": {"atk": [-18, 30, 18, 42], "def": [-14, -86, 14, -74]},
    "sites": {"A": [-64, -58, -44, -40], "B": [-11, -46, 11, -34], "C": [44, -58, 64, -40]},
    "orbs": [[-51, 0, 6], [0, 0, 11], [50, 0, 0.5]],
    "callouts": CALLOUTS,
    "heights": [{"id": "Upper Rows", "box": [58, ROWS_UP - 0.15, -64, 70, ROWS_UP, -56]},
                {"id": "Scales", "box": [-2, 1.05, -46, 2, 1.2, -42]}],
    "doors": [],
    "hedges": HEDGES,
    # pontos dos bots: [callout, dx, dz, altura]
    "bots": {
        "A": {"entry": [["A Main", 0, 0], ["A Short", 0, 0]], "hold": [["Rollers", 0, 1.5], ["Dryer", -4, 4], ["A Site", 4, 1]], "look": "A Main"},
        "B": {"entry": [["Weigh Lane", 9, -10], ["B Main", 0, 0]], "hold": [["B Site", -6, -8], ["Weigh House", 6, 0], ["Scales", -4, 4]], "look": "Weigh Lane"},
        "C": {"entry": [["C Main", 0, 0], ["C Short", 0, 0]], "hold": [["Tea Cart", 0, -2], ["C Site", -11, -1.5], ["Upper Rows", 0, 0, ROWS_UP]], "look": "C Main"},
        "mid": {"hold": [["Weigh Lane", 0, 0], ["B Main", 0, 4]], "look": "Basket Yard"},
    },
}
out = {"version": 2, "meta": meta, "boxes": boxes}
here = os.path.dirname(os.path.abspath(__file__))
# MAP_OUT: escrever noutro sítio (variantes para medir o equilíbrio sem mexer em game/data)
dst = os.environ.get("MAP_OUT") or os.path.join(here, "..", "game", "data", "map_bruma.json")
json.dump(escalar(out, ESCALA), open(dst, "w"), separators=(",", ":"))
print(f"{len(boxes)} caixas, {X1 - X0:.0f} x {Z1 - Z0:.0f} m antes da escala, {len(HEDGES)} sebes -> {os.path.relpath(dst)}")

# ============================================================ vista de cima
try:
    from PIL import Image, ImageDraw
    S = 8
    img = Image.new("RGB", (int((X1 - X0) * S), int((Z1 - Z0) * S)), (24, 26, 30))
    dr = ImageDraw.Draw(img)
    cols = {M_FLOOR: (150, 146, 136), M_SITE_A: (140, 136, 128), M_SITE_B: (176, 160, 130), M_SITE_C: (150, 110, 84),
            M_ATK: (150, 120, 100), M_DEF: (100, 125, 140), M_MID: (150, 150, 140), M_CRATE: (185, 140, 85),
            M_METAL: (80, 130, 96), M_TRIM: (70, 68, 66), M_PLAT: (200, 180, 120), M_ROOF: (90, 96, 100),
            M_CHAPEL: (60, 110, 190), M_HEDGE: (70, 140, 60)}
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
    img.save(os.path.join(here, "out", "bruma.png"))
except ImportError:
    pass
