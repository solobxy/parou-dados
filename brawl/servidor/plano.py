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
import math

CLASSE_PT = {"Tank": "tanque", "Assassin": "assassino", "Marksman": "atirador", "Controller": "controlador",
             "Support": "suporte", "Damage Dealer": "dano", "Artillery": "artilharia"}

ESTILO = {
    "Tank": "Abre espaço pelas paredes e arbustos e protege quem vem atrás.",
    "Assassin": "Espera pelo super ou por alguém sozinho. Nunca entres de frente contra os três.",
    "Marksman": "Fica atrás e domina a lane à distância. Não persigas.",
    "Controller": "Segura o meio e corta caminhos com o super. Joga para a equipa, não para kills.",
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

LIMIAR = 0.04   # 1 ponto percentual em log-odds: abaixo disto não vale a pena dizer


def _pct(x):
    return round(x * 25, 1)  # 1 de logit ~ 25 pontos percentuais perto de 50 %


def plano(motor, mapa_id, modo, nossos, deles, classes, eu_linha=None, linhas=None):
    """nossos/deles: listas de ids (3 cada, já escolhidos). linhas: índice da linha de cada um dos nossos."""
    if len(nossos) < 1 or len(deles) < 1:
        return None
    niveis = motor._niveis(mapa_id, modo)
    lg = lambda p: math.log(max(1e-3, p) / max(1e-3, 1 - p))
    forca = {b: lg(motor.forca(niveis, b)[0]) for b in nossos + deles}

    def delta(a, b):
        d, n = motor.residuo(niveis, "contra", a, b)     # já descontadas as forças no mesmo nível
        if n < 40:
            return 0.0, 0
        return d, int(n)

    # previsão da equipa
    total = sum(forca[b] for b in nossos) - sum(forca[b] for b in deles)
    for a in nossos:
        for b in deles:
            total += delta(a, b)[0] / 3.0
    for a, b in itertools.combinations(nossos, 2):
        d, n = motor.residuo(niveis, "com", a, b)
        if n >= 40:
            total += d / 3.0
    previsao = 1 / (1 + math.exp(-total))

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
        ameaca = {e: forca[e] - sum(delta(a, e)[0] for a in nossos) / 3.0 for e in deles}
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
        # 0,08: desde que os confrontos se encolhem mais (K_RES), os resíduos medidos são ~metade do que eram
        if media >= 0.08:
            intensidade = "agressivo"
        elif media <= -0.08:
            intensidade = "recuado"
        else:
            intensidade = "equilibrado"
        cls = classes.get(b)
        linhas_out.append({
            "brawler": b,
            "linha": linhas[i] if linhas else i,
            "eu": (linhas[i] if linhas else i) == eu_linha,
            "classe": CLASSE_PT.get(cls, ""),
            "posicao": "meio" if b == meio else "lado",
            "intensidade": intensidade,
            "estilo": ESTILO.get(cls, "Joga pela equipa e pelo objetivo."),
            "colega": COLEGA.get(cls, "joga pela equipa"),
            "adversario": adversario.get(b),
            "vs": [[e, _pct(d), n] for e, d, n in vs if n],
            "procura": procura,
            "evita": evita,
            "faz": FAZ[intensidade],
            "evitar": EVITAR.get(cls, "Lutar sozinho longe da equipa."),
        })
    obj = OBJETIVO.get(modo)
    if obj and "{meio}" in obj:
        obj = obj.replace("{meio}", "{b%d}" % meio)  # a app troca {bID} pelo nome
    return {"previsao": round(previsao, 3), "linhas": linhas_out, "objetivo": obj, "foco": foco}
