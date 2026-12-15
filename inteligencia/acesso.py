#!/usr/bin/env python3
"""PAROU - inteligência: índice de acesso ao transporte público por quadrícula de ~500 m (método PTAL da Transport
for London), para o país todo, uma vez por semana. Privado: fica só em /var/lib/parou-inteligencia/inteligencia.db.

Para cada quadrícula com paragens: paragens a pé (autocarro/elétrico até 640 m, comboio/metro/barco até 960 m, a 80 m/min),
partidas por hora de cada linha às 8h de uma terça-feira, espera média = 30/frequência + 2 min (autocarro) ou 0,75 min
(ferrovia), e para cada linha a paragem mais rápida. EDF = 30 / (andar + esperar). Índice = por modo, a melhor linha
mais metade das outras; somam-se os modos. Níveis PTAL: 0, 1a ≤2,5, 1b ≤5, 2 ≤10, 3 ≤15, 4 ≤20, 5 ≤25, 6a ≤40, 6b >40.
Uso: acesso.py [--forcar]   (sem --forcar só calcula se esta semana ainda não foi calculada)"""
import collections, math, os, sqlite3, sys, time
from datetime import datetime, timedelta, date
from zoneinfo import ZoneInfo

LIS = ZoneInfo('Europe/Lisbon')
GTFS = os.environ.get('PAROU_GTFS', '/var/lib/parou/gtfs.db')
SAIDA = os.environ.get('PAROU_INTELIGENCIA', '/var/lib/parou-inteligencia')
PASSO = 0.005          # quadrícula (graus) ~ 550 m × 420 m
INI, FIM = 8 * 3600, 9 * 3600
FERROVIA = {0: False, 1: True, 2: True, 4: True, 5: False, 6: False, 7: False, 12: True}  # tipo GTFS -> conta como ferrovia
ESQUEMA = """
CREATE TABLE IF NOT EXISTS acesso (semana TEXT, celula TEXT, lat REAL, lon REAL, indice REAL, nivel TEXT, paragens INTEGER,
  linhas INTEGER, partidas_hora INTEGER, PRIMARY KEY (semana, celula)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS acesso_feito (semana TEXT PRIMARY KEY, dia_referencia TEXT, celulas INTEGER, segundos REAL) WITHOUT ROWID;
"""


def nivel(ai):
    for lim, n in ((0, '0'), (2.5, '1a'), (5, '1b'), (10, '2'), (15, '3'), (20, '4'), (25, '5'), (40, '6a')):
        if ai <= lim:
            return n
    return '6b'


def m(a_lat, a_lon, b_lat, b_lon):
    x = math.radians(b_lon - a_lon) * math.cos(math.radians((a_lat + b_lat) / 2))
    y = math.radians(b_lat - a_lat)
    return 6371000 * math.hypot(x, y)


def servicos_ativos(con, feed, dia):
    ymd = dia.strftime('%Y%m%d')
    dow = ('monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday')[dia.weekday()]
    ativos = {s for (s,) in con.execute(f"SELECT service_id FROM calendar WHERE feed_id = ? AND {dow} = 1 AND start_date <= ? AND end_date >= ?", (feed, ymd, ymd))}
    for s, t in con.execute("SELECT service_id, exception_type FROM calendar_dates WHERE feed_id = ? AND date = ?", (feed, ymd)):
        (ativos.add if t == 1 else ativos.discard)(s)
    return ativos


def main():
    t0 = time.time()
    hoje = datetime.now(LIS).date()
    semana = f'{hoje.isocalendar()[0]}-S{hoje.isocalendar()[1]:02d}'
    os.makedirs(SAIDA, exist_ok=True)
    out = sqlite3.connect(os.path.join(SAIDA, 'inteligencia.db'), timeout=60)
    out.executescript(ESQUEMA)
    if '--forcar' not in sys.argv and out.execute('SELECT 1 FROM acesso_feito WHERE semana = ?', (semana,)).fetchone():
        print('já calculado', semana); return
    ref = hoje + timedelta(days=(1 - hoje.weekday()) % 7 or 7)   # a próxima terça-feira (dia útil típico)
    g = sqlite3.connect(f'file:{GTFS}?mode=ro&immutable=1', uri=True, timeout=30)
    # paragens com coordenadas (os horários da CM e da UNIR usam cmh:/unirh:, as paragens estão em cm:/unir:)
    pos = {s: (la, lo) for s, la, lo in g.execute('SELECT stop_id, stop_lat, stop_lon FROM stops WHERE stop_lat IS NOT NULL')}
    def onde(s):
        if s in pos:
            return pos[s]
        for a, b in (('cmh:', 'cm:'), ('unirh:', 'unir:')):
            if s.startswith(a):
                return pos.get(b + s[len(a):])
        return None
    ativos = {f: servicos_ativos(g, f, ref) for (f,) in g.execute('SELECT DISTINCT feed_id FROM trips')}
    tipo = {r: t for r, t in g.execute('SELECT route_id, route_type FROM routes')}
    viagem = {t: (r, f) for t, r, f, s in g.execute('SELECT trip_id, route_id, feed_id, service_id FROM trips') if s in ativos.get(f, ())}
    freq = collections.Counter()                         # (paragem, linha) -> partidas entre as 8h e as 9h
    for s, t in g.execute('SELECT stop_id, trip_id FROM stop_times WHERE departure_secs >= ? AND departure_secs < ? AND COALESCE(pickup_type, 0) != 1', (INI, FIM)):
        v = viagem.get(t)
        if v:
            freq[(s, v[0])] += 1
    g.close()
    paragens = collections.defaultdict(list)             # paragem -> [(linha, partidas, ferrovia)]
    for (s, r), n in freq.items():
        paragens[s].append((r, n, FERROVIA.get(tipo.get(r, 3), False)))
    grelha = collections.defaultdict(list)               # balde de 0,01° -> paragens
    for s in paragens:
        p = onde(s)
        if p:
            grelha[(int(p[0] * 100), int(p[1] * 100))].append((s, p))
    celulas = {(int(p[0] / PASSO), int(p[1] / PASSO)) for lst in grelha.values() for _, p in lst}
    linhas_out = []
    for ci, cj in celulas:
        clat, clon = (ci + 0.5) * PASSO, (cj + 0.5) * PASSO
        melhor = {}                                     # linha -> (tempo total, ferrovia)
        perto, partidas = set(), 0
        bi, bj = int(clat * 100), int(clon * 100)
        for di in (-1, 0, 1):
            for dj in (-2, -1, 0, 1, 2):
                for s, p in grelha.get((bi + di, bj + dj), ()):
                    d = m(clat, clon, p[0], p[1])
                    if d > 960:
                        continue
                    for r, n, ferro in paragens[s]:
                        if d > (960 if ferro else 640):
                            continue
                        perto.add(s); partidas += n
                        tat = d / 80 + 30 / n + (0.75 if ferro else 2.0)
                        if r not in melhor or tat < melhor[r][0]:
                            melhor[r] = (tat, ferro)
        ai = 0.0
        for modo in (True, False):
            edf = sorted((30 / t for t, f in melhor.values() if f == modo), reverse=True)
            if edf:
                ai += edf[0] + 0.5 * sum(edf[1:])
        ai = round(ai, 2)
        linhas_out.append((semana, f'{clat:.4f},{clon:.4f}', round(clat, 4), round(clon, 4), ai, nivel(ai), len(perto), len(melhor), partidas))
    out.execute('BEGIN')
    out.execute('DELETE FROM acesso WHERE semana = ?', (semana,))
    out.executemany('INSERT INTO acesso VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)', linhas_out)
    out.execute('INSERT OR REPLACE INTO acesso_feito VALUES (?, ?, ?, ?)', (semana, ref.isoformat(), len(linhas_out), round(time.time() - t0, 1)))
    out.execute('COMMIT')
    print('acesso', semana, 'referência', ref, len(linhas_out), 'quadrículas', f'{time.time() - t0:.0f} s')


if __name__ == '__main__':
    main()
