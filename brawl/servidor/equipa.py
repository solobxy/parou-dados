"""Modo equipa: quando 2 ou 3 jogadores com o Trunfo estão no mesmo draft, o servidor liga-os e faz um plano
conjunto (picks com os brawlers que cada um tem, bans divididos). Só usa o draft: nada da partida.

Ligação: mesmo mapa e os mesmos nomes nas linhas da equipa (lidos no ecrã), nos últimos minutos.
"""
import difflib
import re
import threading
import time
import unicodedata

_lock = threading.Lock()
_drafts = {}      # chave -> {"t": ts, "membros": {sid: {"nome", "linha", "meus", "visto"}}}
VALIDADE = 240    # s sem notícias de um membro até sair do draft


def norm(n):
    """Minúsculas, letras e números simples: "『ᴾᴿᴼ』Elan✞" -> "proelan" (as letras pequenas valem como normais)."""
    t = unicodedata.normalize("NFKD", n or "").lower()
    return re.sub(r"[^a-z0-9]", "", "".join(c for c in t if not unicodedata.combining(c)))


def parecido(a, b):
    a, b = norm(a), norm(b)
    if not a or not b:
        return False
    if a == b or difflib.SequenceMatcher(None, a, b).ratio() >= 0.75:
        return True
    # o OCR às vezes junta símbolos do nome (clã, decorações): um nome dentro do outro também conta
    return min(len(a), len(b)) >= 4 and (a in b or b in a)


def linha_de(nome_perfil, nomes_linhas):
    """Índice da linha cujo nome lido no ecrã é o do perfil (ou None)."""
    melhor = None
    for i, n in enumerate(nomes_linhas or []):
        if n and parecido(nome_perfil, n):
            r = difflib.SequenceMatcher(None, norm(nome_perfil), norm(n)).ratio()
            if melhor is None or r > melhor[0]:
                melhor = (r, i)
    return melhor[1] if melhor else None


def _chave(mapa, nomes):
    return (mapa or "?") + "|" + "|".join(sorted(norm(n) for n in nomes if n))


def ligar(sid, mapa, nomes_linhas, nome_perfil, meus, rank=None):
    """Regista este jogador no draft e devolve os membros (incluindo ele) com a linha de cada um."""
    agora = time.time()
    linha = linha_de(nome_perfil, nomes_linhas)
    if linha is None or sum(1 for n in nomes_linhas if n) < 2:
        return [], linha
    with _lock:
        for k in [k for k, d in _drafts.items() if agora - d["t"] > 900]:
            _drafts.pop(k, None)
        chave = _chave(mapa, nomes_linhas)
        # tolera pequenas diferenças de leitura dos nomes: procura um draft com o mesmo mapa e 2+ nomes iguais
        if chave not in _drafts:
            for k, d in _drafts.items():
                # mesmo mapa; ou, com o jogo noutra língua (mapa por ler num dos telemóveis), draft dos últimos 2 min
                mesmo_mapa = k.startswith((mapa or "?") + "|")
                sem_mapa = not mapa or k.startswith("?|")
                if not mesmo_mapa and (not sem_mapa or agora - d["t"] > 120):
                    continue
                iguais = sum(1 for a in d["nomes"] for b in nomes_linhas if b and parecido(a, b))
                if iguais >= 2 and agora - d["t"] < 600:
                    chave = k
                    break
        d = _drafts.setdefault(chave, {"t": agora, "nomes": [n for n in nomes_linhas if n], "membros": {}})
        d["t"] = agora
        # a mesma pessoa noutra sessão (draft cancelado e outro logo a seguir com os mesmos colegas e o mesmo
        # mapa) ou alguém que saiu e cuja linha já é de outro: antes ficavam até 4 min e um jogador sozinho via
        # um "plano de equipa" consigo próprio, ou o nome de quem saiu na linha de quem entrou
        for s, m in list(d["membros"].items()):
            if s == sid:
                continue
            if norm(m["nome"]) == norm(nome_perfil) or (m["linha"] == linha and agora - m["visto"] > 20):
                d["membros"].pop(s, None)
        d["membros"][sid] = {"nome": nome_perfil, "linha": linha, "meus": meus or [], "visto": agora, "rank": rank}
        for s in [s for s, m in d["membros"].items() if agora - m["visto"] > VALIDADE]:
            d["membros"].pop(s, None)
        membros = [dict(m, sid=s) for s, m in d["membros"].items()]
    return membros, linha


def plano_equipa(motor, base, membros, picks_linhas, fase, banir):
    """base: estado do draft para o motor (sem 'meus'). picks_linhas: brawler já visto em cada linha (ou None).
    Devolve [{linha, nome, pick, ban}] pela ordem das linhas."""
    if len(membros) < 2:
        return []
    por_linha = {m["linha"]: m for m in membros}
    out = []
    if fase == "ban":
        livres = [b["brawler"] for b in banir]
        for i, linha in enumerate(sorted(por_linha)):
            out.append({"linha": linha, "nome": por_linha[linha]["nome"], "ban": livres[i] if i < len(livres) else None})
        return out
    planeados = list(base.get("nossos", []))
    usados = set(planeados) | set(base.get("deles", [])) | set(base.get("bans", []))
    for linha in sorted(por_linha):
        m = por_linha[linha]
        ja = picks_linhas[linha] if linha < len(picks_linhas) else None
        if ja:
            out.append({"linha": linha, "nome": m["nome"], "pick": ja, "feito": True})
            continue
        estado = dict(base, nossos=planeados, bans=list(usados), meus=[b for b in m["meus"] if b not in usados])
        r = motor.recomendar(estado, 1) if estado["meus"] else []
        if r:
            b = r[0]["brawler"]
            planeados.append(b)
            usados.add(b)
            out.append({"linha": linha, "nome": m["nome"], "pick": b, "prob": r[0]["prob"]})
        else:
            out.append({"linha": linha, "nome": m["nome"], "pick": None})
    return out
