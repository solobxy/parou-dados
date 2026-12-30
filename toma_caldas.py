#!/usr/bin/env python3
"""TOMA (transportes urbanos das Caldas da Rainha): horários em PDF -> GTFS. Pedido por um utilizador na Comunidade a 30/12/2026.

A Câmara publica um PDF por linha em https://www.mcr.pt/viver/toma: uma coluna por paragem, com a hora certa em cada uma. As horas
leem-se do PDF em cada construção (pelo sítio de cada palavra na página); o nome e a ordem das paragens estão aqui, porque no PDF
vêm escritos na diagonal. Se o número de colunas mudar, o ficheiro é recusado e ficam os horários anteriores.

Coordenadas: o mapa oficial da Linha Verde marca todas as paragens da cidade com um ponto. Alinhado com as paragens do
OpenStreetMap (erro mediano de 7 m em 29 paragens), dá o sítio de cada uma; os percursos das outras linhas alinham-se com ele. As
que o mapa não marca (troços novos de 2021) estão em APROX: ficam no percurso, a menos de ~150 m.

Dias: úteis e sábados; não há aos domingos e feriados. Dias especiais: aviso da Rodoviária do Oeste de 3/12/2026.
Só usa a biblioteca padrão e o `pdftotext` (poppler-utils)."""
import csv
import datetime as dt
import html
import io
import os
import re
import subprocess
import sys
import tempfile
import urllib.request
import zipfile

import tuba_barcelos

PAGINA = "https://www.mcr.pt/viver/toma"
UA = "Mozilla/5.0 (compatible; PAROU/1.0; +https://parou.pt)"
AGENCIA = {"agency_id": "toma_caldas", "agency_name": "TOMA (Caldas da Rainha)", "agency_url": PAGINA,
           "agency_timezone": "Europe/Lisbon", "agency_lang": "pt", "agency_phone": "+351 262 240 000"}

P = {  # id: (nome, lat, lon)
    "rainha": ("Rainha", 39.402499, -9.135856), "parque": ("Parque", 39.399854, -9.135208),
    "cartes": ("Centro de Artes", 39.399203, -9.130627), "avenal_escola": ("Avenal (Escola)", 39.398051, -9.127581),
    "avenal": ("Avenal", 39.396667, -9.129418), "paroquial": ("Centro Paroquial", 39.398084, -9.13258),
    "esad": ("ESAD", 39.396128, -9.13583), "sjdeus": ("São João de Deus", 39.397277, -9.137759),
    "ebi": ("EBI Santo Onofre", 39.39809, -9.141873), "morenas_ji": ("Morenas (Jardim de Infância)", 39.396954, -9.146927),
    "rdl": ("Bairro Rainha D. Leonor", 39.398104, -9.146855), "morenas": ("Morenas", 39.399685, -9.14435),
    "eteo_n": ("ETEO", 39.401155, -9.140821), "eteo_s": ("ETEO", 39.401206, -9.141055), "ponte": ("Ponte", 39.403506, -9.139482),
    "bponte": ("Bairro da Ponte", 39.406076, -9.140279), "fluminosa": ("Fonte Luminosa", 39.408773, -9.142588),
    "csaude": ("Centro de Saúde", 39.411406, -9.139872), "cp": ("Estação CP", 39.406544, -9.139372),
    "camara": ("Câmara Municipal", 39.406769, -9.136831), "camara_azul": ("Câmara Municipal", 39.407427, -9.135984),
    "rodoviaria": ("Rodoviária", 39.406085, -9.13352), "bicas": ("Cinco Bicas", 39.405173, -9.131903),
    "hosp_o": ("Hospital", 39.405708, -9.130187), "hosp_e": ("Hospital", 39.405419, -9.129462),
    "chafariz": ("Chafariz", 39.407226, -9.133055), "montepio": ("Montepio", 39.406457, -9.134806),
    "hgg": ("Heróis da Grande Guerra", 39.40469, -9.135332), "catolica": ("Católica", 39.406374, -9.128558),
    "catolica_azul": ("Católica", 39.405864, -9.127426), "encsol": ("Encosta do Sol", 39.408352, -9.130191),
    "bazul": ("Bairro Azul", 39.4043, -9.1386), "biblioteca": ("Biblioteca", 39.402777, -9.141984),
    "cencal": ("CENCAL", 39.404504, -9.146772), "qp1": ("Quinta dos Pinheiros 1", 39.40345, -9.1492),
    "usf": ("Unidade de Saúde Santo Onofre", 39.4018, -9.1480), "qp2": ("Quinta dos Pinheiros 2", 39.4040, -9.1498),
    "hurb": ("Hortas Urbanas", 39.40675, -9.1533), "rugby": ("Rugby", 39.407853, -9.153028),
    "piscinas": ("Piscinas", 39.411988, -9.152397), "car_e": ("CAR Badminton", 39.411288, -9.149896),
    "car_o": ("CAR Badminton", 39.411244, -9.15023), "arneiros": ("Arneiros", 39.410086, -9.147353),
    "mercado": ("Mercado", 39.408071, -9.121269), "belver": ("Belver", 39.40606, -9.120604), "psp": ("PSP", 39.409528, -9.136878),
    "canarios_ac": ("Quinta dos Canários (Avelar Couto)", 39.412672, -9.132897),
    "canarios_hn": ("Quinta dos Canários (Hotel)", 39.413306, -9.133846), "canarios_hs": ("Quinta dos Canários (Hotel)", 39.413357, -9.134017),
    "hortas_o": ("Hortas", 39.41328, -9.136841), "hortas_e": ("Hortas", 39.41338, -9.13672),
    "cutileira_o": ("Cutileira", 39.4129, -9.1380), "cutileira_e": ("Cutileira", 39.4124, -9.1373),
    "cescolar": ("Centro Escolar Santo Onofre", 39.41125, -9.1428), "cnova_n": ("Cidade Nova", 39.412966, -9.142252),
    "cnova_s": ("Cidade Nova", 39.41328, -9.142503), "badajoz_o": ("Badajoz", 39.413662, -9.144855), "badajoz_e": ("Badajoz", 39.413578, -9.145358),
    "expoeste_s": ("Expoeste", 39.412784, -9.145515), "expoeste_n": ("Expoeste", 39.412405, -9.145422),
    "proenca_s": ("Raul Proença", 39.411818, -9.146707), "proenca_n": ("Raul Proença", 39.41149, -9.146613),
    "djoao": ("D. João II", 39.41215, -9.1488), "eb23": ("Escola EB 2,3 D. João II", 39.4099, -9.133299), "colegio": ("Colégio", 39.408221, -9.150353),
    "sabao": ("Fábrica do Sabão", 39.406772, -9.155811), "aguas": ("Águas Santas", 39.4030, -9.1587), "timor": ("Mártires de Timor", 39.3987, -9.1525),
    "pmanso": ("Quinta do Pinheiro Manso", 39.4002, -9.1527), "fruta": ("Praça da Fruta", 39.404201, -9.133214),
    "colina": ("Colina do Sol", 39.407413, -9.124499), "srita": ("Santa Rita", 39.410395, -9.12604),
    "resid": ("Residências Montepio", 39.410846, -9.128387), "coutinho": ("Gago Coutinho", 39.411623, -9.128203),
    "mafra": ("Manuel Mafra", 39.405192, -9.141549), "juventude": ("Centro da Juventude", 39.402625, -9.141368),
}
APROX = {"bazul", "qp1", "usf", "qp2", "hurb", "cutileira_o", "cutileira_e", "cescolar", "aguas", "timor", "pmanso"}

LINHAS = {  # chave: (nome do ficheiro, route_id, sentido, destino, paragens)
    "laranja": ("Horario_da_Linha_Laranja", "LARANJA", 0, "Circular (Rodoviária – Santo Onofre)",
                "rodoviaria bicas hosp_e catolica encsol chafariz montepio hgg rainha bazul biblioteca cencal qp1 usf morenas qp2 hurb rugby "
                "piscinas car_e arneiros fluminosa csaude cp camara"),
    "verde": ("Horario_da_Linha_Verde", "VERDE", 0, "Circular (Avenal – Morenas – Estação)",
              "rainha parque cartes avenal_escola avenal paroquial esad sjdeus ebi morenas_ji rdl morenas eteo_n ponte bponte fluminosa csaude "
              "cp camara rodoviaria bicas hosp_o chafariz montepio hgg"),
    "azul_np": ("Horario_da_Linha_Azul_Sentido_Nascente_Poente", "AZUL", 0, "Rugby / Colégio",
                "mercado belver hosp_o bicas chafariz montepio camara_azul psp canarios_ac canarios_hn hortas_o cutileira_o csaude cescolar "
                "cnova_n badajoz_o expoeste_n proenca_n djoao car_o colegio rugby hurb sabao aguas timor pmanso"),
    "azul_pn": ("Horario_da_Linha_Azul_Sentido_Poente_Nascente", "AZUL", 1, "Mercado",
                "pmanso timor aguas sabao hurb rugby piscinas car_e arneiros proenca_s expoeste_s badajoz_e cnova_s cescolar csaude "
                "cutileira_e hortas_e canarios_hs canarios_ac eb23 montepio hgg rainha fruta hosp_e catolica_azul colina srita resid coutinho mercado"),
    "reforco": ("Horario_do_Reforco_da_Linha_Verde_do_TOMA_Cidade_Nova_EBI_Sto_Onofre", "VERDE", 1, "EBI Santo Onofre (reforço escolar)",
                "cnova_s fluminosa mafra juventude eteo_s ebi"),
}
ROTAS = {"LARANJA": ("Laranja", "TOMA Linha Laranja", "F39200"), "VERDE": ("Verde", "TOMA Linha Verde", "009F85"),
         "AZUL": ("Azul", "TOMA Linha Azul", "1F3FD1")}
# Aviso da RDO de 3/12/2026: a 24 e 31/12 só as viagens que acabam até esta hora; a 26/12 não há serviço
ESPECIAIS = {dt.date(2026, 12, 24): {"laranja": 968, "verde": 962, "azul_np": 954, "azul_pn": 927},
             dt.date(2026, 12, 31): {"laranja": 968, "verde": 962, "azul_np": 954, "azul_pn": 927},
             dt.date(2026, 12, 26): {}}
FERIADO_MUNICIPAL = (5, 15)


def _get(url, timeout=60):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=timeout) as r:  # noqa: S310
        return r.read()


def ligacoes(pagina):
    """{nome do ficheiro sem .pdf: endereço} dos PDFs do TOMA na página da Câmara (o endereço traz um código que muda)."""
    out = {}
    for m in re.finditer(r"/uploads/[^\"'\\\s<>]*?/([^/\"'\\\s<>]+)\.pdf(?:\?file=[\w\-=%]+)?", html.unescape(pagina)):
        out.setdefault(m.group(1), "https://www.mcr.pt" + m.group(0))
    return out


def palavras(pdf):
    """[(x0, y0, x1, y1, texto)] de um PDF de uma página"""
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "h.pdf")
        with open(p, "wb") as f:
            f.write(pdf)
        x = subprocess.run(["pdftotext", "-bbox", p, "-"], check=True, capture_output=True, timeout=60).stdout.decode("utf-8", "replace")
    return [(*map(float, m.groups()[:4]), html.unescape(m.group(5))) for m in
            re.finditer(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*?)</word>', x)]


def ler_tabela(ws, colunas):
    """[(y, [minutos ou None por coluna])] de cima para baixo. Recusa a tabela se as horas não caírem em exatamente `colunas` colunas."""
    horas = [((a + c) / 2, (b + d) / 2, int(t.split(":")[0]) * 60 + int(t.split(":")[1])) for a, b, c, d, t in ws if re.fullmatch(r"\d{1,2}:\d{2}", t)]
    if not horas:
        raise ValueError("o PDF não tem horas")
    xs = []
    for x in sorted(h[0] for h in horas):
        if xs and x - xs[-1][-1] < 8:
            xs[-1].append(x)
        else:
            xs.append([x])
    if len(xs) != colunas:
        raise ValueError(f"a tabela tem {len(xs)} colunas e esperavam-se {colunas}")
    cx = [sum(g) / len(g) for g in xs]
    linhas = []
    for x, y, m in sorted(horas, key=lambda h: h[1]):
        if not linhas or y - linhas[-1][0] > 4:
            linhas.append([y, [None] * colunas])
        k = min(range(colunas), key=lambda i: abs(cx[i] - x))
        if linhas[-1][1][k] is not None:
            raise ValueError("duas horas na mesma casa da tabela")
        linhas[-1][1][k] = m
    for _, v in linhas:
        t = [m for m in v if m is not None]
        if len(t) < 2 or any(b < a or b - a > 12 for a, b in zip(t, t[1:])):
            raise ValueError(f"viagem com horas fora de ordem: {t}")
    return linhas


def viagens(chave, ws):
    """[(dias 'du' | 'sab' | 'escola', [minutos ou None])]"""
    tab = ler_tabela(ws, len(LINHAS[chave][4].split()))
    if chave == "reforco":
        return [("escola", v) for _, v in tab]
    if chave.startswith("azul"):
        # dois blocos, dias úteis em cima e sábado em baixo: a hora volta ao princípio
        ini = [next(m for m in v if m is not None) for _, v in tab]
        corte = [i for i in range(1, len(ini)) if ini[i] < ini[i - 1]]
        if len(corte) != 1:
            raise ValueError(f"Linha Azul: esperavam-se dois blocos (dias úteis e sábado), há {len(corte) + 1}")
        return [("du", v) for _, v in tab[:corte[0]]] + [("sab", v) for _, v in tab[corte[0]:]]
    # Laranja e Verde: o sábado são as viagens dentro da caixa, da 2.ª à que começa antes das 14h (o serviço de sábado acaba às 14h30)
    out = [("du", v) for _, v in tab]
    if not any("BADO" in w[4].upper().replace("Á", "A") for w in ws):
        raise ValueError("a tabela já não diz quais são as viagens de sábado")
    return out + [("sab", v) for _, v in tab[1:] if v[0] < 14 * 60]


def tipo_de_dia(d):
    return None if d.weekday() == 6 or tuba_barcelos.feriado(d) or (d.month, d.day) == FERIADO_MUNICIPAL else "sab" if d.weekday() == 5 else "du"


def construir(tabelas, hoje, dias):
    trips, times, cal = [], [], []
    datas = [hoje + dt.timedelta(days=k) for k in range(-1, dias)]
    usadas = set()
    for chave, vs in tabelas.items():
        _, rota, sentido, destino, par = LINHAS[chave]
        par = par.split()
        for tipo, v in vs:
            cel = [(p, m) for p, m in zip(par, v) if m is not None]
            fim = cel[-1][1]
            ds = []
            for d in datas:
                t = tipo_de_dia(d)
                if d in ESPECIAIS:
                    if fim <= ESPECIAIS[d].get(chave, 0) and tipo == "du":
                        ds.append(d)
                elif t == tipo or (tipo == "escola" and t == "du" and tuba_barcelos.dia_de_aulas(d)):
                    ds.append(d)
            if not ds:
                continue
            tid = f"{chave}-{tipo}-{cel[0][1] // 60:02d}{cel[0][1] % 60:02d}"
            sid = f"S-{tid}"
            cal += [{"service_id": sid, "date": d.strftime("%Y%m%d"), "exception_type": 1} for d in ds]
            fim_nome = destino
            if chave == "azul_np":
                fim_nome = P[cel[-1][0]][0]
            trips.append({"route_id": rota, "service_id": sid, "trip_id": tid, "trip_headsign": fim_nome, "direction_id": sentido})
            for n, (p, m) in enumerate(cel, 1):
                usadas.add(p)
                h = f"{m // 60:02d}:{m % 60:02d}:00"
                times.append({"trip_id": tid, "arrival_time": h, "departure_time": h, "stop_id": p, "stop_sequence": n})
    ficheiros = {
        "agency.txt": [AGENCIA],
        "routes.txt": [{"route_id": r, "agency_id": "toma_caldas", "route_short_name": c, "route_long_name": n, "route_type": 3, "route_color": cor,
                        "route_text_color": "FFFFFF"} for r, (c, n, cor) in ROTAS.items()],
        "stops.txt": [{"stop_id": p, "stop_name": P[p][0], "stop_lat": P[p][1], "stop_lon": P[p][2]} for p in sorted(usadas)],
        "trips.txt": trips, "stop_times.txt": times, "calendar_dates.txt": cal}
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        for nome, regs in ficheiros.items():
            s = io.StringIO()
            w = csv.DictWriter(s, list(regs[0]))
            w.writeheader()
            w.writerows(regs)
            z.writestr(nome, s.getvalue())
    return b.getvalue()


def descarregar_e_converter(log=print, hoje=None, dias=40):
    lig = ligacoes(_get(PAGINA).decode("utf-8", "replace"))
    tabelas = {}
    for chave, (nome, *_r) in LINHAS.items():
        if nome not in lig:
            raise ValueError(f"TOMA: a página da Câmara já não tem o ficheiro {nome}.pdf")
        try:
            tabelas[chave] = viagens(chave, palavras(_get(lig[nome])))
        except ValueError as err:
            raise ValueError(f"TOMA {chave}: {err}") from err
    log(f"  toma_caldas: viagens lidas {({k: len(v) for k, v in tabelas.items()})}")
    return construir(tabelas, hoje or dt.date.today(), dias)


if __name__ == "__main__":
    with open(sys.argv[1], "wb") as fh:
        fh.write(descarregar_e_converter())
