"""Plano de jogo antes da partida (só com o draft: nunca lê a partida, para não haver risco de ban).

Com os 6 picks conhecidos:
  - previsão de vitória da equipa (modelo do motor: força no mapa + confrontos + colegas) — grau B;
  - adversário direto de cada um: a distribuição 1-para-1 que mais favorece a equipa, pelos confrontos medidos — grau A/B;
  - quem vai ao meio e quem vai aos lados, conforme a classe e o modo — grau C (convenção de jogadores);
  - como jogar: agressivo, equilibrado ou recuado, pela vantagem medida contra esta equipa — grau B;
  - o que fazer com os colegas random, pela classe de cada um — grau C;
  - quem focar (o inimigo que mais ganha à vossa equipa), quem procurar (o confronto que mais ganhas), quem
    evitar (o que mais te ganha) e quem da equipa fica com ele — grau A/B (confrontos medidos);
  - faz / evita: pela vantagem medida (B) e pela classe (C).
"""
import itertools

import motor as motor_mod

CLASSE_PT = {"Tank": "tanque", "Assassin": "assassino", "Marksman": "atirador", "Controller": "controlador",
             "Support": "suporte", "Damage Dealer": "dano", "Artillery": "artilharia"}

ESTILO = {
    "Tank": "Abre espaço pelas paredes e arbustos e protege quem vem atrás.",
    "Assassin": "Espera pelo super ou por alguém sozinho. Nunca entres de frente contra os três.",
    "Marksman": "Fica atrás e domina a lane à distância. Não persigas.",
    "Controller": "Segura o meio e corta caminhos com o super. Fica perto da equipa.",
    "Support": "Fica perto do colega mais exposto. Primeiro proteges, depois atacas.",
    "Damage Dealer": "Ganha a tua lane com munição bem gasta. Recua para recarregar.",
    "Artillery": "Joga atrás das paredes, fora da vista. Castiga quem fica parado.",
}

COLEGA = {  # o que fazer quando o colega (random) tem esta classe
    "Tank": "vai entrar primeiro: vai atrás e acaba o que ele começar",
    "Assassin": "vai procurar alvos sozinhos: não o deixes isolado e cobre a fuga",
    "Marksman": "precisa de espaço: não o deixes ser apanhado de perto",
    "Controller": "segura o meio: joga à volta dele",
    "Support": "vai ficar contigo ou com quem estiver à frente: não te afastes demasiado",
    "Damage Dealer": "vai lutar pela lane dele: ajuda quando ele ganhar vantagem",
    "Artillery": "fica atrás das paredes: protege-o de assassinos",
}

# quem vai ao meio, por modo (convenção dos jogadores, grau C)
MEIO = {
    "gemGrab": ["Support", "Controller", "Tank", "Damage Dealer", "Marksman", "Artillery", "Assassin"],
    "brawlBall": ["Controller", "Damage Dealer", "Tank", "Support", "Marksman", "Assassin", "Artillery"],
    "hotZone": ["Controller", "Tank", "Support", "Damage Dealer", "Artillery", "Marksman", "Assassin"],
}
MEIO_PADRAO = ["Controller", "Support", "Damage Dealer", "Tank", "Marksman", "Artillery", "Assassin"]

OBJETIVO = {
    "gemGrab": "Gemas: leva-as {meio}. Com 10 gemas, recuem os três e esperem o fim da contagem.",
    "brawlBall": "Bola: avancem juntos por um lado. Quem tiver o super de partir paredes guarda-o para abrir a baliza.",
    "heist": "Cofre: dois atacam pelo lado mais fraco deles, um defende. Troquem quando o cofre deles estiver a meio.",
    "bounty": "Estrelas: quem tiver mais estrelas joga recuado. Com vantagem no fim, não arrisquem.",
    "hotZone": "Zona: fiquem dentro dela juntos. Ganhar a zona vale mais do que kills.",
    "knockout": "Eliminação: joguem devagar e juntos. Quem morrer primeiro deixa a equipa em 2 contra 3.",
    "wipeout": "Eliminações: troquem só quando ganham. Com vantagem, recuem.",
}


# o que evitar, pela classe (convenção dos jogadores, grau C)
EVITAR = {
    "Tank": "Entrar sozinho, sem os colegas perto.",
    "Assassin": "Entrar de frente contra os três.",
    "Marksman": "Deixar que se aproximem de ti.",
    "Controller": "Largar o meio para ir atrás de kills.",
    "Support": "Afastar-te de quem estás a proteger.",
    "Damage Dealer": "Ficar na frente sem munição.",
    "Artillery": "Ficar à vista dos assassinos deles.",
}

# o que fazer, pela vantagem medida contra esta equipa (grau B)
FAZ = {
    "agressivo": "Ganhas a maior parte dos confrontos: joga para a frente e força as trocas.",
    "equilibrado": "Confrontos equilibrados: troca só com a munição cheia ou com o super.",
    "recuado": "Perdes a maior parte dos confrontos: joga pelo seguro e espera pelos erros deles.",
}

LIMIAR = 0.06   # 1,5 pontos percentuais em log-odds: abaixo disto não vale a pena dizer


def _pct(x):
    return round(x * 25, 1)  # 1 de logit ~ 25 pontos percentuais perto de 50 %


PERTO = ("Tank", "Assassin")          # entram de perto
LONGE = ("Marksman", "Artillery")     # jogam de longe


def _pp(x, sinal=False):
    v = _pct(x)
    return (f"{v:+.1f}" if sinal else f"{abs(v):.1f}").replace(".", ",") + " pp"


def _lista(nomes, e="e"):
    nomes = list(nomes)
    return nomes[0] if len(nomes) == 1 else ", ".join(nomes[:-1]) + f" {e} " + nomes[-1]


def plano(motor, mapa_id, modo, nossos, deles, classes, eu_linha=None, linhas=None, nome=None):
    """nossos/deles: listas de ids (3 cada, já escolhidos). linhas: índice da linha de cada um dos nossos.
    nome(b): nome do brawler para os textos de cada linha (sem ele, {bID}, que a app troca só no objetivo).
    Os textos saem dos confrontos e das classes DESTE draft (a 8/12: "os planos são repetitivos e generalizados";
    antes eram frases fixas por classe, iguais em todos os drafts com as mesmas classes)."""
    if len(nossos) < 1 or len(deles) < 1:
        return None
    N = nome or (lambda b: "{b%d}" % b)
    niveis = motor._niveis(mapa_id, modo)
    forca = {b: float(niveis.s[int(b) - motor_mod.BASE_ID]) for b in nossos + deles}

    def delta(a, b):
        d, n = motor.residuo(niveis, "contra", a, b)     # já descontadas as forças no mesmo nível
        if n < 40:
            return 0.0, 0
        return d, int(n)

    # previsão da equipa
    previsao = motor.previsao(niveis, nossos, deles)

    # adversário direto: a distribuição 1-para-1 com mais vantagem total
    adversario = {}
    if len(deles) == 3:
        melhor = None
        for perm in itertools.permutations(deles):
            s = sum(delta(a, b)[0] for a, b in zip(nossos, perm))
            if melhor is None or s > melhor[0]:
                melhor = (s, perm)
        adversario = dict(zip(nossos, melhor[1]))

    # meio e lados
    ordem = MEIO.get(modo, MEIO_PADRAO)
    rank = lambda b: ordem.index(classes.get(b)) if classes.get(b) in ordem else len(ordem)
    meio = min(nossos, key=rank)

    # quem focar: o inimigo que mais ganha à vossa equipa (força no mapa + confrontos contra os três)
    foco = None
    if deles:
        ameaca = {e: forca[e] - sum(delta(a, e)[0] for a in nossos) for e in deles}
        e_foco = max(deles, key=lambda e: ameaca[e])
        foco = [e_foco, _pct(-sum(delta(a, e_foco)[0] for a in nossos) / 3.0)]

    linhas_out = []
    for i, b in enumerate(nossos):
        vs = [(e, *delta(b, e)) for e in deles]
        medidos = [(e, dd) for e, dd, n in vs if n]
        procura = evita = None
        if medidos:
            e_bom, d_bom = max(medidos, key=lambda x: x[1])
            if d_bom >= LIMIAR:
                procura = [e_bom, _pct(d_bom)]
            e_mau, d_mau = min(medidos, key=lambda x: x[1])
            if d_mau <= -LIMIAR:
                # quem da equipa ganha a esse inimigo (fica com ele)
                outros = [(a, delta(a, e_mau)[0]) for a in nossos if a != b]
                ajuda = max(outros, key=lambda x: x[1]) if outros else None
                evita = [e_mau, _pct(d_mau), ajuda[0] if ajuda and ajuda[1] >= LIMIAR else None]
        media = sum(d for _, d, _ in vs) / max(1, len(vs))
        if media >= 0.08:
            intensidade = "agressivo"
        elif media <= -0.08:
            intensidade = "recuado"
        else:
            intensidade = "equilibrado"
        cls = classes.get(b)
        ganha = sorted(((e, dd) for e, dd, n in vs if n and dd >= LIMIAR), key=lambda x: -x[1])
        perde = sorted(((e, dd) for e, dd, n in vs if n and dd <= -LIMIAR), key=lambda x: x[1])
        # FAZ: contra quem deste draft forçar as trocas
        if ganha:
            faz = (f"Força as trocas contra o {_lista(N(e) for e, _ in ganha[:2])}: ganhas-lhe nos dados "
                   f"({_pp(ganha[0][1], True)} com o {N(ganha[0][0])}).")
            if perde:
                faz += f" Contra o {N(perde[0][0])}, só com o super ou com um colega."
        elif perde:
            faz = "Nenhum deles perde contigo nos dados: entra a seguir a um colega e acaba o que ele começar."
        else:
            faz = FAZ[intensidade]
        # NÃO FAÇAS: o confronto que perdes, e quem da equipa fica com ele
        if evita:
            fica = f" Deixa-o para o {N(evita[2])}, que lhe ganha." if evita[2] else " Fica perto da equipa quando ele aparecer."
            evitar_t = f"Lutar sozinho com o {N(evita[0])} (ganha-te {str(abs(evita[1])).replace(".", ",")} pp).{fica}"
        else:
            evitar_t = EVITAR.get(cls, "Lutar sozinho longe da equipa.")
        # estilo: a tua classe contra a composição deles (de perto / de longe)
        deles_perto = [e for e in deles if classes.get(e) in PERTO]
        deles_longe = [e for e in deles if classes.get(e) in LONGE]
        if cls in LONGE + ("Damage Dealer", "Support", "Controller") and len(deles_perto) >= 2:
            estilo = (f"Eles têm {_lista(N(e) for e in deles_perto)} para te apanhar de perto: joga atrás de um colega "
                      "e guarda munição para quando entrarem.")
        elif cls in PERTO and len(deles_longe) >= 2:
            estilo = (f"Eles têm {_lista(N(e) for e in deles_longe)} de longe: chega-lhes pelas paredes e arbustos, "
                      "nunca em campo aberto.")
        elif cls in PERTO and deles_perto and not deles_longe:
            estilo = (f"Eles também jogam de perto ({_lista(N(e) for e in deles_perto)}): não entres primeiro, "
                      "espera que gastem o super.")
        else:
            estilo = ESTILO.get(cls, "Joga pela equipa e pelo objetivo.")
        # o que fazer com este colega (aparece no plano dos outros)
        if ganha:
            colega = f"ganha ao {N(ganha[0][0])}: ajuda-o a apanhá-lo"
        elif perde:
            colega = f"perde com o {N(perde[0][0])}: não o deixes sozinho contra ele"
        else:
            colega = COLEGA.get(cls, "joga pela equipa")
        linhas_out.append({
            "brawler": b,
            "linha": linhas[i] if linhas else i,
            "eu": (linhas[i] if linhas else i) == eu_linha,
            "classe": CLASSE_PT.get(cls, ""),
            "posicao": "meio" if b == meio else "lado",
            "intensidade": intensidade,
            "estilo": estilo,
            "colega": colega,
            "adversario": adversario.get(b),
            "vs": [[e, _pct(d), n] for e, d, n in vs if n],
            "procura": procura,
            "evita": evita,
            "faz": faz,
            "evitar": evitar_t,
        })
    obj = OBJETIVO.get(modo)
    if obj and "{meio}" in obj:
        obj = obj.replace("{meio}", "{b%d}" % meio)  # a app troca {bID} pelo nome
    # a chave do jogo: o confronto que mais pesa neste draft (para um lado ou para o outro)
    pares = [(delta(a, e)[0], a, e) for a in nossos for e in deles]
    pares = [x for x in pares if abs(x[0]) >= LIMIAR]
    chave = ""
    if pares:
        d, a, e = max(pares, key=lambda x: abs(x[0]))
        chave = (f"Chave do jogo: o {{b{a}}} ganha ao {{b{e}}} ({_pp(d, True)}), procurem esse confronto. " if d > 0
                 else f"Perigo: o {{b{e}}} ganha ao {{b{a}}} ({_pp(d, True)}), o {{b{a}}} não vai sozinho contra ele. ")
    # alcance das duas equipas
    np_ = sum(1 for b in nossos if classes.get(b) in PERTO)
    nl = sum(1 for b in nossos if classes.get(b) in LONGE)
    dp = sum(1 for b in deles if classes.get(b) in PERTO)
    dl = sum(1 for b in deles if classes.get(b) in LONGE)
    comp = ""
    if nl > dl and dp >= 1:
        comp = "Vocês têm mais alcance: joguem à distância e castiguem quem entrar. "
    elif dl > nl and np_ >= 1:
        comp = "Eles têm mais alcance: encurtem a distância pelas paredes e arbustos, juntos. "
    elif dp >= 2 and np_ <= 1:
        comp = "Eles vão entrar de perto: fiquem juntos e gastem o dano no primeiro que entrar. "
    obj = (chave + comp + (obj or "")).strip() or None
    # numa melhor de 3 o que mudar se o 1.º jogo correr mal, com estes brawlers
    plano_b = None
    if foco:
        quem = max(nossos, key=lambda a: delta(a, foco[0])[0])
        if delta(quem, foco[0])[0] >= LIMIAR:
            plano_b = (f"Se perderem o 1.º jogo: o {{b{quem}}} fica com o {{b{foco[0]}}} o jogo todo "
                       f"e os outros dois jogam para ele.")
        else:
            plano_b = (f"Se perderem o 1.º jogo: ninguém ganha ao {{b{foco[0]}}} sozinho, por isso vão sempre "
                       f"dois a ele.")
    return {"previsao": round(previsao, 3), "linhas": linhas_out, "objetivo": obj, "foco": foco,
            "plano_b": plano_b}


def plano_cego(motor, estado, classes, eu_linha=None, linhas=None, nome=None):
    """Plano quando os picks deles não se veem (até ao Diamante escolhem todos ao mesmo tempo). Até 22/12/2026 não
    aparecia plano nenhum nestes lobbies: pedia-se pelo menos um inimigo lido e eles nunca aparecem no ecrã.
    Faz-se com o que eles costumam jogar neste mapa (sem os banidos): quem é provável encontrar, a quem ganhas, de
    quem foges, e a percentagem contra todas as equipas possíveis (média, pior e melhor caso)."""
    nossos = list(estado.get("nossos") or [])
    r = motor.contra_provaveis(estado, 25)
    if not nossos or not r:
        return None
    N = nome or (lambda b: "{b%d}" % b)
    modo = estado.get("modo")
    ctx = motor._niveis(estado.get("mapa_id"), modo)
    prov = r["provaveis"]

    def delta(a, b):
        d, n = motor.residuo(ctx, "contra", a, b)
        return d if n >= 40 else 0.0
    ordem = MEIO.get(modo, MEIO_PADRAO)
    meio = min(nossos, key=lambda b: ordem.index(classes.get(b)) if classes.get(b) in ordem else len(ordem))
    out = []
    for i, b in enumerate(nossos):
        # o que conta é aparecer mesmo: hipótese de o ver vezes o que o confronto vale
        d = [(e, delta(b, e), v) for e, v in prov]
        ganha = sorted((x for x in d if x[1] >= LIMIAR and x[2] >= 0.04), key=lambda x: -x[1] * x[2])[:2]
        perde = sorted((x for x in d if x[1] <= -LIMIAR and x[2] >= 0.04), key=lambda x: x[1] * x[2])[:2]
        media = sum(x[1] * x[2] for x in d) / max(1e-6, sum(x[2] for x in d))
        intens = "agressivo" if media >= 0.03 else "recuado" if media <= -0.03 else "equilibrado"
        cls = classes.get(b)
        evita = None
        if perde:
            e = perde[0][0]
            ajuda = max(((delta(a, e), a) for a in nossos if a != b), default=(0, None))
            evita = [e, _pct(perde[0][1]), ajuda[1] if ajuda[0] >= LIMIAR else None]
        if ganha:
            faz = f"Se aparecer {_lista((N(x[0]) for x in ganha), "ou")}, força a troca: ganhas-lhe nos dados ({_pp(ganha[0][1], True)})."
        else:
            faz = ESTILO.get(cls, "Joga pela equipa e pelo objetivo.")
        if evita:
            nome_perde = _lista((N(x[0]) for x in perde), "ou")
            fica = f" Deixa-o para o {N(evita[2])}, que lhe ganha." if evita[2] else " Se ele aparecer, fica perto da equipa."
            evitar_t = f"Lutar sozinho com {nome_perde} (ganha-te {str(abs(evita[1])).replace('.', ',')} pp).{fica}"
        else:
            evitar_t = EVITAR.get(cls, "Lutar sozinho longe da equipa.")
        out.append({
            "brawler": b, "linha": linhas[i] if linhas else i, "eu": (linhas[i] if linhas else i) == eu_linha,
            "classe": CLASSE_PT.get(cls, ""), "posicao": "meio" if b == meio else "lado", "intensidade": intens,
            "estilo": ESTILO.get(cls, "Joga pela equipa e pelo objetivo."), "colega": COLEGA.get(cls, "joga pela equipa"),
            "adversario": None, "vs": [], "procura": [ganha[0][0], _pct(ganha[0][1])] if ganha else None, "evita": evita,
            "faz": faz, "evitar": evitar_t})
    obj = OBJETIVO.get(modo)
    if obj and "{meio}" in obj:
        obj = obj.replace("{meio}", "{b%d}" % meio)
    equipa = lambda e: round(sum(delta(a, e) for a in nossos) * 25, 1)
    return {"previsao": r["prob"], "pior": r["pior"], "melhor": r["melhor"], "cenarios": r["cenarios"], "cego": True,
            "pior_equipa": r["pior_equipa"], "melhor_equipa": r["melhor_equipa"], "linhas": out, "objetivo": obj,
            "foco": None, "plano_b": None,
            # os mais prováveis do lado deles: [brawler, hipótese de o verem, pontos do confronto com a vossa equipa]
            "provaveis": [[e, round(v, 2), equipa(e)] for e, v in prov[:5]]}
