#!/usr/bin/env python3
"""Gravação da Carris (Lisboa): uma passagem por paragem, atraso certo, viagens depois da meia-noite no dia anterior,
veículos parados na origem não contam como adiantados e posições velhas não contam."""
import importlib.util, json, os, sqlite3, struct, sys, tempfile
from datetime import datetime
from zoneinfo import ZoneInfo
LIS = ZoneInfo('Europe/Lisbon')
d = tempfile.mkdtemp()
base = os.path.join(d, 'gtfs.db')
c = sqlite3.connect(base)
c.executescript("CREATE TABLE trips(trip_id, route_id); CREATE TABLE routes(route_id, route_short_name); CREATE TABLE stop_times(trip_id, stop_id, stop_sequence, arrival_secs, departure_secs);")
c.execute("INSERT INTO routes VALUES ('carris:28', '28E')")
for t, ini in (('A', 10 * 3600), ('N', 25 * 3600)):
    c.execute("INSERT INTO trips VALUES (?, 'carris:28')", ('carris:' + t,))
    c.executemany("INSERT INTO stop_times VALUES (?,?,?,?,?)", [('carris:' + t, f'carris:P{i}', i, ini + 120 * (i - 1), ini + 120 * (i - 1)) for i in range(1, 5)])
c.commit(); c.close()
os.environ['PAROU_GTFS'] = base
sys.argv = ['x', d]
sp = importlib.util.spec_from_file_location('rec', os.path.join(os.path.dirname(__file__), '..', 'pontualidade', 'recolher.py'))
r = importlib.util.module_from_spec(sp); sp.loader.exec_module(r)

def vi(n):
    o = b''
    while n > 127: o += bytes([n & 127 | 128]); n >>= 7
    return o + bytes([n])
bl = lambda k, b: vi(k << 3 | 2) + vi(len(b)) + b
def feed(*vs):
    out = b''
    for veic, trip, seq, est, ts in vs:
        vp = bl(1, bl(1, trip.encode())) + vi(3 << 3) + vi(seq) + vi(4 << 3) + vi(est) + vi(5 << 3) + vi(ts) + bl(8, bl(1, veic.encode()))
        out += bl(2, bl(1, b'e') + bl(4, vp))
    return out
regs = []
r.escrever = lambda f, x: regs.append((f, x)) if f == 'carris' else None
T = lambda dia, h, m, s=0: int(datetime(2026, 12, dia, h, m, s, tzinfo=LIS).timestamp())
def passo(ts, *vs): r.carris(feed(*vs), ts)
passo(T(21, 9, 50), ('v1', 'A', 1, 1, T(21, 9, 50)))           # à espera na origem: nada
passo(T(21, 10, 1), ('v1', 'A', 1, 1, T(21, 10, 1)))
passo(T(21, 10, 2), ('v1', 'A', 2, 2, T(21, 10, 2)))           # saiu entre 10:01 e 10:02
passo(T(21, 10, 5), ('v1', 'A', 2, 1, T(21, 10, 5)))           # parado na 2.ª às 10:05 (horário 10:02)
passo(T(21, 10, 5, 30), ('v1', 'A', 2, 1, T(21, 10, 5, 30)))   # continua parado: não repete
passo(T(21, 10, 6), ('v1', 'A', 3, 2, T(21, 10, 6)))
passo(T(21, 10, 8), ('v1', 'A', 4, 2, T(21, 10, 8)))           # passou a 3.ª sem parar: 10:07 (horário 10:04)
passo(T(22, 1, 9), ('v2', 'N', 3, 1, T(22, 1, 9)), ('v3', 'A', 2, 1, T(20, 10, 2)), ('v4', 'NAOEXISTE', 2, 1, T(22, 1, 9)))
ok = [x for _, x in regs]
got = [(x['trip'], x['data'], x['seq'], x['atraso_s'], x['route'], x['stop']) for x in ok]
esperado = [('A', '20261221', 1, 90, '28E', 'P1'), ('A', '20261221', 2, 180, '28E', 'P2'), ('A', '20261221', 3, 180, '28E', 'P3'), ('N', '20261221', 3, 300, '28E', 'P3')]
assert got == esperado, got
print('OK 4 passagens certas')
