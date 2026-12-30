#!/usr/bin/env python3
"""Linhas da Carris Metropolitana que estão no GTFS mas não na API (4606, 30/12/2026) têm de entrar na app.
Uso: python auditoria/test_linhas_cm_em_falta.py   (a partir da raiz do repositório; falha com exit 1)"""
import os, sqlite3, sys
sys.path.insert(0, os.getcwd())
import construir_dados as cd
c = sqlite3.connect(":memory:"); c.executescript(cd.SCHEMA_TABLES)
R = "INSERT INTO routes (route_id, feed_id, route_short_name, route_long_name, route_type, route_color) VALUES (?, ?, ?, ?, 3, '#C61D23')"
c.execute(R, ("cm:1001", "carris_metropolitana", "1001", "A - B"))
for rid, n in (("cmh:[X]1001_0", "1001"), ("cmh:[X]4606_0", "4606"), ("cmh:[X]4606_1", "4606"), ("cmh:[X]9999_0", "9999")):
    c.execute(R, (rid, "cmh", n, f"Linha {n}"))
for i, n in enumerate(("1001", "4606")):
    c.execute("INSERT INTO trips (trip_id, feed_id, route_id, service_id) VALUES (?, 'cmh', ?, 'U')", (f"cmh:{i}", f"cmh:{n}"))
novas = cd.linhas_cm_em_falta(c)
ok = novas == ["4606"] and c.execute("SELECT route_id, feed_id, route_long_name FROM routes WHERE route_id = 'cm:4606'").fetchall() == [("cm:4606", "carris_metropolitana", "Linha 4606")] \
    and c.execute("SELECT route_long_name FROM routes WHERE route_id = 'cm:1001'").fetchone() == ("A - B",)
print("OK      só a 4606 entra (a 1001 já existe, a 9999 não tem viagens)" if ok else f"FALHOU  {novas}")
sys.exit(0 if ok else 1)
