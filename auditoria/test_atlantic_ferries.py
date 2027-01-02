#!/usr/bin/env python3
"""Atlantic Ferries (atlantic_ferries.py): travessia Setúbal <-> Tróia, horários em PDF -> GTFS. Operador que faltava
(16/12/2026). Usa a página e os 5 PDFs oficiais de 2026 guardados em auditoria/fixtures/atlantic_ferries/.
Verifica: datas de cada época tiradas da página, colunas por metade (1 = todos os dias, 2 = dias úteis | fins de
semana e feriados), horas depois da meia-noite, feriado a meio da semana com o horário de fim de semana, GTFS lido
pelo construir_dados, 100 % das paragens com coordenadas e nenhuma viagem acima de 90 km/h.
Uso: python auditoria/test_atlantic_ferries.py   (a partir da raiz do repositório; falha com exit 1)"""
import datetime as dt, gzip, math, os, sqlite3, sys
sys.path.insert(0, os.getcwd())
import atlantic_ferries as a
import construir_dados as cd

falhas = 0
def ok(nome, cond, extra=""):
    global falhas
    if not cond: falhas += 1
    print(("OK     " if cond else "FALHOU "), nome, extra)

FIX = "auditoria/fixtures/atlantic_ferries/"
D = dt.date
html = gzip.open(FIX + "pagina-2026-12-16.html.gz", "rt", encoding="utf-8").read()
ep = {e["url"].rsplit("/", 1)[1]: e for e in a.epocas_da_pagina(html)}
ok("5 PDFs de horário na página", len(ep) == 5, str(sorted(ep)))
ok("datas: catamarã época baixa em dois intervalos",
   ep["Catamaran_EpocaBaixa_2026.pdf"]["intervalos"] == [(D(2026, 1, 1), D(2026, 7, 3)), (D(2026, 9, 7), D(2026, 12, 31))])
ok("datas: «31 DEZ» abreviado", ep["Ferries_EpocaBaixa_2026.pdf"]["intervalos"][-1] == (D(2026, 9, 14), D(2026, 12, 31)))
ok("datas: ferry época alta", ep["Ferries_EpocaAlta_2026.pdf"]["intervalos"] == [(D(2026, 6, 19), D(2026, 9, 13))])

for nome, e in ep.items():
    e["tabela"] = a.ler_pdf(*a.palavras_pdf(open(FIX + nome, "rb").read()))
t = ep["Ferries_EpocaBaixa_2026.pdf"]["tabela"]
ok("ferry baixa: uma coluna por margem, 15 partidas", [len(c) for c in t["setubal"] + t["troia"]] == [15, 15])
ok("ferry baixa: Tróia 21:15 (linha só com a margem direita)", 21 * 3600 + 15 * 60 in t["troia"][0]
   and 21 * 3600 + 15 * 60 not in t["setubal"][0])
t = ep["Ferries_EpocaAlta_2026.pdf"]["tabela"]
ok("ferry alta: seg-qui 27 | sex-dom 30", [len(c) for c in t["setubal"]] == [27, 30], str([len(c) for c in t["setubal"]]))
ok("ferry alta: 00:20 de sexta conta como 24:20", t["setubal"][1][-1] == 24 * 3600 + 20 * 60)
t = ep["Catamaran_EpocaBaixa_2026.pdf"]["tabela"]
ok("catamarã baixa: 24 horas, última às 04:30 de Tróia = 28:30", t["troia"][0][-1] == 28 * 3600 + 30 * 60
   and t["setubal"][0][0] == 6 * 3600 + 20 * 60)
t = ep["Catamaran_EpocaAlta_2026.pdf"]["tabela"]
ok("catamarã alta: 10:00 e 10:40 em dias úteis", {36000, 38400} <= set(t["setubal"][0]))

ok("feriado a uma quarta (10/06) = fim de semana", a.dias_da_coluna("Ferries", 2, 1, D(2026, 6, 10))
   and not a.dias_da_coluna("Ferries", 2, 0, D(2026, 6, 10)))
ok("sexta no ferry = 2.ª coluna; no catamarã = 1.ª", a.dias_da_coluna("Ferries", 2, 1, D(2026, 7, 10))
   and a.dias_da_coluna("Catamaran", 2, 0, D(2026, 7, 10)))

# Fim de ano: a época acaba a 31/12 e ainda não há PDFs de 2027. Os fins de semana de janeiro continuam a ter barcos, hoje e daqui
# a três semanas (a 29/12/2026 ficavam a zero porque só se tinham visto dias úteis).
for quando in (D(2026, 12, 29), D(2027, 1, 20)):
    corpo_ano, _ = a.construir_gtfs(list(ep.values()), quando, 17)
    c2 = sqlite3.connect(":memory:"); c2.executescript(cd.SCHEMA_TABLES)
    cd.ingest_gtfs(c2, "atlantic_ferries", corpo_ano, dt.datetime(quando.year, quando.month, quando.day, 6, 0))
    vazios = [d for d in (quando + dt.timedelta(days=n) for n in range(14)) if not cd.viagens_ativas(c2, d).get("atlantic_ferries")]
    ok(f"fim de ano visto a {quando}: nenhum dia sem barcos", not vazios, str(vazios))

# GTFS pelo construir_dados: janela que atravessa a mudança de época do ferry (18 -> 19 de junho)
corpo, rel = a.construir_gtfs(list(ep.values()), D(2026, 6, 15), 10)
ok("sem dias sem horário", not rel["dias_sem_horario"], str(rel["dias_sem_horario"]))
conn = sqlite3.connect(":memory:")
conn.executescript(cd.SCHEMA_TABLES)
cd.ingest_gtfs(conn, "atlantic_ferries", corpo, dt.datetime(2026, 6, 15, 6, 0))
n_st = conn.execute("select count(*), sum(stop_lat is not null and stop_lon is not null and stop_lat<>0) from stops").fetchone()
ok("100 % das paragens com coordenadas", n_st[0] == 4 and n_st[1] == 4, str(n_st))
ok("duas linhas de barco (route_type 4)", conn.execute("select count(*) from routes where route_type=4").fetchone()[0] == 2)
pos = {r[0]: (r[1], r[2]) for r in conn.execute("select stop_id, stop_lat, stop_lon from stops")}
def km(p, q):
    la1, lo1, la2, lo2 = map(math.radians, (*p, *q))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))
rapidas, total = 0, 0
linhas = conn.execute("select trip_id, stop_id, departure_secs from stop_times order by trip_id, stop_sequence").fetchall()
ant = {}
for tid, sid, tm in linhas:
    v = int(tm)
    if tid in ant:
        total += 1
        s0, v0 = ant[tid]
        if v > v0 and km(pos[s0], pos[sid]) / ((v - v0) / 3600) > 90:
            rapidas += 1
    ant[tid] = (sid, v)
ok("nenhum troço acima de 90 km/h", total > 100 and rapidas == 0, f"{total} troços, {rapidas} rápidos")

# --- 2027: o cabeçalho passou a ter números em texto («13 SETEMBRO A 31 DEZEMBRO 2027»), a tabela de uma coluna mudou de sítio na
#     folha e um dos links traz uma mudança de linha no fim. A 2/1/2027 falhava tudo e ficava o horário de 2026.
import json  # noqa: E402
html = gzip.open(FIX + "pagina-2027-01-02.html.gz", "rt", encoding="utf-8").read()
e27 = {e["url"].rsplit("/", 1)[1]: e for e in a.epocas_da_pagina(html)}
ok("2027: os 5 PDFs, com o link que tem uma mudança de linha", len(e27) == 5, str(sorted(e27)))
ok("2027: as datas do verão não ficam no PDF da época baixa", e27.get("Catamaran_EpocaBaixa_2027.pdf", {}).get("intervalos")
   == [(D(2027, 1, 1), D(2027, 7, 2)), (D(2027, 9, 6), D(2027, 12, 31))]
   and e27.get("Catamaran_EpocaAlta_2027.pdf", {}).get("intervalos") == [(D(2027, 7, 3), D(2027, 9, 5))])
for nome, (largura, pal) in json.loads(gzip.open(FIX + "palavras-2027.json.gz", "rt").read()).items():
    e27[nome]["tabela"] = a.ler_pdf(largura, [tuple(w) for w in pal])
quantas = {n: [len(c) for c in e["tabela"]["setubal"] + e["tabela"]["troia"]] for n, e in e27.items()}
ok("2027: partidas por coluna", quantas == {"Ferries_EpocaBaixa_2027.pdf": [15, 15], "Ferries_EpocaIntermedia_2027.pdf": [15, 30, 15, 30],
   "Ferries_EpocaAlta_2027.pdf": [27, 30, 27, 30], "Catamaran_EpocaBaixa_2027.pdf": [23, 23], "Catamaran_EpocaAlta_2027.pdf": [26, 33, 26, 33]}, str(quantas))
t = e27["Ferries_EpocaBaixa_2027.pdf"]["tabela"]
ok("2027: último ferry às 22:00 de Setúbal e às 22:40 de Tróia", t["setubal"][0][-1] == 79200 and t["troia"][0][-1] == 81600)
todos = [dt.date(2027, 1, 1) + dt.timedelta(days=n) for n in range(365)]
ok("2027: todos os dias do ano com uma só época por serviço", all(sum(x <= d <= y for e in e27.values() if e["servico"] == sv
   for x, y in e["intervalos"]) == 1 for d in todos for sv in ("Ferries", "Catamaran")))
print(f"\n{'TUDO OK' if not falhas else f'{falhas} FALHAS'}")
sys.exit(1 if falhas else 0)
