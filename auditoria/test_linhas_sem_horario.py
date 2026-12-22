#!/usr/bin/env python3
"""linhas_sem_horario.py: apanha uma linha sem horas que a fonte oficial diz que circula (o caso da 3535 a 13/12/2026)
e não se queixa das sazonais. Uso: python auditoria/test_linhas_sem_horario.py (a partir da raiz; falha com exit 1)"""
import datetime, io, json, os, sqlite3, sys, tempfile, zipfile
sys.path.insert(0, os.path.join(os.getcwd(), "auditoria"))
import linhas_sem_horario as l

falhas = 0
def ok(nome, cond, extra=""):
    global falhas
    if not cond: falhas += 1
    print(("OK     " if cond else "FALHOU "), nome, extra)

hoje = datetime.datetime.now(l.LIS).date()
t = hoje.strftime("%Y%m%d")
base = os.path.join(tempfile.mkdtemp(), "g.db")
db = sqlite3.connect(base)
db.executescript("""CREATE TABLE routes(route_id, feed_id, route_short_name, route_long_name);
CREATE TABLE trips(trip_id, feed_id, route_id, service_id);
CREATE TABLE calendar(feed_id, service_id, start_date, end_date, monday, tuesday, wednesday, thursday, friday, saturday, sunday);
CREATE TABLE calendar_dates(feed_id, service_id, date, exception_type);""")
for r in (("unir:3535", "unir", "3535", "Póvoa - Campanhã"), ("unir:5101", "unir", "5101", "Sete Bicas"), ("unir:9901", "unir", "9901", "Sem plano"),
          ("cm:2104", "carris_metropolitana", "2104", "Escolar"), ("cm:1001", "carris_metropolitana", "1001", "Normal"),
          ("cm:3519", "carris_metropolitana", "3519", "Verão"),
          ("bw:35", "busway_aveiro", "35", "Praia"), ("bw:1", "busway_aveiro", "1", "Normal")):
    db.execute("INSERT INTO routes VALUES (?,?,?,?)", r)
db.execute("INSERT INTO calendar VALUES ('x','S','20200101','20991231',1,1,1,1,1,1,1)")
for f in ("unirh", "cmh", "busway_aveiro"):
    db.execute("INSERT INTO calendar_dates VALUES (?,?,?,1)", (f, "D", t))
db.executemany("INSERT INTO trips VALUES (?,?,?,?)", [("1", "unirh", "unirh:5101", "D"), ("2", "cmh", "cmh:1001", "D"), ("3", "busway_aveiro", "bw:1", "D")])
db.commit(); db.close()

def zipar(f):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for n, c in f.items(): z.writestr(n, c)
    return b.getvalue()
CAL = "service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,start_date,end_date\nA,1,1,1,1,1,1,1,20200101,20991231\nESCOLA,1,1,1,1,1,1,1,20200101,20200102\n"
UT3 = zipar({"calendar.txt": CAL, "routes.txt": "route_id,route_short_name\nln:3535:0,3535\nln:9901:0,9901\n", "trips.txt": "route_id,service_id,trip_id\nln:3535:0,A,1\nln:9901:0,ESCOLA,2\n"})
UT1 = zipar({"calendar.txt": CAL, "routes.txt": "route_id,route_short_name\nln:5101:0,5101\n", "trips.txt": "route_id,service_id,trip_id\nln:5101:0,A,1\n"})
amanha = (hoje + datetime.timedelta(days=1)).strftime("%Y%m%d")
respostas = {
    l.UNIR_PLANOS: json.dumps({"data": [
        {"agency_code": "UT1", "active_from": 20200101, "active_until": 20991231, "operation_gtfs_normalized_url": "u1"},
        {"agency_code": "UT3", "active_from": 20200101, "active_until": 20991231, "operation_gtfs_normalized_url": "u3"}]}).encode(),
    "u1": UT1, "u3": UT3,
    f"{l.CM_API}/lines": json.dumps([{"id": "2104", "pattern_ids": ["2104_0"]}, {"id": "3519", "pattern_ids": ["3519_0"]}, {"id": "1001", "pattern_ids": []}]).encode(),
    f"{l.CM_API}/patterns/2104_0": json.dumps({"valid_on": [amanha]}).encode(),
    f"{l.CM_API}/patterns/3519_0": json.dumps({"valid_on": ["20200801"]}).encode(),
}
l.obter = lambda url, timeout=120: respostas[url]
l.BASE = base; l.SAIDA = os.path.join(tempfile.mkdtemp(), "r.json")
try:
    l.main(); codigo = 0
except SystemExit as e:
    codigo = e.code
r = json.load(open(l.SAIDA))
ok("falha (exit 1) quando há linhas em falta", codigo == 1, str(codigo))
ok("a 3535 da UNIR (tem viagens no plano da UT3) está em falta", r["em_falta"].get("unir") == ["3535"], str(r["em_falta"]))
ok("a 9901 (não está em plano nenhum) não conta", "9901" not in r["em_falta"].get("unir", []))
ok("a 2104 da CM (a API diz que circula amanhã) está em falta", r["em_falta"].get("carris_metropolitana") == ["2104"], str(r["em_falta"]))
ok("a 3519 da CM (só no verão) não conta", "3519" not in r["em_falta"].get("carris_metropolitana", []))
ok("a 35 do Busway (praia) aparece na lista sem horas mas não como falta", any(x.startswith("35 ") for x in r["sem_horas"].get("busway_aveiro", []))
   and "busway_aveiro" not in r["em_falta"], str(r["sem_horas"]))
print("RESULTADO:", "tudo OK" if not falhas else f"{falhas} falhas")
sys.exit(1 if falhas else 0)
