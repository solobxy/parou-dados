#!/usr/bin/env python3
"""Porto Santo Line (porto_santo_line.py): Funchal <-> Porto Santo, horário oficial dia a dia -> GTFS. Operador que
faltava (16/12/2026). Usa as páginas oficiais guardadas em auditoria/fixtures/porto_santo_line/ (índice e 5 meses).
Verifica: links dos meses no índice, datas com ano de 2 ou 4 algarismos, «–»/«n/a» = sem viagem, duas partidas na
mesma célula («08:00/16:00»), paragem anual (janeiro 2027 sem viagens depois de dia 3), GTFS lido pelo
construir_dados, 100 % das paragens com coordenadas e nenhuma viagem acima de 90 km/h (nem acima dos 21 nós do navio).
Uso: python auditoria/test_porto_santo_line.py   (a partir da raiz do repositório; falha com exit 1)"""
import datetime as dt, gzip, math, os, sqlite3, sys
sys.path.insert(0, os.getcwd())
import porto_santo_line as p
import construir_dados as cd

falhas = 0
def ok(nome, cond, extra=""):
    global falhas
    if not cond: falhas += 1
    print(("OK     " if cond else "FALHOU "), nome, extra)

FIX = "auditoria/fixtures/porto_santo_line/"
ler = lambda n: gzip.open(FIX + n + ".html.gz", "rt", encoding="utf-8").read()
D = dt.date
pags = p.paginas_de_meses(ler("indice"))
ok("índice com dezembro 2026 e agosto 2027", (2026, 12) in pags and (2027, 8) in pags and (2027, 3) in pags, str(sorted(pags))[:120])
dez = p.ler_mes(ler("dezembro-2026"))
ok("dezembro: 31 dias", len(dez) == 31)
ok("16/12 08:00 e 18:00", dez[D(2026, 12, 16)] == {"FNC": [28800], "PXO": [64800]}, str(dez[D(2026, 12, 16)]))
ok("15/12 «–» = sem viagens", dez[D(2026, 12, 15)] == {"FNC": [], "PXO": []})
jan = p.ler_mes(ler("janeiro-2027"))
ok("janeiro: ano com 2 algarismos e paragem do navio", jan[D(2027, 1, 3)] == {"FNC": [28800], "PXO": [43200]}
   and jan[D(2027, 1, 10)] == {"FNC": [], "PXO": []})
F18 = "<p>Informamos que o navio Lobo Marinho iniciará a sua manutenção anual no início do ano de 2027, sendo a sua última viagem a 3 de janeiro (domingo), com saída do Funchal às 8h e regresso do Porto Santo às 18h. Estima-se</p>"
ok("aviso da última viagem: 8h e 18h", p.ler_aviso(F18, D(2027, 1, 2)) == {D(2027, 1, 3): {"FNC": [28800], "PXO": [64800]}}, str(p.ler_aviso(F18, D(2027, 1, 2))))
ok("aviso lido em dezembro é do janeiro seguinte; «ao meio-dia» e «8h30»", p.ler_aviso(F18.replace("às 18h", "ao meio-dia").replace("às 8h", "às 8h30"), D(2026, 12, 20)) == {D(2027, 1, 3): {"FNC": [30600], "PXO": [43200]}})
ok("página sem o aviso não mexe em nada", p.ler_aviso("<p>Porto Santo... é mesmo aqui ao lado!</p>", D(2027, 2, 1)) == {})
mar = p.ler_mes(ler("marco-2027"))
ok("«n/a» = sem viagens", mar[D(2027, 3, 2)] == {"FNC": [], "PXO": []})
ago = p.ler_mes(ler("agosto-2027"))
ok("duas partidas na mesma célula", ago[D(2027, 8, 1)] == {"FNC": [28800, 57600], "PXO": [43200, 72000]})

todos = {**dez, **jan}
corpo, rel = p.construir_gtfs(todos, D(2026, 12, 16), 20)
ok("sem dias sem tabela entre dez e jan", not rel["dias_sem_tabela"], str(rel["dias_sem_tabela"]))
conn = sqlite3.connect(":memory:")
conn.executescript(cd.SCHEMA_TABLES)
cd.ingest_gtfs(conn, "porto_santo_line", corpo, dt.datetime(2026, 12, 16, 6, 0))
st = conn.execute("select count(*), sum(stop_lat is not null and stop_lat<>0 and stop_lon is not null) from stops").fetchone()
ok("100 % das paragens com coordenadas", st == (2, 2), str(st))
ok("uma linha de barco", conn.execute("select count(*) from routes where route_type=4").fetchone()[0] == 1)
pos = {r[0]: (r[1], r[2]) for r in conn.execute("select stop_id, stop_lat, stop_lon from stops")}
def km(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (*a, *b))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))
ant, vel = {}, []
for tid, sid, t in conn.execute("select trip_id, stop_id, departure_secs from stop_times order by trip_id, stop_sequence"):
    if tid in ant:
        vel.append(km(pos[ant[tid][0]], pos[sid]) / ((t - ant[tid][1]) / 3600))
    ant[tid] = (sid, t)
ok("velocidade possível (< 90 km/h e <= 21 nós = 38,9 km/h)", vel and max(vel) < 38.9, f"{len(vel)} viagens, máx {max(vel):.1f} km/h")
print(f"\n{'TUDO OK' if not falhas else f'{falhas} FALHAS'}")
sys.exit(1 if falhas else 0)
