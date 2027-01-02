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

# --- páginas penduradas: só se repetem as que faltam, há um limite de tempo e nenhum barco desaparece em silêncio
import time  # noqa: E402
par, par2 = ("HOR", "MAD"), ("SCF", "VNC")
dias = [dt.date(2027, 1, 4) + dt.timedelta(days=n) for n in range(9)]
ped, vezes = [(p, d) for d in dias for p in (par, par2)], {}


def ler(p, prazo):
    vezes[p] = vezes.get(p, 0) + 1
    if p == (par, dias[1]) or (p == (par2, dias[0]) and vezes[p] < 2):
        raise TimeoutError("timed out")
    return [(p[0][0], p[0][1], p[1].isoformat(), 540, 565)]


lidas, erro = A.ler_tudo(ped, ler, pausa=0)
certo("repete só as que faltam", vezes[par2, dias[0]] == 2 and vezes[par, dias[1]] == 3 and vezes[par, dias[2]] == 1 and len(lidas) == len(ped) - 1)
sem, tapadas = A.tapar(lidas, ped)
certo("a página que faltou fica com a mesma terça da semana seguinte", not sem and tapadas == 1 and lidas[par, dias[1]] == [("HOR", "MAD", "2027-01-05", 540, 565)])
del lidas[par, dias[3]]
certo("sem dia parecido, diz que falta", A.tapar(lidas, ped)[0] == [(par, dias[3])])
t0 = time.monotonic()
lidas, erro = A.ler_tudo(ped, lambda p, prazo: time.sleep(1.5), limite_s=1, pausa=0)
certo("tem um limite de tempo", time.monotonic() - t0 < 4 and "passou de" in erro)
print(f"{ok}/{total} testes OK")
sys.exit(ok != total)
