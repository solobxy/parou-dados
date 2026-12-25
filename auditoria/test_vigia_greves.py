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
print('OK')
