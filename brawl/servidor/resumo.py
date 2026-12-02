"""Resumo depois de cada jogo de Ranked, a partir do battlelog oficial (dados que a Supercell publica depois
do jogo: nada é lido durante a partida).

Frases, por ordem de utilidade:
  - quem decidiu o jogo (mais eliminações, de um lado ou do outro) — dado oficial (grau A);
  - o teu dano e as tuas mortes comparados com o normal do teu brawler neste modo (média dos nossos jogos
    de Ranked) — grau A para o número, B para o conselho;
  - diferença de dano total entre as equipas — grau A;
  - série (melhor de 3) quando os jogos seguidos têm os mesmos 6 jogadores.
"""
import calendar
import time

MODOS = {"gemGrab": "Gem Grab", "brawlBall": "Brawl Ball", "heist": "Heist", "bounty": "Bounty",
         "hotZone": "Hot Zone", "knockout": "Knockout", "wipeout": "Wipeout", "basketBrawl": "Basket Brawl",
         "volleyBrawl": "Volley Brawl", "brawlHockey": "Brawl Hockey"}


def _ts(t):
    try:
        return float(calendar.timegm(time.strptime((t or "")[:15], "%Y%m%dT%H%M%S")))
    except ValueError:
        return 0.0


def _nome(n):
    return " ".join("-".join(p[:1].upper() + p[1:] for p in w.split("-")) for w in (n or "").lower().split(" "))


def _jogador(p, eu):
    b = p.get("brawler") or {}
    st = p.get("stats") or {}
    return {"tag": p.get("tag"), "nome": p.get("name"), "brawler": b.get("id"), "brawler_nome": _nome(b.get("name")),
            "k": st.get("kills"), "d": st.get("deaths"), "dano": st.get("damageDealt"),
            "cura": st.get("healing"), "eu": p.get("tag") == eu}


def _ranked(it):
    return (it.get("battle") or {}).get("type") in ("soloRanked", "teamRanked")


def _meu_brawler(it, tag):
    for eq in (it.get("battle") or {}).get("teams") or []:
        for p in eq:
            if p.get("tag") == tag:
                return (p.get("brawler") or {}).get("id")
    return None


def resumir(battlelog, tag, desde=0.0, desempenho=None, classes=None, eu=None):
    """desde: fim do draft (epoch, relógio do telemóvel). eu: brawler que escolhi nesse draft (se a app o leu).
    Escolhe o primeiro jogo de Ranked depois do draft: assim nunca mostra o jogo anterior da série."""
    itens = [it for it in (battlelog or {}).get("items", []) if _ranked(it)]
    if not itens:
        return {"pronto": False}
    itens.sort(key=lambda it: _ts(it.get("battleTime")), reverse=True)
    if desde:
        cand = [i for i, it in enumerate(itens) if _ts(it.get("battleTime")) >= desde - 25
                and (not eu or _meu_brawler(it, tag) == eu)]
        if not cand:
            return {"pronto": False}
        indice = cand[-1]
    else:
        indice = 0
    atual = itens[indice]
    t_atual = _ts(atual.get("battleTime"))
    bt = atual.get("battle") or {}
    ev = atual.get("event") or {}
    equipas = bt.get("teams") or []
    meu_lado = next((i for i, e in enumerate(equipas) if any(p.get("tag") == tag for p in e)), None)
    if meu_lado is None or len(equipas) != 2:
        return {"pronto": False}
    nossos = [_jogador(p, tag) for p in equipas[meu_lado]]
    deles = [_jogador(p, tag) for p in equipas[1 - meu_lado]]
    res = {"victory": "vitoria", "defeat": "derrota"}.get(bt.get("result"), "empate")
    modo = ev.get("mode") or bt.get("mode")
    out = {"pronto": True, "resultado": res, "modo": modo, "modo_nome": MODOS.get(modo, modo), "mapa": ev.get("map"),
           "duracao": bt.get("duration"), "tempo": int(t_atual), "nossos": nossos, "deles": deles, "frases": []}
    sp = bt.get("starPlayer") or {}
    if sp.get("tag"):
        out["estrela"] = {"nome": sp.get("name"), "brawler": (sp.get("brawler") or {}).get("id"),
                          "nossa": any(p["tag"] == sp["tag"] for p in nossos)}

    frases = out["frases"]
    k = lambda p: p["k"] if isinstance(p["k"], int) else -1
    top_eles = max(deles, key=k)
    top_nos = max(nossos, key=k)
    if res == "derrota" and k(top_eles) >= 4 and k(top_eles) >= k(top_nos):
        frases.append({"texto": f"O {top_eles['brawler_nome']} deles fez {top_eles['k']} eliminações: foi quem decidiu o jogo.",
                       "tipo": -1, "brawler": top_eles["brawler"]})
    elif res == "vitoria" and k(top_nos) >= 4 and k(top_nos) >= k(top_eles):
        quem = "Tu fizeste" if top_nos["eu"] else f"O {top_nos['brawler_nome']} fez"
        frases.append({"texto": f"{quem} {top_nos['k']} eliminações: foi a chave do jogo.", "tipo": 1, "brawler": top_nos["brawler"]})

    eu = next((p for p in nossos if p["eu"]), None)
    tipico = ((desempenho or {}).get(modo) or {}).get(str(eu["brawler"])) if eu else None
    if eu and tipico and tipico[0] >= 20 and isinstance(eu["dano"], (int, float)):
        normal = tipico[3] * 1000
        if normal > 0:
            r = eu["dano"] / normal
            nome = eu["brawler_nome"]
            if r >= 1.15:
                frases.append({"texto": f"O teu dano ({round(eu['dano'] / 1000)} mil) ficou {round((r - 1) * 100)}% acima do normal "
                                        f"para o {nome} no {out['modo_nome']}.", "tipo": 1, "brawler": eu["brawler"]})
            elif r <= 0.85:
                frases.append({"texto": f"O teu dano ({round(eu['dano'] / 1000)} mil) ficou {round((1 - r) * 100)}% abaixo do normal "
                                        f"para o {nome} no {out['modo_nome']}.", "tipo": -1, "brawler": eu["brawler"]})
        if isinstance(eu["d"], int) and eu["d"] >= tipico[2] + 1.5:
            contra = f" contra o {top_eles['brawler_nome']}" if k(top_eles) >= 3 else ""
            frases.append({"texto": f"Morreste {eu['d']} vezes (o normal é {round(tipico[2])}): joga mais recuado{contra}.",
                           "tipo": -1, "brawler": eu["brawler"]})

    soma = lambda lst: sum(p["dano"] for p in lst if isinstance(p["dano"], (int, float)))
    dn, de = soma(nossos), soma(deles)
    if dn and de:
        dif = (dn - de) / max(dn, de)
        if res == "derrota" and dif <= -0.2:
            frases.append({"texto": f"Fizeram menos {round(-dif * 100)}% de dano do que eles: faltou pressão.", "tipo": -1})
        elif res == "vitoria" and dif >= 0.2:
            frases.append({"texto": f"Fizeram mais {round(dif * 100)}% de dano: ganharam a troca de tiros.", "tipo": 1})

    # série: jogos seguidos (menos de 6 min entre eles) com os mesmos 6 jogadores
    tags = sorted(p["tag"] for p in nossos + deles)
    v = d = 0
    anterior = t_atual
    for it in itens[indice:]:
        t = _ts(it.get("battleTime"))
        e = (it.get("battle") or {}).get("teams") or []
        if anterior - t > 360 or sorted(p.get("tag") for eq in e for p in eq) != tags:
            break
        r = (it.get("battle") or {}).get("result")
        v += r == "victory"
        d += r == "defeat"
        anterior = t
    if v + d > 1:
        out["serie"] = {"v": v, "d": d}
    out["frases"] = frases[:4]
    return out
