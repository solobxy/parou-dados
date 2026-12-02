"""Agrega as batalhas de Ranked em contagens por mapa, modo e global.

Cada batalha pesa 0.5 ** (idade_em_dias / MEIA_VIDA): as recentes contam mais, por isso os
números acompanham os balanceamentos sem ser preciso saber a data de cada patch.
Guarda contagens (n, vitórias) e não percentagens: quem usa os dados aplica o encolhimento
para 50 % (com poucas batalhas a percentagem não é de confiança).
"""
import json
import time
from collections import defaultdict

JANELA_DIAS = 28
MEIA_VIDA = 7.0
MIN_PAR_MAPA = 3.0     # pares (contra/com) com menos peso do que isto não vão para o ficheiro


def _novo():
    return {"n": 0.0, "brawlers": defaultdict(lambda: [0.0, 0.0]),
            "contra": defaultdict(lambda: [0.0, 0.0]), "com": defaultdict(lambda: [0.0, 0.0])}


def _somar(g, eq, venc, w):
    g["n"] += w
    for lado in (0, 1):
        ganhou = 1.0 if venc == lado else 0.0
        meus = [j["b"] for j in eq[lado]]
        deles = [j["b"] for j in eq[1 - lado]]
        for a in meus:
            s = g["brawlers"][a]
            s[0] += w
            s[1] += w * ganhou
            for b in deles:
                s = g["contra"][f"{a}-{b}"]
                s[0] += w
                s[1] += w * ganhou
            for b in meus:
                if a < b:
                    s = g["com"][f"{a}-{b}"]
                    s[0] += w
                    s[1] += w * ganhou


def _final(g, minimo):
    r = lambda v: [round(v[0], 1), round(v[1], 1)]
    return {
        "n": round(g["n"], 1),
        "brawlers": {str(k): r(v) for k, v in g["brawlers"].items()},
        "contra": {k: r(v) for k, v in g["contra"].items() if v[0] >= minimo},
        "com": {k: r(v) for k, v in g["com"].items() if v[0] >= minimo},
    }


def calcular(db, agora=None):
    agora = agora or time.time()
    desde = agora - JANELA_DIAS * 86400
    mapas, modos, glob = {}, {}, _novo()
    info = {}
    total = 0
    for mapa_id, mapa, modo, venc, ts, equipas in db.execute(
            "SELECT mapa_id, mapa, modo, vencedor, ts, equipas FROM batalhas "
            "WHERE ranked=1 AND ts>=? AND vencedor IS NOT NULL", (desde,)):
        eq = json.loads(equipas)
        w = 0.5 ** (max(0.0, agora - ts) / 86400 / MEIA_VIDA)
        if mapa_id is not None:
            if mapa_id not in mapas:
                mapas[mapa_id] = _novo()
                info[mapa_id] = {"nome": mapa, "modo": modo}
            _somar(mapas[mapa_id], eq, venc, w)
        if modo:
            if modo not in modos:
                modos[modo] = _novo()
            _somar(modos[modo], eq, venc, w)
        _somar(glob, eq, venc, w)
        total += 1
    return {
        "gerado": int(agora), "batalhas": total, "janela_dias": JANELA_DIAS, "meia_vida_dias": MEIA_VIDA,
        "mapas": {str(k): {**info[k], **_final(v, MIN_PAR_MAPA)} for k, v in mapas.items()},
        "modos": {k: _final(v, MIN_PAR_MAPA) for k, v in modos.items()},
        "global": _final(glob, 1.0),
    }
