"""Agrega as batalhas de Ranked em contagens por faixa de rank, mapa, modo e global.

Pesos: cada batalha pesa 0.5 ** (idade_em_dias / MEIA_VIDA). As recentes contam mais, por isso os
números acompanham os balanceamentos sem ser preciso saber a data de cada patch.

Para não reler milhões de batalhas a cada hora:
  - agregados: contagens sem peso de cada dia UTC (os últimos DIAS_ABERTOS são refeitos a cada hora,
    porque chegam batalhas atrasadas; os mais antigos ficam fechados);
  - bases: soma com peso dos dias fechados, feita uma vez por dia; à hora certa basta multiplicá-la
    pelo decaimento desde então e somar os dias abertos.
Guarda contagens (n, vitórias) e não percentagens: o motor encolhe-as para 50 %.
"""
import json
import time

JANELA_DIAS = 28
MEIA_VIDA = 7.0
DIAS_ABERTOS = 3
DIAS_TENDENCIA = 16
MIN_PAR_MAPA = 3.0
# Faixas pela média do rank dos 6 jogadores (campo trophies dos brawlers no Ranked):
# 10-12 Diamante, 13-15 Mítico, 16-18 Lendário, 19-21 Masters, 22 Pro
FAIXAS = {"todos": 10, "mitico": 13, "alto": 16}


def _vazio():
    return {"n": 0.0, "brawlers": {}, "contra": {}, "com": {}, "bans": {}, "desemp": {}}


def _mais(tab, k, n, w):
    v = tab.get(k)
    if v is None:
        tab[k] = [n, w]
    else:
        v[0] += n
        v[1] += w


def _somar_batalha(g, eq, venc, w):
    g["n"] += w
    for lado in (0, 1):
        ganhou = w if venc == lado else 0.0
        meus = [j[0] for j in eq[lado]]
        deles = [j[0] for j in eq[1 - lado]]
        for a in meus:
            _mais(g["brawlers"], str(a), w, ganhou)
            for b in deles:
                _mais(g["contra"], f"{a}-{b}", w, ganhou)
            for b in meus:
                if a < b:
                    _mais(g["com"], f"{a}-{b}", w, ganhou)
        for j in eq[lado]:
            if j[2] is not None:
                k = str(j[2])
                g["bans"][k] = g["bans"].get(k, 0.0) + w
            # desempenho típico (kills, mortes, dano em milhares) para o resumo pós-jogo
            if len(j) >= 6 and j[3] is not None and j[4] is not None and j[5] is not None:
                d = g["desemp"].setdefault(str(j[0]), [0.0, 0.0, 0.0, 0.0])
                d[0] += w
                d[1] += w * j[3]
                d[2] += w * j[4]
                d[3] += w * j[5]


def _somar_agg(dst, src, f=1.0):
    dst["n"] += src["n"] * f
    for tab in ("brawlers", "contra", "com"):
        d = dst[tab]
        for k, (n, w) in src[tab].items():
            _mais(d, k, n * f, w * f)
    for k, n in src.get("bans", {}).items():
        dst["bans"][k] = dst["bans"].get(k, 0.0) + n * f
    for k, v in src.get("desemp", {}).items():
        d = dst["desemp"].setdefault(k, [0.0, 0.0, 0.0, 0.0])
        for i in range(4):
            d[i] += v[i] * f


def _dia(ts):
    return time.strftime("%Y-%m-%d", time.gmtime(ts))


def _inicio_dia(dia):
    import calendar
    return float(calendar.timegm(time.strptime(dia, "%Y-%m-%d")))


def _agregar(db, ts0, ts1):
    """{faixa: {mapa_id: [mapa, modo, agg]}} das batalhas entre ts0 e ts1 (sem peso)."""
    res = {f: {} for f in FAIXAS}
    for mapa_id, mapa, modo, venc, nivel, equipas in db.execute(
            "SELECT mapa_id, mapa, modo, vencedor, nivel, equipas FROM batalhas "
            "WHERE ranked=1 AND ts>=? AND ts<? AND vencedor IS NOT NULL AND mapa_id IS NOT NULL", (ts0, ts1)):
        eq = json.loads(equipas)
        for faixa, minimo in FAIXAS.items():
            if (nivel or 0) < minimo:
                continue
            m = res[faixa].get(mapa_id)
            if m is None:
                m = res[faixa][mapa_id] = [mapa, modo, _vazio()]
            _somar_batalha(m[2], eq, venc, 1.0)
    return res


def _guardar_dia(db, dia):
    t0 = _inicio_dia(dia)
    res = _agregar(db, t0, t0 + 86400)
    db.execute("DELETE FROM agregados WHERE dia=?", (dia,))
    for faixa, mapas in res.items():
        for mapa_id, (mapa, modo, agg) in mapas.items():
            db.execute("INSERT INTO agregados(dia,faixa,mapa_id,mapa,modo,dados) VALUES(?,?,?,?,?,?)",
                       (dia, faixa, mapa_id, mapa, modo, json.dumps(agg, separators=(",", ":"))))
    db.commit()


def atualizar_dias(db, agora):
    hoje = _inicio_dia(_dia(agora))
    abertos = [_dia(hoje - i * 86400) for i in range(DIAS_ABERTOS)]
    feitos = {r[0] for r in db.execute("SELECT DISTINCT dia FROM agregados")}
    for i in range(JANELA_DIAS):
        dia = _dia(hoje - i * 86400)
        if dia in abertos or dia not in feitos:
            _guardar_dia(db, dia)
    # agregados fora da janela já não servem
    db.execute("DELETE FROM agregados WHERE dia<?", (_dia(hoje - (JANELA_DIAS + 2) * 86400),))
    db.commit()


def atualizar_base(db, agora, forcar=False):
    hoje = _dia(agora)
    r = db.execute("SELECT valor FROM chaves WHERE nome='base_dia'").fetchone()
    if r and r[0] == hoje and not forcar:
        return
    t0 = _inicio_dia(hoje)
    limite_aberto = _dia(t0 - (DIAS_ABERTOS - 1) * 86400)
    limite_janela = _dia(t0 - JANELA_DIAS * 86400)
    bases = {}
    for dia, faixa, mapa_id, mapa, modo, dados in db.execute(
            "SELECT dia, faixa, mapa_id, mapa, modo, dados FROM agregados WHERE dia<? AND dia>=?",
            (limite_aberto, limite_janela)):
        idade = (t0 - (_inicio_dia(dia) + 43200)) / 86400
        f = 0.5 ** (idade / MEIA_VIDA)
        k = (faixa, mapa_id)
        if k not in bases:
            bases[k] = [mapa, modo, _vazio()]
        _somar_agg(bases[k][2], json.loads(dados), f)
    db.execute("DELETE FROM bases")
    for (faixa, mapa_id), (mapa, modo, agg) in bases.items():
        db.execute("INSERT INTO bases(faixa,mapa_id,mapa,modo,t0,dados) VALUES(?,?,?,?,?,?)",
                   (faixa, mapa_id, mapa, modo, t0, json.dumps(agg, separators=(",", ":"))))
    db.execute("INSERT OR REPLACE INTO chaves(nome,valor) VALUES('base_dia',?)", (hoje,))
    db.commit()


def _final(g, minimo):
    r = lambda v: [round(v[0], 1), round(v[1], 1)]
    return {
        "n": round(g["n"], 1),
        "brawlers": {k: r(v) for k, v in g["brawlers"].items()},
        "contra": {k: r(v) for k, v in g["contra"].items() if v[0] >= minimo},
        "com": {k: r(v) for k, v in g["com"].items() if v[0] >= minimo},
        "bans": {k: round(v, 1) for k, v in g["bans"].items()},
    }


def calcular(db, agora=None):
    agora = agora or time.time()
    atualizar_dias(db, agora)
    atualizar_base(db, agora)
    hoje = _inicio_dia(_dia(agora))
    limite_aberto = _dia(hoje - (DIAS_ABERTOS - 1) * 86400)
    saida = {}
    for faixa in FAIXAS:
        mapas, info = {}, {}
        for mapa_id, mapa, modo, t0, dados in db.execute(
                "SELECT mapa_id, mapa, modo, t0, dados FROM bases WHERE faixa=?", (faixa,)):
            f = 0.5 ** (max(0.0, agora - t0) / 86400 / MEIA_VIDA)
            mapas.setdefault(mapa_id, _vazio())
            info[mapa_id] = {"nome": mapa, "modo": modo}
            _somar_agg(mapas[mapa_id], json.loads(dados), f)
        for dia, mapa_id, mapa, modo, dados in db.execute(
                "SELECT dia, mapa_id, mapa, modo, dados FROM agregados WHERE faixa=? AND dia>=?",
                (faixa, limite_aberto)):
            meio = min(agora, _inicio_dia(dia) + 43200)
            f = 0.5 ** (max(0.0, agora - meio) / 86400 / MEIA_VIDA)
            mapas.setdefault(mapa_id, _vazio())
            info[mapa_id] = {"nome": mapa, "modo": modo}
            _somar_agg(mapas[mapa_id], json.loads(dados), f)
        modos, glob = {}, _vazio()
        for mapa_id, agg in mapas.items():
            modo = info[mapa_id]["modo"]
            modos.setdefault(modo, _vazio())
            _somar_agg(modos[modo], agg)
            _somar_agg(glob, agg)
        saida[faixa] = {
            "mapas": {str(k): {**info[k], **_final(v, MIN_PAR_MAPA)} for k, v in mapas.items()},
            "modos": {k: _final(v, MIN_PAR_MAPA) for k, v in modos.items() if k},
            "global": _final(glob, 1.0),
        }
        if faixa == "todos":
            # médias por brawler e modo: [jogos, kills, mortes, dano em milhares]
            saida[faixa]["desempenho"] = {
                k: {b: [round(v[0], 1), round(v[1] / v[0], 2), round(v[2] / v[0], 2), round(v[3] / v[0], 1)]
                    for b, v in agg["desemp"].items() if v[0] >= 5}
                for k, agg in modos.items() if k}
    # por dia e sem peso (para medir o antes e o depois de um balanceamento e o meta a mexer):
    # {faixa: {dia: {"n": batalhas, "b": {brawler: [jogos, vitórias, bans]}}}}, últimos DIAS_TENDENCIA dias
    desde_d = _dia(hoje - DIAS_TENDENCIA * 86400)
    for faixa in ("todos", "mitico"):
        if faixa not in saida:
            continue
        dias = {}
        for dia, dados in db.execute("SELECT dia, dados FROM agregados WHERE faixa=? AND dia>=?", (faixa, desde_d)):
            a = json.loads(dados)
            d = dias.setdefault(dia, {"n": 0.0, "b": {}})
            d["n"] += a.get("n", 0)
            for b, (n, v) in a.get("brawlers", {}).items():
                x = d["b"].setdefault(b, [0.0, 0.0, 0.0])
                x[0] += n
                x[1] += v
            for b, n in a.get("bans", {}).items():
                d["b"].setdefault(b, [0.0, 0.0, 0.0])[2] += n
        saida[faixa]["dias"] = {dia: {"n": round(d["n"]), "b": {b: [round(x[0]), round(x[1]), round(x[2])]
                                                                    for b, x in d["b"].items()}}
                                for dia, d in sorted(dias.items())}
    # builds (gadgets, star powers, gears): [jogos, vitórias, {modo: [jogos, vitórias]}] por brawler e item
    itens = {}
    desde = time.strftime("%Y-%m-%d", time.gmtime(agora - JANELA_DIAS * 86400))
    for bb, tipo, item, modo, n, v in db.execute(
            "SELECT brawler, tipo, item, modo, sum(n), sum(v) FROM itens WHERE dia>=? GROUP BY brawler, tipo, item, modo",
            (desde,)):
        x = itens.setdefault(str(bb), {}).setdefault(tipo, {}).setdefault(str(item), [0, 0, {}])
        x[0] += n
        x[1] += v
        if modo:
            x[2][modo] = [n, v]
    if "todos" in saida:
        saida["todos"]["itens"] = itens
        saida["todos"]["itens_nomes"] = {str(i): n for i, n in db.execute("SELECT item, nome FROM itens_nomes")}
    total = db.execute("SELECT count(*) FROM batalhas WHERE ranked=1 AND ts>=?",
                       (agora - JANELA_DIAS * 86400,)).fetchone()[0]
    return {"gerado": int(agora), "batalhas": total, "janela_dias": JANELA_DIAS,
            "meia_vida_dias": MEIA_VIDA, "faixas": saida}
