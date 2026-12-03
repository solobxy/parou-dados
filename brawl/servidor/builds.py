"""Build recomendada (gadget, star power e gears) para um brawler, com o que a pessoa tem desbloqueado.

Dados: estatisticas.py junta, de quem só tem UM gadget/star power desse brawler (logo, tem de o usar) e de quem tem
1 ou 2 gears (usa-as todas), as vitórias em Ranked por item — no total e por modo. É o método do Brawl Time Ninja
(comparar quem tem A com quem tem B), grau B: mostra o que ganha mais, mas quem só tem um item tende a ser um
jogador menos avançado, por isso conta a diferença entre itens do mesmo brawler e não o valor absoluto.
"""
K_GLOBAL = 40    # jogos de prior para a média do brawler
K_MODO = 40      # jogos de prior do modo para o valor global do item
MIN_JOGOS = 60   # menos do que isto no total do brawler: sem recomendação


def recomendar(dados_todos, brawler, modo=None, perfil_brawler=None):
    """dados_todos: a faixa "todos" das estatísticas. perfil_brawler: a entrada do brawler na conta da pessoa
    (gadgets, starPowers, gears desbloqueados) ou None (sem filtro). Devolve {"gadget", "star", "gears", "hyper"}."""
    it = ((dados_todos or {}).get("itens") or {}).get(str(brawler)) or {}
    nomes = (dados_todos or {}).get("itens_nomes") or {}
    out = {}
    for tipo, chave, quantos, nome_saida in (("g", "gadgets", 1, "gadget"), ("s", "starPowers", 1, "star"),
                                             ("e", "gears", 2, "gears")):
        tab = it.get(tipo) or {}
        tot_n = sum(v[0] for v in tab.values())
        if tot_n < MIN_JOGOS:
            continue
        p0 = sum(v[1] for v in tab.values()) / tot_n
        possui = None
        if perfil_brawler is not None:
            possui = {x.get("id"): x.get("name") for x in perfil_brawler.get(chave) or []}
            if not possui:
                continue
        cand = []
        for item, (n, v, por_modo) in tab.items():
            i = int(item)
            if possui is not None and i not in possui:
                continue
            pg = (v + K_GLOBAL * p0) / (n + K_GLOBAL)
            nm, vm = (por_modo or {}).get(modo, (0, 0)) if modo else (0, 0)
            p = (vm + K_MODO * pg) / (nm + K_MODO)
            cand.append((p, i, n, nm))
        if not cand:
            continue
        cand.sort(reverse=True)
        escolha = []
        for p, i, n, nm in cand[:quantos]:
            nome = nomes.get(str(i)) or (possui or {}).get(i) or ""
            escolha.append({"id": i, "nome": _bonito(nome), "wr": round(p, 3), "n": n, "n_modo": nm})
        dif = round((cand[0][0] - cand[quantos][0]) * 100, 1) if len(cand) > quantos else None
        out[nome_saida] = {"itens": escolha, "dif": dif}
    if perfil_brawler is not None and perfil_brawler.get("hyperCharges"):
        out["hyper"] = _bonito((perfil_brawler["hyperCharges"][0] or {}).get("name", ""))
    return out


def _bonito(n):
    return " ".join(w[:1].upper() + w[1:].lower() for w in (n or "").split(" "))
