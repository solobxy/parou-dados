"""Regras de draft dos profissionais: dizem PORQUÊ e desempatam picks quase iguais.

Vêm de dois vídeos que o Dinis pediu para o Trunfo aprender (bobby, "The Best Draft Guide EVER"; GbabGaming, "How to
Draft SO Good it feels ILLEGAL"). As classes são as deles, que não são as da Supercell: "salta" é quem chega depressa a
quem está longe (space maker), "anti" é o anti-tanque.

O modelo já aprendeu a maior parte sozinho com os jogos, por isso as regras nunca somam percentagem: só escolhem entre
picks que o modelo dá como quase iguais (MARGEM em motor.py, medida em jogos que o modelo não viu). Medido a 29/12 em 5,8
milhões de jogos: salta + anti-tanque ganha ~53 % nos modos agressivos; dois atiradores nesses modos ganham 40 %;
artilharia sem ninguém deles que salte, 52 a 58 %; tanque sem anti-tanque deles, 54 %.
"""
import numpy as np

B = 128
BASE_ID = 16000000
AGRESSIVOS = ("gemGrab", "brawlBall", "heist", "hotZone")
ANTI = {0, 5, 8, 12, 30, 35, 38, 39, 41, 50, 59, 63, 67, 83, 84, 92}
SALTA = {2, 11, 18, 25, 26, 43, 49, 54, 60, 73, 75, 78, 81, 85, 86, 90, 94, 95, 97, 100}
ARTILHARIA = {6, 9, 22, 37, 48, 77, 87, 98}      # sem o Willow (também é anti-tanque) nem a Berry (vive de zonas)
ATIRADOR = {3, 15, 29, 36, 42, 46, 57, 58, 61, 65, 66, 68, 79, 99}
TANQUE = {10, 20, 24, 34, 51, 52, 62, 69, 80, 96, 104, 106}
CONTROLO = {7, 14, 16, 19, 21, 23, 40, 45, 47, 74, 89}
SUPORTE = {13, 32, 44, 64, 71, 76, 82, 93, 101, 108}
GRUPOS = {"anti": ANTI, "salta": SALTA, "arti": ARTILHARIA, "atira": ATIRADOR, "tanque": TANQUE, "controlo": CONTROLO,
          "suporte": SUPORTE}
E_ = {k: np.isin(np.arange(B), list(v)) for k, v in GRUPOS.items()}


def _tem(lista, grupo):
    return sum(1 for x in lista if x in GRUPOS[grupo])


def regras(b, O, E, modo, cego=False, eles_depois=0):
    """[(pontos, código)] das regras que se aplicam a b (índices 0-127). O: os nossos já escolhidos; E: os deles."""
    r = []
    agr = modo in AGRESSIVOS
    eu = {k for k, v in GRUPOS.items() if b in v}
    todos_deles = len(E) == 3
    if "arti" in eu:
        if todos_deles and not _tem(E, "salta"):
            r.append((2, "arti_livre"))
        elif not cego and eles_depois and modo:
            r.append((-1, "arti_cedo"))
        if _tem(O, "arti"):
            r.append((-1, "duas_arti"))
    if agr:
        if "anti" in eu and not _tem(O, "anti"):
            r.append((2 if O else 1, "falta_anti" if O else "abre_anti"))
        elif len(O) == 2 and "anti" not in eu and not _tem(O, "anti"):
            r.append((-1, "sem_anti"))
        if "salta" in eu and _tem(O, "anti"):
            r.append((1, "salta_e_anti"))
        if "atira" in eu and _tem(O, "atira"):
            r.append((-2, "dois_atiradores"))
        if "controlo" in eu and not O and not E:
            r.append((-1, "controlo_abre"))
    if "tanque" in eu and len(E) >= 2 and not _tem(E, "anti"):
        r.append((2 if todos_deles else 1, "tanque_livre"))
    if len(O) == 2 and any(_tem(O, k) == 2 for k in eu):
        r.append((-1, "tres_iguais"))
    return r


def nota(b, O, E, modo, cego=False, eles_depois=0):
    return sum(p for p, _ in regras(b, O, E, modo, cego, eles_depois))


def nota_equipa(t, E, modo, cego=False):
    """A mesma ideia para um trio inteiro (ou um par, com o que já lá está)."""
    p = 0
    if modo in AGRESSIVOS:
        a, s = _tem(t, "anti"), _tem(t, "salta")
        p += (2 if a else -1) + (1 if a and s else 0) - (2 if _tem(t, "atira") >= 2 else 0)
    if _tem(t, "arti") >= 2:
        p -= 1
    if len(t) == 3 and any(_tem(t, k) == 3 for k in GRUPOS):
        p -= 1
    if E and len(E) >= 2 and _tem(t, "tanque") and not _tem(E, "anti"):
        p += 1
    return p


def nota_ban(b, primeiros):
    """Com o 1.º pick, tira-se quem responde bem no fim (artilharia, quem salta); sem ele, os melhores a abrir."""
    if primeiros is None:
        return 0
    return int(b in ARTILHARIA or b in SALTA) if primeiros else int(b in ANTI)


# (curto, para a carta pequena, até 2 linhas; frase, para o cartão grande)
TEXTO = {
    "arti_livre": ("Ninguém lhe chega", "Eles não têm quem lhe salte."),
    "falta_anti": ("Falta-vos anti-tanque", "A equipa não tem anti-tanque."),
    "abre_anti": ("Anti-tanque para abrir", "Anti-tanque: bom para abrir."),
    "salta_e_anti": ("Salta com apoio", "O vosso anti-tanque protege-o."),
    "tanque_livre": ("Eles sem anti-tanque", "Eles não têm anti-tanque."),
}
AVISO = {
    "arti_cedo": "Cuidado: ainda lhe podem saltar em cima.",
    "dois_atiradores": "Cuidado: ficam com dois atiradores.",
    "sem_anti": "Cuidado: ficam sem anti-tanque.",
    "duas_arti": "Cuidado: ficam com duas artilharias.",
}
ORDEM = ("arti_livre", "tanque_livre", "falta_anti", "salta_e_anti", "abre_anti")


def motivo(b, O, E, modo, contra=(), com=(), cego=False, eles_depois=0, mapa=0.0):
    """{"curto", "frase", "aviso"}: porque se sugere b. Primeiro a regra; sem regra, o que o modelo mais lhe conta.
    contra e com: [(índice, pontos)] dos inimigos e colegas já à vista. mapa: pontos acima de 50 % neste mapa."""
    c = {k for _, k in regras(b, O, E, modo, cego, eles_depois)}
    n = lambda i: "{b%d}" % (BASE_ID + int(i))      # a app troca pelo nome
    k = next((x for x in ORDEM if x in c), None)
    if k:
        curto, frase = TEXTO[k]
    else:
        melhor = max(contra, key=lambda x: x[1], default=(None, 0))
        par = max(com, key=lambda x: x[1], default=(None, 0))
        if melhor[1] >= 1.5 and melhor[1] >= par[1]:
            curto, frase = f"Bate {n(melhor[0])}", f"Ganha mais vezes ao {n(melhor[0])} deles."
        elif par[1] >= 1.5:
            curto, frase = f"Bem com {n(par[0])}", f"Faz boa equipa com {n(par[0])}."
        elif mapa >= 2:
            curto, frase = "Forte no mapa", "É dos que mais ganham neste mapa."
        else:
            return {"aviso": next((AVISO[x] for x in AVISO if x in c), None)}
    return {"curto": curto, "frase": frase, "aviso": next((AVISO[x] for x in AVISO if x in c), None)}
