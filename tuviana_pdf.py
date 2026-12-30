#!/usr/bin/env python3
"""Horários dos TUViana (Viana do Castelo) a partir dos PDFs da Câmara, com a hora de cada paragem.

O registo do Estado (STePP) tem as paragens com coordenadas, mas a 30/12/2026 trazia tempos de percurso curtos demais (linha 6: 30
minutos de volta inteira, quando o horário oficial diz 46) e partidas trocadas (linha 6 sem as 11:15 e 12:25, linha 8 sem as 12:35 e
16:40, linha 14 com 19:45 em vez de 17:45). As horas passam a vir do PDF; do registo só vêm as paragens e o percurso.
  python3 tuviana_pdf.py ler pasta/     lê pasta/<linha>.pdf e grava tuviana_horarios.json
A vigia diária dos folhetos (circuitos.py vigiar) avisa quando a Câmara muda um PDF."""
import hashlib
import html as htmllib
import json
import os
import re
import subprocess
import sys
import unicodedata
import urllib.parse

FICHEIRO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tuviana_horarios.json")
PAGINA = "https://www.cm-viana-castelo.pt/areas-de-atividade/ordenamento-do-territorio-e-mobilidade/mobilidade/transportes/tuviana"


def limpo(t):
    t = "".join(c for c in unicodedata.normalize("NFD", t or "") if unicodedata.category(c) != "Mn").lower()
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def minutos(h):
    return int(h[:2]) * 60 + int(h[3:])


def palavras(pdf):
    """Linhas do PDF, de cima para baixo: [[(x do meio, x inicial, palavra), …], …]"""
    x = subprocess.run(["pdftotext", "-bbox", pdf, "-"], capture_output=True, check=True).stdout.decode("utf-8", "replace")
    linhas = []
    for pag in x.split("<page ")[1:]:
        w = [(float(m[1]), float(m[3]), (float(m[2]) + float(m[4])) / 2, htmllib.unescape(m[5]))
             for m in re.finditer(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*?)</word>', pag)]
        w.sort(key=lambda p: (p[2], p[0]))
        atual, y = [], None
        for x0, x1, ym, t in w:
            if y is not None and abs(ym - y) > 2.5:
                linhas.append(sorted(atual))
                atual = []
            atual.append(((x0 + x1) / 2, x0, t))
            y = ym
        linhas.append(sorted(atual))
    return linhas


def ler_quadros(linhas):
    """[(tipo de dia, [[(paragem, minuto), …] por viagem])]; cada hora fica na coluna da partida que tem por cima."""
    quadros, tipo, colunas, centros = [], None, None, []
    for ln in linhas:
        horas = [(x, t) for x, _, t in ln if re.fullmatch(r"\d\d:\d\d", t)]
        inteira = " ".join(t for _, _, t in ln)
        s = limpo(inteira)
        if not horas:
            if re.search(r"\bdias uteis\b|\bsabados?\b|\bdomingos?\b", s) and len(s) < 40:
                tipo = "uteis" if "uteis" in s else "dom" if "domingo" in s else "sab"
            continue
        inicio = re.match(r"interface saida\b", s)
        if inicio:
            # um traço é uma viagem que só começa mais à frente (linha 7, às 8:07 na escola)
            k = next(i for i, (_, _, t) in enumerate(ln) if limpo(t) == "saida")
            centros = [x for x, _, t in ln[k + 1:] if re.fullmatch(r"\d\d:\d\d|-", t)]
            colunas = [[] for _ in centros]
            quadros.append((tipo, colunas))
        if colunas is None:
            continue
        passo = min((b - a for a, b in zip(centros, centros[1:])), default=60)
        nome = " ".join(t for x, _, t in ln if x < centros[0] - passo / 2 and not re.fullmatch(r"\d\d:\d\d", t)).strip()
        for x, t in horas:
            k = min(range(len(centros)), key=lambda k: abs(centros[k] - x))
            if abs(centros[k] - x) > passo * 0.4 or not nome:
                raise ValueError(f"hora fora das colunas: {inteira[:100]}")
            colunas[k].append((nome, minutos(t)))
    return quadros


def partir(viagem):
    """Uma coluna que pára numa escola («- Chegada» e, minutos depois, «- Saída») são duas viagens."""
    partes, atual = [], []
    for nome, h in viagem:
        n = re.sub(r"(?i)\s*-?\s*(sa[ií]da|chegada)\s*$", "", nome).strip()
        if re.search(r"(?i)sa[ií]da\s*$", nome) and atual:
            partes.append(atual)
            atual = []
        atual.append((n, h))
    partes.append(atual)
    fora = []
    for p in partes:
        soma, ant, q = 0, None, []
        for n, h in p:  # depois da meia-noite
            if ant is not None and h + soma < ant - 600:
                soma += 1440
            ant = h + soma
            q.append((n, ant))
        if len(q) >= 2:
            fora.append(q)
    return fora


def ler_pasta(pasta):
    r = {}
    for f in sorted(os.listdir(pasta)):
        if not f.endswith(".pdf"):
            continue
        r[f[:-4]] = [{"dias": tipo, "viagens": [v for c in cols for v in partir(c)]} for tipo, cols in ler_quadros(palavras(os.path.join(pasta, f)))]
    return r


def _mesma(a, b):
    """0 a 1: quão parecidos são dois nomes de paragem («Bandeira 1» e «Bandeira»)"""
    x, y = set(limpo(a).split()), set(limpo(b).split())
    if not x or not y:
        return 0
    if x == y:
        return 1
    return len(x & y) / len(x | y)


def alinhar(viagem, paragens, minimo=0.5):
    """Casa as paragens da viagem (PDF) com as do percurso (registo), pela ordem. Devolve (nota, [(índice do percurso, minuto)])."""
    n, m = len(viagem), len(paragens)
    g = [[0.0] * (m + 1) for _ in range(n + 1)]
    for i in range(n - 1, -1, -1):
        for j in range(m - 1, -1, -1):
            s = _mesma(viagem[i][0], paragens[j])
            g[i][j] = max(g[i + 1][j], g[i][j + 1], (s + g[i + 1][j + 1]) if s >= minimo else 0)
    pares, i, j = [], 0, 0
    while i < n and j < m:
        s = _mesma(viagem[i][0], paragens[j])
        if s >= minimo and abs(g[i][j] - (s + g[i + 1][j + 1])) < 1e-9:
            pares.append((j, viagem[i][1]))
            i, j = i + 1, j + 1
        elif g[i + 1][j] >= g[i][j + 1]:
            i += 1
        else:
            j += 1
    return g[0][0], pares


def horas_no_percurso(viagem, nomes, relativos):
    """Minuto em cada paragem do percurso: as do PDF são as do PDF; entre duas delas reparte-se pelo tempo do registo."""
    _, pares = alinhar(viagem, nomes)
    fixos = dict(pares)
    fixos[0], fixos[len(nomes) - 1] = viagem[0][1], viagem[-1][1]
    ks = sorted(fixos)
    limpos = [ks[0]]
    for k in ks[1:]:
        while fixos[k] < fixos[limpos[-1]] and limpos[-1] != 0:
            limpos.pop()
        limpos.append(k)
    saida = [0.0] * len(nomes)
    for a, b in zip(limpos, limpos[1:]):
        dr = relativos[b] - relativos[a]
        for k in range(a, b + 1):
            f = (relativos[k] - relativos[a]) / dr if dr > 0 else (k - a) / (b - a)
            saida[k] = fixos[a] + (fixos[b] - fixos[a]) * f
    return saida


def ler_ficheiro():
    with open(FICHEIRO, encoding="utf-8") as f:
        return json.load(f)


def folhetos_na_pagina(html):
    """Endereços dos PDFs de horário normal na página da Câmara (os de um dia só, «24 e 31 de dezembro», não contam)."""
    return {urllib.parse.urljoin(PAGINA, u) for u in re.findall(r'href=["\']([^"\']+/document/file/[^"\']+\.pdf)["\']', html)
            if re.search(r"/\d+_horario_\d+\.pdf$", u)}


def viagens(carreiras, tempos, linhas=None):
    """[(código da linha, sentido, tipo de dia, paragens do registo, minutos)]; o percurso é o do registo que melhor bate com a coluna."""
    if linhas is None:
        linhas = ler_ficheiro()["linhas"]
    fora, saida = [], []
    percursos = {}
    for c in carreiras:
        for sent, ps in c["sentidos"].items():
            ps = [p for p in ps if 36 < p[1] < 43 and -10 < p[2] < -6]
            if len(ps) >= 2:
                percursos.setdefault(c["cod"], []).append((c, sent, ps, [p[0] for p in ps]))
    # o PDF da linha 2 traz a 3 (Cidade Este / Oeste) e o da 4 traz a 5 (Areosa / Meadela)
    junto = {"2": ("2", "3"), "4": ("4", "5")}
    for l, quadros in linhas.items():
        cand = [x for cod in junto.get(l, (l,)) for x in percursos.get(cod, [])]
        for q in quadros:
            for v in q["viagens"]:
                melhor = None
                for c, sent, ps, nomes in cand:
                    nota, pares = alinhar(v, nomes)
                    pontas = _mesma(v[0][0], nomes[0]) >= 0.5 and _mesma(v[-1][0], nomes[-1]) >= 0.5
                    n = nota / max(len(v), len(ps)) + (0.2 if pontas else 0)
                    if melhor is None or n > melhor[0]:
                        melhor = (n, c, sent, ps, nomes)
                if melhor is None or melhor[0] < 0.75:
                    fora.append((l, q["dias"], v[0], round(melhor[0], 2) if melhor else None))
                    continue
                _, c, sent, ps, nomes = melhor
                saida.append((c, sent, q["dias"], ps, horas_no_percurso(v, nomes, tempos(ps)), round(melhor[0], 2)))
    return saida, fora


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "ler":
        r = ler_pasta(sys.argv[2])
        with open(os.path.join(sys.argv[2], "enderecos.txt"), encoding="utf-8") as f:  # «6 https://…/6_horario_260302.pdf» por linha
            urls = dict(x.split() for x in f if x.strip())
        folhetos = {}
        for linha in r:
            with open(os.path.join(sys.argv[2], linha + ".pdf"), "rb") as f:
                folhetos[urls[linha]] = hashlib.sha256(f.read()).hexdigest()
        with open(FICHEIRO, "w", encoding="utf-8") as f:
            json.dump({"fonte": PAGINA, "folhetos": folhetos, "linhas": r}, f, ensure_ascii=False, separators=(",", ":"))
        for k, v in r.items():
            print(k, [(q["dias"], len(q["viagens"])) for q in v])
