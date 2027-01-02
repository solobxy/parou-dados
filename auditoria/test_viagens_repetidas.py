#!/usr/bin/env python3
"""O mesmo horário a entrar de duas fontes (2/1/2027: a UT3 da UNIR, 775 viagens por dia a dobrar) dá aviso na construção e no email;
dois ou três autocarros iguais, que os operadores põem mesmo no ficheiro, não.
Uso: python3 auditoria/test_viagens_repetidas.py   (a partir da raiz do repositório)"""
import datetime, os, sqlite3, sys
sys.path.insert(0, os.getcwd())
import avisos, construir_dados as cd

falhas = 0
def ok(nome, cond, extra=""):
    global falhas
    falhas += not cond
    print(("OK     " if cond else "FALHOU "), nome, extra if not cond else "")

c = sqlite3.connect(":memory:")
c.executescript(cd.SCHEMA_TABLES)
def viagem(feed, tid, linha, sai, servico="S"):
    c.execute("INSERT INTO trips (trip_id, feed_id, route_id, service_id) VALUES (?,?,?,?)", (tid, feed, linha, f"{feed}:{servico}"))
    c.executemany("INSERT INTO stop_times (feed_id, trip_id, stop_id, arrival_secs, departure_secs, stop_sequence) VALUES (?,?,?,?,?,?)",
                  [(feed, tid, "A", sai, sai, 1), (feed, tid, "B", sai + 600, sai + 600, 2)])
for feed in ("dobro", "normal", "outro_dia"):
    c.execute("INSERT INTO calendar VALUES (?,?,1,1,1,1,1,0,0,'20270101','20270131')", (feed, f"{feed}:S"))
c.execute("INSERT INTO calendar VALUES ('outro_dia','outro_dia:FDS',0,0,0,0,0,1,1,'20270101','20270131')")
for i in range(100):
    viagem("dobro", f"a{i}", "L1", 20000 + i * 300)
    viagem("normal", f"n{i}", "L1", 20000 + i * 300)
    viagem("outro_dia", f"o{i}", "L1", 20000 + i * 300)
    viagem("outro_dia", f"f{i}", "L1", 20000 + i * 300, "FDS")
for i in range(30):
    viagem("dobro", f"b{i}", "L1", 20000 + i * 300)
for i in range(3):
    viagem("normal", f"m{i}", "L1", 20000 + i * 300)
seg = datetime.date(2027, 1, 4)
r = cd.viagens_repetidas(c, seg)
ok("só o operador com o horário a dobrar", r == {"dobro": [30, 130]}, str(r))
ok("o mesmo horário ao sábado e à semana não conta", "outro_dia" not in r)
saude = cd.verificar_saude(c, datetime.datetime(2027, 1, 2, 6))
ok("fica na verificação da construção", saude.get("repetidas") == {"dobro": [30, 130]}, str(saude.get("repetidas")))
p, _ = avisos.analisar({"feeds": [], "viagens_repetidas": saude["repetidas"]}, datetime.date(2027, 1, 2))
ok("segue no email", [x[:2] for x in p] == [("repetidas", "dobro")] and "Horários que entraram duas vezes" in avisos.corpo({}, p, [], datetime.date(2027, 1, 2)), str(p))
print("TUDO OK" if not falhas else f"{falhas} FALHAS")
sys.exit(1 if falhas else 0)
