#!/usr/bin/env python3
"""Linha F do Metro do Porto até Senhor de Matosinhos (metro_f.py): o horário oficial publica o mesmo metro como F e como A."""
import os
import sqlite3
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import metro_f  # noqa: E402

falhas = 0


def ok(nome, cond, extra=""):
    global falhas
    print(("OK    " if cond else "FALHA ") + nome + (f" ({extra})" if extra and not cond else ""))
    falhas += 0 if cond else 1


FORA = ["Fânzeres", "Venda Nova", "Rio Tinto"]
COMUM = ["Estádio do Dragão", "Campanhã", "Bolhão", "Trindade", "Lapa", "Casa da Música", "Ramalde", "Viso", "Senhora da Hora"]
MAR = ["Vasco da Gama", "Matosinhos Sul", "Senhor de Matosinhos"]


def base(atraso_a=0, dias_a="1111100"):
    c = sqlite3.connect(":memory:")
    c.executescript("""CREATE TABLE stops (stop_id TEXT PRIMARY KEY, feed_id TEXT, stop_name TEXT, stop_lat REAL, stop_lon REAL);
      CREATE TABLE routes (route_id TEXT PRIMARY KEY, feed_id TEXT, route_long_name TEXT);
      CREATE TABLE trips (trip_id TEXT PRIMARY KEY, feed_id TEXT, route_id TEXT, service_id TEXT, trip_headsign TEXT, direction_id INTEGER, shape_id TEXT);
      CREATE TABLE shapes (shape_id TEXT PRIMARY KEY, feed_id TEXT, pontos TEXT);
      CREATE TABLE stop_times (id INTEGER PRIMARY KEY AUTOINCREMENT, feed_id TEXT, trip_id TEXT, stop_id TEXT, arrival_secs INTEGER,
        departure_secs INTEGER, stop_sequence INTEGER, pickup_type INTEGER DEFAULT 0, drop_off_type INTEGER DEFAULT 0);
      CREATE TABLE calendar (feed_id TEXT, service_id TEXT, monday INT, tuesday INT, wednesday INT, thursday INT, friday INT, saturday INT, sunday INT, start_date TEXT, end_date TEXT);
      CREATE TABLE calendar_dates (feed_id TEXT, service_id TEXT, date TEXT, exception_type INT);""")
    for i, n in enumerate(FORA + COMUM + MAR):
        c.execute("INSERT INTO stops VALUES (?,?,?,?,?)", (f"m:{n}", "metro_porto", n, 41.15, -8.5 - i / 100))
    c.execute("INSERT INTO routes VALUES ('metro_porto:F','metro_porto','Fânzeres – Senhora da Hora')")
    for sv, dias in (("FU", "1111100"), ("AU", dias_a)):
        c.execute("INSERT INTO calendar VALUES ('metro_porto',?,?,?,?,?,?,?,?,'20270104','20270131')", (sv, *map(int, dias)))

    def viagem(tid, rota, sv, sentido, destino, nomes, t0):
        c.execute("INSERT INTO trips VALUES (?,?,?,?,?,?,'velho')", (tid, "metro_porto", rota, sv, destino, sentido))
        for i, n in enumerate(nomes):
            c.execute("INSERT INTO stop_times (feed_id,trip_id,stop_id,arrival_secs,departure_secs,stop_sequence) VALUES ('metro_porto',?,?,?,?,?)",
                      (tid, f"m:{n}", t0 + i * 120, t0 + i * 120, i + 1))
    for k, h in enumerate((8, 9)):
        viagem(f"F0{k}", "metro_porto:F", "FU", 0, "Senhora da Hora", FORA + COMUM, h * 3600)
        viagem(f"A0{k}", "metro_porto:A", "AU", 0, "Senhor de Matosinhos", COMUM + MAR, h * 3600 + len(FORA) * 120 + atraso_a)
        viagem(f"F1{k}", "metro_porto:F", "FU", 1, "Fânzeres", (FORA + COMUM)[::-1], h * 3600 + len(MAR) * 120)
        viagem(f"A1{k}", "metro_porto:A", "AU", 1, "Estádio do Dragão", (COMUM + MAR)[::-1], h * 3600 + atraso_a)
    viagem("A09", "metro_porto:A", "AU", 0, "Senhor de Matosinhos", COMUM + MAR, 8 * 3600 + 900)
    return c


def paragens(c, tid):
    return [r[0][2:] for r in c.execute("SELECT stop_id FROM stop_times WHERE trip_id = ? ORDER BY stop_sequence", (tid,))]


c = base()
r = metro_f.juntar(c, log=lambda *_: None)
ok("as 4 viagens da F ficam juntas", r["juntas"] == 4, str(r))
ok("para o mar: de Fânzeres a Senhor de Matosinhos, sem saltos", paragens(c, "F00") == FORA + COMUM + MAR, str(paragens(c, "F00")))
ok("ao contrário: de Senhor de Matosinhos a Fânzeres", paragens(c, "F10") == (FORA + COMUM + MAR)[::-1], str(paragens(c, "F10")))
ok("destino certo", c.execute("SELECT trip_headsign FROM trips WHERE trip_id='F00'").fetchone()[0] == "Senhor de Matosinhos")
ok("o destino do regresso não muda", c.execute("SELECT trip_headsign FROM trips WHERE trip_id='F10'").fetchone()[0] == "Fânzeres")
ok("nome da linha", c.execute("SELECT route_long_name FROM routes").fetchone()[0] == "Fânzeres – Senhor de Matosinhos")
h = [x[0] for x in c.execute("SELECT departure_secs FROM stop_times WHERE trip_id='F00' ORDER BY stop_sequence")]
ok("as horas são as da A depois da Senhora da Hora e nunca andam para trás", h == sorted(h) and h[-1] == 8 * 3600 + 14 * 120, str(h))
ok("as viagens da A ficam na base", c.execute("SELECT COUNT(*) FROM trips WHERE route_id='metro_porto:A'").fetchone()[0] == 5)
r2 = metro_f.juntar(c, log=lambda *_: None)
ok("repetir não muda nada (base de reserva)", r2["juntas"] == 0 and r2["ja_juntas"] == 4 and paragens(c, "F00") == FORA + COMUM + MAR, str(r2))
c = base(atraso_a=60)
ok("1 minuto de diferença ainda é o mesmo metro", metro_f.juntar(c, log=lambda *_: None)["juntas"] == 4)
c = base(atraso_a=300)
ok("5 minutos de diferença são dois metros: nada muda", metro_f.juntar(c, log=lambda *_: None)["juntas"] == 0 and paragens(c, "F00") == FORA + COMUM)
c = base(dias_a="1111000")
ok("a A não anda à sexta: não se junta", metro_f.juntar(c, log=lambda *_: None)["juntas"] == 0)

print(f"\n{'TUDO OK' if not falhas else f'{falhas} FALHAS'}")
sys.exit(1 if falhas else 0)
