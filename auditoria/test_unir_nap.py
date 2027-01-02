"""UNIR com o horário oficial de 2027 (unir_nap.py): entra quando o plano da plataforma da TML acabou, sai lote a lote quando lá houver outro,
e as viagens ficam ligadas às paragens e às linhas que a app tem."""
import collections, csv, datetime as dt, io, os, sqlite3, sys, zipfile
sys.path.insert(0, os.getcwd())
import construir_dados as cd, unir_nap as U
falhas = 0
def ok(nome, cond, extra=""):
    global falhas
    falhas += not cond
    print("OK     " if cond else "FALHOU ", nome, "" if cond else extra)
def zipar(t):
    o = io.BytesIO()
    with zipfile.ZipFile(o, "w") as z:
        for n, linhas in t.items(): z.writestr(n, "\n".join(linhas) + "\n")
    return o.getvalue()
def tml(ag, cod, ate, plano="9PBPN"):
    return zipar({"agency.txt": ["agency_id,agency_name,agency_url,agency_timezone,agency_lang,agency_code", f"{ag},Unir,https://x,Europe/Lisbon,pt,{cod}"],
        "routes.txt": ["route_id,agency_id,route_short_name,route_long_name,route_type,route_color", f"[{ag}]ln:8003:0,{ag},8003,A - B,3,CE9926"],
        "trips.txt": ["trip_id,route_id,service_id,trip_headsign,direction_id,shape_id", f"[{plano}][{ag}]1:8003:0:1:0700,[{ag}]ln:8003:0,[{plano}][{ag}]U,B,0,"],
        "calendar_dates.txt": ["service_id,date,exception_type", f"[{plano}][{ag}]U,20261230,1", f"[{plano}][{ag}]U,{ate},1"],
        "stops.txt": ["stop_id,stop_code,stop_name,stop_lat,stop_lon,zone_id,legacy_ids", "1,1,A,41.15,-8.5,,VZAS3-prg:gon:1", "2,2,B,41.16,-8.51,,VZAS3-prg:gon:2"],
        "stop_times.txt": ["trip_id,arrival_time,departure_time,stop_id,stop_sequence", f"[{plano}][{ag}]1:8003:0:1:0700,07:00:00,07:00:00,1,1", f"[{plano}][{ag}]1:8003:0:1:0700,07:10:00,07:10:00,2,2"]})
ler = lambda b, n: list(csv.DictReader(io.TextIOWrapper(zipfile.ZipFile(io.BytesIO(b)).open(n), "utf-8")))
ops = lambda b: collections.Counter(t["trip_id"].split("]")[1][1:] for t in ler(b, "trips.txt"))
hoje = dt.datetime(2027, 1, 2, 6)
calado = lambda *_: None
velho = U.escolher(tml("VZAS3", "UT4", "20261231"), hoje, cd.juntar_gtfs, calado)
ok("plano da TML acabado: todos os lotes do horário oficial, e nada do antigo", sum(ops(velho).values()) == 14874 and not [t for t in ler(velho, "trips.txt") if "9PBPN" in t["trip_id"]], str(ops(velho)))
novo = U.escolher(tml("VZAS3", "UT4", "20270331", "NOVO1"), hoje, cd.juntar_gtfs, calado)
ok("lote com plano novo na TML vem de lá (bate com o tempo real); os outros e os barcos continuam", ops(novo)["VZAS3"] == 1 and ops(novo)["KJTOU"] == 3264 and ops(novo)["0AMEO"] == 736, str(ops(novo)))
ok("sem resposta da TML também há horário", sum(ops(U.escolher(None, hoje, cd.juntar_gtfs, calado)).values()) == 14874)
tarde = tml("VZAS3", "UT4", "20261231")
ok("depois de o horário oficial acabar não se usa", U.escolher(tarde, dt.datetime(2028, 2, 1), cd.juntar_gtfs, calado) == tarde)

# A UT3 vem à parte na plataforma, com o operador escrito «ut3» e um calendário que passa o fim do plano: ficou repetida a 2/1/2027
def ut3(ate): return tml("ut3", "UT3", ate, "G1TJK")
com = U.escolher(ut3("20270831"), hoje, cd.juntar_gtfs, calado, fim_do_plano={"OP1VZ": "20261231"})
ok("plano acabado com calendário comprido: só o horário oficial", sum(ops(com).values()) == 14874 and not [t for t in ler(com, "trips.txt") if "G1TJK" in t["trip_id"]], str(ops(com)))
com = U.escolher(ut3("20270831"), hoje, cd.juntar_gtfs, calado, fim_do_plano={"OP1VZ": "20270630"})
ok("plano novo da UT3 na plataforma: sai o oficial desse lote, sem repetir", not [t for t in ler(com, "trips.txt") if t["trip_id"].startswith("[NAP][OP1VZ]")] and len(ler(com, "trips.txt")) == 14874 - ops(velho)["OP1VZ"] + 1, str(ops(com)))
estranho = U.escolher(tml("XPTO9", "UT9", "20261231", "ZZZ"), hoje, cd.juntar_gtfs, calado)
ok("operador com nome desconhecido e as mesmas linhas não entra duas vezes", not [t for t in ler(estranho, "trips.txt") if "ZZZ" in t["trip_id"]])

# a base verdadeira: paragens e linhas da app + horário
conn = sqlite3.connect(":memory:")
conn.executescript(cd.SCHEMA_TABLES)
for nome in ("upsert_feed", "log_fetch"): setattr(cd, nome, lambda *a, **k: None)
cd.process_unir(conn)
cd.http_get = lambda url, timeout=0, insecure=False: (200, tml("VZAS3", "UT4", "20261231")) if url == cd.UNIR_GTFS else (200, b'{"data": []}')
cd._copia_unir = lambda body=None: body
cd.process_horarios_unir(conn, hoje)
q = lambda s, *a: conn.execute(s, a).fetchall()
ok("todas as viagens numa linha que a app tem", not q("SELECT DISTINCT route_id FROM trips WHERE feed_id='unirh' AND 'unir:' || substr(route_id, 7) NOT IN (SELECT route_id FROM routes)"),
   str(q("SELECT DISTINCT route_id FROM trips WHERE feed_id='unirh' AND 'unir:' || substr(route_id, 7) NOT IN (SELECT route_id FROM routes)")[:8]))
n = q("SELECT COUNT(*), SUM('unir:' || substr(stop_id, 7) NOT IN (SELECT stop_id FROM stops WHERE feed_id='unir')) FROM stop_times WHERE feed_id='unirh'")[0]
ok("todas as horas numa paragem que a app tem", n[0] > 300000 and not n[1], str(n))
W = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
def no_dia(d):
    y, w = d.strftime("%Y%m%d"), W[d.weekday()]
    s = {r[0] for r in q(f"SELECT service_id FROM calendar WHERE feed_id='unirh' AND start_date<=? AND end_date>=? AND {w}=1", y, y)}
    for sv, t in q("SELECT service_id, exception_type FROM calendar_dates WHERE feed_id='unirh' AND date=?", y): (s.add if t == 1 else s.discard)(sv)
    return collections.Counter(r for r, sv in q("SELECT route_id, service_id FROM trips WHERE feed_id='unirh'") if sv in s)
seg, sab, dom = no_dia(dt.date(2027, 1, 4)), no_dia(dt.date(2027, 1, 9)), no_dia(dt.date(2027, 1, 10))
ok("segunda 4/1, sábado 9/1 e domingo 10/1 iguais ao ficheiro oficial", (sum(seg.values()), sum(sab.values()), sum(dom.values())) == (8585, 3422, 2581), str((sum(seg.values()), sum(sab.values()), sum(dom.values()))))
ok("8003 e 8006 como sempre, 6305 com as viagens novas, 6309 e os barcos com horário", (seg["unirh:8003"], seg["unirh:8006"], seg["unirh:6305"]) == (64, 18, 45) and seg["unirh:6309"] and seg["unirh:9901"] and seg["unirh:9902"],
   str({k: seg[f"unirh:{k}"] for k in ("8003", "8006", "6305", "6309", "9901", "9902")}))
ok("as linhas que acabaram saíram da lista", not q("SELECT 1 FROM routes WHERE route_id IN ('unir:6313', 'unir:6316')"))
print("TUDO OK" if not falhas else f"{falhas} FALHAS")
sys.exit(1 if falhas else 0)
