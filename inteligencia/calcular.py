#!/usr/bin/env python3
"""PAROU - inteligência: indicadores próprios calculados todos os dias a partir do que o servidor grava.

Dados privados: ficam só no servidor (/var/lib/parou-inteligencia/inteligencia.db). Nunca vão para o site.
Lê (só leitura): o bruto da pontualidade (/var/lib/parou-pontualidade/bruto/AAAA-MM-DD), a base de horários
(/var/lib/parou/gtfs.db), o arquivo (/var/lib/parou/historico.db) e os relatos «Autocarro não passou?».

Indicadores (por dia):
  fantasmas        viagens do horário sem rasto nenhum no tempo real (só nas horas em que a gravação esteve ligada)
  pontualidade     atraso por operador, linha e hora; e por paragem (mediana, p90, % adiantado/a horas/atrasado)
  espera           tempo de espera a mais (Excess Wait Time) nas linhas frequentes (intervalo ≤ 15 min)
  colados          autocarros do mesmo percurso a passar muito mais juntos do que o horário
  ligacoes         transbordos na mesma paragem: a outra linha ainda lá passa depois de chegarmos?
  ocupacao         lotação dos autocarros (o que a Carris Metropolitana envia) por linha e hora
  velocidade       velocidade comercial por linha
  frota            autocarros em serviço por hora
  relatos          «Autocarro não passou?» cruzado com o GPS
  servico          viagens programadas por operador (arquivo diário) e mudança face à mesma semana atrás
  greves           avisos de greve desse dia
A STCP entra só na pontualidade: é gravada numa amostra de paragens e não na rede toda.
Uso: calcular.py [AAAA-MM-DD]   (por omissão, ontem)
     calcular.py --em-falta     (todos os dias gravados que ainda não foram calculados, mais ontem; é o que o timer corre)
"""
import collections, gzip, json, math, os, sqlite3, statistics, sys, time
from datetime import datetime, timedelta, date
from zoneinfo import ZoneInfo

LIS = ZoneInfo('Europe/Lisbon')
PONT = os.environ.get('PAROU_PONTUALIDADE', '/var/lib/parou-pontualidade')
GTFS = os.environ.get('PAROU_GTFS', '/var/lib/parou/gtfs.db')
HIST = os.environ.get('PAROU_HISTORICO', '/var/lib/parou/historico.db')
PROCURA = os.environ.get('PAROU_PROCURA', '/var/lib/parou/procura.db')
FALTA = os.environ.get('PAROU_FALTA', '/var/lib/parou/autocarros-em-falta.db')
SAIDA = os.environ.get('PAROU_INTELIGENCIA', '/var/lib/parou-inteligencia')
VERSAO = 'v4'   # muda quando a forma de calcular muda: os dias calculados com outra versão voltam a ser calculados
MIN_N = int(os.environ.get('INTEL_MIN_N', 10))     # amostra mínima para guardar um indicador
MIN_LIG = int(os.environ.get('INTEL_MIN_LIG', 3))
DIA = sys.argv[1] if len(sys.argv) > 1 else (datetime.now(LIS) - timedelta(days=1)).strftime('%Y-%m-%d')

# operador -> (ficheiro do bruto, feed dos horários, prefixo das viagens)
OPERADORES = {'carris_metropolitana': ('cm', 'cmh', 'cmh:'), 'unir': ('unir', 'unirh', 'unirh:'),
              'tub_braga': ('tub', 'tub_braga', 'tub_braga:'), 'carris': ('carris', 'carris', 'carris:')}

ESQUEMA = """
CREATE TABLE IF NOT EXISTS fantasmas (dia TEXT, operador TEXT, linha TEXT, programadas INTEGER, vistas INTEGER,
  sem_rasto INTEGER, PRIMARY KEY (dia, operador, linha)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS sem_tempo_real (dia TEXT, operador TEXT, linha TEXT, programadas INTEGER,
  PRIMARY KEY (dia, operador, linha)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS fantasmas_viagens (dia TEXT, operador TEXT, linha TEXT, viagem TEXT, partida INTEGER,
  chegada INTEGER, PRIMARY KEY (dia, operador, viagem)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS pontualidade (dia TEXT, operador TEXT, linha TEXT, hora INTEGER, n INTEGER,
  mediana_min REAL, media_min REAL, p90_min REAL, adiantado_pct REAL, a_horas_pct REAL, atrasado_pct REAL,
  muito_atrasado_pct REAL, PRIMARY KEY (dia, operador, linha, hora)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS pontualidade_paragem (dia TEXT, operador TEXT, paragem TEXT, n INTEGER, mediana_min REAL,
  p90_min REAL, adiantado_pct REAL, a_horas_pct REAL, atrasado_pct REAL, PRIMARY KEY (dia, operador, paragem)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS espera (dia TEXT, operador TEXT, linha TEXT, hora INTEGER, pares INTEGER,
  espera_prog_min REAL, espera_real_min REAL, espera_a_mais_min REAL, PRIMARY KEY (dia, operador, linha, hora)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS colados (dia TEXT, operador TEXT, linha TEXT, pares INTEGER, colados INTEGER,
  PRIMARY KEY (dia, operador, linha)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS ligacoes (dia TEXT, operador TEXT, paragem TEXT, linha_chegada TEXT, linha_partida TEXT,
  tentativas INTEGER, conseguidas INTEGER, PRIMARY KEY (dia, operador, paragem, linha_chegada, linha_partida)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS ocupacao (dia TEXT, operador TEXT, linha TEXT, hora INTEGER, estado TEXT, n INTEGER,
  PRIMARY KEY (dia, operador, linha, hora, estado)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS velocidade (dia TEXT, operador TEXT, linha TEXT, km REAL, horas REAL,
  PRIMARY KEY (dia, operador, linha)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS frota (dia TEXT, operador TEXT, hora INTEGER, max_em_servico INTEGER,
  PRIMARY KEY (dia, operador, hora)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS gravacao (dia TEXT, operador TEXT, minutos_gravados INTEGER, PRIMARY KEY (dia, operador)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS relatos (dia TEXT, id INTEGER, paragem TEXT, linha TEXT, hora TEXT, nota TEXT,
  gps TEXT, PRIMARY KEY (dia, id)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS servico (dia TEXT, feed TEXT, linhas INTEGER, viagens INTEGER, viagens_7d_antes INTEGER,
  viagens_28d_antes INTEGER, PRIMARY KEY (dia, feed)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS servico_linha (dia TEXT, feed TEXT, linha TEXT, viagens INTEGER, viagens_28d_antes INTEGER,
  PRIMARY KEY (dia, feed, linha)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS greves (dia TEXT, aviso TEXT, operador TEXT, titulo TEXT, PRIMARY KEY (dia, aviso)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS procura (dia TEXT, origem TEXT, destino TEXT, pedidos INTEGER, sem_transporte INTEGER,
  media_min REAL, km_medio REAL, horas TEXT, PRIMARY KEY (dia, origem, destino)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS calculos (dia TEXT PRIMARY KEY, feito TEXT, segundos REAL, notas TEXT) WITHOUT ROWID;
"""


def sem_versao(trip):
    """«[0YAF4][LA77N]1607_0_2_2330_2359_0_1» → «1607_0_2_2330_2359_0_1». A Carris Metropolitana põe à frente do
    código de cada viagem a versão do horário: muda a meio da semana e a mesma viagem parecia outra (11/12/2026)."""
    import re
    return re.sub(r'^(\[[^\]]*\])+', '', str(trip or ''))


def copia_para_ler(caminho):
    """Base pequena da app em modo WAL: copia-a com o -wal para uma pasta temporária e abre a cópia (assim lê o que
    ainda está no -wal sem precisar de escrever na pasta da app, que é só de leitura)."""
    import shutil, tempfile
    d = tempfile.mkdtemp(prefix='intel-')
    destino = os.path.join(d, os.path.basename(caminho))
    for suf in ('', '-wal'):
        if os.path.exists(caminho + suf):
            shutil.copyfile(caminho + suf, destino + suf)
    return sqlite3.connect(destino, timeout=10)


def log(*a):
    print(datetime.now(LIS).strftime('%H:%M:%S'), *a, flush=True)


def ler(fonte, dia=None):
    d = os.path.join(PONT, 'bruto', dia or DIA)
    for nome in (fonte + '.jsonl', fonte + '.jsonl.gz'):
        p = os.path.join(d, nome)
        if os.path.exists(p):
            with (gzip.open(p, 'rt') if nome.endswith('.gz') else open(p)) as f:
                for l in f:
                    try:
                        yield json.loads(l)
                    except ValueError:
                        pass
            return


def meia_noite(dia):
    y, m, d = map(int, dia.split('-'))
    return datetime(y, m, d, tzinfo=LIS).timestamp()


def hora_de(ts):
    return datetime.fromtimestamp(ts, LIS).hour


def resumo(v):
    v = sorted(v)
    n = len(v)
    if not n:
        return None
    return (n, round(statistics.median(v), 2), round(statistics.mean(v), 2), round(v[int(0.9 * (n - 1))], 2),
            round(100 * sum(x < -1 for x in v) / n, 1), round(100 * sum(-1 <= x <= 5 for x in v) / n, 1),
            round(100 * sum(x > 5 for x in v) / n, 1), round(100 * sum(x > 10 for x in v) / n, 1))


def km(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))


# ---------------------------------------------------------------- horário do dia
def servicos_ativos(con, feed, dia):
    ymd = dia.replace('-', '')
    dow = ('monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday')[date.fromisoformat(dia).weekday()]
    ativos = {s for (s,) in con.execute(
        f"SELECT service_id FROM calendar WHERE feed_id = ? AND {dow} = 1 AND start_date <= ? AND end_date >= ?", (feed, ymd, ymd))}
    for s, tipo in con.execute("SELECT service_id, exception_type FROM calendar_dates WHERE feed_id = ? AND date = ?", (feed, ymd)):
        (ativos.add if tipo == 1 else ativos.discard)(s)
    return ativos


def programadas(con, feed, dia):
    """{trip_id: (linha, primeira partida s, última chegada s)} das viagens que correm nesse dia de serviço."""
    ativos = servicos_ativos(con, feed, dia)
    if not ativos:
        return {}
    curto = {r: limpar_linha(c or r) for r, c in con.execute("SELECT route_id, route_short_name FROM routes WHERE feed_id = ?", (feed,))}
    out = {}
    q = ("SELECT t.trip_id, t.route_id, t.service_id, MIN(st.departure_secs), MAX(COALESCE(st.arrival_secs, st.departure_secs)) "
         "FROM trips t JOIN stop_times st ON st.trip_id = t.trip_id WHERE t.feed_id = ? GROUP BY t.trip_id")
    for trip, route, serv, ini, fim in con.execute(q, (feed,)):
        if serv in ativos and ini is not None:
            out[trip] = (curto.get(route) or limpar_linha(route), int(ini), int(fim if fim is not None else ini))
    return out


# ---------------------------------------------------------------- leitura do bruto
def gravado_por_minuto(fonte):
    """Minutos do dia (0..1439, e até 1800 para depois da meia-noite) em que a gravação desta fonte estava viva."""
    base = meia_noite(DIA)
    mins = set()
    for dia in (DIA, (date.fromisoformat(DIA) + timedelta(days=1)).isoformat()):
        for r in ler(fonte, dia):
            # a API da CM às vezes responde sem autocarros nenhuns (11/12/2026, das 7:40 às 11h): isso é a fonte em
            # baixo, não autocarros que faltaram, por isso esse minuto não conta como gravado
            if fonte.endswith('_frota') and not r.get('com_viagem'):
                continue
            m = int((r.get('t', 0) - base) // 60)
            if 0 <= m < 1800:
                mins.add(m)
    return mins


def coberto(mins, ini_s, fim_s, folga=0.9):
    a, b = ini_s // 60, max(ini_s // 60, fim_s // 60)
    tot = b - a + 1
    # a CM grava de 30 em 30 s e a TUB/UNIR de 60 em 60 s; só conta se a gravação apanhou a viagem quase toda
    return sum(1 for m in range(a, b + 1) if m in mins or m - 1 in mins or m + 1 in mins) >= folga * tot


def ler_cm(prog, pref):
    """Só conta um registo para uma viagem deste dia se cair na janela da viagem no horário (1 h de folga): os
    códigos das viagens da Carris Metropolitana repetem-se todos os dias."""
    base = meia_noite(DIA)
    janela = {sem_versao(t[len(pref):]): (base + i - 3600, base + f + 3600) for t, (l, i, f) in prog.items() if t.startswith(pref)}
    passagens = {}      # (trip, stop) -> (ts, atraso_s, linha, padrao)
    vistas = set()
    pos = collections.defaultdict(list)
    linha_da = {}
    ocup = collections.Counter()
    for dia in (DIA, (date.fromisoformat(DIA) + timedelta(days=1)).isoformat()):
        for r in ler('cm', dia):
            trip = r.get('trip_id')
            if not trip:
                continue
            ts = (r.get('timestamp') or r['t'] * 1000) / 1000
            trip = sem_versao(trip)
            j = janela.get(trip)
            if j is None:
                # viagem que não está no horário que temos hoje (a CM muda o código das viagens a cada versão do
                # horário): conta para a pontualidade só se for deste dia; não conta para as viagens vistas
                if not (base <= ts < base + 86400 + 3 * 3600):
                    continue
            elif not (j[0] <= ts <= j[1]):
                continue
            else:
                vistas.add(trip)
            linha_da[trip] = r.get('line_id')
            if r.get('lat') and r.get('lon'):
                pos[trip].append((ts, r['lat'], r['lon']))
            est = r.get('occupancy_status') or r.get('occupancy_estimated')
            if est is not None and 'NO_DATA' not in str(est):
                ocup[(r.get('line_id'), hora_de(ts), str(est))] += 1
            if r.get('current_status') == 'STOPPED_AT' and 'atraso_s' in r and abs(r['atraso_s']) < 4 * 3600:
                k = (trip, r.get('stop_id'))
                if k not in passagens or ts < passagens[k][0]:
                    passagens[k] = (ts, r['atraso_s'], r.get('line_id'), r.get('pattern_id'))
    return passagens, vistas, pos, linha_da, ocup


def ler_rt(fonte, gtfs=None, pref=''):
    """TUB/UNIR: a última previsão de cada viagem em cada paragem (é a passagem). Só viagens deste dia de serviço.
    Sem atraso gravado (UNIR: as paragens do tempo real têm outros códigos), o atraso sai do número de ordem da
    paragem na viagem (stop_sequence), que é o mesmo nos dois."""
    ymd = DIA.replace('-', '')
    base = meia_noite(DIA)
    ult = {}
    vistas = set()
    horario = {}
    def pela_ordem(trip, seq):
        if gtfs is None or seq is None:
            return None
        if trip not in horario:
            horario[trip] = {sq: (st, a) for st, a, sq in gtfs.execute(
                "SELECT stop_id, COALESCE(arrival_secs, departure_secs), stop_sequence FROM stop_times WHERE trip_id = ?", (pref + trip,))}
        return horario[trip].get(seq)
    for dia in (DIA, (date.fromisoformat(DIA) + timedelta(days=1)).isoformat()):
        for r in ler(fonte, dia):
            if r.get('data') and r['data'] != ymd:
                continue
            if not r.get('data') and not (base - 3600 <= r.get('hora', 0) <= base + 30 * 3600):
                continue
            vistas.add(r['trip'])
            stop, a = r['stop'], r.get('atraso_s')
            if a is None:
                h = pela_ordem(r['trip'], r.get('seq'))
                if h and h[1] is not None:
                    stop, a = h[0].split(':', 1)[-1], r['hora'] - (base + h[1])
            if a is not None and abs(a) < 3 * 3600:
                ult[(r['trip'], stop)] = (r['hora'], a, r.get('route') or None, None)
    if gtfs is not None:
        # linha de cada viagem (a UNIR não manda a linha no tempo real)
        sem_linha = {t for (t, s), v in ult.items() if not v[2]}
        linha = {}
        for t in sem_linha:
            row = gtfs.execute("SELECT route_id FROM trips WHERE trip_id = ?", (pref + t,)).fetchone()
            if row:
                linha[t] = limpar_linha(row[0])
        ult = {k: (v[0], v[1], v[2] or linha.get(k[0]) or '?', v[3]) for k, v in ult.items()}
    return ult, vistas


def ler_stcp():
    """STCP: amostra de paragens (não a rede toda), com o atraso que a própria STCP prevê. Fica a última previsão de cada
    viagem em cada paragem, já a 5 minutos ou menos de passar. À volta da meia-noite a fonte erra um dia inteiro
    (-1439 min por +1): o atraso volta ao dia certo e o que ficar acima de 90 min é erro da fonte, não um autocarro."""
    base = meia_noite(DIA)
    ult = {}
    for dia in (DIA, (date.fromisoformat(DIA) + timedelta(days=1)).isoformat()):
        for r in ler('stcp', dia):
            a, falta, t = r.get('atraso_min'), r.get('faltam_min'), r.get('t', 0)
            if a is None or falta is None or r.get('fonte') != 'realtime' or not (0 <= falta <= 5):
                continue
            if not (base + 3 * 3600 <= t < base + 27 * 3600):   # o dia de serviço vai das 3h às 3h
                continue
            a = (a + 720) % 1440 - 720
            if abs(a) > 90:
                continue
            k = (r.get('trip'), r.get('stop'))
            if k not in ult or t > ult[k][0]:
                ult[k] = (t, falta, a, r.get('linha'))
    return {k: (t + falta * 60, a * 60, linha, None) for k, (t, falta, a, linha) in ult.items()}


def limpar_linha(l):
    """«cmh:2536» → «2536»; «[LA77N]1733» → «1733» (o código da app traz a etiqueta do operador à frente)."""
    import re
    l = str(l or '')
    l = re.sub(r'^(\[[^\]]*\])+', '', l)
    return l.split(':', 1)[1] if ':' in l else l


# ---------------------------------------------------------------- indicadores
def fantasmas(op, feed, pref, prog, vistas, mins, fim_gravacao):
    por_linha = collections.defaultdict(lambda: [0, 0])
    sem = []
    base = meia_noite(DIA)
    for trip, (linha, ini, fim) in prog.items():
        if base + fim > fim_gravacao or not coberto(mins, ini, fim):
            continue
        rt = trip[len(pref):] if trip.startswith(pref) else trip
        if op == 'carris_metropolitana':
            rt = sem_versao(rt)
        por_linha[linha][0] += 1
        if rt in vistas:
            por_linha[linha][1] += 1
        else:
            sem.append((DIA, op, linha, rt, ini, fim))
    # Horário desse dia não disponível (ex.: dias antigos, com outra versão do horário): quase nada bate certo e não se
    # pode dizer que viagens faltaram. Só conta quando pelo menos 30% das viagens programadas aparecem.
    total_p = sum(p for p, v in por_linha.values())
    total_v = sum(v for p, v in por_linha.values())
    if not total_p or total_v < 0.3 * total_p:
        return [], [], [], f'{op}: horário desse dia não disponível ({total_v}/{total_p} viagens batem certo)'
    # Fora da Carris Metropolitana nem todos os autocarros mandam tempo real: uma linha sem nenhum autocarro visto
    # no dia inteiro é uma linha sem tempo real, não uma linha fantasma
    sem_tr = {l for l, (p, v) in por_linha.items() if v == 0 and op != 'carris_metropolitana'}
    linhas = [(DIA, op, l, p, v, p - v) for l, (p, v) in sorted(por_linha.items()) if l not in sem_tr]
    return linhas, [x for x in sem if x[2] not in sem_tr], [(DIA, op, l, por_linha[l][0]) for l in sorted(sem_tr)], None


def pontualidade(op, passagens):
    lh, par = collections.defaultdict(list), collections.defaultdict(list)
    for (trip, stop), (ts, a, linha, _) in passagens.items():
        m = a / 60
        lh[(linha or '?', hora_de(ts))].append(m)
        lh[('*', hora_de(ts))].append(m)
        lh[(linha or '?', -1)].append(m)
        lh[('*', -1)].append(m)
        par[stop].append(m)
    linhas = [(DIA, op, l, h, *resumo(v)) for (l, h), v in lh.items() if len(v) >= MIN_N]
    paragens = []
    for s, v in par.items():
        if len(v) >= MIN_N:
            r = resumo(v)
            paragens.append((DIA, op, s, r[0], r[1], r[3], r[4], r[5], r[6]))
    return linhas, paragens


def espera_e_colados(op, passagens):
    """Por percurso e paragem: passagens pela ordem do horário. Espera média de quem chega ao acaso = Σh²/(2Σh)."""
    seq = collections.defaultdict(list)
    for (trip, stop), (ts, a, linha, padrao) in passagens.items():
        linha = linha or '?'
        seq[(linha, padrao or linha, stop)].append((ts - a, ts))  # (hora do horário, hora real)
    esp = collections.defaultdict(lambda: [0, 0.0, 0.0, 0.0, 0.0])   # (linha, hora) -> pares, Σhp², Σhp, Σhr², Σhr
    col = collections.defaultdict(lambda: [0, 0])
    for (linha, padrao, stop), v in seq.items():
        if len(v) < 4:
            continue
        v.sort()
        reais = sorted(x[1] for x in v)
        hp = [b[0] - a[0] for a, b in zip(v, v[1:])]
        hr = [b - a for a, b in zip(reais, reais[1:])]
        for i, (h1, h2) in enumerate(zip(hp, hr)):
            if h1 <= 0:
                continue
            if h1 >= 8 * 60:
                col[linha][0] += 1
                if (v[i + 1][1] - v[i][1]) < 0.25 * h1:
                    col[linha][1] += 1
            if h1 <= 15 * 60:
                e = esp[(linha, hora_de(v[i + 1][0]))]
                e[0] += 1; e[1] += h1 * h1; e[2] += h1; e[3] += h2 * h2; e[4] += h2
    out = []
    tot = collections.defaultdict(lambda: [0, 0.0, 0.0, 0.0, 0.0])
    for (linha, h), e in esp.items():
        for k in ((linha, h), (linha, -1)):
            t = tot[k]
            for i in range(5):
                t[i] += e[i]
    for (linha, h), (n, p2, p1, r2, r1) in tot.items():
        if n >= min(6, MIN_N) and p1 > 0 and r1 > 0:
            sp, sr = p2 / (2 * p1) / 60, r2 / (2 * r1) / 60
            out.append((DIA, op, linha, h, n, round(sp, 2), round(sr, 2), round(sr - sp, 2)))
    return out, [(DIA, op, l, p, c) for l, (p, c) in col.items() if p]


def ligacoes(op, passagens):
    """Na mesma paragem: para cada chegada da linha A, a primeira partida programada de cada outra linha B entre 2 e
    12 minutos depois (no horário). Conseguida se o autocarro B passou pelo menos 1 minuto depois do A (na realidade)."""
    por_paragem = collections.defaultdict(list)
    for (trip, stop), (ts, a, linha, _) in passagens.items():
        por_paragem[stop].append((ts - a, ts, linha or '?'))
    out = collections.defaultdict(lambda: [0, 0])
    for stop, v in por_paragem.items():
        if len({x[2] for x in v}) < 2:
            continue
        v.sort()
        for i, (pa, ra, la) in enumerate(v):
            vistas = set()
            for pb, rb, lb in v[i + 1:]:
                if pb - pa > 12 * 60:
                    break
                if lb == la or lb in vistas or pb - pa < 2 * 60:
                    continue
                vistas.add(lb)
                o = out[(stop, la, lb)]
                o[0] += 1
                if rb >= ra + 60:
                    o[1] += 1
    return [(DIA, op, s, a, b, t, c) for (s, a, b), (t, c) in out.items() if t >= MIN_LIG]


def velocidade(op, pos, linha_da):
    vel = collections.defaultdict(lambda: [0.0, 0.0])
    for trip, pts in pos.items():
        pts.sort()
        if len(pts) < 5 or pts[-1][0] - pts[0][0] < 600:
            continue
        d = sum(km(pts[i][1:], pts[i + 1][1:]) for i in range(len(pts) - 1))
        h = (pts[-1][0] - pts[0][0]) / 3600
        if 0 < d / h < 90:
            v = vel[linha_da.get(trip)]
            v[0] += d; v[1] += h
    return [(DIA, op, l, round(d, 2), round(h, 3)) for l, (d, h) in vel.items() if l]


def relatos(passagens_por_op):
    """«Autocarro não passou?»: houve passagem GPS dessa linha nessa paragem até 10 min da hora indicada?"""
    if not os.path.exists(FALTA):
        return []
    try:
        con = copia_para_ler(FALTA)
        linhas = con.execute("SELECT id, stop_id, line, scheduled_time, note, created_at FROM autocarros_em_falta").fetchall()
        con.close()
    except sqlite3.Error:
        return []
    out = []
    base = meia_noite(DIA)
    for id_, stop, linha, hora, nota, criado in linhas:
        try:
            quando = datetime.fromisoformat(str(criado).replace('Z', '+00:00')).astimezone(LIS)
        except ValueError:
            continue
        if quando.strftime('%Y-%m-%d') != DIA:
            continue
        gps = 'sem dados GPS desta linha'
        if hora and ':' in str(hora):
            hh, mm = map(int, str(hora).split(':')[:2])
            alvo = base + hh * 3600 + mm * 60
            sid = str(stop).split(':', 1)[-1]
            linha = limpar_linha(linha)
            for op, passagens in passagens_por_op.items():
                da_linha = [ts for (trip, s), (ts, a, l, _) in passagens.items()
                            if str(l) == str(linha) or str(l).endswith(':' + str(linha))]
                if not da_linha:
                    continue
                aqui = [ts for (trip, s), (ts, a, l, _) in passagens.items()
                        if str(s).split(':', 1)[-1] == sid and (str(l) == str(linha) or str(l).endswith(':' + str(linha)))]
                gps = ('passou (GPS)' if any(abs(ts - alvo) <= 600 for ts in aqui)
                       else 'não passou (GPS confirma)' if da_linha else gps)
                break
        out.append((DIA, id_, stop, linha, hora, (nota or '')[:300], gps))
    return out


def procura():
    """Pedidos ao planeador por par de zonas (~1 km): quantos, quantos sem transporte, tempo médio, horas de mais procura."""
    if not os.path.exists(PROCURA):
        return []
    try:
        con = copia_para_ler(PROCURA)
        rows = con.execute("SELECT origem, destino, hora, pedidos, sem_transporte, soma_min, com_min, soma_km FROM procura WHERE dia = ?", (DIA,)).fetchall()
        con.close()
    except sqlite3.Error as e:
        log('procura:', e)
        return []
    par = collections.defaultdict(lambda: [0, 0, 0.0, 0, 0.0, collections.Counter()])
    for o, d, h, n, sem, sm, cm_, sk in rows:
        x = par[(o, d)]
        x[0] += n; x[1] += sem; x[2] += sm; x[3] += cm_; x[4] += sk; x[5][h] += n
    return [(DIA, o, d, n, sem, round(sm / cm_, 1) if cm_ else None, round(sk / n, 2) if n else None,
             ','.join(str(h) for h, _ in x5.most_common(3)))
            for (o, d), (n, sem, sm, cm_, sk, x5) in par.items()]


def servico_e_greves():
    serv, serv_l, grev = [], [], []
    if not os.path.exists(HIST):
        return serv, serv_l, grev
    con = copia_para_ler(HIST)
    d7 = (date.fromisoformat(DIA) - timedelta(days=7)).isoformat()
    d28 = (date.fromisoformat(DIA) - timedelta(days=28)).isoformat()
    def dias_formato(d):
        return (d, d.replace('-', ''))
    try:
        for d in dias_formato(DIA):
            rows = con.execute("SELECT feed, COUNT(*), SUM(viagens) FROM horarios_dia WHERE dia = ? GROUP BY feed", (d,)).fetchall()
            if rows:
                f7 = dict(con.execute("SELECT feed, SUM(viagens) FROM horarios_dia WHERE dia IN (?, ?) GROUP BY feed", dias_formato(d7)).fetchall())
                f28 = dict(con.execute("SELECT feed, SUM(viagens) FROM horarios_dia WHERE dia IN (?, ?) GROUP BY feed", dias_formato(d28)).fetchall())
                serv = [(DIA, f, n, v, f7.get(f), f28.get(f)) for f, n, v in rows]
                l28 = {(f, l): v for f, l, v in con.execute("SELECT feed, linha, viagens FROM horarios_dia WHERE dia IN (?, ?)", dias_formato(d28))}
                serv_l = [(DIA, f, l, v, l28.get((f, l))) for f, l, v in con.execute("SELECT feed, linha, viagens FROM horarios_dia WHERE dia = ?", (d,))]
                break
    except sqlite3.Error as e:
        log('servico:', e)
    try:
        # Conta pelos dias em que a greve corre (inicio a fim). A lista dias_perturbacao vem sempre vazia e a tabela esteve
        # a zeros até 21/12/2026. O título tem de falar de greve: a fonte também marca como greve avisos do tempo.
        for id_, op, titulo in con.execute(
                "SELECT id, operador, titulo FROM avisos WHERE lower(titulo) LIKE '%greve%' AND substr(inicio, 1, 10) <= ? "
                "AND substr(COALESCE(NULLIF(fim, ''), inicio), 1, 10) >= ?", (DIA, DIA)):
            grev.append((DIA, id_, op, (titulo or '')[:200]))
    except sqlite3.Error as e:
        log('greves:', e)
    con.close()
    return serv, serv_l, grev


def juntar_stcp(grav=(), pont=(), pont_par=()):
    passagens = ler_stcp()
    if not passagens:
        return list(grav), list(pont), list(pont_par)
    p, pp = pontualidade('stcp', passagens)
    mins = {m for m in gravado_por_minuto('stcp') if m < 1440}
    return list(grav) + [(DIA, 'stcp', len(mins))], list(pont) + p, list(pont_par) + pp


def completar():
    """Dias já calculados antes de haver STCP e greves: junta só isso. Não se recalcula o resto, porque o horário de hoje já
    não é o desses dias e o que foi bem medido na altura perdia-se."""
    out = sqlite3.connect(os.path.join(SAIDA, 'inteligencia.db'), timeout=60)
    g, p, pp = juntar_stcp()
    _, _, grev = servico_e_greves()
    out.execute('BEGIN')
    for tabela, rows in (('gravacao', g), ('pontualidade', p), ('pontualidade_paragem', pp), ('greves', grev)):
        if rows:
            out.executemany(f"INSERT OR REPLACE INTO {tabela} VALUES ({','.join('?' * len(rows[0]))})", rows)
    out.execute("UPDATE calculos SET notas = notas || '; +stcp' WHERE dia = ?", (DIA,))
    out.execute('COMMIT')
    out.close()
    log('completado', DIA, f'STCP {len(p)} linhas-hora, {len(pp)} paragens; greves {len(grev)}')


# ---------------------------------------------------------------- principal
def main():
    t0 = time.time()
    os.makedirs(SAIDA, exist_ok=True)
    out = sqlite3.connect(os.path.join(SAIDA, 'inteligencia.db'), timeout=60)
    out.executescript('PRAGMA journal_mode=WAL;' + ESQUEMA)
    gtfs = sqlite3.connect(f'file:{GTFS}?mode=ro&immutable=1', uri=True, timeout=30)
    linhas_t = collections.defaultdict(list)
    notas = []
    passagens_por_op = {}
    for op, (fonte, feed, pref) in OPERADORES.items():
        mins = gravado_por_minuto('cm_frota' if fonte == 'cm' else 'carris_frota' if fonte == 'carris' else fonte)
        linhas_t['gravacao'].append((DIA, op, len([m for m in mins if m < 1440])))
        if not mins:
            notas.append(f'{op}: sem gravação')
            continue
        prog = programadas(gtfs, feed, DIA)
        if fonte == 'cm':
            passagens, vistas, pos, linha_da, ocup = ler_cm(prog, pref)
            linhas_t['velocidade'] += velocidade(op, pos, linha_da)
            linhas_t['ocupacao'] += [(DIA, op, l or '?', h, e, n) for (l, h, e), n in ocup.items()]
            fr = collections.defaultdict(int)
            for r in ler('cm_frota'):
                h = hora_de(r['t'])
                fr[h] = max(fr[h], r.get('com_viagem', 0))
            linhas_t['frota'] += [(DIA, op, h, n) for h, n in fr.items()]
            del pos
        else:
            passagens, vistas = ler_rt(fonte, gtfs, pref)
            fr = collections.defaultdict(int)
            for r in ler(fonte + '_frota'):       # só a Carris grava quantos veículos tem na rua
                h = hora_de(r['t'])
                fr[h] = max(fr[h], r.get('com_viagem', 0))
            linhas_t['frota'] += [(DIA, op, h, n) for h, n in fr.items() if n]
        passagens_por_op[op] = passagens
        fim_gravacao = meia_noite(DIA) + 60 * max(mins) + 60
        f, sem, sem_tr, nota = fantasmas(op, feed, pref, prog, vistas, mins, fim_gravacao)
        if nota:
            notas.append(nota)
        linhas_t['fantasmas'] += f
        linhas_t['sem_tempo_real'] += sem_tr
        linhas_t['fantasmas_viagens'] += sem
        p, pp = pontualidade(op, passagens)
        linhas_t['pontualidade'] += p
        linhas_t['pontualidade_paragem'] += pp
        e, c = espera_e_colados(op, passagens)
        linhas_t['espera'] += e
        linhas_t['colados'] += c
        linhas_t['ligacoes'] += ligacoes(op, passagens)
        log(op, f'programadas {sum(x[3] for x in f)}, vistas {sum(x[4] for x in f)}, passagens {len(passagens)}')
    linhas_t['gravacao'], linhas_t['pontualidade'], linhas_t['pontualidade_paragem'] = juntar_stcp(
        linhas_t['gravacao'], linhas_t['pontualidade'], linhas_t['pontualidade_paragem'])
    linhas_t['relatos'] = relatos(passagens_por_op)
    linhas_t['procura'] = procura()
    s, sl, g = servico_e_greves()
    linhas_t['servico'], linhas_t['servico_linha'], linhas_t['greves'] = s, sl, g
    gtfs.close()
    out.execute('BEGIN')
    for tabela in ('fantasmas', 'sem_tempo_real', 'fantasmas_viagens', 'pontualidade', 'pontualidade_paragem', 'espera', 'colados', 'ligacoes',
                   'ocupacao', 'velocidade', 'frota', 'gravacao', 'relatos', 'servico', 'servico_linha', 'greves', 'procura'):
        out.execute(f'DELETE FROM {tabela} WHERE dia = ?', (DIA,))
        rows = linhas_t.get(tabela) or []
        if rows:
            out.executemany(f"INSERT OR REPLACE INTO {tabela} VALUES ({','.join('?' * len(rows[0]))})", rows)
    out.execute('INSERT OR REPLACE INTO calculos VALUES (?, ?, ?, ?)',
                (DIA, datetime.now(LIS).isoformat(timespec='seconds'), round(time.time() - t0, 1), '; '.join([VERSAO] + notas + ['+stcp'])))
    out.execute('COMMIT')
    out.close()
    log('feito', DIA, {k: len(v) for k, v in linhas_t.items()}, f'{time.time() - t0:.0f} s')


def em_falta():
    import subprocess
    hoje = datetime.now(LIS).strftime('%Y-%m-%d')
    ontem = (datetime.now(LIS) - timedelta(days=1)).strftime('%Y-%m-%d')
    feitos, por_completar = set(), []
    p = os.path.join(SAIDA, 'inteligencia.db')
    if os.path.exists(p):
        try:
            linhas = sqlite3.connect(p, timeout=60).execute('SELECT dia, notas FROM calculos').fetchall()
            feitos = {d for d, n in linhas if str(n or '').split(';')[0] == VERSAO}
            por_completar = [d for d, n in linhas if d in feitos and d != ontem and '+stcp' not in str(n or '')]
        except sqlite3.Error:
            pass
    pasta = os.path.join(PONT, 'bruto')
    dias = sorted(d for d in os.listdir(pasta) if len(d) == 10 and d < hoje) if os.path.isdir(pasta) else []
    for d in dias:
        if d not in feitos or d == ontem:
            r = subprocess.run([sys.executable, os.path.abspath(__file__), d])
            if r.returncode:
                log('falhou', d)
    for d in sorted(por_completar):
        subprocess.run([sys.executable, os.path.abspath(__file__), d, '--completar'])


if __name__ == '__main__':
    if DIA == '--em-falta':
        em_falta()
    elif '--completar' in sys.argv:
        completar()
    else:
        main()
