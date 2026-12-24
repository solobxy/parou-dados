"""Barreira antes de publicar a base de moradas: se faltar uma parte do país ou uma morada conhecida, pára."""
import sqlite3, sys
c = sqlite3.connect(sys.argv[1])
um = lambda q, *a: c.execute(q, a).fetchone()[0]
m = dict(c.execute('SELECT chave, valor FROM meta'))
erros = []
def exigir(nome, valor, minimo):
    print(f'{nome}: {valor}')
    if valor < minimo: erros.append(f'{nome}: {valor}, menos do que {minimo}')
exigir('ruas', int(m['ruas']), 460_000)
exigir('portas', int(m['portas']), 2_500_000)
exigir('códigos postais', int(m['cps']), 190_000)
exigir('concelhos (Lagoa e Calheta existem duas vezes)', um('SELECT count(DISTINCT concelho) FROM ruas'), 306)
exigir('menor concelho (ruas)', um('SELECT min(n) FROM (SELECT count(*) AS n FROM ruas GROUP BY concelho)'), 25)
exigir('Açores (ruas)', um('SELECT count(*) FROM ruas WHERE lon < -24'), 5_000)
exigir('Madeira (ruas)', um('SELECT count(*) FROM ruas WHERE lon BETWEEN -18 AND -16'), 4_000)
fora = um('SELECT count(*) FROM ruas WHERE NOT (lat BETWEEN 32 AND 42.3 AND lon BETWEEN -31.5 AND -6)')
if fora > 20: erros.append(f'{fora} ruas fora de Portugal')
for nome, conc in [('Rua das Cangostas', 'Gondomar'), ('Avenida da Liberdade', 'Lisboa'), ('Rua de Santa Catarina', 'Porto'), ('Rua da Carreira', 'Funchal'), ('Avenida Infante Dom Henrique', 'Ponta Delgada')]:
    if not um('SELECT count(*) FROM ruas WHERE nome = ? AND concelho = ?', nome, conc): erros.append(f'falta {nome}, {conc}')
print('\n'.join(erros) or 'Tudo certo'); sys.exit(bool(erros))
