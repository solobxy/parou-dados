#!/usr/bin/env python3
"""«Só se entra» (drop_off_type = 1) chega à base, e a junção da linha F do Metro do Porto funciona na base verdadeira.
A 30/12/2026 a junção passou nos testes (tabela feita à mão) e falhou na compilação: a base não tinha a coluna drop_off_type.
Aqui o caminho é o da compilação: ficheiro GTFS -> ingest_gtfs -> metro_f / metro_especiais, com as tabelas verdadeiras.
Uso: python auditoria/test_so_entrar.py   (a partir da raiz do repositório; falha com exit 1)"""
import datetime, io, os, re, sqlite3, sys, zipfile
sys.path.insert(0, os.getcwd())
import construir_dados as cd
import metro_f

falhas = 0
def ok(nome, cond, extra=""):
    global falhas
    if not cond: falhas += 1
    print(("OK     " if cond else "FALHOU "), nome, "" if cond else extra)

CAL = "service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,start_date,end_date\nU,1,1,1,1,1,1,1,20260101,20271231\n"
hora = lambda m: f"{m // 60:02d}:{m % 60:02d}:00"

def base(feed, rotas, viagens):
    """viagens: [(id, rota, destino, sentido, [(paragem, minuto, entrar, sair)])]"""
    paragens = list(dict.fromkeys(p[0] for v in viagens for p in v[4]))
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("stops.txt", "stop_id,stop_name,stop_lat,stop_lon\n" + "".join(f"{p},{p},41.15,{-8.5 - i / 100:.4f}\n" for i, p in enumerate(paragens)))
        z.writestr("routes.txt", "route_id,route_short_name,route_long_name,route_type\n" + "".join(f"{r},{r},{n},1\n" for r, n in rotas))
        z.writestr("calendar.txt", CAL)
        z.writestr("trips.txt", "route_id,service_id,trip_id,trip_headsign,direction_id\n" + "".join(f"{r},U,{t},{d},{s}\n" for t, r, d, s, _ in viagens))
        z.writestr("stop_times.txt", "trip_id,arrival_time,departure_time,stop_id,stop_sequence,pickup_type,drop_off_type\n"
                   + "".join(f"{t},{hora(m)},{hora(m)},{p},{i},{e},{s}\n" for t, _, _, _, ps in viagens for i, (p, m, e, s) in enumerate(ps, 1)))
    conn = sqlite3.connect(":memory:")
    conn.executescript(cd.SCHEMA_TABLES)
    cd.ingest_gtfs(conn, feed, b.getvalue(), datetime.datetime(2026, 12, 30, 6, 0))
    return conn

so = lambda c, t: [r[0] for r in c.execute("SELECT drop_off_type FROM stop_times WHERE trip_id = ? ORDER BY stop_sequence", (t,))]

c = base("x", [("1", "Expresso")], [("V", "1", "D", 0, [("A", 480, 0, 1), ("B", 490, 0, 1), ("C", 500, 0, 0), ("D", 510, 1, 0), ("E", 520, 1, 0)])])
ok("«só se entra» fica na base", so(c, "x:V") == [1, 1, 0, 0, 0], so(c, "x:V"))
c = base("x", [("1", "Expresso")], [("V", "1", "D", 0, [("A", 480, 0, 0), ("B", 490, 0, 0), ("C", 500, 1, 1)])])
ok("no fim da viagem pode-se sempre sair", so(c, "x:V") == [0, 0, 0], so(c, "x:V"))
c = base("x", [("1", "Expresso")], [("V", "1", "D", 0, [("A", 480, 0, 1), ("B", 490, 0, 1), ("C", 500, 0, 1)])])
ok("ficheiro que proíbe sair em todo o lado não conta", so(c, "x:V") == [0, 0, 0], so(c, "x:V"))

FORA = ["Fânzeres", "Venda Nova", "Rio Tinto"]
COMUM = ["Estádio do Dragão", "Campanhã", "Bolhão", "Trindade", "Lapa", "Casa da Música", "Ramalde", "Viso", "Senhora da Hora"]
MAR = ["Vasco da Gama", "Matosinhos Sul", "Senhor de Matosinhos"]
def ps(nomes, t0):
    return [(n, t0 + 2 * i, 1 if i == len(nomes) - 1 else 0, 1 if i == 0 else 0) for i, n in enumerate(nomes)]
c = base("metro_porto", [("F", "Fânzeres – Senhora da Hora"), ("A", "Dragão – Matosinhos")], [
    ("F0", "F", "Senhora da Hora", 0, ps(FORA + COMUM, 480)), ("A0", "A", "Senhor de Matosinhos", 0, ps(COMUM + MAR, 480 + 6)),
    ("F1", "F", "Fânzeres", 1, ps((FORA + COMUM)[::-1], 480 + 6)), ("A1", "A", "Estádio do Dragão", 1, ps((COMUM + MAR)[::-1], 480))])
c.executescript(cd.SCHEMA_INDEXES)
r = metro_f.juntar(c, log=lambda *_: None)
ok("[F] as duas viagens juntam-se na base verdadeira", r["juntas"] == 2, r)
v = c.execute("SELECT trip_headsign, (SELECT COUNT(*) FROM stop_times s WHERE s.trip_id = t.trip_id) FROM trips t WHERE trip_id = 'metro_porto:F0'").fetchone()
ok("[F] vai até Senhor de Matosinhos com as 15 estações", v == ("Senhor de Matosinhos", 15), v)
sh = c.execute("SELECT trip_id, pickup_type, drop_off_type FROM stop_times WHERE stop_id = 'metro_porto:Senhora da Hora' AND trip_id LIKE '%:F_'").fetchall()
ok("[F] na Senhora da Hora entra-se e sai-se", all(x[1:] == (0, 0) for x in sh) and len(sh) == 2, sh)

# desenho das viagens que só fazem parte da linha
fim = [(41.15, -8.5 - i / 100) for i in range(15)]
nomes = FORA + COMUM + MAR
c.execute("INSERT INTO shapes VALUES ('S', 'metro_porto', ?)", (cd.codificar_polilinha([fim[nomes.index(n)] for n in COMUM + MAR]),))
c.execute("UPDATE trips SET shape_id = 'S' WHERE trip_id = 'metro_porto:A0'")
c.execute("UPDATE trips SET shape_id = 'outra' WHERE trip_id <> 'metro_porto:A0'")
c.execute("INSERT INTO trips VALUES ('curta', 'metro_porto', 'metro_porto:A', 'U', 'Senhora da Hora', 0, NULL)")
c.executemany("INSERT INTO stop_times (feed_id, trip_id, stop_id, arrival_secs, departure_secs, stop_sequence) VALUES ('metro_porto', 'curta', ?, ?, ?, ?)",
              [(f"metro_porto:{n}", 600 + i * 60, 600 + i * 60, i) for i, n in enumerate(COMUM, 1)])
c.execute("DELETE FROM trips WHERE shape_id = 'outra'")
feitas = metro_f.desenhar_parciais(c, cd.codificar_polilinha, cd.descodificar_polilinha)
p = cd.descodificar_polilinha(c.execute("SELECT pontos FROM shapes WHERE shape_id = (SELECT shape_id FROM trips WHERE trip_id = 'curta')").fetchone()[0])
ok("[A] o metro que fica pela Senhora da Hora só leva o desenho até lá", feitas == 1 and len(p) == len(COMUM) and abs(p[-1][1] - fim[nomes.index("Senhora da Hora")][1]) < 1e-5, p)

# as colunas que os módulos do metro usam existem nas tabelas verdadeiras
reais = {t: {r[1] for r in c.execute(f"PRAGMA table_info({t})")} for t in ("stop_times", "trips", "calendar_dates", "routes")}
for f in ("metro_f.py", "metro_especiais.py", "festivos.py"):
    txt = re.sub(r'"\s*\n\s*(?:f?")', "", open(f, encoding="utf-8").read())
    for tabela, cols in re.findall(r"INTO (stop_times|trips|calendar_dates|routes) \(([a-z_, ]+)\)", txt):
        faltam = {x.strip() for x in cols.split(",")} - reais[tabela]
        ok(f"[{f}] colunas de {tabela}", not faltam, faltam)
sys.exit(1 if falhas else 0)
