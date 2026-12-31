"""Paragens pelo meio das carreiras em PDF (stepp.py): as pontas escritas no nome da carreira e as localidades encostadas ao percurso.
O caso real: a 936 da Ribatejana (Marinhais) aparecia com 5 paragens e o registo do IMT tem 18; a 932 com 3 e o registo tem 12."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import stepp  # noqa: E402

ok = total = 0


def certo(nome, valor):
    global ok, total
    total += 1
    ok += bool(valor)
    print("OK  " if valor else "FALHOU", nome)


certo("pontas na ordem da ida", stepp.pontas_pelo_nome("Marinhais (Rua do Furo) - Marinhais Centro", "ida") == ("Marinhais (Rua do Furo)", "Marinhais Centro"))
certo("pontas ao contrário na volta", stepp.pontas_pelo_nome("Salvaterra de Magos - Cancelas", "volta") == ("Cancelas", "Salvaterra de Magos"))
certo("hífen dentro dos parênteses não conta", stepp.pontas_pelo_nome("A - B (C - D)", "ida") == ("A", "B (C - D)"))
certo("pedaço de carreira não serve", stepp.pontas_pelo_nome("Coruche - Fajarda (Fajarda/Montes Emídios)", "volta") == (None, None))
certo("três terras não serve", stepp.pontas_pelo_nome("A - B - C", "ida") == (None, None))

G = 0.009  # cerca de 1 km
SEQ = [["MARINHAIS - CRUZT.º RUA DO CASAL", 39.0, -8.7], ["MARINHAIS - ELECTRICISTA", 39.0 + G, -8.7], ["MARINHAIS ESCOLAS", 39.0 + 2 * G, -8.7],
       ["MARINHAIS - BOMBAS", 39.0 + 2.5 * G, -8.7], ["MARINHAIS - CAFÉ MANUEL FERNANDES", 39.0 + 3 * G, -8.7]]
CARREIRA = (1003, 936, 1, "Marinhais (Rua do Furo) - Marinhais Centro", "ida", SEQ, frozenset())
ANC = [("Marinhais (R. Furo)", 470), ("Marinhais (Escola)", 475), ("Marinhais (Centro)", 480)]


class Indice:
    def __init__(self, sitios):
        self.s = sitios

    def procurar(self, nome):
        return self.s.get(nome, [])


par, _ = stepp.encaixar_carreira(ANC, CARREIRA)
certo("as duas pontas ficam no princípio e no fim", par.get(0) == 0 and par.get(2) == 4)
ps, _, _, sem = stepp.montar_viagem(ANC, SEQ, par, [], Indice({"Marinhais (Escola)": [(0.9, "Marinhais (Escola)", 39.0 + 2 * G, -8.7002)]}))
certo("entram as 5 paragens registadas", [p[0] for p in ps] == [p[0] for p in SEQ] and not sem)
certo("a hora do PDF fica na paragem certa", [p[3] for p in ps if p[4]] == [470, 475, 480])
certo("as horas nunca andam para trás", [p[3] for p in ps] == sorted(p[3] for p in ps))
ps, *_ = stepp.montar_viagem(ANC, SEQ, par, [], Indice({"Marinhais (Centro)": [(0.9, "x", 39.3, -8.7)]}))
certo("ponta longe da localidade no mapa é recusada", "MARINHAIS - CAFÉ MANUEL FERNANDES" not in [p[0] for p in ps])
# uma aldeia que o registo não escreve, a 500 m do percurso, não pode apagar as paragens à volta
SEQ2 = [["BARROSA", 39.0, -8.7], ["RUA A", 39.0 + G, -8.7], ["RUA B", 39.0 + 2 * G, -8.7], ["RUA C", 39.0 + 3 * G, -8.7], ["CORUCHE", 39.0 + 4 * G, -8.7]]
A2 = [("Barrosa", 600), ("Foros do Biscaínho", 605), ("Coruche", 610)]
ps, *_ = stepp.montar_viagem(A2, SEQ2, stepp.encaixar(A2, SEQ2)[0], [], Indice({"Foros do Biscaínho": [(0.9, "Foros do Biscaínho", 39.0 + 2 * G, -8.705)]}))
certo("a aldeia encosta à paragem mais perto e as outras ficam", [p[0] for p in ps] == ["BARROSA", "RUA A", "RUA B", "RUA C", "CORUCHE"] and ps[2][3:] == (605, True))
longe = {"Foros do Biscaínho": [(0.9, "Foros do Biscaínho", 39.0 + 2 * G, -8.74)]}
ps, *_ = stepp.montar_viagem(A2, SEQ2, stepp.encaixar(A2, SEQ2)[0], [], Indice(longe))
certo("se a aldeia fica a mais de 1,2 km, vale a aldeia", "Foros do Biscaínho" in [p[0] for p in ps])
print(f"{ok}/{total} testes OK")
sys.exit(ok != total)
