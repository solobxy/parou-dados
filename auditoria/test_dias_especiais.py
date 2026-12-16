#!/usr/bin/env python3
"""Dias especiais do Natal (auditoria de 16/12/2026):
- Horários do Funchal: a 24/12 vale o horário de sábado; a 25/12 não há viagens (aviso e PDF oficiais);
- Rodoeste: a 25/12 não há viagens;
- Carris: a 24/12 o operador tira o serviço de dia útil e põe um «Vespera de Natal_Util» sem viagens; o dia ficava sem
  nenhuma viagem (a remoção ganhava ao preenchimento). Tem de ficar com o horário de dia útil.
Uso: python auditoria/test_dias_especiais.py   (a partir da raiz do repositório; falha com exit 1)"""
import datetime, io, os, sqlite3, sys, zipfile
sys.path.insert(0, os.getcwd())
import construir_dados as cd

falhas = 0
def ok(nome, cond, extra=""):
    global falhas
    if not cond: falhas += 1
    print(("OK     " if cond else "FALHOU "), nome, extra)

def gtfs(feed, calendar, extra_dates=""):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("stops.txt", "stop_id,stop_name,stop_lat,stop_lon\nA,Praça,32.65,-16.91\nB,Lido,32.64,-16.93\n")
        z.writestr("routes.txt", "route_id,route_short_name,route_long_name,route_type\nL1,1,Praça - Lido,3\n")
        z.writestr("calendar.txt", "service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,start_date,end_date\n" + calendar)
        z.writestr("calendar_dates.txt", "service_id,date,exception_type\n" + extra_dates)
        sids = [l.split(",")[0] for l in calendar.strip().splitlines()]
        z.writestr("trips.txt", "route_id,service_id,trip_id,direction_id\n" + "".join(f"L1,{s},T{s},0\n" for s in sids if s != "VESPERA"))
        z.writestr("stop_times.txt", "trip_id,arrival_time,departure_time,stop_id,stop_sequence\n"
                   + "".join(f"T{s},08:00:00,08:00:00,A,1\nT{s},08:10:00,08:10:00,B,2\n" for s in sids if s != "VESPERA"))
    conn = sqlite3.connect(":memory:")
    conn.executescript(cd.SCHEMA_TABLES)
    cd.ingest_gtfs(conn, feed, b.getvalue(), datetime.datetime(2026, 12, 16, 6, 0))
    return conn

def ativos(conn, feed, ymd):
    """Serviços com viagens nesse dia (calendário semanal + exceções), como a app calcula"""
    d = datetime.date(int(ymd[:4]), int(ymd[4:6]), int(ymd[6:8]))
    col = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"][d.weekday()]
    on = {r[0] for r in conn.execute(f"SELECT service_id FROM calendar WHERE feed_id=? AND start_date<=? AND end_date>=? AND {col}=1", (feed, ymd, ymd))}
    for sid, et in conn.execute("SELECT service_id, exception_type FROM calendar_dates WHERE feed_id=? AND date=? ORDER BY exception_type", (feed, ymd)):
        (on.add if et == 1 else on.discard)(sid)
    com_viagens = {r[0] for r in conn.execute("SELECT DISTINCT service_id FROM trips WHERE feed_id=?", (feed,))}
    return {x.split(":", 1)[-1] for x in on if x in com_viagens}

CAL = ("UTIL,1,1,1,1,1,0,0,20260101,20271231\nSAB,0,0,0,0,0,1,0,20260101,20271231\nDOM,0,0,0,0,0,0,1,20260101,20271231\n")
f = gtfs("horarios_funchal", CAL)
ok("[Funchal] 23/12 (quarta): dia útil", ativos(f, "horarios_funchal", "20261223") == {"UTIL"}, ativos(f, "horarios_funchal", "20261223"))
ok("[Funchal] 24/12: horário de sábado", ativos(f, "horarios_funchal", "20261224") == {"SAB"}, ativos(f, "horarios_funchal", "20261224"))
ok("[Funchal] 25/12: sem viagens", ativos(f, "horarios_funchal", "20261225") == set(), ativos(f, "horarios_funchal", "20261225"))
ok("[Funchal] 26/12 (sábado): sábado", ativos(f, "horarios_funchal", "20261226") == {"SAB"}, ativos(f, "horarios_funchal", "20261226"))
f2 = gtfs("horarios_funchal", CAL, "SAB,20261226,2\nDOM,20261226,1\n")
ok("[Funchal] 24/12 com o sábado 26/12 a ter horário de domingo (feriado regional): fica o sábado normal", ativos(f2, "horarios_funchal", "20261224") == {"SAB"}, ativos(f2, "horarios_funchal", "20261224"))
r = gtfs("siga_rodoeste", CAL)
ok("[Rodoeste] 25/12: sem viagens", ativos(r, "siga_rodoeste", "20261225") == set(), ativos(r, "siga_rodoeste", "20261225"))
ok("[Rodoeste] 24/12: dia útil (sem regra)", ativos(r, "siga_rodoeste", "20261224") == {"UTIL"}, ativos(r, "siga_rodoeste", "20261224"))
c = gtfs("carris", CAL + "VESPERA,0,0,0,0,0,0,0,20261224,20261224\n", "UTIL,20261224,2\nVESPERA,20261224,1\n")
ok("[Carris] 24/12 com «Vespera de Natal» sem viagens: fica o dia útil", ativos(c, "carris", "20261224") == {"UTIL"}, ativos(c, "carris", "20261224"))
ok("[Carris] 23/12: dia útil", ativos(c, "carris", "20261223") == {"UTIL"})

# Uma linha só sem viagens (Aerobus da CAM, 3-500, no dia de Natal): o resto da rede anda nesse dia
b = io.BytesIO()
with zipfile.ZipFile(b, "w") as z:
    z.writestr("stops.txt", "stop_id,stop_name,stop_lat,stop_lon\nA,Praça,32.65,-16.91\nB,Aeroporto,32.69,-16.77\n")
    z.writestr("routes.txt", "route_id,route_short_name,route_long_name,route_type\n3-500,500,Aerobus,3\n3-113,113,Outra,3\n")
    z.writestr("calendar.txt", "service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,start_date,end_date\nTODOS,1,1,1,1,1,1,1,20260101,20271231\n")
    z.writestr("trips.txt", "route_id,service_id,trip_id,direction_id\n3-500,TODOS,AERO,0\n3-113,TODOS,OUTRA,0\n")
    z.writestr("stop_times.txt", "trip_id,arrival_time,departure_time,stop_id,stop_sequence\n"
               + "".join(f"{t},08:00:00,08:00:00,A,1\n{t},08:30:00,08:30:00,B,2\n" for t in ("AERO", "OUTRA")))
conn = sqlite3.connect(":memory:")
conn.executescript(cd.SCHEMA_TABLES)
cd.ingest_gtfs(conn, "cam_madeira", b.getvalue(), datetime.datetime(2026, 12, 16, 6, 0))
def viagens(ymd):
    on = ativos(conn, "cam_madeira", ymd)
    return sorted(r[0].split(":", 1)[1] for r in conn.execute("SELECT trip_id, service_id FROM trips WHERE feed_id='cam_madeira'") if r[1].split(":", 1)[-1] in on or r[1] in on)
ok("[CAM] 24/12: Aerobus e a outra linha", viagens("20261224") == ["AERO", "OUTRA"], viagens("20261224"))
ok("[CAM] 25/12: só a outra linha (Aerobus sem viagens)", viagens("20261225") == ["OUTRA"], viagens("20261225"))
ok("[CAM] 26/12: Aerobus outra vez", viagens("20261226") == ["AERO", "OUTRA"], viagens("20261226"))

# Rodoeste 380 sem viagens a 1/1, que fica fora da janela de 14 dias: o serviço de domingo traz 1/1 como dia extra
# (calendar_dates do operador) e a linha não pode ganhar esse dia
b = io.BytesIO()
with zipfile.ZipFile(b, "w") as z:
    z.writestr("stops.txt", "stop_id,stop_name,stop_lat,stop_lon\nA,Funchal,32.65,-16.91\nB,Porto Moniz,32.86,-17.17\n")
    z.writestr("routes.txt", "route_id,route_short_name,route_long_name,route_type\n2-380,380,Porto Moniz,3\n2-139,139,Outra,3\n")
    z.writestr("calendar.txt", "service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,start_date,end_date\nD,0,0,0,0,0,0,1,20260101,20271231\n")
    z.writestr("calendar_dates.txt", "service_id,date,exception_type\nD,20270101,1\n")
    z.writestr("trips.txt", "route_id,service_id,trip_id,direction_id\n2-380,D,R380,0\n2-139,D,R139,0\n")
    z.writestr("stop_times.txt", "trip_id,arrival_time,departure_time,stop_id,stop_sequence\n"
               + "".join(f"{t},08:00:00,08:00:00,A,1\n{t},09:30:00,09:30:00,B,2\n" for t in ("R380", "R139")))
conn = sqlite3.connect(":memory:")
conn.executescript(cd.SCHEMA_TABLES)
cd.ingest_gtfs(conn, "siga_rodoeste", b.getvalue(), datetime.datetime(2026, 12, 16, 6, 0))
def viagens_r(ymd):
    on = ativos(conn, "siga_rodoeste", ymd)
    return sorted(r[0].split(":", 1)[1] for r in conn.execute("SELECT trip_id, service_id FROM trips WHERE feed_id='siga_rodoeste'") if r[1].split(":", 1)[-1] in on or r[1] in on)
ok("[Rodoeste] 1/1 (fora da janela): só a outra linha", viagens_r("20270101") == ["R139"], viagens_r("20270101"))
ok("[Rodoeste] 3/1: a 380 outra vez", viagens_r("20270103") == ["R139", "R380"], viagens_r("20270103"))
print(f"{falhas} FALHA(S)" if falhas else "Tudo certo")
sys.exit(1 if falhas else 0)
