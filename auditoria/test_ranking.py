#!/usr/bin/env python3
"""Lista das piores linhas: ordem certa, amostra mínima, fim de semana de fora, concelhos sem a STCP."""
import importlib.util, os, sqlite3
A = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'inteligencia')
def mod(n):
    s = importlib.util.spec_from_file_location(n, os.path.join(A, n + '.py')); m = importlib.util.module_from_spec(s)
    import sys; sys.argv = ['x']; s.loader.exec_module(m); return m
calc, rk = mod('calcular'), mod('ranking')
c = sqlite3.connect(':memory:'); c.executescript(calc.ESQUEMA)
from datetime import date, timedelta
for i in range(28):
    d = (date(2026, 12, 20) - timedelta(days=i)); dia = d.isoformat(); fds = not rk.dia_util(dia)   # 1 e 8 de dezembro são feriados
    c.execute('INSERT INTO calculos VALUES (?,?,?,?)', (dia, '', 1, 'v4'))
    for l, a, n in (('boa', 80, 100), ('media', 60, 100), ('ma', 20, 100), ('pouca', 1, 5), ('*', 53, 305)):
        c.execute('INSERT INTO pontualidade VALUES (?,?,?,?,?,?,?,?,?,?,?,?)', (dia, 'unir', l, -1, n, 1, 1, 1, 5, 0 if fds else a, 95 - a, 50 - a / 2))
    c.execute('INSERT INTO fantasmas VALUES (?,?,?,?,?,?)', (dia, 'unir', 'ma', 10, 10 if fds else 5, 0 if fds else 5))   # ao fim de semana aparecem todas: não podem contar
    c.execute('INSERT INTO pontualidade_paragem VALUES (?,?,?,?,?,?,?,?,?)', (dia, 'unir', 'gdm:1', 500, 1, 1, 5, 40, 55))
    c.execute('INSERT INTO pontualidade_paragem VALUES (?,?,?,?,?,?,?,?,?)', (dia, 'stcp', 'BCM1', 500, 1, 1, 5, 40, 55))
import gzip, json
ids = json.loads(gzip.open(os.path.join(A, 'concelhos-paragens.json.gz')).read())['unir']['Gondomar']
c.execute("UPDATE pontualidade_paragem SET paragem = ? WHERE operador = 'unir'", (ids[0],))
r = rk.calcular(c)
assert [x['linha'] for x in r['linhas']] == ['ma', 'media', 'boa'], r['linhas']
assert r['linhas'][0]['a_horas_pct'] == 20 and r['linhas'][0]['falha'] == 85 or r['linhas'][0]['falha'] > r['linhas'][1]['falha']
assert r['linhas'][0]['sem_rasto_pct'] == 50 and r['dias_uteis'] == 18
assert [rk.dia_util(d) for d in ('2026-04-03', '2026-06-04', '2026-12-08', '2026-12-09', '2027-03-26')] == [False, False, False, True, False]
assert [(x['concelho'], x['operador']) for x in r['concelhos']] == [('Gondomar', 'unir')], r['concelhos']
assert rk.lugares([1, 1, 2]) == {1: 0.25, 2: 1.0}
print('OK ranking')
c.execute("INSERT INTO pontualidade VALUES ('2026-12-18','unir','8003',18,150,1,1,12,5,30,65,40)")
c.execute("INSERT INTO pontualidade VALUES ('2026-12-17','unir','8003',17,150,1,1,16,5,40,55,40)")
c.execute("INSERT INTO pontualidade VALUES ('2026-12-19','unir','8003',18,150,1,1,2,5,90,5,0)")
f = rk.fiabilidade(c)['linhas']
assert f == {'unir|8003|ut': [300, 35.0, 60.0, 14.0]}, f
print('OK fiabilidade')
