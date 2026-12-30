#!/usr/bin/env python3
"""Transdev (transdev_pdf.py), registo do IMT (stepp_horarios.ler_frequencia), folhetos (circuitos.py) e avisos com datas (avisos_gtfs.py).
Uso: python auditoria/test_transdev.py   (a partir da raiz do repositório; falha com exit 1)"""
import csv
import datetime
import gzip
import io
import json
import os
import sys
import zipfile

RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, RAIZ)
import avisos_gtfs  # noqa: E402
import circuitos as C  # noqa: E402
import stepp  # noqa: E402
import stepp_horarios as H  # noqa: E402
import transdev_pdf as T  # noqa: E402
import tuba_barcelos as F  # noqa: E402

falhas = 0


def ok(nome, cond, extra=""):
    global falhas
    falhas += 0 if cond else 1
    print(("OK     " if cond else "FALHOU "), nome, extra if not cond else "")


D = datetime.date
hm = lambda t: f"{t // 60:02d}:{t % 60:02d}"
PAL = json.load(gzip.open(os.path.join(RAIZ, "auditoria", "fixtures", "transdev", "palavras.json.gz"), "rt"))
T.palavras = lambda pdf: [tuple(p) for p in PAL[pdf]]
P = {k: T.ler_pdf(k) for k in PAL}


def partidas(k, dia, origem):
    return sorted(hm(v["paragens"][0][1]) for v in P[k]["viagens"] if v["paragens"][0][0] == origem and T.anda(v, dia, F.dia_de_aulas, F.feriado))


x = P["beira-baixa__88"]["viagens"]
ok("1122: sete viagens lidas, com as duas tabelas lado a lado", len(x) == 7 and max(len(v["paragens"]) for v in x) >= 28, [len(v["paragens"]) for v in x])
ok("1122: quinta de aulas (5E) não é igual a sexta (246E)", partidas("beira-baixa__88", D(2027, 1, 7), "PROENÇA-A-NOVA") == ["12:30", "17:00"] and partidas("beira-baixa__88", D(2027, 1, 8), "PROENÇA-A-NOVA") == ["17:00"],
   (partidas("beira-baixa__88", D(2027, 1, 7), "PROENÇA-A-NOVA"), partidas("beira-baixa__88", D(2027, 1, 8), "PROENÇA-A-NOVA")))
ok("4021: dia de mercado em Trancoso é a sexta-feira do título", partidas("beiras-serra-estrela__181", D(2027, 1, 8), "MARIALVA") == ["07:10"] and not partidas("beiras-serra-estrela__181", D(2027, 1, 7), "MARIALVA"))
ok("2902: a hora trocada no PDF (18:24 entre 18:40 e 18:45) sai e a viagem fica", any(dict(v["paragens"]).get("LUMIARES - AV. DR. EGAS MONIZ") == 18 * 60 + 45 and "GOGIM - CAMPO DO EIRÓ" not in dict(v["paragens"]) for v in P["douro__96"]["viagens"]))
ok("3911: dias de feira em Tabuaço ficam de fora (o PDF não diz as datas)", sum("feira" in a.lower() for a in P["douro__121"]["avisos"]) == 2, P["douro__121"]["avisos"])
ok("1003: ida e volta", {v["sentido"] for v in P["beiras-serra-estrela__138"]["viagens"]} == {0, 1})
ok("códigos das colunas", T.ler_codigo("3A6FE", {})["dias"] == {1, 2, 3, 4} and T.ler_codigo("XJA", {})["sem_meses"] == {7, 8} and T.ler_codigo("FT", {"FT": "Dia de Feira em Tabuaço"}) is None)

f = H.ler_frequencia
ok("registo: «PE - segunda a sexta-feira, exceto quartas-feiras e feriados»", f("PE - segunda a sexta-feira, exceto quartas-feiras e feriados") == {"dias": {0, 1, 3, 4}, "feriados": False, "epoca": "aulas", "sem": set()})
ok("registo: «Periodos Escolares exp. Sabados, Domingos e Feriados»", f("Periodos Escolares exp. Sabados, Domingos e Feriados")["dias"] == {0, 1, 2, 3, 4})
ok("registo: épocas do ano", f("Diariamente de 01/07 a 15/09")["janela"] == ((7, 1), (9, 15)) and f("Dias úteis período não escolar, excepto feriados")["epoca"] == "ferias")
ok("registo: tudo o que a Rodoviária do Oeste usa é percebido", not [h[3] for h in H.ler(34)["horarios"] if f(h[3]) is None])

ds = [D(2026, 12, 30) + datetime.timedelta(n) for n in range(6)]
m = stepp.Montador("t", [("a", "b")], "u")
C.juntar(m, "rodoviaria_oeste", ds, F.feriado, "a", log=lambda *_: None)
inv = {s: d for d, s in m.serv.items()}
n = lambda linha, d: sum(1 for t in m.trips if t["route_id"] == f"t_{linha}" and d in inv[t["service_id"]])
ok("Rápida Verde: 88 num dia útil, 40 a 31/12 (aviso) e nenhuma a 1/1", (n("Rápida_Verde", D(2027, 1, 4)), n("Rápida_Verde", D(2026, 12, 31)), n("Rápida_Verde", D(2027, 1, 1))) == (88, 40, 0),
   (n("Rápida_Verde", D(2027, 1, 4)), n("Rápida_Verde", D(2026, 12, 31)), n("Rápida_Verde", D(2027, 1, 1))))
ok("Rápida Azul: 58 num dia útil, 20 a 31/12", (n("Rápida_Azul", D(2027, 1, 4)), n("Rápida_Azul", D(2026, 12, 31))) == (58, 20))
ok("folhetos: as horas nunca descem", all(a[1] <= b[1] for li in C.ler()["rodoviaria_oeste"]["linhas"] for v in C.viagens(li) for a, b in zip([p for p in v if p[1] is not None], [p for p in v if p[1] is not None][1:])))

z = io.BytesIO()
with zipfile.ZipFile(z, "w") as s:
    s.writestr("trips.txt", "route_id,service_id,trip_id\nr,S,cedo\nr,S,tarde\n")
    s.writestr("stop_times.txt", "trip_id,arrival_time,departure_time,stop_id,stop_sequence\ncedo,18:00:00,18:00:00,a,1\ncedo,18:30:00,18:30:00,b,2\ntarde,18:50:00,18:50:00,a,1\ntarde,19:20:00,19:20:00,b,2\n")
    s.writestr("calendar_dates.txt", "service_id,date,exception_type\nS,20261230,1\nS,20261231,1\n")
r = zipfile.ZipFile(io.BytesIO(avisos_gtfs.aplicar(z.getvalue(), "x", [{"datas": ["2026-12-31"], "depois": "19:00"}], log=lambda *_: None)))
t = {x["trip_id"]: x["service_id"] for x in csv.DictReader(io.StringIO(r.read("trips.txt").decode()))}
cd = {(x["service_id"], x["date"]) for x in csv.DictReader(io.StringIO(r.read("calendar_dates.txt").decode()))}
ok("«acabam às 19h»: só a viagem tardia perde o dia do aviso", (t["cedo"], "20261231") in cd and (t["tarde"], "20261231") not in cd and (t["tarde"], "20261230") in cd)
print("\nTudo OK" if not falhas else f"\n{falhas} FALHA(S)")
sys.exit(1 if falhas else 0)
