#!/usr/bin/env python3
"""PAROU - inteligência: onde os transportes falham mais (linhas, concelhos, operadores), com os dias já calculados.

Privado: escreve só em /var/lib/parou-inteligencia/ranking (JSON e CSV) e na tabela ranking da base privada. Nunca vai para
o site nem para o GitHub. Junta as últimas 4 semanas; cada número leva o tamanho da amostra e só entra com amostra que chegue.

Medidas (todas por comparação com o horário oficial publicado):
  a_horas     % de passagens entre 1 min adiantado e 5 min atrasado
  atrasado    % com mais de 5 min; muito_atrasado, mais de 10 min; adiantado, mais de 1 min antes da hora
  sem_rasto   % de viagens do horário que nunca apareceram no tempo real. NÃO é o mesmo que «não se realizou»: o
              autocarro pode ter andado sem GPS. Fora da Carris Metropolitana é frequente.
  espera      minutos de espera a mais do que o horário promete, nas linhas com intervalo até 15 min
  ligacoes    % de transbordos (2 a 12 min de folga) que se perdem
Nota («falha», 0 a 100): lugar da linha entre as linhas do mesmo operador em cada medida, com pesos (a_horas 50, muito atrasado 20,
adiantado 15, espera 15). Compara dentro do operador porque as fontes medem de maneira diferente. sem_rasto fica à parte.
STCP: só 40 paragens de referência, por isso não entra nos concelhos.
Uso: ranking.py [dias]      (28 por omissão; o timer corre-o depois do calcular.py)
"""
import collections, csv, gzip, json, os, sqlite3, sys
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

SAIDA = os.environ.get('PAROU_INTELIGENCIA', '/var/lib/parou-inteligencia')
AQUI = os.path.dirname(os.path.abspath(__file__))
NOMES = {'carris_metropolitana': 'Carris Metropolitana', 'unir': 'UNIR', 'tub_braga': 'TUB (Braga)', 'stcp': 'STCP', 'carris': 'Carris'}
MIN_PASSAGENS = int(os.environ.get('RANK_MIN_N', 600))   # por linha, nas 4 semanas
MIN_DIAS = int(os.environ.get('RANK_MIN_DIAS', 8))


def dia_util(iso):
    """Segunda a sexta sem feriados nacionais (nos feriados anda o horário de domingo: contá-los como dia útil enganava)."""
    d = date.fromisoformat(iso)
    if d.weekday() > 4 or (d.month, d.day) in {(1, 1), (4, 25), (5, 1), (6, 10), (8, 15), (10, 5), (11, 1), (12, 1), (12, 8), (12, 25)}:
        return False
    a, b, c = d.year % 19, d.year // 100, d.year % 100
    g = (b - (b + 8) // 25 + 1) // 3
    h = (19 * a + b - b // 4 - g + 15) % 30
    l = (32 + 2 * (b % 4) + 2 * (c // 4) - h - c % 4) % 7
    m = (a + 11 * h + 22 * l) // 451
    mes, resto = divmod(h + l - 7 * m + 114, 31)
    return (d - date(d.year, mes, resto + 1)).days not in (-2, 60)   # Sexta-feira Santa e Corpo de Deus


def media(linhas, i, peso=0):
    """Média pesada pela amostra, sem os vazios."""
    n = sum(x[peso] for x in linhas if x[i] is not None)
    return round(sum(x[i] * x[peso] for x in linhas if x[i] is not None) / n, 1) if n else None


def lugares(valores):
    """valor -> 0 (o melhor do grupo) a 1 (o pior); os iguais ficam com o mesmo lugar."""
    v = sorted(valores)
    n = len(v)
    pos = collections.defaultdict(list)
    for i, x in enumerate(v):
        pos[x].append(i)
    return {x: (sum(p) / len(p)) / (n - 1) if n > 1 else 0.0 for x, p in pos.items()}


def calcular(con, dias=28, hoje=None):
    q = lambda s, *a: con.execute(s, a).fetchall()
    fim = hoje or q("SELECT MAX(dia) FROM calculos")[0][0]
    ini = (date.fromisoformat(fim) - timedelta(days=dias - 1)).isoformat()
    # Dias úteis à parte: comparar uma linha que só anda à semana com outra que anda ao domingo enganava
    uteis = {d for (d,) in q("SELECT dia FROM calculos WHERE dia BETWEEN ? AND ?", ini, fim) if dia_util(d)}
    linhas = collections.defaultdict(list)
    for dia, op, l, n, a_h, atr, mt, ad in q("SELECT dia, operador, linha, n, a_horas_pct, atrasado_pct, muito_atrasado_pct, adiantado_pct "
                                            "FROM pontualidade WHERE hora = -1 AND dia BETWEEN ? AND ?", ini, fim):
        if dia in uteis:
            linhas[(op, l)].append((n, a_h, atr, mt, ad))
    ponta = collections.defaultdict(list)
    for dia, op, l, n, a_h in q("SELECT dia, operador, linha, n, a_horas_pct FROM pontualidade WHERE hora IN (17, 18, 19) AND dia BETWEEN ? AND ?", ini, fim):
        if dia in uteis:
            ponta[(op, l)].append((n, a_h))
    # Tudo só com dias úteis: até 22/12/2026 as viagens sem rasto, a espera e as ligações juntavam também os fins de semana
    so = "dia IN (" + ",".join("'" + d + "'" for d in sorted(uteis)) + ")"
    rasto = {(o, l): (p, s) for o, l, p, s in q(f"SELECT operador, linha, SUM(programadas), SUM(sem_rasto) FROM fantasmas WHERE {so} GROUP BY 1, 2")}
    esp = {(o, l): e for o, l, e in q(f"SELECT operador, linha, SUM(espera_a_mais_min * pares) / SUM(pares) FROM espera WHERE hora = -1 AND {so} GROUP BY 1, 2")}
    lig = {(o, l): (t, c) for o, l, t, c in q(f"SELECT operador, linha_chegada, SUM(tentativas), SUM(conseguidas) FROM ligacoes WHERE {so} GROUP BY 1, 2")}

    out_l, out_o = [], []
    for (op, l), v in linhas.items():
        n = sum(x[0] for x in v)
        r = {'operador': op, 'linha': l, 'dias': len(v), 'passagens': n, 'a_horas_pct': media(v, 1), 'atrasado_pct': media(v, 2),
             'muito_atrasado_pct': media(v, 3), 'adiantado_pct': media(v, 4),
             'a_horas_17_20h_pct': media(ponta[(op, l)], 1) if sum(x[0] for x in ponta[(op, l)]) >= 100 else None,
             'espera_a_mais_min': round(esp[(op, l)], 1) if esp.get((op, l)) is not None else None}
        p, s = rasto.get((op, l), (0, 0)) if l != '*' else (sum(x[0] for (o, _), x in rasto.items() if o == op), sum(x[1] for (o, _), x in rasto.items() if o == op))
        r['viagens'], r['sem_rasto_pct'] = p, round(100 * s / p, 1) if p else None
        t, c = lig.get((op, l), (0, 0)) if l != '*' else (sum(x[0] for (o, _), x in lig.items() if o == op), sum(x[1] for (o, _), x in lig.items() if o == op))
        r['ligacoes_perdidas_pct'] = round(100 * (t - c) / t, 1) if t >= 100 else None
        if l == '*':
            r['nome'] = NOMES.get(op, op); out_o.append(r)
        elif n >= MIN_PASSAGENS and len(v) >= min(MIN_DIAS, max(1, len(uteis) // 2)):
            out_l.append(r)
    pesos = (('a_horas_pct', 50, -1), ('muito_atrasado_pct', 20, 1), ('adiantado_pct', 15, 1), ('espera_a_mais_min', 15, 1))
    por_op = collections.defaultdict(list)
    for r in out_l:
        por_op[r['operador']].append(r)
    for rs in por_op.values():
        for r in rs:
            r['_s'] = r['_p'] = 0
        for campo, peso, sinal in pesos:
            com = [r for r in rs if r[campo] is not None]
            lug = lugares([sinal * r[campo] for r in com])
            for r in com:
                r['_s'] += peso * lug[sinal * r[campo]]; r['_p'] += peso
        for r in rs:
            r['falha'] = round(100 * r.pop('_s') / r.pop('_p'))
    out_l.sort(key=lambda r: (-r['falha'], r['a_horas_pct']))

    # Concelhos, pelas paragens
    out_c = []
    try:
        mapa = json.loads(gzip.open(os.path.join(AQUI, 'concelhos-paragens.json.gz')).read())
        onde = {(op, s): c for op, m in mapa.items() for c, ss in m.items() for s in ss}
    except OSError:
        onde = {}
    zonas = collections.defaultdict(list)
    for dia, op, s, n, ad, a_h, atr in q("SELECT dia, operador, paragem, n, adiantado_pct, a_horas_pct, atrasado_pct FROM pontualidade_paragem WHERE dia BETWEEN ? AND ?", ini, fim):
        if op != 'stcp' and dia in uteis and (op, s) in onde:
            zonas[(onde[(op, s)], op)].append((n, a_h, atr, ad, s))
    for (c, op), v in zonas.items():
        n = sum(x[0] for x in v)
        if n >= 3000:
            out_c.append({'concelho': c, 'operador': op, 'paragens': len({x[4] for x in v}), 'passagens': n,
                          'a_horas_pct': media(v, 1), 'atrasado_pct': media(v, 2), 'adiantado_pct': media(v, 3)})
    out_c.sort(key=lambda r: r['a_horas_pct'])

    # Horas do dia, por operador (dias úteis)
    horas = collections.defaultdict(list)
    for dia, op, h, n, a_h, atr in q("SELECT dia, operador, hora, n, a_horas_pct, atrasado_pct FROM pontualidade WHERE linha = '*' AND hora >= 0 AND dia BETWEEN ? AND ?", ini, fim):
        if dia in uteis:
            horas[(op, h)].append((n, a_h, atr))
    out_h = [{'operador': o, 'hora': h, 'passagens': sum(x[0] for x in v), 'a_horas_pct': media(v, 1), 'atrasado_pct': media(v, 2)} for (o, h), v in sorted(horas.items())]
    return {'de': ini, 'ate': fim, 'dias_uteis': len(uteis), 'feito': datetime.now(ZoneInfo('Europe/Lisbon')).isoformat(timespec='seconds'),
            'operadores': sorted(out_o, key=lambda r: r['a_horas_pct']), 'linhas': out_l, 'concelhos': out_c, 'horas': out_h}


def fiabilidade(con, dias=28):
    """Para o planeador da app: por linha, dias úteis ou fim de semana e parte do dia, [passagens, % a horas, % atrasado, atraso que 1 em
    cada 10 ultrapassa]. Só com 200 passagens ou mais. A app mostra-o a toda a gente desde 22/12/2026."""
    fim = con.execute('SELECT MAX(dia) FROM calculos').fetchone()[0]
    ini = (date.fromisoformat(fim) - timedelta(days=dias - 1)).isoformat()
    banda = lambda h: 'm' if 6 <= h < 10 else 'd' if 10 <= h < 16 else 't' if 16 <= h < 20 else 'n'
    x = collections.defaultdict(list)
    for dia, op, l, h, n, a, atr, p90 in con.execute("SELECT dia, operador, linha, hora, n, a_horas_pct, atrasado_pct, p90_min FROM pontualidade WHERE hora >= 0 AND linha <> '*' AND dia BETWEEN ? AND ?", (ini, fim)):
        x[f"{op}|{l}|{'u' if dia_util(dia) else 'f'}{banda(h)}"].append((n, a, atr, p90))
    return {'ate': fim, 'linhas': {k: [sum(y[0] for y in v), media(v, 1), media(v, 2), media(v, 3)] for k, v in x.items() if sum(y[0] for y in v) >= 200}}


def main():
    dias = int(sys.argv[1]) if len(sys.argv) > 1 else 28
    con = sqlite3.connect(os.path.join(SAIDA, 'inteligencia.db'), timeout=60)
    r = calcular(con, dias)
    pasta = os.path.join(SAIDA, 'ranking')
    os.makedirs(pasta, mode=0o700, exist_ok=True)
    def gravar(nome, corpo):
        with open(os.path.join(pasta, nome + '.tmp'), 'w', encoding='utf8', newline='') as f:
            corpo(f)
        os.chmod(os.path.join(pasta, nome + '.tmp'), 0o600)
        os.replace(os.path.join(pasta, nome + '.tmp'), os.path.join(pasta, nome))
    gravar(f"{r['ate']}.json", lambda f: json.dump(r, f, ensure_ascii=False))
    gravar('ultimo.json', lambda f: json.dump(r, f, ensure_ascii=False))
    fi = fiabilidade(con, dias)
    gravar('fiabilidade.json', lambda f: json.dump(fi, f, ensure_ascii=False, separators=(',', ':')))
    for t in ('operadores', 'linhas', 'concelhos', 'horas'):
        if r[t]:
            def tabela(f, rows=r[t]):
                w = csv.DictWriter(f, fieldnames=list(rows[0]), extrasaction='ignore', delimiter=';'); w.writeheader(); w.writerows(rows)
            gravar(t + '.csv', tabela)
    # A evolução: uma linha por semana e por linha de autocarro, para se ver o que melhora e o que piora
    con.executescript("CREATE TABLE IF NOT EXISTS ranking (ate TEXT, operador TEXT, linha TEXT, lugar INTEGER, falha INTEGER, a_horas_pct REAL, "
                      "atrasado_pct REAL, sem_rasto_pct REAL, passagens INTEGER, PRIMARY KEY (ate, operador, linha)) WITHOUT ROWID;")
    if date.fromisoformat(r['ate']).weekday() == 6 or not con.execute('SELECT 1 FROM ranking LIMIT 1').fetchone():
        con.executemany('INSERT OR REPLACE INTO ranking VALUES (?,?,?,?,?,?,?,?,?)', [
            (r['ate'], x['operador'], x['linha'], i + 1, x['falha'], x['a_horas_pct'], x['atrasado_pct'], x['sem_rasto_pct'], x['passagens'])
            for i, x in enumerate(r['linhas'])])
        con.commit()
    con.close()
    print(f"ranking {r['de']} a {r['ate']}: {len(r['linhas'])} linhas, {len(r['concelhos'])} concelhos-operador")


if __name__ == '__main__':
    main()
