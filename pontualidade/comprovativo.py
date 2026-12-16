#!/usr/bin/env python3
"""PAROU - comprovativo de atraso: a prova, tirada das posições em direto gravadas pela PAROU, de quando passou (ou se
passou) o autocarro de uma linha numa paragem, à hora do horário, e de quando chegou à paragem onde a pessoa saiu.

A app chama isto num processo à parte (não pesa no site) e guarda o resultado com um código para verificar.
Fontes com prova por paragem: Carris Metropolitana (cm.jsonl: estado em cada paragem e atraso face ao próprio horário)
e TUB (tub.jsonl: hora de passagem prevista/real em cada paragem). Dias anteriores estão comprimidos (.jsonl.gz).

Regras (dizer só o que os dados mostram):
- «passou»: um autocarro da linha com o horário pedido (±2,5 min) esteve na paragem;
- «nao_passou» (sem registo): a gravação da frota estava a funcionar, há outros autocarros desta linha registados nesta
  paragem nessa altura, o tempo já passou e nenhum tem o horário pedido;
- «sem_dados»: tudo o resto (nunca se diz que não passou sem prova de que a gravação apanhava esta linha).
- «horarios»: os horários dos autocarros registados, para a app confirmar que o horário que tem é o desse dia.

Uso: comprovativo.py --fonte cm|tub --linha 1997 --paragem 126234 --previsto <epoch>
                     [--destino <paragem onde saiu> [--previsto-destino <epoch>]]
     comprovativo.py --fonte cm|tub --linha 1997 --paragem 126234 --listar AAAA-MM-DD
     (--listar: os autocarros registados nesse dia nesta paragem, com o horário que o operador transmitiu; serve para
      os dias cujo horário a PAROU já não tem. Sem --previsto-destino, a hora prevista de chegada é a do operador.)
Escreve um JSON numa linha.
"""
import argparse, gzip, json, os, subprocess, sys, time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

LIS = ZoneInfo('Europe/Lisbon')
PASTA = os.environ.get('PAROU_PONTUALIDADE', '/var/lib/parou-pontualidade')
TOLERANCIA_S = 150          # o mesmo autocarro: horário dele a menos de 2,5 min do pedido
ANTES_S, DEPOIS_S = 70 * 60, 180 * 60   # registos aceites à volta da hora pedida
VIZINHOS_S = 90 * 60        # outro autocarro desta linha registado a menos disto: a gravação apanhava a linha
ESPERA_S = 20 * 60


def ficheiro(dia, nome):
    p = os.path.join(PASTA, 'bruto', dia, nome)
    if os.path.exists(p):
        return p
    return p + '.gz' if os.path.exists(p + '.gz') else None


def abrir(f):
    return gzip.open(f, 'rt', errors='replace') if f.endswith('.gz') else open(f, errors='replace')


def linhas_com(f, agulha):
    """grep -F (ou zgrep nos dias comprimidos), num processo à parte, e o JSON de cada linha."""
    if not f:
        return []
    try:
        out = subprocess.run(['zgrep' if f.endswith('.gz') else 'grep', '-F', agulha, f], capture_output=True, timeout=40).stdout
    except subprocess.TimeoutExpired:
        return []
    regs = []
    for ln in out.splitlines():
        try:
            regs.append(json.loads(ln))
        except ValueError:
            pass
    return regs


def dias_de(*instantes):
    dias = []
    for t in instantes:
        if t is None:
            continue
        d = datetime.fromtimestamp(t, LIS)
        for x in ([d - timedelta(days=1)] if d.hour < 4 else []) + [d]:   # depois da meia-noite: pode estar no dia anterior
            s = x.strftime('%Y-%m-%d')
            if s not in dias:
                dias.append(s)
    return dias


def registos(fonte, linha, dias):
    """Todos os registos da linha nesses dias (filtrados em Python: o grep só encurta)."""
    nome = 'cm.jsonl' if fonte == 'cm' else 'tub.jsonl'
    out = []
    for dia in dias:
        for r in linhas_com(ficheiro(dia, nome), f'"{linha}"'):
            if str(r.get('line_id' if fonte == 'cm' else 'route')) == str(linha):
                out.append(r)
    return out


def passagens(fonte, regs, paragem, perto, antes=ANTES_S, depois=DEPOIS_S):
    """Uma passagem por viagem nesta paragem: {'viagem', 'passa', 'horario', 'veic'}, só perto da hora pedida."""
    agora = time.time()
    por = {}
    if fonte == 'cm':
        for r in regs:
            if str(r.get('stop_id')) != str(paragem) or 'atraso_s' not in r:
                continue
            ts = (r.get('timestamp') or r.get('t', 0) * 1000) / 1000
            if not (perto - antes <= ts <= perto + depois):
                continue
            trip = r.get('trip_id') or r.get('id')
            p = por.setdefault(trip, {'parado': None, 'ultima': None, 'atraso': None, 'veic': r.get('id')})
            if r.get('current_status') == 'STOPPED_AT' and (p['parado'] is None or ts < p['parado']):
                p['parado'], p['atraso'] = ts, r['atraso_s']
            if p['ultima'] is None or ts > p['ultima']:
                p['ultima'] = ts
                if p['parado'] is None:
                    p['atraso'] = r['atraso_s']
        out = []
        for trip, p in por.items():
            passa = p['parado'] if p['parado'] is not None else p['ultima']
            if passa is None or p['atraso'] is None or abs(p['atraso']) > 4 * 3600:
                continue
            out.append({'viagem': trip, 'passa': int(passa), 'horario': int(passa - p['atraso']), 'veic': p['veic']})
        return out
    for r in regs:   # TUB: a última previsão gravada de cada viagem nesta paragem é a passagem
        if str(r.get('stop')) != str(paragem) or r.get('hora') is None or r.get('atraso_s') is None:
            continue
        if not (perto - antes <= r['hora'] <= perto + depois):
            continue
        k = r.get('trip')
        if k not in por or r.get('t', 0) >= por[k]['t']:
            por[k] = {'t': r.get('t', 0), 'passa': int(r['hora']), 'horario': int(r['hora'] - r['atraso_s']), 'veic': r.get('veic'), 'viagem': k}
    return [v for v in por.values() if v['passa'] <= agora + 60]   # uma previsão ainda no futuro não é uma passagem


def cobertura(fonte, previsto):
    """A gravação estava a funcionar à volta da hora pedida (minutos com registos da frota)?"""
    ini, fim = previsto - 5 * 60, previsto + 25 * 60
    mins = set()
    for dia in dias_de(previsto):
        if fonte == 'cm':
            f = ficheiro(dia, 'cm_frota.jsonl')
            if not f:
                continue
            for ln in abrir(f):
                try:
                    r = json.loads(ln)
                except ValueError:
                    continue
                if ini <= r.get('t', 0) <= fim and r.get('com_viagem', 0) > 0:
                    mins.add(r['t'] // 60)
        else:
            f = ficheiro(dia, 'tub.jsonl')
            if not f:
                continue
            out = subprocess.run(['zgrep' if f.endswith('.gz') else 'grep', '-oE', '"t": ?[0-9]+', f], capture_output=True, timeout=40).stdout.decode()
            for x in out.splitlines():
                t = int(x.rsplit(':', 1)[1])
                if ini <= t <= fim:
                    mins.add(t // 60)
    total = (fim - ini) // 60 + 1
    return len(mins) >= (0.8 if fonte == 'cm' else 0.6) * total


def resumo(x):
    return x and {'passa': x['passa'], 'horario': x['horario']}


def comprovativo(fonte, linha, paragem, previsto, destino=None, previsto_destino=None):
    if fonte not in ('cm', 'tub'):
        return {'estado': 'sem_dados', 'motivo': 'fonte sem gravação por paragem'}
    agora = time.time()
    regs = registos(fonte, linha, dias_de(previsto, previsto_destino, previsto + 3 * 3600))
    lista = sorted(passagens(fonte, regs, paragem, previsto), key=lambda x: x['passa'])
    coberto = cobertura(fonte, previsto)
    meu = min((x for x in lista if abs(x['horario'] - previsto) <= TOLERANCIA_S), key=lambda x: abs(x['horario'] - previsto), default=None)
    outros = [x for x in lista if meu is None or x['viagem'] != meu['viagem']]
    seguinte = next((x for x in outros if x['passa'] > previsto), None)
    anterior = None
    for x in outros:
        if x['passa'] <= previsto - 60:
            anterior = x
    base = {'fonte': fonte, 'linha': linha, 'paragem': paragem, 'previsto': previsto, 'registos': len(lista), 'cobertura': coberto,
            'seguinte': resumo(seguinte), 'anterior': resumo(anterior),
            'horarios': sorted({x['horario'] for x in lista})}

    def chegada(viagem):
        """Quando a viagem chegou à paragem onde a pessoa saiu"""
        if not destino or viagem is None:
            return None
        perto = previsto_destino if previsto_destino is not None else previsto
        d = next((x for x in passagens(fonte, regs, destino, perto) if x['viagem'] == viagem), None)
        prev = previsto_destino if previsto_destino is not None else (d['horario'] if d else None)
        if d:
            return {'estado': 'chegou', 'passa': d['passa'], 'atraso_s': d['passa'] - prev, 'previsto': prev}
        if prev is None:
            return {'estado': 'sem_registo', 'previsto': None}
        return {'estado': 'cedo' if agora < prev + ESPERA_S else 'sem_registo', 'previsto': prev}

    if meu:
        return {**base, 'estado': 'passou', 'passa': meu['passa'], 'atraso_s': meu['passa'] - previsto, 'veiculo': meu['veic'],
                'destino': chegada(meu['viagem'])}
    # sem o autocarro desse horário: «sem registo» só com prova de que a gravação apanhava esta linha nesta paragem
    vizinhos = [x for x in outros if abs(x['horario'] - previsto) <= VIZINHOS_S]
    if coberto and vizinhos and agora > previsto + ESPERA_S:
        r = {**base, 'estado': 'nao_passou', 'vizinhos': len(vizinhos)}
        if seguinte:
            r['destino_seguinte'] = chegada(seguinte['viagem'])
        return r
    motivo = ('ainda dentro da janela de passagem' if agora <= previsto + ESPERA_S
              else 'gravação sem dados nessa hora' if not coberto else 'nenhum autocarro desta linha registado nesta paragem')
    return {**base, 'estado': 'sem_dados', 'motivo': motivo}


def listar(fonte, linha, paragem, data):
    """Autocarros registados nesse dia de serviço (04:00 a 04:00) nesta paragem: horário do operador e passagem."""
    if fonte not in ('cm', 'tub'):
        return {'estado': 'sem_dados', 'partidas': []}
    # horas do GTFS contam a partir do meio-dia − 12 h (nos dias de mudança de hora não é a meia-noite)
    ini = int(datetime.strptime(data, '%Y-%m-%d').replace(hour=12, tzinfo=LIS).timestamp()) - 12 * 3600
    regs = registos(fonte, linha, dias_de(ini, ini + 86400 + 3 * 3600))
    meio = ini + 14 * 3600
    lista = [x for x in passagens(fonte, regs, paragem, meio, 14 * 3600, 16 * 3600) if ini <= x['horario'] < ini + 28 * 3600]
    vistos = {}
    for x in lista:
        vistos.setdefault(x['horario'], x)
    return {'estado': 'ok', 'partidas': [{'s': h - ini, 'passa': x['passa']} for h, x in sorted(vistos.items())]}


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--fonte', required=True)
    ap.add_argument('--linha', required=True)
    ap.add_argument('--paragem', required=True)
    ap.add_argument('--previsto', type=int)
    ap.add_argument('--listar')
    ap.add_argument('--destino')
    ap.add_argument('--previsto-destino', type=int)
    a = ap.parse_args()
    try:
        if a.listar:
            print(json.dumps(listar(a.fonte, a.linha, a.paragem, a.listar)))
        else:
            print(json.dumps(comprovativo(a.fonte, a.linha, a.paragem, a.previsto, a.destino, a.previsto_destino)))
    except Exception as e:  # noqa: BLE001
        print(json.dumps({'estado': 'erro', 'erro': str(e)[:200]}))
        sys.exit(1)
