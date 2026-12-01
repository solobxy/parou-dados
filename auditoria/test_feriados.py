#!/usr/bin/env python3
"""Feriados que o operador não marca no GTFS (falha encontrada a 01/12/2026, feriado: a TUB circulava com o horário de
domingo, o tempo real só trazia viagens de domingo, e a PAROU mostrava o horário de dia útil; o mesmo no Metro de Lisboa).
Regra: num feriado nacional dentro das datas do operador em que ele não pôs nenhuma exceção (calendar_dates) nesse dia,
vale o horário de domingo («domingos e feriados»). Não se mexe quando:
 - o operador marcou esse dia (qualquer exceção nessa data): a decisão é dele;
 - o operador não tem viagens ao domingo (não se inventa um dia sem autocarros);
 - o dia não é feriado.
Uso: python auditoria/test_feriados.py   (a partir da raiz do repositório; falha com exit 1)"""
import io, os, sqlite3, sys, zipfile, datetime
sys.path.insert(0, os.getcwd())
import construir_dados as cd

falhas = 0
def ok(nome, cond, extra=""):
    global falhas
    if not cond: falhas += 1
    print(("OK     " if cond else "FALHOU "), nome, extra)

D = datetime.date
def ymd(d): return d.strftime("%Y%m%d")

def gtfs(marcar_feriado=False, com_domingo=True, so_acrescenta=False):
    """Calendário semanal como a TUB: dias úteis (U, 3 viagens), sábados (S, 2), domingos (DOM, 1), até março."""
    cal = ["service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,start_date,end_date",
           "U,1,1,1,1,1,0,0,20261127,20270331", "S,0,0,0,0,0,1,0,20261127,20270331"]
    if com_domingo:
        cal.append("DOM,0,0,0,0,0,0,1,20261127,20270331")
    datas = ["service_id,date,exception_type"]
    if marcar_feriado:  # o operador diz que no 1.º de dezembro faz o horário de sábado
        datas += ["U,20261201,2", "S,20261201,1"]
    if so_acrescenta:  # como a Carris: acrescenta o serviço de feriados (F) e tira o de domingo, mas esquece o de dia útil
        cal.append("F,0,0,0,0,0,0,0,20261127,20270331")
        datas += ["F,20261201,1", "DOM,20261201,2"]
    viagens = [("U", "TU1"), ("U", "TU2"), ("U", "TU3"), ("S", "TS1"), ("S", "TS2")] + ([("DOM", "TD1")] if com_domingo else []) + ([("F", "TF1")] if so_acrescenta else [])
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("stops.txt", "stop_id,stop_name,stop_lat,stop_lon\nA,Avenida,41.55,-8.42\nB,Estação,41.548,-8.434\n")
        z.writestr("routes.txt", "route_id,route_short_name,route_long_name,route_type\nR2,2,Bom Jesus - Ponte de Prado,3\n")
        z.writestr("calendar.txt", "\n".join(cal) + "\n")
        z.writestr("calendar_dates.txt", "\n".join(datas) + "\n")
        z.writestr("trips.txt", "route_id,service_id,trip_id\n" + "".join(f"R2,{s},{t}\n" for s, t in viagens))
        z.writestr("stop_times.txt", "trip_id,arrival_time,departure_time,stop_id,stop_sequence\n"
                   + "".join(f"{t},08:00:00,08:00:00,A,1\n{t},08:10:00,08:10:00,B,2\n" for _, t in viagens))
    return b.getvalue()

def ativos(conn, dia):
    col = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"][dia.weekday()]
    return sorted(r[0] for r in conn.execute(f"""SELECT trip_id FROM trips WHERE feed_id = 't' AND service_id IN (
        SELECT service_id FROM calendar WHERE feed_id = 't' AND start_date <= :d AND end_date >= :d AND {col} = 1
        UNION SELECT service_id FROM calendar_dates WHERE feed_id = 't' AND date = :d AND exception_type = 1
        EXCEPT SELECT service_id FROM calendar_dates WHERE feed_id = 't' AND date = :d AND exception_type = 2)""", {"d": ymd(dia)}))

def construir(**kw):
    c = sqlite3.connect(":memory:")
    c.executescript(cd.SCHEMA_TABLES)
    cd.ingest_gtfs(c, "t", gtfs(**kw), datetime.datetime(2026, 11, 30, 6, 0))  # segunda
    return c

TER_FERIADO, QUA, TER_FERIADO_8, DOM = D(2026, 12, 1), D(2026, 12, 2), D(2026, 12, 8), D(2026, 12, 6)
conn = construir()
ok("[feriado] 1 de dezembro (terça) faz o horário de domingo", ativos(conn, TER_FERIADO) == ["t:TD1"], str(ativos(conn, TER_FERIADO)))
ok("[feriado] 8 de dezembro (terça) também", ativos(conn, TER_FERIADO_8) == ["t:TD1"], str(ativos(conn, TER_FERIADO_8)))
ok("[normal] quarta 2 continua com os dias úteis", ativos(conn, QUA) == ["t:TU1", "t:TU2", "t:TU3"], str(ativos(conn, QUA)))
ok("[normal] domingo 6 continua igual", ativos(conn, DOM) == ["t:TD1"], str(ativos(conn, DOM)))

conn = construir(marcar_feriado=True)
ok("[marcado] o operador marcou o feriado (horário de sábado): fica o dele", ativos(conn, TER_FERIADO) == ["t:TS1", "t:TS2"], str(ativos(conn, TER_FERIADO)))
ok("[marcado] o outro feriado (8/12), que ele não marcou, faz domingo", ativos(conn, TER_FERIADO_8) == ["t:TD1"], str(ativos(conn, TER_FERIADO_8)))

conn = construir(com_domingo=False)
ok("[sem domingo] operador sem viagens ao domingo: não se inventa um feriado sem autocarros", ativos(conn, TER_FERIADO) == ["t:TU1", "t:TU2", "t:TU3"], str(ativos(conn, TER_FERIADO)))
conn = construir(so_acrescenta=True)
ok("[só acrescenta] feriado marcado só com o serviço de feriados (Carris): o de dia útil sai", ativos(conn, TER_FERIADO) == ["t:TF1"], str(ativos(conn, TER_FERIADO)))
ok("[só acrescenta] a quarta seguinte continua com os dias úteis", ativos(conn, QUA) == ["t:TU1", "t:TU2", "t:TU3"], str(ativos(conn, QUA)))
sys.exit(1 if falhas else 0)
