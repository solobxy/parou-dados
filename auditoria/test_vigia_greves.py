from datetime import date
import vigia_greves as v

H = date(2026, 12, 25)
P = date(2026, 12, 14)
MP = [('Metro do Porto para na passagem de ano: maquinistas em greve total de 31 de dezembro a 2 de janeiro', 'observador', P),
      ('Maquinistas convocam greve total no Metro do Porto no período da passagem de ano', 'lusa', P),
      ('Greve no Metro do Porto de 31 de dezembro a 9 de janeiro', 'porto secreto', date(2026, 12, 15))]
assert v.anunciadas(MP, H) == {('Metro do Porto', date(2026, 12, 31)): {'observador', 'lusa', 'porto secreto'}}
assert v.anunciadas(MP[:2], H) == {}, 'dois jornais não chegam'
assert v.anunciadas(MP + [('Greve no Metro do Porto desconvocada', 'jn', date(2026, 12, 24))], H) == {}, 'desconvocada depois'
assert v.datas('CP com perturbações até 1 de janeiro', P) == set()
assert v.datas('Greve a 27 e 28 de dezembro', P) == {date(2026, 12, 27), date(2026, 12, 28)}
A = {'tipo': 'greve', 'status': 'Futuro', 'operador': 'Metro do Porto', 'start_datetime': '2026-12-31T00:00:00.000Z', 'end_datetime': '2027-01-09T23:59:59.999Z'}
assert v.tem_na_app([A], 'Metro do Porto', date(2026, 12, 31))
assert not v.tem_na_app([A], 'Metro de Lisboa', date(2026, 12, 31))
assert not v.tem_na_app([{**A, 'status': 'Cancelado'}], 'Metro do Porto', date(2026, 12, 31))
N = {'tipo': 'greve', 'status': 'Futuro', 'operador': 'CP', 'source': 'Notícia — Diário de Notícias', 'published_datetime': '2026-12-30T18:16:05.000Z',
     'título': 'Comboios parados na passagem do ano', 'descrição': 'A greve na CP, que entre os dias 17 e 23 deste mês afetou a circulação, volta até às 06:00 de 01 de janeiro.'}
def g(ini, fim, **o): return {**N, 'start_datetime': ini, 'end_datetime': fim, **o}
assert len(v.a_mais([g('2027-01-17T00:00:00.000Z', '2027-01-17T23:59:59.999Z')])) == 1, 'dia que a notícia não diz'
assert len(v.a_mais([g('2027-01-09T00:00:00.000Z', '2027-01-09T04:00:00.000Z', descrição='greve parcial até às 04:00 de 09 de janeiro')])) == 1, 'só a madrugada do fim'
assert v.a_mais([g('2026-12-31T00:00:00.000Z', '2027-01-01T06:00:00.000Z')]) == []
assert v.a_mais([g('2027-01-17T00:00:00.000Z', '2027-01-17T23:59:59.999Z', título='Greve na CP a 17 e 18 de janeiro')]) == []
assert v.a_mais([g('2027-01-17T00:00:00.000Z', '2027-01-17T23:59:59.999Z', source='CP — avisos oficiais')]) == [], 'as oficiais não se discutem'
assert v.a_mais([g('2027-01-17T00:00:00.000Z', '2027-01-17T23:59:59.999Z', status='Terminado')]) == []
print('OK')
