#!/usr/bin/env python3
"""Transdev (Beira Baixa, Beiras e Serra da Estrela, Douro e Alto Minho): um PDF por carreira em transdev.pt/horarios/<região> -> GTFS.

Cada PDF tem uma ou mais tabelas com o nome das paragens à esquerda e a hora em cada uma; por cima o título («Dias úteis», «2ª feira»,
«Sábados») e por baixo um código por coluna («E», «246FE», «XJA»), explicado na legenda («246E Escolar - Segundas, Quartas e Sextas»).
As coordenadas vêm do registo do Estado (STePP), com o OpenStreetMap e a base de locais da PAROU a completar.
As viagens de dias de mercado ou de feira ficam de fora quando o dia não é fixo: o PDF não diz as datas.
Juntas a 30/12/2026: eram 29 concelhos sem nenhum autocarro local na PAROU."""
import collections
import datetime
import html
import json
import os
import re
import sys
import tempfile
import time
import urllib.parse

import stepp
from barraqueiro_oeste import _get
from rodalentejo import em_linhas, melhor_percurso, palavras, sequencias  # noqa: F401
from rodest import CODIGO, _mais_perto, circula, meio, minutos, sem_acentos, tabelas  # noqa: F401

SITE = "https://www.transdev.pt"
DIAS_GTFS = 45
REDES = {
    "beira_baixa": {"pagina": "beira-baixa", "nome": "Transdev Beira Baixa", "caixa": (39.45, 40.6, -8.3, -6.7), "stepp": [1097, 1096, 66], "minimo": (14, 60)},
    "beiras": {"pagina": "beiras-serra-estrela", "nome": "Transdev Beiras e Serra da Estrela", "caixa": (39.8, 41.35, -7.9, -6.7), "stepp": [1097, 1107, 91, 66], "minimo": (35, 170)},
    "douro": {"pagina": "douro", "nome": "Transdev Douro", "caixa": (40.6, 41.6, -8.2, -6.9), "stepp": [91, 1097, 66], "minimo": (30, 150)},
    "alto_minho": {"pagina": "alto-minho", "nome": "Transdev Alto Minho", "caixa": (41.3, 42.2, -8.95, -8.0), "stepp": [66, 3, 46, 73], "minimo": (5, 15)},
}
COR = "E2001A"
CODIGO_T = re.compile(r"\d{1,5}[A-Z]{0,4}|\d[A]\d[A-Z]{0,2}|[A-Z]{1,5}")
NOMES_DIAS = {"segunda": 0, "terca": 1, "quarta": 2, "quinta": 3, "sexta": 4}


def dias_do_titulo(txt):
    """«Dias úteis», «2ª feira», «6.as feiras», «2ª a 6ª feira», «Sábados», «Todos os dias» -> {"dias", "feriados"}; None se não for título"""
    t = re.sub(r"\s+", " ", sem_acentos(txt)).strip()
    if re.search(r"ligacao|vigor|nota:|realiza-se|escolar", t):
        return None
    if re.search(r"todos os dias", t):
        return {"dias": set(range(7)), "feriados": True}
    if re.search(r"dias uteis|2[ªa] a 6[ªa]", t):
        return {"dias": {0, 1, 2, 3, 4}, "feriados": False}
    d = {int(x) - 2 for x in re.findall(r"\b([2-6])\.? ?[ªa]s? ?(?=feira|,|e )", t)}
    d |= {5} if re.search(r"\bsabados?\b", t) else set()
    d |= {6} if re.search(r"\bdomingos?\b", t) else set()
    if not d:
        return None
    return {"dias": d, "feriados": bool(re.search(r"\bferiados?\b", t)) or d == {6}}


def ler_codigo(cod, leg):
    """«246E» -> {"epoca": "aulas", "dias": {0, 2, 4}}. None se for um dia de mercado, de feira ou um evento (o PDF não diz as datas)."""
    if re.fullmatch(r"(E|FE)?MT", cod) and "trancoso" in sem_acentos(leg.get(cod, "")):  # os PDFs da 4021 e da 4032 dizem que o mercado de Trancoso é às «6.as feiras»
        return {"epoca": {"E": "aulas", "FE": "ferias", "": "ano"}[cod[:-2]], "dias": {4}}
    m = re.fullmatch(r"(\d*)(A(?=\d))?(\d*)(E|FE|XJA|XA|A|V)?", cod)
    if not m or not cod:
        return None
    n, faixa, n2, ep = m.groups()
    dias = {int(x) - 2 for x in n + n2 if "2" <= x <= "6"}
    if faixa:
        dias = set(range(int(n) - 2, int(n2) - 1))
    if len(dias) != (int(n2) - int(n) + 1 if faixa else len(n + n2)):
        return None
    t = sem_acentos(leg.get(cod, ""))
    if "feira em" in t or "mercado" in t or "dia de feira" in t or "ultima" in t:
        return None
    ditos = {k for nome, k in NOMES_DIAS.items() if re.search(rf"\b{nome}s?\b", t)}
    x = re.search(r"\b(segunda|terca|quarta|quinta)s? a (terca|quarta|quinta|sexta)s?\b", t)
    if x:
        dias = ditos = set(range(NOMES_DIAS[x.group(1)], NOMES_DIAS[x.group(2)] + 1))
    if ditos and not faixa and ditos != dias:
        raise ValueError(f"o código {cod} não diz o mesmo que a legenda «{leg[cod]}»")
    r = {"epoca": {"E": "aulas", "FE": "ferias"}.get(ep, "ano")}
    if dias:
        r["dias"] = dias
    r.update({"XJA": {"sem_meses": {7, 8}}, "XA": {"sem_meses": {8}}, "A": {"so_meses": {8}}, "V": {"so_meses": {7, 8}}}.get(ep, {}))
    return r


INICIO = re.compile(r"(?:Escolar|Férias|Exceto|Dia|Segundas?|Terças?|Quartas?|Quintas?|Sextas?|Agosto|Verão|Apenas)$")


def legenda(ls):
    """{código: texto}: «E Escolar 4E Escolar - Quartas FE Férias Escolares» tem três, às vezes todas na mesma linha"""
    r = {}
    for li in ls:
        ps, atual = [p[5].rstrip(",") if p[5].rstrip(",").isupper() else p[5] for p in li["p"]], None
        for k, p in enumerate(ps):
            if k + 1 < len(ps) and INICIO.match(ps[k + 1].rstrip(",")) and CODIGO_T.fullmatch(p):
                atual = p
                r.setdefault(atual, [])
            elif atual is not None:
                r[atual].append(p)
    return {k: " ".join(v) for k, v in r.items()}


def juntar_partes(ts):
    """Uma tabela partida a meio (um resto do texto da margem entre duas linhas) volta a ser uma só: mesmas colunas, sem título no meio"""
    r = []
    for t in sorted(ts, key=lambda t: (t["pag"], t["lado"], t["y0"])):
        a = r[-1] if r else None
        if a and (a["pag"], a["lado"]) == (t["pag"], t["lado"]) and 0 < t["y0"] - a["y1"] < 4.5 * a["alt"] and t["cols"] and a["cols"]:
            entre = [" ".join(p[5] for p in ps) for y, ps in t["cab"] if a["y1"] + 2 < y < t["y0"] - 2]
            longe = [min(abs(x - y) for y in a["cols"]) for x in t["cols"]]
            if not any(dias_do_titulo(x) or re.fullmatch(r"(?:\d{0,5}[A-Z]{1,3} ?)+", x) for x in entre if x) and max(longe) < 0.4 * a["passo"]:
                onde = {k: min(range(len(a["cols"])), key=lambda i: abs(a["cols"][i] - x)) for k, x in enumerate(t["cols"])}
                a["linhas"] += [(n, {onde[k]: v for k, v in h.items()}) for n, h in t["linhas"]]
                a["y1"] = t["y1"]
                continue
        r.append(dict(t))
    return r


def sem_gralhas(par):
    """Uma hora trocada no PDF («18:24» entre 18:40 e 18:45) sai; se houver mais, a coluna não se aproveita (None)"""
    fora = [i for i in range(len(par)) if (i and par[i][1] < par[i - 1][1]) or (i + 1 < len(par) and par[i][1] > par[i + 1][1])]
    for i in fora:
        resto = par[:i] + par[i + 1:]
        if all(a[1] <= b[1] for a, b in zip(resto, resto[1:])):
            return resto
    return par if not fora else None


def ler_pdf(pdf):
    """{"viagens": [...], "avisos": [...]}"""
    # o texto ao alto da margem («Em vigor a partir de…») não é da tabela; o hífen dos nomes («TRAVANCA - CENTRO») não é o traço de «não pára»
    ps = palavras(pdf)
    ao_alto = [p for p in ps if len(p[5]) > 2 and p[4] - p[2] > 1.2 * (p[3] - p[1])]
    ps = [p for p in ps if p not in ao_alto and not any(q[0] == p[0] and abs(p[1] - q[1]) < 5 and p[3] < q[3] + 14 for q in ao_alto)]
    ultima = {}  # a hora mais à direita de cada linha: o que vem depois, em minúsculas, são restos do texto da margem
    for p in ps:
        if minutos(p[5]) is not None:
            ultima.setdefault(p[0], []).append(p)
    ps = [p for p in ps if not (re.search(r"[a-zà-ú]{3}", p[5]) and any(abs(q[2] - p[2]) < 5 for q in ultima.get(p[0], [])) and p[1] > max(q[3] for q in ultima[p[0]] if abs(q[2] - p[2]) < 5))]
    ts, ls = tabelas(pdf, [(*p[:5], "\u2010" if p[5] == "-" else p[5]) for p in ps])
    for t in ts:
        t["linhas"] = [(n.replace("\u2010", "-"), h) for n, h in t["linhas"]]
    ts = juntar_partes(ts)
    leg, avisos, viagens = legenda(ls), [], []
    for t in ts:
        if len(t["linhas"]) < 2 or not t["cols"]:
            continue
        dentro_x = t["cols"][0] - 260, t["cols"][-1] + 60
        # o título é o mais perto por cima, do lado desta tabela
        tit = None
        for y, ps in sorted(t["cab"], key=lambda x: -x[0]):
            if y >= t["y0"] - 0.3 * t["alt"] or y < t["y0"] - 12 * t["alt"]:
                continue
            grupos, ant = [], None
            for p in ps:
                if ant is not None and p[1] - ant < 14:
                    grupos[-1].append(p)
                else:
                    grupos.append([p])
                ant = p[3]
            cands = [(abs((g[0][1] + g[-1][3]) / 2 - (t["cols"][0] + t["cols"][-1]) / 2), d) for g in grupos for d in [dias_do_titulo(" ".join(p[5] for p in g))]
                     if d and dentro_x[0] <= (g[0][1] + g[-1][3]) / 2 <= dentro_x[1] + 200]
            if cands:
                tit = min(cands, key=lambda c: c[0])[1]
                break
        if not tit:
            avisos.append(f"tabela sem dias ({t['linhas'][0][0]})")
            continue
        # códigos por baixo (ou por cima) da tabela, alinhados com as colunas
        cods = {}
        for y, ps in t["cab"]:
            if not (t["y1"] + 0.3 * t["alt"] < y <= t["y1"] + 2.6 * t["alt"] or t["y0"] - 1.9 * t["alt"] <= y < t["y0"] - 0.3 * t["alt"]):
                continue
            if any(len(p[5]) > 6 or not CODIGO_T.fullmatch(p[5]) for p in ps if p[1] > t["cols"][0] - 22 and p[3] < t["cols"][-1] + 30):
                continue
            for p in ps:
                i = _mais_perto(t["cols"], meio(p), max(9, t["passo"] * 0.45))
                if i is not None and CODIGO_T.fullmatch(p[5]) and p[1] > t["cols"][0] - 22:
                    cods.setdefault(i, []).append(p[5])
        # «3 / 6FE / A» uns por cima dos outros é o «3A6FE» da legenda
        cods = {i: next((k for k in leg if k in v), None) or next((k for k in leg if sorted(k) == sorted("".join(v))), v[0]) for i, v in cods.items()}
        t["cods"] = cods
        for c in range(len(t["cols"])):
            par, fora, ant, virou = [], [], -1, 0
            for nome, h in t["linhas"]:
                v = h.get(c, "vazio")
                if isinstance(v, int):
                    v += virou
                    if v < ant - 600:
                        virou += 1440
                        v += 1440
                    par.append((nome, v))
                    ant = v
                elif v is None:
                    fora.append(nome)
            par = sem_gralhas(par)
            if par is None:
                avisos.append(f"horas a descer na coluna {c + 1} de {t['linhas'][0][0]}")
                continue
            if len(par) < 2:
                continue
            v = {"dias": set(tit["dias"]), "feriados": tit["feriados"], "epoca": "ano", "sem": set(), "sem_mes": None}
            if c in cods and leg and cods[c] not in leg and not re.fullmatch(r"[2-6]*F?E", cods[c]):
                avisos.append(f"código fora da legenda: {cods[c]}")
                continue
            if c in cods:
                r = ler_codigo(cods[c], leg)
                if r is None:
                    avisos.append(f"dia sem data: {cods[c]} ({leg.get(cods[c], 'sem legenda')})")
                    continue
                v["epoca"] = r["epoca"]
                v["sem_meses"], v["so_meses"] = r.get("sem_meses"), r.get("so_meses")
                if "dias" in r:
                    v["dias"] = r["dias"]
            viagens.append({**v, "paragens": par, "fora": fora, "tabela": t["linhas"][0][0], "cod": cods.get(c)})
    # códigos da legenda que não se encontraram em nenhuma coluna: a tabela pode estar cortada, e um «E» perdido punha a viagem nas férias
    perdidos = set(leg) - {x for t in ts for x in t.get("cods", {}).values()}
    if perdidos:
        avisos.append(f"códigos por encontrar: {sorted(perdidos)}")
    # o sentido: a ordem das paragens na viagem mais comprida é a ida
    if viagens:
        ref = [n for n, _ in max(viagens, key=lambda v: len(v["paragens"]))["paragens"]]
        for v in viagens:
            ps = [ref.index(n) for n, _ in v["paragens"] if n in ref]
            v["sentido"] = 0 if sum(1 if b > a else -1 for a, b in zip(ps, ps[1:])) >= 0 else 1
    return {"viagens": viagens, "avisos": avisos}


def anda(v, d, aulas, feriado):
    if v.get("sem_meses") and d.month in v["sem_meses"] or v.get("so_meses") and d.month not in v["so_meses"]:
        return False
    return circula(v, d, aulas, feriado)


# ---------------------------------------------------------------------------
# GTFS
# ---------------------------------------------------------------------------
def ligacoes(rede):
    """[(número, nome, url)] da página da região; os serviços SIM (circuitos a pedido) não têm número e ficam de fora"""
    h = _get(f"{SITE}/horarios/{REDES[rede]['pagina']}").decode("utf-8", "replace")
    r = []
    for b in re.split(r'<div class="carreira">', h)[1:]:
        n, p = re.search(r'numero-carreira">([^<]*)<', b), re.search(r'class="percurso">([\s\S]*?)</div>', b)
        a = re.search(r'href="([^"]+)"[^>]*>\s*Ver', b)
        if a and p:
            nome = re.sub(r"\s+", " ", html.unescape(re.sub("<[^>]+>", " ", p.group(1)))).strip()
            r.append((n.group(1).strip() if n else "", re.sub(r"\s+-\s+", " – ", nome), urllib.parse.urljoin(SITE, a.group(1))))
    return r


def descarregar(rede, pasta, log=print):
    fs = []
    for k, (n, nome, u) in enumerate(ligacoes(rede)):
        try:
            if k:
                time.sleep(0.6)
            b = _get(u)
            if b.lstrip()[:5] != b"%PDF-":
                raise ValueError("não é um PDF")
            f = os.path.join(pasta, f"{k}.pdf")
            with open(f, "wb") as fh:
                fh.write(b)
            fs.append((n, nome, f))
        except Exception as e:  # noqa: BLE001
            log(f"  transdev {rede}: {n} {nome}: {e}")
    return fs


def colocar(v, seqs, proprios, indice, cache, rel, problemas, linha):
    """[(nome, lat, lon, minutos, certa)] da viagem: percurso do STePP mais parecido, e o índice para as paragens que faltarem"""
    ch = (linha, tuple(a for a, _ in v["paragens"]), tuple(v["fora"]))
    if ch not in cache:
        b = melhor_percurso(v, seqs, proprios) if proprios else None
        if not b or len(b[2]) < max(2, 0.7 * len(v["paragens"])):
            ps = v["paragens"]
            alvo = {x for a in (ps[0][0], ps[-1][0], ps[len(ps) // 2][0]) for x in stepp.fichas(a) if x != "x"}
            b2 = melhor_percurso(v, seqs, [c for c in seqs if c not in proprios and alvo & c[6]])
            if b2 and (not b or b2[0][0] > b[0][0] + 0.5):
                b = b2
        cache[ch] = b
    b = cache[ch]
    par = stepp.encaixar(v["paragens"], b[1][5])[0] if b else {}
    if len(par) < max(2, 0.5 * len(v["paragens"])):
        par = {}
    paragens = stepp.completar(v["paragens"], b[1][5], par, v["fora"]) if par else []
    certas = {i: tuple(b[1][5][j]) for i, j in par.items()}
    rel["paragens certas"] += len(certas)
    if len(par) < len(v["paragens"]):
        todas = stepp.colocar(v["paragens"], certas, indice)
        novas = {i: x for i, x in todas.items() if i not in par}
        rel["pelo índice"] += len(novas)
        paragens += [(nome, lat, lon, v["paragens"][i][1], True) for i, (nome, lat, lon) in novas.items()]
        paragens = stepp.ordenar(paragens, v["paragens"], {**certas, **novas})
        sem = [a for i, (a, _) in enumerate(v["paragens"]) if i not in todas]
        if sem:
            rel["sem lugar"] += len(sem)
            problemas.append((linha, "sem lugar", sem))
    paragens = stepp.tirar_desvios(paragens)
    if len(paragens) < 2 or len({p[:3] for p in paragens}) < 2:
        problemas.append((linha, "sem percurso", [a for a, _ in v["paragens"]][:4]))
        return None
    if any(stepp.metros(x[1:3], y[1:3]) / 1000 > (y[3] - x[3] + 1.5) / 60 * 110 + 1.5 for x, y in zip(paragens, paragens[1:])):
        problemas.append((linha, "salto impossível", [a for a, _ in v["paragens"]][:4]))
        return None
    return paragens


def converter(rede, fs, hoje=None, log=print, lugares=None, locais=None):
    import tuba_barcelos
    c = REDES[rede]
    hoje = hoje or datetime.date.today()
    datas = [hoje + datetime.timedelta(days=n) for n in range(-1, DIAS_GTFS)]
    seqs = sequencias(c["stepp"])
    por_num = collections.defaultdict(list)
    for x in seqs:
        por_num[str(x[1])].append(x)
    a, b, lo, hi = c["caixa"]
    seqs = [x for x in seqs if any(a < p[1] < b and lo < p[2] < hi for p in x[5])]
    indice = stepp.Indice([x[5] for x in seqs], lugares if lugares is not None else stepp.lugares_osm(), locais if locais is not None else stepp.locais_parou(), c["caixa"])
    m = stepp.Montador(f"td_{rede}", [(f"transdev_{rede}", c["nome"])], f"{SITE}/horarios/{c['pagina']}")
    rel, problemas = collections.Counter(), []
    for num, nome, f in fs:
        if not num and not re.search(" – ", nome):  # serviços a pedido (SIM)
            continue
        if "Braga – Viana" in nome:  # PDF de 2023; a CIM Alto Minho tem o de 2025 (altominho.py)
            continue
        try:
            r = ler_pdf(f)
        except Exception as e:  # noqa: BLE001
            problemas.append((num, "PDF não lido", repr(e)[:90]))
            continue
        problemas += [(num, x) for x in r["avisos"]]
        rel["PDFs"] += 1
        cache = {}
        linha = num or re.sub(r"[^a-z]+", "_", sem_acentos(nome))[:30]
        for v in r["viagens"]:
            rel["lidas"] += 1
            dias = [d for d in datas if anda(v, d, tuba_barcelos.dia_de_aulas, tuba_barcelos.feriado)]
            if not dias:
                rel["fora da época"] += 1
                continue
            ps = colocar(v, seqs, por_num.get(str(int(num)) if num.isdigit() else "?", []), indice, cache, rel, problemas, linha)
            if not ps:
                rel["fora"] += 1
                continue
            rid = m.linha(linha, num or "TD", nome, f"transdev_{rede}", COR)
            if m.viagem(rid, dias, ps, destino=stepp.nome_bonito(v["paragens"][-1][0]), sentido=v["sentido"]):
                rel["viagens"] += 1
    rel["linhas"], rel["paragens"] = len({t["route_id"] for t in m.trips}), len(m.stops)
    log(f"  transdev {rede}: {dict(rel)}")
    return m.zip(f"a partir dos horários em PDF da {c['nome']}"), rel, problemas


def descarregar_e_converter(rede, log=print, hoje=None):
    with tempfile.TemporaryDirectory() as pasta:
        z, rel, pr = converter(rede, descarregar(rede, pasta, log=log), hoje=hoje, log=log)
    c = collections.Counter(p[1].split(":")[0] for p in pr)
    if c:
        log(f"  transdev {rede}: por resolver {dict(c)}")
    if rel["linhas"] < REDES[rede]["minimo"][0] or rel["viagens"] < REDES[rede]["minimo"][1]:
        raise RuntimeError(f"{REDES[rede]['nome']}: horário incompleto ({dict(rel)})")
    return z


if __name__ == "__main__" and sys.argv[1] == "ler":
    for f in sys.argv[2:]:
        r = ler_pdf(f)
        print(os.path.basename(f), len(r["viagens"]), r["avisos"])
        for v in r["viagens"]:
            print("  ", v["sentido"], v["cod"], sorted(v["dias"]), v["epoca"], len(v["paragens"]), v["paragens"][0], v["paragens"][-1])
if __name__ == "__main__" and sys.argv[1] == "gtfs":
    # python transdev_pdf.py gtfs <pasta com lista.json> <saida-prefixo> [lugares-osm.json]
    lista = json.load(open(os.path.join(sys.argv[2], "lista.json"), encoding="utf-8"))
    for rede, c in REDES.items():
        fs = [(n, re.sub(r"\s+-\s+", " – ", nome), os.path.join(sys.argv[2], f"{reg}__{re.search(r'/media/([0-9]+)', u).group(1)}.pdf")) for reg, n, nome, u in lista if reg == c["pagina"]]
        z, rel, pr = converter(rede, fs, lugares=json.load(open(sys.argv[4])) if len(sys.argv) > 4 else None)
        open(f"{sys.argv[3]}_{rede}.zip", "wb").write(z)
        for x in pr:
            print("  ", rede, x)
