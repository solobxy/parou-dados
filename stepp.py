#!/usr/bin/env python3
"""Paragens e percursos do STePP (IMT): o registo público das carreiras em https://www.stepp.pt/sigweb/.

O STePP é a base de dados do Estado onde os operadores registam as carreiras; o módulo «websig» é de acesso público e o Ponto
de Acesso Nacional (nap-portugal.imt-ip.pt) indica-o como fonte. Aqui serve para pôr no mapa os horários que os operadores só
publicam em PDF: cada localidade do PDF é procurada na sequência de paragens da mesma carreira.
  python3 stepp.py descarregar 1098 1046 …   grava stepp/<operador>.json.gz (carreiras, sentidos e paragens com coordenadas)"""
import collections
import datetime
import functools
import gzip
import html
import io
import json
import math
import os
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.request
import zipfile

from azoresbus import _csv

SERVICO = "https://www.sig.stepp.pt/arcgis/rest/services/stepp_rodoviario_regular/websig/MapServer"
CAB = {"User-Agent": "PAROU.PT/1.0 (horarios de transportes; +https://parou.pt)", "Referer": "https://www.stepp.pt/sigweb/"}
PASTA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "stepp")


# ---------------------------------------------------------------------------
# Descarregar (à mão ou de vez em quando; as paragens mudam pouco)
# ---------------------------------------------------------------------------
def _consulta(camada, where, **k):
    p = {"where": where, "outFields": "*", "f": "json", "returnGeometry": "false", **k}
    erro = None
    for n in range(4):
        try:
            req = urllib.request.Request(f"{SERVICO}/{camada}/query", data=urllib.parse.urlencode(p).encode(), headers=CAB)
            d = json.load(urllib.request.urlopen(req, timeout=120))
            if "error" in d:
                raise RuntimeError(str(d["error"])[:200])
            return d
        except Exception as e:  # noqa: BLE001
            erro = e
            time.sleep(3 * (n + 1))
    raise erro


def _todas(camada, where, ordem, campos="*", geometria=False):
    saida = []
    while True:
        k = {"orderByFields": ordem, "outFields": campos, "resultRecordCount": 1000, "resultOffset": len(saida)}
        if geometria:
            k.update(returnGeometry="true", outSR="4326")
        d = _consulta(camada, where, **k)["features"]
        saida += d
        if len(d) < 1000:
            return saida


def compactar(routes, stops, horarios=()):
    """{"carreiras":[{id,cod,tipo,nome,ida:[[nome,lat,lon]…],volta:[…]}],"horarios":[…]}"""
    por = collections.defaultdict(lambda: {"Ida": [], "Volta": []})
    for s in stops:
        if s.get("lat") and s.get("lon") and s.get("sentido") in ("Ida", "Volta"):
            por[s["r_id"]][s["sentido"]].append((s.get("ordem") or 0, (s.get("designacao") or s.get("localidade") or "").strip(),
                                                 round(s["lat"], 5), round(s["lon"], 5)))
    car = []
    for r in routes:
        x = {"id": r["r_id"], "cod": (r.get("codcaroperador") or "").strip(), "tipo": r.get("r_type"), "nome": (r.get("designacao") or "").strip()}
        for sent in ("Ida", "Volta"):
            x[sent.lower()] = [list(p[1:]) for p in sorted(por[r["r_id"]][sent])]
        if len(x["ida"]) > 1 or len(x["volta"]) > 1:
            car.append(x)
    h = [[a["idservico"], a["sentido"], a["partida"][:5], a["frequencia"], a["anofrequencia"], a["periodoinicial"], a["periodofinal"]]
         for a in horarios if a.get("partida")]
    return {"carreiras": car, "horarios": sorted({json.dumps(x, ensure_ascii=False) for x in h})}


def gravar(op, dados):
    os.makedirs(PASTA, exist_ok=True)
    with open(os.path.join(PASTA, f"{op}.json.gz"), "wb") as f:
        f.write(gzip.compress(json.dumps(dados, ensure_ascii=False, separators=(",", ":")).encode(), 9, mtime=0))


def descarregar(op, desde_ano=None):
    r = [x["attributes"] for x in _todas(3, f"id_opr={op}", "r_id")]
    ids = sorted({x["r_id"] for x in r})
    s = []
    for i in range(0, len(ids), 40):
        lote = ",".join(map(str, ids[i:i + 40]))
        s += [{**x["attributes"], "lon": (x.get("geometry") or {}).get("x"), "lat": (x.get("geometry") or {}).get("y")}
              for x in _todas(0, f"r_id IN ({lote})", "r_id,sentido,ordem", "r_id,sentido,ordem,designacao,localidade", True)]
    ano = desde_ano or datetime.date.today().year
    h = [x["attributes"] for x in _todas(6, f"idoperador={op} AND anofrequencia>={ano}", "idservico,idsentido,partida,idfrequencia")]
    gravar(op, compactar(r, s, h))
    return len(r), len(s), len(h)


def ler(op):
    with gzip.open(os.path.join(PASTA, f"{op}.json.gz"), "rt", encoding="utf-8") as f:
        d = json.load(f)
    d["horarios"] = [json.loads(x) for x in d["horarios"]]
    return d


# ---------------------------------------------------------------------------
# Nomes
# ---------------------------------------------------------------------------
VAZIAS = {"de", "da", "do", "das", "dos", "d", "e", "a", "o", "as", "os", "em", "na", "no", "ao", "s", "sao", "santa", "santo", "sta", "sto", "st",
          "nossa", "senhora", "sra", "sr", "n", "nsa", "ns", "senhor", "dr", "dra", "doutor", "doutora", "dom", "dona", "eng", "engenheiro", "prof", "professor"}
TROCAS = {"cruzto": "x", "cruzt": "x", "cruz": "x", "cruzamento": "x", "cruzeiro": "x", "crz": "x", "cz": "x", "cruzta": "x", "entro": "x",
          "entroncamento": "x", "entr": "x", "entronc": "x", "estr": "estrada", "esc": "escola", "terminal": "terminal", "term": "terminal",
          "rod": "rodoviario", "av": "avenida", "r": "rua", "lg": "largo", "ald": "aldeia", "mte": "monte", "vn": "vila nova", "b": "bairro", "bo": "bairro",
          "junta": "junta", "fca": "fabrica", "qta": "quinta", "eb1": "escola", "eb23": "escola", "eb2": "escola", "eb": "escola", "ebi": "escola", "es": "escola", "basica": "escola", "secundaria": "escola",
          "escolar": "escola", "quartel": "quartel", "qt": "quinta", "est": "estacao", "cp": "estacao", "igr": "igreja"}


@functools.lru_cache(maxsize=None)
def fichas(nome):
    """Palavras que contam num nome de paragem: «Vale Pereiro (Cruztº.)» -> {"vale","pereiro","x"}"""
    t = "".join(c for c in unicodedata.normalize("NFD", (nome or "").replace("º", "o").replace("ª", "a")) if unicodedata.category(c) != "Mn").lower()
    t = re.sub(r"[^a-z0-9]+", " ", t)
    r = [TROCAS.get(p, p) for p in t.split() if TROCAS.get(p, p) not in VAZIAS]
    if "montemor" in r and "novo" in r:  # no STePP é só «MONTEMOR» (o Velho fica com o nome todo)
        r.remove("novo")
    return tuple(dict.fromkeys(r))


def _parecidas(a, b):
    if a == b or (len(a) == 1 and b.startswith(a)):  # «V.V. Ficalho»: letra solta é uma abreviatura
        return True
    if min(len(a), len(b)) < 5:
        return False
    if a.startswith(b) or b.startswith(a):
        return abs(len(a) - len(b)) <= 3
    # uma letra de diferença
    if abs(len(a) - len(b)) > 1:
        return False
    i = 0
    while i < min(len(a), len(b)) and a[i] == b[i]:
        i += 1
    return a[i + 1:] == b[i + 1:] or a[i + 1:] == b[i:] or a[i:] == b[i + 1:]


CENTRO = {"terminal", "rodoviario", "rodoviaria", "largo", "centro", "igreja", "praca", "vila", "junta", "freguesia", "camara", "municipal", "gare",
          "central", "camionagem", "estacao", "autocarros"}


@functools.lru_cache(maxsize=2000000)
def semelhanca(pdf, stepp):
    """0 a 1. O nome do PDF é a localidade; o do STePP pode ter mais («EVORA TERMINAL RODOVIARIO»)."""
    a, b = fichas(pdf), fichas(stepp)
    if not a or not b:
        return 0.0
    xa, xb = "x" in a, "x" in b
    a1, b1 = [p for p in a if p != "x"], [p for p in b if p != "x"]
    if not a1 or not b1:
        return 0.0
    if "".join(a1) == "".join(b1):
        base = 1.0
    else:
        usados = [p for p in a1 if any(_parecidas(p, q) for q in b1)]
        if len(usados) < len(a1):
            # «Lagoa Sto. André» / «LAGOA STO ANDRE»; «Foros Fonte Pequena» / «FOROS F. PEQUENA»: pelo menos dois terços
            base = 0.6 * len(usados) / len(a1) if len(a1) > 2 and len(usados) >= 2 else 0.0
            if len(b1[0]) >= 6 and b1[0] == a1[0] and all(any(_parecidas(q, p) for p in a1) for q in b1):
                base = max(base, 0.7)  # «S. Salvador Aramenha» / «S. SALVADOR»
            if base < 0.4:
                return 0.0
        else:
            mais = [q for q in b1 if not q.isdigit() and not any(_parecidas(p, q) for p in a1)]
            base = 1.0 if not mais else 0.86 if set(mais) & CENTRO else 0.72
            if mais and not _parecidas(a1[0], b1[0]):
                base -= 0.2
    if xa != xb:
        base -= 0.22
    return max(0.0, base)


def metros(a, b):
    k = math.cos(math.radians((a[0] + b[0]) / 2))
    return 111195 * math.hypot(a[0] - b[0], (a[1] - b[1]) * k)


# ---------------------------------------------------------------------------
# Encaixar uma viagem do PDF na sequência de paragens do STePP
# ---------------------------------------------------------------------------
def encaixar(ancoras, seq, fora=()):
    """ancoras: [(nome, minutos)]; seq: [[nome, lat, lon]…]. Devolve {i_ancora: j_paragem} com a maior semelhança somada, sempre a
    avançar e sem velocidades impossíveis (mais de 100 km/h entre paragens certas)."""
    n, m = len(ancoras), len(seq)
    if not n or not m:
        return {}, 0.0
    s = [[semelhanca(a[0], p[0]) for p in seq] for a in ancoras]
    for j in range(m):  # empates: a primeira localidade fica no princípio e a última no fim
        s[0][j] += 0.02 * (1 - j / m) if s[0][j] else 0
        s[n - 1][j] += 0.02 * (j / m) if s[n - 1][j] else 0
    melhor, por_i = {}, []
    for i in range(n):
        aqui = []
        for j in range(m):
            if s[i][j] < 0.45:
                continue
            v, de = s[i][j], None
            for pi in range(i - 1, -1, -1):
                achou = False
                for pj, pv in por_i[pi]:
                    if pj < j and pv + s[i][j] > v and metros(seq[pj][1:], seq[j][1:]) / 1000 <= (ancoras[i][1] - ancoras[pi][1] + 1.5) / 60 * 100:
                        v, de, achou = pv + s[i][j], (pi, pj), True
                if achou and i - pi > 6:
                    break
            melhor[(i, j)] = (v, de)
            aqui.append((j, v))
        por_i.append(aqui)
    if not melhor:
        return {}, 0.0
    k = max(melhor, key=lambda x: melhor[x][0])
    total, r = melhor[k][0], {}
    while k:
        r[k[0]] = k[1]
        k = melhor[k][1]
    return r, total


def pontas_pelo_nome(nome, sentido):
    """«Marinhais (Rua do Furo) - Marinhais Centro» -> as duas pontas da carreira, na ordem do sentido; (None, None) se o nome não for claro"""
    if re.search(r"\([^()]*/", nome or "") or (nome or "").count("(") != (nome or "").count(")"):
        return None, None  # «Coruche - Fajarda (Fajarda/Montes Emídios)»: este registo é só um pedaço da carreira
    partes_, nivel, atual = [], 0, ""
    for x in re.split(r"(\(|\)|\s[-–]\s)", nome or ""):
        nivel += (x == "(") - (x == ")")
        if nivel <= 0 and re.fullmatch(r"\s[-–]\s", x):
            partes_.append(atual.strip())
            atual = ""
        else:
            atual += x
    partes_.append(atual.strip())
    if len(partes_) != 2 or not all(partes_):
        return None, None
    return tuple(partes_ if sentido == "ida" else partes_[::-1])


def encaixar_carreira(ancoras, c):
    """Como encaixar(), mas a primeira e a última localidade também servem quando são as pontas escritas no nome da carreira: há
    registos em que nenhuma paragem tem o nome da localidade («MARINHAIS - CAFÉ MANUEL FERNANDES»). c: (…, nome, sentido, sequência)"""
    nome, sentido, seq = c[3], c[4], c[5]
    par, soma = encaixar(ancoras, seq)
    n = len(ancoras)
    de, para = pontas_pelo_nome(nome, sentido)
    if de and n > 1:
        igual = lambda a, b: max(semelhanca(a, b), semelhanca(b, a)) >= 0.7
        cabe = lambda i, j, k, l: metros(seq[j][1:], seq[l][1:]) / 1000 <= (ancoras[k][1] - ancoras[i][1] + 1.5) / 60 * 100
        prim, ult = 0 not in par and igual(ancoras[0][0], de), n - 1 not in par and igual(ancoras[-1][0], para)
        if prim and ((par and par[min(par)] > 0 and cabe(0, 0, min(par), par[min(par)])) or (not par and ult)):
            par, soma = {**par, 0: 0}, soma + 0.7
        if ult and par and par[max(par)] < len(seq) - 1 and cabe(max(par), par[max(par)], n - 1, len(seq) - 1):
            par, soma = {**par, n - 1: len(seq) - 1}, soma + 0.7
        if len(par) < 2:
            return encaixar(ancoras, seq)
    return par, soma


def colar(ancoras, seq, par, novas, perto=1200):
    """Localidades que só o índice achou (o centro da aldeia no mapa): ficam na paragem registada mais perto, se houver uma até 1,2 km
    entre as vizinhas certas da mesma viagem. Assim não se perde o que fica pelo meio nem se inventa uma paragem."""
    r = dict(par)
    for i in sorted(novas):
        antes = max((r[k] for k in r if k < i), default=-1)
        depois = min((r[k] for k in r if k > i), default=len(seq))
        op = [(metros(seq[j][1:], novas[i][1:3]), j) for j in range(antes + 1, depois)]
        if op and min(op)[0] <= perto:
            r[i] = min(op)[1]
    return r


def montar_viagem(ancoras, seq, par, fora, indice):
    """Todas as paragens de uma viagem do PDF: as certas, as registadas pelo meio e, para o resto, o lugar pelo nome.
    -> ([(nome, lat, lon, min, certa)], localidades com lugar, quantas pelo índice, [as que ficaram sem lugar])"""
    if par:  # uma ponta posta só pelo nome da carreira tem de ficar perto da localidade no mapa
        pelo_nome = set(par) - set(encaixar(ancoras, seq)[0])
        for i in pelo_nome:
            sitios = [c for c in indice.procurar(ancoras[i][0]) if c[0] >= 0.66]
            if sitios and min(metros(c[2:4], seq[par[i]][1:]) for c in sitios) > 3000:
                par = {k: j for k, j in par.items() if k != i}
        if len(par) < 2:
            par = {}
    certas = {i: tuple(seq[j]) for i, j in par.items()}
    if len(par) == len(ancoras):
        return completar(ancoras, seq, par, fora), set(par), 0, []
    todas = colocar(ancoras, certas, indice)
    if par:
        colado = colar(ancoras, seq, par, {i: x for i, x in todas.items() if i not in par})
        if len(colado) > len(par) and len(completar(ancoras, seq, colado, fora)) >= len(completar(ancoras, seq, par, fora)):
            par = colado
            certas = {i: tuple(seq[j]) for i, j in par.items()}
            todas = {**todas, **certas}
    paragens = completar(ancoras, seq, par, fora) if par else []
    novas = {i: x for i, x in todas.items() if i not in par}
    if novas or len(par) < len(ancoras):
        paragens += [(nome, lat, lon, ancoras[i][1], True) for i, (nome, lat, lon) in novas.items()]
        paragens = ordenar(paragens, ancoras, {**certas, **novas})
    return paragens, set(todas), len(novas), [a for i, (a, _) in enumerate(ancoras) if i not in todas]


# Nomes que os horários usam e o mapa não (chave: fichas do nome)
OUTRO_NOME = {"lagoa andre x": "Aldeia de Santo André", "favela": "Aldeia Nova da Favela", "martinheanes": "Martinhanes",
              "aldeia ledo": "Ledo"}
# Cidades que não vêm no ficheiro das aldeias (terminal ou centro)
CIDADES = [[38.0183, -8.6934, "Santiago do Cacém", "city"], [38.1136, -8.7949, "Lagoa de Santo André", "village"]]


GENERICAS = {"rua", "avenida", "largo", "praca", "estrada", "travessa", "bairro", "rotunda", "estacao", "igreja", "escola", "centro", "x", "capela", "quinta", "casal",
             "cafe", "beco", "calcada", "junta", "freguesia", "municipal", "camara", "hospital", "mercado", "cemiterio", "bombeiros", "terminal", "vila", "sul", "norte",
             "principal", "nacional", "parque", "jardim", "fonte", "ponte", "campo", "zona", "industrial"}
TERRAS = {"cidade", "vila", "aldeia", "bairro", "lugar", "localidade", "village", "hamlet", "town", "locality", "neighbourhood", "isolated_dwelling", "suburb", "quarter", "city"}


def partes(nome):
    """«Alferrarede Velha (Igreja)» -> («Alferrarede Velha», «Igreja»)"""
    m = re.match(r"^\s*(.+?)\s*\(([^()]+)\)?\s*$", nome or "")
    return (m.group(1), m.group(2)) if m else (nome or "", "")


class Indice:
    """Onde fica uma paragem, pelo nome: 1.º as paragens do STePP; 2.º a rua, escola, igreja… nos locais da PAROU (OpenStreetMap), com a
    localidade certa; 3.º o centro da localidade. Devolve candidatas com nota de 0 a 1; quem escolhe é colocar(), pelo caminho e pelo tempo."""

    def __init__(self, seqs, lugares=(), locais=(), caixa=None):
        self.por = collections.defaultdict(list)
        vistos = set()
        for seq in seqs:
            for nome, lat, lon in seq:
                k = (nome, round(lat, 3), round(lon, 3))
                if k not in vistos:
                    vistos.add(k)
                    self._junta(nome, lat, lon, "stepp", "")
        dentro = (lambda a, o: True) if not caixa else (lambda a, o: caixa[0] <= a <= caixa[1] and caixa[2] <= o <= caixa[3])
        for lat, lon, nome, *_ in [*lugares, *CIDADES]:
            if dentro(lat, lon):
                self._junta(nome, lat, lon, "terra", "")
        for x in locais:
            if dentro(x[3], x[4]):
                self._junta(x[0], x[3], x[4], "terra" if x[1] in TERRAS else "local", x[2])
        self.cache = {}

    def _junta(self, nome, lat, lon, tipo, sitio):
        fs = fichas(nome)
        reg = (nome, lat, lon, tipo, frozenset(fs), frozenset(fichas(sitio)))
        for f in fs:
            if f != "x":
                self.por[f].append(reg)

    def _com(self, fs):
        """Registos com todas estas palavras (com uma letra de tolerância só quando não há nenhum igual)"""
        fs = [f for f in fs if f != "x" and len(f) > 1]
        if not fs:
            return []
        rara = min(fs, key=lambda f: len(self.por.get(f, ())) or 10 ** 9)
        return [c for c in self.por.get(rara, []) if all(f in c[4] or f in c[5] for f in fs)]

    def procurar(self, nome):
        if nome not in self.cache:
            self.cache[nome] = self._procurar(OUTRO_NOME.get(" ".join(fichas(nome)), nome))
        return self.cache[nome]

    def _procurar(self, nome):
        r = {}

        def poe(nota, c):
            k = (round(c[1], 4), round(c[2], 4))
            if nota >= 0.45 and nota > r.get(k, (0,))[0]:
                r[k] = (nota, c[0] if c[3] == "stepp" else nome, c[1], c[2])
        fs = [f for f in fichas(nome) if f != "x" and len(f) > 1]
        rara = min((self.por.get(f, []) for f in fs), key=len, default=[])
        for c in rara:
            if c[3] == "local":
                continue
            n = semelhanca(nome, c[0])
            if c[3] == "terra":
                n = min(n - 0.05, 0.6) if "x" in fichas(nome) else n - 0.05
            if n >= 0.6:
                poe(n, c)
        terra, det = partes(nome)
        ft, fd = fichas(terra), [f for f in fichas(det) if f != "x"]
        if det and ft:
            for c in self._com(fd):  # a rua, a escola ou a igreja daquela localidade
                junto = c[4] | c[5]
                if all(f in junto for f in ft if f != "x") and any(f in c[4] for f in fd):
                    poe(0.93 - 0.03 * len(c[4] - set(fd) - set(ft)), c)
                elif set(fd) - GENERICAS and set(fd) <= c[4]:
                    poe(0.62 - 0.03 * len(c[4] - set(fd)), c)  # o mesmo nome de rua, sem a terra escrita: só serve se ficar no caminho
            for c in self._com(ft):  # o centro da localidade
                n = semelhanca(terra, c[0])
                if n >= 0.95 and c[3] != "local":
                    poe(0.72 if c[3] == "stepp" else 0.66, c)
        else:
            for c in self._com(ft):
                if c[3] == "local" and any(f in c[4] for f in ft):
                    poe(0.9 - 0.04 * len(c[4] - set(ft)) - (0.1 if set(ft) <= GENERICAS else 0), c)
        return sorted(r.values(), reverse=True)


SALTAR = 400.0


def colocar(ancoras, certas, indice, kmh=95):
    """Lugares para as localidades que faltam. certas: {i: (nome, lat, lon)}. Cada candidata tem de caber no tempo entre as vizinhas já
    colocadas; escolhe-se o caminho mais curto entre os nomes mais parecidos. Devolve certas completado (o que não couber fica de fora)."""
    n = len(ancoras)
    todas = [None if i in certas else indice.procurar(ancoras[i][0]) for i in range(n)]
    # Zona da viagem: perto das certas; sem elas, perto das localidades com um só sítio possível
    pontos = [c[1:3] for c in certas.values()]
    if len(pontos) < 2:
        for t in todas:
            boas = [c for c in t or [] if c[0] >= 0.85]
            if boas and max(metros(boas[0][2:4], c[2:4]) for c in boas) < 3000:
                pontos.append(boas[0][2:4])
    ops = []
    for i, (nome, t) in enumerate(ancoras):
        if i in certas:
            ops.append([(1.0, *certas[i])])
            continue
        cs = todas[i]
        if pontos and len(cs) > 6:
            perto = sorted(cs, key=lambda c: min(metros(c[2:4], p) for p in pontos) / 1000 - 12 * c[0])
            cs = perto[:14]
        ops.append(list(cs[:40]))
    melhor, por_i = {}, []
    for i in range(n):
        aqui = {}
        for c, o in enumerate(ops[i]):
            m, de = SALTAR * i + 40.0 * (1 - o[0]), None
            for pi in range(i - 1, max(-1, i - 9), -1):
                for pc, custo in por_i[pi].items():
                    ant = ops[pi][pc]
                    km = metros(ant[2:4], o[2:4]) / 1000
                    if km > (ancoras[i][1] - ancoras[pi][1] + 1.5) / 60 * kmh:
                        continue
                    v = custo + SALTAR * (i - pi - 1) + (12.0 if len(ancoras) > 12 else 40.0) * (1 - o[0]) + km
                    if v < m:
                        m, de = v, (pi, pc)
            aqui[c] = m
            melhor[(i, c)] = (m, de)
        por_i.append(aqui)
    if not melhor:
        return dict(certas)
    k = min(melhor, key=lambda k: melhor[k][0] + SALTAR * (n - 1 - k[0]))
    r = {}
    while k:
        o = ops[k[0]][k[1]]
        r[k[0]] = (o[1], o[2], o[3])
        k = melhor[k][1]
    return r


_LOCAIS = None


def locais_parou():
    """Ruas, escolas, igrejas… da pesquisa da PAROU (OpenStreetMap): release «locais»"""
    global _LOCAIS
    if _LOCAIS is None:
        u = os.environ.get("PAROU_LOCAIS_URL", "https://github.com/solobxy/parou-dados/releases/download/locais/locais.json.gz")
        corpo = open(u, "rb").read() if os.path.exists(u) else urllib.request.urlopen(u, timeout=180).read()
        _LOCAIS = json.loads(gzip.decompress(corpo))["linhas"]
    return _LOCAIS


def completar(ancoras, seq, par, fora=()):
    """Paragens da viagem: as do PDF (hora certa) e as que ficam entre elas no percurso (hora pela distância, arredondada para
    baixo). «fora»: localidades por onde esta viagem não passa. -> [(nome, lat, lon, min, certa)]"""
    ids = sorted(par)
    saida = []
    for a, b in zip(ids, ids[1:]):
        ja, jb, ta, tb = par[a], par[b], ancoras[a][1], ancoras[b][1]
        saida.append((*seq[ja], ta, True))
        meio = [j for j in range(ja + 1, jb) if not any(semelhanca(f, seq[j][0]) >= 0.7 for f in fora)]
        troco = [ja, *meio, jb]
        dist = [metros(seq[x][1:], seq[y][1:]) for x, y in zip(troco, troco[1:])]
        total = sum(dist)
        if not meio or total <= 0 or total * 1.15 / 1000 > (tb - ta + 1) / 60 * 95:
            continue  # o percurso registado dá uma volta maior do que o tempo do PDF permite: ficam só as certas
        feito = 0.0
        for j, d in zip(meio, dist):
            feito += d
            saida.append((*seq[j], int(ta + (tb - ta) * feito / total), False))
    if ids:
        saida.append((*seq[par[ids[-1]]], ancoras[ids[-1]][1], True))
    return saida


def tirar_desvios(paragens):
    """Tira as paragens que obrigavam a um desvio impossível no tempo do horário (mais de 2 km e acima de 62 km/h): o nome é de outro
    sítio. As pontas da viagem ficam sempre."""
    p, mudou = list(paragens), True
    while mudou and len(p) > 2:
        mudou, pior = False, None
        for i in range(1, len(p) - 1):
            a, b, c = p[i - 1], p[i], p[i + 1]
            ida, volta, direto = metros(a[1:3], b[1:3]), metros(b[1:3], c[1:3]), metros(a[1:3], c[1:3])
            extra = (ida + volta - direto) / 1000
            if extra > 2 and (ida + volta) / 1000 / max(1, c[3] - a[3]) * 60 > 62 and (pior is None or extra > pior[0]):
                pior = (extra, i)
        if pior:
            del p[pior[1]]
            mudou = True
    return p


def ordenar(paragens, ancoras, certas):
    """Mete as localidades postas pelo índice no sítio certo da viagem e tira as intermédias aproximadas do troço onde entraram."""
    fixas = sorted((i, x) for i, x in certas.items())
    aprox = [p for p in paragens if not p[4]]
    saida = []
    for (i, a), (j, b) in zip(fixas, fixas[1:] + [(None, None)]):
        saida.append((*a, ancoras[i][1], True))
        if b is None:
            break
        # as aproximadas entre estas duas (pela posição na lista original, que mantém a ordem do percurso)
        try:
            pa = next(n for n, p in enumerate(paragens) if p[4] and p[:3] == tuple(a) and p[3] == ancoras[i][1])
            pb = next(n for n, p in enumerate(paragens) if n > pa and p[4])
        except StopIteration:
            continue
        if paragens[pb][:3] == tuple(b):
            saida += [p for p in paragens[pa + 1:pb] if p in aprox]
    return saida


def lugares_osm():
    """Aldeias, vilas e cidades do OpenStreetMap (o mesmo ficheiro dos outros horários em PDF)"""
    import pdf_vdl
    return pdf_vdl.lugares_osm() if hasattr(pdf_vdl, "lugares_osm") else json.loads(gzip.decompress(urllib.request.urlopen(pdf_vdl.LUGARES_OSM, timeout=120).read()))


def limpo(nome):
    """Restos de páginas web e de PDF que aparecem no meio dos nomes («Costa D&#39;Água», «… Transferir app Parreiras (X)»)"""
    n = re.sub(r"^.*Transferir app", "", html.unescape(nome or ""))
    return re.sub(r"\s+", " ", re.sub(r"[\ue000-\uf8ff]", " ", n)).strip() or (nome or "").strip()


def nome_bonito(nome):
    from azoresbus import nome_bonito as nb
    n = re.sub(r"\s+", " ", nome or "").strip()
    n = re.sub(r"\bCRUZT[ºO]?\.?", "CRUZAMENTO", n)
    n = re.sub(r"\bX$", "(CRUZAMENTO)", n)
    n = re.sub(r"\bCRUZAMENTO$", "(CRUZAMENTO)", n) if not n.endswith("(CRUZAMENTO)") else n
    return nb(n)


class Montador:
    """Junta viagens e devolve um GTFS. As paragens com o mesmo nome a menos de 60 m são a mesma."""

    def __init__(self, prefixo, agencias, pagina):
        self.pre, self.agencias, self.pagina = prefixo, agencias, pagina
        self.stops, self.grade = {}, collections.defaultdict(list)
        self.routes, self.trips, self.st, self.serv, self.vistas = {}, [], [], {}, set()

    def paragem(self, nome, lat, lon):
        nome = limpo(nome)
        ch = " ".join(fichas(nome)) or nome
        for sid in self.grade[ch]:
            p = self.stops[sid]
            if metros((lat, lon), (p["lat"], p["lon"])) < 60:
                return sid
        sid = f"{self.pre}_p{len(self.stops) + 1}"
        self.stops[sid] = {"nome": nome_bonito(nome) if nome == nome.upper() else nome, "lat": lat, "lon": lon}
        self.grade[ch].append(sid)
        return sid

    def linha(self, codigo, curto, nome, agencia, cor, tipo=3):
        rid = f"{self.pre}_{codigo}"
        self.routes.setdefault(rid, {"route_id": rid, "agency_id": agencia, "route_short_name": curto, "route_long_name": nome, "route_type": tipo,
                                     "route_color": cor, "route_text_color": "FFFFFF", "route_url": self.pagina})
        return rid

    def viagem(self, rid, datas, paragens, destino=None, sentido=0):
        datas = tuple(sorted(datas))
        if not datas or len(paragens) < 2:
            return False
        linhas, ant = [], -1
        for nome, lat, lon, t, certa in paragens:
            sid = self.paragem(nome, lat, lon)
            t = max(t, ant)
            if linhas and linhas[-1][0] == sid:
                continue
            ant = t
            linhas.append((sid, t, certa))
        if len(linhas) < 2:
            return False
        ch = (rid, datas, tuple(linhas))
        if ch in self.vistas:
            return False
        self.vistas.add(ch)
        serv = self.serv.setdefault(datas, f"{self.pre}_s{len(self.serv) + 1}")
        tid = f"{rid}_{len(self.trips) + 1}"
        self.trips.append({"route_id": rid, "service_id": serv, "trip_id": tid, "trip_headsign": destino or self.stops[linhas[-1][0]]["nome"],
                           "direction_id": sentido})
        for n, (sid, t, certa) in enumerate(linhas):
            h = f"{t // 60:02d}:{t % 60:02d}:00"
            self.st.append({"trip_id": tid, "arrival_time": h, "departure_time": h, "stop_id": sid, "stop_sequence": n + 1, "timepoint": int(certa)})
        return True

    def zip(self, origem):
        usadas = {x["stop_id"] for x in self.st}
        rotas = {t["route_id"] for t in self.trips}
        fich = [
            _csv("agency.txt", ["agency_id", "agency_name", "agency_url", "agency_timezone", "agency_lang"],
                 [{"agency_id": a, "agency_name": n, "agency_url": self.pagina, "agency_timezone": "Europe/Lisbon", "agency_lang": "pt"} for a, n in self.agencias]),
            _csv("stops.txt", ["stop_id", "stop_name", "stop_lat", "stop_lon"],
                 [{"stop_id": i, "stop_name": p["nome"], "stop_lat": f"{p['lat']:.5f}", "stop_lon": f"{p['lon']:.5f}"} for i, p in self.stops.items() if i in usadas]),
            _csv("routes.txt", ["route_id", "agency_id", "route_short_name", "route_long_name", "route_type", "route_color", "route_text_color", "route_url"],
                 [r for i, r in self.routes.items() if i in rotas]),
            _csv("trips.txt", ["route_id", "service_id", "trip_id", "trip_headsign", "direction_id"], self.trips),
            _csv("stop_times.txt", ["trip_id", "arrival_time", "departure_time", "stop_id", "stop_sequence", "timepoint"], self.st),
            _csv("calendar_dates.txt", ["service_id", "date", "exception_type"],
                 [{"service_id": s, "date": d.strftime("%Y%m%d"), "exception_type": 1} for ds, s in self.serv.items() for d in ds]),
            _csv("feed_info.txt", ["feed_publisher_name", "feed_publisher_url", "feed_lang", "feed_version"],
                 [{"feed_publisher_name": f"PAROU.PT ({origem}; paragens do STePP, IMT)", "feed_publisher_url": "https://parou.pt", "feed_lang": "pt",
                   "feed_version": datetime.date.today().isoformat()}]),
        ]
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            for nome, txt in fich:
                z.writestr(nome, txt)
        return buf.getvalue()


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "descarregar":
        for o in sys.argv[2:]:
            print(o, descarregar(int(o)))
