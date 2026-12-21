"""STCP na pontualidade (com o erro de um dia à meia-noite) e greves pelos dias em que correm (21/12/2026)."""
import json, os, sqlite3, subprocess, sys, tempfile
from datetime import datetime
from zoneinfo import ZoneInfo
AQUI = os.path.dirname(os.path.abspath(__file__))
T = tempfile.mkdtemp(prefix='intel-stcp-')
DIA = '2026-12-20'
base = datetime(2026, 12, 20, tzinfo=ZoneInfo('Europe/Lisbon')).timestamp()
os.makedirs(f'{T}/pont/bruto/{DIA}')
with open(f'{T}/pont/bruto/{DIA}/stcp.jsonl', 'w') as f:
    def g(h, trip, atraso, falta, stop='CMO', fonte='realtime'):
        f.write(json.dumps(dict(t=int(base + h * 3600), stop=stop, linha='501', trip=trip, atraso_min=atraso, faltam_min=falta, fonte=fonte)) + '\n')
    for i in range(12):
        g(10 + i / 60, f'v{i}', 9, 5); g(10 + (i + 2) / 60, f'v{i}', 2, 1)      # vale a última previsão
    g(23.9, 'noite', -1439, 2)                                                 # +1 min, com o dia errado
    g(12, 'erro', 590, 2); g(12, 'longe', 30, 20); g(12, 'horario', 0, 1, fonte='schedule'); g(1, 'ontem', 40, 1)
h = sqlite3.connect(f'{T}/historico.db')
h.execute('CREATE TABLE avisos (id TEXT, operador TEXT, tipo TEXT, titulo TEXT, dias_perturbacao TEXT, inicio TEXT, fim TEXT)')
h.executemany('INSERT INTO avisos VALUES (?,?,?,?,?,?,?)', [
    ('a', 'CP', 'greve', 'Greve na CP', '[]', '2026-12-18T00:00:00.000Z', '2026-12-31T23:59:59.999Z'),
    ('b', 'CP', 'greve', 'Condições meteorológicas adversas', '[]', '2026-12-19T00:00:00.000Z', '2026-12-20T23:59:59.999Z'),
    ('c', 'Metro de Lisboa', 'greve', 'Greve a 31', '[]', '2026-12-31T00:00:00.000Z', '2026-12-31T23:59:59.999Z'),
    ('d', 'STCP', 'greve', 'Greve só neste dia', '[]', '2026-12-20T00:00:00.000Z', None)])
h.commit(); h.close()
os.makedirs(f'{T}/saida')
s = sqlite3.connect(f'{T}/saida/inteligencia.db')
sys.argv = ['x', DIA]; sys.path.insert(0, f'{AQUI}/../inteligencia'); import calcular
s.executescript(calcular.ESQUEMA)
s.execute("INSERT INTO calculos VALUES (?, 'x', 1, 'v4')", (DIA,)); s.execute("INSERT INTO fantasmas VALUES (?, 'unir', '1', 10, 9, 1)", (DIA,)); s.commit()
env = dict(os.environ, PAROU_PONTUALIDADE=f'{T}/pont', PAROU_HISTORICO=f'{T}/historico.db', PAROU_INTELIGENCIA=f'{T}/saida')
subprocess.run([sys.executable, f'{AQUI}/../inteligencia/calcular.py', DIA, '--completar'], env=env, check=True)
falhas = 0
def ok(nome, c, e=''):
    global falhas
    falhas += not c; print('OK     ' if c else 'FALHOU ', nome, '' if c else e)
r = s.execute("SELECT n, mediana_min, media_min FROM pontualidade WHERE operador = 'stcp' AND linha = '501' AND hora = -1").fetchall()
ok('13 passagens, com a última previsão e a meia-noite corrigida', r == [(13, 2.0, 1.92)], r)
g = sorted(x for (x,) in s.execute('SELECT aviso FROM greves'))
ok('greves que correm nesse dia, sem avisos do tempo nem greves futuras', g == ['a', 'd'], g)
ok('o que já estava calculado fica como estava', s.execute('SELECT programadas, vistas FROM fantasmas').fetchall() == [(10, 9)])
ok('o dia fica marcado como completo', '+stcp' in s.execute('SELECT notas FROM calculos').fetchone()[0])
sys.exit(1 if falhas else 0)
