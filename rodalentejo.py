#!/usr/bin/env python3
"""Carreiras da Rodoviária do Alentejo (TAC, TAA, ABA e RA litoral): os PDFs de https://www.rodalentejo.pt/XlsHtml/<código>.pdf.

Cada PDF tem uma carreira com uma ou mais tabelas: a secção («PERIODO ESCOLAR», «PERIODO NÃO ESCOLAR», «AGOSTO», «TODO O ANO»),
os dias por cima de cada grupo de colunas, as localidades ao centro (ida à esquerda, de cima para baixo; volta à direita, de
baixo para cima) ou à esquerda («PARTIDAS DE …»), e notas «a) …». Lê-se pela posição das palavras (pdftotext -bbox).
Regra: o que não se percebe com certeza fica de fora e é contado (nunca se inventa um dia ou uma hora)."""
import collections
import datetime
import concurrent.futures
import html
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import unicodedata
import urllib.error
import urllib.request

import stepp

HORA = re.compile(r"^(\d{1,2})[:.h](\d{2})([a-z]\)?|\([a-z]\))?$")
TRACO = {"-", "–", "—", "--"}
PALAVRA = re.compile(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*?)</word>')


def sem_acentos(t):
    return "".join(c for c in unicodedata.normalize("NFD", t or "") if unicodedata.category(c) != "Mn").lower()


def palavras(pdf):
    """[(página, x0, y0, x1, y1, texto)]"""
    txt = subprocess.run(["pdftotext", "-bbox", pdf, "-"], capture_output=True, timeout=60).stdout.decode("utf-8", "replace")
    saida = []
    for n, pag in enumerate(txt.split("<page ")[1:]):
        for m in PALAVRA.finditer(pag):
            t = html.unescape(m.group(5)).strip()
            if t:
                saida.append((n, float(m.group(1)), float(m.group(2)), float(m.group(3)), float(m.group(4)), t))
    return saida


def em_linhas(ps):
    """Junta as palavras em linhas pela altura do meio (tolerância de meia letra)."""
    linhas = []
    for p in sorted(ps, key=lambda p: (p[0], (p[2] + p[4]) / 2)):
        meio, alt = (p[2] + p[4]) / 2, p[4] - p[2]
        if linhas and linhas[-1]["pag"] == p[0] and abs(linhas[-1]["y"] - meio) < max(2.2, min(alt, linhas[-1]["alt"]) * 0.42):
            linhas[-1]["p"].append(p)
        else:
            linhas.append({"pag": p[0], "y": meio, "alt": alt, "p": [p]})
    for li in linhas:
        li["p"].sort(key=lambda p: p[1])
        li["txt"] = " ".join(p[5] for p in li["p"])
    return linhas


def eh_hora(t):
    return bool(HORA.match(t))


def minutos(t):
    m = HORA.match(t)
    return int(m.group(1)) * 60 + int(m.group(2))


# ---------------------------------------------------------------------------
# Dias: «De 2ª a 6ª feira, excepto feriados», «Às 3ª, 4ª e 6ªs feiras», «Sábados», «Domingos e feriados»
# ---------------------------------------------------------------------------
NOMES_DIA = {"segunda": 0, "terca": 1, "quarta": 2, "quinta": 3, "sexta": 4}


def ler_dias(txt):
    """Devolve {"dias": {0..6}, "feriados": bool} ou None se não se perceber."""
    t = sem_acentos(txt)
    # «Às 6ªs. feiras ou 5ªs. feiras se véspera de feriado», «Domingos ou 2ªs. feiras se feriado»: fica o dia certo
    t = re.sub(r"\bou\b.*\bse\b.*", "", t)
    t = re.sub(r"([2-6][ªº])(?=[a-z]{3})", r"\1 ", t)  # «6ªfeira»
    t = re.sub(r"\bfer\w*ados?\b", "feriados", t)  # «feríados», «feirados»
    t = re.sub(r"\b(feriados),? e (?:a |na )?3[ªº]?a?\.? *feira\W*(?:[a-e]\W+)*$", r"\1", t)  # «… e 3ª feira | de Carnaval» partido em duas linhas
    t = re.sub(r"\b([2-6])\s*[ªºao]?\s*s?\.?(?=[\s,]|$)", r"\1a ", t)
    t = re.sub(r"[.,;:()]", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    exc = re.split(r"\b(?:excepto|exceto|exc|menos|nao se efectua|nao se efetua)\b", t)
    base, fora = exc[0], " ".join(exc[1:])
    base = re.sub(r"\bas\b", " ", base)
    dias = set()
    m = re.search(r"(?:de )?([2-6])a?\s*(?:feira)?\s+a\s+([2-6])a?\b", base)
    m2 = re.search(r"\b(segunda|terca|quarta|quinta|sexta)s?(?: ?-? ?feiras?)?\s+a\s+(segunda|terca|quarta|quinta|sexta|sabado|domingo)", base)
    if m:
        dias |= set(range(int(m.group(1)) - 2, int(m.group(2)) - 1))
        resto = base[:m.start()] + base[m.end():]
    elif m2:
        fim = {**NOMES_DIA, "sabado": 5, "domingo": 6}[m2.group(2)]
        dias |= set(range(NOMES_DIA[m2.group(1)], fim + 1))
        resto = base[:m2.start()] + base[m2.end():]
    else:
        resto = base
    if (m or m2) and (re.search(r"\b[2-6]a\b", resto) or any(re.search(rf"\b{k}s?\b", resto) for k in NOMES_DIA)):
        return None  # dois cabeçalhos colados («De 2ª a 6ª feira, 4ª feira, excepto»)
    dias |= {int(x) - 2 for x in re.findall(r"\b([2-6])a\b", resto)}
    dias |= {v for k, v in NOMES_DIA.items() if re.search(rf"\b{k}s?\b", resto)}
    if re.search(r"\bsabados?\b", resto):
        dias.add(5)
    if re.search(r"\bdomingos?\b", resto):
        dias.add(6)
    if re.search(r"dias uteis", resto):
        dias |= {0, 1, 2, 3, 4}
    if re.search(r"diariamente|todos os dias|diario", resto):
        dias |= set(range(7))
    feriados = bool(re.search(r"\bferiados?\b", base)) or (6 in dias and "feriado" not in fora)
    for x in re.findall(r"\b([2-6])a\b(?! feira de| feira carnaval| feira pascoa| de carnaval| de pascoa| carnaval| pascoa)", fora):
        dias.discard(int(x) - 2)
    for k, v in NOMES_DIA.items():
        if re.search(rf"\b{k}s?\b(?!.{{0,12}}(?:carnaval|pascoa))", fora):
            dias.discard(v)
    if "sabado" in fora:
        dias.discard(5)
    if "domingo" in fora:
        dias.discard(6)
    if not dias:
        return None
    r = {"dias": dias, "feriados": feriados}
    m = re.search(r"\b(primeira|segunda|terceira|quarta) ([2-6])a (?:feira )?d[eo] (?:cada )?mes", t)
    if m:
        r["dias"], r["n_do_mes"] = {int(m.group(2)) - 2}, (["primeira", "segunda", "terceira", "quarta"].index(m.group(1)) + 1, int(m.group(2)) - 2, True)
    if re.search(r"\bse 2a feriados?\b", fora):
        r["sem_seg_feriado"] = True
    return r


def ler_epoca(txt):
    """Secção -> conjunto de épocas: 'aulas', 'ferias' (sem agosto), 'agosto'. None se não se perceber."""
    t = sem_acentos(txt)
    if "todo o ano" in t or "todo ano" in t or t.strip() in ("anual",):
        r = {"aulas", "ferias", "julho", "agosto"}
    elif re.match(r"^\W*(?:no[s]? mes(?:es)? de )?julho e agosto\W*$", t):
        return {"julho", "agosto"}
    elif re.match(r"^\W*exc?ep?to julho e agosto\W*$", t):
        return {"aulas", "ferias"}
    elif re.search(r"de 0?1 ?/ ?setembro a 31 ?/ ?julho", t):
        return {"aulas", "ferias", "julho"}
    else:
        r = set()
        limpo = re.sub(r"periodos? nao escolar(?:es)?|ferias escolares|ferias", "", t)
        if limpo != t:
            r |= {"ferias", "julho", "agosto"}
        if re.search(r"periodos? escolar(?:es)?|epoca escolar|aulas", limpo):
            r.add("aulas")
        if "verao" in t:
            r |= {"verao"}
        if re.search(r"(?:mes de |mes )?agosto", limpo) and not re.search(r"exc?ep?to[^)]*agosto|exc\.?[^)]*agosto", limpo):
            r.add("agosto")
    if re.search(r"(?:excepto|exceto|exc\.?)[^)]*agosto", t):
        r.discard("agosto")
        if "julho" in t:
            r.discard("julho")
    return r or None


TITULO = re.compile(r"^\W*(?:per[ií]odos?|todo o ano|todo ano|(?:no |m[eê]s de |no m[eê]s de )?agosto\W*$|f[eé]rias|ver[aã]o|inverno|anual|(?:exc?ep?to )?julho e agosto\W*$|de \d+ ?/ ?\w+ a \d+ ?/)")


class SECAO:  # título de uma época (e não um cabeçalho de coluna com «mês de Agosto»)
    @staticmethod
    def search(t):
        return TITULO.search(t.strip()) and not re.search(r"feira|feriado", t)


MESES = ["janeiro", "fevereiro", "marco", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"]


def segunda_pascoa(ano):
    a, b, c = ano % 19, ano // 100, ano % 100
    h = (19 * a + b - b // 4 - (b - (b + 8) // 25 + 1) // 3 + 15) % 30
    x = (32 + 2 * (b % 4) + 2 * (c // 4) - h - c % 4) % 7
    m = (a + 11 * h + 22 * x) // 451
    return datetime.date(ano, (h + x - 7 * m + 114) // 31, (h + x - 7 * m + 114) % 31 + 1) + datetime.timedelta(days=1)


def aplicar_nota(v, txt):
    """Muda a viagem conforme a nota. Devolve False se a nota mudar os dias e não se perceber como."""
    t = re.sub(r"\s+", " ", sem_acentos(txt).replace("exeto", "excepto"))
    nega = bool(re.search(r"\bnao se\b|\bexcep?to\b", t))
    if "agosto" in t and nega:
        v["epoca"].discard("agosto")
    elif re.search(r"so .*agosto", t):
        v["epoca"] &= {"agosto"}
    m = re.search(r"^\W*(?:so (?:se efec?tua )?(?:em |no )?)?periodos? (nao )?escolar", t)
    if m and not nega:
        if m.group(1):
            v["epoca"].discard("aulas")
        else:
            v["epoca"] &= {"aulas"}
        return bool(v["epoca"])
    if re.search(r"^\W*as 2[ªa]?s? ?(?:feiras)?,? se fer", t):
        v["so_seg_feriado"] = True
        return True
    m = re.search(r"\b(primeir|segund|terceir|quart)[ao]s?\b.{0,3}([2-6])[ªºa]s?\.? ?feiras? de cada mes", t)
    if m:
        n = ["primeir", "segund", "terceir", "quart"].index(m.group(1)) + 1
        v["n_do_mes"] = (n, int(m.group(2)) - 2, not nega)
    elif re.search(r"\bso se (?:efec?tua|realiza)|^\W*efec?tua-se (?:so |apenas )?as\b", t):
        d = ler_dias(re.sub(r".*?(?:efec?tua|realiza)(?:-se)?", "", txt))
        if not d:
            return False
        v["dias"] &= d["dias"]
    elif nega and not re.search(r"carnaval|pascoa|municipal|ascensao|mes de", t) and re.search(r"[2-6][ªa]", t):
        d = ler_dias(re.sub(r".*?(?:efec?tua|excep?to)", "", sem_acentos(txt)))
        if not d:
            return False
        v["dias"] -= d["dias"]
    if re.search(r"carnaval|pascoa", t):
        if nega:
            v["sem_carnaval"] = v["sem_carnaval"] or "carnaval" in t
            v["sem_pascoa"] = v["sem_pascoa"] or "pascoa" in t
        else:
            v["sem_carnaval"], v["sem_pascoa"] = False, False
            v["fixo"] = True
    if nega:
        for dd, mes in re.findall(r"\(?(\d{1,2})\s*(?:/|de)\s*([a-z]+)\)?", t):
            if mes in MESES:
                v["sem_datas"].add((MESES.index(mes) + 1, int(dd)))
        if "ascensao" in t:
            v["sem_ascensao"] = True
        for terra, data in FERIADOS_MUNICIPAIS.items():
            if "municipal" in t and terra in t:
                v["sem_datas"].add(data)
    return True


# Feriados municipais referidos nas notas sem data
FERIADOS_MUNICIPAIS = {"montemor": (3, 8), "reguengos": (6, 13), "portalegre": (5, 23), "evora": (6, 29), "elvas": (1, 14)}


def anda(v, d, aulas, feriado):
    """True se a viagem circula nesse dia. «aulas» e «feriado» são funções da data."""
    if v.get("so_seg_feriado"):
        return d.weekday() == 0 and feriado(d)
    if feriado(d):
        if not v["feriados"] or (v.get("sem_seg_feriado") and d.weekday() == 0):
            return False
    elif d.weekday() not in v["dias"]:
        return False
    epoca = "aulas" if aulas(d) else "agosto" if d.month == 8 else "julho" if d.month == 7 else "ferias"
    verao = datetime.date(d.year, 6, 15) <= d <= datetime.date(d.year, 9, 10)
    if epoca not in v["epoca"] and not (verao and "verao" in v["epoca"]):
        return False
    pascoa2 = segunda_pascoa(d.year)
    if (v["sem_pascoa"] and d == pascoa2) or (v["sem_carnaval"] and d == pascoa2 - datetime.timedelta(days=48)):
        return False
    if v["sem_ascensao"] and d == pascoa2 + datetime.timedelta(days=38):
        return False
    if (d.month, d.day) in v["sem_datas"]:
        return False
    if v["n_do_mes"]:
        n, dia, so = v["n_do_mes"]
        certo = d.weekday() == dia and (d.day - 1) // 7 + 1 == n
        if certo != so and (so or d.weekday() == dia):
            return False
    return True


def tabelas(linhas):
    """Procura as linhas «Localidades» e junta-lhes a secção, o cabeçalho e as filas de horas."""
    cab = [i for i, li in enumerate(linhas) if re.search(r"\blocalidades?\b", sem_acentos(li["txt"]))]
    if not cab:  # E912: sem a palavra «Localidades»; o cabeçalho é a linha dos dias antes das primeiras horas
        h1 = next((i for i, li in enumerate(linhas) if sum(eh_hora(p[5]) for p in li["p"])), None)
        if h1 and "feira" in sem_acentos(linhas[h1 - 1]["txt"] + linhas[h1 - 2]["txt"]):
            cab = [h1 - 1]
    res = []
    for k, i in enumerate(cab):
        fim = cab[k + 1] if k + 1 < len(cab) else len(linhas)
        filas, j = [], i + 1
        primeira = None
        notas = []
        while j < fim:
            li = linhas[j]
            horas = [p for p in li["p"] if eh_hora(p[5])]
            tracos = [p for p in li["p"] if p[5] in TRACO]
            if horas or (primeira is not None and len(tracos) >= 1 and not re.search(r"excep|excet|nota|a\)|b\)", sem_acentos(li["txt"]))):
                if primeira is None:
                    primeira = j
                filas.append(j)
            elif primeira is not None:
                t = sem_acentos(li["txt"])
                if SECAO.search(t) and not re.search(r"nota|excep|excet|efectua|efetua|[a-e]\)", t) or t.startswith("partidas de"):
                    break
                # localidade sem horas no meio da tabela
                if (j + 1 < fim and any(eh_hora(p[5]) for p in linhas[j + 1]["p"]) and len(li["txt"]) < 40
                        and not re.search(r"nota|excep|excet|efectua|efetua|\b[a-e]\)|carnaval|feriado|feira", t)):
                    j += 1
                    continue
                notas.append(li["txt"])
            j += 1
        if primeira is None:
            continue
        # cabeçalho dos dias: à volta da linha «Localidades» (os dias podem ter duas ou três linhas), sem apanhar a secção
        topo = i
        while topo - 1 >= 0 and i - (topo - 1) <= 4:
            t = sem_acentos(linhas[topo - 1]["txt"])
            if linhas[topo - 1]["pag"] != linhas[i]["pag"] or any(eh_hora(p[5]) for p in linhas[topo - 1]["p"]):
                break
            solto = ("agosto" in t and topo - 2 >= 0 and re.search(r"feira,?$", sem_acentos(linhas[topo - 2]["txt"]))
                     and "nota" not in sem_acentos(linhas[topo - 2]["txt"]) and linhas[topo - 1]["y"] - linhas[topo - 2]["y"] < 14)  # «No mês de Agosto,» numa coluna
            if (SECAO.search(t) and not solto) or "partidas" in t or "vigor" in t or t.startswith("nota") or re.search(r"\b[a-e]\)\s*-?\s*\w{3}", t):
                break
            topo -= 1
        secao = ""
        for x in range(topo - 1, max(-1, topo - 6), -1):
            t = sem_acentos(linhas[x]["txt"])
            if SECAO.search(t) and not re.search(r"nota|efectua|efetua", t):
                secao = linhas[x]["txt"]
                break
            if any(eh_hora(p[5]) for p in linhas[x]["p"]):
                break
        res.append({"cab": [linhas[x] for x in range(topo, primeira)], "secao": secao, "filas": [linhas[x] for x in filas], "notas": notas})
    # Uma secção vale para as tabelas seguintes até aparecer outra («PARTIDAS DE B» por baixo da mesma época)
    ant = ""
    for t in res:
        if not t["secao"]:
            t["secao"] = ant
        ant = t["secao"]
    return res


def colunas(filas):
    """Agrupa as horas e os traços em colunas pela posição horizontal."""
    cel = []
    for n, li in enumerate(filas):
        for p in li["p"]:
            if eh_hora(p[5]) or p[5] in TRACO:
                cel.append(((p[1] + p[3]) / 2, n, p))
    cel.sort(key=lambda c: c[0])
    larg = [c[2][3] - c[2][1] for c in cel if eh_hora(c[2][5])]
    if not larg:
        return []
    tol = sorted(larg)[len(larg) // 2] * 0.55
    grupos = []
    for x, n, p in cel:
        if grupos and x - grupos[-1]["x"][-1] < tol and n not in grupos[-1]["c"]:
            grupos[-1]["x"].append(x)
            grupos[-1]["c"][n] = p
        elif grupos and x - grupos[-1]["x"][-1] < tol * 0.5:
            return None  # duas horas no mesmo sítio: tabela que não se percebe
        else:
            grupos.append({"x": [x], "c": {n: p}})
    for g in grupos:
        hs = [(p[1] + p[3]) / 2 for p in g["c"].values() if eh_hora(p[5])]
        g["cx"] = sum(hs) / len(hs) if hs else sum(g["x"]) / len(g["x"])
        g["horas"] = {n: minutos(p[5]) for n, p in g["c"].items() if eh_hora(p[5])}
        g["marcas"] = {HORA.match(p[5]).group(3).strip("()") for p in g["c"].values() if eh_hora(p[5]) and HORA.match(p[5]).group(3)}
    return [g for g in grupos if g["horas"]]


def blocos_do_cabecalho(cab, x_loc):
    """Textos dos dias por cima das colunas: palavras próximas em x (e em linhas seguidas) são o mesmo bloco."""
    ps = [p for li in cab for p in li["p"] if not re.match(r"localidades?$", sem_acentos(p[5]))]
    marcas = [p for p in ps if re.match(r"^(?:\(?[a-e]\))+$", p[5])]
    ps = [p for p in ps if p not in marcas]
    segs = []
    for li in cab:
        atual = []
        for p in li["p"]:
            if p in marcas or re.match(r"localidades?$", sem_acentos(p[5])):
                if atual:
                    segs.append(atual)
                    atual = []
                continue
            novo = atual and re.match(r"^(?:de|as|a|[2-6][ªº]s?\.?,?|segundas?|tercas?|quartas?|quintas?|sextas?|sabados?|domingos?)$", sem_acentos(p[5])) and (
                re.match(r"^feiras?,?$", sem_acentos(atual[-1][5])) or re.match(r"^(?:segundas|tercas|quartas|quintas|sextas|[2-6][ªº]s?\.?)$", sem_acentos(atual[-1][5])))
            if atual and (p[1] - atual[-1][3] > 7 or (novo and sem_acentos(p[5]) != "a")):
                segs.append(atual)
                atual = []
            atual.append(p)
        if atual:
            segs.append(atual)
    blocos = []
    for s in segs:
        x0, x1, y = s[0][1], s[-1][3], (s[0][2] + s[0][4]) / 2
        txt = " ".join(p[5] for p in s)
        alvo = None
        for b in blocos:
            if min(x1, b["x1"]) - max(x0, b["x0"]) > 0.35 * min(x1 - x0, b["x1"] - b["x0"]) and y > b["y"] + 2:
                alvo = b
        if alvo:
            alvo.update(x0=min(alvo["x0"], x0), x1=max(alvo["x1"], x1), y=y, txt=alvo["txt"] + " " + txt)
        else:
            blocos.append({"x0": x0, "x1": x1, "y": y, "txt": txt})
    for b in blocos:
        b["cx"] = (b["x0"] + b["x1"]) / 2
        b["dias"] = ler_dias(b["txt"])
    return blocos, [((p[1] + p[3]) / 2, x) for p in marcas for x in re.findall(r"[a-e]", p[5])]


def maior_subida(hs):
    m, de = [1] * len(hs), [-1] * len(hs)
    for i in range(len(hs)):
        for j in range(i):
            if hs[j] <= hs[i] and m[j] + 1 > m[i]:
                m[i], de[i] = m[j] + 1, j
    i, r = max(range(len(hs)), key=lambda k: m[k]), []
    while i >= 0:
        r.append(i)
        i = de[i]
    return r[::-1]


def nome_da_fila(li, xs):
    """Nome da localidade: as palavras que não são horas, traços nem a letra P/C (partida/chegada)."""
    ps = [p for p in li["p"] if not eh_hora(p[5]) and p[5] not in TRACO and not re.match(r"^[PC]\.?$", p[5])]
    if not ps:
        return ""
    # só o maior grupo contíguo (evita apanhar texto solto do lado)
    grupos = [[ps[0]]]
    for p in ps[1:]:
        if p[1] - grupos[-1][-1][3] > 14:
            grupos.append([p])
        else:
            grupos[-1].append(p)
    g = max(grupos, key=lambda g: g[-1][3] - g[0][1])
    return " ".join(p[5] for p in g).strip()


def ler_pdf(pdf):
    """{"linha","nome","vigor","viagens":[{sentido, epoca, dias, feriados, notas, paragens:[(nome, min)]}],"avisos":[…]}"""
    linhas = em_linhas(palavras(pdf))
    tudo = "\n".join(li["txt"] for li in linhas)
    m = re.search(r"Linha\s*(?:n\.?º\s*)?(\S+)\s*[-–]\s*(.+)", tudo)
    r = {"linha": m.group(1) if m else "", "nome": re.sub(r"\s+", " ", m.group(2)).strip() if m else "", "viagens": [], "avisos": [], "vigor": ""}
    if m:  # o nome pode continuar na linha seguinte: «(POR NAMORADOS)»
        seg = tudo[m.end():].lstrip("\n").split("\n")[0]
        if re.match(r"^\(.*\)$", seg.strip()) or re.match(r"^\(?POR ", seg.strip()):
            r["nome"] += " " + seg.strip()
    m = re.search(r"VIGORA?\s*(?:A\s*)?PARTIR\s*DE\s*(.+)", tudo, re.I)
    r["vigor"] = m.group(1).strip() if m else ""
    legenda = dict((a, b.strip()) for a, b in re.findall(r"(?:^|\s)\(?([a-e])\)\s*[-–:]?\s*([A-ZÀ-Ú][^\n]*?)(?=\s+[b-e]\)\s*[-–:]?\s*[A-ZÀ-Ú]|\n|$)", tudo))
    r["legenda"] = legenda
    for t in tabelas(linhas):
        epoca = ler_epoca(t["secao"])
        if not epoca:
            r["avisos"].append(f"secção: {t['secao'][:60]!r}")
            continue
        cols = colunas(t["filas"])
        if not cols:
            r["avisos"].append("colunas")
            continue
        nomes = [nome_da_fila(li, None) for li in t["filas"]]
        blocos, marcas = blocos_do_cabecalho(t["cab"], None)
        bons = [b for b in blocos if b["dias"]]
        maus = [b for b in blocos if not b["dias"]]
        if not bons:
            r["avisos"].append(f"dias: {[b['txt'][:50] for b in blocos]}")
            continue
        for g in cols:
            hs = sorted(g["horas"].items())
            hs = [(n, h) for n, h in hs if nomes[n]]
            if len(hs) < 2:
                r["avisos"].append("coluna com menos de duas horas")
                continue
            sobe = sum(1 for a, b in zip(hs, hs[1:]) if b[1] < a[1])
            desce = sum(1 for a, b in zip(hs, hs[1:]) if b[1] > a[1])
            seq = hs if desce >= sobe else hs[::-1]
            if any(b[1] < a[1] for a, b in zip(seq, seq[1:])):
                # uma gralha do operador (08:20 em vez de 18:20): sai essa hora e ficam as outras
                bons_i = maior_subida([h for _, h in seq])
                if len(seq) - len(bons_i) > max(1, len(seq) // 6) or len(bons_i) < 2:
                    r["avisos"].append(f"horas fora de ordem: {[(nomes[n], h // 60, h % 60) for n, h in seq][:4]}")
                    continue
                seq = [seq[i] for i in bons_i]
                r["gralhas"] = r.get("gralhas", 0) + 1
            b = min(bons, key=lambda b: 0 if b["x0"] <= g["cx"] <= b["x1"] else min(abs(b["x0"] - g["cx"]), abs(b["x1"] - g["cx"])))
            letras = set(g["marcas"])
            for x, letra in marcas:
                if abs(x - g["cx"]) < 14:
                    letras.add(letra)
            v = {"epoca": set(epoca), "dias": set(b["dias"]["dias"]), "feriados": b["dias"]["feriados"], "sem_carnaval": True, "sem_pascoa": True,
                 "sem_ascensao": False, "sem_datas": set(), "n_do_mes": b["dias"].get("n_do_mes"), "sem_seg_feriado": b["dias"].get("sem_seg_feriado"), "sentido": "ida" if desce >= sobe else "volta",
                 "marcas": letras, "cab": b["txt"], "secao": t["secao"], "paragens": [(nomes[n], h) for n, h in seq],
                 "fora": [x for x in dict.fromkeys(nomes) if x and x not in {nomes[n] for n, _ in seq}]}
            c = sem_acentos(b["txt"])
            if "agosto" in c:  # coluna só de agosto, ou «excepto … mês de Agosto»
                if re.search(r"excep?to.*agosto", c):
                    v["epoca"].discard("agosto")
                else:
                    v["epoca"] = {"agosto"}
            gerais = " ".join(t["notas"])
            for nota in re.findall(r"(?:Nota ?:|N[aã]o se efec?tua|Excep?to).*?(?=\s[a-e]\)|$)", gerais)[:1]:
                aplicar_nota(v, nota)
            certa = all(aplicar_nota(v, legenda.get(x, "")) for x in sorted(letras))
            if not certa or not v["epoca"] or not v["dias"]:
                r["avisos"].append(f"nota por perceber: {[legenda.get(x) for x in letras]}")
                continue
            r["viagens"].append(v)
        if maus and any(len(b["txt"]) > 6 for b in maus):
            r["avisos"].append(f"cabeçalho por perceber: {[b['txt'][:60] for b in maus if len(b['txt']) > 6]}")
    if not r["viagens"]:
        r["avisos"].append("sem viagens")
    return r


# ---------------------------------------------------------------------------
# GTFS
# ---------------------------------------------------------------------------
PAGINA = "https://www.rodalentejo.pt/"
BASE = "https://www.rodalentejo.pt/XlsHtml/"
UA = "PAROU.PT/1.0 (horarios de transportes; +https://parou.pt)"
LISTA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "rodalentejo_linhas.json")
AGENCIAS = {"E": ("tac_alentejo", "Rodoviária do Alentejo (Alentejo Central)", "00843D"),
            "B": ("aba_alentejo", "Rodoviária do Alentejo (Baixo Alentejo)", "B45309"),
            "P": ("taa_alentejo", "Rodoviária do Alentejo (Alto Alentejo)", "6D28D9"),
            "S": ("ra_litoral", "Rodoviária do Alentejo (Alentejo Litoral)", "0369A1")}
STEPP_DA_LETRA = {"E": 1098, "B": 1046, "P": 1108, "S": 112}
TODOS_STEPP = (1098, 1046, 1108, 112, 24, 102, 1003)
DIAS_GTFS = 90
CAIXA = (37.0, 39.75, -9.3, -6.9)


def descarregar(codigos, pasta, log=print, trabalhadores=4):
    os.makedirs(pasta, exist_ok=True)

    def um(c):
        for n in range(3):
            try:
                with urllib.request.urlopen(urllib.request.Request(f"{BASE}{c}.pdf", headers={"User-Agent": UA}), timeout=40) as r:
                    b = r.read()
                if b[:4] == b"%PDF":
                    f = os.path.join(pasta, f"{c}.pdf")
                    with open(f, "wb") as fo:
                        fo.write(b)
                    return c, f
                return c, None
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    return c, None
                time.sleep(2 * (n + 1))
            except Exception:  # noqa: BLE001
                time.sleep(2 * (n + 1))
        return c, None
    with concurrent.futures.ThreadPoolExecutor(trabalhadores) as ex:
        r = dict(ex.map(um, codigos))
    falta = [c for c, f in r.items() if not f]
    log(f"  rodalentejo: {len(r) - len(falta)} de {len(r)} PDFs{'; sem resposta: ' + ', '.join(falta[:8]) if falta else ''}")
    if len(falta) > len(r) * 0.1:
        raise RuntimeError(f"Rodoviária do Alentejo: faltam {len(falta)} de {len(r)} PDFs")
    return {c: f for c, f in r.items() if f}


def codigo_da_carreira(cod):
    m = re.findall(r"\d+", cod or "")
    return int(m[-1]) % 1000 if m else None


def sequencias(ops):
    """[(operador, número, id, nome, sentido, [[nome,lat,lon]…])] de todas as carreiras dos operadores"""
    r = []
    for op in ops:
        for c in stepp.ler(op)["carreiras"]:
            for sent in ("ida", "volta"):
                if len(c[sent]) > 1:
                    r.append((op, codigo_da_carreira(c["cod"]), c["id"], c["nome"], sent, c[sent], frozenset(f for p in c[sent] for f in stepp.fichas(p[0]))))
    return r


def melhor_percurso(v, todas, cands):
    """O percurso do STePP que apanha mais localidades desta viagem; em empate, o que tem menos paragens a mais."""
    melhor = None
    if len(cands) > 25:  # muitos candidatos: só os que têm mais localidades desta viagem no nome das paragens
        alvo = [frozenset(f for f in stepp.fichas(n) if f != "x") for n in dict.fromkeys(n for n, _ in v["paragens"])]
        notas = []
        for c in cands:
            tem = c[6] if len(c) > 6 else {f for p in c[5] for f in stepp.fichas(p[0])}
            notas.append((sum(1 for a in alvo if a and a <= tem), c))
        notas.sort(key=lambda x: -x[0])
        cands = [c for n, c in notas[:25] if n >= 2]
    for c in cands:
        par, soma = stepp.encaixar(v["paragens"], c[5])
        if len(par) < 2:
            continue
        ids = sorted(par)
        a_mais = par[ids[-1]] - par[ids[0]] + 1 - len(par)
        fora = sum(1 for j in range(par[ids[0]] + 1, par[ids[-1]]) if any(stepp.semelhanca(f, c[5][j][0]) >= 0.7 for f in v["fora"]))
        nota = (round(soma, 1), -fora, -a_mais * 0.001)
        if melhor is None or nota > melhor[0]:
            melhor = (nota, c, par)
    return melhor


def converter(pdfs, hoje=None, log=print, lugares=None, locais=None):
    import tuba_barcelos
    hoje = hoje or datetime.date.today()
    datas = [hoje + datetime.timedelta(days=n) for n in range(-1, DIAS_GTFS)]
    seqs = sequencias(TODOS_STEPP)
    por_num = collections.defaultdict(list)
    for x in seqs:
        por_num[(x[0], x[1])].append(x)
    indice = stepp.Indice([x[5] for x in seqs], lugares if lugares is not None else stepp.lugares_osm(),
                          locais if locais is not None else stepp.locais_parou(), CAIXA)
    m = stepp.Montador("ra", [(a, n) for a, n, _ in AGENCIAS.values()], PAGINA)
    rel = collections.Counter()
    problemas = []
    for cod, f in sorted(pdfs.items()):
        try:
            r = ler_pdf(f)
        except Exception as e:  # noqa: BLE001
            problemas.append((cod, repr(e)[:80]))
            continue
        ag, _, cor = AGENCIAS[cod[0]]
        num = int(re.search(r"\d+", cod).group(0))
        curto = re.sub(r"[^0-9A-Za-z]", "", r["linha"]) or str(num)
        proprios = por_num.get((STEPP_DA_LETRA[cod[0]], num)) or por_num.get((STEPP_DA_LETRA[cod[0]], num % 100)) if cod[0] == "B" else por_num.get((STEPP_DA_LETRA[cod[0]], num))
        proprios = proprios or []
        cache = {}
        for v in r["viagens"]:
            rel["lidas"] += 1
            dias = [d for d in datas if anda(v, d, tuba_barcelos.dia_de_aulas, tuba_barcelos.feriado)]
            if not dias:
                rel["fora da época"] += 1
                continue
            ch = (tuple(n for n, _ in v["paragens"]), tuple(v["fora"]))
            if ch not in cache:
                b = melhor_percurso(v, seqs, proprios)
                if not b or len(b[2]) < max(2, 0.7 * len(v["paragens"])):
                    nomes = [stepp.fichas(n) for n in (v["paragens"][0][0], v["paragens"][-1][0])]
                    outros = [c for c in seqs if c not in proprios and any(set(nomes[0]) & set(stepp.fichas(p[0])) for p in c[5])]
                    b2 = melhor_percurso(v, seqs, outros)
                    if b2 and (not b or b2[0][0] > b[0][0] + 0.5):
                        b = b2
                cache[ch] = b
            b = cache[ch]
            par = stepp.encaixar(v["paragens"], b[1][5])[0] if b else {}  # as horas mudam de viagem para viagem
            if len(par) < max(2, 0.5 * len(v["paragens"])):
                par = {}  # um percurso com metade das localidades pode ser de outra terra com nomes iguais
            paragens = stepp.completar(v["paragens"], b[1][5], par, v["fora"]) if par else []
            if len(par) < len(v["paragens"]):
                certas = {i: tuple(b[1][5][j]) for i, j in par.items()}
                todas = stepp.colocar(v["paragens"], certas, indice)
                novas = {i: x for i, x in todas.items() if i not in par}
                rel["localidades pelo índice"] += len(novas)
                for i, (nome, lat, lon) in novas.items():
                    paragens.append((nome, lat, lon, v["paragens"][i][1], True))
                paragens = stepp.ordenar(paragens, v["paragens"], {**certas, **novas})
                sem = [n for i, (n, _) in enumerate(v["paragens"]) if i not in todas]
                if sem:
                    rel["localidades sem lugar"] += len(sem)
                    problemas.append((cod, "sem lugar", sem))
                par = todas
            if len(paragens) < 2:
                rel["sem percurso"] += 1
                problemas.append((cod, "sem percurso", [n for n, _ in v["paragens"]][:5]))
                continue
            paragens = stepp.tirar_desvios(paragens)
            if any(stepp.metros(x[1:3], y[1:3]) / 1000 > (y[3] - x[3] + 1.5) / 60 * 110 + 1.5 for x, y in zip(paragens, paragens[1:])):
                rel["salto impossível"] += 1
                problemas.append((cod, "salto impossível", [n for n, _ in v["paragens"]][:4]))
                continue
            ids = sorted(par)
            if ids[0] != 0 or ids[-1] != len(v["paragens"]) - 1:
                rel["pontas cortadas"] += 1
            rid = m.linha(cod, curto, r["nome"].title() if r["nome"].isupper() else r["nome"], ag, cor)
            if m.viagem(rid, dias, paragens, destino=v["paragens"][ids[-1]][0], sentido=0 if v["sentido"] == "ida" else 1):
                rel["viagens"] += 1
    rel["linhas"] = len(m.routes)
    rel["paragens"] = len(m.stops)
    log(f"  rodalentejo: {dict(rel)}")
    return m.zip("a partir dos horários em PDF da Rodoviária do Alentejo"), rel, problemas


def descarregar_e_converter(log=print, hoje=None):
    codigos = json.load(open(LISTA, encoding="utf-8"))
    with tempfile.TemporaryDirectory() as pasta:
        corpo, rel, _ = converter(descarregar(codigos, pasta, log=log), hoje=hoje, log=log)
    if rel["linhas"] < 90 or rel["viagens"] < 600:
        raise RuntimeError(f"Rodoviária do Alentejo: horário incompleto ({dict(rel)})")
    return corpo


if __name__ == "__main__":
    for f in sys.argv[1:]:
        x = ler_pdf(f)
        print(f, x["linha"], x["nome"], "|", x["vigor"], "| viagens", len(x["viagens"]), "| avisos", x["avisos"], x["legenda"])
        c = collections.Counter((tuple(sorted(v["epoca"])), tuple(sorted(v["dias"])), v["sentido"], tuple(sorted(v["marcas"]))) for v in x["viagens"])
        for k, n in c.items():
            print("   ", n, *k)
