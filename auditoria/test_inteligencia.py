#!/usr/bin/env python3
"""Inteligência (inteligencia/calcular.py) com dados inventados:
- viagem vista no GPS conta como vista; viagem sem rasto conta como fantasma;
- viagem numa hora em que a gravação esteve parada não conta (não é culpa do operador);
- o mesmo código de viagem no dia seguinte (a CM repete-os) não marca a de hoje como vista;
- atraso, espera a mais e transbordos conseguidos/perdidos.
Uso: python auditoria/test_inteligencia.py"""
import gzip, json, os, sqlite3, subprocess, sys, tempfile
from datetime import datetime
from zoneinfo import ZoneInfo

falhas = 0
def ok(nome, cond, extra=""):
    global falhas
    if not cond: falhas += 1
    print(("OK     " if cond else "FALHOU "), nome, extra)

LIS = ZoneInfo('Europe/Lisbon')
DIA = '2026-12-10'
tmp = tempfile.mkdtemp()
base = datetime(2026, 12, 10, tzinfo=LIS).timestamp()
H = lambda h, m=0: h * 3600 + m * 60

g = sqlite3.connect(os.path.join(tmp, 'gtfs.db'))
g.executescript("""
CREATE TABLE routes (route_id TEXT, feed_id TEXT, route_short_name TEXT, route_long_name TEXT, route_type INT, route_color TEXT);
CREATE TABLE trips (trip_id TEXT, feed_id TEXT, route_id TEXT, service_id TEXT, trip_headsign TEXT, direction_id INT, shape_id TEXT);
CREATE TABLE stop_times (id INTEGER PRIMARY KEY, feed_id TEXT, trip_id TEXT, stop_id TEXT, arrival_secs INT, departure_secs INT, stop_sequence INT, pickup_type INT);
CREATE TABLE calendar (feed_id TEXT, service_id TEXT, monday INT, tuesday INT, wednesday INT, thursday INT, friday INT, saturday INT, sunday INT, start_date TEXT, end_date TEXT);
CREATE TABLE calendar_dates (feed_id TEXT, service_id TEXT, date TEXT, exception_type INT);
""")
g.execute("INSERT INTO calendar_dates VALUES ('cmh', 'S', '20261210', 1)")
for r in ('1001', '2002'):
    g.execute("INSERT INTO routes VALUES (?, 'cmh', ?, '', 3, '')", ('cmh:' + r, r))
viagens = {  # trip: (linha, [(paragem, hora)])
    'A1': ('1001', [('P', H(8, 0)), ('Q', H(8, 20))]),     # vista
    'A2': ('1001', [('P', H(8, 10)), ('Q', H(8, 30))]),    # fantasma
    'A3': ('1001', [('P', H(14, 0)), ('Q', H(14, 20))]),   # gravação parada das 13h às 15h
    'B1': ('2002', [('Q', H(8, 25)), ('R', H(8, 45))]),    # ligação a partir da A1 em Q (chega 8:20 + atraso)
    '[V2][LA]D1': ('2002', [('Q', H(10, 0)), ('R', H(10, 20))]),  # horário novo; o GPS ainda traz o código da versão antiga
}
# linha frequente 3003: de 10 em 10 min em S (9:00 … 9:50); na realidade vêm aos pares (intervalos 0, 20, 0, 20, 10)
for i in range(6):
    viagens[f'C{i}'] = ('3003', [('S', H(9, 10 * i)), ('T', H(9, 10 * i + 15))])
g.execute("INSERT INTO routes VALUES ('cmh:3003', 'cmh', '3003', '', 3, '')")
for t, (l, pts) in viagens.items():
    g.execute("INSERT INTO trips VALUES (?, 'cmh', ?, 'S', '', 0, NULL)", ('cmh:' + t, 'cmh:' + l))
    for i, (s, h) in enumerate(pts):
        g.execute("INSERT INTO stop_times (feed_id, trip_id, stop_id, arrival_secs, departure_secs, stop_sequence) VALUES ('cmh', ?, ?, ?, ?, ?)", ('cmh:' + t, 'cmh:' + s, h, h, i + 1))
g.commit(); g.close()

def bruto(dia, nome, regs):
    d = os.path.join(tmp, 'pont', 'bruto', dia); os.makedirs(d, exist_ok=True)
    with gzip.open(os.path.join(d, nome + '.jsonl.gz'), 'wt') as f:
        for r in regs: f.write(json.dumps(r) + '\n')

# gravação viva das 6h às 13h e das 15h à meia-noite (frota de 30 em 30 s)
# e das 13h às 15h a API respondeu, mas sem autocarros (fonte em baixo): também não conta como gravado
frota = [{'t': int(base + s), 'n': 10, 'com_viagem': 0 if H(13) <= s < H(15) else 5} for s in range(H(6), H(24), 30)]
cm = []
def passa(trip, linha, stop, h_prog, atraso):
    ts = base + h_prog + atraso
    cm.append({'id': 'v' + trip, 'trip_id': trip, 'line_id': linha, 'pattern_id': linha + '_0', 'stop_id': stop,
               'current_status': 'STOPPED_AT', 'timestamp': int(ts * 1000), 't': int(ts), 'atraso_s': atraso,
               'lat': 38.7, 'lon': -9.1, 'occupancy_status': 'MANY_SEATS_AVAILABLE'})
passa('A1', '1001', 'P', H(8, 0), 120)
passa('A1', '1001', 'Q', H(8, 20), 180)     # chega a Q às 8:23
passa('B1', '2002', 'Q', H(8, 25), 60)      # B parte de Q às 8:26 → ligação conseguida
passa('B1', '2002', 'R', H(8, 45), 60)
passa('[V1][LA]D1', '2002', 'Q', H(10, 0), 0)
for i, atraso in enumerate((0, 600, 0, 600, 0, 0)):
    passa(f'C{i}', '3003', 'S', H(9, 10 * i), atraso)
bruto(DIA, 'cm', cm)
bruto(DIA, 'cm_frota', frota)
# dia seguinte: a A2 (mesmo código) aparece às 8:10 de amanhã: não pode contar para hoje
amanha = base + 86400
bruto('2026-12-11', 'cm', [{'id': 'x', 'trip_id': 'A2', 'line_id': '1001', 'stop_id': 'P', 'current_status': 'IN_TRANSIT_TO',
                            't': int(amanha + H(8, 10)), 'timestamp': int((amanha + H(8, 10)) * 1000)}])
bruto('2026-12-11', 'cm_frota', [{'t': int(amanha + 60), 'n': 1, 'com_viagem': 1}])

env = dict(os.environ, PAROU_PONTUALIDADE=os.path.join(tmp, 'pont'), PAROU_GTFS=os.path.join(tmp, 'gtfs.db'),
           PAROU_HISTORICO=os.path.join(tmp, 'nao-existe.db'), PAROU_FALTA=os.path.join(tmp, 'nao-existe.db'),
           PAROU_INTELIGENCIA=os.path.join(tmp, 'saida'), INTEL_MIN_N='1', INTEL_MIN_LIG='1')
r = subprocess.run([sys.executable, os.path.join(os.getcwd(), 'inteligencia', 'calcular.py'), DIA], env=env, capture_output=True, text=True)
ok('corre sem erros', r.returncode == 0, (r.stderr or r.stdout)[-600:])
c = sqlite3.connect(os.path.join(tmp, 'saida', 'inteligencia.db'))
f = dict(((l), (p, v, s)) for _, op, l, p, v, s in c.execute("SELECT * FROM fantasmas WHERE operador = 'carris_metropolitana'"))
ok('[fantasmas] linha 1001: 2 programadas com gravação (a das 14h não conta), 1 vista, 1 sem rasto', f.get('1001') == (2, 1, 1), f)
ok('[versão do horário] a D1 com outro código de versão conta como vista', f.get('2002') == (2, 2, 0), f.get('2002'))
sem = [x[0] for x in c.execute("SELECT viagem FROM fantasmas_viagens")]
ok('[fantasmas] a sem rasto é a A2 (o mesmo código amanhã não conta)', sem == ['A2'], sem)
p = c.execute("SELECT n, mediana_min FROM pontualidade WHERE linha = '1001' AND hora = -1").fetchone()
ok('[pontualidade] 1001: 2 passagens, mediana 2,5 min', p == (2, 2.5), p)
lig = c.execute("SELECT tentativas, conseguidas FROM ligacoes WHERE paragem = 'Q' AND linha_chegada = '1001' AND linha_partida = '2002'").fetchone()
ok('[ligações] 1001 → 2002 em Q: 1 tentativa, conseguida', lig == (1, 1), lig)
o = c.execute("SELECT SUM(n) FROM ocupacao").fetchone()[0]
ok('[ocupação] 11 registos de lotação', o == 11, o)
e = c.execute("SELECT pares, espera_prog_min, espera_real_min, espera_a_mais_min FROM espera WHERE linha = '3003' AND hora = -1").fetchone()
ok('[espera] 3003: espera do horário 5 min, real 9 min, 4 min a mais', e == (5, 5.0, 9.0, 4.0), e)
col = c.execute("SELECT pares, colados FROM colados WHERE linha = '3003'").fetchone()
ok('[colados] 3003: 5 pares, 2 colados', col == (5, 2), col)

# dia com outra versão do horário (os códigos das viagens não batem): a pontualidade conta, os fantasmas não se inventam
DIA2 = '2026-12-09'
base2 = datetime(2026, 12, 9, tzinfo=LIS).timestamp()
g = sqlite3.connect(os.path.join(tmp, 'gtfs.db')); g.execute("INSERT INTO calendar_dates VALUES ('cmh', 'S', '20261209', 1)"); g.commit(); g.close()
velho = [{'id': 'v', 'trip_id': '[VELHO]X%d' % i, 'line_id': '1001', 'stop_id': 'P', 'current_status': 'STOPPED_AT',
          't': int(base2 + H(9, i)), 'timestamp': int((base2 + H(9, i)) * 1000), 'atraso_s': 60 * i} for i in range(5)]
bruto(DIA2, 'cm', velho)
bruto(DIA2, 'cm_frota', [{'t': int(base2 + s), 'n': 1, 'com_viagem': 1} for s in range(H(6), H(24), 30)])
r = subprocess.run([sys.executable, os.path.join(os.getcwd(), 'inteligencia', 'calcular.py'), DIA2], env=env, capture_output=True, text=True)
ok('[horário antigo] corre', r.returncode == 0, r.stderr[-300:])
ok('[horário antigo] sem fantasmas inventados', c.execute("SELECT COUNT(*) FROM fantasmas WHERE dia = ?", (DIA2,)).fetchone()[0] == 0)
n = c.execute("SELECT n FROM pontualidade WHERE dia = ? AND linha = '*' AND hora = -1", (DIA2,)).fetchone()
ok('[horário antigo] a pontualidade conta (5 passagens)', n == (5,), n)
nota = c.execute("SELECT notas FROM calculos WHERE dia = ?", (DIA2,)).fetchone()[0]
ok('[horário antigo] fica a nota e a versão', nota.startswith('v4;') and 'não disponível' in nota, nota)
sys.exit(1 if falhas else 0)
