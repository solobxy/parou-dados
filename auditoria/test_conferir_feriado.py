#!/usr/bin/env python3
"""Conferência das horas num feriado (alarmes falsos de 1/1/2027) e linhas acabadas da Carris Metropolitana."""
import datetime
import io
import os
import sys
import zipfile
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.argv = [sys.argv[0], "/tmp/conferir-feriado"]
import conferir_horarios as ch  # noqa: E402
import construir_dados as cd  # noqa: E402

falhas = 0


def ver(nome, obtido, esperado):
    global falhas
    bem = obtido == esperado
    falhas += not bem
    print("OK     " if bem else "FALHOU ", nome, obtido if bem else f"{obtido} (esperado {esperado})")


def gtfs(calendar, datas, fuso="Europe/Lisbon"):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("agency.txt", f"agency_id,agency_name,agency_url,agency_timezone\n1,X,https://x.pt,{fuso}\n")
        z.writestr("routes.txt", "route_id,agency_id,route_short_name,route_long_name,route_type\nr,1,10,A - B,3\n")
        z.writestr("stops.txt", "stop_id,stop_name,stop_lat,stop_lon\na,A,41,-8\nb,B,41.1,-8\n")
        z.writestr("trips.txt", "route_id,service_id,trip_id,trip_headsign\nr,UTIL,tu,B\nr,DOM,td,B\n")
        z.writestr("stop_times.txt", "trip_id,arrival_time,departure_time,stop_id,stop_sequence\ntu,12:00:00,12:00:00,a,1\ntu,12:30:00,12:30:00,b,2\ntd,13:00:00,13:00:00,a,1\ntd,13:30:00,13:30:00,b,2\n")
        if calendar:
            z.writestr("calendar.txt", "service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,start_date,end_date\n" + calendar)
        if datas:
            z.writestr("calendar_dates.txt", "service_id,date,exception_type\n" + datas)
    return buf.getvalue()


agora = datetime.datetime(2027, 1, 1, 11, 30, tzinfo=ZoneInfo("Europe/Lisbon"))
horas = lambda body: ch.esperado_do_gtfs(body, agora)[0].get("a", {}).get("deve", [])
SEMANA = "UTIL,1,1,1,1,1,0,0,20261201,20270131\nDOM,0,0,0,0,0,0,1,20261201,20270131\n"
DATAS = "UTIL,20261231,1\nDOM,20270103,1\nUTIL,20270104,1\n"
ver("só com datas: feriado sem nada é sem serviço (AzoresBus, Mobiave, TAC)", horas(gtfs("", DATAS)), [])
ver("só com datas: com serviço nesse dia, vale esse", horas(gtfs("", DATAS + "DOM,20270101,1\n")), ["13:00"])
ver("com calendário semanal: feriado faz de domingo", horas(gtfs(SEMANA, "")), ["13:00"])
ver("calendário a zeros e datas: sem serviço", horas(gtfs("UTIL,0,0,0,0,0,0,0,20261201,20270131\n", DATAS)), [])
ver("ficheiro na hora de Espanha passa para a de Portugal (AUTNA)", horas(gtfs(SEMANA, "", "Europe/Madrid")), ["12:00"])
ver("linhas acabadas da CM: cada uma diz a que a substitui", sorted(cd.CM_LINHAS_ACABADAS), ["4416", "4418", "4425", "4440", "4453"])
sys.exit(1 if falhas else 0)
