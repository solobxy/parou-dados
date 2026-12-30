#!/usr/bin/env python3
"""MEIO (Médio Tejo): todas as linhas urbanas e interurbanas dos 13 concelhos, do livro de horários em PDF da RMTejo
(https://www.meiomt.pt/, «Oferta-RMTejo_Meio.pdf», uma linha por página). Cada coluna é uma viagem, com um código por cima:
época (A anual, E escolar, FE férias escolares, V5/VIE verão) e dias (U úteis, S sábados, DF domingos e feriados, 46 quartas e
sextas…). As paragens têm a hora certa em cada uma; as coordenadas vêm do STePP (stepp.py)."""
import collections
import datetime
import json
import re
import sys
import tempfile
import urllib.request

import stepp
from rodalentejo import em_linhas, eh_hora, maior_subida, minutos, palavras, segunda_pascoa, sem_acentos, sequencias, melhor_percurso, TRACO

PAGINA = "https://www.meiomt.pt/"
UA = "PAROU.PT/1.0 (horarios de transportes; +https://parou.pt)"
OPERADORES = (1032, 102, 24, 1096, 37)
DIAS_GTFS = 90
CAIXA = (39.15, 40.1, -9.1, -7.6)  # Médio Tejo e as pontas das linhas (Leiria, Nazaré, Santarém, Ponte de Sor, Oleiros)
EPOCAS = {"A", "E", "FE", "V5", "VIE", "AX5"}
COR = {"abrantes": "1F8A70", "tomar": "B4232A", "tufo": "0B63A5"}
# Avisos da RMTejo de 16/12/2026: a 24 e 31 de dezembro não se fazem estes horários (linha, partida)
VESPERA_FORA = {("1002", 19 * 60 + 10), ("1095", 19 * 60 + 10), ("1100", 19 * 60), ("1083", 19 * 60), ("2221", 22 * 60 + 40), ("2221", 24 * 60 + 5),
              ("2221", 19 * 60 + 20), ("2221", 19 * 60 + 55)}
# a 25/12 e 1/1 só anda a carreira V. N. Barquinha – Alcanena das 22:40 e das 00:05
SO_NO_ANO_NOVO = {("2221", 22 * 60 + 40), ("2221", 24 * 60 + 5)}


def dias_do_codigo(cod):
    """«U», «46», «DF», «SFXD»… -> função(data, feriado) ou None"""
    c = cod.upper()
    fixos = {
        "U": lambda d, f: d.weekday() < 5 and not f, "S": lambda d, f: d.weekday() == 5 and not f, "DF": lambda d, f: d.weekday() == 6 or f,
        "D": lambda d, f: d.weekday() == 6 and not f, "TD": lambda d, f: d.weekday() == 6,
        "TSE6F": lambda d, f: d.weekday() == 5 or (d.weekday() == 4 and f), "SFXD": lambda d, f: (d.weekday() == 5 or f) and d.weekday() != 6,
        "DFXN": lambda d, f: (d.weekday() == 6 or f) and (d.month, d.day) not in ((12, 25), (1, 1)), "TS": lambda d, f: d.weekday() == 5,
        "T": lambda d, f: True, "TD+F": lambda d, f: d.weekday() == 6 or f}
    if c in fixos:
        return fixos[c]
    if re.fullmatch(r"[2-7]+", c):
        dias = {int(x) - 2 for x in c}
        return lambda d, f: d.weekday() in dias and not f
    return None


def na_epoca(ep, d, aulas):
    if ep == "A":
        return True
    if ep == "E":
        return aulas(d)
    if ep == "FE":
        return not aulas(d)
    if ep in ("V5", "VIE"):
        ini = datetime.date(d.year, 6, 28) if ep == "V5" else datetime.date(d.year, 7, 1)
        return ini <= d <= datetime.date(d.year, 9, 15) and not aulas(d)
    if ep == "AX5":  # exceto julho, agosto e férias escolares de Natal
        return d.month not in (7, 8) and (aulas(d) or d.month not in (12, 1))
    return False


def ler_pagina(linhas):
    """-> (número, nome, [ {sentido, ep, dias, paragens, fora} ], avisos)"""
    if not linhas:
        return None
    m = re.match(r"^(\d{1,5})\s+(.+)$", linhas[0]["txt"])
    if not m:
        return None
    num, nome = m.group(1), m.group(2).strip()
    avisos, viagens = [], []
    # Cada bloco começa na linha das épocas (com «IDA»/«VOLTA» ou sem nada), seguida da linha dos dias
    ini = []
    for i in range(1, len(linhas) - 1):
        ep = [p for p in linhas[i]["p"] if p[5] in EPOCAS and not (p[5] == "E" and "FERIADOS" in linhas[i]["txt"] and p[1] < linhas[i]["p"][-1][1] * 0.4)]
        di = [p for p in linhas[i + 1]["p"] if dias_do_codigo(p[5])]
        resto = [p[5] for p in linhas[i]["p"] if p[5] not in EPOCAS]
        if ep and len(di) >= len(ep) and not any(eh_hora(p[5]) for p in linhas[i]["p"]) and all(r.upper() in ("IDA", "VOLTA", "CIRCULAR", "DIAS", "ÚTEIS", "FINS", "DE", "SEMANA", "E", "FERIADOS", "SÁBADOS", "DOMINGOS") for r in resto):
            ini.append(i)
    for k, i in enumerate(ini):
        fim = ini[k + 1] if k + 1 < len(ini) else len(linhas)
        sentido = "volta" if re.search(r"\bVOLTA\b", linhas[i]["txt"]) else "ida"
        x_fer = max([p[3] for p in linhas[i]["p"] if len(p[5]) > 3] or [0])
        cols = [{"x": (p[1] + p[3]) / 2, "ep": p[5]} for p in linhas[i]["p"] if p[5] in EPOCAS and p[1] >= x_fer]
        for c in cols:
            d = [p for p in linhas[i + 1]["p"] if dias_do_codigo(p[5]) and abs((p[1] + p[3]) / 2 - c["x"]) < 9]
            c["di"] = d[0][5] if len(d) == 1 else None
            c["t"] = []
        x_min = min(c["x"] for c in cols) - 14
        filas = []
        bloco = linhas[i + 2:fim]
        for nl, li in enumerate(bloco):
            if "|" in li["txt"] or re.match(r"^(Em vigor|Horário|Nota|\*)", li["txt"]):
                continue
            nome_p = " ".join(p[5] for p in li["p"] if (p[1] + p[3]) / 2 < x_min and not eh_hora(p[5]) and p[5] not in TRACO)
            horas = [p for p in li["p"] if eh_hora(p[5])]
            chega = re.match(r"^(?:(.*) )?([CP])$", nome_p)
            if chega:  # paragem com chegada (C) e partida (P): o nome está na linha do meio
                viz = [bloco[x]["txt"] for x in ((nl + 1, nl + 2) if chega.group(2) == "C" else (nl - 1, nl - 2)) if 0 <= x < len(bloco) and not any(eh_hora(p[5]) for p in bloco[x]["p"])]
                nome_p = chega.group(1) or (viz[0] if viz else "")
            if not nome_p or not (horas or any(p[5] in TRACO for p in li["p"])):
                continue
            filas.append(nome_p)
            for p in horas:
                x = (p[1] + p[3]) / 2
                c = min(cols, key=lambda c: abs(c["x"] - x))
                if abs(c["x"] - x) > 9:
                    avisos.append(f"hora sem coluna: {p[5]}")
                    continue
                c["t"].append((len(filas) - 1, nome_p, minutos(p[5])))
        for c in cols:
            if not c["di"]:
                avisos.append("coluna sem dias")
                continue
            seq = []
            for n, nm, h in c["t"]:
                if (not seq and h < 180) or (seq and h < seq[-1][2] - 12 * 60):
                    h += 1440  # a volta das 00:05 é do mesmo dia de serviço da ida das 22:40
                seq.append((n, nm, h))
            if len(seq) < 2:
                continue
            if any(b[2] < a[2] for a, b in zip(seq, seq[1:])):
                bons = maior_subida([h for _, _, h in seq])
                if len(seq) - len(bons) > max(2, len(seq) // 8):
                    avisos.append(f"horas fora de ordem ({c['ep']}-{c['di']}, {seq[0]})")
                    continue
                seq = [seq[j] for j in bons]
            usados = {n for n, _, _ in seq}
            viagens.append({"sentido": sentido, "ep": c["ep"], "di": c["di"], "paragens": [(nm, h) for _, nm, h in seq],
                            "fora": [f for n, f in enumerate(filas) if n not in usados and f not in {nm for _, nm, _ in seq}]})
    if not viagens:
        avisos.append("sem viagens")
    return num, nome, viagens, avisos


def ler_livro(pdf):
    pag = collections.defaultdict(list)
    for p in palavras(pdf):
        pag[p[0]].append(p)
    return [r for n in sorted(pag) for r in [ler_pagina(em_linhas(pag[n]))] if r]


def circula(num, v, d, aulas, feriado):
    f = feriado(d)
    if (d.month, d.day) in ((12, 25), (1, 1)):
        return (num, v["paragens"][0][1]) in SO_NO_ANO_NOVO and v["di"] == "DFXN"
    if not na_epoca(v["ep"], d, aulas) or not dias_do_codigo(v["di"])(d, f):
        return False
    ch = (num, v["paragens"][0][1])
    if (d.month, d.day) in ((12, 24), (12, 31)) and ch in VESPERA_FORA:
        return False
    return True


def converter(pdf, hoje=None, log=print, lugares=None, locais=None):
    import tuba_barcelos
    hoje = hoje or datetime.date.today()
    datas = [hoje + datetime.timedelta(days=n) for n in range(-1, DIAS_GTFS)]
    # A RMTejo segue o período escolar mas anuncia as férias de Natal de 23/12/2026 a 3/1/2027 (aviso de 16/12/2026)
    aulas = tuba_barcelos.dia_de_aulas
    seqs = sequencias(OPERADORES)
    por_num = collections.defaultdict(list)
    for x in seqs:
        por_num[x[1]].append(x)
    indice = stepp.Indice([x[5] for x in seqs], lugares if lugares is not None else stepp.lugares_osm(),
                          locais if locais is not None else stepp.locais_parou(), CAIXA)
    m = stepp.Montador("meio", [("meio_tejo", "MEIO (Médio Tejo)")], PAGINA)
    rel, problemas = collections.Counter(), []
    for num, nome, viagens, avisos in ler_livro(pdf):
        for a in avisos:
            problemas.append((num, a))
        n = sem_acentos(nome)
        cor = COR["tufo"] if "tufo" in n else COR["tomar"] if "tutomar" in n else COR["abrantes"] if n.startswith("tua") or "abusa" in n else "00857A"
        # Nas linhas urbanas os nomes não dizem a cidade («Terminal», «Mercado»)
        terra = "Tomar" if "tutomar" in n else "Abrantes" if n.startswith("tua") or "abusa" in n else "Fátima" if "tufo" in n and "fatima" in n and "ourem" not in n else "Ourém" if "tufo" in n else ""
        cache = {}
        for v in viagens:
            rel["lidas"] += 1
            dias = [d for d in datas if circula(num, v, d, aulas, tuba_barcelos.feriado)]
            if not dias:
                rel["fora da época"] += 1
                continue
            ch = (tuple(a for a, _ in v["paragens"]), tuple(v["fora"]))
            if ch not in cache:
                b = melhor_percurso(v, seqs, por_num.get(int(num) % 1000, []))
                if not b or len(b[2]) < 0.8 * len(v["paragens"]):
                    alvo = {f for a in (v["paragens"][0][0], v["paragens"][-1][0], v["paragens"][len(v["paragens"]) // 2][0]) for f in stepp.fichas(a) if f not in stepp.CENTRO and f != "x"}
                    b2 = melhor_percurso(v, seqs, [c for c in seqs if any(alvo & set(stepp.fichas(p[0])) for p in c[5])])
                    if b2 and (not b or b2[0][0] > b[0][0] + 0.5):
                        b = b2
                cache[ch] = b
            b = cache[ch]
            par = stepp.encaixar(v["paragens"], b[1][5])[0] if b else {}
            certas = {i: tuple(b[1][5][j]) for i, j in par.items()} if len(par) >= max(2, 0.4 * len(v["paragens"])) else {}
            procura = [(f"{terra} ({a})" if terra and "(" not in a else a, h) for a, h in v["paragens"]]
            todas = stepp.colocar(procura, certas, indice) if len(certas) < len(v["paragens"]) else certas
            rel["paragens certas"] += len(certas)
            rel["pelo índice"] += len(todas) - len(certas)
            sem = [a for i, (a, _) in enumerate(v["paragens"]) if i not in todas]
            if sem:
                rel["sem lugar"] += len(sem)
                problemas.append((num, "sem lugar", sem))
            # fica o nome do operador, que é o que está no poste e no livro de horários
            par2 = [(v["paragens"][i][0], todas[i][1], todas[i][2], v["paragens"][i][1], True) for i in sorted(todas)]
            par2 = stepp.tirar_desvios(par2)
            if len(par2) < 2:
                rel["sem percurso"] += 1
                continue
            curto, longo = num, re.sub(r"^(?:TUA|TUTomar|TUFO) - ", "", nome)
            if m.viagem(m.linha(num, curto, longo, "meio_tejo", cor), dias, par2, destino=v["paragens"][-1][0], sentido=0 if v["sentido"] == "ida" else 1):
                rel["viagens"] += 1
    rel["linhas"], rel["paragens no mapa"] = len(m.routes), len(m.stops)
    log(f"  meio_tejo: {dict(rel)}")
    return m.zip("a partir do livro de horários em PDF da RMTejo"), rel, problemas


def endereco_do_livro():
    """O PDF mais recente na página do operador («…/AAAA/MM/Oferta-RMTejo_Meio.pdf»)"""
    html = urllib.request.urlopen(urllib.request.Request(PAGINA, headers={"User-Agent": UA}), timeout=60).read().decode("utf-8", "replace")
    achados = re.findall(r'https?://[^"\']+/uploads/(\d{4})/(\d{2})/(Oferta-RMTejo_Meio[^"\']*\.pdf)', html)
    if not achados:
        raise RuntimeError("o livro de horários da RMTejo não está na página")
    a, b, c = max(achados)
    return f"https://www.meiomt.pt/wp-content/uploads/{a}/{b}/{c}"


def descarregar_e_converter(log=print, hoje=None):
    u = endereco_do_livro()
    log(f"  meio_tejo: {u}")
    corpo = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=180).read()
    with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
        f.write(corpo)
        f.flush()
        z, rel, _ = converter(f.name, hoje=hoje, log=log)
    if rel["linhas"] < 90 or rel["viagens"] < 500:
        raise RuntimeError(f"MEIO: livro de horários incompleto ({dict(rel)})")
    return z


if __name__ == "__main__":
    z, rel, pr = converter(sys.argv[1], lugares=json.load(open(sys.argv[3])) if len(sys.argv) > 3 else None)
    open(sys.argv[2], "wb").write(z)
    c = collections.defaultdict(collections.Counter)
    for x in pr:
        for y in (x[2] if x[1] == "sem lugar" else [x[1]]):
            c[x[0]][y] += 1
    for k, v in c.items():
        print(k, dict(v))
