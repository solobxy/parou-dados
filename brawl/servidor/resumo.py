"""Análise depois de cada jogo de Ranked, a partir do battlelog oficial (dados que a Supercell publica depois
do jogo: nada é lido durante a partida).

O battleTime do battlelog é a hora do FIM do jogo (confirmado nos jogos do Dinis: entre o fim de um jogo e o fim
do seguinte vai sempre a duração do seguinte + ~18 s de intervalo). Num melhor de 3 (Mítico para cima) não há
draft novo entre jogos: a app pede a análise a partir do fim do draft e vai recebendo os jogos da série.

Pontos positivos e negativos (no máximo 3 de cada), por ordem de utilidade:
  - quem decidiu o jogo (mais eliminações, de um lado ou do outro) — dado oficial (grau A);
  - o teu dano, eliminações e mortes comparados com o normal do teu brawler neste modo (média dos jogos de
    Ranked da nossa base) — grau A para o número, B para o conselho;
  - diferença de dano entre as equipas, a tua parte do dano da equipa — grau A;
  - o draft: a previsão do plano de jogo (a app manda-a) contra o resultado — grau B.
"""
import calendar
import time

MODOS = {"gemGrab": "Gem Grab", "brawlBall": "Brawl Ball", "heist": "Heist", "bounty": "Bounty",
         "hotZone": "Hot Zone", "knockout": "Knockout", "wipeout": "Wipeout", "basketBrawl": "Basket Brawl",
         "volleyBrawl": "Volley Brawl", "brawlHockey": "Brawl Hockey"}
INTERVALO_SERIE = 360   # s entre o fim de dois jogos seguidos da mesma série (o normal é a duração + ~18 s)


def _ts(t):
    if not isinstance(t, str):
        return 0.0
    try:
        return float(calendar.timegm(time.strptime((t or "")[:15], "%Y%m%dT%H%M%S")))
    except ValueError:
        return 0.0


def _nome(n):
    n = n if isinstance(n, str) else ""
    return " ".join("-".join(p[:1].upper() + p[1:] for p in w.split("-")) for w in n.lower().split(" "))


def _d(x):
    return x if isinstance(x, dict) else {}


def _valido(it):
    """Batalha 3 contra 3 com a forma que a API oficial usa (o resto é ignorado em vez de rebentar)."""
    b = _d(it).get("battle")
    eqs = b.get("teams") if isinstance(b, dict) else None
    return isinstance(eqs, list) and len(eqs) == 2 and all(
        isinstance(eq, list) and eq and all(isinstance(p, dict) for p in eq) for eq in eqs)


def _jogador(p, eu):
    b = _d(p.get("brawler"))
    st = _d(p.get("stats"))
    return {"tag": p.get("tag"), "nome": p.get("name"), "brawler": b.get("id"), "brawler_nome": _nome(b.get("name")),
            "rank": b.get("trophies"), "k": st.get("kills"), "d": st.get("deaths"), "dano": st.get("damageDealt"),
            "cura": st.get("healing"), "eu": p.get("tag") == eu}


def _ranked(it):
    return (it.get("battle") or {}).get("type") in ("soloRanked", "teamRanked")


def _meu_brawler(it, tag):
    for eq in (it.get("battle") or {}).get("teams") or []:
        for p in eq:
            if p.get("tag") == tag:
                return _d(p.get("brawler")).get("id")
    return None


def _res(it):
    r = (it.get("battle") or {}).get("result")
    return {"victory": "vitoria", "defeat": "derrota"}.get(r, "empate") if isinstance(r, str) else "empate"


def _assinatura(it):
    """Os 6 jogadores e o brawler de cada um: numa série à melhor de 3 os brawlers não mudam entre jogos (medido em
    dez. 2026), por isso uma desforra logo a seguir com os mesmos jogadores mas outros brawlers é outra série."""
    return sorted((str(p.get("tag") or ""), _d(p.get("brawler")).get("id") or 0)
                  for eq in (it.get("battle") or {}).get("teams") or [] for p in eq)


def _serie(itens, i0):
    """Índices dos jogos da mesma série que itens[i0] (mesmos 6 jogadores com os mesmos brawlers, menos de
    INTERVALO_SERIE entre o fim de um e o fim do seguinte, no máximo 3), do mais antigo para o mais recente.
    itens vem do mais recente para o mais antigo."""
    ass = _assinatura(itens[i0])
    idx = [i0]
    i = i0
    while len(idx) < 3 and i + 1 < len(itens) and _assinatura(itens[i + 1]) == ass and \
            _ts(itens[i].get("battleTime")) - _ts(itens[i + 1].get("battleTime")) <= INTERVALO_SERIE:
        i += 1
        idx.append(i)
    i = i0
    while len(idx) < 3 and i - 1 >= 0 and _assinatura(itens[i - 1]) == ass and \
            _ts(itens[i - 1].get("battleTime")) - _ts(itens[i].get("battleTime")) <= INTERVALO_SERIE:
        i -= 1
        idx.append(i)
    return sorted(idx, reverse=True)


def resumir(battlelog, tag, desde=0.0, desempenho=None, classes=None, eu=None, prev=None):
    """desde: fim do draft (epoch, relógio do telemóvel). eu: brawler que escolhi nesse draft (se a app o leu).
    prev: previsão de vitória do plano de jogo (0–1). Devolve o jogo mais recente da série que começou depois do
    draft, com a série toda (resultados, fim) e os pontos positivos e negativos desse jogo."""
    itens = _d(battlelog).get("items")
    itens = [it for it in (itens if isinstance(itens, list) else []) if _valido(it) and _ranked(it)]
    if not itens:
        return {"pronto": False}
    itens.sort(key=lambda it: _ts(it.get("battleTime")), reverse=True)
    if desde:
        depois = [i for i, it in enumerate(itens) if _ts(it.get("battleTime")) >= desde - 25]
        # o brawler que a app leu no draft confirma o jogo; se a leitura se enganou, vale só a hora
        cand = [i for i in depois if not eu or _meu_brawler(itens[i], tag) == eu] or depois
        if not cand:
            return {"pronto": False}
        primeiro = cand[-1]                       # o primeiro jogo depois do draft
        serie = _serie(itens, primeiro)
        indice = serie[-1]                        # o mais recente da série
    else:
        indice = 0
        serie = _serie(itens, 0)
    atual = itens[indice]
    t_atual = _ts(atual.get("battleTime"))
    bt = atual.get("battle") or {}
    ev = _d(atual.get("event"))
    equipas = bt.get("teams") or []
    meu_lado = next((i for i, e in enumerate(equipas) if any(p.get("tag") == tag for p in e)), None)
    if meu_lado is None or len(equipas) != 2:
        return {"pronto": False}
    nossos = [_jogador(p, tag) for p in equipas[meu_lado]]
    deles = [_jogador(p, tag) for p in equipas[1 - meu_lado]]
    res = _res(atual)
    modo = ev.get("mode") or bt.get("mode")
    modo_nome = MODOS.get(modo, modo)
    eu_j = next((p for p in nossos if p["eu"]), None)

    jogos = [_res(itens[i]) for i in serie]
    v, d = jogos.count("vitoria"), jogos.count("derrota")
    # melhor de 3 quando alguém no jogo é Mítico ou acima (medido: 1100+ jogos de Ranked, dezembro de 2026; um
    # Diamante num jogo com um Mítico também joga à melhor de 3), senão jogo único
    ranks = [p.get("rank") for p in nossos + deles if isinstance(p.get("rank"), int)]
    melhor_de = 3 if (ranks and max(ranks) >= 13) or len(jogos) >= 2 else 1
    fim = v >= 2 or d >= 2 or len(jogos) >= 3 or melhor_de == 1
    out = {"pronto": True, "resultado": res, "modo": modo, "modo_nome": modo_nome, "mapa": ev.get("map"),
           "duracao": bt.get("duration"), "tempo": int(t_atual), "nossos": nossos, "deles": deles,
           "serie": {"v": v, "d": d, "jogos": jogos, "fim": fim, "melhor_de": melhor_de},
           "jogo_n": len(jogos), "bem": [], "mal": []}
    out["mapa_id"] = ev.get("id")
    out["primeiro_fim"] = int(_ts(itens[serie[0]].get("battleTime")))
    if fim and len(jogos) > 1:
        out["serie"]["resultado"] = "vitoria" if v > d else "derrota" if d > v else "empate"
    sp = _d(bt.get("starPlayer"))
    if sp.get("tag"):
        out["estrela"] = {"nome": sp.get("name"), "brawler": _d(sp.get("brawler")).get("id"),
                          "nossa": any(p["tag"] == sp["tag"] for p in nossos), "eu": sp.get("tag") == tag}

    bem, mal = [], []      # (prioridade, frase)
    k = lambda p: p["k"] if isinstance(p["k"], int) else -1
    num = lambda x: isinstance(x, (int, float))
    top_eles = max(deles, key=k)
    top_nos = max(nossos, key=k)
    tipico = lambda p: ((desempenho or {}).get(modo) or {}).get(str(p["brawler"]))

    # quem decidiu o jogo
    if res == "derrota" and k(top_eles) >= 4 and k(top_eles) >= k(top_nos):
        mal.append((4, {"texto": f"O {top_eles['brawler_nome']} deles fez {top_eles['k']} eliminações: foi quem decidiu o jogo.",
                        "brawler": top_eles["brawler"]}))
    elif res == "vitoria" and k(top_nos) >= 4 and k(top_nos) >= k(top_eles):
        txt = (f"Fizeste {top_nos['k']} eliminações: foste a chave do jogo." if top_nos["eu"]
               else f"O {top_nos['brawler_nome']} fez {top_nos['k']} eliminações: foi a chave do jogo.")
        bem.append((3, {"texto": txt, "brawler": top_nos["brawler"]}))
    if out.get("estrela", {}).get("eu"):
        bem.append((5, {"texto": "Foste o jogador estrela.", "brawler": eu_j["brawler"] if eu_j else None}))

    # tu, comparado com o normal do teu brawler neste modo
    t = tipico(eu_j) if eu_j else None
    if eu_j and t and t[0] >= 20:
        nome = eu_j["brawler_nome"]
        if num(eu_j["dano"]) and t[3] > 0:
            r = eu_j["dano"] / (t[3] * 1000)
            if r >= 1.15:
                bem.append((4, {"texto": f"O teu dano ({round(eu_j['dano'] / 1000)} mil) ficou {round((r - 1) * 100)}% acima "
                                         f"do normal do {nome} no {modo_nome}.", "brawler": eu_j["brawler"]}))
            elif r <= 0.85:
                mal.append((4, {"texto": f"O teu dano ({round(eu_j['dano'] / 1000)} mil) ficou {round((1 - r) * 100)}% abaixo "
                                         f"do normal do {nome} no {modo_nome}.", "brawler": eu_j["brawler"]}))
        if isinstance(eu_j["k"], int) and eu_j["k"] >= 3 and eu_j["k"] >= t[1] + 1.5 and not top_nos["eu"]:
            bem.append((3, {"texto": f"Fizeste {eu_j['k']} eliminações (o normal do {nome} é {round(t[1])}).",
                            "brawler": eu_j["brawler"]}))
        if isinstance(eu_j["d"], int):
            if eu_j["d"] >= t[2] + 1.5:
                contra = f" contra o {top_eles['brawler_nome']}" if k(top_eles) >= 3 else ""
                mal.append((4, {"texto": f"Morreste {eu_j['d']} vezes (o normal é {round(t[2])}): joga mais recuado{contra}.",
                                "brawler": eu_j["brawler"]}))
            elif eu_j["d"] <= t[2] - 1:
                vezes = "vez" if eu_j["d"] == 1 else "vezes"
                bem.append((3, {"texto": f"Morreste só {eu_j['d']} {vezes} (o normal é {round(t[2])}): boa gestão da vida.",
                                "brawler": eu_j["brawler"]}))

    # colegas que morreram muito (ficaram muitas vezes 2 contra 3)
    for p in nossos:
        if p["eu"] or not isinstance(p["d"], int):
            continue
        tp = tipico(p)
        if tp and tp[0] >= 20 and p["d"] >= 5 and p["d"] >= tp[2] + 2.5:
            mal.append((2, {"texto": f"O vosso {p['brawler_nome']} morreu {p['d']} vezes (o normal é {round(tp[2])}): "
                                     f"ficaram muitas vezes 2 contra 3.", "brawler": p["brawler"]}))
            break

    # dano das equipas e a tua parte
    soma = lambda lst: sum(p["dano"] for p in lst if num(p["dano"]))
    dn, de = soma(nossos), soma(deles)
    dif = (dn - de) / max(dn, de) if dn and de else 0.0
    if dif >= 0.2 and res == "derrota":
        mal.append((3, {"texto": f"Fizeram mais {round(dif * 100)}% de dano e perderam: faltou jogar o objetivo."}))
    elif dif >= 0.2:
        bem.append((2, {"texto": f"Fizeram mais {round(dif * 100)}% de dano do que eles: ganharam a troca de tiros."}))
    elif dif <= -0.2 and res == "vitoria":
        bem.append((3, {"texto": f"Ganharam com menos {round(-dif * 100)}% de dano: jogaram melhor o objetivo."}))
    elif dif <= -0.2:
        mal.append((2, {"texto": f"Fizeram menos {round(-dif * 100)}% de dano do que eles: faltou pressão."}))
    if dn and eu_j and num(eu_j["dano"]) and eu_j["dano"] / dn >= 0.45:
        bem.append((2, {"texto": f"Fizeste {round(eu_j['dano'] / dn * 100)}% do dano da equipa.", "brawler": eu_j["brawler"]}))

    # o draft (previsão do plano de jogo) contra o resultado
    if isinstance(prev, (int, float)) and 0 < prev < 1:
        p = round(prev * 100)
        if res == "vitoria" and prev < 0.45:
            bem.append((4, {"texto": f"O draft dava-vos {p}%. Ganharam apesar da desvantagem prevista."}))
        elif res == "derrota" and prev >= 0.55:
            mal.append((3, {"texto": f"A estimativa era de {p}%. Uma ronda não chega para avaliar o draft."}))
        elif res == "derrota" and prev <= 0.42:
            mal.append((3, {"texto": f"A estimativa do draft era de {p}%."}))

    bem.sort(key=lambda x: -x[0])
    mal.sort(key=lambda x: -x[0])
    out["bem"] = [dict(f, tipo=1) for _, f in bem[:3]]
    out["mal"] = [dict(f, tipo=-1) for _, f in mal[:3]]
    out["frases"] = out["mal"] + out["bem"]      # versões antigas da app

    # uma dica para a ronda seguinte (só a meio da série)
    if not fim:
        if res == "derrota" and k(top_eles) >= 4:
            out["proxima"] = f"Na próxima ronda, foquem o {top_eles['brawler_nome']} primeiro."
        elif eu_j and t and t[0] >= 20 and isinstance(eu_j["d"], int) and eu_j["d"] >= t[2] + 1.5:
            out["proxima"] = "Na próxima ronda, joga mais atrás e entra só com os colegas."
        elif dif <= -0.2:
            out["proxima"] = "Na próxima ronda, troquem tiros juntos: sozinhos perdem as trocas."
        elif res == "vitoria":
            out["proxima"] = "Está a resultar: joguem da mesma forma na próxima ronda."
    return out
