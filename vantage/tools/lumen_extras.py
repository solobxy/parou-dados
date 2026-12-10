#!/usr/bin/env python3
"""TURF - extras do LUMEN por cima da planta decalcada: portas mecânicas e alturas, com a mesma lógica do Ascent.

Portas: uma em cada site (A no Olive/Tree, B no Bazaar/Market). Persiana metálica que desce do lintel; o interruptor
fica do lado do site.
Alturas: o Balcony (A Heaven) passa a ser uma plataforma elevada sobre o site A, com escadas, parapeito de cobertura
e espaço por baixo (A Hell), como no Ascent; B Heaven ao longo da parede esquerda do site B; e três telhados visitáveis
(A Lobby Roof, Mid Roof, B Main Roof), anexos baixos recortados nos prédios, com escada num vão da fachada.

Acrescenta ao mapa: as paredes do aro (B), os lintéis por cima das portas e meta.doors:
  {"id", "box": [x0, y0, z0, x1, y1, z1] (persiana fechada), "sw": [x, y, z] (interruptor), "n": [nx, nz] (para fora
   do interruptor), "hp"}
Cada altura fica em meta.heights {"id", "box": deck} (o cliente usa-a para o nome do sítio em cima dela).
Idempotente: o que já estiver no mapa não é repetido (as alturas pelo id). Chamado no fim de gen_map_lumen.py; também corre sozinho:
  python3 tools/lumen_extras.py   (altera game/data/map_lumen.json)
"""
import json, os, sys

M_WALL = 1
M_TRIM = 2        # betão (pilares, parapeitos)
M_PLAT = 9        # plataformas e escadas (madeira)
DOOR_H = 4.0      # altura da passagem (a persiana fecha até ao chão)
WALL_H = 6.5

DOORS = [
    # A: entre o Olive (Tree) e o site A; o aro já existe no mapa (paredes de -20,5 a -17,5 e de -13,5 a -10,5)
    {"id": "A", "box": [-17.5, 0.0, -35.25, -13.5, DOOR_H, -34.75], "sw": [-18.35, 1.25, -35.27], "n": [0, -1], "hp": 500,
     "frame": []},
    # B: fim do Bazaar (Market) para o site B; o traçado tinha 12,5 m abertos: aro novo deixa uma porta de 4,5 m
    {"id": "B", "box": [-31.0, 0.0, 16.75, -26.5, DOOR_H, 17.25], "sw": [-25.6, 1.25, 17.27], "n": [0, 1], "hp": 500,
     "frame": [[-36.5, 0.0, 16.75, -31.0, WALL_H, 17.25], [-26.5, 0.0, 16.75, -24.0, WALL_H, 17.25]]},
]


# A Heaven: laje a 2,5 m junto à parede oeste do site A (x -39,5..-35), por cima do Balcony; espaço livre de 2,1 m
# por baixo (A Hell); parapeito virado para o site; escadas encostadas à parede, a descer para sul
HEAVEN_TOP = 2.5
HEAVEN = [
    [-39.5, 2.1, -57.25, -35.0, HEAVEN_TOP, -46.0, M_PLAT],              # laje
    [-35.4, 0.0, -56.9, -35.0, 2.1, -56.5, M_TRIM],                       # pilares do lado do site
    [-35.4, 0.0, -51.8, -35.0, 2.1, -51.4, M_TRIM],
    [-35.4, 0.0, -46.4, -35.0, 2.1, -46.0, M_TRIM],
    [-35.3, HEAVEN_TOP, -57.25, -35.0, HEAVEN_TOP + 1.0, -48.6, M_TRIM],  # parapeito (cobertura); aberto no fim
]
_STEPS = 5
for _i in range(1, _STEPS + 1):
    _top = round(HEAVEN_TOP * (1 - _i / (_STEPS + 1)), 3)
    _z0 = round(-46.0 + (_i - 1) * 0.6, 3)
    HEAVEN.append([-39.5, 0.0, _z0, -37.0, _top, round(_z0 + 0.6, 3), M_PLAT])


# B Heaven: plataforma de 2,5 m ao longo da parede esquerda (oeste) do site B, com escada de 5 degraus a subir para norte
B_HEAVEN = [[-42.5, 2.1, 45.0, -38.0, HEAVEN_TOP, 52.75, M_PLAT]]
for _i in range(_STEPS, 0, -1):
    _z0 = round(45.0 - (_STEPS - _i + 1) * 0.6, 3)
    B_HEAVEN.append([-40.3, 0.0, _z0, -38.0, round(HEAVEN_TOP * _i / (_STEPS + 1), 3), round(_z0 + 0.6, 3), M_PLAT])

# Telhados visitáveis: anexos baixos encostados aos prédios (cobertura a 2,9 m, deck de madeira), com escada metida
# num vão do próprio prédio (não ocupa a rua). Atrás do telhado fica a parede alta do prédio, por isso só se vê para a
# rua da frente (nunca para os spawns: ver o teste server/test/rooftops_test.mjs). Abaixo de 3,2 m, com o corpo a
# começar no chão, para a grelha dos bots ver o telhado e a escada (degraus de 0,41 m < 0,45 m).
ROOF_TOP = 2.9
ROOF_DECK = 0.15
ROOF_DEPTH = 4.0
ROOF_STEPS = 6
ROOF_STEP_D = 0.6
ROOF_STAIR_W = 2.0
ROOFS = [
    # A Lobby Roof (atacantes): parede sul do A Lobby; vê o A Lobby e a boca do A Main, por cima das caixas
    {"id": "A Lobby Roof", "src": [0.5, 0, -62.25, 67.5, 9.0, -36.25, M_WALL], "face": -36.25, "dir": -1,
     "x0": 17.4, "x1": 28.5, "stair": "w", "callout": [23.75, -38.25]},
    # Mid Roof (defensores): fachada norte do Mid Bottom, entre o Bazaar e o Mid Link; vê a Plaza e o Mid Bottom
    {"id": "Mid Roof", "src": [-18.5, 0, 10.25, -2.5, 6.5, 19.25, M_WALL], "face": 10.25, "dir": 1,
     "x0": -16.0, "x1": -6.0, "stair": "w", "callout": [-10.0, 12.25]},
    # B Main Roof: fundo do B Main (prédio a norte); vê o B Main e a ligação ao B Lobby, não o site B
    {"id": "B Main Roof", "src": [-18.5, 0, 42.25, -2.5, 9.0, 63.25, M_WALL], "face": 42.25, "dir": 1,
     "x0": -18.5, "x1": -7.0, "stair": "w", "callout": [-11.75, 44.25]},
]


def _carve(src, x0, z0, x1, z1):
    """Caixa src menos o retângulo XZ (x0, z0, x1, z1): até 4 pedaços com a mesma altura e material."""
    a0, b0, c0, a1, b1, c1, m = src
    x0, x1, z0, z1 = max(x0, a0), min(x1, a1), max(z0, c0), min(z1, c1)
    out = []
    if x0 > a0: out.append([a0, b0, c0, x0, b1, c1, m])
    if x1 < a1: out.append([x1, b0, c0, a1, b1, c1, m])
    if z0 > c0: out.append([x0, b0, c0, x1, b1, z0, m])
    if z1 < c1: out.append([x0, b0, z1, x1, b1, c1, m])
    return out


def roof_boxes(r):
    """Caixas novas de um telhado: anexo, deck, degraus, patamar, parapeito e chaminé. Devolve (caixas, caixa do deck)."""
    f, d = r["face"], r["dir"]
    zin = lambda k: round(f + d * k, 3)                      # k metros para dentro do prédio
    zr = lambda k0, k1: (min(zin(k0), zin(k1)), max(zin(k0), zin(k1)))
    if r["stair"] == "w":
        sx0, sx1, rx0, rx1 = r["x0"], r["x0"] + ROOF_STAIR_W, r["x0"] + ROOF_STAIR_W, r["x1"]
    else:
        sx0, sx1, rx0, rx1 = r["x1"] - ROOF_STAIR_W, r["x1"], r["x0"], r["x1"] - ROOF_STAIR_W
    za, zb = zr(0, ROOF_DEPTH)
    body = ROOF_TOP - ROOF_DECK
    deck = [rx0, body, za, rx1, ROOF_TOP, zb, M_PLAT]
    out = [[rx0, 0.0, za, rx1, body, zb, M_WALL], deck]
    for i in range(1, ROOF_STEPS + 1):                      # degraus a subir para dentro do prédio
        a, b = zr((i - 1) * ROOF_STEP_D, i * ROOF_STEP_D)
        out.append([sx0, 0.0, a, sx1, round(ROOF_TOP * i / (ROOF_STEPS + 1), 3), b, M_PLAT])
    a, b = zr(ROOF_STEPS * ROOF_STEP_D, ROOF_DEPTH)          # patamar no topo da escada
    out.append([sx0, 0.0, a, sx1, ROOF_TOP, b, M_PLAT])
    # parapeito de 1 m na beira da rua, do lado da escada até 60% do telhado (o resto fica aberto para espreitar)
    pl = (rx1 - rx0) * 0.6
    px0, px1 = (rx0, rx0 + pl) if r["stair"] == "w" else (rx1 - pl, rx1)
    a, b = zr(0, 0.3)
    out.append([round(px0, 3), ROOF_TOP, a, round(px1, 3), ROOF_TOP + 1.0, b, M_TRIM])
    # chaminé no canto de trás, do lado aberto
    cx0, cx1 = (rx1 - 1.3, rx1 - 0.5) if r["stair"] == "w" else (rx0 + 0.5, rx0 + 1.3)
    a, b = zr(ROOF_DEPTH - 1.3, ROOF_DEPTH - 0.5)
    out.append([round(cx0, 3), ROOF_TOP, a, round(cx1, 3), ROOF_TOP + 1.6, b, M_TRIM])
    return out, deck[:6]


BOTS = {
    "A": {"entry": [["A Main", 0, 0], ["Olive", 0, 0]], "hold": [["A Site", 2, 2], ["Balcony", 0, 0], ["Olive", -2, 0]], "look": "A Main"},
    "B": {"entry": [["B Main", 0, 0], ["Bazaar", 0, 0]], "hold": [["B Site", 2, -2], ["Dock", 0, 0], ["Bazaar", 0, 0]], "look": "B Main"},
    "mid": {"hold": [["Bakery", 0, 0], ["Mid Bottom", -4, 0]], "look": "Plaza"},
}


def apply(out):
    meta = out["meta"]
    heights = meta.setdefault("heights", [])
    have = {h["id"] for h in heights}
    calls = meta.setdefault("callouts", [])
    named = {c[0] for c in calls}
    if "A Heaven" not in have:
        for b in HEAVEN:
            out["boxes"].append(list(b))
        heights.append({"id": "A Heaven", "box": HEAVEN[0][:6]})
    if "B Heaven" not in have:
        for b in B_HEAVEN:
            out["boxes"].append(list(b))
        heights.append({"id": "B Heaven", "box": B_HEAVEN[0][:6]})
        if "B Heaven" not in named:
            calls.append(["B Heaven", -40.25, 49.0])
    for r in ROOFS:
        if r["id"] in have:
            continue
        src = r["src"]
        k = next(i for i, b in enumerate(out["boxes"]) if b == src)
        out["boxes"].pop(k)
        za, zb = sorted((r["face"], r["face"] + r["dir"] * ROOF_DEPTH))
        out["boxes"] += _carve(src, r["x0"], za, r["x1"], zb)
        bx, deck = roof_boxes(r)
        out["boxes"] += bx
        heights.append({"id": r["id"], "box": deck})
        if r["id"] not in named:
            calls.append([r["id"]] + r["callout"])
    # pontos dos bots (antes eram os nomes do LUMEN escritos no servidor): os mesmos para os sites; o defensor do meio
    # deixa de esperar no meio da Plaza, à vista do Mid Top e do Mid Link (morria aos 10 s em metade das rondas), e
    # passa a segurar o Mid Bottom recuado, encostado ao prédio (docs/map_design.md, «Balance»)
    meta["bots"] = BOTS
    if meta.get("doors"):
        return out
    for d in DOORS:
        for f in d["frame"]:
            out["boxes"].append(f + [M_WALL])
        b = d["box"]
        out["boxes"].append([b[0], DOOR_H, b[2], b[3], WALL_H, b[5], M_WALL])   # lintel
    meta["doors"] = [{k: d[k] for k in ("id", "box", "sw", "n", "hp")} for d in DOORS]
    return out


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    dst = os.path.join(here, "..", "game", "data", "map_lumen.json")
    out = json.load(open(dst))
    n0 = len(out["boxes"])
    apply(out)
    json.dump(out, open(dst, "w"), separators=(",", ":"))
    print(f"{len(out['boxes']) - n0} caixas acrescentadas -> {os.path.relpath(dst)}")
