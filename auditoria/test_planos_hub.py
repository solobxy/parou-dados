"""Planos com datas do hub nacional (planos_hub.py): na passagem de ano, cada dia usa só o plano que vale nesse dia."""
import csv
import datetime as dt
import io
import os
import sys
import zipfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import planos_hub as P  # noqa: E402

ok = total = 0


def certo(nome, valor):
    global ok, total
    total += 1
    ok += bool(valor)
    print("OK  " if valor else "FALHOU", nome)


def plano(i, de, ate, criado=0, codigo="8", nome="TCB"):
    return {"_id": i, "agency_code": codigo, "agency_name": nome, "active_from": de, "active_until": ate, "created_at": criado, "operation_gtfs_original_url": "x"}


def gtfs(linhas, viagens, feriados=()):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("agency.txt", "agency_id,agency_name\n8,TCB\n")
        z.writestr("stops.txt", "stop_id,stop_name,stop_lat,stop_lon\nA,Aqui,38.6,-9.0\nB,Ali,38.7,-9.0\nC,Sem uso,38.8,-9.0\n")
        z.writestr("routes.txt", "route_id,route_short_name,route_long_name,route_type,route_color,route_text_color\n" + "".join(f"{r},{n},Linha {n},3,,\n" for r, n in linhas))
        z.writestr("trips.txt", "route_id,service_id,trip_id\n" + "".join(f"{r},U,{t}\n" for r, t in viagens))
        z.writestr("stop_times.txt", "trip_id,arrival_time,departure_time,stop_id,stop_sequence\n" + "".join(f"{t},08:00:00,08:00:00,A,1\n{t},08:10:00,08:10:00,B,2\n" for _, t in viagens))
        z.writestr("calendar.txt", "service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,start_date,end_date\nU,1,1,1,1,1,0,0,20260101,20271231\n")
        z.writestr("calendar_dates.txt", "service_id,date,exception_type\n" + "".join(f"U,{d},2\n" for d in feriados))
    return b.getvalue()


D = dt.date
lista = [plano("dez", 20261125, 20261231), plano("ano", 20270101, 20271231), plano("outro", 20260101, 20271231, codigo="99", nome="Outra")]
r = P.escolher(lista, "8", "TCB", D(2026, 12, 30), D(2027, 1, 5))
certo("dezembro até 31 e o de 2027 a partir de dia 1", [(p["_id"], a, b) for p, a, b in r] == [("dez", D(2026, 12, 30), D(2026, 12, 31)), ("ano", D(2027, 1, 1), D(2027, 1, 5))])
r = P.escolher([plano("base", 20260101, 20271231), plano("jan", 20270104, 20270110)], "8", "TCB", D(2027, 1, 2), D(2027, 1, 12))
certo("um plano mais recente manda nos seus dias e depois volta o de base", [(p["_id"], a.day, b.day) for p, a, b in r] == [("base", 2, 3), ("jan", 4, 10), ("base", 11, 12)])
r = P.escolher([plano("v1", 20270101, 20271231, 1), plano("v2", 20270101, 20271231, 2)], "8", "TCB", D(2027, 1, 2), D(2027, 1, 3))
certo("com as mesmas datas vale o publicado por último", [p["_id"] for p, *_ in r] == ["v2"])
certo("sem plano para o fim, os dias ficam por cobrir", P.escolher([plano("dez", 20261125, 20261231)], "8", "TCB", D(2026, 12, 31), D(2027, 1, 3))[-1][2] == D(2026, 12, 31))

corpo = P.juntar([(gtfs([("r1", "1")], [("r1", "t1")]), D(2026, 12, 30), D(2026, 12, 31)), (gtfs([("r1", "1"), ("r2", "2")], [("r1", "t1"), ("r2", "t2")], ["20270101"]), D(2027, 1, 1), D(2027, 1, 5))])
z = zipfile.ZipFile(io.BytesIO(corpo))
tab = {n: list(csv.DictReader(io.StringIO(z.read(n).decode()))) for n in z.namelist()}
datas = {}
serv = {t["trip_id"]: t["service_id"] for t in tab["trips.txt"]}
for t, s in serv.items():
    datas[t] = sorted(c["date"] for c in tab["calendar_dates.txt"] if c["service_id"] == s)
certo("a viagem antiga não passa de 31/12", datas["p1.t1"] == ["20261230", "20261231"])
certo("a nova começa em janeiro e respeita o feriado", datas["p2.t1"] == ["20270104", "20270105"])
certo("linhas e paragens repetidas ficam uma só vez", len(tab["routes.txt"]) == 2 and [s["stop_id"] for s in tab["stops.txt"]] == ["A", "B"])
certo("todas as horas têm viagem", {h["trip_id"] for h in tab["stop_times.txt"]} == set(serv))
z = zipfile.ZipFile(io.BytesIO(P.renomear_linhas(gtfs([("r1", "12"), ("r1b", "12"), ("r2", "TUA A")], [("r1", "a"), ("r1b", "b"), ("r2", "c")]), "meio_", "00857A")))
rotas = list(csv.DictReader(io.StringIO(z.read("routes.txt").decode())))
certo("ids estáveis pelo número da linha", [r["route_id"] for r in rotas] == ["meio_12", "meio_TUA_A"] and rotas[0]["route_color"] == "00857A")
certo("operador novo no hub dá aviso", P.por_juntar(lista, D(2026, 12, 31)) == [("8", "TCB"), ("99", "Outra")])
certo("operador que já acabou não dá aviso", P.por_juntar([plano("v", 20250101, 20251231)], D(2026, 12, 31)) == [])
print(f"{ok}/{total} testes OK")
sys.exit(ok != total)
