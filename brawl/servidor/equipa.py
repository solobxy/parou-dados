"""Modo equipa: quando 2 ou 3 jogadores com o Trunfo estão no mesmo draft, o servidor liga-os e faz um plano
conjunto (picks com os brawlers que cada um tem, bans divididos). Só usa o draft: nada da partida.

Ligação: amigos (já jogaram Ranked na mesma equipa) no mesmo mapa ao mesmo tempo, ou os mesmos nomes nas linhas da equipa.
"""
import difflib
import re
import threading
import time
import unicodedata

_lock = threading.Lock()
_drafts = {}      # n.º -> {"t": ts, "membros": {sid: {"nome", "linha", "meus", "visto", "tag", "mapa", "nomes", ...}}}
_novo = [0]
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


def _iguais(a, b):
    return sum(1 for x in a or [] if x and any(y and parecido(x, y) for y in b or []))


def _mesma_pessoa(a, b):
    return a["tag"] == b["tag"] if a.get("tag") and b.get("tag") else norm(a["nome"]) == norm(b["nome"])


def _mesmo_draft(a, b, agora):
    """As leituras destes dois telemóveis são do mesmo draft, do mesmo lado? a: a de agora. b: a última do outro."""
    if a["mapa"] and b["mapa"] and a["mapa"] != b["mapa"]:
        return False
    if a["slots"] and b["slots"] and set(a["slots"]) != set(b["slots"]):
        return False                         # um está na equipa que escolhe primeiro e o outro na outra
    ha = agora - b["visto"]
    # mapa por ler num deles (outra língua, ou o draft acabou de abrir): só se os drafts começaram ao mesmo tempo
    juntos = bool(a["mapa"] and b["mapa"]) or abs((a["ini"] or agora) - (b["ini"] or agora)) < 20
    if ha < 120 and _iguais(b["nomes"], a["nomes"]) >= 2:
        return True
    if ha > 12 or not juntos or (a["linha"] is not None and a["linha"] == b["linha"]):
        return False
    # amigos (já jogaram Ranked na mesma equipa), no mesmo mapa e a ler agora: não é preciso ler nome nenhum. A 27/12 três
    # amigos fizeram um draft inteiro sem se ligarem porque cada telemóvel leu os nomes à sua maneira
    if (b["tag"] and b["tag"] in a["amigos"]) or (a["tag"] and a["tag"] in b["amigos"]):
        return True
    return linha_de(a["nome"], b["nomes"]) is not None and linha_de(b["nome"], a["nomes"]) is not None


def _linhas(eu, outros):
    """A linha de quem não a leu no seu ecrã: pelo nome no ecrã de um amigo, ou a única que sobra dos três."""
    todos = [eu] + outros
    r = {id(m): m["linha"] for m in todos}
    for m in todos:
        if r[id(m)] is None:
            for o in todos:
                ln = linha_de(m["nome"], o["nomes"]) if o is not m else None
                if ln is not None and ln not in r.values():
                    r[id(m)] = ln
                    break
    faltam = [m for m in todos if r[id(m)] is None]
    livres = {0, 1, 2} - {v for v in r.values() if v is not None}
    # (só entre amigos: de um estranho não se adivinha a linha)
    if len(todos) == 3 and len(faltam) == 1 and len(livres) == 1 and all(
            o is faltam[0] or o["tag"] in faltam[0]["amigos"] or (faltam[0]["tag"] and faltam[0]["tag"] in o["amigos"]) for o in todos):
        r[id(faltam[0])] = livres.pop()
    return r


def desligar(sid):
    with _lock:
        for k, d in list(_drafts.items()):
            d["membros"].pop(sid, None)
            if not d["membros"]:
                _drafts.pop(k)


def ligar(sid, mapa, nomes_linhas, nome_perfil, meus, rank=None, mestria=None, linha_ant=None, linha_certa=None,
          tag=None, amigos=None, ini=None, slots=None):
    """Regista este jogador no draft e devolve os membros (incluindo ele) com a linha de cada um.
    linha_ant: a linha onde estava, se o nome não se ler neste frame. linha_certa: a que o jogo marca com a moldura.
    amigos: {tag: {"nome", "conta"}} de quem usa o Trunfo e já jogou comigo; conta() -> (brawlers, mestria, rank). ini: quando
    começou este draft neste telemóvel.
    Quem se ligou fica ligado até o draft acabar: um nome mal lido a meio não desfaz a equipa."""
    agora = time.time()
    nomes_linhas = list(nomes_linhas or [])
    amigos = amigos or {}
    linha = linha_certa if linha_certa is not None else linha_de(nome_perfil, nomes_linhas)
    if linha is None and linha_ant is not None:
        linha = linha_ant
    eu = {"nome": nome_perfil, "linha": linha, "meus": meus or [], "visto": agora, "rank": rank, "mestria": mestria or {},
          "tag": tag, "amigos": set(amigos), "ini": ini, "mapa": mapa, "nomes": nomes_linhas,
          "slots": list(slots) if slots and len(slots) == 3 and all(slots) else None}
    with _lock:
        for k, d in list(_drafts.items()):
            for s, m in list(d["membros"].items()):
                # (a mesma pessoa noutra sessão: um draft cancelado e outro logo a seguir)
                if agora - m["visto"] > VALIDADE or (s != sid and eu["tag"] and m["tag"] == eu["tag"]):
                    d["membros"].pop(s)
            if not d["membros"]:
                _drafts.pop(k)
        meu = next((k for k, d in _drafts.items() if sid in d["membros"]), None)
        if meu is not None:
            m = _drafts[meu]["membros"][sid]
            if (m["mapa"] and mapa and m["mapa"] != mapa) or m["ini"] != ini:
                _drafts[meu]["membros"].pop(sid)            # draft novo na mesma sessão
                if not _drafts[meu]["membros"]:
                    _drafts.pop(meu)
                meu = None
        for k, d in list(_drafts.items()):
            if k == meu or not any(_mesmo_draft(eu, m, agora) for m in d["membros"].values()):
                continue
            if meu is None:
                meu = k
            else:                                           # dois grupos que afinal são o mesmo draft
                _drafts[meu]["membros"].update(_drafts.pop(k)["membros"])
        if meu is None:
            meu = _novo[0] = _novo[0] + 1
            _drafts[meu] = {"membros": {}}
        d = _drafts[meu]
        for s, m in list(d["membros"].items()):
            # a mesma pessoa, ou alguém que saiu: a linha já é de outro, ou não voltou desde que este draft começou
            if s != sid and (_mesma_pessoa(m, eu) or (agora - m["visto"] > 20 and (
                    (linha is not None and m["linha"] == linha) or (ini and m["visto"] < ini - 3)))):
                d["membros"].pop(s)
        d["membros"][sid] = eu
        d["t"] = agora
        outros = sorted(((s, m) for s, m in d["membros"].items() if s != sid), key=lambda x: -x[1]["visto"])[:2]
        linhas = _linhas(eu, [m for _, m in outros])
    linha = linhas[id(eu)]
    if linha is None:
        return [], None
    membros = [dict(eu, sid=sid, linha=linha)]
    ocupadas = {linha}
    for s, m in outros:
        ln = linhas[id(m)]
        if ln in ocupadas:
            ln = linha_de(m["nome"], nomes_linhas)          # trocaram de lugar e o telemóvel dele ainda não deu por isso
        if ln is not None and ln not in ocupadas:
            ocupadas.add(ln)
            membros.append(dict(m, sid=s, linha=ln))
    # um amigo da equipa sem o Trunfo aberto neste draft (ou que ainda não se ligou): conhece-se pelo nome e conta com os
    # brawlers da conta dele
    ligados = {m.get("tag") for m in membros} - {None}
    for t, a in sorted(amigos.items()):
        if t in ligados or len(membros) >= 3 or any(norm(m["nome"]) == norm(a["nome"]) for m in membros):
            continue
        n = norm(a["nome"])
        ln = next((i for i, x in enumerate(nomes_linhas[:3]) if i not in ocupadas and len(n) >= 3 and x and (
            norm(x) == n or (len(n) >= 4 and difflib.SequenceMatcher(None, norm(x), n).ratio() >= 0.85))), None)
        if ln is None:
            continue
        b, ms, rk = a["conta"]()
        ocupadas.add(ln)
        membros.append({"nome": a["nome"], "linha": ln, "meus": b or [], "mestria": ms or {}, "rank": rk, "visto": agora,
                        "tag": t, "sid": "conta:" + t, "sem_app": True})
    return membros, linha


def sessoes_do_draft(nomes_linhas, sid=None):
    """Quem usa o Trunfo no draft com estes nomes (2+ iguais e a ler agora), ou no meu, mesmo sem se saber a minha linha (o
    meu nome por ler neste telemóvel). Para usar o mapa que eles leram; não me junta à equipa."""
    agora = time.time()
    melhor = None
    with _lock:
        for d in _drafts.values():
            if agora - d["t"] > 15:
                continue
            if sid is not None and sid in d["membros"]:
                melhor = d
                break
            if any(_iguais(m["nomes"], nomes_linhas) >= 2 for m in d["membros"].values()) and \
                    (melhor is None or d["t"] > melhor["t"]):
                melhor = d
        return [dict(m, sid=s) for s, m in melhor["membros"].items()] if melhor else []


def ordem_picks(membros, slots=None):
    """Linhas dos membros pela ordem em que escolhem (o n.º do pick de cada linha, se lido; senão a ordem das
    linhas). Desde novembro de 2026 a ordem pode ter sido trocada e a linha de cima já não é sempre a primeira."""
    linhas = sorted({m["linha"] for m in membros if m.get("linha") is not None})
    if slots and len(slots) == 3:
        return sorted(linhas, key=lambda ln: slots[ln] if ln < 3 else 99)
    return linhas


def dividir_bans(membros, lista, slots=None, a_escolher=None, fixos=None):
    """Um ban diferente para cada amigo, igual em todos os telemóveis: {linha: brawler} e a reserva (o melhor ban que
    sobra). lista: brawlers por ordem de valor. a_escolher: o brawler em que cada linha está a mexer.
    - um colega sem o Trunfo já está a banir um deles: esse passa a ser o seguinte da lista (dois iguais é um perdido);
    - um amigo vai banir o que era de outro: trocam.
    fixos: {linha: o ban que o telemóvel dele já lhe mostrou}, que não muda sem razão."""
    ordem = ordem_picks(membros, slots)
    mexe = {i: b for i, b in enumerate(a_escolher or []) if b}
    de_fora = {b for i, b in mexe.items() if i not in ordem}
    dado = {}
    for ln in ordem:
        b = (fixos or {}).get(ln)
        if b in lista and b not in dado.values():
            dado[ln] = b
    resto = [b for b in lista if b not in dado.values()]
    for ln in ordem:
        if ln not in dado and resto:
            dado[ln] = resto.pop(0)
    sobra = [b for b in resto if b not in de_fora]
    for ln in ordem:
        if dado.get(ln) in de_fora and sobra:
            dado[ln] = sobra.pop(0)
    for ln in ordem:
        x = mexe.get(ln)
        dono = next((o for o in ordem if o != ln and x and dado.get(o) == x and mexe.get(o) != x), None)
        if dono is not None and ln in dado:
            dado[dono], dado[ln] = dado[ln], x
    sobra = [b for b in sobra if b not in mexe.values()]
    return dado, (sobra[0] if sobra else None)


def bans_da_equipa(membros, eu, dado, reserva, fichas, slots=None):
    """As 3 cartas de ban no telemóvel de cada um: a minha primeiro, depois as dos amigos, cada uma com o nome no jogo.
    Só com um amigo, a 3.ª é a reserva. fichas: {brawler: sugestão completa}."""
    nomes = {m["linha"]: m["nome"] for m in membros}
    ordem = sorted(ordem_picks(membros, slots), key=lambda ln: ln != eu)
    out = [dict(fichas[dado[ln]], nome=nomes[ln], eu=ln == eu) for ln in ordem if dado.get(ln) in fichas]
    if len(ordem) < 3 and reserva in fichas:
        out.append(dict(fichas[reserva], reserva=True))
    return out


def plano_equipa(motor, base, membros, picks_linhas, fase, banir, slots=None, bans=None):
    """base: estado do draft para o motor (sem 'meus'). picks_linhas: brawler já confirmado em cada linha (ou None).
    Devolve [{linha, nome, pick, ban}] pela ordem dos picks. Cada amigo com o que tem desbloqueado e o seu
    historial (mestria): o "joga X" que vês no teu cartão é o mesmo X que aparece no dele."""
    if len(membros) < 2:
        return []
    por_linha = {m["linha"]: m for m in membros}
    ordem = ordem_picks(membros, slots)
    out = []
    if fase == "ban":
        bans = bans if bans is not None else dividir_bans(membros, [b["brawler"] for b in banir], slots)[0]
        for linha in ordem:
            out.append({"linha": linha, "nome": por_linha[linha]["nome"], "ban": bans.get(linha)})
        return out
    # todos os que ainda não escolheram de uma vez: experimentam-se as combinações dos melhores de cada um e fica a
    # melhor equipa (antes escolhia-se um a seguir ao outro e o 1.º podia ficar com o brawler que mais fazia falta
    # ao 2.º, que tem outras contas)
    faltam = [ln for ln in ordem if not (ln < len(picks_linhas) and picks_linhas[ln])]
    # o plano parte só dos picks à vista de todos (não do hover de cada telemóvel): sai igual em todos os cartões
    nossos = [b for b in picks_linhas if b] if picks_linhas else list(base.get("nossos", []))
    estado = dict(base, nossos=nossos)
    # Sem uma ordem fiável, nenhum telemóvel usa o seu próprio slot como início.
    estado.pop("meu_slot", None)
    escolha = {}
    if faltam:
        if slots and not base.get("simultaneo"):
            estado["meu_slot"] = min(slots[ln] for ln in faltam if ln < len(slots))
        if len(faltam) == 1:
            m = por_linha[faltam[0]]
            r = [x["brawler"] for x in motor.recomendar(dict(estado, meus=m["meus"], mestria=m.get("mestria") or {}), 1)]
        else:
            r = motor.conjunto(estado, [dict(por_linha[ln], slot=slots[ln] if slots and ln < len(slots) else None)
                                         for ln in faltam])
        escolha = dict(zip(faltam, r or []))
    for linha in ordem:
        m = por_linha[linha]
        ja = picks_linhas[linha] if linha < len(picks_linhas) else None
        if ja:
            out.append({"linha": linha, "nome": m["nome"], "pick": ja, "feito": True})
        else:
            out.append({"linha": linha, "nome": m["nome"], "pick": escolha.get(linha)})
    return out
