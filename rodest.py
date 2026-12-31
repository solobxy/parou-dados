#!/usr/bin/env python3
"""Barraqueiro Oeste, Boa Viagem e Ribatejana: os PDFs de «Horários em PDF» dos três sites da mesma empresa -> GTFS.

  https://barraqueiro-oeste.pt/horarios-em-pdf/   Torres Vedras, Lourinhã, Cadaval, Lisboa (A8)
  https://boa-viagem.pt/horarios-em-pdf/          Alenquer, Arruda dos Vinhos, Sobral de Monte Agraço, Vila Franca de Xira
  https://ribatejana.pt/horarios-em-pdf/          Benavente, Coruche, Salvaterra de Magos, Santarém

Os três desenham a mesma grelha (localidades à esquerda, uma coluna por viagem) mas dizem os dias de maneiras diferentes:
  - Barraqueiro Oeste: «Dias úteis» por cima da tabela, o número da linha e um código («B», «BDB») por coluna, explicado na legenda;
  - Boa Viagem: o código em duas linhas por cima da coluna («A»/«U», «E»/«2356», «FE»/«U»);
  - Ribatejana: «Segunda a Sexta feira» e letras por baixo da coluna («AL»), cada uma com a sua nota.
Lê-se pela posição das palavras (pdftotext -bbox). As paragens e as que ficam entre as da tabela vêm do registo do IMT (stepp.py).
Regra: uma coluna cujo código não se percebe fica de fora e é contada; nunca se inventa um dia ou uma hora.
  python3 rodest.py ler ficheiro.pdf              mostra o que leu
  python3 rodest.py gtfs pasta saida.zip          ensaio local"""
import collections
import datetime
import json
import os
import re
import sys
import tempfile
import time

import stepp
from barraqueiro_oeste import _get
from rodalentejo import em_linhas, melhor_percurso, palavras, segunda_pascoa, sem_acentos, sequencias

DIAS_GTFS = 45
SITES = {"bo": "barraqueiro-oeste.pt", "bv": "boa-viagem.pt", "rb": "ribatejana.pt"}
NOMES = {"bo": "Barraqueiro Oeste", "bv": "Boa Viagem", "rb": "Ribatejana"}
CORES = {"bo": "C8102E", "bv": "00843D", "rb": "1D4F91"}
STEPP = {"bo": [113], "bv": [113], "rb": [1003, 113]}
# As urbanas de Torres Vedras já entram, com as paragens todas, por barraqueiro_oeste.py; a 795 (Praia) é só de verão
FORA = {"794", "795", "796", "797", "798", "799"}
CAIXA = (38.6, 39.6, -9.6, -8.1)

HORA = re.compile(r"^(\d{1,2}):(\d{2})\*?$")
TRACO = {"-", "–", "—", "--", ">", "*", "A8"}  # «A8»: vai pela autoestrada, não pára ali
DIAS_TXT = re.compile(r"dias uteis|segunda a sexta|sabados?|domingos?|feriados?")
UTEIS = frozenset(range(5))


def minutos(t):
    m = HORA.match(t)
    return int(m.group(1)) * 60 + int(m.group(2)) if m else None


def meio(p):
    return (p[1] + p[3]) / 2


# ---------------------------------------------------------------------------
# Dias
# ---------------------------------------------------------------------------
def dias_do_titulo(txt):
    t = sem_acentos(txt)
    d, fer = set(), False
    if re.search(r"dias uteis|segunda a sexta", t):
        d |= UTEIS
    if re.search(r"\bsabados?\b", t):
        d.add(5)
    if re.search(r"\bdomingos?\b", t):
        d.add(6)
    if re.search(r"\bferiados?\b", t):
        fer = True
    return {"dias": d, "feriados": fer, "epoca": "ano", "sem": set()} if d else None


def aplicar(v, txt):
    """Muda os dias da viagem conforme a nota do operador. False se a nota mexer nos dias e não se perceber."""
    t = re.sub(r"\s+", " ", sem_acentos(txt)).strip(" .;")
    dias = {int(x) - 2 for x in re.findall(r"\b([2-6]) ?[ªaº]?s?(?=[ ,.]|$)", re.sub(r"5[ªa] feira da asc\w+|\d+ de \w+", "", t))}
    percebi = False
    if re.search(r"periodo nao escolar|ferias escolares", t):
        v["epoca"], percebi = "ferias", True
    elif re.search(r"periodo escolar", t):
        v["epoca"], percebi = "aulas", True
    elif re.search(r"periodo de verao", t):
        v["epoca"], percebi = "verao", True
    if dias:
        if re.search(r"exc?ep?to", t):
            v["dias"] = set(v["dias"]) - dias
        else:
            v["dias"] = set(v["dias"]) & dias or dias
        percebi = True
    if "ascen" in t:
        v["sem_ascensao"], percebi = True, True
    if re.search(r"nao se efec?tua em agosto|excep?to (?:em |no mes de )?agosto", t):
        v["sem_mes"], percebi = 8, True
    for d, m in re.findall(r"nao se efec?tua (?:no )?dia (\d+) de (\w+)", t):
        v["sem"].add(({"junho": 6, "agosto": 8}.get(m, 0), int(d)))
        percebi = True
    # o que não muda os dias: ligações, itinerário, «vai a … se houver passageiros», quem faz o serviço
    if re.search(r"ligacao|\bvai\b|inicia|termina|via |circula|passageiros|servico realizado|nao faz paragem|estacao cp|directo|direto|passa |transbordo|anual|autoestrada|auto-estrada", t):
        percebi = True
    return percebi


def em_aulas(d, aulas, feriado):
    """O dia está dentro do período escolar? Ao fim de semana e nos feriados vale o dia útil mais perto («Domingos, período escolar»)."""
    for n in (0, 1, -1, 2, -2, 3, -3):
        x = d + datetime.timedelta(days=n)
        if x.weekday() < 5 and not feriado(x):
            return aulas(x)
    return aulas(d)


def circula(v, d, aulas, feriado):
    if feriado(d):
        if not v["feriados"]:
            return False
    elif d.weekday() not in v["dias"]:
        return False
    if (d.month, d.day) in v["sem"] or v.get("sem_mes") == d.month:
        return False
    if v.get("sem_ascensao") and d == segunda_pascoa(d.year) + datetime.timedelta(days=38):
        return False
    if v["epoca"] == "verao":
        return datetime.date(d.year, 7, 1) <= d <= datetime.date(d.year, 9, 13)
    return v["epoca"] == "ano" or em_aulas(d, aulas, feriado) == (v["epoca"] == "aulas")


# nomes curtos do PDF que não se parecem com os do registo do Estado
OUTROS_NOMES = {"Santa Cruz": "Praia de Santa Cruz", "EB23 CAMPELOS": "Campelos", "Esc. Agric. Runa": "Runa", "Casais Vale Martelo": "Casal Vale Martelo",
                "Casal da Barrocas": "Casais Barrocas", "Mar. (Esc.)": "Marinhais (Escola)", "Café Carocho": "Foros de Salvaterra - Café Carocho",
                "Az. Tanoeiros": "Azenha dos Tanoeiros"}


def avisos():
    return json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "rodest_avisos.json"), encoding="utf-8"))["avisos"]


def _e_esta(v, regra):
    """«22:45 Torres Vedras > Penafirme»: a viagem passa na origem a essa hora e no destino depois. Devolve a posição do destino."""
    h, resto = regra.split(" ", 1)
    a, b = (sem_acentos(x).lower().strip() for x in resto.split(">"))
    i = next((i for i, (n, t) in enumerate(v["paragens"]) if t == minutos(h) and a in sem_acentos(n).lower()), None)
    if i is None:
        return None
    return next((j for j in range(len(v["paragens"]) - 1, i, -1) if b in sem_acentos(v["paragens"][j][0]).lower()), None)


def dias_com_avisos(v, site, datas, aulas, feriado, lista, usadas):
    """[(dias, até que paragem)] em que a viagem anda, já com os avisos de datas (Natal, Ano Novo…) da empresa"""
    if "so_datas" in v:
        return [([d for d in datas if d.isoformat() in v["so_datas"]], None)] if any(d.isoformat() in v["so_datas"] for d in datas) else []
    normais, cortados = [], collections.defaultdict(list)
    for d in datas:
        anda, ate = circula(v, d, aulas, feriado), None
        for a in lista:
            if a["site"] != site or d.isoformat() not in a["datas"]:
                continue
            for r in (a["linhas"].get("*"), a["linhas"].get(v["linha"])):
                if not r:
                    continue
                if r.get("como"):
                    anda = r["como"] == "feriado" and circula(v, d, aulas, lambda _: True)
                for x in r.get("junta", []):
                    if _e_esta(v, x) is not None and (v["dias"] & {0, 1, 2, 3, 4}):
                        usadas.add((d, x))
                        anda = True
                for x in r.get("tira", []):
                    if anda and _e_esta(v, x) is not None:
                        usadas.add((d, x))
                        anda = False
                for x in r.get("ate", []):
                    j = _e_esta(v, x)
                    if anda and j is not None:
                        usadas.add((d, x))
                        ate = j
        if anda:
            (normais if ate is None else cortados[ate]).append(d)
    return ([(normais, None)] if normais else []) + [(ds, k) for k, ds in cortados.items()]


def reforcos(viagens, site, lista):
    """As partidas a mais dos avisos que não existem no horário: a viagem mais parecida da mesma linha, com a hora mudada"""
    r = []
    for a in lista:
        if a["site"] != site:
            continue
        for linha, regra in a["linhas"].items():
            for x in regra.get("junta", []):
                minhas = [v for v in viagens if v["linha"] == linha]
                if not minhas or any(_e_esta(v, x) is not None and v["dias"] & {0, 1, 2, 3, 4} for v in minhas):
                    continue
                h, resto = x.split(" ", 1)
                ig = [(abs(v["paragens"][0][1] - minutos(h)), not v["feriados"], n) for n, v in enumerate(minhas)
                      if _e_esta(v, f"{v['paragens'][0][1] // 60:02d}:{v['paragens'][0][1] % 60:02d} {resto}") is not None]
                if ig:
                    v = minhas[min(ig)[2]]
                    dif = minutos(h) - v["paragens"][0][1]
                    r.append({**v, "paragens": [(n, t + dif) for n, t in v["paragens"]], "so_datas": set(a["datas"]), "aviso": x})
    return r


# ---------------------------------------------------------------------------
# Ler a grelha
# ---------------------------------------------------------------------------
def _colunas(linhas):
    """Centros das colunas: as horas e os traços de todas as linhas da tabela, juntos por proximidade"""
    xs = sorted(meio(p) for li in linhas for p in li["dados"] if minutos(p[5]) is not None)
    if not xs:
        return []
    grupos = [[xs[0]]]
    for x in xs[1:]:
        if x - grupos[-1][-1] < 9:
            grupos[-1].append(x)
        else:
            grupos.append([x])
    return [sum(g) / len(g) for g in grupos]


def _mais_perto(cols, x, tol):
    i = min(range(len(cols)), key=lambda i: abs(cols[i] - x), default=None)
    return i if i is not None and abs(cols[i] - x) <= tol else None


def so_codigos(ws):
    """«E 2FE E FEFS»: uma linha de códigos por baixo da tabela, não o nome de uma paragem"""
    return all(re.fullmatch(r"\d{0,5}[A-Z]{0,3}", w) for w in ws) or (
        all(re.fullmatch(r"\d{0,5}[A-Z]{0,4}", w) for w in ws) and any(w in ("E", "FE", "MT", "FT", "FP") or w[0].isdigit() for w in ws))


def tabelas(pdf, pals=None):
    """[{"linhas":[(nome,{coluna:min|None})], "cols":[x], "acima":[palavras], "abaixo":[palavras], "dias":…}] e o texto corrido"""
    ls = em_linhas([p for p in (pals if pals is not None else palavras(pdf)) if p[5] not in (">",)])
    saida = []
    for li in ls:
        li["horas"] = [p for p in li["p"] if minutos(p[5]) is not None]
    # tabelas lado a lado: a segunda palavra «Localidades» (na mesma linha ou quase) marca onde começa a segunda
    cortes, vistas = {}, set()
    locs = [(n, p) for n, li in enumerate(ls) for p in li["p"] if re.fullmatch(r"localidades?", sem_acentos(p[5]))]
    for n, p in locs:
        if (n, p) in vistas:
            continue
        juntas = [(m, q) for m, q in locs if q[0] == p[0] and abs(q[2] - p[2]) < 34]
        vistas.update(juntas)
        n0 = min(m for m, _ in juntas)
        juntas.sort(key=lambda x: x[1][1])
        # a segunda tabela começa a seguir à última coluna da primeira (os nomes ficam à esquerda da palavra «Localidades»)
        nums = [q for li in ls[max(0, n0 - 3):n0 + 3] if li["pag"] == p[0] for q in li["p"] if re.fullmatch(r"\d{3}", q[5])]
        cortes[n0] = [max([q[3] for q in nums if q[3] < b[1]] or [b[1] - 60]) + 5 for _, b in juntas[1:]]
    # tabelas lado a lado sem a segunda «Localidades»: linhas com horas, depois um nome, depois mais horas
    for pag in {li["pag"] for li in ls}:
        if any(cortes[n] for n in cortes if ls[n]["pag"] == pag):
            continue
        meios = []
        for n, li in enumerate(ls):
            hs = [p for p in li["p"] if minutos(p[5]) is not None]
            if li["pag"] == pag and len(hs) > 1:
                no_meio = [p for p in li["p"] if hs[0][3] < p[1] < hs[-1][1] and re.match(r"^[A-Za-zÀ-ú].{2,}", p[5])]
                if no_meio:
                    meios.append((n, min(p[1] for p in no_meio)))
        if len(meios) > 2:
            n0 = max([n for n in cortes if ls[n]["pag"] == pag and n < meios[0][0]] or [max(0, meios[0][0] - 3)])
            cortes[n0] = [min(x for _, x in meios) - 4]
    corte, blocos = [], []
    atual = {}

    def fechar(lado=None):
        for k in list(atual) if lado is None else [lado]:
            b = atual.pop(k, None)
            if b and len(b["l"]) > 1:
                blocos.append(b)

    for n, li in enumerate(ls):
        if n in cortes:
            fechar()
            corte = cortes[n]
        if n and ls[n - 1]["pag"] != li["pag"]:
            fechar()
            corte = cortes.get(n, [])
        lados = [[]] + [[] for _ in corte]
        for p in li["p"]:
            lados[sum(1 for c in corte if p[1] >= c)].append(p)
        for k, ps in enumerate(lados):
            hs = [p for p in ps if minutos(p[5]) is not None or p[5] in TRACO]
            primeiro = min((p[1] for p in hs), default=None)
            nome = " ".join(p[5] for p in ps if primeiro is None or p[3] <= primeiro + 1).strip() if ps else ""
            tem = any(minutos(p[5]) is not None for p in hs)
            ultimo = max((p[3] for p in ps if minutos(p[5]) is not None), default=None)
            # as notas à direita da tabela (Ribatejana) não fazem parte da linha
            letras = [p for p in ps if p not in hs and not (ultimo is not None and p[1] > ultimo + 20)]
            hs = [p for p in hs if ultimo is None or p[1] <= ultimo + 400]
            titulo = not tem and DIAS_TXT.search(sem_acentos(" ".join(p[5] for p in ps)).replace("sao domingos", ""))
            if k in atual and (titulo or (atual[k]["pag"] == li["pag"] and li["y"] - atual[k]["fim"] > 2.1 * max(atual[k]["alt"], li["alt"]))):
                fechar(k)
            # linha da tabela: um nome à esquerda e só horas e traços à direita
            if ps and nome and not titulo and hs and (tem or k in atual) and all(p[3] <= (primeiro or 0) + 1 for p in letras):
                b = atual.setdefault(k, {"l": [], "ini": n, "pag": li["pag"], "alt": li["alt"], "lado": k, "corte": list(corte)})
                b["l"].append({"nome": nome, "dados": hs, "y": li["y"], "x": min(p[1] for p in ps)})
                b["fim"], b["n"], b["alt"] = li["y"], n, li["alt"]
            elif k in atual and ps and nome and not hs and li["y"] - atual[k]["fim"] < 1.9 * atual[k]["alt"] and re.match(r"^[A-ZÀ-Ú].{3,}", nome) and len(ps) < 7 and not so_codigos(nome.split()):
                atual[k]["l"].append({"nome": nome, "dados": [], "y": li["y"], "x": min(p[1] for p in ps)})
                atual[k]["fim"], atual[k]["n"] = li["y"], n
    fechar()
    for b in blocos:
        while b["l"] and not b["l"][-1]["dados"]:
            b["l"].pop()
        cols = _colunas(b["l"])
        passo = min((y - x for x, y in zip(cols, cols[1:])), default=40)
        ys = sorted(y["y"] - x["y"] for x, y in zip(b["l"], b["l"][1:]))
        b["alt"] = max(b["alt"], ys[len(ys) // 2] if ys else 0)
        filas = []
        for x in b["l"]:
            c = {}
            for p in x["dados"]:
                i = _mais_perto(cols, meio(p), max(7, passo * 0.45))
                if i is not None:
                    c[i] = minutos(p[5]) if minutos(p[5]) is not None else ("*" if p[5] == "*" else None)
            # «07:32 *»: o asterisco solto à direita da hora
            filas.append((x["nome"], c))
        dentro = lambda p: (not b["corte"]) or sum(1 for c in b["corte"] if p[1] >= c) == b["lado"]  # noqa: E731
        y0, y1, h = b["l"][0]["y"], b["fim"], b["alt"]
        cab = [(li["y"], [p for p in li["p"] if dentro(p)]) for li in ls if li["pag"] == b["pag"]]
        saida.append({"linhas": filas, "cols": cols, "passo": passo, "pag": b["pag"], "y0": y0, "y1": y1, "alt": h, "lado": b["lado"], "corte": b["corte"], "cab": cab})
    return saida, ls


_SO_UTEIS = None


def so_dias_uteis(linha):
    global _SO_UTEIS
    if _SO_UTEIS is None:
        import stepp_horarios
        d = stepp_horarios.ler(113)
        cod = {c["id"]: c["cod"] for c in d["carreiras"]}
        _SO_UTEIS = collections.defaultdict(list)
        for h in d["horarios"]:
            f = stepp_horarios.ler_frequencia(h[3])
            _SO_UTEIS[cod.get(h[0])].append(bool(f) and f["dias"] <= UTEIS and not f["feriados"])
    v = _SO_UTEIS.get(linha)
    return bool(v) and all(v)


CODIGO = re.compile(r"^[A-Z]{1,4}$|^\d{1,5}$")


def codigos(t, acima, abaixo):
    """{coluna: [códigos de cima para baixo]} das linhas de letras coladas à tabela"""
    r = collections.defaultdict(list)
    for y, ps in t["cab"]:
        if not (t["y0"] - acima * t["alt"] <= y < t["y0"] - 0.3 * t["alt"] or t["y1"] + 0.3 * t["alt"] < y <= t["y1"] + abaixo * t["alt"]):
            continue
        certos = [(p, _mais_perto(t["cols"], meio(p), max(8, t["passo"] * 0.45))) for p in ps if CODIGO.match(p[5]) and p[1] > t["cols"][0] - 25]
        for p, i in certos:
            if i is not None:
                r[i].append(p[5])
    return r


def legenda(ls, forma):
    """{código: texto} das notas. Barraqueiro: «BDB - Só no…» (várias na mesma linha); Ribatejana: «A) Efetua-se…»"""
    r = {}
    for li in ls:
        txt, partes, ant = "", [], None
        for p in li["p"]:
            if ant is not None and p[1] - ant > 14:
                partes.append(txt)
                txt = ""
            txt += (" " if txt else "") + p[5]
            ant = p[3]
        partes.append(txt)
        for s in partes:
            for m in re.finditer(r"(?:^|\s)([A-Z]{1,4})\s*[–—-]\s*((?:(?!\s[A-Z]{1,4}\s*[–—-]\s).)+)" if forma == "bo" else r"(?:^|\s)([A-Z])\)\s*((?:(?!\s[A-Z]\)\s).)+)", s):
                if len(m.group(2)) > 5:
                    r.setdefault(m.group(1), m.group(2).strip())
    return r


def ler_pdf(pdf, site, num):
    """{"linhas": {número: nome}, "viagens": [...], "avisos": [...], "vigor": …}"""
    ts, ls = tabelas(pdf)
    texto = "\n".join(li["txt"] for li in ls)
    limpo = sem_acentos(texto)
    avisos, viagens = [], []
    nomes = {}
    for li in ls[:12]:
        for m in re.finditer(r"(?:^|\s)(\d{1,3})[_ ]+\s*([A-ZÀ-Ú][^_\d]{4,80}?)(?=\s\d{3}_|$)", li["txt"]):
            if site != "bo" or "_" in li["txt"]:
                nomes.setdefault(m.group(1), re.sub(r"\s*[>–—]\s*|\s+-\s+", " – ", m.group(2)).strip())
    fim = re.search(r"em vigor de \d+ de \w+ (?:de \d{4} )?a (\d+) de (\w+) de (\d{4})", limpo)
    leg = legenda(ls, "bo" if site == "bo" else "rb")
    # Ribatejana: «Efetua-se no período escolar» sem letra vale para o documento todo
    gerais = [s for s in (li["txt"].strip() for li in ls) if re.match(r"^(?:Não se e|E)fec?tua(?:-se)?\b", s)] if site == "rb" else []
    primeira = None
    for t in ts:
        if len(t["linhas"]) < 2 or not t["cols"]:
            continue
        # dias: o título mais perto por cima (na Ribatejana cada título vale da sua esquerda para a direita)
        tit = []
        if site != "bv":
            for y, ps in sorted(t["cab"], key=lambda x: -x[0]):
                if y < t["y0"] - 0.3 * t["alt"] and DIAS_TXT.search(sem_acentos(" ".join(p[5] for p in ps))) and not re.search(r"horario|legenda|efetua|feira d", sem_acentos(" ".join(p[5] for p in ps))):
                    grupos, ant = [], None
                    for p in ps:
                        if ant is not None and p[1] - ant < 26:
                            grupos[-1].append(p)
                        else:
                            grupos.append([p])
                        ant = p[3]
                    tit = [(g[0][1], g[-1][3], d) for g in grupos for d in [dias_do_titulo(" ".join(p[5] for p in g))] if d]
                    if tit:
                        break
        cods = codigos(t, *{"bo": (3.6, 0), "bv": (2.9, 0), "rb": (1.6, 2.2)}[site])
        for c, x in enumerate(t["cols"]):
            par, fora, ant, virou = [], [], -1, 0
            for nome, h in t["linhas"]:
                v = h.get(c, "vazio")
                if isinstance(v, int):
                    v += virou
                    if v < ant - 600:  # passou a meia-noite
                        virou += 1440
                        v += 1440
                    if v < ant:
                        par = None
                        break
                    par.append((nome, v))
                    ant = v
                elif v is None:
                    fora.append(nome)
            if par is None:
                avisos.append(f"horas a descer na coluna {c + 1} de {t['linhas'][0][0]}")
                continue
            if len(par) < 2:
                continue
            cs = cods.get(c, [])
            linha = num
            v = None
            if site == "bv":
                cs = [k for k in cs if not (k.isdigit() and len(k) > 5)]
                cod = "-".join(cs[:2])
                import stepp_horarios
                f = stepp_horarios.ler_frequencia(cod) if len(cs) >= 2 else None
                if f:
                    v = {"dias": set(f["dias"]), "feriados": f["feriados"], "epoca": f["epoca"], "sem": set(f["sem"]), "sem_mes": f.get("sem_mes")}
                else:
                    avisos.append(f"código «{cod}» por perceber")
                    continue
            else:
                if tit:
                    if site == "rb" and len(tit) > 1:
                        esq = [d for a, _, d in tit if a <= x + 30]
                        v = esq[-1] if esq else tit[0][2]
                    else:
                        v = min(tit, key=lambda z: abs((z[0] + z[1]) / 2 - x))[2]
                    v = {**v, "dias": set(v["dias"]), "sem": set(v["sem"])}
                else:
                    v = {"dias": set(UTEIS), "feriados": False, "epoca": "ano", "sem": set(), "sem_titulo": True}
                mal = False
                for k in cs:
                    if k.isdigit():
                        if len(k) == 3:
                            linha = k
                    elif site == "bo":
                        if k not in leg or not aplicar(v, leg[k]):
                            mal = True
                            avisos.append(f"código «{k}» por perceber ({leg.get(k, 'sem legenda')[:50]})")
                    else:
                        for letra in k:
                            if letra in "XxR" and letra not in leg:
                                continue
                            if letra not in leg or not aplicar(v, leg[letra]):
                                mal = True
                                avisos.append(f"letra «{letra}» por perceber ({leg.get(letra, 'sem nota')[:50]})")
                for g in gerais:
                    aplicar(v, g)
                if v.get("sem_titulo") and v["epoca"] == "ano" and not re.search(r"dias uteis", " ".join(sem_acentos(leg.get(k, "")) for k in cs)):
                    # a tabela não diz os dias: só serve se no registo do IMT esta carreira andar apenas nos dias úteis
                    if not so_dias_uteis(linha):
                        avisos.append("tabela sem dias")
                        mal = True
                if mal or not v["dias"]:
                    continue
            if primeira is None:
                primeira = (par[0][0], par[-1][0])
            v.update(linha=linha, paragens=par, fora=fora, sentido=0 if stepp.semelhanca(par[-1][0], primeira[1]) >= stepp.semelhanca(par[-1][0], primeira[0]) else 1)
            viagens.append(v)
    return {"nomes": nomes, "viagens": viagens, "avisos": avisos, "legenda": leg, "fim": f"{fim.group(3)} {fim.group(2)} {fim.group(1)}" if fim else None}


MES = {"JAN": 1, "FEV": 2, "MAR": 3, "ABR": 4, "MAI": 5, "JUN": 6, "JUL": 7, "AGO": 8, "SET": 9, "OUT": 10, "NOV": 11, "DEZ": 12}


def ler_expresso(pdf, hoje):
    """A 700 (Lisboa – Torres Vedras pela A8) só tem horas de partida, em colunas por datas («24 DEZ», «01, 02 e 03 JAN»).
    [(sentido, minutos, {datas})]; lista vazia se o desenho não for este (fora das festas usa-se o registo do IMT)."""
    ls = em_linhas(palavras(pdf))
    grupos = []
    for li in ls:
        ps, ant = li["p"], None
        if not any(p[5] in MES for p in ps):
            if grupos and any(minutos(p[5]) is not None for p in ps):
                break
            if not re.search(r"\d{1,2},", li["txt"]):
                continue
        partes = []
        for p in ps:
            if ant is not None and p[1] - ant < 16:
                partes[-1].append(p)
            else:
                partes.append([p])
            ant = p[3]
        for g in partes:
            txt = " ".join(p[5] for p in g)
            if not re.fullmatch(r"(?:\d{1,2},? ?(?:e )?)+(?:[A-Z]{3})?", txt):
                continue
            x0, x1 = g[0][1], g[-1][3]
            junto = next((q for q in grupos if x0 < q["x1"] + 10 and x1 > q["x0"] - 10), None)
            if junto:
                junto["txt"] += " | " + txt
                junto["x0"], junto["x1"] = min(junto["x0"], x0), max(junto["x1"], x1)
            else:
                grupos.append({"x0": x0, "x1": x1, "txt": txt})
    if len(grupos) < 4 or len(grupos) % 2:
        return []
    grupos.sort(key=lambda g: g["x0"])
    for g in grupos:
        g["datas"], pend = set(), []
        for x in re.findall(r"\d+|[A-Z]{3}", g["txt"]):
            if x.isdigit():
                pend.append(int(x))
            else:
                for d in pend:
                    a = min((hoje.year - 1, hoje.year, hoje.year + 1), key=lambda a: abs((datetime.date(a, MES[x], d) - hoje).days))
                    g["datas"].add(datetime.date(a, MES[x], d))
                pend = []
        if pend:
            return []
    lims = [(a["x1"] + b["x0"]) / 2 for a, b in zip(grupos, grupos[1:])]
    # as horas de cada grupo ficam em 1 a 3 colunas por baixo dele: a fronteira é o maior espaço entre colunas junto ao meio
    xs = sorted(meio(p) for li in ls for p in li["p"] if minutos(p[5]) is not None)
    lims = [max(((b - a, (a + b) / 2) for a, b in zip(xs, xs[1:]) if abs((a + b) / 2 - x) < 60), default=(0, x))[1] for x in lims]
    r = []
    for li in ls:
        for p in li["p"]:
            if minutos(p[5]) is not None and len(li["p"]) > 5:
                k = sum(1 for x in lims if meio(p) > x)
                r.append((0 if k < len(grupos) // 2 else 1, minutos(p[5]), frozenset(grupos[k]["datas"])))
    return r


# ---------------------------------------------------------------------------
# GTFS
# ---------------------------------------------------------------------------
def ligacoes(sites=None):
    """[(site, número, título, url)] das páginas «Horários em PDF»"""
    r = []
    for s, dom in SITES.items():
        if sites and s not in sites:
            continue
        h = _get(f"https://{dom}/horarios-em-pdf/").decode("utf-8", "replace")
        for m in re.finditer(r'<a[^>]+href="([^"]+/uploads/[^"]+/([^/"]+)\.pdf)[^"]*"[^>]*>(.*?)</a>', h, re.S):
            u, ficheiro = m.group(1), m.group(2)
            n = re.match(r"\d{1,3}", ficheiro)
            if not n or n.group(0) in FORA or ficheiro.startswith("901_2"):
                continue
            u = u if u.startswith("http") else f"https://{dom}/" + u.lstrip("/")
            tit = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", m.group(3))).replace("&#8211;", "–").replace("&gt;", "–").replace("&amp;", "&").strip()
            if u not in [x[3] for x in r]:
                r.append((s, n.group(0), tit, u))
    return r


# Os sites da Barraqueiro Oeste, da Boa Viagem e da Ribatejana respondem muitas vezes ao GitHub com uma página de espera. Os PDFs
# lidos da última vez ficam na cache privada e são convertidos outra vez: o horário fica com as datas, os avisos e as paragens de hoje
# (a cópia do horário já convertido ficava parada: a 31/12/2026 faltavam 87 paragens à Ribatejana, postas nesse dia no conversor).
COPIAS = os.path.join("fontes", "ultimo")
COPIAS_DIAS = 21


def pdfs_guardados(site, hoje):
    """{url: (site, número, título, bytes)} dos PDFs da última leitura, ou {}"""
    import zipfile
    try:
        with zipfile.ZipFile(os.path.join(COPIAS, f"rodest_{site}_pdfs.zip")) as z:
            lista = json.loads(z.read("lista.json"))
            if not 0 <= (hoje - datetime.date.fromisoformat(lista["dia"])).days <= COPIAS_DIAS:
                return {}
            return {u: (s, num, tit, z.read(f)) for s, num, tit, u, f in lista["pdfs"]}
    except (OSError, KeyError, ValueError, zipfile.BadZipFile):
        return {}


def guardar_pdfs(site, hoje, novos):
    import zipfile
    if not os.path.isdir(COPIAS):
        return
    caminho = os.path.join(COPIAS, f"rodest_{site}_pdfs.zip")
    with zipfile.ZipFile(caminho + ".novo", "w", zipfile.ZIP_DEFLATED) as z:
        lista = []
        for n, (u, (s, num, tit, b)) in enumerate(novos.items()):
            z.writestr(f"{n}.pdf", b)
            lista.append([s, num, tit, u, f"{n}.pdf"])
        z.writestr("lista.json", json.dumps({"dia": hoje.isoformat(), "pdfs": lista}, ensure_ascii=False))
    os.replace(caminho + ".novo", caminho)


def descarregar(pasta, log=print, sites=None, hoje=None):
    hoje = hoje or datetime.date.today()
    fs = []
    for site in sites or list(SITES):
        velhos, lidos, falhas = pdfs_guardados(site, hoje), {}, 0
        try:
            lista = ligacoes([site])
        except Exception as e:  # noqa: BLE001
            if not velhos:
                raise
            log(f"  rodest {site}: o site não deixou ler hoje ({str(e)[:110]}); uso os {len(velhos)} PDFs guardados")
            lista = []
            lidos = velhos
        for s, num, tit, u in lista:
            try:
                time.sleep(1.2)  # pedidos seguidos fazem o site responder com a página de espera
                b = _get(u)
                if b.lstrip()[:5] != b"%PDF-":
                    raise ValueError("não é um PDF")
                lidos[u] = (s, num, tit, b)
            except Exception as e:  # noqa: BLE001
                falhas += 1
                if u in velhos:  # uma linha não pode desaparecer porque um PDF falhou
                    lidos[u] = (s, num, tit, velhos[u][3])
                log(f"  rodest: {u}: {e}" + ("; uso o PDF guardado" if u in velhos else ""))
        if lista and not falhas:
            guardar_pdfs(site, hoje, lidos)
        for u, (s, num, tit, b) in lidos.items():
            f = os.path.join(pasta, f"{s}__{num}__{len(fs)}.pdf")
            with open(f, "wb") as fh:
                fh.write(b)
            fs.append((s, num, tit, f))
    return fs


def nome_da_linha(num, titulo, nomes):
    n = nomes.get(num) or ""
    if not n or len(n) < 6:
        partes = re.split(r"(?:^|\s)(?=\d{3}\s)", titulo)  # «701 Lisboa – … 702 Lisboa – …»
        n = next((p for p in partes if p.startswith(num)), titulo)
    n = re.sub(r"\s*[–>-]\s+|\s+[–>-]\s*", " – ", n)
    return re.sub(r"\s+", " ", re.sub(r"^\W*\d{3}\s*–?\s*", "", n)).strip(" –")


def converter(fs, hoje=None, log=print, lugares=None, locais=None, site=None):
    """GTFS de uma das três empresas (ou das três juntas, para comparar)"""
    import hashlib
    import tuba_barcelos
    import stepp_horarios
    hoje = hoje or datetime.date.today()
    datas = [hoje + datetime.timedelta(days=n) for n in range(-1, DIAS_GTFS)]
    aulas, feriado = tuba_barcelos.dia_de_aulas, tuba_barcelos.feriado
    seqs = sequencias(sorted({o for v in STEPP.values() for o in v}))
    por_num = collections.defaultdict(list)
    for x in seqs:
        por_num[(x[0], x[1])].append(x)
    indice = stepp.Indice([x[5] for x in seqs], lugares if lugares is not None else stepp.lugares_osm(),
                          locais if locais is not None else stepp.locais_parou(), CAIXA)
    fs = [x for x in fs if not site or x[0] == site]
    m = stepp.Montador(f"rodest_{site}" if site else "rodest", [(f"rodest_{k}", n) for k, n in NOMES.items() if not site or k == site],
                       f"https://{SITES[site or 'bo']}/horarios-em-pdf/")
    rel, problemas = collections.Counter(), []
    imagens = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "rodest_imagens.json"), encoding="utf-8"))
    nomes_h = {}
    lista_avisos, usadas_av = avisos(), set()
    for s, num, tit, f in fs:
        if num == "700":
            continue
        try:
            r = ler_pdf(f, s, num)
        except Exception as e:  # noqa: BLE001
            problemas.append((num, repr(e)[:80]))
            continue
        if not r["viagens"] and num in imagens and s == "bv":
            im = imagens[num]
            if hashlib.sha256(open(f, "rb").read()).hexdigest() == im["sha256"]:
                r["nomes"][num] = im["nome"]
                for cod, sent, ps in im["viagens"]:
                    q = stepp_horarios.ler_frequencia(cod)
                    r["viagens"].append({**q, "linha": num, "sentido": sent, "paragens": [(a, minutos(h)) for a, h in ps], "fora": []})
            else:
                problemas.append((num, "o PDF em imagem mudou: é preciso copiar outra vez"))
        for a in r["avisos"]:
            problemas.append((num, a))
        rel["PDFs"] += 1
        cache = {}
        for v in r["viagens"]:
            v["paragens"] = [(OUTROS_NOMES.get(a, a), t) for a, t in v["paragens"]]
        extra = reforcos(r["viagens"], s, lista_avisos)
        usadas_av |= {(datetime.date.fromisoformat(d), v["aviso"]) for v in extra for d in v["so_datas"]}
        r["viagens"] += extra
        for v in r["viagens"]:
            rel["lidas"] += 1
            grupos = dias_com_avisos(v, s, datas, aulas, feriado, lista_avisos, usadas_av)
            if not grupos:
                rel["fora da época"] += 1
                continue
            linha = v["linha"]
            nomes_h.setdefault((s, linha), nome_da_linha(linha, tit, r["nomes"]))
            ch = (linha, tuple(a for a, _ in v["paragens"]), tuple(v["fora"]))
            proprios = [x for o in STEPP[s] for x in por_num.get((o, int(linha)), [])]
            if ch not in cache:
                b = melhor_percurso(v, seqs, proprios)
                if not b or len(b[2]) < max(2, 0.7 * len(v["paragens"])):
                    alvo = {x for a in (v["paragens"][0][0], v["paragens"][-1][0], v["paragens"][len(v["paragens"]) // 2][0]) for x in stepp.fichas(a) if x != "x"}
                    b2 = melhor_percurso(v, seqs, [c for c in seqs if c not in proprios and alvo & c[6]])
                    if b2 and (not b or b2[0][0] > b[0][0] + 0.5):
                        b = b2
                cache[ch] = b
            b = cache[ch]
            par = stepp.encaixar_carreira(v["paragens"], b[1])[0] if b else {}
            if len(par) < max(2, 0.5 * len(v["paragens"])):
                par = {}
            paragens, _, novas, sem = stepp.montar_viagem(v["paragens"], b[1][5] if b else [], par, v["fora"], indice)
            rel["paragens certas"] += len(par)
            rel["pelo índice"] += novas
            if sem:
                rel["sem lugar"] += len(sem)
                problemas.append((linha, "sem lugar", sem))
            paragens = stepp.tirar_desvios(paragens)
            if len(paragens) < 2:
                rel["sem percurso"] += 1
                problemas.append((linha, "sem percurso", [a for a, _ in v["paragens"]][:4]))
                continue
            if any(stepp.metros(x[1:3], y[1:3]) / 1000 > (y[3] - x[3] + 1.5) / 60 * 110 + 1.5 for x, y in zip(paragens, paragens[1:])):
                rel["salto impossível"] += 1
                problemas.append((linha, "salto impossível", [a for a, _ in v["paragens"]][:4]))
                continue
            rid = m.linha(f"{s}_{linha}", linha, nomes_h[(s, linha)], f"rodest_{s}", CORES[s])
            for dias, ate in grupos:
                ps = paragens if ate is None else [p for p in paragens if p[3] <= v["paragens"][ate][1]]
                if len(ps) > 1 and m.viagem(rid, dias, ps, destino=v["paragens"][-1 if ate is None else ate][0], sentido=v["sentido"]):
                    rel["viagens"] += 1
    for a in lista_avisos:
        if site and a["site"] != site:
            continue
        for x in {x for r in a["linhas"].values() for k in ("tira", "junta", "ate") for x in r.get(k, [])}:
            for d in datas:
                if d.isoformat() in a["datas"] and (d, x) not in usadas_av:
                    problemas.append((a["fonte"], "aviso sem viagem", [d.isoformat(), x]))
    if site in (None, "bo"):
        expresso(fs, m, hoje, datas, aulas, feriado, rel, problemas)
    usadas = {t["route_id"] for t in m.trips}
    rel["linhas"], rel["paragens"] = len(usadas), len(m.stops)
    log(f"  rodest: {dict(rel)}")
    return m.zip("a partir dos horários em PDF da Barraqueiro Oeste, Boa Viagem e Ribatejana"), rel, problemas


def expresso(fs, m, hoje, datas, aulas, feriado, rel, problemas):
    """A 700: nas datas que o PDF diz, as horas do PDF; nas outras, as do registo do IMT (partida, paragens e tempo médio)."""
    import stepp_horarios
    d = stepp_horarios.ler(113)
    car = {c["id"]: c for c in d["carreiras"] if c["cod"] == "700" and c["estado"] == "Validado"}
    if not car:
        return
    c = max(car.values(), key=lambda c: len(c["sentidos"]))
    f = next((x[3] for x in fs if x[1] == "700"), None)
    pdf = ler_expresso(f, hoje) if f else []
    do_pdf = {x for _, _, ds in pdf for x in ds}
    partidas = collections.defaultdict(set)
    for sent, t, ds in pdf:
        partidas[(sent, t)] |= {x for x in ds if x in datas}
    for sid, sent, hora, freq, ano, ini, fim in d["horarios"]:
        if sid in car:
            q, per = stepp_horarios.ler_frequencia(freq), stepp_horarios.periodos(ini, fim)
            if q and per is not None:
                partidas[(0 if c["sentidos"][sent][0][0].upper().startswith(("LISBOA", "CAMPO")) else 1, minutos(hora))] |= {
                    x for x in datas if x not in do_pdf and stepp_horarios.circula(q, per, ano, x, aulas, feriado)}
    rid = m.linha("bo_700", "700", "Lisboa – Torres Vedras (via A8 Catefica)", "rodest_bo", CORES["bo"])
    for (sent, t), ds in sorted(partidas.items()):
        ps = next((p for p in c["sentidos"].values() if p and (0 if p[0][0].upper().startswith(("LISBOA", "CAMPO")) else 1) == sent), None)
        if not ps or not ds:
            continue
        tt = stepp_horarios.tempos(ps)
        k = 40 / tt[-1] if tt[-1] else 1  # o operador anuncia 40 minutos de viagem
        if m.viagem(rid, ds, [(p[0], p[1], p[2], t + round(x * k), n in (0, len(ps) - 1)) for n, (p, x) in enumerate(zip(ps, tt))], sentido=sent):
            rel["viagens"] += 1
    rel["700 pelo PDF (dias)"] = len(do_pdf & set(datas))


MINIMOS = {"bo": (25, 380), "bv": (25, 380), "rb": (20, 170)}  # linhas e viagens: abaixo disto a descarga ficou a meio


def descarregar_e_converter(site, log=print, hoje=None):
    with tempfile.TemporaryDirectory() as pasta:
        z, rel, pr = converter(descarregar(pasta, log=log, sites=[site], hoje=hoje), hoje=hoje, log=log, site=site)
    c = collections.Counter(p[1] for p in pr)
    if c:
        log(f"  rodest {site}: por resolver {dict(c)}")
    if rel["linhas"] < MINIMOS[site][0] or rel["viagens"] < MINIMOS[site][1]:
        raise RuntimeError(f"{NOMES[site]}: horário incompleto ({dict(rel)})")
    return z


if __name__ == "__main__" and sys.argv[1] == "ler":
    for f in sys.argv[2:]:
        b = os.path.basename(f)
        s = {"barraqueiro-oeste": "bo", "boa-viagem": "bv", "ribatejana": "rb"}[b.split("__")[0]]
        r = ler_pdf(f, s, re.match(r"\d+", b.split("__")[1]).group(0) if re.match(r"\d+", b.split("__")[1]) else "0")
        c = collections.Counter((v["linha"], v["sentido"], "".join(str(d + 2) for d in sorted(v["dias"])) + ("F" if v["feriados"] else ""), v["epoca"]) for v in r["viagens"])
        print(b, r["nomes"], len(r["viagens"]), "viagens", r["fim"] or "", "| avisos:", collections.Counter(r["avisos"]).most_common(6))
        for k, n in sorted(c.items()):
            print("     ", *k, n)
if __name__ == "__main__" and sys.argv[1] == "gtfs":
    tits = {}
    p = sys.argv[2]
    nomes = {"barraqueiro-oeste": "bo", "boa-viagem": "bv", "ribatejana": "rb"}
    if os.path.exists(os.path.join(p, "lista.json")):
        for dom, v in json.load(open(os.path.join(p, "lista.json"))).items():
            for u, t in v:
                tits[(nomes[dom.split(".")[0]], u.split("/")[-1])] = t.replace("&#8211;", "–").replace("&gt;", "–")
    fs = []
    for b in sorted(os.listdir(p)):
        q = re.match(r"(.+)__((\d{1,3})[^/]*\.pdf)$", b)
        if q and q.group(3) not in FORA and "901_2" not in b:
            fs.append((nomes[q.group(1)], q.group(3), tits.get((nomes[q.group(1)], q.group(2)), ""), os.path.join(p, b)))
    for site in SITES:
        z, rel, pr = converter(fs, lugares=json.load(open(sys.argv[4])) if len(sys.argv) > 4 else None, site=site)
        open(sys.argv[3].replace(".zip", f"_{site}.zip"), "wb").write(z)
        for x in pr:
            print("  ", x)
