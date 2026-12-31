"""MobiViseuDãoLafões (CIM Viseu Dão Lafões): horários em PDF -> GTFS.

A rede (cerca de 165 linhas e 4400 paragens nos 14 concelhos) não publica GTFS aberto. O site
https://mobiviseudaolafoes.pt/Schedule tem um PDF por linha (downloads/schedules/<linha>.pdf), gerado pelo sistema
do operador, sempre com o mesmo formato:

    100            Adenodeiro - Mões
    IDA                          E-U     ...    VOLTA                    E-U
    Adenodeiro - Centro     ⬇    7:30           Mões - Escola Básica  ⬇  17:50
    ...
    E-U | Escolar - Dias Úteis | School Days - Business Days

Uma coluna por viagem; o código da coluna diz os dias (prefixo = período, sufixo = dias da semana):
    A = todo o ano, E = dias de aulas, FE = férias escolares, EPAR/EIMP = dias de aulas em meses pares/ímpares do
    ano letivo, AGO = só agosto, XAGO = todo o ano menos agosto;
    U = dias úteis, S = sábados, DF = domingos e feriados, 2..6 = segunda..sexta, 7 = sábado,
    MAGB = dias de mercado de Aguiar da Beira (quinzenal, datas não publicadas: estas viagens ficam de fora),
    XMAGB = fora dos dias de mercado (fica de terça a sexta, para não mostrar autocarros que podem não passar).
As páginas seguintes continuam a mesma tabela («IDA (cont.)»), com as mesmas colunas.

As coordenadas das paragens vêm do OpenStreetMap. Primeiro alinha-se cada viagem com o percurso da mesma linha no OSM
(encaixe_percursos.py: 96 % das paragens no sítio certo); as que sobram procuram-se pelo nome, primeiro entre as que outra
linha já encaixou e depois entre as do OSM, a mais perto da anterior. Paragens sem correspondência ficam de fora da viagem
(as horas das outras mantêm-se).

Só usa a biblioteca padrão; o texto dos PDFs vem do `pdftotext -layout` (poppler-utils).
"""
import concurrent.futures
import csv
import datetime as dt
import difflib
import gzip
import io
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import time
import unicodedata
import urllib.request
import zipfile

import encaixe_percursos
import tuba_barcelos  # calendário escolar e Páscoa

OSM_PARAGENS = "https://github.com/solobxy/parou-dados/releases/download/osm/paragens-osm.json.gz"
OSM_PERCURSOS = "https://github.com/solobxy/parou-dados/releases/download/osm/percursos-osm.json.gz"
UA = "PAROU.PT/1.0 (horarios de transportes; +https://parou.pt)"

# Redes com os horários neste formato (sistema da Eleven Systems: um PDF por linha em downloads/schedules/).
#   pre = prefixo dos ids; caixa = (lat_min, lat_max, lon_min, lon_max) das paragens do OSM a considerar;
#   rede_osm = texto da etiqueta network do OSM (sem espaços nem acentos) das paragens da rede, preferidas;
#   ficheiro = nome do PDF a partir do número da linha.
REDES = {
    "vdl": {"id": "mobi_vdl", "pre": "vdl", "pagina": "https://mobiviseudaolafoes.pt/Schedule",
            "base": "https://mobiviseudaolafoes.pt/", "ficheiro": "{n}.pdf", "rede_osm": "mobiviseudaolafoes",
            "caixa": (40.2, 41.3, -8.5, -7.1), "cor": "0A7C3E", "minimo_pdfs": 100,
            "agencia": {"agency_id": "mobi_viseu_dao_lafoes", "agency_name": "MobiViseuDãoLafões",
                        "agency_url": "https://mobiviseudaolafoes.pt", "agency_timezone": "Europe/Lisbon",
                        "agency_lang": "pt", "agency_phone": "232 811 175"}},
    # Lamego (Vale do Ave, concessão municipal): linhas urbanas 1–5 e municipais 101–112
    "lamego": {"id": "lamego", "pre": "lam", "pagina": "https://valedoavelamego.pt/Schedule",
               "base": "https://valedoavelamego.pt/", "ficheiro": "LINHA_{n}.pdf", "rede_osm": "transportespublicosdelamego",
               "caixa": (40.95, 41.25, -8.0, -7.6), "cor": "1D5FA6", "minimo_pdfs": 10,
               "agencia": {"agency_id": "lamego", "agency_name": "Transportes de Lamego (Vale do Ave)",
                           "agency_url": "https://valedoavelamego.pt", "agency_timezone": "Europe/Lisbon",
                           "agency_lang": "pt", "agency_phone": "254 099 632"}},
    # Redes do grupo Rodonorte com PDFs noutro formato (lidos por pdf_rodonorte.py; aqui só o que o GTFS precisa)
    "mobicab": {"id": "mobicab", "pre": "mcb", "pagina": "https://mobicab.pt/horarios/", "rede_osm": "mobicab",
                "caixa": (39.6, 40.15, -7.75, -7.2), "cor": "E30613", "minimo_pdfs": 15,
                "agencia": {"agency_id": "mobicab", "agency_name": "Mobicab", "agency_url": "https://mobicab.pt",
                            "agency_timezone": "Europe/Lisbon", "agency_lang": "pt", "agency_phone": "272 247 808"}},
    "vilareal": {"id": "urbanos_vila_real", "pre": "tuvr", "pagina": "https://www.urbanosvilareal.pt/pt/horarios-pdf/",
                 "rede_osm": "urbanosvilareal", "percursos_osm": "tuvr", "caixa": (41.2, 41.4, -7.9, -7.6), "cor": "0072BC", "minimo_pdfs": 12,
                 "agencia": {"agency_id": "urbanos_vila_real", "agency_name": "Urbanos de Vila Real",
                             "agency_url": "https://www.urbanosvilareal.pt", "agency_timezone": "Europe/Lisbon",
                             "agency_lang": "pt", "agency_phone": "259 336 806"}},
}
PAGINA = REDES["vdl"]["pagina"]
BASE = REDES["vdl"]["base"]
REDE_OSM = REDES["vdl"]["rede_osm"]
CAIXA = REDES["vdl"]["caixa"]
AGENCIA = REDES["vdl"]["agencia"]
PRE = "vdl"


def _get(url, timeout=60, tentativas=3):
    erro = None
    for n in range(tentativas):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as err:  # noqa: BLE001
            erro = err
            time.sleep(2 * (n + 1))
    raise RuntimeError(f"{url}: {erro}")


# Linhas com PDF a 02/12/2026. A página de horários monta a lista com JavaScript (a partir da API do operador, que não
# usamos), por isso a lista vem daqui e de uma sondagem dos números 1–999 (pedidos HEAD aos PDFs), que apanha linhas novas.
LINHAS_CONHECIDAS = [
    "11", "12", "23", "24", "100", "101", "102", "103", "104", "105", "106", "107", "108", "109", "110", "111",
    "112", "113", "114", "115", "116", "117", "118", "119", "121", "122", "123", "124", "150", "170", "171",
    "172", "173", "200", "201", "202", "220", "221", "240", "241", "242", "243", "244", "245", "280", "281",
    "282", "300", "301", "302", "303", "330", "331", "332", "350", "351", "352", "353", "354", "355", "356",
    "357", "358", "359", "360", "361", "362", "363", "364", "365", "366", "367", "368", "369", "370", "400",
    "401", "402", "403", "404", "405", "406", "440", "441", "460", "461", "462", "463", "464", "465", "466",
    "467", "500", "501", "502", "503", "504", "505", "600", "601", "602", "603", "604", "605", "630", "640",
    "641", "642", "643", "644", "690", "691", "692", "700", "701", "702", "703", "704", "705", "706", "740",
    "741", "742", "743", "744", "745", "770", "771", "772", "800", "801", "802", "803", "804", "805", "806",
    "807", "808", "809", "810", "830", "831", "832", "833", "850", "851", "852", "853", "854", "855", "856",
    "857", "880", "881", "882", "900", "901", "902", "903", "910", "911", "912", "920", "925", "926", "930",
    "935"
]
LINHAS_CONHECIDAS_REDE = {"vdl": LINHAS_CONHECIDAS, "lamego": ["1", "2", "3", "4", "5"] + [str(n) for n in range(101, 113)]}


def _existe(url):
    try:
        req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status == 200 and "pdf" in (r.headers.get("Content-Type") or "pdf")
    except Exception:  # noqa: BLE001
        return False


def descobrir_pdfs(log=print, rede="vdl"):
    """PDFs das linhas: os da página (se vierem no HTML), os conhecidos e os que a sondagem encontrar."""
    cfg = REDES[rede]
    urls = []
    try:
        urls = links_pdf(_get(cfg["pagina"]).decode("utf-8", "replace"), rede)
    except Exception as err:  # noqa: BLE001
        log(f"  {cfg['id']}: página de horários indisponível ({err})")
    conhecidas = LINHAS_CONHECIDAS_REDE.get(rede, [])
    numeros = [str(n) for n in range(1, 1000)]
    for n in conhecidas:
        if n not in numeros:
            numeros.append(n)
    candidatos = [cfg["base"] + "downloads/schedules/" + cfg["ficheiro"].format(n=n) for n in numeros]
    with concurrent.futures.ThreadPoolExecutor(16) as ex:
        existem = [u for u, ok in zip(candidatos, ex.map(_existe, candidatos)) if ok]
    for u in existem:
        if u not in urls:
            urls.append(u)
    novas = sorted({re.sub(r"\D", "", u.rsplit("/", 1)[1]) for u in existem} - set(conhecidas))
    if novas:
        log(f"  {cfg['id']}: linhas novas encontradas: {', '.join(novas)}")
    return urls


def links_pdf(html, rede="vdl"):
    """Endereços dos PDFs das linhas na página de horários, sem repetidos e pela ordem da página."""
    base = REDES[rede]["base"]
    vistos, out = set(), []
    for m in re.finditer(r'(?:' + re.escape(base) + r')?/?(downloads/schedules/[A-Za-z0-9_.-]+\.pdf)', html or ""):
        u = base + m.group(1)
        if u not in vistos:
            vistos.add(u)
            out.append(u)
    return out


# ---------------------------------------------------------------------------------------------
# Leitura dos PDFs
# ---------------------------------------------------------------------------------------------
HORA = re.compile(r"^\d{1,2}:\d{2}$")
CODIGO = re.compile(r"^[A-Z]+-[A-Z0-9]+$")


def pdf_para_texto(pdf):
    with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
        f.write(pdf)
        f.flush()
        return subprocess.run(["pdftotext", "-layout", f.name, "-"], capture_output=True, check=True).stdout.decode("utf-8", "replace")


def _tokens(texto, desde=0):
    """[(início, fim, texto)] dos pedaços separados por 2 ou mais espaços (um espaço não separa)."""
    return [(m.start() + desde, m.end() + desde, m.group(0)) for m in re.finditer(r"\S+(?: \S+)*", texto)]


PREFIXOS = {"A", "E", "FE", "EPAR", "EIMP", "AGO", "XAGO"}
SUFIXO = re.compile(r"^(U|S|DF|[2-7]+|MAGB|XMAGB)$")
ROTULO = re.compile(r"^(IDA|VOLTA|OUTBOUND|INBOUND)\b")


def juntar_cabecalhos(linhas):
    """Formato de duas linhas (Lamego): «IDA  E A E» por cima de «OUTBOUND  U U 235» -> uma linha «IDA  E-U A-U E-235»,
    com cada código na coluna da linha de baixo. Sem rótulo (linha circular) fica «IDA»."""
    out, i = [], 0
    while i < len(linhas):
        l = linhas[i]
        toks = _tokens(l)
        j = i + 1
        while j < len(linhas) and not linhas[j].strip():
            j += 1
        if toks and j < len(linhas):
            rot = toks[0][2] if ROTULO.match(toks[0][2]) else None
            cima = [t for t in toks if t[2] in PREFIXOS] if rot is None else [t for t in toks[1:] if t[2] in PREFIXOS]
            resto_cima = [t for t in (toks if rot is None else toks[1:]) if t[2] not in PREFIXOS]
            baixo_t = _tokens(linhas[j])
            if baixo_t and ROTULO.match(baixo_t[0][2]):
                baixo_t = baixo_t[1:]
            baixo = [t for t in baixo_t if SUFIXO.match(t[2])]
            if cima and len(cima) == len(baixo) == len(baixo_t) and not resto_cima:
                sentido = "VOLTA" if rot and rot.split()[0] in ("VOLTA", "INBOUND") else "IDA"
                x0 = toks[0][0] if rot else 0
                # cabeçalho já lido: «\x00sentido|x0|código@centro;…» (as colunas ficam onde estão as horas)
                cods = ";".join(f"{c[2]}-{b[2]}@{(b[0] + b[1]) / 2}" for c, b in zip(cima, baixo))
                out.append(f"\x00{sentido}|{x0}|{cods}")
                i = j + 1
                continue
        out.append(l)
        i += 1
    return out


def ler_pdf(texto):
    """Texto de `pdftotext -layout` -> {"linha", "nome", "sentidos": {"IDA"|"VOLTA"|"IDA#2"…: {"codigos", "paragens"}}}.
    Em cada sentido: codigos = [código de cada coluna], paragens = [(nome, [hora ou None por coluna])]. Uma tabela nova
    do mesmo sentido com outras colunas (dias úteis / fins de semana) fica em «IDA#2»; «(cont.)» continua a anterior."""
    linhas = juntar_cabecalhos(texto.replace("\f", "\n").split("\n"))
    cab = next((l for l in linhas if l.strip()), "")
    m = re.match(r"\s*(\S+)\s+(.+?)\s*$", cab)
    if not m:
        raise ValueError(f"cabeçalho inesperado: {cab[:80]!r}")
    out = {"linha": m.group(1), "nome": re.sub(r"\s{2,}", " ", m.group(2).strip()), "sentidos": {}}
    segmentos = None  # [(sentido, x0, x1, [(código, centro)])]
    for l in linhas:
        if l.startswith("\x00"):
            sentido, x0, cods_txt = l[1:].split("|")
            cods = [(c.split("@")[0], float(c.split("@")[1])) for c in cods_txt.split(";")]
            l = None
            toks = [(int(x0), int(x0) + len(sentido), sentido)]
            marcos, sint = [0], cods
        elif re.match(r"^\s*(IDA|VOLTA)\b", l) and any(CODIGO.match(t[2]) for t in _tokens(l)):
            toks = _tokens(l)
            sint = None
        if l is None or (re.match(r"^\s*(IDA|VOLTA)\b", l) and any(CODIGO.match(t[2]) for t in _tokens(l))):
            marcos = [i for i, t in enumerate(toks) if re.match(r"^(IDA|VOLTA)\b", t[2])]
            segmentos = []
            for k, i in enumerate(marcos):
                fim_i = marcos[k + 1] if k + 1 < len(marcos) else len(toks)
                sentido = toks[i][2].split()[0]
                cods = sint if sint is not None else [(t[2], (t[0] + t[1]) / 2) for t in toks[i + 1:fim_i] if CODIGO.match(t[2])]
                x0 = toks[i][0]
                x1 = toks[marcos[k + 1]][0] if k + 1 < len(marcos) else 10 ** 6
                codigos = [c for c, _ in cods]
                continua = "(cont" in toks[i][2]
                chave, n = sentido, 1
                while chave in out["sentidos"] and out["sentidos"][chave]["codigos"] != codigos:
                    if continua:
                        raise ValueError(f"linha {out['linha']}: colunas diferentes na continuação de {sentido}")
                    n += 1
                    chave = f"{sentido}#{n}"
                out["sentidos"].setdefault(chave, {"codigos": codigos, "paragens": []})
                segmentos.append((chave, x0, x1, cods))
            continue
        if segmentos is None or not l.strip():
            continue
        if "Continua na página" in l:
            continue
        if re.match(r"^\s*[A-Z0-9]+-[A-Z0-9]+ \| ", l) or "Este horário anula" in l:
            segmentos = None if "|" in l else segmentos
            continue
        for sentido, x0, x1, cods in segmentos:
            pedaco = l[x0:x1] if len(l) > x0 else ""
            toks = [t for t in _tokens(pedaco, x0) if t[2] != "⬇"]
            if not toks:
                continue
            nome_toks, valores = [], []
            for t in toks:
                partes = t[2].split(" ")
                if all(HORA.match(p) or p == "-" for p in partes):
                    # horas coladas com um só espaço: separa-as pela posição de cada uma
                    pos = t[0]
                    for p in partes:
                        valores.append((pos, pos + len(p), p))
                        pos += len(p) + 1
                elif valores:
                    raise ValueError(f"linha {out['linha']}: texto depois das horas: {t[2]!r}")
                else:
                    nome_toks.append(t[2])
            nome = " ".join(nome_toks).replace("⬇", "").strip()
            if not nome or not cods:
                continue
            horas = [None] * len(cods)
            for a, b, v in valores:
                centro = (a + b) / 2
                j = min(range(len(cods)), key=lambda j: abs(cods[j][1] - centro))
                if v != "-":
                    h, mi = v.split(":")
                    horas[j] = int(h) * 3600 + int(mi) * 60
            out["sentidos"][sentido]["paragens"].append((nome, horas))
    return out


# ---------------------------------------------------------------------------------------------
# Dias de cada código
# ---------------------------------------------------------------------------------------------
def feriado(day):
    if (day.month, day.day) in {(1, 1), (4, 25), (5, 1), (6, 10), (8, 15), (10, 5), (11, 1), (12, 1), (12, 8), (12, 25)}:
        return True
    p = tuba_barcelos._pascoa(day.year)
    return day in (p - dt.timedelta(days=2), p, p + dt.timedelta(days=60))


def circula(codigo, day):
    """A coluna com este código circula neste dia? None = código desconhecido (a viagem fica de fora)."""
    m = re.match(r"^(A|E|FE|EPAR|EIMP|AGO|XAGO|FEXAGO|JUL|VER|INV)-(U|S|DF|[2-7]+|MAGB|XMAGB|MERC)$", codigo)
    if not m:
        return None
    periodo, dias = m.groups()
    wd = day.weekday()  # 0 = segunda
    fer = feriado(day)
    if dias == "U":
        ok_dia = wd < 5 and not fer
    elif dias == "S":
        ok_dia = wd == 5 and not fer
    elif dias == "DF":
        ok_dia = wd == 6 or fer
    elif dias in ("MAGB", "MERC"):  # dias de mercado: datas não publicadas
        return False
    elif dias == "XMAGB":
        ok_dia = 1 <= wd <= 4 and not fer
    else:
        ok_dia = (wd + 2) in {int(c) for c in dias} and not fer
    if not ok_dia:
        return False
    aulas = tuba_barcelos.dia_de_aulas(day)
    if periodo == "A":
        return True
    if periodo == "E":
        return aulas
    if periodo == "FE":
        return not aulas
    if periodo == "EPAR":
        return aulas and day.month in (10, 12, 2, 4, 6)
    if periodo == "EIMP":
        return aulas and day.month in (9, 11, 1, 3, 5)
    if periodo == "AGO":
        return day.month == 8
    if periodo == "XAGO":
        return day.month != 8
    if periodo == "FEXAGO":
        return not aulas and day.month != 8
    if periodo == "JUL":
        return day.month == 7
    if periodo == "VER":
        return day.month in (7, 8)
    if periodo == "INV":
        return day.month not in (7, 8)
    return None


# ---------------------------------------------------------------------------------------------
# Paragens (OpenStreetMap)
# ---------------------------------------------------------------------------------------------
def norm(s):
    s = unicodedata.normalize("NFD", s or "").encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\(([^)]*)\)", r" \1 ", s)  # «Adenodeiro (Centro)» = «Adenodeiro - Centro»
    s = s.replace(" - ", " ").replace("-", " ")
    s = re.sub(r"\bsta\b", "santa", s)
    s = re.sub(r"\bsto\b", "santo", s)
    s = re.sub(r"\bs\b", "sao", s)
    s = re.sub(r"\b(av|avenida)\b", "av", s)
    s = re.sub(r"\b(r|rua)\b", "r", s)
    s = re.sub(r"\b(tv|travessa)\b", "tv", s)
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    s = re.sub(r" [a-d]$| ([0-9])[a-d]$", lambda m: " " + m.group(1) if m.group(1) else "", s)  # lado («Mina A», «1A»)
    s = re.sub(r"\bcruz\b", "cruzamento", s)
    s = re.sub(r"\besc\b", "escola", s)
    s = re.sub(r"\bsec\b", "secundaria", s)
    s = re.sub(r"\bc c transportes\b", "centro coordenador de transportes", s)
    return re.sub(r"\s+", " ", s).strip()


def dist(a, b, c, d):
    x = math.radians(d - b) * math.cos(math.radians((a + c) / 2))
    return math.hypot(x, math.radians(c - a)) * 6371000


def localidade(nome):
    """«Penedono - Câmara» -> «penedono»; «Adenodeiro (Centro)» -> «adenodeiro»; «Arcas» -> «arcas»."""
    base = re.split(r" - |\(", nome or "", maxsplit=1)[0]
    return norm(base)


def resto(nome):
    m = re.split(r" - |\(", nome or "", maxsplit=1)
    return set(norm(m[1]).split()) - {"de", "da", "do", "das", "dos", "e"} if len(m) > 1 else set()


LUGARES_PEQUENOS = {"village", "hamlet", "locality", "neighbourhood", "isolated_dwelling", "quarter", "suburb"}
LUGARES_OSM = "https://github.com/solobxy/parou-dados/releases/download/osm/lugares-osm.json.gz"


def carregar_lugares(caminho=None):
    """Aldeias e bairros do OSM (release «osm»). Sem eles, as paragens só encaixam nas paragens do OSM."""
    try:
        caminho = caminho or os.environ.get("PAROU_OSM_LUGARES")
        corpo = open(caminho, "rb").read() if caminho and os.path.exists(caminho) else _get(LUGARES_OSM, timeout=120)
        if corpo[:2] == b"\x1f\x8b":
            corpo = gzip.decompress(corpo)
        return json.loads(corpo)
    except Exception:  # noqa: BLE001
        return []


class Paragens:
    """Paragens do OSM da região, para dar coordenadas aos nomes dos PDFs.
    Ordem de confiança: nome igual; mesma localidade e resto do nome parecido; nome quase igual; a localidade
    (paragem «Arcas» -> uma paragem de Arcas). Fora isso fica sem coordenadas."""

    def __init__(self, osm, caixa=None, rede_osm=None, lugares=None):
        la0, la1, lo0, lo1 = caixa or CAIXA
        # Aldeias e bairros do OSM: último recurso para uma paragem da aldeia que não está no OSM (fica no centro)
        self.lugares = {}
        for lat, lon, nome, tipo in (lugares or []):
            if tipo in LUGARES_PEQUENOS and la0 <= lat <= la1 and lo0 <= lon <= lo1:
                self.lugares.setdefault(norm(nome), []).append({"lat": lat, "lon": lon, "nome": nome, "ref": "",
                                                               "rede": True, "n": norm(nome), "loc": norm(nome),
                                                               "resto": set()})
        rede_osm = rede_osm or REDE_OSM
        self.todas = []
        for lat, lon, nome, ref, rede, op in osm:
            if not nome or not (la0 <= lat <= la1 and lo0 <= lon <= lo1):
                continue
            da_rede = rede_osm in norm(rede).replace(" ", "") or rede_osm in norm(op).replace(" ", "")
            self.todas.append({"lat": lat, "lon": lon, "nome": nome, "ref": ref, "rede": da_rede, "n": norm(nome),
                               "loc": localidade(nome), "resto": resto(nome)})
        self.por_nome, self.por_loc = {}, {}
        for p in self.todas:
            self.por_nome.setdefault(p["n"], []).append(p)
            self.por_loc.setdefault(p["loc"], []).append(p)
        self.nomes = list(self.por_nome)
        self._parecidos = {}

    def candidatas(self, nome):
        """[(paragem, custo)] — custo maior = correspondência menos certa (soma-se à distância, em metros)."""
        n = norm(nome)
        if n in self.por_nome:
            return [(p, 0) for p in self.por_nome[n]]
        loc, r = localidade(nome), resto(nome)
        mesma = self.por_loc.get(loc, [])
        if r and mesma:
            pont = []
            for p in mesma:
                if p["resto"]:
                    j = len(r & p["resto"]) / len(r | p["resto"])
                    if j >= 0.34:
                        pont.append((p, int((1 - j) * 400)))
            if pont:
                return pont
        if n not in self._parecidos:
            perto = difflib.get_close_matches(n, self.nomes, n=1, cutoff=0.92)
            self._parecidos[n] = self.por_nome[perto[0]] if perto else []
        if self._parecidos[n]:
            return [(p, 100) for p in self._parecidos[n]]
        if mesma:
            return [(p, 700) for p in mesma]
        lug = self.lugares.get(loc) or self.lugares.get(n)
        if lug:
            return [(p, 900) for p in lug]
        return []

    def encaixar(self, nomes, horas=None, certas=None):
        """certas[i] = paragem já encontrada pelo percurso da linha (encaixe_percursos), que serve de âncora.
        Para os nomes de um percurso, por ordem, (paragem do OSM, exata?) de cada um, ou None.
        horas[i] = horas da paragem i por coluna: a distância entre duas paragens seguidas tem de caber no tempo
        entre elas (até 80 km/h), para não ir buscar uma paragem com o mesmo nome noutra aldeia."""
        cands = [[(certas[i], 0)] if certas and certas[i] else self.candidatas(n) for i, n in enumerate(nomes)]
        out = [None] * len(nomes)
        ordem = [i for i, c in enumerate(cands) if c]
        if not ordem:
            return out

        def segundos(a, b):
            if horas:
                d = [abs(hb - ha) for ha, hb in zip(horas[a], horas[b]) if ha is not None and hb is not None]
                if d:
                    return min(d)
            return abs(b - a) * 120

        # âncora: a primeira com uma só candidata exata; senão a primeira exata; senão a primeira
        anc = next((i for i in ordem if len(cands[i]) == 1 and cands[i][0][1] == 0),
                   next((i for i in ordem if cands[i][0][1] == 0), ordem[0]))
        p0, c0 = min(cands[anc], key=lambda pc: (pc[1], not pc[0]["rede"]))
        out[anc] = (p0, c0 == 0)
        for passo in (1, -1):
            ant, ant_i = p0, anc
            i = anc + passo
            while 0 <= i < len(nomes):
                if cands[i]:
                    limite = max(1200, 80 / 3.6 * segundos(ant_i, i) + 600)
                    ok = []
                    for pc in cands[i]:
                        d = dist(ant["lat"], ant["lon"], pc[0]["lat"], pc[0]["lon"])
                        if d <= (limite if pc[1] < 700 or pc[1] >= 900 else min(limite, 4000)):
                            ok.append((d + pc[1] + (0 if pc[0]["rede"] else 300), pc))
                    if ok:
                        melhor, custo = min(ok, key=lambda x: x[0])[1]
                        out[i] = (melhor, custo == 0)
                        ant, ant_i = melhor, i
                i += passo
        # Verificação final: duas paragens seguidas longe demais para o tempo entre elas -> tira a menos certa
        for _ in range(3):
            feitas = [i for i, o in enumerate(out) if o]
            pares = set(zip(feitas, feitas[1:]))
            for j in range(len(horas[0]) if horas else 0):  # também seguidas dentro de cada viagem
                com_hora = [i for i in feitas if horas[i][j] is not None]
                pares |= set(zip(com_hora, com_hora[1:]))
            mudou = False
            for a, b in sorted(pares):
                if not (out[a] and out[b]):
                    continue
                pa, pb = out[a][0], out[b][0]
                d = dist(pa["lat"], pa["lon"], pb["lat"], pb["lon"])
                if d > 2000 and d > 90 / 3.6 * max(segundos(a, b), 60):
                    tira = b if out[a][1] or not out[b][1] else a
                    if certas and certas[tira] and certas[a if tira == b else b]:
                        continue
                    out[tira] = None
                    mudou = True
            if not mudou:
                break
        return out


# ---------------------------------------------------------------------------------------------
# GTFS
# ---------------------------------------------------------------------------------------------
def _hhmmss(seg):
    return f"{seg // 3600:02d}:{seg // 60 % 60:02d}:{seg % 60:02d}"


def _csv(campos, linhas):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=campos, lineterminator="\n", extrasaction="ignore")
    w.writeheader()
    w.writerows(linhas)
    return buf.getvalue()


def carregar_percursos(rede, caminho=None):
    """{linha: [paragens por ordem de cada percurso]} da rede, do OSM (release «osm»). Vazio se não houver."""
    try:
        caminho = caminho or os.environ.get("PAROU_OSM_PERCURSOS")
        corpo = open(caminho, "rb").read() if caminho and os.path.exists(caminho) else _get(OSM_PERCURSOS, timeout=120)
        if corpo[:2] == b"\x1f\x8b":
            corpo = gzip.decompress(corpo)
        todos = json.loads(corpo)
    except Exception:  # noqa: BLE001
        return {}
    etiquetas, fora = (REDES[rede]["rede_osm"], REDES[rede].get("percursos_osm") or REDES[rede]["rede_osm"]), {}
    for p in todos:
        if any(e in norm(p.get(c)).replace(" ", "") for e in etiquetas for c in ("network", "operator")):
            fora.setdefault(linha_osm(p.get("ref")), []).append(encaixe_percursos.paragens_do_percurso(p))
    return fora


def linha_osm(ref):
    """«Linha 4», «L4» e «04» são a linha 4."""
    return re.sub(r"^(linha|l)\s*(?=\d)", "", (ref or "").strip().lower()).lstrip("0")


def posicoes_pelos_percursos(tabelas, percursos):
    """{(linha, sentido): [paragem do OSM ou None]} e o nome mais usado nos PDFs para cada paragem. Uma paragem que a linha
    não encontrou no seu percurso, mas que outra linha da rede já encontrou com o mesmo nome, fica nesse sítio."""
    pos, nomes_de, onde = {}, {}, {}
    for t in tabelas:
        for sentido, q in t["sentidos"].items():
            nomes = [n for n, _ in q["paragens"]]
            r = encaixe_percursos.encaixar(nomes, [h for _, h in q["paragens"]], percursos.get(linha_osm(t["linha"]), []))
            pos[t["linha"], sentido] = [{"lat": x[0], "lon": x[1], "nome": x[2], "ref": x[3], "rede": True} if x else None for x in r]
            for n, x in zip(nomes, pos[t["linha"], sentido]):
                if x:
                    k = x["ref"] or "%.5f_%.5f" % (x["lat"], x["lon"])
                    nomes_de.setdefault(k, {}).setdefault(n, 0)
                    nomes_de[k][n] += 1
                    onde.setdefault(norm(n), {})[k] = x
    for t in tabelas:
        for sentido, q in t["sentidos"].items():
            r = pos[t["linha"], sentido]
            for i, (n, horas) in enumerate(q["paragens"]):
                if r[i] or norm(n) not in onde or not any(h is not None for h in horas):
                    continue
                viz = [r[k] for k in list(range(i - 1, -1, -1))[:4] + list(range(i + 1, len(r)))[:4] if r[k]]
                op = list(onde[norm(n)].values())
                if viz:
                    d, x = min(((dist(o["lat"], o["lon"], viz[0]["lat"], viz[0]["lon"]), o) for o in op), key=lambda y: y[0])
                    if d <= 6000:
                        r[i] = x
                elif max(dist(op[0]["lat"], op[0]["lon"], o["lat"], o["lon"]) for o in op) < 400:
                    r[i] = op[0]
    return pos, {k: max(v, key=lambda n: (v[n], -len(n))) for k, v in nomes_de.items()}


def construir_gtfs(tabelas, osm, hoje, dias, log=print, rede="vdl", lugares=None, percursos=None):
    cfg = REDES[rede]
    PRE, AGENCIA = cfg["pre"], cfg["agencia"]
    paragens = Paragens(osm, cfg["caixa"], cfg["rede_osm"], lugares)
    datas = [hoje + dt.timedelta(days=n) for n in range(-1, dias)]
    stops, routes, trips, times, cal = {}, [], [], [], {}
    rel = {"linhas": 0, "viagens": 0, "paragens_pdf": 0, "paragens_encaixadas": 0, "pelo_percurso": 0, "codigos_desconhecidos": set()}
    pos, nome_de = posicoes_pelos_percursos(tabelas, percursos or {})

    def stop_id(nome_pdf, p, exata):
        """Paragem com o nome do horário oficial; a mesma paragem do OSM com outro nome no PDF fica à parte."""
        chave = p["ref"] or ("%.5f_%.5f" % (p["lat"], p["lon"]))
        if chave in nome_de:                    # encaixada pelo percurso: uma só paragem, com o nome mais usado nos PDFs
            nome_pdf, exata = nome_de[chave], True
        sid = f"{PRE}:{chave}" if exata else f"{PRE}:{chave}:{norm(nome_pdf).replace(' ', '_')[:40]}"
        if sid not in stops:
            stops[sid] = {"stop_id": sid, "stop_name": nome_pdf, "stop_lat": p["lat"], "stop_lon": p["lon"]}
        return sid

    for t in tabelas:
        rid = f"{PRE}:{t['linha']}"
        teve = False
        for sentido, s in t["sentidos"].items():
            nomes = [n for n, _ in s["paragens"]]
            certas = pos[t["linha"], sentido]
            encaixe = paragens.encaixar(nomes, [h for _, h in s["paragens"]], certas)
            com_hora = [any(x is not None for x in h) for _, h in s["paragens"]]       # sem horas = título repetido na página
            rel["paragens_pdf"] += sum(com_hora)
            rel["paragens_encaixadas"] += sum(1 for e, c in zip(encaixe, com_hora) if e and c)
            rel["pelo_percurso"] += sum(1 for e, c in zip(certas, com_hora) if e and c)
            for j, cod in enumerate(s["codigos"]):
                dias_ok = [d for d in datas if circula(cod, d)]
                if circula(cod, hoje) is None:
                    rel["codigos_desconhecidos"].add(cod)
                    continue
                if not dias_ok:
                    continue
                paragens_viagem = [((nome, encaixe[i]), h[j]) for i, (nome, h) in enumerate(s["paragens"]) if h[j] is not None and encaixe[i]]
                if len(paragens_viagem) < 2:
                    continue
                # horas sempre a subir (passagem da meia-noite)
                seq, ultimo, extra = [], -1, 0
                for p, h in paragens_viagem:
                    h += extra
                    if h < ultimo - 6 * 3600:
                        extra += 86400
                        h += 86400
                    seq.append((p, max(h, ultimo)))
                    ultimo = max(h, ultimo)
                sid = f"{PRE}:{'-'.join(d.strftime('%Y%m%d') for d in dias_ok[:1])}:{cod}:{len(dias_ok)}:{hash(tuple(dias_ok)) & 0xffffff:x}"
                if sid not in cal:
                    cal[sid] = dias_ok
                tid = f"{PRE}:{t['linha']}:{sentido[0]}{sentido.split('#')[1] if '#' in sentido else ''}:{j}"
                trips.append({"route_id": rid, "service_id": sid, "trip_id": tid,
                              "trip_headsign": seq[-1][0][0], "direction_id": 0 if sentido.startswith("IDA") else 1})
                for k, (p, h) in enumerate(seq):
                    times.append({"trip_id": tid, "arrival_time": _hhmmss(h), "departure_time": _hhmmss(h),
                                  "stop_id": stop_id(p[0], p[1][0], p[1][1]), "stop_sequence": k + 1})
                rel["viagens"] += 1
                teve = True
        if teve:
            routes.append({"route_id": rid, "agency_id": AGENCIA["agency_id"], "route_short_name": t["linha"],
                           "route_long_name": t["nome"], "route_type": 3, "route_color": cfg["cor"], "route_text_color": "FFFFFF"})
            rel["linhas"] += 1
    caldates = [{"service_id": sid, "date": d.strftime("%Y%m%d"), "exception_type": 1} for sid, ds in cal.items() for d in ds]
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("agency.txt", _csv(list(AGENCIA), [AGENCIA]))
        z.writestr("stops.txt", _csv(["stop_id", "stop_name", "stop_lat", "stop_lon"], stops.values()))
        z.writestr("routes.txt", _csv(["route_id", "agency_id", "route_short_name", "route_long_name", "route_type",
                                       "route_color", "route_text_color"], routes))
        z.writestr("trips.txt", _csv(["route_id", "service_id", "trip_id", "trip_headsign", "direction_id"], trips))
        z.writestr("stop_times.txt", _csv(["trip_id", "arrival_time", "departure_time", "stop_id", "stop_sequence"], times))
        z.writestr("calendar_dates.txt", _csv(["service_id", "date", "exception_type"], caldates))
    rel["codigos_desconhecidos"] = sorted(rel["codigos_desconhecidos"])
    rel["paragens"] = len(stops)
    log(f"  {cfg['id']}: {rel}")
    return b.getvalue(), rel


def carregar_osm(caminho=None):
    caminho = caminho or os.environ.get("PAROU_OSM_PARAGENS")
    corpo = open(caminho, "rb").read() if caminho and os.path.exists(caminho) else _get(OSM_PARAGENS, timeout=120)
    if corpo[:2] == b"\x1f\x8b":
        corpo = gzip.decompress(corpo)
    return json.loads(corpo)


def descarregar_e_converter(log=print, hoje=None, dias=17, rede="vdl", minimo_encaixe=0.7):
    cfg = REDES[rede]
    hoje = hoje or dt.date.today()
    urls = descobrir_pdfs(log, rede)
    if len(urls) < cfg["minimo_pdfs"]:
        raise ValueError(f"só {len(urls)} PDFs de linhas (esperava pelo menos {cfg['minimo_pdfs']})")
    log(f"  {cfg['id']}: {len(urls)} PDFs de linhas")
    tabelas, falhas = [], []

    def um(u):
        return ler_pdf(pdf_para_texto(_get(u)))

    with concurrent.futures.ThreadPoolExecutor(6) as ex:
        futs = {ex.submit(um, u): u for u in urls}
        for f in concurrent.futures.as_completed(futs):
            try:
                tabelas.append(f.result())
            except Exception as err:  # noqa: BLE001
                falhas.append(f"{futs[f]}: {err}")
    if falhas:
        log(f"  {cfg['id']}: {len(falhas)} PDFs não lidos (ex.: {falhas[0][:200]})")
    if len(falhas) > len(urls) * 0.1:
        raise ValueError(f"demasiados PDFs não lidos ({len(falhas)}/{len(urls)})")
    tabelas.sort(key=lambda t: (len(t["linha"]), t["linha"]))
    corpo, rel = construir_gtfs(tabelas, carregar_osm(), hoje, dias, log=log, rede=rede, lugares=carregar_lugares(),
                                percursos=carregar_percursos(rede))
    if rel["paragens_encaixadas"] < rel["paragens_pdf"] * minimo_encaixe:
        raise ValueError(f"poucas paragens com coordenadas ({rel['paragens_encaixadas']}/{rel['paragens_pdf']})")
    return corpo


if __name__ == "__main__":
    # Ensaio local: python3 pdf_vdl.py pasta_dos_pdfs paragens-osm.json saida.zip [AAAA-MM-DD] [rede] [prefixo dos ficheiros]
    pasta, osm, saida = sys.argv[1:4]
    hoje = dt.date.fromisoformat(sys.argv[4]) if len(sys.argv) > 4 else dt.date.today()
    rede = sys.argv[5] if len(sys.argv) > 5 else "vdl"
    prefixo = sys.argv[6] if len(sys.argv) > 6 else ""
    tabs = []
    for nome in sorted(os.listdir(pasta)):
        if nome.endswith(".pdf") and nome.startswith(prefixo):
            try:
                tabs.append(ler_pdf(pdf_para_texto(open(os.path.join(pasta, nome), "rb").read())))
            except Exception as err:  # noqa: BLE001
                print("FALHOU", nome, err)
    corpo, rel = construir_gtfs(tabs, carregar_osm(osm), hoje, 17, rede=rede, lugares=carregar_lugares(os.environ.get("LUGARES")),
                                percursos=carregar_percursos(rede))
    open(saida, "wb").write(corpo)
