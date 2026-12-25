#!/usr/bin/env python3
"""UNIR: o ficheiro juntado da plataforma GO (plans/gtfs) deixou de trazer a UT3 (Póvoa de Varzim e Vila do Conde,
43 linhas, ex.: 3535 Póvoa - Campanhã). Visto a 13/12/2026: 48 linhas da UNIR com paragens e sem nenhum horário.
O construtor tem de ir buscar à lista de planos (hub/api/v1/53JAZ/plans) o plano ativo de cada operador em falta e juntá-lo.
Uso: python auditoria/test_unir_ut3.py   (a partir da raiz do repositório; falha com exit 1)"""
import datetime, io, json, os, sqlite3, sys, tempfile, zipfile, urllib.error
sys.path.insert(0, os.getcwd())
import construir_dados as cd

falhas = 0
def ok(nome, cond, extra=""):
    global falhas
    if not cond: falhas += 1
    print(("OK     " if cond else "FALHOU "), nome, extra)

pasta = tempfile.mkdtemp()
cd.UNIR_COPIA = os.path.join(pasta, "fontes", "unir-horarios.zip")
cd.time.sleep = lambda s: None

def zipar(ficheiros):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for n, t in ficheiros.items():
            z.writestr(n, t)
    return b.getvalue()

dias = "".join(f"{(datetime.date(2026, 12, 13) + datetime.timedelta(days=i)).strftime('%Y%m%d')},1,[G0][KJTOU]ut1:A\n" for i in range(5))
JUNTADO = zipar({
    "agency.txt": "agency_id,agency_name,agency_url,agency_timezone,agency_code\nKJTOU,Unir,https://www.unir.pt,Europe/Lisbon,UT1\n",
    "routes.txt": "agency_id,route_id,route_short_name,route_long_name,route_type\nKJTOU,[KJTOU]ln:5101:0,5101,Sete Bicas,3\n",
    "stops.txt": "stop_id,stop_code,stop_name,stop_lat,stop_lon,legacy_ids\n1,1,A,41.20,-8.60,KJTOU-prg:mai:1\n2,2,B,41.21,-8.60,KJTOU-prg:mai:2\n",
    "calendar_dates.txt": "date,exception_type,service_id\n" + dias,
    "trips.txt": "route_id,service_id,trip_id,trip_headsign,direction_id\n[KJTOU]ln:5101:0,[G0][KJTOU]ut1:A,[G0][KJTOU]A:5101:0:1:0800,B,0\n",
    "stop_times.txt": "trip_id,arrival_time,departure_time,stop_id,stop_sequence\n"
                      "[G0][KJTOU]A:5101:0:1:0800,08:00:00,08:00:00,1,1\n[G0][KJTOU]A:5101:0:1:0800,08:05:00,08:05:00,2,2\n",
    "feed_info.txt": "feed_publisher_name,feed_version\nTML,1\n",
})
# como o plano da UT3 vem: sem legacy_ids, paragens "prg:pov:181" com stop_code "pov:181", calendar.txt, ids sem prefixo
UT3 = zipar({
    "agency.txt": "agency_id,agency_name,agency_url,agency_timezone\nut3,Unir,https://www.unir.pt,Europe/Lisbon\n",
    "routes.txt": "route_id,agency_id,route_short_name,route_long_name,route_type\nln:3535:0,ut3,3535,Póvoa - Campanhã,3\n",
    "stops.txt": "stop_id,stop_code,stop_name,stop_lat,stop_lon\nprg:pov:181,pov:181,Póvoa (CCT),41.389585,-8.759717\n"
                 "prg:vcd:526,vcd:526,Correios,41.3530,-8.7470\n",
    "calendar.txt": "service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,start_date,end_date\n"
                    "ut3:A,1,1,1,1,1,1,1,20261201,20261231\n",
    "trips.txt": "route_id,service_id,trip_id,trip_headsign,direction_id\nln:3535:0,ut3:A,A:3535:0:1:0500,Campanhã,1\n",
    "stop_times.txt": "trip_id,arrival_time,departure_time,stop_id,stop_sequence\n"
                      "A:3535:0:1:0500,05:00:00,05:00:00,prg:pov:181,1\nA:3535:0:1:0500,05:12:00,05:12:00,prg:vcd:526,2\n",
    "feed_info.txt": "feed_publisher_name,feed_version\nTML,G1TJK\n",
})
PLANOS = {"data": [
    {"_id": "G0", "agency_code": "UT1", "active_from": 20261201, "active_until": 20261231, "operation_gtfs_normalized_url": "https://x/ut1.zip"},
    {"_id": "F5UJE", "agency_code": "UT3", "active_from": 20260724, "active_until": 20261110, "operation_gtfs_normalized_url": "https://x/ut3-velho.zip"},
    {"_id": "G1TJK", "agency_code": "UT3", "agency_id": "OP1VZ", "active_from": 20261111, "active_until": 20261231, "operation_gtfs_normalized_url": "https://x/ut3.zip"},
]}

pedidos, falhar_ut3 = [], {"v": False}
def falso_http(url, timeout=180, insecure=False):
    pedidos.append(url)
    if url == cd.UNIR_GTFS: return 200, JUNTADO
    if url.endswith("/plans"): return 200, json.dumps(PLANOS).encode()
    if url == "https://x/ut3.zip":
        if falhar_ut3["v"]: raise urllib.error.URLError("sem ligação")
        return 200, UT3
    raise AssertionError("pedido inesperado: " + url)
cd.http_get = falso_http

def base():
    conn = sqlite3.connect(":memory:")
    conn.executescript(cd.SCHEMA_TABLES)
    for sid, la, lo in (("unir:mai:1", 41.20, -8.6), ("unir:mai:2", 41.21, -8.6), ("unir:pov:181", 41.389585, -8.759717), ("unir:vcd:526", 41.3530, -8.7470)):
        conn.execute("INSERT INTO stops (stop_id, feed_id, stop_name, stop_lat, stop_lon) VALUES (?, 'unir', ?, ?, ?)", (sid, sid, la, lo))
    return conn

hoje = datetime.datetime(2026, 12, 13, 3, 30, tzinfo=datetime.timezone.utc)
conn = base()
cd.process_horarios_unir(conn, hoje)
linhas = dict(conn.execute("SELECT route_id, COUNT(*) FROM trips WHERE feed_id='unirh' GROUP BY 1").fetchall())
ok("a 3535 (UT3) tem viagens", linhas.get("unirh:3535") == 1, str(linhas))
ok("a 5101 (ficheiro juntado) continua", linhas.get("unirh:5101") == 1, str(linhas))
ok("só se pede o plano ativo da UT3 (o antigo e a UT1 não)", "https://x/ut3.zip" in pedidos and "https://x/ut3-velho.zip" not in pedidos
   and "https://x/ut1.zip" not in pedidos, str(pedidos))
pts = [r[0] for r in conn.execute("SELECT st.stop_id FROM stop_times st JOIN trips t ON t.trip_id=st.trip_id WHERE t.route_id='unirh:3535' ORDER BY stop_sequence")]
ok("as paragens da 3535 ligam às da UNIR pelo stop_code", pts == ["unirh:pov:181", "unirh:vcd:526"], str(pts))
dom = datetime.date(2026, 12, 13)
srv = conn.execute("SELECT service_id FROM trips WHERE route_id='unirh:3535'").fetchone()[0]
cal = conn.execute("SELECT COUNT(*) FROM calendar WHERE service_id=?", (srv,)).fetchone()[0]
ok("o calendário da UT3 (calendar.txt) entra", cal == 1, srv)

trip = conn.execute("SELECT trip_id FROM trips WHERE route_id='unirh:3535'").fetchone()[0]
ok("o código da viagem é o do tempo real: [plano][operador]viagem", trip == "unirh:[G1TJK][OP1VZ]A:3535:0:1:0500", trip)
jan = [p["_id"] for p in cd.planos_unir_em_falta(JUNTADO, PLANOS["data"], datetime.datetime(2027, 1, 3))]
ok("[plano acabado a 31/12, o novo atrasado] continua o último", jan == ["G1TJK"], str(jan))
novos = PLANOS["data"] + [{"_id": "NOVO1", "agency_code": "UT3", "active_from": 20270101, "active_until": 20270630, "operation_gtfs_normalized_url": "https://x/n.zip"}]
jan = [p["_id"] for p in cd.planos_unir_em_falta(JUNTADO, novos, datetime.datetime(2027, 1, 3))]
ok("[plano novo publicado] vale o novo", jan == ["NOVO1"], str(jan))
ok("[plano acabado há 2 meses, sem o seguinte] continua a valer", len(cd.planos_unir_em_falta(JUNTADO, PLANOS["data"], datetime.datetime(2027, 3, 1))) == 1)
ok("[plano acabado há mais de ano e pouco] não se usa", cd.planos_unir_em_falta(JUNTADO, PLANOS["data"], datetime.datetime(2028, 3, 1)) == [])

# o plano da UT3 falha: o resto da UNIR entra na mesma
pedidos.clear(); falhar_ut3["v"] = True
conn = base(); cd.process_horarios_unir(conn, hoje)
linhas = dict(conn.execute("SELECT route_id, COUNT(*) FROM trips WHERE feed_id='unirh' GROUP BY 1").fetchall())
ok("[UT3 falha] a 5101 entra na mesma", linhas.get("unirh:5101") == 1, str(linhas))

print("RESULTADO:", "tudo OK" if not falhas else f"{falhas} falhas")
sys.exit(1 if falhas else 0)
