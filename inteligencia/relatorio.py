#!/usr/bin/env python3
"""PAROU - relatório independente de desempenho de um operador, pronto a enviar a uma autoridade de transportes, câmara ou jornal.

Lê a última lista privada (ranking/ultimo.json, feita por ranking.py) e os nomes das linhas na base de horários; escreve uma página
HTML em A4 (imprime-se para PDF). Fica privado, em /var/lib/parou-inteligencia/relatorios. Nunca vai para o GitHub nem para o site.
Porque existe: a 2/9/2026 a AMT concluiu que a maioria das autoridades de transportes não tem forma própria de verificar o que os
operadores fazem e depende de relatórios feitos por eles. A PAROU mede todos os dias, sem depender de ninguém.
Uso: relatorio.py <operador> [ficheiro.json] [saida.html]     (operador: unir, carris_metropolitana, tub_braga, carris)
"""
import html, json, os, sqlite3, sys
from datetime import date

SAIDA = os.environ.get('PAROU_INTELIGENCIA', '/var/lib/parou-inteligencia')
GTFS = os.environ.get('PAROU_GTFS', '/var/lib/parou/gtfs.db')
FEED = {'unir': 'unir', 'carris_metropolitana': 'carris_metropolitana', 'tub_braga': 'tub_braga', 'carris': 'carris', 'stcp': 'stcp'}
QUEM = {'unir': 'Rede UNIR, Área Metropolitana do Porto', 'carris_metropolitana': 'Carris Metropolitana, Área Metropolitana de Lisboa',
        'tub_braga': 'TUB, Braga', 'carris': 'Carris, Lisboa'}
MESES = 'janeiro fevereiro março abril maio junho julho agosto setembro outubro novembro dezembro'.split()
E = html.escape


def pt(x, casas=0):
    if x is None:
        return '–'
    s = f'{x:,.{casas}f}'
    return s.replace(',', ' ').replace('.', ',')


def dia(iso, ano=True):
    d = date.fromisoformat(iso)
    return f'{d.day} de {MESES[d.month - 1]}' + (f' de {d.year}' if ano else '')


def bonito(n):
    """«PRAÇA CONDE DE AGROLONGO» → «Praça Conde de Agrolongo»"""
    if n != n.upper():
        return n
    return ' '.join(p.lower() if p.lower() in ('de', 'da', 'do', 'das', 'dos', 'e') else p if p in ('CF', 'EB', 'E.LECLERC', 'II', 'III', 'IV') else p[:1] + p[1:].lower() for p in n.split())


def barras(linhas, maximo, destaque=0, larga=False):
    """[(nome, valor, nota)]: barras horizontais com o número escrito; as primeiras `destaque` a laranja."""
    out = []
    for i, (nome, v, nota) in enumerate(linhas):
        out.append(f'<div class="b"><span class="bn">{E(nome)}</span><span class="bt"><i class="{"d" if i < destaque else ""}" style="width:{100 * v / maximo:.1f}%"></i></span>'
                   f'<b>{pt(v)}%</b><small>{E(nota)}</small></div>')
    return f'<div class="bs{" lg" if larga else ""}">' + ''.join(out) + '</div>'


def horas_svg(hs):
    """Percentagem a horas por hora do dia (5 h às 24 h)."""
    hs = [h for h in hs if 6 <= h['hora'] <= 23 and h['passagens'] >= 500]
    w, a, base = 680, 200, 172
    topo = max(h['a_horas_pct'] for h in hs)
    lw = w / max(1, len(hs))
    pior = min(hs, key=lambda h: h['a_horas_pct'])
    s = [f'<svg viewBox="0 0 {w} {a}" role="img" aria-label="Percentagem de passagens a horas por hora do dia">']
    for i, h in enumerate(hs):
        alt = h['a_horas_pct'] / topo * 145
        s.append(f'<rect x="{i * lw + 3:.1f}" y="{base - alt:.1f}" width="{lw - 6:.1f}" height="{alt:.1f}" rx="3" fill="{"#FF6B1A" if h is pior else "#111111"}"/>'
                 f'<text x="{i * lw + lw / 2:.1f}" y="{base - alt - 5:.1f}" text-anchor="middle" font-size="10.5" font-weight="700">{pt(h["a_horas_pct"])}</text>'
                 f'<text x="{i * lw + lw / 2:.1f}" y="{base + 15}" text-anchor="middle" font-size="10.5" fill="#5C5C5C">{h["hora"]}h</text>')
    return ''.join(s) + '</svg>', pior


CSS = """
@page{size:A4;margin:16mm 15mm}*{box-sizing:border-box}body{margin:0;font:11pt/1.5 "Plus Jakarta Sans","Helvetica Neue",Arial,sans-serif;color:#111}
main{max-width:180mm;margin:0 auto}h1{font-size:25pt;line-height:1.12;letter-spacing:-.02em;margin:4mm 0 3mm}h2{font-size:14.5pt;letter-spacing:-.01em;margin:9mm 0 2.5mm;break-after:avoid}
p{margin:0 0 3mm;max-width:165mm}.m{color:#5C5C5C}.marca{font-weight:800;letter-spacing:.05em;font-size:13pt}.marca i{display:inline-block;width:8px;height:8px;border-radius:50%;background:#FF6B1A;margin-right:7px}
.n{display:grid;grid-template-columns:repeat(4,1fr);gap:3mm;margin:6mm 0}.n div{background:#F4F4F2;border-radius:3mm;padding:3.5mm}.n b{display:block;font-size:20pt;line-height:1.1;letter-spacing:-.02em}.n span{font-size:9.5pt;color:#444;line-height:1.35;display:block;margin-top:1mm}
.b{display:grid;grid-template-columns:44mm 1fr 13mm 34mm;gap:3mm;align-items:center;padding:.55mm 0;break-inside:avoid;font-size:10pt}.bt{background:#F4F4F2;border-radius:2mm;height:4.2mm;display:block;overflow:hidden}.bt i{display:block;height:100%;background:#111;border-radius:2mm}.bt i.d{background:#FF6B1A}.lg .b{grid-template-columns:72mm 1fr 13mm 26mm}.lg .bn{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.b b{text-align:right}.b small{color:#5C5C5C;font-size:9pt}
table{width:100%;border-collapse:collapse;font-size:9.5pt}th{text-align:left;font-weight:600;color:#5C5C5C;border-bottom:1.5px solid #111;padding:1.5mm 2mm 1.5mm 0;vertical-align:bottom;line-height:1.25}td{border-bottom:1px solid #E6E6E3;padding:1.6mm 2mm 1.6mm 0;vertical-align:top}tr{break-inside:avoid}.r{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}td:first-child{font-weight:700;white-space:nowrap}
.c{border-left:3px solid #FF6B1A;padding-left:4mm;margin:4mm 0}ul{margin:0 0 3mm;padding-left:5mm}li{margin-bottom:1.5mm}.j{break-inside:avoid}.pq{font-size:9.5pt;color:#333}.nova{break-before:page}
"""


CC = 'licença <a href="https://creativecommons.org/licenses/by/4.0/deed.pt">CC BY 4.0</a>'
# A licença obriga a indicar a fonte e a dizer que os dados foram tratados
FONTES = {
    'unir': 'horários e tempo real da rede UNIR (Transportes Metropolitanos do Porto), ' + CC,
    'carris_metropolitana': 'horários e tempo real da Carris Metropolitana (Transportes Metropolitanos de Lisboa), ' + CC,
    'tub_braga': 'horários e tempo real dos Transportes Urbanos de Braga (TUB), ' + CC,
    'stcp': 'horários e tempo real da STCP, ' + CC,
}


def fazer(r, op, nomes):
    o = next(x for x in r['operadores'] if x['operador'] == op)
    linhas = [x for x in r['linhas'] if x['operador'] == op]
    conc = [x for x in r['concelhos'] if x['operador'] == op]
    svg, pior_h = horas_svg([h for h in r['horas'] if h['operador'] == op])
    nome = lambda l: nomes.get(l, '')
    por_rasto = sorted([x for x in linhas if (x['viagens'] or 0) >= 400 and x['sem_rasto_pct'] is not None], key=lambda x: -x['sem_rasto_pct'])
    abaixo = sum(1 for x in linhas if x['a_horas_pct'] < 50)
    ponta = [h for h in r['horas'] if h['operador'] == op and h['hora'] in (17, 18, 19)]
    p_ponta = sum(h['a_horas_pct'] * h['passagens'] for h in ponta) / sum(h['passagens'] for h in ponta)
    tabela = lambda ls: ('<table><tr><th>Linha</th><th>Percurso</th><th class="r">A horas</th><th class="r">Atraso acima<br>de 10 min</th><th class="r">Adiantado</th><th class="r">A horas,<br>17h–20h</th><th class="r">Passagens<br>medidas</th></tr>' + ''.join(
        f'<tr><td>{E(x["linha"])}</td><td>{E(nome(x["linha"]))}</td><td class="r"><b>{pt(x["a_horas_pct"])}%</b></td><td class="r">{pt(x["muito_atrasado_pct"])}%</td><td class="r">{pt(x["adiantado_pct"])}%</td><td class="r">{pt(x["a_horas_17_20h_pct"])}{"%" if x["a_horas_17_20h_pct"] is not None else ""}</td><td class="r">{pt(x["passagens"])}</td></tr>' for x in ls) + '</table>')
    c0 = conc[0] if conc else None
    extra = ''
    if op == 'unir':
        g = [x for x in linhas if x['linha'].startswith('9') and x['viagens']]
        o_ = [x for x in linhas if not x['linha'].startswith('9') and x['viagens']]
        m = lambda ls: sum(x['sem_rasto_pct'] * x['viagens'] for x in ls) / sum(x['viagens'] for x in ls)
        extra = (f'<p class="c">Nas linhas de Gaia e Espinho (começam por 9) ficaram sem rasto {pt(m(g))}% das viagens; nas restantes, {pt(m(o_))}%. Os dados oficiais de 2025 apontam no mesmo sentido: '
                 '73,1% das viagens cumpridas no lote de Gaia e Espinho e mais de 98% nos outros (Lusa, 29 de maio de 2026).</p>')
    return f"""<!doctype html><html lang="pt-PT"><head><meta charset="utf-8"><title>Desempenho medido: {E(QUEM[op])}</title><style>{CSS}</style></head><body><main>
<div class="marca"><i></i>PAROU</div>
<h1>{pt(o['a_horas_pct'])} em cada 100 passagens foram a horas</h1>
<p class="m">{E(QUEM[op])}. Medição independente de {dia(r['de'], False)} a {dia(r['ate'])}, dias úteis.</p>
<div class="n"><div><b>{pt(o['a_horas_pct'])}%</b><span>das passagens a horas (até 1 min antes ou 5 min depois)</span></div>
<div><b>{pt(p_ponta)}%</b><span>a horas entre as 17h e as 20h</span></div>
<div><b>{pt(o['adiantado_pct'])}%</b><span>passaram mais de 1 min antes da hora</span></div>
<div><b>{pt(o['passagens'])}</b><span>passagens medidas em {r['dias_uteis']} dias úteis</span></div></div>
<h2>O essencial</h2><ul>
<li>A pior hora é às {pior_h['hora']}h: só {pt(pior_h['a_horas_pct'])}% das passagens foram a horas.</li>
{f'<li>{E(c0["concelho"])} é o concelho com menos passagens a horas: {pt(c0["a_horas_pct"])}%.</li>' if len(conc) > 1 else ''}
<li>{abaixo} das {len(linhas)} linhas com amostra suficiente falharam o horário em mais de metade das passagens.</li>
{f'<li>{pt(o["ligacoes_perdidas_pct"])}% dos transbordos com 2 a 12 minutos de folga no horário perderam-se na prática.</li>' if o.get('ligacoes_perdidas_pct') else ''}
{f'<li>{pt(o["sem_rasto_pct"])}% das {pt(o["viagens"])} viagens do horário nunca apareceram no tempo real (não quer dizer que não se fizeram: podem ter andado sem equipamento ligado).</li>' if o.get('sem_rasto_pct') is not None else ''}</ul>
<h2>Ao longo do dia</h2><p class="m">Percentagem de passagens a horas, por hora.</p>{svg}
{'<h2 class="nova">Por concelho</h2><p class="m">Percentagem de passagens a horas nas paragens de cada concelho.</p>' + barras([(c['concelho'], c['a_horas_pct'], pt(c['passagens']) + ' passagens') for c in conc], 100, 3) if len(conc) > 1 else ''}
{f'<h2 class="{"" if len(conc) > 1 else "nova"}">Viagens sem rasto no tempo real</h2><p>São viagens que estão no horário oficial e nunca apareceram nos dados em tempo real, em horas em que a medição estava a funcionar. <b>Não é o mesmo que uma viagem suprimida</b>: o autocarro pode ter circulado com o equipamento desligado ou ligado a outra viagem. É a lista por onde uma fiscalização deve começar.</p>' + extra + barras([(f"{x['linha']} {nome(x['linha'])}"[:200], x['sem_rasto_pct'], pt(x['viagens']) + ' viagens') for x in por_rasto[:6]], 100, 3, True) if por_rasto and op != 'carris_metropolitana' else ''}
<h2 class="{'nova' if len(conc) > 1 or op == 'carris_metropolitana' else ''}">As 20 linhas com mais falhas</h2><p class="m">Ordenadas pela nota de falha, que junta quatro medidas: passagens a horas, atrasos acima de 10 minutos, passagens adiantadas e espera a mais.</p>{tabela(linhas[:20])}
<section class="j"><h2>As 5 linhas que melhor cumprem</h2>{tabela(list(reversed(linhas[-5:])))}</section>
<h2>Como foi medido</h2><div class="pq"><ul>
<li>A PAROU grava, dia e noite, os dados em tempo real que os operadores e as autoridades publicam, e compara cada passagem com o horário oficial publicado para esse dia.</li>
<li>«A horas» é entre 1 minuto antes e 5 minutos depois. Só entram linhas com pelo menos 600 passagens medidas.</li>
<li>Nas paragens intermédias, muitos horários são estimativas do operador: uma parte dos adiantamentos vem daí. A comparação entre linhas e entre horas é mais segura do que o valor isolado de uma paragem.</li>
<li>A medição depende da posição que cada autocarro envia. Falhas de equipamento contam como viagens sem rasto, nunca como atraso.</li>
<li>Nenhum operador pagou, encomendou ou reviu este relatório.</li></ul>
<p>Fonte dos dados: {FONTES[op]}. Tratamento e cálculos da PAROU, que não representa o operador.</p>
<p>Dinis Sousa, PAROU · parou.pt · diniscash@gmail.com</p></div>
</main></body></html>"""


def main():
    op = sys.argv[1]
    r = json.load(open(sys.argv[2] if len(sys.argv) > 2 else os.path.join(SAIDA, 'ranking', 'ultimo.json')))
    nomes = {}
    con = sqlite3.connect(f'file:{GTFS}?mode=ro', uri=True)
    for c, n in con.execute('SELECT route_short_name, route_long_name FROM routes WHERE feed_id = ?', (FEED[op],)):
        n = bonito(' '.join(str(n or '').split()))
        nomes.setdefault(str(c), n[:60] if len(n) <= 60 else n[:57].rsplit(' ', 1)[0] + '…')
    corpo = fazer(r, op, nomes)
    destino = sys.argv[3] if len(sys.argv) > 3 else os.path.join(SAIDA, 'relatorios', f"{op}-{r['ate']}.html")
    os.makedirs(os.path.dirname(destino), mode=0o700, exist_ok=True)
    with open(destino, 'w', encoding='utf8') as f:
        f.write(corpo)
    print(destino)


if __name__ == '__main__':
    main()
