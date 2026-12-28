#!/usr/bin/env python3
"""Porta de segurança: um GTFS vazio ou com bem menos viagens não substitui a versão boa anterior.
Uso: python3 auditoria/test_porta_seguranca.py   (a partir da raiz do repositório)"""
import datetime, io, os, sqlite3, sys, tempfile, zipfile
sys.path.insert(0, os.getcwd())
import construir_dados as cd

falhas = 0
def ok(nome, cond, extra=""):
    global falhas
    falhas += not cond
    print("OK     " if cond else "FALHOU ", nome, "" if cond else extra)

HOJE = datetime.datetime(2026, 12, 28, 6)  # segunda-feira

def gtfs(n_viagens, ini="20260101", fim="20271231"):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("agency.txt", "agency_id,agency_name\n1,Teste\n")
        z.writestr("stops.txt", "stop_id,stop_name,stop_lat,stop_lon\nA,A,41.4,-8.3\nB,B,41.41,-8.31\n")
        z.writestr("routes.txt", "route_id,agency_id,route_short_name,route_long_name,route_type\nR,1,1,Teste,3\n")
        z.writestr("calendar.txt", "service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,start_date,end_date\n"
                   f"U,1,1,1,1,1,1,1,{ini},{fim}\n")
        trips = "".join(f"R,U,t{i}\n" for i in range(n_viagens))
        z.writestr("trips.txt", "route_id,service_id,trip_id\n" + trips)
        st = "".join(f"t{i},08:00:00,08:00:00,A,1\nt{i},08:10:00,08:10:00,B,2\n" for i in range(n_viagens))
        z.writestr("stop_times.txt", "trip_id,arrival_time,departure_time,stop_id,stop_sequence\n" + st)
    return b.getvalue()

def vazio():
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("agency.txt", "agency_id,agency_name\n1,Teste\n")
        z.writestr("stops.txt", "stop_id,stop_name,stop_lat,stop_lon\n")
        z.writestr("routes.txt", "route_id,agency_id,route_short_name,route_long_name,route_type\n")
        z.writestr("trips.txt", "route_id,service_id,trip_id\n")
        z.writestr("stop_times.txt", "trip_id,arrival_time,departure_time,stop_id,stop_sequence\n")
        z.writestr("calendar.txt", "service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,start_date,end_date\n")
    return b.getvalue()

pasta = tempfile.mkdtemp()
cd.PREV_DB = os.path.join(pasta, "anterior.db")
cd.log = lambda *_: None
feed = {"id": "op", "operator_name": "Operador", "url": "https://op/gtfs.zip"}

def gravar_anterior(corpo):
    if os.path.exists(cd.PREV_DB):
        os.remove(cd.PREV_DB)
    prev = sqlite3.connect(cd.PREV_DB)
    prev.executescript(cd.SCHEMA_TABLES)
    cd.ingest_gtfs(prev, "op", corpo, HOJE)
    stops = prev.execute("SELECT COUNT(*) FROM stops WHERE feed_id='op'").fetchone()[0]
    trips = prev.execute("SELECT COUNT(*) FROM trips WHERE feed_id='op'").fetchone()[0]
    prev.execute("INSERT INTO feeds (id, operator_name, mode, feed_type, source_origin, url, status, stops_count, trips_count, last_ok) "
                 "VALUES (?,?,?,?,?,?,?,?,?,?)",
                 ("op", "Operador", "Autocarro", "gtfs", "seed", "https://op/gtfs.zip", "OK", stops, trips, "2026-12-27T06:00:00+00:00"))
    prev.commit(); prev.close()
    return trips

def processar(corpo, have_prev=True):
    cd.download_zip = lambda url: (corpo, 200, 1, None)
    conn = sqlite3.connect(":memory:"); conn.executescript(cd.SCHEMA_TABLES)
    row = cd.process_feed(conn, feed, HOJE, have_prev)
    n = conn.execute("SELECT COUNT(*) FROM trips WHERE feed_id='op'").fetchone()[0]
    return row, n

bom = gtfs(10)
n_bom = gravar_anterior(bom)
ok("versão anterior tem viagens", n_bom == 10, n_bom)

row, n = processar(vazio())
ok("ficheiro vazio: ficam as viagens anteriores", n == 10, (n, row))
ok("ficheiro vazio: o manifesto avisa",
   (row.get("last_error") or "").startswith("Hoje falhou"), row)

# paragens sem viagens: o ficheiro abre, mas está oco
oco = io.BytesIO()
with zipfile.ZipFile(oco, "w") as z:
    z.writestr("agency.txt", "agency_id,agency_name\n1,Teste\n")
    z.writestr("stops.txt", "stop_id,stop_name,stop_lat,stop_lon\nA,A,41.4,-8.3\nB,B,41.41,-8.31\n")
    z.writestr("routes.txt", "route_id,agency_id,route_short_name,route_long_name,route_type\nR,1,1,Teste,3\n")
    z.writestr("calendar.txt", "service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,start_date,end_date\n"
               "U,1,1,1,1,1,1,1,20260101,20271231\n")
    z.writestr("trips.txt", "route_id,service_id,trip_id\n")
    z.writestr("stop_times.txt", "trip_id,arrival_time,departure_time,stop_id,stop_sequence\n")
row, n = processar(oco.getvalue())
ok("ficheiro oco (0 viagens): ficam as anteriores", n == 10, (n, row))
ok("ficheiro oco: aviso da porta de segurança", "porta de segurança" in (row.get("last_error") or ""), row)

row, n = processar(gtfs(4))  # 4 < 50% de 10
ok("quebra de mais de 50%: ficam as viagens anteriores", n == 10, (n, row))
ok("quebra de mais de 50%: aviso no last_error", "porta de segurança" in (row.get("last_error") or ""), row)

row, n = processar(gtfs(8))  # 8 >= 50% de 10
ok("quebra pequena: o ficheiro novo entra", n == 8 and row.get("status") == "OK" and not row.get("last_error"), (n, row))

# 0 viagens nos dias úteis seguintes, com a versão anterior a ter serviço
sem_uteis = gtfs(10, ini="20260101", fim="20261220")  # calendário já acabou; ponte anual pode prolongar
# um ficheiro só com sábado/domingo
b = io.BytesIO()
with zipfile.ZipFile(b, "w") as z:
    z.writestr("agency.txt", "agency_id,agency_name\n1,Teste\n")
    z.writestr("stops.txt", "stop_id,stop_name,stop_lat,stop_lon\nA,A,41.4,-8.3\nB,B,41.41,-8.31\n")
    z.writestr("routes.txt", "route_id,agency_id,route_short_name,route_long_name,route_type\nR,1,1,Teste,3\n")
    z.writestr("calendar.txt", "service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,start_date,end_date\n"
               "F,0,0,0,0,0,1,1,20260101,20271231\n")
    z.writestr("trips.txt", "route_id,service_id,trip_id\n" + "".join(f"R,F,t{i}\n" for i in range(10)))
    z.writestr("stop_times.txt", "trip_id,arrival_time,departure_time,stop_id,stop_sequence\n" +
               "".join(f"t{i},08:00:00,08:00:00,A,1\nt{i},08:10:00,08:10:00,B,2\n" for i in range(10)))
so_fds = b.getvalue()
gravar_anterior(bom)
row, n = processar(so_fds)
ok("sem viagens nos dias úteis: ficam as anteriores", n == 10, (n, row, cd.viagens_ativas(sqlite3.connect(cd.PREV_DB), HOJE.date())))
ok("sem viagens nos dias úteis: aviso", "porta de segurança" in (row.get("last_error") or ""), row)

# sem versão anterior, um ficheiro bom entra
row, n = processar(bom, have_prev=False)
ok("primeira vez, ficheiro bom entra", n == 10 and row.get("status") == "OK", (n, row))

sys.exit(1 if falhas else 0)
