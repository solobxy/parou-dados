#!/usr/bin/env python3
"""Rodoviária do Alentejo (rodalentejo.py) e o encaixe nas paragens do STePP (stepp.py), com PDFs verdadeiros do operador.
Uso: python auditoria/test_rodalentejo.py   (a partir da raiz do repositório; falha com exit 1)"""
import datetime
import os
import sys

RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, RAIZ)
import rodalentejo as R  # noqa: E402
import stepp  # noqa: E402
import tuba_barcelos as T  # noqa: E402

falhas = 0


def ok(nome, cond, extra=""):
    global falhas
    falhas += 0 if cond else 1
    print(("OK     " if cond else "FALHOU "), nome, extra if not cond else "")


F = os.path.join(RAIZ, "auditoria", "fixtures", "rodalentejo")
D = datetime.date
hm = lambda t: f"{t // 60:02d}:{t % 60:02d}"


def partidas(cod, dia, sentido=None):
    r = R.ler_pdf(os.path.join(F, cod + ".pdf"))
    return sorted(hm(v["paragens"][0][1]) for v in r["viagens"] if R.anda(v, dia, T.dia_de_aulas, T.feriado) and (not sentido or v["sentido"] == sentido))


# Dias
for txt, dias in (("De 2ª a 6ª feira, excepto feriados", {0, 1, 2, 3, 4}), ("Às 3ª, 4ª e 6ªs feiras, exceto feriados", {1, 2, 4}), ("Às 4ºs e 6ªs feiras", {2, 4}),
                  ("De 2ª. a 6ª. Feira, excepto feriados e 3ª. Feira", {0, 1, 2, 3, 4}), ("De 2ª a 6ªfeira, excepto feríados", {0, 1, 2, 3, 4}), ("Às 6ªs. feiras ou 5ªs. feiras se vespera de feriado", {4}),
                  ("De 2ª a 6ª feira, excepto 4ª feira", {0, 1, 3, 4}), ("Aos Sábados, Domingos, Feriados", {5, 6}), ("Quintas e Sextas", {3, 4})):
    d = R.ler_dias(txt)
    ok(f"dias: {txt}", d and d["dias"] == dias, d)
ok("dois cabeçalhos colados não se adivinham", R.ler_dias("De 2ª a 6ª feira, 4ª feira, excepto") is None)
ok("«Sábado e Feriados»: anda ao feriado", R.ler_dias("Sábado e Feriados")["feriados"] and not R.ler_dias("De 2ª a 6ª feira, excepto feriados")["feriados"])
ok("épocas", R.ler_epoca("PERIODO NÃO ESCOLAR (excepto AGOSTO)") == {"ferias", "julho"} and R.ler_epoca("PERIODO ESCOLAR") == {"aulas"} and R.ler_epoca("JULHO E AGOSTO") == {"julho", "agosto"}
   and len(R.ler_epoca("TODO O ANO")) == 4)
# Carreira 8104 Estremoz – Évora: três tabelas (escolar, não escolar, agosto), ida para baixo e volta para cima
ok("8104 em aulas, ida", partidas("E104", D(2026, 12, 2), "ida") == ["07:30", "13:50", "17:45"], partidas("E104", D(2026, 12, 2), "ida"))
ok("8104 em aulas, volta (inclui a que começa em Évoramonte)", partidas("E104", D(2026, 12, 2), "volta") == ["07:50", "10:25", "15:45", "17:15"], partidas("E104", D(2026, 12, 2), "volta"))
ok("8104 nas férias", partidas("E104", D(2026, 12, 30), "ida") == ["07:30", "13:50", "17:20"], partidas("E104", D(2026, 12, 30), "ida"))
ok("8104 em agosto", partidas("E104", D(2027, 8, 4), "ida") == ["07:30", "17:20"], partidas("E104", D(2027, 8, 4), "ida"))
ok("8104 ao sábado, no feriado e no Carnaval não anda", not partidas("E104", D(2027, 1, 2)) and not partidas("E104", D(2027, 1, 1)) and not partidas("E104", D(2027, 2, 9)))
# 8906: uma coluna por dia da semana; à quarta e à sexta há mais uma
ok("8906: terça 2 idas, quarta 3", len(partidas("P906", D(2027, 1, 12), "ida")) == 2 and len(partidas("P906", D(2027, 1, 13), "ida")) == 3)
# 45 Barrancos – Moura: uma hora mal escrita no PDF (Moura Escola 08:20 numa viagem das 18:15): sai essa e fica a viagem
v = [v for v in R.ler_pdf(os.path.join(F, "B045.pdf"))["viagens"] if v["paragens"][0][1] == 18 * 60 + 15]
ok("gralha do operador não estraga a viagem", v and all(a[1] <= b[1] for x in v for a, b in zip(x["paragens"], x["paragens"][1:])))
# 8943 Setúbal – Sines: anda ao fim de semana
ok("8943: há autocarro ao domingo e ao sábado", partidas("S943", D(2027, 1, 10)) and partidas("S943", D(2027, 1, 9)))
# Nomes e encaixe
ok("nomes: cruzamento, terminal, abreviaturas", stepp.semelhanca("Vale Pereiro (Cruztº.)", "VALE PEREIRO X") == 1 and stepp.semelhanca("Évora", "EVORA TERMINAL RODOVIARIO") > 0.8
   and stepp.semelhanca("Évora", "EVORAMONTE") == 0 and stepp.semelhanca("V.V. Ficalho", "VILA VERDE FICALHO") >= 0.9 and stepp.semelhanca("Montemor-O-Novo", "MONTEMOR") == 1)
seq = [["ALVA TERMINAL", 38.0, -7.9], ["MONTE NEVES", 38.05, -7.9], ["BELAVISTA", 38.1, -7.9], ["CELA", 38.2, -7.9]]
par, _ = stepp.encaixar([("Alva", 480), ("Cela", 500)], seq)
p = stepp.completar([("Alva", 480), ("Cela", 500)], seq, par, ["Belavista"])
ok("paragens do meio com hora pela distância e sem as localidades onde a viagem não passa", [x[0] for x in p] == ["ALVA TERMINAL", "MONTE NEVES", "CELA"] and 480 < p[1][3] < 490 and not p[1][4], p)
ok("uma terra com o mesmo nome longe de mais não serve", stepp.encaixar([("Alva", 480), ("Cela", 482)], seq)[0] in ({0: 0}, {1: 3}))
ok("desvio impossível sai da viagem", len(stepp.tirar_desvios([("A", 38.0, -7.9, 480, True), ("Z", 38.3, -7.9, 484, True), ("B", 38.05, -7.9, 488, True)])) == 2)
print("\nTudo OK" if not falhas else f"\n{falhas} FALHA(S)")
sys.exit(1 if falhas else 0)
