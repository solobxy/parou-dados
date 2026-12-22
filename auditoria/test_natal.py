#!/usr/bin/env python3
"""Horários do Natal que o GTFS dos operadores não traz ou traz errados (auditoria de 21/12/2026):
- Metro de Lisboa e do Porto e Metro Mondego: fecham mais cedo a 24/12 e abrem mais tarde a 25/12 (comunicados);
- Metro Mondego: o operador gera os feriados como dias úteis; valem os horários de «domingos e feriados»;
- STCP: o serviço da véspera (sem autocarros à noite) vinha repetido em 28, 29 e 30/12;
- Carris: a 24/12 entrava o horário escolar de inverno no meio das férias;
- o aviso «horário possivelmente desatualizado» diz em que dias foi preenchido, para a app só o mostrar nesses.
Uso: python auditoria/test_natal.py   (a partir da raiz do repositório; falha com exit 1)"""
import datetime, io, os, sqlite3, sys, zipfile
sys.path.insert(0, os.getcwd())
import construir_dados as cd

falhas = 0
def ok(nome, cond, extra=""):
    global falhas
    if not cond: falhas += 1
    print(("OK     " if cond else "FALHOU "), nome, extra if not cond else "")

HOJE = datetime.datetime(2026, 12, 21, 6, 0)
dias = lambda a, b: [(datetime.date(*a) + datetime.timedelta(n)) for n in range((datetime.date(*b) - datetime.date(*a)).days + 1)]
ymd = lambda d: d.strftime("%Y%m%d")

def montar(feed, viagens, datas, calendar="", rotas="R,L1,Linha,1\n", preencher=True):
    """viagens: [(id, serviço, 'HH:MM', rota)]"""
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("stops.txt", "stop_id,stop_name,stop_lat,stop_lon\nA,Um,40.2,-8.4\nB,Dois,40.21,-8.41\n")
        z.writestr("routes.txt", "route_id,route_short_name,route_long_name,route_type\n" + rotas)
        if calendar:
            z.writestr("calendar.txt", "service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,start_date,end_date\n" + calendar)
        z.writestr("calendar_dates.txt", "service_id,date,exception_type\n" + "".join(f"{s},{d},{t}\n" for s, d, t in datas))
        z.writestr("trips.txt", "route_id,service_id,trip_id,direction_id\n" + "".join(f"{r},{s},{t},0\n" for t, s, _, r in viagens))
        z.writestr("stop_times.txt", "trip_id,arrival_time,departure_time,stop_id,stop_sequence\n" + "".join(
            f"{t},{h}:00,{h}:00,A,1\n{t},{int(h[:2]) + 1:02d}{h[2:]}:00,{int(h[:2]) + 1:02d}{h[2:]}:00,B,2\n" for t, _, h, _ in viagens))
    conn = sqlite3.connect(":memory:")
    conn.executescript(cd.SCHEMA_TABLES)
    stats = cd.ingest_gtfs(conn, feed, b.getvalue(), HOJE, preencher_buracos=preencher)
    return conn, stats

def partidas(conn, feed, dia):
    """Horas das viagens ativas nesse dia, como a app as calcula"""
    d = datetime.datetime.strptime(dia, "%Y%m%d").date()
    col = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"][d.weekday()]
    on = {r[0] for r in conn.execute(f"SELECT service_id FROM calendar WHERE feed_id=? AND start_date<=? AND end_date>=? AND {col}=1", (feed, dia, dia))}
    on |= {r[0] for r in conn.execute("SELECT service_id FROM calendar_dates WHERE feed_id=? AND date=? AND exception_type=1", (feed, dia))}
    on -= {r[0] for r in conn.execute("SELECT service_id FROM calendar_dates WHERE feed_id=? AND date=? AND exception_type=2", (feed, dia))}
    return sorted(f"{s // 3600:02d}:{s % 3600 // 60:02d}" for sv, s in conn.execute(
        "SELECT t.service_id, MIN(st.departure_secs) FROM trips t JOIN stop_times st ON st.trip_id = t.trip_id WHERE t.feed_id=? GROUP BY t.trip_id", (feed,)) if sv in on)

# --- Metro de Lisboa: calendário semanal
cal = "UTIL,1,1,1,1,1,0,0,20260101,20271231\nFDS,0,0,0,0,0,1,1,20260101,20271231\n"
v = [(f"{s}{h}", s, h, "R") for s in ("UTIL", "FDS") for h in ("06:30", "07:59", "08:00", "21:59", "22:00", "25:10")]
c, _ = montar("metro_lisboa", v, [], cal)
todas = ["06:30", "07:59", "08:00", "21:59", "22:00", "25:10"]
ok("[Metro Lisboa] 23/12: horário normal", partidas(c, "metro_lisboa", "20261223") == todas, partidas(c, "metro_lisboa", "20261223"))
ok("[Metro Lisboa] 24/12: nada a partir das 22h00", partidas(c, "metro_lisboa", "20261224") == ["06:30", "07:59", "08:00", "21:59"], partidas(c, "metro_lisboa", "20261224"))
ok("[Metro Lisboa] 25/12: nada antes das 08h00", partidas(c, "metro_lisboa", "20261225") == ["08:00", "21:59", "22:00", "25:10"], partidas(c, "metro_lisboa", "20261225"))
for d in ("20261226", "20261228", "20261231", "20270105"):
    ok(f"[Metro Lisboa] {d}: as viagens voltam todas, sem repetidas", partidas(c, "metro_lisboa", d) == todas, partidas(c, "metro_lisboa", d))
c, _ = montar("outro_metro", v, [], cal)
ok("[outro operador] a janela não se aplica", len(partidas(c, "outro_metro", "20261224")) == 6)

# --- Metro Mondego: só calendar_dates, feriados gerados como dias úteis
datas = [({5: "SAB", 6: "DOM"}.get(d.weekday(), "UTIL"), ymd(d), 1) for d in dias((2026, 12, 1), (2027, 1, 31))]
v = [(f"{s}-{h}-{r}", s, h, r) for s, hs in (("UTIL", ("04:42", "12:00", "20:31", "21:00", "23:00")), ("SAB", ("07:00",)), ("DOM", ("06:00", "06:40", "10:00", "23:10"))) for h in hs for r in ("U", "S")]
c, _ = montar("metro_mondego", v, datas, rotas="U,U1,Coimbra B,3\nS,S1,Serpins,3\n")
ok("[Mondego] 23/12: dia útil", len(partidas(c, "metro_mondego", "20261223")) == 10)
ok("[Mondego] 24/12: suburbana até às 20h31, urbanas até às 21h16", partidas(c, "metro_mondego", "20261224") == ["04:42", "04:42", "12:00", "12:00", "20:31", "20:31", "21:00"], partidas(c, "metro_mondego", "20261224"))
ok("[Mondego] 25/12: horário de domingo, a começar mais tarde", partidas(c, "metro_mondego", "20261225") == ["06:40", "10:00", "10:00", "23:10", "23:10"], partidas(c, "metro_mondego", "20261225"))
ok("[Mondego] 1/1: domingo inteiro", len(partidas(c, "metro_mondego", "20270101")) == 8, partidas(c, "metro_mondego", "20270101"))
ok("[Mondego] 27/12: domingo inteiro", len(partidas(c, "metro_mondego", "20261227")) == 8)
# um feriado com serviço próprio é decisão do operador
d2 = [(("FERIADO" if x[1] == "20261225" else x[0]), x[1], 1) for x in datas]
c, _ = montar("operador_x", [(f"{s}1", s, "10:00", "R") for s in ("UTIL", "SAB", "DOM")] + [("F1", "FERIADO", "11:00", "R")], d2)
ok("[feriado com serviço próprio] não se mexe", partidas(c, "operador_x", "20261225") == ["11:00"], partidas(c, "operador_x", "20261225"))

# --- STCP: véspera repetida
def stcp(vesperas):
    out = []
    for d in dias((2026, 12, 21), (2027, 1, 3)):
        s = "DOM" if d.weekday() == 6 or (d.month, d.day) in ((12, 25), (1, 1)) else "SAB" if d.weekday() == 5 else "VESP" if ymd(d) in vesperas else "FERIAS"
        out.append((s, ymd(d), 1))
    return out
noite = [(f"F{i}", "FERIAS", f"{20 + i % 4}:{i % 60:02d}", "R") for i in range(60)] + [("Fd", "FERIAS", "09:00", "R")]
vesp = [("V1", "VESP", "09:30", "R"), ("V2", "VESP", "21:00", "R")]
resto = [("S1", "SAB", "10:00", "R"), ("D1", "DOM", "11:00", "R")]
c, _ = montar("stcp", noite + vesp + resto, stcp({"20261224", "20261228", "20261229", "20261230", "20261231"}))
ok("[STCP] 24/12: o horário da véspera", partidas(c, "stcp", "20261224") == ["09:30", "21:00"], partidas(c, "stcp", "20261224"))
for d in ("20261228", "20261229", "20261230"):
    ok(f"[STCP] {d}: dia útil das férias, com noite", len(partidas(c, "stcp", d)) == 61, partidas(c, "stcp", d)[:4])
ok("[STCP] 31/12: como o operador publica", partidas(c, "stcp", "20261231") == ["09:30", "21:00"])
# o serviço escolar a partir de 4/1 vem sem viagens: vale um dia útil normal, nunca a véspera de Ano Novo
c, _ = montar("stcp", noite + vesp + resto, stcp({"20261224", "20261228", "20261229", "20261230", "20261231"}) + [("ESCOLAR", d, 1) ("20270104",)])
for d in ("20270104",):
    ok(f"[STCP] {d}: dia útil com noite, não o horário de 31/12", len(partidas(c, "stcp", d)) == 61, partidas(c, "stcp", d)[:4])
c, _ = montar("stcp", noite + [(f"N{i}", "VESP", f"{20 + i % 4}:{i % 60:02d}", "R") for i in range(50)] + resto, stcp({"20261224", "20261228", "20261229", "20261230", "20261231"}))
ok("[horário novo a partir de 24/12, com noite] não se mexe", len(partidas(c, "stcp", "20261228")) == 50, len(partidas(c, "stcp", "20261228")))

# --- Carris: serviço especial vazio a 24/12 no meio das férias
cal = "INV,1,1,1,1,1,0,0,20260601,20270701\nDOM,0,0,0,0,0,1,1,20260601,20270701\n"
datas = [x for d in ("20261221", "20261222", "20261223", "20261228", "20261229", "20261230", "20261231") for x in (("INV", d, 2), ("FERIAS", d, 1))]
datas += [("INV", "20261224", 2), ("VESPERA", "20261224", 1)]
v = [(f"I{i}", "INV", f"{8 + i:02d}:00", "R") for i in range(9)] + [(f"F{i}", "FERIAS", f"{8 + i:02d}:30", "R") for i in range(5)] + [("D", "DOM", "12:00", "R")]
c, st = montar("carris", v, datas, cal)
ok("[Carris] 24/12: o dia útil das férias, não o escolar", partidas(c, "carris", "20261224") == partidas(c, "carris", "20261223") != [], partidas(c, "carris", "20261224"))
ok("[aviso] diz o dia preenchido", st["dias_preenchidos"] == ["20261224"], st["dias_preenchidos"])
print(f"{falhas} FALHA(S)" if falhas else "Tudo certo")
sys.exit(1 if falhas else 0)
