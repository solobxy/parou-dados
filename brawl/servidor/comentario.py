"""Comentários ao vivo durante o draft, para ler enquanto esperas pela tua vez.

Regras:
- Só se comenta o que está confirmado (visto verde): nada muda por causa de um hover.
- Cada comentário diz uma coisa concreta e vem dos dados de Ranked do Trunfo: força no mapa, confrontos e
  pares medidos (grau B). As dicas pela classe do brawler são convenção dos jogadores (grau C) e só entram
  quando os dados não dizem nada de especial.
- Os nomes vão como {b<id>} (como no plano) e a app troca-os pelo nome do brawler.
"""
import time

from motor import MIN_N, logit

CLASSE_PL = {"Tank": "tanques", "Assassin": "assassinos", "Marksman": "atiradores", "Controller": "controladores",
             "Support": "suportes", "Damage Dealer": "brawlers de dano", "Artillery": "lançadores"}
CLASSE_SG = {"Tank": "um tanque", "Assassin": "um assassino", "Marksman": "um atirador", "Controller": "um controlador",
             "Support": "um suporte", "Damage Dealer": "dano", "Artillery": "um lançador"}

# o que um brawler desta classe do outro lado pede à vossa equipa (convenção dos jogadores, grau C)
CONTRA_CLASSE = {
    "Tank": "Tanque deles: guardem munição para quando ele entrar e não lhe deem paredes para se esconder.",
    "Assassin": "Assassino deles: ninguém fica sozinho e quem tiver controlo guarda-o para quando ele saltar.",
    "Marksman": "Atirador deles: aproximem-se pelos arbustos e paredes, nunca pelo meio aberto.",
    "Artillery": "Lançador deles: alguém tem de lhe chegar por trás das paredes, senão domina a zona.",
    "Controller": "Controlador deles: vai cortar caminhos no meio. Não entrem em fila pela mesma entrada.",
    "Support": "Suporte deles: matem primeiro quem ele cura, ou ele aguenta a equipa toda.",
    "Damage Dealer": "Dano deles: ganha trocas de munição. Não troquem tiros com a munição em baixo.",
}

LIMIAR = 0.12      # ~3 pontos percentuais em log-odds: abaixo disto não vale a pena dizer


def B(b):
    return "{b%d}" % int(b)


def pct(p):
    return f"{round(p * 100)}%"


def pts(x):
    return f"{round(abs(x) * 25)}"     # 1 de log-odds ~ 25 pontos percentuais perto de 50 %


def lista(bs):
    bs = [B(b) for b in bs]
    if len(bs) <= 1:
        return "".join(bs)
    return ", ".join(bs[:-1]) + " ou " + bs[-1]


class Comentador:
    def __init__(self, motor, mapa_id, modo, classes):
        self.m = motor
        self.niveis = motor._niveis(mapa_id, modo)
        self.mapa_id, self.modo = mapa_id, modo
        self.classes = classes or {}
        self._f = {}

    # --- números ------------------------------------------------------------------------------------------
    def forca(self, b):
        return self.m.forca(self.niveis, b)

    def f(self, b):
        if b not in self._f:
            self._f[b] = logit(self.forca(b)[0])
        return self._f[b]

    def contra(self, a, b):
        """O que o confronto a contra b acrescenta (log-odds); 0 sem dados suficientes."""
        d, n = self.m.residuo(self.niveis, "contra", a, b)
        return d if n >= MIN_N else 0.0

    def par(self, a, b):
        d, n = self.m.residuo(self.niveis, "com", a, b)
        return d if n >= MIN_N else 0.0

    def pick_rate(self, b):
        """Em que parte dos jogos deste mapa ele aparece numa equipa, quando está livre."""
        return self.m.frequencia(self.niveis, b)

    def todos(self):
        return self.niveis.todos

    def previsao(self, nossos, deles):
        """Probabilidade de vitória do draft até agora (mesma conta do plano de jogo; quem falta conta como a
        média do que se joga neste mapa)."""
        if not nossos or not deles:
            return None
        return self.m.previsao(self.niveis, nossos, deles)

    def fortes_no_mapa(self, usados=(), n=3, min_pick=0.01):
        r = []
        for b in self.todos():
            if b in usados:
                continue
            p, nb = self.forca(b)
            if nb >= 300 and self.pick_rate(b) >= min_pick:
                r.append((p, b))
        r.sort(reverse=True)
        return [b for _, b in r[:n]]

    def respostas(self, e, usados, n=2):
        """Os melhores contra e que ainda estão livres: o confronto medido e a força no mapa."""
        r = []
        for c in self.todos():
            if c in usados:
                continue
            d = self.contra(c, e)
            p, nb = self.forca(c)
            if d >= 0.08 and p >= 0.48 and nb >= 80:
                r.append((d + self.f(c), c))
        r.sort(reverse=True)
        return [c for _, c in r[:n]]

    def provaveis(self, equipa, outra, bans, slot, primeiros, n=3):
        """O que a equipa 'equipa' deve escolher a seguir: as melhores opções para ela, a contar com o que
        os jogadores realmente escolhem neste mapa."""
        rec = self.m.recomendar({"mapa_id": self.mapa_id, "modo": self.modo, "nossos": list(equipa),
                                 "deles": list(outra), "bans": list(bans), "somos_primeiros": primeiros,
                                 "meu_slot": slot}, 8)
        r = sorted(rec, key=lambda x: -(x["prob"] + 0.6 * self.pick_rate(x["brawler"])))
        return [x["brawler"] for x in r[:n]]

    # --- frases -------------------------------------------------------------------------------------------
    def mapa_inicio(self, nome_mapa=None):
        top = self.fortes_no_mapa(n=4)
        if len(top) < 3:
            return None
        cls = [self.classes.get(b) for b in top]
        conta = {}
        for c in cls:
            if c:
                conta[c] = conta.get(c, 0) + 1
        onde = "Neste mapa" if not nome_mapa else f"Em {nome_mapa}"
        frase = f"{onde} os que mais ganham são {', '.join(B(b) for b in top[:2])} e {B(top[2])}"
        dom = sorted(conta.items(), key=lambda x: -x[1])
        if dom and dom[0][1] >= 2 and dom[0][0] in CLASSE_PL:
            frase += f": mapa de {CLASSE_PL[dom[0][0]]}"
        return {"txt": frase + ".", "tipo": "info", "b": top[0]}

    def ordem(self, primeiros, meu_slot):
        if primeiros:
            t = "Vocês abrem o draft (1.º, 4.º e 5.º picks)."
        else:
            t = "Eles abrem o draft. Vocês respondem no 2.º e 3.º e fecham no 6.º."
        if meu_slot == 1:
            t += " Tens o 1.º pick: escolhe alguém forte aqui e difícil de counterar."
        elif meu_slot == 6:
            t += " Tens o último pick: vais escolher já a ver os 3 deles, a melhor vez para um counter."
        elif meu_slot:
            t += f" Tu és o {meu_slot}.º."
        return {"txt": t, "tipo": "info"}

    def bans(self, bans_deles, usados, eles_abrem, simultaneo=False, abrir=None, faltam=0):
        """abrir: (brawler, nome, sou_eu) a sugestão do Trunfo para quem abre o nosso draft. A 23/12 este comentário
        dizia "El Primo: podem abrir com ele" (o que mais ganha no mapa) enquanto o cartão do amigo que abria lhe
        dizia Bibi: agora é sempre a mesma sugestão nos dois lados."""
        bd = [b for b in bans_deles if b]
        livres = self.fortes_no_mapa(usados, n=1, min_pick=0.02)
        partes = []
        if bd:
            partes.append(f"Bans deles: {', '.join(B(b) for b in bd)}.")
        if faltam:
            # com um ban por ler não se diz que alguém ficou livre: a 25/12 disse-o do Mr. P, que estava banido
            partes.append("Falta-me ler um dos bans." if faltam == 1 else f"Faltam-me ler {faltam} dos bans.")
            livres = []
        if abrir and not simultaneo and not eles_abrem:
            b, nome, eu = abrir
            partes.append(f"Abres tu: {B(b)} é a melhor abertura para ti." if eu
                          else f"{nome} abre: o Trunfo sugere-lhe {B(b)}." if nome
                          else f"Boa abertura para vocês: {B(b)}.")
            livres = [b]
        elif livres:
            x = livres[0]
            p = self.forca(x)[0]
            quem = " Devem abrir com ele." if eles_abrem and not simultaneo else ""
            partes.append(f"{B(x)} ficou livre: é o mais forte que sobra ({pct(p)} aqui).{quem}")
        if not partes:
            return None
        return {"txt": " ".join(partes), "tipo": "info", "b": livres[0] if livres else (bd[0] if bd else None)}

    def avaliar_escolha(self, b, estado):
        """O pick b visto pela mesma conta das sugestões (mapa, picks dos dois lados, o que ainda falta e, se for o teu, os
        brawlers que tens): (1.ª sugestão nesse momento, quantos pontos ela tinha a mais, lugar de b nas 3 primeiras ou
        None). Até 24/12 comparava-se só a força no mapa, e o "havia melhor" desdizia o que o Trunfo tinha sugerido."""
        r = self.m.recomendar(estado, 5)
        if not r:
            return None, 0.0, None
        ids = [x["brawler"] for x in r]
        if b in ids:
            d = r[0]["prob"] - r[ids.index(b)]["prob"]
            return ids[0], max(0.0, d), ids.index(b) if ids.index(b) < 3 else None
        x = self.m.recomendar({**estado, "meus": [b]}, 1)
        if not x or x[0]["brawler"] != b:
            return None, 0.0, None
        return ids[0], max(0.0, r[0]["prob"] - x[0]["prob"]), None

    def havia_melhor(self, b, estado):
        """A 1.ª sugestão, se b estava claramente abaixo dela (3+ pontos neste draft); senão None."""
        mb, d, _ = self.avaliar_escolha(b, estado)
        if mb is None or mb == b or d < 0.03:
            return None
        # o mesmo "havia melhor" só se diz uma vez por draft (antes repetia-se a cada pick: Hank, Hank, Hank)
        ditos = getattr(self, "ditos", None)
        if ditos is not None:
            if mb in ditos:
                return None
            ditos.add(mb)
        return mb

    def pick_deles(self, e, slot, nossos, deles_antes, usados, faltam_nossos, previstos, estado=None):
        p, n = self.forca(e)
        if slot == 1:
            t = f"Abriram com {B(e)}"
        else:
            t = f"Eles: {B(e)}"
        if n >= 80:
            t += f" ({pct(p)} aqui{', forte' if p >= 0.53 else ', fraco aqui' if p <= 0.47 else ''})"
        t += "."
        if e in (previstos or []):
            t += " Como previsto."
        tipo = "mau" if p >= 0.53 else "info"
        if n >= 80 and estado:
            mb = self.havia_melhor(e, estado)
            if mb is not None:
                t += (f" Começaram mal: o {B(mb)} estava livre." if slot == 1
                      else f" Havia melhor para eles neste draft: {B(mb)}.")
                tipo = "bom" if tipo == "info" else tipo
            elif slot == 1 and self.avaliar_escolha(e, estado)[0] == e:
                t += " Abertura forte: era o melhor que havia."
        ameaca = max(((self.contra(e, a), a) for a in nossos), default=(0, None))
        extra = 0
        if ameaca[1] is not None and ameaca[0] >= LIMIAR:
            t += f" Ganha ao vosso {B(ameaca[1])} (+{pts(ameaca[0])} pts)."
            tipo, extra = "mau", extra + 1
        fraco = min(((self.contra(e, a), a) for a in nossos), default=(0, None))
        if fraco[1] is not None and fraco[0] <= -LIMIAR:
            t += f" O vosso {B(fraco[1])} ganha-lhe."
            extra += 1
        if faltam_nossos > 0:
            resp = self.respostas(e, usados)
            if resp:
                t += f" Resposta: {lista(resp)}."
                extra += 1
            elif n >= 300:
                t += " Pick segura: nenhum brawler livre lhe ganha claramente nos dados."
                extra += 1
        if extra == 0 and self.classes.get(e) in CONTRA_CLASSE:
            t += " " + CONTRA_CLASSE[self.classes[e]]
        return {"txt": t, "tipo": tipo, "b": e}

    def pick_nosso(self, a, slot, eu, nossos_antes, deles, usados, proximo_nosso, primeiros, bans, meu_slot=None,
                   nome=None, recs=None, deles_depois=0, estado=None):
        p, n = self.forca(a)
        t = (f"Escolheste {B(a)}" if eu else f"{nome} escolheu {B(a)}" if nome else f"O teu colega escolheu {B(a)}")
        if n >= 80:
            t += f" ({pct(p)} aqui)"
        t += "."
        tipo = "bom" if p >= 0.53 else "info"
        if nome and recs:
            # amigo com o Trunfo: seguiu ou não o que o Trunfo dele lhe sugeriu
            if a == recs[0]:
                t += " Era a 1.ª sugestão do Trunfo dele."
            elif a in recs:
                t += " Estava nas sugestões do Trunfo dele."
            else:
                t += f" O Trunfo dele sugeria {lista(recs[:2])}."
        elif eu and (estado or recs):
            # o teu pick contra o que o Trunfo te sugeria, pela mesma conta: nunca se desdiz
            mb, d, lugar = self.avaliar_escolha(a, estado) if estado else (None, 0.0, None)
            if recs and a in recs[:3]:
                mb, lugar = recs[0], recs.index(a)
            if lugar is not None:
                t += " Era a 1.ª sugestão." if lugar == 0 else " Estava nas sugestões."
            elif mb is not None and d >= 0.02:
                t += f" O Trunfo preferia {B(mb)} neste draft."
            elif mb is not None:
                t += f" Quase tão bom como a 1.ª sugestão ({B(mb)})."
        elif n >= 80 and estado:
            mb = self.havia_melhor(a, estado)
            if mb is not None:
                t += f" Havia melhor neste draft: {B(mb)}."
        if deles:
            vs = sorted(((self.contra(a, e), e) for e in deles), reverse=True)
            if vs[0][0] >= LIMIAR:
                t += f" Bom contra o {B(vs[0][1])} deles (+{pts(vs[0][0])} pts)."
                tipo = "bom"
            elif vs[-1][0] <= -LIMIAR:
                t += f" Cuidado: o {B(vs[-1][1])} deles ganha-lhe."
                tipo = "mau"
        if deles_depois and n >= 80 and tipo != "mau":
            # escolhido cedo e com counters livres: eles ainda escolhem e podem responder (o motor já desconta este
            # risco nas sugestões; o comentário dizia só "56 % aqui" a verde e parecia que o Trunfo o recomendava.
            # Visto a 3/12: El Primo no pick 2 em Center Stage, e a seguir eles foram ao Griff e à Gale)
            # só conta quem aparece mesmo neste mapa (a 23/12 avisava da Lumi, que se joga em 1 % dos jogos), e diz-se
            # logo com que responder
            maus = sorted((self.contra(a, e) * self.pick_rate(e), e) for e in self.todos()
                          if e not in usados and self.pick_rate(e) >= 0.03 and self.contra(a, e) <= -0.09)
            if maus:
                e = maus[0][1]
                resp = self.respostas(e, set(usados) | {e}, 1)
                t += f" O perigo é {B(e)}" + (f": se vier, respondam com {B(resp[0])}." if resp and proximo_nosso else ".")
                tipo = "info"
        pares = sorted(((self.par(a, x), x) for x in nossos_antes), reverse=True)
        if pares and pares[0][0] >= 0.05:
            t += f" Bom par com {B(pares[0][1])}."
        return {"txt": t, "tipo": tipo, "b": a}

    def vez_colega(self, slot, nome, recs, nossos, deles, bans, primeiros):
        """Um colega da tua equipa está a escolher agora: com o Trunfo, o que o Trunfo dele lhe sugere; sem, o que
        mais lhe convém (as mesmas contas que fazem as tuas sugestões)."""
        if nome and recs:
            return {"txt": f"Agora {nome} ({slot}.º pick). O Trunfo dele sugere {lista(recs[:2])}.", "tipo": "prev",
                    "b": recs[0]}
        rec = self.m.recomendar({"mapa_id": self.mapa_id, "modo": self.modo, "nossos": list(nossos),
                                 "deles": list(deles), "bans": list(bans), "somos_primeiros": primeiros,
                                 "meu_slot": slot}, 3)
        bs = [x["brawler"] for x in rec]
        if not bs:
            return None
        c0 = self.classes.get(bs[0])
        mesma = [b for b in bs if self.classes.get(b) == c0]
        if c0 in CLASSE_SG and len(mesma) >= 2:
            return {"txt": f"Agora o teu colega ({slot}.º pick). Encaixa-lhe {CLASSE_SG[c0]}: {lista(mesma[:2])}.",
                    "tipo": "prev", "b": bs[0]}
        return {"txt": f"Agora o teu colega ({slot}.º pick). O melhor para ele: {lista(bs[:2])}.", "tipo": "prev", "b": bs[0]}

    def composicao_deles(self, deles):
        """Quando a equipa deles já mostra o estilo (2 do mesmo tipo): o que isso pede (convenção, grau C)."""
        cls = [self.classes.get(b) for b in deles]
        longe = sum(1 for c in cls if c in ("Marksman", "Artillery"))
        perto = sum(1 for c in cls if c in ("Tank", "Assassin"))
        if longe >= 2:
            return {"txt": "Eles vão jogar de longe (2 atiradores ou lançadores): aproximem-se por arbustos e paredes, "
                           "e um tanque sozinho sofre.", "tipo": "info"}
        if perto >= 2:
            return {"txt": "Eles vão jogar de perto (tanques ou assassinos): mantenham distância, guardem o controlo "
                           "para quando entrarem e não se separem.", "tipo": "info"}
        return None

    def previsao_pick(self, slot, previstos):
        if not previstos:
            return None
        return {"txt": f"Agora eles ({slot}.º pick). Espera ver {lista(previstos)}.", "tipo": "prev", "b": previstos[0]}


def extra(s, k, c):
    """Junta um comentário feito fora daqui (uma vez por draft). Devolve os comentários a mostrar."""
    lista_c = s.setdefault("_coment", [])
    feitos = s.setdefault("_coment_k", set())
    if c and k not in feitos:
        feitos.add(k)
        c["k"] = k
        lista_c.append(c)
    return lista_c[-8:]


def atualizar(s, motor, mapa_id, modo, classes, leitura, eu, nome_mapa=None, simultaneo=False, slots=None, amigos=None,
              amigos_vez=None, abrir=None):
    """Junta aos comentários da sessão o que aconteceu desde a última leitura. Devolve (comentarios, %draft).
    simultaneo (Diamante): todos escolhem ao mesmo tempo e os picks deles só aparecem no fim. Sem ordem de picks
    nem comentário a cada pick (antes chegavam todos de uma vez no último segundo): só o mapa e os bans."""
    lista_c = s.setdefault("_coment", [])
    feitos = s.setdefault("_coment_k", set())

    def junta(k, c):
        """c pode ser uma função: só se calcula a frase se ainda não foi dita (antes calculava-se tudo em
        cada leitura, 2-3 por segundo, e deitava-se fora)."""
        if k in feitos:
            return
        if callable(c):
            c = c()
        if c:
            feitos.add(k)
            c["k"] = k
            q = s.pop("_refaz", None) if k.startswith("p") and k[1:].isdigit() else None
            lista_c.insert(len(lista_c) if q is None else q, c)

    def dizer_bans(usados, eles_abrem, **mais):
        """A frase dos bans, quando já se sabem os 6. Ao fim de 3 s com algum por ler diz-se o que se sabe; se depois
        aparecer outro ban, a frase muda no mesmo sítio."""
        faltam = leitura.get("bans_duvida") or 0
        t = s.setdefault("_bans_rev_t", time.time())
        if faltam and "bans" not in feitos and time.time() - t < 3:
            return
        sei = (tuple(leitura.get("bans_nossos") or []) + tuple(leitura.get("bans_deles") or []), faltam)
        if "bans" in feitos and s.get("_bans_dito") == sei:
            return
        sitio = next((q for q, c in enumerate(lista_c) if c["k"] == "bans"), None)
        c = cm.bans([b for b in leitura.get("bans_deles") or [] if b], usados, eles_abrem, faltam=faltam, **mais)
        s["_bans_dito"] = sei
        if not c:
            return
        c["k"] = "bans"
        feitos.add("bans")
        if sitio is None:
            lista_c.append(c)
        else:
            lista_c[sitio] = c

    try:
        cm = Comentador(motor, mapa_id, modo, classes)
        cm.ditos = s.setdefault("_melhor_dito", set())
    except Exception:
        return lista_c[-8:], None
    if "mapa" not in feitos and (mapa_id is not None or modo):
        junta("mapa", lambda: cm.mapa_inicio(nome_mapa))
    if simultaneo:
        bans_n = [b for b in (leitura.get("bans_nossos") or []) if b]
        bans_d = [b for b in (leitura.get("bans_deles") or []) if b]
        if leitura.get("bans_revelados") and len(bans_n) + len(bans_d) >= 4:
            dizer_bans(set(bans_n + bans_d), False, simultaneo=True)
        return lista_c[-8:], None
    primeiros = leitura.get("somos_primeiros")
    if primeiros is None:
        return lista_c[-8:], None
    # número do pick de cada linha nossa (lido no ecrã: a ordem pode ter sido trocada); os quadrados deles pela ordem
    sn = list(slots) if slots else ([1, 4, 5] if primeiros else [2, 3, 6])
    sd = [x for x in range(1, 7) if x not in sn]
    meu_slot = sn[eu] if eu is not None else None
    amigos = amigos or {}
    recs_vez = s.setdefault("_recs_vez", {})        # o que o Trunfo de cada amigo lhe sugeria na vez dele
    for ln, (_, recs) in (amigos_vez or {}).items():
        recs_vez[ln] = list(recs)
    if meu_slot or leitura.get("bans_revelados"):      # espera por saber qual é o teu pick (até aos bans)
        junta("ordem", lambda: cm.ordem(primeiros, meu_slot))
    pk = s.get("_picks") or {}
    tn = leitura.get("trancados_nos") or [False] * 3
    td = leitura.get("trancados_deles") or [False] * 3
    bans_n = [b for b in (leitura.get("bans_nossos") or []) if b]
    bans_d = [b for b in (leitura.get("bans_deles") or []) if b]
    bans = bans_n + bans_d
    # picks confirmados por n.º de pick (visto verde) e, quando já se sabe, o brawler
    trancado = s.setdefault("_tranc_slot", set())       # um visto tapado num frame não desfaz nada
    conf = s.setdefault("_conf", {})
    agora = time.time()

    def certo(lado, i, b):
        """O brawler foi lido já com o visto posto; se ao fim de 1 s não se leu (bolha por cima), vale o último."""
        t = s.setdefault("_visto_t", {}).setdefault((lado, i), agora)
        lid = leitura.get(lado) or []
        return i >= len(lid) or lid[i].get("brawler") == b or agora - t > 1.0

    for i in range(3):
        if tn[i]:
            trancado.add(sn[i])
            b = (pk.get("nossos") or [None] * 3)[i]
            if b and certo("nossos", i, b):
                if conf.get(sn[i], (0, 0, b))[2] != b:
                    # a frase já dita era sobre outro brawler: refaz-se no mesmo sítio
                    feitos.discard(f"p{sn[i]}")
                    s["_refaz"] = next((q for q, c in enumerate(lista_c) if c["k"] == f"p{sn[i]}"), None)
                    if s["_refaz"] is not None:
                        lista_c.pop(s["_refaz"])
                conf[sn[i]] = ("n", i, b)
        if td[i]:
            trancado.add(sd[i])
            b = (pk.get("deles") or [None] * 3)[i]
            if b:
                conf[sd[i]] = ("d", i, b)
    if leitura.get("bans_revelados") and len(bans) >= 4:
        usados0 = set(bans) | {v[2] for v in conf.values()}
        # (depois de escolherem, a frase já não muda por causa dos picks: só se aparecer outro ban)
        novo = s.get("_bans_dito") != (tuple(leitura.get("bans_nossos") or []) + tuple(leitura.get("bans_deles") or []), leitura.get("bans_duvida") or 0)
        if novo or "bans" not in feitos:
            dizer_bans(usados0, not primeiros, abrir=abrir() if callable(abrir) and primeiros and not trancado else None)
    nossos, deles = [], []
    momento = {"mapa_id": mapa_id, "modo": modo, "bans": list(bans)}
    for slot in range(1, 7):
        if slot not in conf:
            atual = slot not in trancado and all(x in trancado for x in range(1, slot))
            if atual and slot in sn and slot != meu_slot and leitura.get("bans_revelados") and f"vez{slot}" not in feitos:
                ln = sn.index(slot)
                # amigo com o Trunfo: o que o Trunfo dele lhe sugere aparece à parte, ao vivo ("a recomendar ao X")
                if ln not in amigos:
                    usados_v = set(bans) | set(nossos) | set(deles)
                    junta(f"vez{slot}", lambda: cm.vez_colega(slot, None, None, nossos, deles, list(usados_v), primeiros))
            if atual and slot in sd and leitura.get("bans_revelados") and not (slot == 1 and "bans" in feitos):
                if f"prev{slot}" not in feitos:
                    usados = set(bans) | set(nossos) | set(deles)
                    prov = cm.provaveis(deles, nossos, list(usados), slot, not primeiros)
                    s.setdefault("_previstos", {})[slot] = prov
                    junta(f"prev{slot}", cm.previsao_pick(slot, prov))
            if any(x in conf for x in range(slot + 1, 7)):
                continue          # este ainda não foi reconhecido, mas os seguintes sim
            break
        lado, i, b = conf[slot]
        usados = set(bans) | set(nossos) | set(deles) | {b}
        if lado == "d":
            faltam = sum(1 for x in sn if x > slot)
            junta(f"p{slot}", lambda: cm.pick_deles(b, slot, list(nossos), list(deles), usados, faltam,
                                                    (s.get("_previstos") or {}).get(slot),
                                                    estado=dict(momento, nossos=list(deles), deles=list(nossos),
                                                                somos_primeiros=not primeiros, meu_slot=slot)))
            deles.append(b)
            if len(deles) >= 2:
                junta("compdeles", lambda: cm.composicao_deles(list(deles)))
        else:
            prox = next((x for x in sorted(sn) if x > slot), None)
            junta(f"p{slot}", lambda: cm.pick_nosso(b, slot, eu is not None and i == eu, list(nossos), list(deles),
                                                    usados, prox if (prox and prox not in trancado) else None,
                                                    primeiros, bans, meu_slot, nome=amigos.get(i),
                                                    recs=s.get("_pt_dito") if i == eu else recs_vez.get(i),
                                                    deles_depois=sum(1 for x in sd if x > slot),
                                                    estado=(s.get("_pt_estado") if i == eu else None) or
                                                    dict(momento, nossos=list(nossos), deles=list(deles),
                                                         somos_primeiros=bool(primeiros), meu_slot=slot)))
            nossos.append(b)
    prev = cm.previsao(nossos, deles) if len(nossos) + len(deles) >= 3 and nossos and deles else None
    if prev is not None:
        s["_prev_draft"] = prev
    return lista_c[-8:], prev
