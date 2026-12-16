#!/usr/bin/env python3
"""PAROU - comprovativo de atraso: a prova, tirada das posições em direto gravadas pela PAROU, de quando passou (ou se
passou) o autocarro de uma linha numa paragem, à hora do horário.

A app chama isto num processo à parte (não pesa no site) e guarda o resultado com um código para verificar.
Fontes com prova por paragem: Carris Metropolitana (cm.jsonl: estado em cada paragem e atraso face ao próprio horário)
e TUB (tub.jsonl: hora de passagem prevista/real em cada paragem). Sem gravação a funcionar nessa hora: «sem dados»,
nunca «não passou».

Uso: comprovativo.py --fonte cm|tub --linha 1997 --paragem 126234 --previsto <segundos epoch>
Escreve um JSON numa linha.
"""
import argparse, json, os, subprocess, sys, time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

LIS = ZoneInfo('Europe/Lisbon')
PASTA = os.environ.get('PAROU_PONTUALIDADE', '/var/lib/parou-pontualidade')
TOLERANCIA_S = 150          # o mesmo autocarro: horário dele a menos de 2,5 min do pedido
ANTES_S, DEPOIS_S = 10 * 60, 120 * 60


def linhas_com(ficheiro, agulha):
    """grep -F (rápido, num processo à parte) e JSON de cada linha."""
    if not os.path.exists(ficheiro):
        return []
    try:
        out = subprocess.run(['grep', '-F', agulha, ficheiro], capture_output=True, timeout=20).stdout
    except subprocess.TimeoutExpired:
        return []
    regs = []
    for ln in out.splitlines():
        try:
            regs.append(json.loads(ln))
        except ValueError:
            pass
    return regs


def dias_de(previsto):
    d = datetime.fromtimestamp(previsto, LIS)
    dias = [d.strftime('%Y-%m-%d')]
    if d.hour < 4:  # depois da meia-noite: a gravação pode estar no ficheiro do dia anterior
        dias.insert(0, (d - timedelta(days=1)).strftime('%Y-%m-%d'))
    return dias


def cobertura_cm(previsto):
    """A gravação da Carris Metropolitana estava a funcionar (frota com viagens) à volta da hora pedida?"""
    ini, fim = previsto - 5 * 60, previsto + 25 * 60
    mins = set()
    for dia in dias_de(previsto):
        f = os.path.join(PASTA, 'bruto', dia, 'cm_frota.jsonl')
        if not os.path.exists(f):
            continue
        for ln in open(f):
            try:
                r = json.loads(ln)
            except ValueError:
                continue
            if ini <= r.get('t', 0) <= fim and r.get('com_viagem', 0) > 0:
                mins.add(r['t'] // 60)
    total = (fim - ini) // 60 + 1
    return len(mins) >= 0.8 * total


def passagens_cm(linha, paragem, previsto):
    """(viagem) -> {'passa', 'horario', 'veic'}: a hora a que o autocarro esteve na paragem e a hora do seu horário."""
    por = {}
    for dia in dias_de(previsto):
        for r in linhas_com(os.path.join(PASTA, 'bruto', dia, 'cm.jsonl'), f'"{linha}"'):
            if str(r.get('line_id')) != str(linha) or str(r.get('stop_id')) != str(paragem) or 'atraso_s' not in r:
                continue
            ts = (r.get('timestamp') or r.get('t', 0) * 1000) / 1000
            if not (previsto - ANTES_S - 3600 <= ts <= previsto + DEPOIS_S + 3600):
                continue
            trip = r.get('trip_id') or r.get('id')
            p = por.setdefault(trip, {'parado': None, 'ultima': None, 'atraso': None, 'veic': r.get('id')})
            if r.get('current_status') == 'STOPPED_AT' and (p['parado'] is None or ts < p['parado']):
                p['parado'] = ts
                p['atraso'] = r['atraso_s']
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


def passagens_tub(linha, paragem, previsto):
    por = {}
    for dia in dias_de(previsto):
        for r in linhas_com(os.path.join(PASTA, 'bruto', dia, 'tub.jsonl'), f'"{paragem}"'):
            if str(r.get('route')) != str(linha) or str(r.get('stop')) != str(paragem) or r.get('hora') is None or r.get('atraso_s') is None:
                continue
            k = r.get('trip')
            # a última previsão gravada de cada viagem nesta paragem é a passagem
            if k not in por or r.get('t', 0) >= por[k]['t']:
                por[k] = {'t': r.get('t', 0), 'passa': int(r['hora']), 'horario': int(r['hora'] - r['atraso_s']), 'veic': r.get('veic'), 'viagem': k}
    agora = time.time()
    # uma previsão ainda no futuro não é uma passagem
    return [v for v in por.values() if v['passa'] <= agora + 60]


def cobertura_tub(previsto):
    mins = set()
    ini, fim = previsto - 5 * 60, previsto + 25 * 60
    for dia in dias_de(previsto):
        f = os.path.join(PASTA, 'bruto', dia, 'tub.jsonl')
        if not os.path.exists(f):
            continue
        # a TUB grava de 60 em 60 s um registo por mudança: basta haver registos nesses minutos
        out = subprocess.run(['grep', '-oE', '"t": ?[0-9]+', f], capture_output=True, timeout=20).stdout.decode()
        for x in out.splitlines():
            t = int(x.rsplit(':', 1)[1])
            if ini <= t <= fim:
                mins.add(t // 60)
    total = (fim - ini) // 60 + 1
    return len(mins) >= 0.6 * total


def comprovativo(fonte, linha, paragem, previsto):
    if fonte == 'cm':
        lista, coberto = passagens_cm(linha, paragem, previsto), cobertura_cm(previsto)
    elif fonte == 'tub':
        lista, coberto = passagens_tub(linha, paragem, previsto), cobertura_tub(previsto)
    else:
        return {'estado': 'sem_dados', 'motivo': 'fonte sem gravação por paragem'}
    lista.sort(key=lambda x: x['passa'])
    meu = min((x for x in lista if abs(x['horario'] - previsto) <= TOLERANCIA_S), key=lambda x: abs(x['horario'] - previsto), default=None)
    seguinte = next((x for x in lista if x['passa'] > previsto and (meu is None or x['viagem'] != meu['viagem'])), None)
    anterior = None
    for x in lista:
        if x['passa'] <= previsto - 60 and (meu is None or x['viagem'] != meu['viagem']):
            anterior = x
    base = {'fonte': fonte, 'linha': linha, 'paragem': paragem, 'previsto': previsto, 'registos': len(lista), 'cobertura': coberto,
            'seguinte': seguinte and {'passa': seguinte['passa'], 'horario': seguinte['horario']},
            'anterior': anterior and {'passa': anterior['passa'], 'horario': anterior['horario']}}
    if meu:
        return {**base, 'estado': 'passou', 'passa': meu['passa'], 'atraso_s': meu['passa'] - previsto, 'veiculo': meu['veic']}
    # sem o autocarro desse horário: só se diz que não passou se a gravação estava a funcionar e o tempo já passou
    if coberto and time.time() > previsto + 20 * 60:
        return {**base, 'estado': 'nao_passou'}
    return {**base, 'estado': 'sem_dados', 'motivo': 'gravação sem dados nessa hora' if not coberto else 'ainda dentro da janela de passagem'}


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--fonte', required=True)
    ap.add_argument('--linha', required=True)
    ap.add_argument('--paragem', required=True)
    ap.add_argument('--previsto', required=True, type=int)
    a = ap.parse_args()
    try:
        print(json.dumps(comprovativo(a.fonte, a.linha, a.paragem, a.previsto)))
    except Exception as e:  # noqa: BLE001
        print(json.dumps({'estado': 'erro', 'erro': str(e)[:200]}))
        sys.exit(1)
