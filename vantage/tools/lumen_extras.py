#!/usr/bin/env python3
"""TURF - extras do LUMEN por cima da planta decalcada: portas mecânicas e alturas, com a mesma lógica do Ascent.

Portas: uma em cada site (A no Olive/Tree, B no Bazaar/Market). Persiana metálica que desce do lintel; o interruptor
fica do lado do site.
Alturas: o Balcony (A Heaven) passa a ser uma plataforma elevada sobre o site A, com escadas, parapeito de cobertura
e espaço por baixo (A Hell), como no Ascent.

Acrescenta ao mapa: as paredes do aro (B), os lintéis por cima das portas e meta.doors:
  {"id", "box": [x0, y0, z0, x1, y1, z1] (persiana fechada), "sw": [x, y, z] (interruptor), "n": [nx, nz] (para fora
   do interruptor), "hp"}
Idempotente: o que já estiver no mapa não é repetido. Chamado no fim de gen_map_lumen.py; também corre sozinho:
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


def apply(out):
    meta = out["meta"]
    if not meta.get("heights"):
        for b in HEAVEN:
            out["boxes"].append(list(b))
        meta["heights"] = [{"id": "A Heaven", "box": HEAVEN[0][:6]}]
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
