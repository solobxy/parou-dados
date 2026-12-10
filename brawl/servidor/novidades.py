"""Novidades para o cartão do Trunfo fora do draft (tocar no botão do Trunfo quando não há draft).

Junta, sem mexer no que já foi enviado como notificação:
- hoje: o teu Ranked de hoje (vitórias, derrotas, o brawler que mais ganhou) pelo battlelog oficial. Certo.
- amigos: os amigos com o Trunfo (rank e Ranked de hoje). Certo (perfis e battlelogs oficiais).
- brawlers: o que mudou nos teus brawlers nos últimos 7 dias (novo brawler, nível, gadget, star power,
  hypercharge), comparando o perfil oficial com o último visto. Certo, desde a 1.ª vez que o Trunfo te vê.
- o resto vem das mesmas contas das notificações (buffs e nerfs, o que mudaram de facto, meta a mexer, dicas).
"""
import calendar
import json
import os
import threading
import time

DIA = 86400
RANKS = [None] + [f"{n} {r}" for n in ("Bronze", "Prata", "Ouro", "Diamante", "Mítico", "Lendário", "Masters")
                  for r in ("I", "II", "III")] + ["Pro"]
_lock = threading.Lock()


def _ts(t):
    try:
        return calendar.timegm(time.strptime(t[:15], "%Y%m%dT%H%M%S"))
    except (TypeError, ValueError):
        return 0


def ranked_hoje(battlelog, tag, agora=None, desde=None):
    """(vitórias, derrotas, {brawler: [v, n]}) dos jogos de Ranked desde a meia-noite (hora de Portugal ~ UTC)."""
    agora = agora or time.time()
    desde = desde if desde is not None else agora - (agora % DIA)
    v = d = 0
    por = {}
    for it in (battlelog or {}).get("items", []):
        b = (it or {}).get("battle") or {}
        if b.get("type") not in ("soloRanked", "teamRanked") or _ts(it.get("battleTime")) < desde:
            continue
        res = b.get("result")
        if res not in ("victory", "defeat"):
            continue
        ganhou = res == "victory"
        v += ganhou
        d += not ganhou
        tag = "#" + (tag or "").lstrip("#").upper()
        for eq in b.get("teams") or []:
            for j in eq:
                if tag and (j.get("tag") or "").upper() == tag:
                    bid = (j.get("brawler") or {}).get("id")
                    if bid:
                        x = por.setdefault(int(bid), [0, 0])
                        x[0] += ganhou
                        x[1] += 1
    return v, d, por


def _assinatura(b):
    return [b.get("power", 0), len(b.get("gadgets") or []), len(b.get("starPowers") or []),
            len(b.get("hyperCharges") or []), len(b.get("gears") or [])]


def mudancas_brawlers(pasta, tag, perfil, nomes, agora=None):
    """O que mudou nos brawlers desde o último perfil visto (guardado por tag). Devolve as mudanças dos
    últimos 7 dias, as mais novas primeiro."""
    agora = agora or time.time()
    os.makedirs(pasta, exist_ok=True)
    f = os.path.join(pasta, tag.lstrip("#").upper() + ".json")
    with _lock:
        try:
            with open(f) as fh:
                st = json.load(fh)
        except (OSError, ValueError):
            st = {}
        antes = st.get("b")
        atual = {str(b["id"]): _assinatura(b) for b in (perfil or {}).get("brawlers", []) if b.get("id")}
        novas = []
        nome = lambda i: nomes.get(int(i)) or nomes.get(str(i)) or "Brawler"
        if antes is not None:
            for i, a in atual.items():
                x = antes.get(i)
                if x is None:
                    novas.append({"tipo": "brawler", "brawler": int(i), "titulo": f"Novo brawler: {nome(i)}",
                                  "texto": "Já conta nas tuas sugestões."})
                    continue
                if a[0] > x[0]:
                    novas.append({"tipo": "brawler", "brawler": int(i), "titulo": f"{nome(i)} no nível {a[0]}",
                                  "texto": "Subiste de nível." if a[0] < 11 else "Pronto para o Ranked (nível 11)."})
                coisas = [(a[1] - x[1], "gadget", "gadgets"), (a[2] - x[2], "star power", "star powers"),
                          (a[3] - x[3], "hypercharge", "hypercharges"), (a[4] - x[4], "gear", "gears")]
                for k, um, varios in coisas:
                    if k > 0:
                        novas.append({"tipo": "brawler", "brawler": int(i),
                                      "titulo": f"{nome(i)}: {'novo ' + um if k == 1 else f'{k} {varios} novos'}",
                                      "texto": "A build do plano de jogo já o tem em conta."})
        for n in novas:
            n["quando"] = int(agora)
        hist = [m for m in st.get("m", []) if agora - m.get("quando", 0) < 14 * DIA] + novas
        st = {"t": int(agora), "b": atual, "m": hist[-40:]}
        tmp = f + ".tmp"
        with open(tmp, "w") as fh:
            json.dump(st, fh)
        os.replace(tmp, f)
    recentes = [m for m in hist if agora - m["quando"] < 7 * DIA]
    return sorted(recentes, key=lambda m: -m["quando"])


def item_hoje(v, d, por, nomes):
    if v + d == 0:
        return None
    melhor = max(por.items(), key=lambda kv: (kv[1][0], kv[1][1]), default=None)
    extra = ""
    if melhor and melhor[1][0] >= 2:
        n = nomes.get(melhor[0]) or nomes.get(str(melhor[0])) or ""
        extra = f" O {n} deu-te {melhor[1][0]} das vitórias." if n else ""
    return {"tipo": "hoje", "brawler": melhor[0] if melhor and melhor[1][0] else None,
            "titulo": f"Hoje: {v} {'vitória' if v == 1 else 'vitórias'}, {d} {'derrota' if d == 1 else 'derrotas'}",
            "texto": ("Bom dia de Ranked." if v > d else "Dia difícil." if d > v
                      else "Empatado.") + extra}


def item_amigo(nome, perfil, v, d):
    r = (perfil or {}).get("rankedRank") or 0
    rank = RANKS[r] if 0 < r < len(RANKS) else None
    if not rank and v + d == 0:
        return None
    partes = []
    if rank:
        partes.append(f"Está em {rank}")
    if v + d:
        partes.append(f"hoje {v}V {d}D no Ranked")
    return {"tipo": "amigo", "titulo": nome, "texto": ", ".join(partes) + ".", "rank": r or None}
