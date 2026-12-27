"""De quem é a vez e quem escolhe primeiro, pelo que se vê no ecrã (sem ler texto, em qualquer língua).

Porquê: a 23/12/2026, num draft em Layer Cake, os números das nossas linhas leram-se 1-4-5 numa única captura feita
com o jogo ainda a voltar de uma janela pequena; eram 2-3-6. Essa leitura ficou para o draft todo e o Trunfo disse
"É a tua vez" na vez deles, com 49 capturas seguidas a mostrar vistos impossíveis para aquela ordem.

Agora a ordem é uma conta que nunca fecha. Só há duas (nós 1-4-5 ou nós 2-3-6; as linhas estão sempre por ordem
crescente: 2412 leituras guardadas, 0 exceções) e cada captura dá pontos a uma delas:
  - os números à vista, nas nossas linhas e nos quadrados deles;
  - a moldura branca em quem está a escolher, com os picks que já estão feitos;
  - os vistos verdes (há combinações que só existem numa das ordens).
O que se viu por último pesa mais, por isso uma leitura má desfaz-se em 1 ou 2 capturas.
"""
SLOTS_A, SLOTS_B = (1, 4, 5), (2, 3, 6)
TECTO = 8.0             # pontos máximos: mais do que isto só atrasava a correção de um erro
MIN_ORDEM = 0.8         # abaixo disto não se diz que ordem é


def slots(somos_primeiros):
    """N.º de pick de cada linha nossa e de cada quadrado deles."""
    return (list(SLOTS_A), list(SLOTS_B)) if somos_primeiros else (list(SLOTS_B), list(SLOTS_A))


def tipo_moldura(leitura):
    """O que a moldura branca diz nesta captura: ("ban", i) a minha linha nos bans; ("nos", i) ou ("deles", i) quem
    está a escolher; ("cego", i) a minha linha num draft em que todos escolhem ao mesmo tempo (não há números)."""
    m = leitura.get("moldura")
    if not m:
        return None
    lado, i = m
    if lado == "deles":
        return ("deles", i)
    c = leitura.get("caixas") or [None] * 3
    tn = leitura.get("trancados_nos") or [False] * 3
    outras = [c[k] for k in range(3) if k != i and not tn[k] and c[k] is not None]
    if leitura.get("tapados") and c[i] is None:
        # a minha caixa está por baixo do cartão: as outras duas brancas só acontece nos bans
        return ("ban", i) if len(outras) == 2 and all(outras) else None
    if c[i] and not outras and any(c[k] is None and not tn[k] for k in range(3) if k != i):
        # só se vê a minha caixa: as dos colegas estão por baixo do cartão, e não vê-las não quer dizer que já escolheram. A
        # 27/12, nos bans, o Trunfo passava para "a tua vez" e voltava, e de cada vez apagava e reescrevia o texto todo
        cab = (leitura.get("cabecalho") or "").upper().replace(" ", "")
        if "PICK" in cab or leitura.get("bans_revelados") or leitura.get("bans_ja_vistos") or any(tn) or \
                any(leitura.get("trancados_deles") or []):
            return ("nos", i)
        return ("ban", i) if "BAN" in cab else None
    if c[i]:
        return ("ban", i) if outras and all(outras) else ("nos", i)
    if tn[i] and leitura.get("numeros_vistos"):
        return ("nos", i)                      # acabou de confirmar: o visto tapa a caixa branca
    return ("cego", i) if not leitura.get("numeros_vistos") else None


def _pontos_numeros(leitura):
    p, n = 0.0, 0
    for lado, k in ((0, "numeros"), (1, "numeros_deles")):
        for i, x in enumerate(leitura.get(k) or []):
            d, c = x if isinstance(x, (tuple, list)) else (x, 0.5)
            if not d:
                continue
            a, b = d == slots(True)[lado][i], d == slots(False)[lado][i]
            if a != b:
                p += (1 if a else -1) * (0.5 + c)
                n += 1
    return p, n


def _pontos_vistos(tn, td):
    n, d = sum(map(bool, tn)), sum(map(bool, td))
    if (n, d) in ((1, 0), (1, 2), (3, 2)):
        return 1.0
    if (n, d) in ((0, 1), (2, 1), (2, 3)):
        return -1.0
    return 0.0


def atualizar(s, leitura):
    """s = sessão do draft. Junta os pontos desta captura e escreve na leitura: somos_primeiros, slots_nos, vez
    ({"lado", "linha", "slot"} ou None), os vistos corrigidos e a minha linha quando a moldura a mostra."""
    o = s.setdefault("_ordem", {"p": 0.0, "feitos": 0})
    tn = list(leitura.get("trancados_nos") or [False] * 3)
    td = list(leitura.get("trancados_deles") or [False] * 3)
    pn, quantos = _pontos_numeros(leitura)
    if quantos >= 2:
        o["numeros"] = True
    leitura["numeros_vistos"] = bool(o.get("numeros"))
    leitura["somos_primeiros"] = leitura["vez"] = None
    o["rev"] = o.get("rev", 0) + 1 if leitura.get("bans_revelados") else o.get("rev", 0) if o.get("rev", 0) >= 2 else 0
    leitura["bans_ja_vistos"] = o["rev"] >= 2          # os bans revelaram-se: já se está nos picks
    t = tipo_moldura(leitura)
    leitura["moldura_tipo"] = t
    if t and t[0] in ("ban", "cego"):
        leitura["minha_linha"] = o["eu"] = t[1]
    if t and t[0] in ("nos", "deles"):
        o["numeros"] = leitura["numeros_vistos"] = True         # só há moldura em quem escolhe no um de cada vez
    if not o.get("numeros"):
        return
    # --- pontos desta captura
    p = pn
    if t and t[0] in ("nos", "deles"):
        lado, i = t
        ja = (tn if lado == "nos" else td)[i]
        feitos = sum(map(bool, tn)) + sum(map(bool, td)) - (1 if ja else 0)
        for prim, sinal in ((True, 1), (False, -1)):
            if slots(prim)[0 if lado == "nos" else 1][i] == feitos + 1:
                p += 2.0 * sinal
    p += _pontos_vistos(tn, td)
    o["p"] = max(-TECTO, min(TECTO, 0.75 * o["p"] + p)) if p else o["p"]
    if abs(o["p"]) < MIN_ORDEM:
        leitura.pop("slots_nos", None)
        leitura["somos_primeiros"] = None
        return
    prim = o["p"] > 0
    nos, deles = slots(prim)
    leitura["somos_primeiros"], leitura["slots_nos"] = prim, nos
    # --- picks feitos: um pick confirmado não volta atrás. A moldura no lugar do pick 4 quer dizer que há 3 feitos
    # (mesmo que uma bolha tape um visto); sem moldura, um visto conta à 2.ª vez seguida ou se for o que se segue
    if t and t[0] in ("nos", "deles"):
        slot = (nos if t[0] == "nos" else deles)[t[1]]
        certo = slot if (tn if t[0] == "nos" else td)[t[1]] else slot - 1
        # recua só se a moldura o mostrar 2 vezes seguidas (um visto lido onde não havia)
        o["atras"] = o.get("atras", 0) + 1 if certo < o["feitos"] else 0
        if certo >= o["feitos"] or o["atras"] >= 2:
            o["feitos"] = certo
        leitura["vez"] = {"lado": t[0], "linha": t[1], "slot": slot} if certo < slot else None
        o["lidos"] = None
    else:
        vistos = {nos[i] for i in range(3) if tn[i]} | {deles[i] for i in range(3) if td[i]}
        n = 0
        while n + 1 in vistos:
            n += 1
        if n > o["feitos"] and (n == o["feitos"] + 1 or o.get("lidos") == n):
            o["feitos"] = n
        o["lidos"] = n
        leitura["vez"] = None
    if t and t[0] == "ban" and not leitura.get("bans_revelados"):
        # nos bans ainda ninguém escolheu
        o["feitos"], tn, td = 0, [False] * 3, [False] * 3
    k, so = o["feitos"], bool(t and t[0] in ("nos", "deles"))      # com moldura vale só o que ela diz
    leitura["trancados_nos"] = [x <= k or (tn[i] and not so) for i, x in enumerate(nos)]
    leitura["trancados_deles"] = [x <= k or (td[i] and not so) for i, x in enumerate(deles)]


def fase(leitura, eu):
    """'ban', 'minha_vez', 'pick' ou None (não se sabe) pela moldura desta captura."""
    t = leitura.get("moldura_tipo")
    if not t or t[0] == "cego":
        return None
    if t[0] == "ban":
        return "ban"
    if t[0] == "nos" and leitura.get("vez") and eu is not None and t[1] == eu:
        return "minha_vez"
    if t[0] == "nos" and eu is None:
        return None
    return "pick"
