"""Os elétricos 1, 18 e 22 do Porto (stcp_eletricos.py): não estão no ficheiro da STCP e a app não os tinha até 30/12/2026."""
import csv, datetime, io, json, os, sys, zipfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import stcp_eletricos as E
falhas = 0
def ok(nome, x, extra=""):
    global falhas
    print("OK     " if x else "FALHOU ", nome, "" if x else extra)
    falhas += 0 if x else 1
H = datetime.date(2026, 12, 30)
S = lambda h: int(h[:2]) * 3600 + int(h[3:]) * 60
v = E.viagens_do_horario(["A", "B", "C", "D"], {"A": [S("09:20"), S("09:40")], "B": [S("09:00"), S("09:25"), S("09:45")], "C": [S("09:03"), S("09:28"), S("09:48")], "D": [S("09:06"), S("09:31")]})
ok("viagens: a que começa a meio e a que acaba a meio", [(a[0][0], a[-1][0], len(a)) for a in v] == [("B", "D", 3), ("A", "D", 4), ("A", "C", 3)], v)
d = json.load(open(E.RESERVA, encoding="utf-8"))
ok("a cópia do repositório tem as três linhas", E.confere(d) == "", E.confere(d))
for l, x in d["linhas"].items():
    for s, y in x["sentidos"].items():
        for sid, h in y["horas"].items():
            vs = E.viagens_do_horario([p["id"] for p in y["paragens"]], h)
            ok(f"linha {l} sentido {s}: todas as horas do site entram numa viagem", sum(map(len, vs)) == sum(map(len, h.values())))
            ok(f"linha {l} sentido {s}: nenhuma viagem demora mais de 40 min nem anda para trás", all(a[-1][1] - a[0][1] <= 2400 and all(p[1] <= q[1] for p, q in zip(a, a[1:])) for a in vs))
import sqlite3
import construir_dados as C
def zip_autocarros(extra=""):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("agency.txt", "agency_id,agency_name\nSTCP,STCP\n")
        z.writestr("routes.txt", "route_id,agency_id,route_short_name,route_long_name,route_type\n200,STCP,200,Bolhao,3\n" + extra)
        z.writestr("stops.txt", "stop_id,stop_name,stop_lat,stop_lon\nCMO,O NOME DA STCP,41.1,-8.6\nBLRB1,BOLHAO,41.15,-8.6\n")
        z.writestr("trips.txt", "route_id,service_id,trip_id,direction_id\n200,U,t1,0\n")
        z.writestr("stop_times.txt", "trip_id,arrival_time,departure_time,stop_id,stop_sequence\nt1,09:00:00,09:00:00,CMO,1\nt1,09:10:00,09:10:00,BLRB1,2\n")
        z.writestr("calendar.txt", "service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,start_date,end_date\nU,1,1,1,1,1,0,0,20260101,20271231\n")
    return b.getvalue()
AGORA = datetime.datetime(2026, 12, 30, 6, 0)
def base(extra=""):
    c = sqlite3.connect(":memory:")
    c.executescript(C.SCHEMA_TABLES)
    C.ingest_gtfs(c, "stcp", zip_autocarros(extra), AGORA)
    return c
so, c = base(), base()
n = E.gravar(c, d, AGORA, C.ingest_gtfs)
q = lambda c, x, *a: c.execute(x, a).fetchall()
ok("as três linhas entram como elétricos, com a cor do site", sorted(q(c, "SELECT route_id, route_type, UPPER(route_color) FROM routes WHERE route_type = 0")) == [("stcp:1", 0, "#6E9B2E"), ("stcp:18", 0, "#EF7D9C"), ("stcp:22", 0, "#005CC8")] and n == 135, (n, q(c, "SELECT * FROM routes")))
aut = "SELECT trip_id, service_id FROM trips WHERE route_id = 'stcp:200'"
ok("os autocarros e o calendário deles ficam iguais", q(c, aut) == q(so, aut) and q(c, "SELECT * FROM calendar WHERE service_id NOT LIKE '%ELETRICO%'") == q(so, "SELECT * FROM calendar") and q(c, "SELECT * FROM calendar_dates WHERE service_id NOT LIKE '%ELETRICO%'") == q(so, "SELECT * FROM calendar_dates"))
ok("uma paragem que já existe fica como estava; as dos elétricos entram", q(c, "SELECT stop_name FROM stops WHERE stop_id = 'stcp:CMO'") == [("O NOME DA STCP",)] and q(c, "SELECT stop_name FROM stops WHERE stop_id = 'stcp:CMO1'") == [("CARMO",)])
ok("os serviços dos elétricos têm nome próprio (a app separa-os dos autocarros)", all(r[0].startswith("ELETRICO_") for r in q(c, "SELECT service_id FROM trips WHERE route_id IN ('stcp:1', 'stcp:18', 'stcp:22')")))
ok("todas as viagens têm paragens que existem, e desenho", not q(c, "SELECT 1 FROM stop_times s LEFT JOIN stops p ON p.stop_id = s.stop_id WHERE p.stop_id IS NULL") and not q(c, "SELECT 1 FROM trips WHERE service_id LIKE 'ELETRICO%' AND shape_id IS NULL"))
cd = q(c, "SELECT service_id, date FROM calendar_dates WHERE service_id LIKE 'ELETRICO%' AND exception_type = 1")
ok("cada linha tem um só horário por dia, também na passagem de ano", len({(s.split("_")[1], x) for s, x in cd}) == len(cd) and {x for _, x in cd} >= {"20261231", "20270101"})
c2 = base("22,STCP,22,O da STCP,0\n")
E.gravar(c2, d, AGORA, C.ingest_gtfs)
ok("se a STCP passar a trazer um no ficheiro, fica o dela", q(c2, "SELECT route_long_name FROM routes WHERE route_id = 'stcp:22'") == [("O da STCP",)] and not q(c2, "SELECT 1 FROM trips WHERE service_id LIKE 'ELETRICO_22%'"), q(c2, "SELECT * FROM routes"))
def cai(_): raise OSError("sem rede")
os.chdir("/tmp")
msgs = []
ok("site em baixo: fica a última leitura", E.obter(H + datetime.timedelta(days=10), log=msgs.append, ler=cai)["lido"] == d["lido"] and "AVISO" in msgs[0], msgs)
ok("site em baixo há muito tempo: ficam de fora em vez de mostrar horas velhas", E.obter(H + datetime.timedelta(days=90), log=msgs.append, ler=cai) is None)
ok("uma leitura estragada não substitui a boa", E.obter(H + datetime.timedelta(days=10), log=msgs.append, ler=lambda h: {"lido": h.isoformat(), "linhas": {}})["lido"] == d["lido"])
sys.exit(1 if falhas else 0)
