#!/usr/bin/env python3
"""Regras de vigia_avisos.py, sem rede."""
import datetime, sys
import vigia_avisos as V
falhas = 0
def ok(n, c, e=''):
    global falhas
    falhas += 0 if c else 1
    print('OK     ' if c else 'FALHOU ', n, e)
D = datetime.date
A = datetime.datetime(2026, 12, 30, 21)
def aviso(texto, pub, fim='2027-03-12T23:59:59Z', tipo='alteração de percurso'):
    return {'tipo': tipo, 'status': 'Ativo', 'source': 'Operadores — avisos oficiais', 'operador': 'Carris', 'título': 'Alteração de percurso', 'linhas': ['714'], 'descrição': texto, 'published_datetime': pub, 'start_datetime': pub, 'end_datetime': fim}
um = '714, 728, 751 | Alteração de percurso. No dia 12 de dezembro , entre as 8h e as 20h , as carreiras 714 e 728 circulam com percurso alterado. No sentido Restelo, a partir da R. Belém, circulam via:'
ok('corte de um só dia que já passou', len(V.fora_do_prazo([aviso(um, '2026-12-12')], A)) == 1)
ok('o mesmo aviso no próprio dia não é erro', not V.fora_do_prazo([aviso(um, '2026-12-12')], datetime.datetime(2026, 12, 12, 9)))
ok('«até meados de dezembro»', V.ultimo_dia('', 'A partir do dia 10 de novembro e até meados de dezembro , entre as 10h e as 16h30 , a carreira 22B', D(2026, 11, 10)) == D(2026, 12, 31))
ok('«até julho de 2027»', V.ultimo_dia('', 'A partir da manhã do dia 11 de novembro e até julho de 2027 , a carreira 776', D(2026, 11, 11)) == D(2027, 7, 31))
ok('mudança que fica: não se diz que acabou', V.ultimo_dia('', 'A partir do dia 15 de dezembro , a paragem recua 6 metros.', D(2026, 12, 15)) is None)
ok('vários dias: conta o último', V.ultimo_dia('', 'No dia 24 de dezembro e no dia 3 de janeiro, há menos carreiras.', D(2026, 12, 20)) == D(2027, 1, 3))
ok('«até 6 de janeiro» fica para o leitor da app', V.ultimo_dia('', 'No dia 1 de dezembro começa o desvio, até ao dia 6 de janeiro.', D(2026, 12, 1)) is None)
ok('greves não são deste vigia', not V.fora_do_prazo([aviso(um, '2026-12-12', tipo='greve')], A))
sys.exit(1 if falhas else 0)
