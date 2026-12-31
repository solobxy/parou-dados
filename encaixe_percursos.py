#!/usr/bin/env python3
"""Dá coordenadas às paragens de um horário em PDF alinhando-as, por ordem, com o percurso da mesma linha no OpenStreetMap.

Procurar cada paragem só pelo nome falha quando o PDF diz «Quinta da Regada da Pedra - Café Rato» e o mapa «EM603 (Quinta da
Regada da Pedra)»: na MobiViseuDãoLafões perdiam-se 19 % das paragens e metade ficava em cima de outra. Mas o OSM tem o
percurso de quase todas as linhas, com as paragens por ordem. Aqui cada viagem do PDF (as paragens com hora) é alinhada com
os percursos da linha (Needleman-Wunsch): os nomes parecidos servem de âncora e, entre duas âncoras, se houver o mesmo
número de paragens de um lado e do outro, correspondem uma a uma.
"""
import collections
import difflib
import math
import re
import unicodedata

VAZIAS = set("de da do das dos e a o as os ao em no na x r rua av avenida largo lg estrada nacional municipal caminho centro "
             "praca pc travessa tv via en em ec n cm cais principal".split())
ABREV = {"sra": "senhora", "sr": "senhor", "sta": "santa", "sto": "santo", "s": "sao", "esc": "escola", "sec": "secundaria",
         "qta": "quinta", "vna": "nova", "bº": "bairro", "b": "bairro", "j": "junta", "f": "freguesia", "jf": "junta",
         "cruz": "cruzamento", "eb1": "escola", "ebi": "escola", "eb": "escola", "eb2": "escola", "es": "escola",
         "recta": "reta", "restaurante": "restaurante", "bombas": "combustivel", "posto": "combustivel", "abastecimento": "combustivel",
         "prio": "combustivel", "galp": "combustivel", "repsol": "combustivel"}


def palavras(nome):
    s = unicodedata.normalize("NFD", nome or "").encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9]+", " ", s)
    s = re.sub(r"\b(en|em|n|ec|cm|in|ic|ip)\s+(\d)", r"\1\2", s)          # «EN 229» = «EN229»
    fora = []
    for p in s.split():
        p = ABREV.get(p, p)
        if p in VAZIAS or re.fullmatch(r"(en|em|n|ec|cm)?\d+[a-z]?|[a-h]", p):
            continue
        fora.append(p)
    return fora


def parecenca(a, b, _memo={}):
    """0 a 1: quanto o nome do horário e o do mapa falam do mesmo sítio."""
    k = (a, b)
    if k in _memo:
        return _memo[k]
    pa, pb = palavras(a), palavras(b)
    if not pa or not pb:
        r = 0.0
    else:
        def acha(p, outros):
            return max((1.0 if p == q else (0.85 if len(p) > 4 and difflib.SequenceMatcher(None, p, q).ratio() >= 0.82 else 0.0)
                        for q in outros), default=0.0)
        ab = sum(acha(p, pb) for p in pa) / len(pa)
        ba = sum(acha(p, pa) for p in pb) / len(pb)
        loc = palavras(re.split(r" - |\(", a, maxsplit=1)[0]) or pa        # a terra, antes do traço, vale mais
        lo = sum(acha(p, pb) for p in loc) / len(loc)
        r = max(0.5 * lo + 0.25 * ab + 0.25 * ba, 0.9 * min(ab, ba), 0.75 * ba if len(pb) >= 1 and ba >= 0.99 else 0)
    _memo[k] = r
    return r


def metros(a, b):
    x = math.radians(b[1] - a[1]) * math.cos(math.radians((a[0] + b[0]) / 2))
    return math.hypot(x, math.radians(b[0] - a[0])) * 6371000


def paragens_do_percurso(p):
    """Paragens de um percurso do OSM por ordem, sem a repetição «paragem na estrada» + «abrigo» do mesmo sítio."""
    fora = []
    for lat, lon, nome, ref, papel in p["paragens"]:
        if fora and metros(fora[-1], (lat, lon)) < 60 and (fora[-1][3] == ref or not ref or not fora[-1][3] or
                                                          papel.startswith("platform") != fora[-1][4].startswith("platform")
                                                          and parecenca(nome, fora[-1][2]) >= 0.6):
            if papel.startswith("platform"):
                fora[-1] = (lat, lon, nome or fora[-1][2], ref or fora[-1][3], papel)
            continue
        fora.append((lat, lon, nome, ref, papel))
    return fora


ANCORA = 0.5


def alinhar(nomes, percurso, falta_pdf=0.45, falta_osm=0.3):
    """[índice no percurso ou None] para cada nome, e a parte dos nomes que ficou com âncora."""
    n, m = len(nomes), len(percurso)
    S = [[parecenca(a, p[2]) for p in percurso] for a in nomes]
    D = [[0.0] * (m + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        D[i][0] = -falta_pdf * i
    for j in range(1, m + 1):
        D[0][j] = -falta_osm * j * 0.3                                    # a viagem pode começar a meio do percurso
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            s = S[i - 1][j - 1]
            v = 2 * s if s >= ANCORA else -0.25
            fo = falta_osm * (0.3 if i == n else 1)
            D[i][j] = max(D[i - 1][j - 1] + v, D[i - 1][j] - falta_pdf, D[i][j - 1] - fo)
    out, anc = [None] * n, [False] * n
    i, j = n, m
    while i > 0 and j > 0:
        s = S[i - 1][j - 1]
        v = 2 * s if s >= ANCORA else -0.25
        fo = falta_osm * (0.3 if i == n else 1)
        if abs(D[i][j] - (D[i - 1][j - 1] + v)) < 1e-9:
            out[i - 1], anc[i - 1] = j - 1, s >= ANCORA
            i, j = i - 1, j - 1
        elif abs(D[i][j] - (D[i - 1][j] - falta_pdf)) < 1e-9:
            i -= 1
        else:
            j -= 1
    # sem âncora só vale entre duas âncoras e com o mesmo número de paragens dos dois lados
    fixas = [i for i in range(n) if anc[i]]
    for i in range(n):
        if out[i] is not None and not anc[i]:
            a = max((f for f in fixas if f < i), default=None)
            b = min((f for f in fixas if f > i), default=None)
            if a is None or b is None or out[b] - out[a] != b - a or b - a > 6:
                out[i] = None
    return out, (len(fixas) / n if n else 0), D[n][m]


def encaixar(nomes, horas, percursos, minimo=0.45):
    """Posição de cada paragem do quadro. horas[i][j] = hora da paragem i na viagem j (None = não pára).
    percursos = listas de paragens_do_percurso da mesma linha. Devolve [(lat, lon, nome, ref) ou None]."""
    votos = [collections.Counter() for _ in nomes]
    padroes = collections.Counter()
    for j in range(len(horas[0]) if horas else 0):
        padroes[tuple(i for i, h in enumerate(horas) if h[j] is not None)] += 1
    if not padroes:
        padroes[tuple(range(len(nomes)))] = 1
    for linhas, vezes in padroes.items():
        if len(linhas) < 2:
            continue
        melhor = None
        for p in percursos:
            if len(p) < 2:
                continue
            al, q, pontos = alinhar([nomes[i] for i in linhas], p)
            if q >= minimo and (melhor is None or pontos > melhor[2]):
                melhor = (al, p, pontos)
        if not melhor:
            continue
        for i, k in zip(linhas, melhor[0]):
            if k is not None:
                votos[i][melhor[1][k][:4]] += vezes
    return [v.most_common(1)[0][0] if v else None for v in votos]
