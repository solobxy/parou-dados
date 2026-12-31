#!/usr/bin/env python3
"""AzoresBus (São Miguel): da API do operador ao GTFS, com dados pequenos feitos à mão (sem rede).
Uso: python auditoria/test_azoresbus.py"""
import csv
import datetime
import io
import os
import sys
import zipfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import azoresbus as A  # noqa: E402

falhas = 0


def ok(nome, cond, extra=""):
    global falhas
    if not cond:
        falhas += 1
    print("OK     " if cond else "FALHOU ", nome, extra)


ok("nome: abreviaturas e parênteses", A.nome_bonito("P. DELGADA (LG. ALMIRANTE DUNN)") == "P. Delgada (Lg. Almirante Dunn)", A.nome_bonito("P. DELGADA (LG. ALMIRANTE DUNN)"))
ok("nome: «via» e «e» em minúsculas", A.nome_bonito("PONTA DELGADA - SETE CIDADES (VIA CANDELÁRIA E MOSTEIROS)") == "Ponta Delgada - Sete Cidades (via Candelária e Mosteiros)")
ok("nome: códigos ficam (EB1, ER3-1A)", A.nome_bonito("PICO DA PEDRA (X ER3-1A)") == "Pico da Pedra (X ER3-1A)" and A.nome_bonito("ARRIFES (EB1) - RELVA") == "Arrifes (EB1) - Relva", A.nome_bonito("PICO DA PEDRA (X ER3-1A)"))
ok("nome já com minúsculas não muda", A.nome_bonito("Ribeira Grande") == "Ribeira Grande")
ok("polyline do Google", [tuple(round(x, 3) for x in p) for p in A.descodificar_polyline("_p~iF~ps|U_ulLnnqC_mqNvxq`@")] == [(38.5, -120.2), (40.7, -120.95), (43.252, -126.453)])

st = lambda i, nome, la, lo: {"id": str(i), "name": nome, "nameShort": str(1000 + i), "position": {"lat": la, "lon": lo}}  # noqa: E731
P = [st(1, "P. DELGADA (ALFÂNDEGA)", 37.7376, -25.6704), st(2, "RIBEIRA GRANDE (TERMINAL)", 37.8226, -25.5178), st(3, "FURNAS (IGREJA)", 37.7716, -25.3108)]
hoje = datetime.date(2026, 11, 27)  # sexta
sab, dom = hoje + datetime.timedelta(days=1), hoje + datetime.timedelta(days=2)
viagem = lambda jid, ini, d: {"id": jid, "start": "", "startTime": ini, "direction": d}  # noqa: E731
circ = lambda seq, p, t: {"sequence": seq, "stage": p, "departureTime": t, "arrivalTime": t}  # noqa: E731
dados = {
    "paragens": P,
    "linhas": [{"id": "7", "name": "PONTA DELGADA - FURNAS", "nameShort": "110", "color": "2D59A9", "isActive": True}],
    "datas": [hoje, sab, dom],
    "por_dia": {("7", hoje): [viagem("100", 26100, 0), viagem("101", 54000, 0)], ("7", sab): [viagem("100", 26100, 0)], ("7", dom): []},
    "viagens": {
        ("7", "100"): {"circulations": [circ(1, P[0], 26100), circ(2, P[1], 28200), circ(3, P[2], 31500)], "shape": "_p~iF~ps|U_ulLnnqC", "direction": 0},
        ("7", "101"): {"circulations": [circ(1, P[0], 85800), circ(2, P[1], 86700), circ(3, P[2], 600)], "shape": "", "direction": 0},
    },
}
corpo, rel = A.construir_gtfs(dados)
z = zipfile.ZipFile(io.BytesIO(corpo))
ler = lambda n: list(csv.DictReader(io.StringIO(z.read(n).decode())))  # noqa: E731
ok("GTFS com os ficheiros todos", {"agency.txt", "stops.txt", "routes.txt", "trips.txt", "stop_times.txt", "calendar_dates.txt", "shapes.txt"} <= set(z.namelist()), str(z.namelist()))
ok("agência no fuso dos Açores", ler("agency.txt")[0]["agency_timezone"] == "Atlantic/Azores")
r = ler("routes.txt")
ok("linha 110 com nome bonito", len(r) == 1 and r[0]["route_short_name"] == "110" and r[0]["route_long_name"] == "Ponta Delgada - Furnas", str(r))
t = {x["trip_id"]: x for x in ler("trips.txt")}
ok("duas viagens, destino = última paragem", len(t) == 2 and t["azb_7_100"]["trip_headsign"] == "Furnas (Igreja)", str(t))
cd = ler("calendar_dates.txt")
dias = {}
for x in cd:
    dias.setdefault(x["service_id"], set()).add(x["date"])
ok("viagem das 7h15: sexta e sábado; a das 23h50: só sexta", dias[t["azb_7_100"]["service_id"]] == {"20261127", "20261128"} and dias[t["azb_7_101"]["service_id"]] == {"20261127"}, str(dias))
# Feriado nas redes que devolvem o dia útil na mesma (UTC Pico e TSM, Natal de 2026): fica só o de domingo
natal, qui, dom2 = datetime.date(2026, 12, 25), datetime.date(2026, 12, 24), datetime.date(2026, 12, 27)
d2 = dict(dados, datas=[qui, natal, dom2], por_dia={("7", qui): [viagem("100", 26100, 0)], ("7", natal): [viagem("100", 26100, 0), viagem("101", 54000, 0)], ("7", dom2): [viagem("101", 54000, 0)]})
for rede, esperado in (("utc_pico", {"101"}), ("tsm", {"101"}), ("azoresbus", {"100", "101"})):
    zz = zipfile.ZipFile(io.BytesIO(A.construir_gtfs(d2, rede=rede)[0]))
    ll = lambda n: list(csv.DictReader(io.StringIO(zz.read(n).decode())))  # noqa: E731
    no_natal = {x["service_id"] for x in ll("calendar_dates.txt") if x["date"] == "20261225"}
    v = {x["trip_id"].split("_")[-1] for x in ll("trips.txt") if x["service_id"] in no_natal}
    ok(f"Natal em {rede}", v == esperado, str(v))
sts = [x for x in ler("stop_times.txt") if x["trip_id"] == "azb_7_101"]
ok("passagem da meia-noite: 24:10:00 (não volta a 00:10)", [x["departure_time"] for x in sts] == ["23:50:00", "24:05:00", "24:10:00"], str([x["departure_time"] for x in sts]))
ok("desenho do percurso", t["azb_7_100"]["shape_id"] and len([x for x in ler("shapes.txt") if x["shape_id"] == t["azb_7_100"]["shape_id"]]) == 2)
ok("paragens com coordenadas e nome", {x["stop_name"] for x in ler("stops.txt")} == {"P. Delgada (Alfândega)", "Ribeira Grande (Terminal)", "Furnas (Igreja)"})

# Mobiave (Famalicão, Santo Tirso, Trofa): o mesmo sistema (Eleven Systems), outra API e outro fuso
ok("rede Mobiave: API pública do mapa de percursos", A.REDES["mobiave"]["api"] == "https://mave.elevensystems.pt/api")
corpo_m, rel_m = A.construir_gtfs(dados, rede="mobiave")
zm = zipfile.ZipFile(io.BytesIO(corpo_m))
lm = lambda n: list(csv.DictReader(io.StringIO(zm.read(n).decode())))  # noqa: E731
ok("Mobiave: agência Mobiave no fuso de Lisboa", lm("agency.txt")[0]["agency_name"] == "Mobiave" and lm("agency.txt")[0]["agency_timezone"] == "Europe/Lisbon")
ok("Mobiave: ids próprios (não se misturam com os da AzoresBus)", all(x["trip_id"].startswith("mave_") for x in lm("trips.txt"))
   and all(x["stop_id"].startswith("mave_") for x in lm("stops.txt")) and lm("routes.txt")[0]["route_url"] == "https://mobiave.pt/Schedule")
# UTC Pico (Açores): também tem o mapa público; horas dos Açores
ok("rede UTC Pico: API pública do mapa", A.REDES["utc_pico"]["api"] == "https://pico.elevensystems.pt/api")
corpo_p, _ = A.construir_gtfs(dados, rede="utc_pico")
zp = zipfile.ZipFile(io.BytesIO(corpo_p))
ag = list(csv.DictReader(io.StringIO(zp.read("agency.txt").decode())))[0]
ok("UTC Pico: agência no fuso dos Açores, ids utcp_", ag["agency_timezone"] == "Atlantic/Azores" and ag["agency_id"] == "utc_pico"
   and all(x["stop_id"].startswith("utcp_") for x in csv.DictReader(io.StringIO(zp.read("stops.txt").decode()))))
ok("rede TSM (Santa Maria): API pública do mapa, fuso dos Açores", A.REDES["tsm"]["api"] == "https://tsm.elevensystems.pt/api"
   and A.REDES["tsm"]["agencia"]["agency_timezone"] == "Atlantic/Azores")
import construir_dados as CD  # noqa: E402
fe = {f["id"]: f for f in CD.SEED_FEEDS}
ok("construtor: Santa Maria (TSM) pela API", fe.get("tsm_santa_maria", {}).get("formato") == "api_eleven" and fe["tsm_santa_maria"]["rede"] == "tsm")

# Nas férias de Natal a API diz isActive=false às linhas escolares; em janeiro voltam. Não podem ser postas de lado (Covilhã 24-26).
class Falsa:
    pedidos = []

    @staticmethod
    def get(caminho, tentativas=4, rede=""):
        if caminho == "/stops":
            return P
        if caminho.startswith("/routes?"):
            return [{"id": "1", "name": "TODO O ANO", "nameShort": "1", "isActive": True, "description": "Nos dias 24 e 31 de dezembro, todas as circulações terminarão até às 19h00."},
                    {"id": "24", "name": "ESCOLAR", "nameShort": "24", "isActive": False}]
        rid, dia = caminho.split("/")[2], caminho[-10:]
        if "?day=" in caminho:
            return [{"id": "9"}, {"id": "8"}] if rid == "1" else ([{"id": "9"}] if dia >= "2027-01-04" else [])
        t0 = 8 * 3600 if caminho.endswith("/9") else 20 * 3600
        return {"circulations": [circ(1, P[0], t0), circ(2, P[1], t0 + 600)], "direction": 0}


import tempfile  # noqa: E402
antes, A._get, A.PASTA_CACHE = A._get, Falsa.get, tempfile.mkdtemp()
corpo_e = A.descarregar_e_converter(hoje=datetime.date(2026, 12, 31), dias=6, rede="vilareal", log=lambda *_: None)
A._get = antes
ze = zipfile.ZipFile(io.BytesIO(corpo_e))
le = lambda n: list(csv.DictReader(io.StringIO(ze.read(n).decode())))  # noqa: E731
ok("linha escolar parada nas férias entra na mesma, para o regresso às aulas", {x["route_short_name"] for x in le("routes.txt")} == {"1", "24"})
sv = {}
for x in le("calendar_dates.txt"):
    sv.setdefault(x["date"], set()).add(x["service_id"])
no_dia = lambda d: sorted(x["trip_id"] for x in le("trips.txt") if x["service_id"] in sv.get(d, ()))  # noqa: E731
ok("«terminarão até às 19h00» na descrição da linha: a das 20h não se faz a 31/12", no_dia("20261231") == ["tuvr_1_9"] and no_dia("20270102") == ["tuvr_1_8", "tuvr_1_9"], str(no_dia("20261231")))
ok("ids iguais aos dos PDFs (páginas e favoritos continuam)", {x["route_id"] for x in le("routes.txt")} == {"tuvr:1", "tuvr:24"} and {x["stop_id"] for x in le("stops.txt")} == {"tuvr:1001", "tuvr:1002"})
for f, rede in (("mobi_vdl", "vdl"), ("lamego", "lamego"), ("mobicab", "mobicab"), ("urbanos_vila_real", "vilareal")):
    ok(f"construtor: {f} pelo mapa oficial, com os PDFs de reserva", fe[f]["formato"] == "api_eleven" and fe[f]["rede"] == rede and fe[f]["reserva_formato"].startswith("pdf_"))
print(("%d FALHOU" % falhas) if falhas else "Tudo OK")
sys.exit(1 if falhas else 0)
