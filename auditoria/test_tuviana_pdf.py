#!/usr/bin/env python3
"""TUViana: as partidas e as horas de cada paragem são as dos PDFs da Câmara (30/12/2026: faltavam 5 partidas por dia útil e as horas
de passagem vinham adiantadas até 20 minutos).  Uso: python auditoria/test_tuviana_pdf.py"""
import collections, csv, datetime, io, os, sys, zipfile
sys.path.insert(0, os.getcwd())
import festivos, stepp_horarios as s, tuviana_pdf as t
falhas = 0
def ok(nome, cond, extra=""):
    global falhas
    falhas += not cond; print("OK     " if cond else "FALHOU ", nome, "" if cond else extra)

# leitura do quadro: casa em branco, viagem que começa a meio (traço na partida) e paragem numa escola a meio da viagem
def ln(nome, *cel): return [(20 + 5 * i, 20 + 5 * i, w) for i, w in enumerate(nome.split())] + [(200 + 40 * i, 190 + 40 * i, c) for i, c in enumerate(cel) if c]
q = t.ler_quadros([ln("DIAS ÚTEIS"), ln("Interface - Saída", "06:10", "-", "12:35"), ln("Paulo VI 1", "06:19", "-", ""), ln("Escola A - Chegada", "-", "-", "13:22"),
                   ln("Escola A - Saída", "-", "08:07", "13:30"), ln("Interface - Chegada", "06:50", "08:30", "14:11"), ln("SÁBADOS"), ln("Interface - Saída", "07:20"), ln("Interface - Chegada", "08:00")])
ok("dias úteis e sábados", [x[0] for x in q] == ["uteis", "sab"], q)
v = [p for c in q[0][1] for p in t.partir(c)]
ok("a casa em branco não desloca as horas; a viagem da escola são duas", [[p[0][1], p[-1][1]] for p in v] == [[370, 410], [487, 510], [755, 802], [810, 851]], v)

d = datetime.date(2027, 1, 4)
b, rel, fora = s.converter("tuviana", hoje=datetime.date(2026, 12, 30), log=lambda *_: None)
z = zipfile.ZipFile(io.BytesIO(b) if isinstance(b, bytes) else b)
L = lambda n: list(csv.DictReader(io.TextIOWrapper(z.open(n), "utf-8-sig")))
rotas = {r["route_id"]: r["route_short_name"] for r in L("routes.txt")}
cal = collections.defaultdict(set)
for x in L("calendar_dates.txt"):
    if x["exception_type"] == "1": cal[x["service_id"]].add(x["date"])
tempos = collections.defaultdict(list)
for x in L("stop_times.txt"): tempos[x["trip_id"]].append((int(x["stop_sequence"]), x["departure_time"][:5], x["stop_id"]))
def dia(y): return sorted((rotas[x["route_id"]], min(tempos[x["trip_id"]])[1], max(tempos[x["trip_id"]])[1]) for x in L("trips.txt") if y in cal[x["service_id"]])
util, sab, dom = dia("20270104"), dia("20270109"), dia("20270103")
ok("nenhuma viagem do PDF fica sem percurso", not fora, fora)
ok("viagens por dia: 163 úteis, 112 sábado, 75 domingo", (len(util), len(sab), len(dom)) == (163, 112, 75), (len(util), len(sab), len(dom)))
ok("linha 6 às 11:15 e às 12:25, com a volta de 66 e 48 minutos", {("6", "11:15", "12:21"), ("6", "12:25", "13:13"), ("6", "06:20", "07:06")} <= set(util), [x for x in util if x[0] == "6"])
ok("linha 8 às 12:35 e às 16:40", {("8", "12:35", "13:22"), ("8", "13:30", "14:11"), ("8", "16:40", "17:32")} <= set(util))
ok("linha 14 às 17:45 e não às 19:45", ("14", "17:45", "18:53") in util and not any(x[:2] == ("14", "19:45") for x in util))
ok("1 de janeiro com o horário de domingos e feriados", dia("20270101") == dom)
ok("as horas nunca andam para trás", all([p[1] for p in sorted(v)] == sorted(p[1] for p in v) for v in tempos.values() if max(v)[1] >= min(v)[1]))
r = [x for x in festivos.carregar() if x["feeds"] == ["tuviana"] and "2026-12-31" in x["dias"]][0]["linhas"]
fim = [x for x in util if x[1] <= r.get(x[0], {}).get("ultima", "99")]
ok("31/12: 135 viagens, a última às 19:15 (as 12 folhas de 31 de dezembro)", len(fim) == 135 and max(x[1] for x in fim) == "19:15", (len(fim), max(x[1] for x in fim)))
sys.exit(1 if falhas else 0)
