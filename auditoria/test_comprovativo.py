#!/usr/bin/env python3
"""Comprovativo de atraso (pontualidade/comprovativo.py): a prova sai só do que as posições gravadas mostram.
- autocarro da hora pedida nos dados -> «passou» com a hora de passagem e o atraso (Carris Metropolitana e TUB);
- sem esse autocarro, com a gravação a funcionar e o tempo já passado -> «nao_passou» (sem registo), com o seguinte;
- sem gravação nessa hora -> «sem_dados» (nunca «não passou»);
- um autocarro de outro horário (7 min depois) não conta como o pedido;
- uma previsão da TUB ainda no futuro não é uma passagem.
Uso: python auditoria/test_comprovativo.py   (a partir da raiz do repositório; falha com exit 1)"""
import json, os, subprocess, sys, tempfile, time
from datetime import datetime
from zoneinfo import ZoneInfo

falhas = 0
def ok(nome, cond, extra=""):
    global falhas
    if not cond: falhas += 1
    print(("OK     " if cond else "FALHOU "), nome, extra)

LIS = ZoneInfo('Europe/Lisbon')
pasta = tempfile.mkdtemp()
agora = int(time.time())
prev = agora - 3 * 3600            # partida das «há 3 horas»
def dia(t): return datetime.fromtimestamp(t, LIS).strftime('%Y-%m-%d')
def escrever(nome, regs, t=prev):
    d = os.path.join(pasta, 'bruto', dia(t)); os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, nome), 'a') as f:
        for r in regs: f.write(json.dumps(r) + '\n')
def correr(*a):
    out = subprocess.run([sys.executable, 'pontualidade/comprovativo.py', *a], capture_output=True, text=True,
                         env={**os.environ, 'PAROU_PONTUALIDADE': pasta}, timeout=60).stdout
    return json.loads(out.strip().splitlines()[-1])

# sem nada gravado: sem dados
r = correr('--fonte', 'cm', '--linha', '1234', '--paragem', '010101', '--previsto', str(prev))
ok('sem gravação nessa hora: «sem_dados»', r['estado'] == 'sem_dados', r.get('estado'))

# frota a funcionar nas horas à volta
escrever('cm_frota.jsonl', [{'t': t, 'com_viagem': 50} for t in range(prev - 3600, agora, 60)])
r = correr('--fonte', 'cm', '--linha', '1234', '--paragem', '010101', '--previsto', str(prev))
ok('gravação a funcionar mas nenhum autocarro desta linha registado: «sem_dados», não «sem registo»', r['estado'] == 'sem_dados', r.get('estado'))

# o autocarro das prev passou 9 min depois (com registos antes, em trânsito para a paragem)
base = {'line_id': '1234', 'stop_id': '010101', 'trip_id': '[AB12C]1234_0_1_X', 'id': '41|1100'}
escrever('cm.jsonl', [
    {**base, 'current_status': 'IN_TRANSIT_TO', 'timestamp': (prev + 300) * 1000, 'atraso_s': 300},
    {**base, 'current_status': 'STOPPED_AT', 'timestamp': (prev + 540) * 1000, 'atraso_s': 540},
    {**base, 'current_status': 'STOPPED_AT', 'timestamp': (prev + 570) * 1000, 'atraso_s': 570},
    # o autocarro seguinte (horário prev+20 min) passou à hora
    {**base, 'trip_id': '[AB12C]1234_0_1_Y', 'id': '41|1200', 'current_status': 'STOPPED_AT', 'timestamp': (prev + 1210) * 1000, 'atraso_s': 10},
    # a mesma viagem na paragem onde a pessoa saiu (horário prev+25 min): chegou com 12 min de atraso
    {**base, 'stop_id': '020202', 'current_status': 'STOPPED_AT', 'timestamp': (prev + 1500 + 720) * 1000, 'atraso_s': 720},
    # o autocarro seguinte também lá chegou
    {**base, 'trip_id': '[AB12C]1234_0_1_Y', 'id': '41|1200', 'stop_id': '020202', 'current_status': 'STOPPED_AT', 'timestamp': (prev + 2750) * 1000, 'atraso_s': 50},
    # outra linha na mesma paragem não conta
    {**base, 'line_id': '9999', 'trip_id': 'Z', 'current_status': 'STOPPED_AT', 'timestamp': (prev + 60) * 1000, 'atraso_s': 60},
])
r = correr('--fonte', 'cm', '--linha', '1234', '--paragem', '010101', '--previsto', str(prev))
ok('autocarro nos dados: «passou» à primeira vez parado na paragem', r['estado'] == 'passou' and r['passa'] == prev + 540 and r['atraso_s'] == 540, json.dumps(r)[:160])
ok('… e diz quando passou o seguinte', (r.get('seguinte') or {}).get('passa') == prev + 1210)
ok('… e diz que horários foram registados (para confirmar o horário do dia)', prev in r.get('horarios', []), r.get('horarios'))
r = correr('--fonte', 'cm', '--linha', '1234', '--paragem', '010101', '--previsto', str(prev), '--destino', '020202', '--previsto-destino', str(prev + 1500))
ok('paragem onde saiu: chegou com 12 min de atraso', (r.get('destino') or {}).get('estado') == 'chegou' and r['destino']['atraso_s'] == 720, json.dumps(r.get('destino')))
r = correr('--fonte', 'cm', '--linha', '1234', '--paragem', '010101', '--previsto', str(prev), '--destino', '030303', '--previsto-destino', str(prev + 1500))
ok('paragem onde saiu sem registo dessa viagem: «sem_registo»', (r.get('destino') or {}).get('estado') == 'sem_registo', json.dumps(r.get('destino')))
r = correr('--fonte', 'cm', '--linha', '1234', '--paragem', '010101', '--previsto', str(prev + 420), '--destino', '020202', '--previsto-destino', str(prev + 1920))
ok('um autocarro de outro horário (7 min antes) não conta como o pedido: «sem registo»', r['estado'] == 'nao_passou' and r.get('vizinhos', 0) >= 1, r.get('estado'))
ok('… e quando o primeiro autocarro que passou depois (o de antes, atrasado) chegou à paragem onde saiu', (r.get('destino_seguinte') or {}).get('passa') == prev + 1500 + 720, json.dumps(r.get('destino_seguinte')))

# dias anteriores estão comprimidos (.jsonl.gz)
import gzip
antes = agora - 3 * 86400
d = os.path.join(pasta, 'bruto', dia(antes)); os.makedirs(d, exist_ok=True)
with gzip.open(os.path.join(d, 'cm.jsonl.gz'), 'wt') as f:
    f.write(json.dumps({**base, 'current_status': 'STOPPED_AT', 'timestamp': (antes + 240) * 1000, 'atraso_s': 240}) + '\n')
with gzip.open(os.path.join(d, 'cm_frota.jsonl.gz'), 'wt') as f:
    for t in range(antes - 3600, antes + 3600, 60): f.write(json.dumps({'t': t, 'com_viagem': 50}) + '\n')
r = correr('--fonte', 'cm', '--linha', '1234', '--paragem', '010101', '--previsto', str(antes))
ok('há 3 dias (ficheiros comprimidos): «passou» com 4 min de atraso', r['estado'] == 'passou' and r['atraso_s'] == 240, json.dumps(r)[:120])

# TUB: última previsão de cada viagem; uma previsão no futuro não é passagem
escrever('tub.jsonl', [
    {'t': prev - 600, 'route': '7', 'stop': '55', 'trip': 'T1', 'hora': prev + 60, 'atraso_s': 60, 'veic': '1028'},
    {'t': prev + 200, 'route': '7', 'stop': '55', 'trip': 'T1', 'hora': prev + 360, 'atraso_s': 360, 'veic': '1028'},
    {'t': agora - 30, 'route': '7', 'stop': '55', 'trip': 'T9', 'hora': agora + 900, 'atraso_s': 0, 'veic': '1030'},
] + [{'t': t, 'route': '1', 'stop': '1', 'trip': 'Q', 'hora': t, 'atraso_s': 0} for t in range(prev - 600, prev + 1800, 60)])
r = correr('--fonte', 'tub', '--linha', '7', '--paragem', '55', '--previsto', str(prev))
ok('TUB: passou à hora da última previsão (6 min de atraso)', r['estado'] == 'passou' and r['atraso_s'] == 360, json.dumps(r)[:160])
r = correr('--fonte', 'tub', '--linha', '7', '--paragem', '55', '--previsto', str(agora + 900))
ok('TUB: uma previsão ainda no futuro não é uma passagem', r['estado'] != 'passou', r.get('estado'))

# dia cujo horário a PAROU já não tem: lista os autocarros registados (horário do operador) e a chegada usa a hora prevista
# do operador nessa paragem
r = correr('--fonte', 'cm', '--linha', '1234', '--paragem', '010101', '--listar', dia(prev))
meia = int(datetime.strptime(dia(prev), '%Y-%m-%d').replace(hour=12, tzinfo=LIS).timestamp()) - 12 * 3600
ok('--listar: os autocarros registados nesse dia, pelo horário do operador', [x['s'] for x in r.get('partidas', [])] == [prev - meia, prev + 1200 - meia], json.dumps(r)[:160])
r = correr('--fonte', 'cm', '--linha', '1234', '--paragem', '010101', '--previsto', str(prev), '--destino', '020202')
ok('sem hora prevista de chegada: usa a do operador nessa paragem (12 min de atraso)', (r.get('destino') or {}).get('atraso_s') == 720, json.dumps(r.get('destino')))

# mudança de hora (29/03/2026, 1h→2h): o autocarro das 08:00 do horário (s = 8 h) aparece com s = 28800
dst8 = int(datetime(2026, 3, 29, 8, 0, tzinfo=LIS).timestamp())
escrever('cm.jsonl', [{**base, 'trip_id': 'DST', 'current_status': 'STOPPED_AT', 'timestamp': (dst8 + 120) * 1000, 'atraso_s': 120}], dst8)
r = correr('--fonte', 'cm', '--linha', '1234', '--paragem', '010101', '--listar', '2026-03-29')
ok('mudança de hora: a partida das 08:00 fica às 08:00 (s = 28800), não às 09:00', [x['s'] for x in r.get('partidas', [])] == [28800], json.dumps(r)[:120])

r = correr('--fonte', 'stcp', '--linha', '200', '--paragem', 'X', '--previsto', str(prev))
ok('operador sem gravação por paragem: «sem_dados»', r['estado'] == 'sem_dados')
print(f'{falhas} FALHA(S)' if falhas else 'Tudo certo')
sys.exit(1 if falhas else 0)
