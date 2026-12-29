#!/usr/bin/env python3
"""A conferência das horas tem de comparar com o ficheiro principal do operador, não com a última reserva.
Uso: python auditoria/test_conferir_fonte.py   (a partir da raiz do repositório; falha com exit 1)"""
import datetime, io, os, sys, zipfile
sys.path.insert(0, os.getcwd()); sys.path.insert(0, os.path.join(os.getcwd(), "auditoria"))
import construir_dados as cd
import conferir_horarios as ch


def gtfs(stop):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("stops.txt", f"stop_id,stop_name,stop_lat,stop_lon\n{stop},A,40.2,-8.4\n")
        z.writestr("trips.txt", "route_id,service_id,trip_id\n1,U,t1\n")
        z.writestr("calendar.txt", "service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,start_date,end_date\nU,1,1,1,1,1,1,1,20260101,20271231\n")
        z.writestr("routes.txt", "route_id,route_short_name,route_type\n1,1,3\n")
        z.writestr("stop_times.txt", "trip_id,arrival_time,departure_time,stop_id,stop_sequence\n")
    return b.getvalue()


ficheiros = {"https://oficial.test/g.zip": gtfs("oficial"), "https://reserva.test/g.zip": gtfs("reserva")}
def falso_get(url, *a, **k):
    if url in ficheiros:
        return 200, ficheiros[url], {}
    raise OSError("sem rede no teste")

cd.http_get_full = falso_get
cd.load_catalog = lambda *a, **k: []
cd.discovered_feeds = lambda *a, **k: []
cd.SEED_FEEDS = [{"id": "x", "operator_name": "X", "mode": "Autocarro", "url": "https://oficial.test/g.zip", "mirror": "https://reserva.test/g.zip"}]
capt, _ = ch.ficheiros_das_operadoras(datetime.datetime(2026, 12, 29, 12, tzinfo=datetime.timezone.utc))
ok = capt.get("x") == ficheiros["https://oficial.test/g.zip"]
print("OK      compara com o ficheiro oficial" if ok else "FALHOU  ficou com a reserva")
ok2 = ch.nome_simples('AV. ALIADOS*') == ch.nome_simples('AV.ALIADOS') and ch.nome_simples('Trindade') != ch.nome_simples('Bolhão')
print(('OK      ' if ok2 else 'FALHOU  ') + 'o mesmo sítio escrito de outra maneira')
sys.exit(0 if ok and ok2 else 1)
