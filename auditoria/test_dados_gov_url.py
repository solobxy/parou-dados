#!/usr/bin/env python3
"""Quando o ZIP do dados.gov.pt muda de sítio (404), o construtor pergunta à API o URL novo e descarrega-o.
Uso: python3 auditoria/test_dados_gov_url.py   (a partir da raiz do repositório)"""
import datetime, io, json, os, sqlite3, sys, zipfile
sys.path.insert(0, os.getcwd())
import construir_dados as cd

falhas = 0
def ok(nome, cond, extra=""):
    global falhas
    falhas += not cond
    print("OK     " if cond else "FALHOU ", nome, "" if cond else extra)

OLD = "https://dados.gov.pt/s/resources/rede-teste/20260101-aaaa1111/gtfs.zip"
NEW = "https://dados.gov.pt/s/resources/rede-teste/20261201-bbbb2222/gtfs.zip"
API = "https://dados.gov.pt/api/1/datasets/rede-teste/"

def gtfs():
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("agency.txt", "agency_id,agency_name\n1,Teste\n")
        z.writestr("stops.txt", "stop_id,stop_name,stop_lat,stop_lon\nA,A,41.4,-8.3\nB,B,41.41,-8.31\n")
        z.writestr("routes.txt", "route_id,agency_id,route_short_name,route_long_name,route_type\nR,1,1,Teste,3\n")
        z.writestr("calendar.txt", "service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,start_date,end_date\n"
                   "U,1,1,1,1,1,1,1,20260101,20271231\n")
        z.writestr("trips.txt", "route_id,service_id,trip_id\nR,U,t1\n")
        z.writestr("stop_times.txt", "trip_id,arrival_time,departure_time,stop_id,stop_sequence\n"
                   "t1,08:00:00,08:00:00,A,1\nt1,08:10:00,08:10:00,B,2\n")
    return b.getvalue()

ok("slug a partir do URL do recurso", cd.slug_dados_gov(OLD) == "rede-teste")
ok("slug a partir da página do dataset", cd.slug_dados_gov("https://dados.gov.pt/datasets/rede-teste") == "rede-teste")
ok("id do dataset", cd.slug_dados_gov("6a67a2653337769f9952d561") == "6a67a2653337769f9952d561")
ok("URL de outro sítio não é dados.gov.pt", cd.slug_dados_gov("https://publico.cp.pt/gtfs/gtfs.zip") is None)

API_JSON = {"resources": [
    {"url": NEW, "latest": "https://dados.gov.pt/api/1/datasets/r/bbbb", "format": "zip",
     "title": "gtfs.zip", "last_modified": "2026-12-01T10:00:00"},
    {"url": "https://dados.gov.pt/s/resources/rede-teste/docs.pdf", "format": "pdf", "title": "docs.pdf"},
]}
chamadas = []
def http_get(url, **k):
    chamadas.append(url)
    if "api/1/datasets/rede-teste" in url:
        return 200, json.dumps(API_JSON).encode()
    raise OSError("HTTP Error 404: Not Found")

baixados = []
def download_zip(url):
    baixados.append(url)
    if url == NEW or url.endswith("/r/bbbb"):
        return gtfs(), 200, 1, "2026-12-01"
    raise RuntimeError("HTTP Error 404: Not Found")

logs = []
cd.http_get = http_get
cd.download_zip = download_zip
cd.log = lambda *a: logs.append(" ".join(str(x) for x in a))

# 1) o URL antigo já não está na API: a consulta inicial não o substitui; o 404 dispara a recuperação
#    Forçamos a recuperação: a primeira leitura da API falha, a segunda (depois do 404) devolve o ZIP novo.
n_api = {"n": 0}
def http_get_atrasado(url, **k):
    chamadas.append(url)
    if "api/1/datasets/rede-teste" in url:
        n_api["n"] += 1
        if n_api["n"] == 1:
            raise OSError("API em baixo")
        return 200, json.dumps(API_JSON).encode()
    raise OSError("HTTP Error 404: Not Found")
cd.http_get = http_get_atrasado
feed = {"id": "rede_teste", "operator_name": "Rede teste", "url": OLD, "dados_gov": "rede-teste"}
conn = sqlite3.connect(":memory:"); conn.executescript(cd.SCHEMA_TABLES)
row = cd.process_feed(conn, feed, datetime.datetime(2026, 12, 28, 6), False)
ok("depois do 404 usa o ZIP novo", row.get("status") == "OK" and row.get("url") in (NEW, "https://dados.gov.pt/api/1/datasets/r/bbbb"), row)
ok("o manifesto/registo diz que o URL foi descoberto",
   "descobriu" in (row.get("last_error") or "") or any("descobriu" in x for x in logs), (row.get("last_error"), logs))
ok("o ZIP antigo chegou a ser tentado", OLD in baixados, baixados)
ok("o ZIP novo foi descarregado", NEW in baixados or "https://dados.gov.pt/api/1/datasets/r/bbbb" in baixados, baixados)

# 2) feed sem dados.gov.pt: um 404 não consulta a API
chamadas.clear(); baixados.clear()
cd.http_get = lambda url, **k: (_ for _ in ()).throw(AssertionError("não devia consultar " + url))
cd.download_zip = lambda url: (_ for _ in ()).throw(RuntimeError("HTTP Error 404: Not Found"))
conn2 = sqlite3.connect(":memory:"); conn2.executescript(cd.SCHEMA_TABLES)
row2 = cd.process_feed(conn2, {"id": "outro", "operator_name": "Outro", "url": "https://exemplo.pt/gtfs.zip"},
                       datetime.datetime(2026, 12, 28, 6), False)
ok("operador sem dados.gov.pt continua em erro se o ZIP falhar", row2.get("status") == "ERROR", row2)

sys.exit(1 if falhas else 0)
