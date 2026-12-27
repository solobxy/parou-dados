"""Estatísticas e modelo de draft a partir das batalhas compactas (compacto.py). Corre num processo à parte, de 2 em
2 horas, lançado pela recolha: a memória volta toda ao sistema no fim e, se alguma coisa correr mal, a recolha não pára.

Saídas (em ESTADO):
  dados.json   contagens por faixa de rank para mostrar e para as notificações (~1 MB; antes eram 48 MB)
  modelo.npz   matrizes do motor de draft (modelo.exportar) e os pesos, para o treino seguinte arrancar deles
As contagens de cada dia fechado ficam guardadas (cont-DIA.npz): só se refazem as dos dias abertos.
"""
import gc
import json
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import compacto  # noqa: E402
import modelo as mod  # noqa: E402

JANELA_DIAS = 28
MEIA_VIDA = mod.MEIA_VIDA
DIAS_TENDENCIA = 16
MAX_TREINO = 12_000_000        # batalhas no treino; as dos lobbies sem Míticos entram todas
B, BASE_ID = mod.B, mod.BASE_ID
NF = len(mod.FAIXAS)
# versão das contagens guardadas por dia: muda quando muda o que se conta
FORMATO = 1


def contar_dia(col, ids):
    """Contagens sem peso de um dia: p[f,m,b] escolhas, v[f,m,b] vitórias, x[f,m,b] batalhas em que foi banido,
    n[f,m] batalhas, e do[modo não, m][b] = [jogos, kills, mortes, dano em milhares]."""
    ids = np.asarray(ids)
    nm = len(ids)
    ix = np.searchsorted(ids, col["mapa"]).clip(0, nm - 1)
    ok = (ids[ix] == col["mapa"]) & (col["venc"] >= 0) & (col["b"].max(1) < B)
    ix = ix[ok].astype(np.int64)
    b = col["b"][ok].astype(np.int64)
    y = col["venc"][ok] == 0
    f = mod.faixa_batalhas(col["nivel"][ok], col["rk"][ok]).astype(np.int64)
    k = (f * nm + ix) * B
    t = NF * nm * B
    p, v, x = np.zeros(t), np.zeros(t), np.zeros(t)
    for i in range(6):
        q = k + b[:, i]
        p += np.bincount(q, minlength=t)
        v += np.bincount(q, (y if i < 3 else ~y).astype(np.float64), t)
    bs = np.sort(col["ban"][ok], axis=1).astype(np.int64)
    for i in range(6):
        s = (bs[:, i] < B) & ((i == 0) | (bs[:, i] != bs[:, i - 1]))
        x += np.bincount(k[s] + bs[s, i], minlength=t)
    n = np.bincount(f * nm + ix, minlength=NF * nm)
    do = np.zeros((nm * B, 4))
    kk, dd, dn = col["k"][ok], col["d"][ok], col["dn"][ok]
    for i in range(6):
        s = (kk[:, i] != 255) & (dd[:, i] != 255) & (dn[:, i] != 65535)
        q = ix[s] * B + b[s, i]
        do[:, 0] += np.bincount(q, minlength=nm * B)
        do[:, 1] += np.bincount(q, kk[s, i].astype(np.float64), nm * B)
        do[:, 2] += np.bincount(q, dd[s, i].astype(np.float64), nm * B)
        do[:, 3] += np.bincount(q, dn[s, i].astype(np.float64) / 10, nm * B)
    fm = (NF, nm, B)
    return {"ids": ids, "p": p.reshape(fm), "v": v.reshape(fm), "x": x.reshape(fm), "n": n.reshape(NF, nm).astype(float),
            "do": do.reshape(nm, B, 4), "total": np.array(int(ok.sum()))}


def _alinhar(c, ids):
    """Contagens de um dia passadas para a lista de mapas atual (um mapa novo muda as posições)."""
    if len(c["ids"]) == len(ids) and (c["ids"] == ids).all():
        return c
    nm = len(ids)
    out = {"p": np.zeros((NF, nm, B)), "v": np.zeros((NF, nm, B)), "x": np.zeros((NF, nm, B)), "n": np.zeros((NF, nm)),
           "do": np.zeros((nm, B, 4)), "ids": ids, "total": c["total"]}
    for i, m in enumerate(c["ids"]):
        j = int(np.searchsorted(ids, m))
        if j < nm and ids[j] == m:
            for k in ("p", "v", "x", "n"):
                out[k][:, j] = c[k][:, i]
            out["do"][j] = c["do"][i]
    return out


def contagens(D, ids, agora, log):
    """{dia: contagens} da janela; os dias fechados ficam em disco."""
    limite = compacto.nome_dia(agora // 86400 - JANELA_DIAS)
    aberto = compacto.nome_dia(agora // 86400 - compacto.DIAS_ABERTOS)
    out = {}
    for dia in D.dias():
        if dia < limite:
            continue
        f = os.path.join(D.pasta, f"cont{FORMATO}-{dia}.npz")
        c = None
        # um dia já fechado (.npz, sem .bin de batalhas atrasadas) não muda mais
        if dia < aberto and not os.path.exists(D._bin(dia)) and os.path.exists(f) and \
                os.path.getmtime(f) >= os.path.getmtime(D._npz(dia)):
            with np.load(f) as z:
                c = {k: z[k] for k in z.files}
        if c is None:
            c = contar_dia(D.ler(dia), ids)
            np.savez_compressed(f + ".novo.npz", **c)
            os.replace(f + ".novo.npz", f)
        out[dia] = _alinhar(c, ids)
    for nome in os.listdir(D.pasta):
        if nome.startswith("cont") and nome.split("-", 1)[1][:10] < limite:
            os.remove(os.path.join(D.pasta, nome))
    log(f"contagens: {len(out)} dias, {sum(int(c['total']) for c in out.values())} batalhas")
    return out


def _idade(dia, agora):
    return max(0.0, agora / 86400 - (compacto_dia(dia) + 0.5))


def compacto_dia(dia):
    import calendar
    return calendar.timegm(time.strptime(dia, "%Y-%m-%d")) // 86400


def dados_treino(D, mapas, conts, agora, maximo):
    """Batalhas da janela para treinar. Com mais do que cabe, dos dias mais antigos tira-se 1 em cada N, com o peso
    acertado; as dos lobbies sem Míticos (as mais raras) entram sempre todas."""
    tr = mod.Dados(mapas)
    dias = sorted(conts)
    tot = {d: int(conts[d]["total"]) for d in dias}
    excesso = sum(tot.values()) - maximo
    guardar = {d: 1.0 for d in dias}
    for d in dias:                                   # do mais antigo para o mais recente
        if excesso <= 0:
            break
        tira = min(excesso, int(tot[d] * 0.85))
        guardar[d] = 1 - tira / max(1, tot[d])
        excesso -= tira
    rng = np.random.default_rng(1)
    hoje = compacto.nome_dia(agora // 86400)
    for d in dias:
        c = D.ler(d, ("mapa", "venc", "b", "nivel", "rk"))
        peso = 0.5 ** (_idade(d, agora) / MEIA_VIDA)
        rec = compacto_dia(hoje) - compacto_dia(d) < mod.RECENTE_DIAS
        g = guardar[d]
        if g < 1:
            ceg = c["rk"].max(1) <= 12
            s = ~ceg & (rng.random(len(ceg)) < g)
            tr.juntar({k: v[ceg] for k, v in c.items()}, peso, rec)
            tr.juntar({k: v[s] for k, v in c.items()}, peso / g, rec)
        else:
            tr.juntar(c, peso, rec)
        del c
    gc.collect()
    return tr.fechar()


def _somar(conts, agora, faixas, campos):
    r = None
    for dia, c in conts.items():
        w = 0.5 ** (_idade(dia, agora) / MEIA_VIDA)
        x = [w * c[k][faixas].sum(0) for k in campos]
        r = x if r is None else [a + b for a, b in zip(r, x)]
    return r or [np.zeros((0, B))] * (len(campos) - 1) + [np.zeros(0)]


def _nivel(n, p, v, x):
    r = lambda z: round(float(z), 1)
    return {"n": r(n), "brawlers": {str(i + BASE_ID): [r(p[i]), r(v[i])] for i in np.flatnonzero(p >= 1)},
            "bans": {str(i + BASE_ID): r(x[i]) for i in np.flatnonzero(x >= 1)}}


def juntar_dados(db, conts, mapas, ids, agora):
    """O dados.json (as contagens para mostrar; as contas do motor vêm do modelo)."""
    modos = [mapas[i][1] for i in ids]
    saida = {}
    for q, faixa in enumerate(mod.FAIXAS):
        # cumulativo: "mitico" = Mítico para cima, etc. (como a app mostra)
        p, v, x, n = _somar(conts, agora, np.arange(q, NF), ("p", "v", "x", "n"))
        fx = {"mapas": {}, "modos": {}, "global": _nivel(n.sum(), p.sum(0), v.sum(0), x.sum(0))}
        for m, i in enumerate(ids):
            if n[m] >= 1:
                fx["mapas"][str(i)] = {"nome": mapas[i][0], "modo": modos[m], **_nivel(n[m], p[m], v[m], x[m])}
        for md in sorted({x for x in modos if x}):
            s = np.array([y == md for y in modos])
            fx["modos"][md] = _nivel(n[s].sum(), p[s].sum(0), v[s].sum(0), x[s].sum(0))
        saida[faixa] = fx
    # tendências por dia, sem peso (o antes e o depois de um balanceamento, o meta a mexer)
    for q, faixa in ((0, "todos"), (1, "mitico")):
        d = {}
        for dia in sorted(conts)[-DIAS_TENDENCIA:]:
            c = conts[dia]
            p, v, x = (c[k][q:].sum((0, 1)) for k in ("p", "v", "x"))
            d[dia] = {"n": int(c["n"][q:].sum()),
                      "b": {str(i + BASE_ID): [int(p[i]), int(v[i]), int(x[i])] for i in np.flatnonzero(p + x >= 1)}}
        saida[faixa]["dias"] = d
    # desempenho médio (análise pós-jogo): {modo: {brawler: [jogos, kills, mortes, dano em milhares]}}
    do = sum(c["do"] * 0.5 ** (_idade(dia, agora) / MEIA_VIDA) for dia, c in conts.items())
    des = {}
    for md in sorted({x for x in modos if x}):
        t = do[np.array([y == md for y in modos])].sum(0)
        des[md] = {str(i + BASE_ID): [round(float(t[i, 0]), 1), round(float(t[i, 1] / t[i, 0]), 2),
                                      round(float(t[i, 2] / t[i, 0]), 2), round(float(t[i, 3] / t[i, 0]), 1)]
                   for i in np.flatnonzero(t[:, 0] >= 5)}
    saida["todos"]["desempenho"] = des
    saida["todos"]["por_mapa"] = {
        str(mid): {str(i + BASE_ID): [round(float(t[i,0]), 1)] +
                   [round(float(a/t[i,0]), 3) for a in t[i,1:]]
                   for i in np.flatnonzero(t[:,0] >= 40)}
        for mid, t in zip(ids, do)} if conts else {}
    # builds (gadgets, star powers, gears): [jogos, vitórias, {modo: [jogos, vitórias]}] por brawler e item
    itens = {}
    desde = compacto.nome_dia(agora // 86400 - JANELA_DIAS)
    for bb, tipo, item, modo, n, v in db.execute(
            "SELECT brawler, tipo, item, modo, sum(n), sum(v) FROM itens WHERE dia>=? GROUP BY brawler, tipo, item, modo",
            (desde,)):
        x = itens.setdefault(str(bb), {}).setdefault(tipo, {}).setdefault(str(item), [0, 0, {}])
        x[0] += n
        x[1] += v
        if modo:
            x[2][modo] = [n, v]
    saida["todos"]["itens"] = itens
    saida["todos"]["itens_nomes"] = {str(i): n for i, n in db.execute("SELECT item, nome FROM itens_nomes")}
    return {"gerado": int(agora), "batalhas": sum(int(c["total"]) for c in conts.values()), "janela_dias": JANELA_DIAS,
            "meia_vida_dias": MEIA_VIDA, "faixas": saida}


def _escrever(caminho, dados):
    with open(caminho + ".novo", "wb") as f:
        f.write(dados)
    os.replace(caminho + ".novo", caminho)


def correr(estado, db, agora=None, log=print, maximo=MAX_TREINO, iteracoes=30, prazo=1500):
    """Uma volta completa. Devolve um resumo para o estado da recolha."""
    agora = agora or time.time()
    t0, tempos = time.time(), {}

    def marca(k):
        nonlocal t0
        tempos[k] = round(time.time() - t0, 1)
        t0 = time.time()
    D = compacto.Dias(os.path.join(estado, "dias"))
    novas = D.juntar(db, log)
    D.fechar(agora)
    marca("juntar")
    mapas = {k: v for k, v in D.mapas().items() if v[1] in mod.MODOS}
    ids = np.array(sorted(mapas))
    if len(ids) == 0:
        return {"batalhas": 0, "erro": "sem batalhas"}
    conts = contagens(D, ids, agora, log)
    marca("contar")
    pop, ban = mod.popularidade(*[sum(c[k] * 0.5 ** (_idade(d, agora) / 4.0) for d, c in conts.items()) for k in ("p", "n", "x")])
    f_mod = os.path.join(estado, "modelo.npz")
    w0 = None
    try:
        with np.load(f_mod) as z:
            if len(z["ids"]) == len(ids) and (z["ids"] == ids).all():
                w0 = z["w"].astype(np.float64)
    except (OSError, ValueError, KeyError):
        pass
    tr = mod.Treino(dados_treino(D, mapas, conts, agora, maximo))
    marca("ler")
    if tr.d.n < 500:
        return {"batalhas": tr.d.n, "erro": "poucas batalhas"}
    w = tr.ajustar(w0, iteracoes if w0 is None else max(8, iteracoes // 2), log, prazo)
    marca("treinar")
    M = mod.exportar(tr, w, pop, ban, tr.d.n)
    if not all(np.isfinite(M[k]).all() for k in ("F", "K", "C", "pop")):
        raise ValueError("modelo com valores inválidos: fica o anterior")
    n_treino = tr.d.n
    d = juntar_dados(db, conts, mapas, [int(i) for i in ids], agora)
    d["treino"] = n_treino
    d["faixas_n"] = {f: int(sum(c["n"][i].sum() for c in conts.values())) for i, f in enumerate(mod.FAIXAS)}
    np.savez(f_mod + ".novo.npz", **M)
    os.replace(f_mod + ".novo.npz", f_mod)
    # o dados.json escreve-se no fim: é por ele que a API sabe que há contas novas (e o modelo já lá está)
    _escrever(os.path.join(estado, "dados.json"), json.dumps(d, separators=(",", ":")).encode())
    marca("escrever")
    return {"batalhas": d["batalhas"], "novas": novas, "treino": n_treino, "faixas": d["faixas_n"], "mapas": len(ids),
            "tempos": tempos}


def main():
    import base
    import resource
    estado = os.environ.get("BRAWL_ESTADO", "/var/lib/brawl-srv")
    log = lambda *a: print(time.strftime("%H:%M:%S"), *a, flush=True)
    os.nice(5)
    maximo = int(os.environ.get("BRAWL_MAX_TREINO", MAX_TREINO))
    db = base.abrir(os.path.join(estado, "batalhas.db"))
    try:
        r = correr(estado, db, log=log, maximo=maximo)
    finally:
        db.close()
    r["memoria_mb"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024
    log(json.dumps(r))
    _escrever(os.path.join(estado, "estatisticas.json"), json.dumps({"t": int(time.time()), **r}).encode())


if __name__ == "__main__":
    main()
