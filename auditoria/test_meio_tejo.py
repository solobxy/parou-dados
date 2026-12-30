#!/usr/bin/env python3
"""MEIO (Médio Tejo): leitura do livro de horários da RMTejo (meio_tejo.py), com as palavras de quatro páginas verdadeiras.
Uso: python auditoria/test_meio_tejo.py   (a partir da raiz do repositório; falha com exit 1)"""
import collections
import datetime
import gzip
import json
import os
import sys

RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, RAIZ)
import meio_tejo as M  # noqa: E402
import tuba_barcelos as T  # noqa: E402
from rodalentejo import em_linhas  # noqa: E402

falhas = 0


def ok(nome, cond, extra=""):
    global falhas
    falhas += 0 if cond else 1
    print(("OK     " if cond else "FALHOU "), nome, extra if not cond else "")


D = datetime.date
P = {r[0]: r for r in (M.ler_pagina(em_linhas([tuple(p) for p in ps])) for ps in json.load(gzip.open(os.path.join(RAIZ, "auditoria", "fixtures", "meio", "paginas.json.gz"), "rt")).values())}
hm = lambda t: f"{t // 60:02d}:{t % 60:02d}"


def partidas(num, dia, sentido=None):
    return sorted(hm(v["paragens"][0][1]) for v in P[num][2] if M.circula(num, v, dia, T.dia_de_aulas, T.feriado) and (not sentido or v["sentido"] == sentido))


ok("quatro linhas lidas sem avisos", sorted(P) == ["10", "1095", "2221", "606"] and not any(r[3] for r in P.values()), {k: r[3] for k, r in P.items()})
ok("10 Abrantes – Tomar em aulas", partidas("10", D(2027, 1, 5), "ida") == ["13:45", "16:50", "18:30"], partidas("10", D(2027, 1, 5), "ida"))
ok("10 Abrantes – Tomar nas férias escolares", partidas("10", D(2026, 12, 30), "ida") == ["16:30", "18:10"], partidas("10", D(2026, 12, 30), "ida"))
v = [v for v in P["606"][2] if v["sentido"] == "ida"]
ok("606: paragem com chegada e partida fica com o nome", v and any(n == "Ourém (Terminal)" for n, _ in v[0]["paragens"]) and not any(n in ("C", "P") for x in v for n, _ in x["paragens"]), v and v[0]["paragens"][:4])
ok("1095 Tomar, linha Azul: fim de semana («FINS DE SEMANA E FERIADOS» não é uma coluna)", len(P["1095"][2]) == 15 and {(x["ep"], x["di"]) for x in P["1095"][2]} == {("A", "SFXD"), ("A", "TD")}, len(P["1095"][2]))
ok("2221: a volta das 00:05 é do mesmo dia de serviço", any(x["paragens"][0][1] == 1445 for x in P["2221"][2]))
ok("Ano Novo: só a carreira das 22:40 e das 00:05 (aviso da RMTejo)", partidas("2221", D(2027, 1, 1)) == ["22:40", "24:05"] and not partidas("10", D(2027, 1, 1)), partidas("2221", D(2027, 1, 1)))
ok("31 de dezembro: sem as 19:20, 19:55, 22:40 e 00:05", not {"19:20", "19:55", "22:40", "24:05"} & set(partidas("2221", D(2026, 12, 31))) and "22:40" in partidas("2221", D(2026, 12, 30)))
ok("códigos dos dias", M.dias_do_codigo("46")(D(2027, 1, 6), False) and not M.dias_do_codigo("46")(D(2027, 1, 7), False) and M.dias_do_codigo("SFXD")(D(2027, 1, 1), True) and M.dias_do_codigo("XPTO") is None)
print("\nTudo OK" if not falhas else f"\n{falhas} FALHA(S)")
sys.exit(1 if falhas else 0)
