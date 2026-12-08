"""Agrega as batalhas de Ranked em contagens por faixa de rank, mapa, modo e global.

Pesos: cada batalha pesa 0.5 ** (idade_em_dias / MEIA_VIDA). As recentes contam mais, por isso os
números acompanham os balanceamentos sem ser preciso saber a data de cada patch.

Para não reler milhões de batalhas a cada hora:
  - agregados: contagens sem peso de cada dia UTC; a cada hora só se juntam as batalhas novas (pelo rowid,
    incluindo as que chegam atrasadas a um dia anterior), sem reler os dias inteiros;
  - resumo_dias: o mesmo só por brawler (sem pares), para as tendências antes/depois de um balanceamento;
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


def _agregar(db, ts0, ts1, ate_rowid=None):
    """{faixa: {mapa_id: [mapa, modo, agg]}} das batalhas entre ts0 e ts1 (sem peso)."""
    res = {f: {} for f in FAIXAS}
    sql = ("SELECT mapa_id, mapa, modo, vencedor, nivel, equipas FROM batalhas "
           "WHERE ranked=1 AND ts>=? AND ts<? AND vencedor IS NOT NULL AND mapa_id IS NOT NULL")
    args = (ts0, ts1)
    if ate_rowid is not None:
        sql += " AND rowid<=?"
        args += (ate_rowid,)
    for mapa_id, mapa, modo, venc, nivel, equipas in db.execute(sql, args):
        _somar_na(res, mapa_id, mapa, modo, venc, nivel, json.loads(equipas))
    return res


def _somar_na(res, mapa_id, mapa, modo, venc, nivel, eq):
    for faixa, minimo in FAIXAS.items():
        if (nivel or 0) < minimo:
            continue
        m = res[faixa].get(mapa_id)
        if m is None:
            m = res[faixa][mapa_id] = [mapa, modo, _vazio()]
        _somar_batalha(m[2], eq, venc, 1.0)


def _resumo_dia(mapas):
    """Só o que é preciso para as tendências: {"n", "b": {brawler: [jogos, vitórias, bans]}} (sem pares)."""
    r = {"n": 0.0, "b": {}}
    for _, _, agg in mapas.values():
        r["n"] += agg.get("n", 0)
        for b, (n, v) in agg.get("brawlers", {}).items():
            x = r["b"].setdefault(b, [0.0, 0.0, 0.0])
            x[0] += n
            x[1] += v
        for b, n in agg.get("bans", {}).items():
            r["b"].setdefault(b, [0.0, 0.0, 0.0])[2] += n
    return r


def _escrever_dia(db, dia, res):
    db.execute("DELETE FROM agregados WHERE dia=?", (dia,))
    db.execute("DELETE FROM resumo_dias WHERE dia=?", (dia,))
    for faixa, mapas in res.items():
        for mapa_id, (mapa, modo, agg) in mapas.items():
            db.execute("INSERT INTO agregados(dia,faixa,mapa_id,mapa,modo,dados) VALUES(?,?,?,?,?,?)",
                       (dia, faixa, mapa_id, mapa, modo, json.dumps(agg, separators=(",", ":"))))
        db.execute("INSERT INTO resumo_dias(dia,faixa,dados) VALUES(?,?,?)",
                   (dia, faixa, json.dumps(_resumo_dia(mapas), separators=(",", ":"))))


def _guardar_dia(db, dia, ate_rowid=None):
    t0 = _inicio_dia(dia)
    _escrever_dia(db, dia, _agregar(db, t0, t0 + 86400, ate_rowid))
    db.commit()


def _ler_dia(db, dia):
    res = {f: {} for f in FAIXAS}
    for faixa, mapa_id, mapa, modo, dados in db.execute(
            "SELECT faixa, mapa_id, mapa, modo, dados FROM agregados WHERE dia=?", (dia,)):
        if faixa in res:
            agg = json.loads(dados)
            # dias guardados num formato antigo (sem "desemp", por exemplo): uma batalha atrasada desse dia
            # partia a atualização de hora a hora em todas as voltas (KeyError), e as estatísticas paravam
            for k, v in _vazio().items():
                agg.setdefault(k, v)
            res[faixa][mapa_id] = [mapa, modo, agg]
    return res


FORMATO_AGG = "3"


def atualizar_dias(db, agora):
    """Contagens por dia. Da 1.ª vez (ou se o formato mudar) refaz a janela toda; depois só junta as batalhas
    novas desde a última vez (pelo rowid, por ordem de chegada: também as que chegam atrasadas). Com a recolha
    a ~24 pedidos/s, refazer os 3 dias abertos a cada hora já demorava 9 min; assim são segundos."""
    db.execute("CREATE TABLE IF NOT EXISTS resumo_dias(dia TEXT, faixa TEXT, dados TEXT, PRIMARY KEY(dia, faixa))")
    db.execute("CREATE TABLE IF NOT EXISTS agg_pendentes(rid INTEGER PRIMARY KEY, dia TEXT)")
    hoje = _inicio_dia(_dia(agora))
    limite = _dia(hoje - (JANELA_DIAS - 1) * 86400)
    limite_aberto = _dia(hoje - (DIAS_ABERTOS - 1) * 86400)
    topo = db.execute("SELECT max(rowid) FROM batalhas").fetchone()[0] or 0
    tocados = 0
    r = db.execute("SELECT valor FROM chaves WHERE nome='agg_rowid'").fetchone()
    fmt = db.execute("SELECT valor FROM chaves WHERE nome='agg_formato'").fetchone()
    if r is None or not fmt or fmt[0] != FORMATO_AGG:
        # passagem para este formato: refaz os dias abertos e os que faltam; os dias fechados que já existiam
        # ficam (só se lhes tira o resumo por brawler, uma vez)
        feitos = {x[0] for x in db.execute("SELECT DISTINCT dia FROM agregados")}
        com_resumo = {x[0] for x in db.execute("SELECT DISTINCT dia FROM resumo_dias")}
        for i in range(JANELA_DIAS):
            dia = _dia(hoje - i * 86400)
            if i < DIAS_ABERTOS or dia not in feitos:
                _guardar_dia(db, dia, topo)
            elif dia not in com_resumo:
                res = _ler_dia(db, dia)
                for faixa, mapas in res.items():
                    db.execute("INSERT OR REPLACE INTO resumo_dias(dia,faixa,dados) VALUES(?,?,?)",
                               (dia, faixa, json.dumps(_resumo_dia(mapas), separators=(",", ":"))))
                db.commit()
        db.execute("DELETE FROM agg_pendentes")
        db.execute("INSERT OR REPLACE INTO chaves(nome,valor) VALUES('agg_formato',?)", (FORMATO_AGG,))
    elif topo > int(r[0]):
        dias, pendentes = {}, []
        for rid, mapa_id, mapa, modo, venc, nivel, equipas, ts in db.execute(
                "SELECT rowid, mapa_id, mapa, modo, vencedor, nivel, equipas, ts FROM batalhas WHERE rowid>? AND rowid<=? "
                "AND ranked=1 AND vencedor IS NOT NULL AND mapa_id IS NOT NULL", (int(r[0]), topo)):
            dia = _dia(ts)
            if dia < limite or ts > agora + 86400:
                continue
            if dia < limite_aberto:
                # dia já fechado (batalha atrasada): junta-se 1x por dia, antes de refazer a base. Reescrever um
                # dia custa ~3 s e as atrasadas tocavam ~15 dias em cada hora (47 s de 59, medido a 3/12)
                pendentes.append((rid, dia))
                continue
            if dia not in dias:
                dias[dia] = _ler_dia(db, dia)
            _somar_na(dias[dia], mapa_id, mapa, modo, venc, nivel, json.loads(equipas))
        for dia, res in dias.items():
            _escrever_dia(db, dia, res)
        db.executemany("INSERT OR IGNORE INTO agg_pendentes(rid, dia) VALUES(?,?)", pendentes)
        tocados = len(dias)
    db.execute("INSERT OR REPLACE INTO chaves(nome,valor) VALUES('agg_rowid',?)", (str(topo),))
    # agregados fora da janela já não servem
    db.execute("DELETE FROM agregados WHERE dia<?", (_dia(hoje - (JANELA_DIAS + 2) * 86400),))
    db.execute("DELETE FROM resumo_dias WHERE dia<?", (_dia(hoje - (JANELA_DIAS + 2) * 86400),))
    db.commit()
    return tocados


def juntar_pendentes(db, agora):
    """Junta aos dias fechados as batalhas que chegaram atrasadas (guardadas pelo rowid). Devolve n.º de dias."""
    db.execute("CREATE TABLE IF NOT EXISTS agg_pendentes(rid INTEGER PRIMARY KEY, dia TEXT)")
    limite = _dia(_inicio_dia(_dia(agora)) - (JANELA_DIAS - 1) * 86400)
    rids = [x[0] for x in db.execute("SELECT rid FROM agg_pendentes WHERE dia>=? ORDER BY rid", (limite,))]
    dias = {}
    for i in range(0, len(rids), 900):
        lote = rids[i:i + 900]
        for mapa_id, mapa, modo, venc, nivel, equipas, ts in db.execute(
                "SELECT mapa_id, mapa, modo, vencedor, nivel, equipas, ts FROM batalhas WHERE rowid IN (%s)"
                % ",".join("?" * len(lote)), lote):
            dia = _dia(ts)
            if dia < limite:
                continue
            if dia not in dias:
                dias[dia] = _ler_dia(db, dia)
            _somar_na(dias[dia], mapa_id, mapa, modo, venc, nivel, json.loads(equipas))
    for dia, res in dias.items():
        _escrever_dia(db, dia, res)
    db.execute("DELETE FROM agg_pendentes")
    db.commit()
    return len(dias)


def atualizar_base(db, agora, forcar=False):
    hoje = _dia(agora)
    r = db.execute("SELECT valor FROM chaves WHERE nome='base_dia'").fetchone()
    if r and r[0] == hoje and not forcar:
        return
    juntar_pendentes(db, agora)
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


def calcular(db, agora=None, serializar=False):
    """Estatísticas por faixa de rank. serializar=True devolve cada faixa já em texto JSON e liberta a memória dela
    antes da seguinte: com as 3 faixas inteiras em memória ao mesmo tempo a recolha passou os 900 MB e o sistema
    matava-a a cada ~45 s (1173 vezes a 8/12; as estatísticas pararam e o disco não descansava)."""
    import gc
    agora = agora or time.time()
    tempos, t = {}, time.time()

    def marca(k):
        nonlocal t
        tempos[k] = round(time.time() - t, 1)
        t = time.time()
    tempos["dias_tocados"] = atualizar_dias(db, agora)
    marca("dias")
    atualizar_base(db, agora)
    marca("base")
    hoje = _inicio_dia(_dia(agora))
    limite_aberto = _dia(hoje - (DIAS_ABERTOS - 1) * 86400)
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
    # por dia e sem peso (para medir o antes e o depois de um balanceamento e o meta a mexer):
    # {faixa: {dia: {"n": batalhas, "b": {brawler: [jogos, vitórias, bans]}}}}, últimos DIAS_TENDENCIA dias
    desde_d = _dia(hoje - DIAS_TENDENCIA * 86400)
    saida, n_mapas = {}, {}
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
        fx = {"mapas": {}}
        for k in list(mapas):
            fx["mapas"][str(k)] = {**info[k], **_final(mapas.pop(k), MIN_PAR_MAPA)}
        fx["modos"] = {k: _final(v, MIN_PAR_MAPA) for k, v in modos.items() if k}
        fx["global"] = _final(glob, 1.0)
        if faixa == "todos":
            # médias por brawler e modo: [jogos, kills, mortes, dano em milhares]
            fx["desempenho"] = {
                k: {b: [round(v[0], 1), round(v[1] / v[0], 2), round(v[2] / v[0], 2), round(v[3] / v[0], 1)]
                    for b, v in agg["desemp"].items() if v[0] >= 5}
                for k, agg in modos.items() if k}
        if faixa in ("todos", "mitico"):
            dias = {}
            for dia, dados in db.execute("SELECT dia, dados FROM resumo_dias WHERE faixa=? AND dia>=? ORDER BY dia",
                                         (faixa, desde_d)):
                d = json.loads(dados)
                dias[dia] = {"n": round(d["n"]), "b": {b: [round(x[0]), round(x[1]), round(x[2])]
                                                       for b, x in d["b"].items()}}
            fx["dias"] = dias
        if faixa == "todos":
            fx["itens"] = itens
            fx["itens_nomes"] = {str(i): n for i, n in db.execute("SELECT item, nome FROM itens_nomes")}
        n_mapas[faixa] = len(fx["mapas"])
        saida[faixa] = json.dumps(fx, separators=(",", ":")) if serializar else fx
        del mapas, modos, glob, fx
        gc.collect()
    marca("juntar")
    total = db.execute("SELECT count(*) FROM batalhas WHERE ranked=1 AND ts>=?",
                       (agora - JANELA_DIAS * 86400,)).fetchone()[0]
    marca("resto")
    r = {"gerado": int(agora), "batalhas": total, "janela_dias": JANELA_DIAS,
         "meia_vida_dias": MEIA_VIDA, "faixas": saida, "tempos": tempos}
    if serializar:
        r["n_mapas"] = n_mapas
    return r
