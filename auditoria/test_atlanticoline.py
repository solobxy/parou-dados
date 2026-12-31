"""Atlânticoline (atlanticoline.py): leitura da tabela pública, troços do mesmo barco juntos numa viagem, linhas certas e GTFS válido."""
import csv
import datetime as dt
import io
import os
import sys
import zipfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import atlanticoline as A  # noqa: E402

ok = total = 0


def certo(nome, valor):
    global ok, total
    total += 1
    ok += bool(valor)
    print("OK  " if valor else "FALHOU", nome)


def linha(de, para, dia, sai, chega, estado="departure-open"):
    return (f'<tr class="cw-timetable-departures portfrom-P_{de} portto-P_{para} {estado}" data-timetable-departure="{dia}T{sai}:00">'
            f'<td class="cw-timetable-arrival"> <span class="x"> {chega}</span></td></tr>')


pagina = "<div class='cw-timetable-journey-wrapper'>" + linha("HOR", "MAD", "2027-01-04", "09:00", "09:25") + linha("HOR", "VEL", "2027-01-04", "09:00", "11:15") + \
    linha("HOR", "MAD", "2027-01-04", "12:00", "12:25", "departure-cancel") + "</div>"
r = A.ler_pagina(pagina)
certo("lê porto, dia e horas", ("HOR", "MAD", "2027-01-04", 540, 565) in r and ("HOR", "VEL", "2027-01-04", 540, 675) in r)
certo("a viagem cancelada fica de fora", len(r) == 2)
try:
    A.ler_pagina("<html>manutenção</html>")
    certo("página diferente dá erro", False)
except ValueError:
    certo("página diferente dá erro", True)

v = A.viagens_do_dia([("HOR", "MAD", 540, 565), ("MAD", "VEL", 575, 675), ("HOR", "VEL", 540, 675)])
certo("Horta – Madalena – Velas é um só barco", v == [[("HOR", 540, 540), ("MAD", 565, 575), ("VEL", 675, 675)]])
v = A.viagens_do_dia([("HOR", "MAD", 540, 565), ("MAD", "HOR", 570, 595)])
certo("ida e volta são duas viagens", len(v) == 2)
certo("linha pelos portos", [A.linha_de(p)[1] for p in (["HOR", "MAD"], ["HOR", "MAD", "VEL"], ["SCF", "VNC"], ["CPD", "VEL"], ["VEL", "ADH"], ["PRG", "PRV"])] ==
      ["Azul", "Verde", "Rosa", "Laranja", "Lilás", "Branca"])

d1, d2 = dt.date(2027, 1, 4), dt.date(2027, 1, 5)
corpo, rel = A.construir_gtfs({d1: [("HOR", "MAD", 540, 565), ("SCF", "VNC", 600, 640)], d2: [("HOR", "MAD", 540, 565)]})
z = zipfile.ZipFile(io.BytesIO(corpo))
tab = {n: list(csv.DictReader(io.StringIO(z.read(n).decode()))) for n in z.namelist()}
certo("a mesma viagem em dois dias é uma só", rel["viagens"] == 2 and len({t["trip_id"] for t in tab["trips.txt"]}) == 2)
certo("duas linhas de barco (tipo 4)", {r["route_type"] for r in tab["routes.txt"]} == {"4"} and rel["linhas"] == 2)
certo("datas certas", sorted(c["date"] for c in tab["calendar_dates.txt"]) == ["20270104", "20270104", "20270105"])
certo("hora dos Açores", tab["agency.txt"][0]["agency_timezone"] == "Atlantic/Azores")
certo("todos os portos ficam nos Açores", all(36.5 < x[1] < 40 and -31.6 < x[2] < -24.5 for x in A.PORTOS.values()))
print(f"{ok}/{total} testes OK")
sys.exit(ok != total)
