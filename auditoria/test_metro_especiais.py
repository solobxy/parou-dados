#!/usr/bin/env python3
"""Horários especiais do Metro do Porto em PDF (metro_especiais.py): a 4 de janeiro de 2027 a linha E tem 37 metros por sentido, não 67."""
import datetime
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import metro_especiais as me  # noqa: E402

falhas = 0


def ok(nome, cond, extra=""):
    global falhas
    print(("OK    " if cond else "FALHA ") + nome + (f" ({extra})" if extra and not cond else ""))
    falhas += 0 if cond else 1


D = datetime.date
ok("vários dias no título", me.dias_do_titulo("Horários (04.01 a 08.01.2027)") == [D(2027, 1, d) for d in range(4, 9)])
ok("um dia no título", me.dias_do_titulo("Horários (Sábado 02.01.2027)") == [D(2027, 1, 2)])
ok("passagem de ano", me.dias_do_titulo("Horários (31.12 a 01.01.2027)") == [D(2026, 12, 31), D(2027, 1, 1)])
ok("título sem datas", me.dias_do_titulo("Horários") == [])
PAG = ('<a href="/u/816/a.pdf" class="x">Horários (04.01 a 08.01.2027)</a><a href="/u/807/h.pdf">Horários</a>'
       '<a href="/u/809/t.pdf">Horários Transportes Alternativos [a partir de 7 de setembro de 2026]</a>')
ok("só os ficheiros com datas", [(t, u) for t, u, _ in me.ficheiros_na_pagina(PAG)] == [("Horários (04.01 a 08.01.2027)", me.SITIO + "/u/816/a.pdf")], str(me.ficheiros_na_pagina(PAG)))
h = lambda t: int(t[:2]) * 3600 + int(t[3:]) * 60  # noqa: E731
ok("depois da meia-noite", me.depois_da_meia_noite([h("23:58"), None, h("00:02")]) == [h("23:58"), None, h("00:02") + 86400])
ok("viagem que sai já depois da meia-noite", me.depois_da_meia_noite([h("00:10"), h("00:12")]) == [h("00:10") + 86400, h("00:12") + 86400])
ok("horas que andam para trás recusam-se", me.depois_da_meia_noite([h("10:10"), h("10:05")]) is None)

import sqlite3  # noqa: E402

NOMES = ["Aeroporto", "Botica", "Verdes", "Crestins", "Senhora da Hora", "Viso", "Trindade", "Dragão"]


def base():
    c = sqlite3.connect(":memory:")
    c.executescript("""CREATE TABLE stops (stop_id TEXT PRIMARY KEY, feed_id TEXT, stop_name TEXT);
      CREATE TABLE trips (trip_id TEXT PRIMARY KEY, feed_id TEXT, route_id TEXT, service_id TEXT, trip_headsign TEXT, direction_id INT, shape_id TEXT);
      CREATE TABLE stop_times (id INTEGER PRIMARY KEY AUTOINCREMENT, feed_id TEXT, trip_id TEXT, stop_id TEXT, arrival_secs INT, departure_secs INT, stop_sequence INT, pickup_type INT DEFAULT 0, drop_off_type INT DEFAULT 0);
      CREATE TABLE calendar (feed_id TEXT, service_id TEXT, monday INT, tuesday INT, wednesday INT, thursday INT, friday INT, saturday INT, sunday INT, start_date TEXT, end_date TEXT);
      CREATE TABLE calendar_dates (feed_id TEXT, service_id TEXT, date TEXT, exception_type INT);""")
    c.executemany("INSERT INTO stops VALUES (?, 'metro_porto', ?)", [(f"m:{n}", n) for n in NOMES])
    c.execute("INSERT INTO calendar VALUES ('metro_porto','EU',1,1,1,1,1,0,0,'20260907','20270131')")
    c.execute("INSERT INTO calendar VALUES ('metro_porto','DU',1,1,1,1,1,0,0,'20260907','20270131')")
    ida, volta = [0, 1, 3, 6, 8, 13, 15, 22], [0, 7, 9, 14, 16, 19, 21, 22]
    for k in range(20):
        for s, (ns, ms) in enumerate(((NOMES, ida), (NOMES[::-1], volta))):
            for r, sv in (("E", "EU"),) + ((("D", "DU"),) if k < 3 and s == 0 else ()):
                t = f"{r}{s}-{k}"
                c.execute("INSERT INTO trips VALUES (?, 'metro_porto', ?, ?, ?, ?, NULL)", (t, f"metro_porto:{r}", sv, ns[-1], s))
                nn = ns if r == "E" else ns[:5]
                c.executemany("INSERT INTO stop_times (feed_id, trip_id, stop_id, arrival_secs, departure_secs, stop_sequence) VALUES ('metro_porto',?,?,?,?,?)",
                              [(t, f"m:{n}", 25200 + k * 900 + ms[i] * 60, 25200 + k * 900 + ms[i] * 60, i + 1) for i, n in enumerate(nn)])
    return c, ida, volta


def pagina(nomes, ms, n, estraga=False):
    linhas = ["Sentido  Horários Dias Úteis E  " + "  ".join(nomes)]
    for k in range(n):
        m0 = 7 * 60 + k * 30
        cel = [f"{(m0 + m) // 60:02d}:{(m0 + m) % 60:02d}" for m in ms]
        if estraga and k == 2:
            cel.pop(3)
        linhas.append("   " + "   ".join(cel))
    return "\n".join(linhas)


def correr(paginas):
    c, _, _ = base()
    me.paginas_do_pdf = lambda _corpo: paginas
    log = []
    r = me.aplicar(c, D(2026, 12, 30), lambda u: PAG.encode() if u == me.PAGINA else b"pdf", log=log.append)
    dia = lambda d: {x[0]: x[1] for x in c.execute(  # noqa: E731
        "SELECT route_id, COUNT(*) FROM trips WHERE service_id IN (%s) GROUP BY 1" % ",".join("?" * len(me.servicos_no_dia(c, d))), tuple(me.servicos_no_dia(c, d)))}
    return c, r, log, dia


c, ida, volta = base()
bom = ["capa", pagina(NOMES, ida, 10), pagina(NOMES[::-1], volta, 10)]
c, r, log, dia = correr(bom)
ok("nesses dias a linha tem as viagens do PDF", dia(D(2027, 1, 4)).get("metro_porto:E") == 20, str(dia(D(2027, 1, 4))))
ok("as linhas que o PDF não traz ficam como estão", dia(D(2027, 1, 4)).get("metro_porto:D") == 3)
ok("nos outros dias fica o horário normal", dia(D(2027, 1, 11)).get("metro_porto:E") == 40)
t = c.execute("SELECT s.stop_name, x.departure_secs FROM stop_times x JOIN stops s USING (stop_id) WHERE trip_id LIKE '%esp20270104-E1-0' ORDER BY stop_sequence").fetchall()
ok("sentido, estações e horas certos", [x[0] for x in t] == NOMES[::-1] and t[1][1] == 7 * 3600 + 7 * 60, str(t[:3]))
for nome, pags in (("uma fila sem uma coluna", ["capa", pagina(NOMES, ida, 10, True), pagina(NOMES[::-1], volta, 10)]), ("falta um sentido", ["capa", pagina(NOMES, ida, 10)]),
                   ("viagens a menos", ["capa", pagina(NOMES, ida, 4), pagina(NOMES[::-1], volta, 4)])):
    c, r, log, dia = correr(pags)
    ok(f"{nome}: não se mexe em nada", not r and dia(D(2027, 1, 4)).get("metro_porto:E") == 40 and any("AVISO" in x for x in log), str(log))

print(f"\n{'TUDO OK' if not falhas else f'{falhas} FALHAS'}")
sys.exit(1 if falhas else 0)
