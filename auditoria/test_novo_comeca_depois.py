#!/usr/bin/env python3
"""Ficheiro novo que só começa daqui a uns dias (Barreiro, 29/12/2026: o de 2027 substituiu o de 2026 e os dias 30 e 31 ficavam a zero).
Até o novo começar valem as viagens da base anterior; depois só as novas; e correr no dia seguinte não duplica nada.
Uso: python auditoria/test_novo_comeca_depois.py   (a partir da raiz do repositório; falha com exit 1)"""
import datetime as dt, os, sqlite3, sys, tempfile
sys.path.insert(0, os.getcwd())
import construir_dados as cd

falhas = 0
def ok(nome, cond, extra=""):
    global falhas
    if not cond: falhas += 1
    print(("OK     " if cond else "FALHOU "), nome, extra)

D = dt.date
def base(caminho, inicio, fim, partidas, feed="tcb"):
    c = sqlite3.connect(caminho); c.executescript(cd.SCHEMA_TABLES)
    c.execute("INSERT INTO routes (route_id, feed_id, route_short_name) VALUES (?, ?, '1')", (f"{feed}:1", feed))
    for p in ("a", "b"):
        c.execute("INSERT INTO stops (stop_id, feed_id, stop_name, stop_lat, stop_lon) VALUES (?, ?, ?, 38.6, -9.0)", (f"{feed}:{p}", feed, p))
    c.execute("INSERT INTO calendar VALUES (?, 'DU', 1,1,1,1,1,1,1, ?, ?)", (feed, inicio, fim))
    for i, h in enumerate(partidas):
        c.execute("INSERT INTO trips (trip_id, feed_id, route_id, service_id) VALUES (?, ?, ?, 'DU')", (f"{feed}:{i}", feed, f"{feed}:1"))
        for n, p in enumerate(("a", "b")):
            c.execute("INSERT INTO stop_times (feed_id, trip_id, stop_id, arrival_secs, departure_secs, stop_sequence) VALUES (?, ?, ?, ?, ?, ?)",
                      (feed, f"{feed}:{i}", f"{feed}:{p}", h * 3600 + n * 600, h * 3600 + n * 600, n + 1))
    c.commit(); return c

pasta = tempfile.mkdtemp()
antiga, nova = os.path.join(pasta, "antiga.db"), os.path.join(pasta, "nova.db")
base(antiga, "20261201", "20261231", [7, 8, 9]).close()
c = base(nova, "20270101", "20271231", [10, 11])
n = lambda con, d: cd.viagens_ativas(con, d).get("tcb", 0)
ok("sem a correção o dia 30 ficava vazio", n(c, D(2026, 12, 30)) == 0)
r = cd.manter_ate_o_novo_comecar(c, dt.datetime(2026, 12, 30, 6), antiga)
ok("30 e 31/12 com as 3 viagens antigas", (n(c, D(2026, 12, 30)), n(c, D(2026, 12, 31))) == (3, 3), str(r))
ok("a partir de 1/1 só as 2 novas", (n(c, D(2027, 1, 1)), n(c, D(2027, 1, 5))) == (2, 2))
ok("a viagem antiga e a nova com o mesmo código não se misturam",
   c.execute("SELECT departure_secs FROM stop_times WHERE trip_id = 'tcb:0' AND stop_sequence = 1").fetchall() == [(10 * 3600,)]
   and c.execute("SELECT departure_secs FROM stop_times WHERE trip_id = 'tcb:ant~0' AND stop_sequence = 1").fetchall() == [(7 * 3600,)])
c.close()

# no dia seguinte a base anterior já é a misturada: o resultado é o mesmo, sem nomes repetidos
amanha = os.path.join(pasta, "amanha.db")
c2 = base(amanha, "20270101", "20271231", [10, 11])
cd.manter_ate_o_novo_comecar(c2, dt.datetime(2026, 12, 31, 6), nova)
ok("dia seguinte: 31/12 continua com 3 e 1/1 com 2", (n(c2, D(2026, 12, 31)), n(c2, D(2027, 1, 1))) == (3, 2))
ok("sem «ant~ant~»", not c2.execute("SELECT 1 FROM trips WHERE trip_id LIKE '%ant~ant~%'").fetchone())

# um ficheiro que já está em vigor não leva nada do antigo
vigor = base(os.path.join(pasta, "vigor.db"), "20261201", "20271231", [10])
ok("ficheiro em vigor: nada a manter", cd.manter_ate_o_novo_comecar(vigor, dt.datetime(2026, 12, 30, 6), antiga) == {} and n(vigor, D(2026, 12, 30)) == 1)

print(f"\n{'TUDO OK' if not falhas else f'{falhas} FALHAS'}")
sys.exit(1 if falhas else 0)
