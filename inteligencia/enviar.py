#!/usr/bin/env python3
"""PAROU - inteligência: envia o resumo de cada dia (números por operador, as linhas piores, serviço e extras) para o
painel privado (Supabase, esquema intel, só o servidor escreve com a chave das estatísticas). O detalhe todo
(paragens, viagens, transbordos) fica só no servidor. Envia os dias calculados que ainda não foram enviados.
Uso: enviar.py            (precisa de ESTAT_CHAVE no ambiente, vinda de /etc/estatisticas.env)"""
import json, os, sqlite3, sys, urllib.request

SAIDA = os.environ.get('PAROU_INTELIGENCIA', '/var/lib/parou-inteligencia')
URL = 'https://hvvvswhwcpavucwrvlsf.supabase.co/rest/v1/rpc/intel_receber'
APIKEY = 'sb_publishable_aGAxV-VSm1YIjgd-sXWDgQ_dJkhYFpa'
CHAVE = os.environ.get('ESTAT_CHAVE', '')
PIORES = 25


def resumo_dia(c, dia):
    q = lambda s, *a: c.execute(s, a).fetchall()
    ops = {}
    for op, p, v, s in q("SELECT operador, SUM(programadas), SUM(vistas), SUM(sem_rasto) FROM fantasmas WHERE dia = ? GROUP BY 1", dia):
        ops.setdefault(op, {}).update(programadas=p, vistas=v, sem_rasto=s)
    for row in q("SELECT operador, n, mediana_min, p90_min, adiantado_pct, a_horas_pct, atrasado_pct, muito_atrasado_pct "
                 "FROM pontualidade WHERE dia = ? AND linha = '*' AND hora = -1", dia):
        ops.setdefault(row[0], {}).update(dict(zip(('passagens', 'mediana_min', 'p90_min', 'adiantado_pct', 'a_horas_pct',
                                                     'atrasado_pct', 'muito_atrasado_pct'), row[1:])))
    for op, e in q("SELECT operador, SUM(espera_a_mais_min * pares) / SUM(pares) FROM espera WHERE dia = ? AND hora = -1 GROUP BY 1", dia):
        ops.setdefault(op, {})['espera_a_mais_min'] = round(e, 2) if e is not None else None
    for op, p, k in q("SELECT operador, SUM(pares), SUM(colados) FROM colados WHERE dia = ? GROUP BY 1", dia):
        ops.setdefault(op, {}).update(pares_colados=p, colados=k)
    for op, t, k in q("SELECT operador, SUM(tentativas), SUM(conseguidas) FROM ligacoes WHERE dia = ? GROUP BY 1", dia):
        ops.setdefault(op, {}).update(ligacoes_tentativas=t, ligacoes_conseguidas=k)
    for op, m in q("SELECT operador, MAX(max_em_servico) FROM frota WHERE dia = ? GROUP BY 1", dia):
        ops.setdefault(op, {})['frota_max'] = m
    for op, km, h in q("SELECT operador, SUM(km), SUM(horas) FROM velocidade WHERE dia = ? GROUP BY 1", dia):
        if h:
            ops.setdefault(op, {})['velocidade_kmh'] = round(km / h, 1)
    for op, m in q("SELECT operador, minutos_gravados FROM gravacao WHERE dia = ?", dia):
        ops.setdefault(op, {})['minutos_gravados'] = m
    for op, n in q("SELECT operador, COUNT(*) FROM sem_tempo_real WHERE dia = ? GROUP BY 1", dia):
        ops.setdefault(op, {})['linhas_sem_tempo_real'] = n
    linhas = {}
    for op, l, p, s in q("SELECT operador, linha, programadas, sem_rasto FROM fantasmas WHERE dia = ? AND programadas >= 10 "
                         "ORDER BY 1.0 * sem_rasto / programadas DESC", dia):
        linhas[(op, l)] = {'operador': op, 'linha': l, 'programadas': p, 'sem_rasto': s}
    for op, l, n, ah, at, p90 in q("SELECT operador, linha, n, a_horas_pct, atrasado_pct, p90_min FROM pontualidade "
                                   "WHERE dia = ? AND hora = -1 AND linha != '*' AND n >= 30", dia):
        linhas.setdefault((op, l), {'operador': op, 'linha': l}).update(passagens=n, a_horas_pct=ah, atrasado_pct=at, p90_min=p90)
    for op, l, e in q("SELECT operador, linha, espera_a_mais_min FROM espera WHERE dia = ? AND hora = -1", dia):
        linhas.setdefault((op, l), {'operador': op, 'linha': l})['espera_a_mais_min'] = e
    # só as piores de cada operador (por linhas sem rasto, atraso e espera a mais), para o painel caber no plano gratuito
    escolhidas = set()
    por_op = {}
    for (op, l), d in linhas.items():
        por_op.setdefault(op, []).append(d)
    for op, v in por_op.items():
        for chave in (lambda d: (d.get('sem_rasto') or 0) / max(1, d.get('programadas') or 1),
                      lambda d: d.get('atrasado_pct') or 0, lambda d: d.get('espera_a_mais_min') or 0):
            for d in sorted(v, key=chave, reverse=True)[:PIORES]:
                escolhidas.add((op, d['linha']))
    servico = [dict(zip(('feed', 'linhas', 'viagens', 'viagens_7d_antes', 'viagens_28d_antes'), r))
               for r in q("SELECT feed, linhas, viagens, viagens_7d_antes, viagens_28d_antes FROM servico WHERE dia = ?", dia)]
    extra = []
    for s, la, lb, t, k in q("SELECT paragem, linha_chegada, linha_partida, tentativas, conseguidas FROM ligacoes "
                             "WHERE dia = ? AND tentativas >= 8 ORDER BY 1.0 * conseguidas / tentativas LIMIT 30", dia):
        extra.append({'tipo': 'ligacao_pior', 'chave': f'{s}|{la}|{lb}', 'dados': {'paragem': s, 'de': la, 'para': lb, 'tentativas': t, 'conseguidas': k}})
    # procura não servida: só pares com 3 pedidos ou mais (nunca o pedido de uma pessoa sozinha)
    for o, d, n, sem, mm, kmm, hs in q("SELECT origem, destino, pedidos, sem_transporte, media_min, km_medio, horas FROM procura "
                                       "WHERE dia = ? AND pedidos >= 3 ORDER BY 1.0 * sem_transporte / pedidos DESC, "
                                       "COALESCE(media_min / NULLIF(km_medio, 0), 999) DESC LIMIT 40", dia):
        extra.append({'tipo': 'procura', 'chave': f'{o}>{d}', 'dados': {'origem': o, 'destino': d, 'pedidos': n, 'sem_transporte': sem,
                                                                           'media_min': mm, 'km': kmm, 'horas': hs}})
    for i, a, op, t in q("SELECT dia, aviso, operador, titulo FROM greves WHERE dia = ?", dia):
        extra.append({'tipo': 'greve', 'chave': a, 'dados': {'operador': op, 'titulo': t}})
    for i, id_, s, l, h, n, g in q("SELECT * FROM relatos WHERE dia = ?", dia):
        extra.append({'tipo': 'relato', 'chave': str(id_), 'dados': {'paragem': s, 'linha': l, 'hora': h, 'gps': g}})
    return {'dia': dia, 'operadores': [dict(operador=k, **v) for k, v in ops.items()],
            'linhas': [linhas[k] for k in escolhidas], 'servico': servico, 'extra': extra}


def main():
    if not CHAVE:
        print('sem ESTAT_CHAVE: nada enviado'); return
    c = sqlite3.connect(os.path.join(SAIDA, 'inteligencia.db'), timeout=60)
    c.execute('CREATE TABLE IF NOT EXISTS enviados (dia TEXT PRIMARY KEY, feito TEXT)')
    por_enviar = [d for (d,) in c.execute(
        "SELECT dia FROM calculos WHERE dia NOT IN (SELECT dia FROM enviados) "
        "OR feito > (SELECT feito FROM enviados e WHERE e.dia = calculos.dia) ORDER BY dia")]
    for dia in por_enviar:
        corpo = json.dumps({'d': resumo_dia(c, dia)}, ensure_ascii=False).encode()
        req = urllib.request.Request(URL, data=corpo, method='POST', headers={
            'apikey': APIKEY, 'Content-Type': 'application/json', 'X-Estat-Chave': CHAVE, 'User-Agent': 'PAROU-servidor'})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                n = r.read().decode()
            feito = c.execute('SELECT feito FROM calculos WHERE dia = ?', (dia,)).fetchone()[0]
            c.execute('INSERT OR REPLACE INTO enviados VALUES (?, ?)', (dia, feito))
            c.commit()
            print(dia, 'enviado', n, 'linhas')
        except Exception as e:
            print(dia, 'falhou', str(e)[:200], file=sys.stderr)
    c.close()


if __name__ == '__main__':
    main()
