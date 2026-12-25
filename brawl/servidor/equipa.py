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


def ligar(sid, mapa, nomes_linhas, nome_perfil, meus, rank=None, mestria=None, linha_ant=None, linha_certa=None):
    """Regista este jogador no draft e devolve os membros (incluindo ele) com a linha de cada um.
    linha_ant: a linha onde estava, se o nome não se ler neste frame. linha_certa: a que o jogo marca com a moldura."""
    agora = time.time()
    linha = linha_certa if linha_certa is not None else linha_de(nome_perfil, nomes_linhas)
    if linha is None and linha_ant is not None:
        linha = linha_ant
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
        d["membros"][sid] = {"nome": nome_perfil, "linha": linha, "meus": meus or [], "visto": agora, "rank": rank,
                             "mestria": mestria or {}}
        for s in [s for s, m in d["membros"].items() if agora - m["visto"] > VALIDADE]:
            d["membros"].pop(s, None)
        membros = [dict(m, sid=s) for s, m in d["membros"].items()]
    return membros, linha


def sessoes_do_draft(nomes_linhas):
    """Quem usa o Trunfo no draft com estes nomes (2+ iguais e a ler agora), mesmo sem se saber a minha linha (o
    meu nome por ler neste telemóvel). Para usar o mapa que eles leram; não me junta à equipa."""
    if sum(1 for n in nomes_linhas or [] if n) < 2:
        return []
    agora = time.time()
    melhor = None
    with _lock:
        for d in _drafts.values():
            if agora - d["t"] > 15:
                continue
            iguais = sum(1 for a in d["nomes"] for b in nomes_linhas if b and parecido(a, b))
            if iguais >= 2 and (melhor is None or d["t"] > melhor["t"]):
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
    nossos = [b for i, b in enumerate(picks_linhas) if b] or list(base.get("nossos", []))
    estado = dict(base, nossos=nossos)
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
