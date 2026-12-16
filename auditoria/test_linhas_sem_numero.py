#!/usr/bin/env python3
"""Linhas sem número no ficheiro do operador (route_short_name vazio, nome «Linha Azul»). A base guardava o route_id como
número e a app mostrava «0001»/«0002» em Tavira (Sobe e Desce), o mesmo em Olhão (tld-4319) e no Apanha-me! (tld-4318).
Regra: número vazio e nome «Linha <cor>» -> a linha fica com a cor como nome curto («Azul»). Linhas com número ficam
como estão; nomes que não são «Linha ...» continuam com o route_id.
routes.txt de Tavira e Olhão como vieram dos operadores em 16/12/2026.
Uso: python auditoria/test_linhas_sem_numero.py   (a partir da raiz do repositório; falha com exit 1)"""
import datetime, io, os, sqlite3, sys, zipfile
sys.path.insert(0, os.getcwd())
import construir_dados as cd

falhas = 0
def ok(nome, cond, extra=""):
    global falhas
    if not cond: falhas += 1
    print(("OK     " if cond else "FALHOU "), nome, extra)

def gtfs(routes):
    b = io.BytesIO()
    ids = [linha.split(",")[0] for linha in routes.strip().splitlines()[1:]]
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("stops.txt", "stop_id,stop_name,stop_lat,stop_lon\nA,Mercado,37.1270,-7.6480\nB,Estação,37.1290,-7.6500\n")
        z.writestr("routes.txt", routes)
        z.writestr("calendar.txt", "service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,start_date,end_date\n"
                                   "U,1,1,1,1,1,1,1,20260101,20271231\n")
        z.writestr("trips.txt", "route_id,service_id,trip_id,direction_id\n" + "".join(f"{r},U,T{r},0\n" for r in ids))
        z.writestr("stop_times.txt", "trip_id,arrival_time,departure_time,stop_id,stop_sequence\n"
                   + "".join(f"T{r},08:00:00,08:00:00,A,1\nT{r},08:05:00,08:05:00,B,2\n" for r in ids))
    conn = sqlite3.connect(":memory:")
    conn.executescript(cd.SCHEMA_TABLES)
    cd.ingest_gtfs(conn, "t", b.getvalue(), datetime.datetime(2026, 12, 16, 6, 0))
    return dict(conn.execute("SELECT route_id, route_short_name FROM routes").fetchall())

# Tavira (Sobe e Desce), ficheiro do operador
tavira = gtfs("route_id,agency_id,route_short_name,route_long_name,route_type,route_color,route_text_color\n"
              "0001,1,,Linha Azul,3,0000FF,FFFFFF\n0002,1,,Linha Vermelha,3,FF0000,FFFFFF\n")
ok("[Tavira] Linha Azul aparece como «Azul», não «0001»", tavira.get("t:0001") == "Azul", repr(tavira.get("t:0001")))
ok("[Tavira] Linha Vermelha aparece como «Vermelha»", tavira.get("t:0002") == "Vermelha", repr(tavira.get("t:0002")))

# Olhão (tld-4319) e Apanha-me! (tld-4318): nomes com duas palavras
olhao = gtfs("route_id,route_short_name,route_long_name,route_type\n0004,,Linha Azul A,3\n7,,Linha Verde Nocturna,3\n")
ok("[Olhão] Linha Azul A -> «Azul A»", olhao.get("t:0004") == "Azul A", repr(olhao.get("t:0004")))
ok("[Apanha-me] Linha Verde Nocturna -> «Verde Nocturna»", olhao.get("t:7") == "Verde Nocturna", repr(olhao.get("t:7")))

# O que não muda
outros = gtfs("route_id,route_short_name,route_long_name,route_type\n"
              "R1,12,Linha Azul,3\n"            # tem número: fica o número
              "R2,,Circuito Urbano,3\n"         # não é «Linha ...»: fica o route_id, como antes
              "R3,,,3\n"                        # sem nada: fica o route_id
              "R4,,Linha de Cascais e Sintra e mais,3\n"  # nome comprido de mais para número: fica o route_id
              "R5, 7 ,Linha 7,3\n")              # espaços à volta do número saem
ok("[com número] fica o número do operador", outros.get("t:R1") == "12", repr(outros.get("t:R1")))
ok("[outro nome] fica o route_id", outros.get("t:R2") == "R2", repr(outros.get("t:R2")))
ok("[sem nome] fica o route_id", outros.get("t:R3") == "R3", repr(outros.get("t:R3")))
ok("[nome comprido] fica o route_id", outros.get("t:R4") == "R4", repr(outros.get("t:R4")))
ok("[espaços] número sem espaços à volta", outros.get("t:R5") == "7", repr(outros.get("t:R5")))
sys.exit(1 if falhas else 0)
