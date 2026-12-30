#!/usr/bin/env python3
"""Barraqueiro Oeste, Boa Viagem e Ribatejana (rodest.py): leitura das tabelas com as palavras de cinco PDFs verdadeiros e avisos de Natal.
Uso: python auditoria/test_rodest.py   (a partir da raiz do repositório; falha com exit 1)"""
import datetime
import gzip
import json
import os
import sys

RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, RAIZ)
import rodest as R  # noqa: E402
import stepp_horarios as H  # noqa: E402
import tuba_barcelos as T  # noqa: E402

falhas = 0


def ok(nome, cond, extra=""):
    global falhas
    falhas += 0 if cond else 1
    print(("OK     " if cond else "FALHOU "), nome, extra if not cond else "")


D = datetime.date
PAL = json.load(gzip.open(os.path.join(RAIZ, "auditoria", "fixtures", "rodest", "palavras.json.gz"), "rt"))
R.palavras = lambda pdf: [tuple(p) for p in PAL[pdf]]
hm = lambda t: f"{t // 60:02d}:{t % 60:02d}"
LIDOS = {k: R.ler_pdf(k, k.split("__")[0], k.split("__")[1]) for k in PAL if k != "bo__700"}
AV = R.avisos()


def partidas(k, linha, dia, sentido):
    s, r = k.split("__")[0], LIDOS[k]["viagens"]
    return sorted(hm(v["paragens"][0][1]) for v in r + R.reforcos(r, s, AV) if v["linha"] == linha and v["sentido"] == sentido
                  and R.dias_com_avisos(v, s, [dia], T.dia_de_aulas, T.feriado, AV, set()))


ok("nenhum aviso na leitura", not any(r["avisos"] for r in LIDOS.values()), {k: r["avisos"] for k, r in LIDOS.items()})
x = partidas("bv__88", "88", D(2026, 12, 31), 1)
ok("88: a 31/12 há as quatro partidas a mais do aviso", {"06:30", "09:00", "15:30", "18:30"} <= set(x), x)
n = partidas("bv__88", "88", D(2027, 1, 4), 1)
ok("88: num dia normal de aulas não há as partidas do aviso", "15:30" not in n and "07:20" in n, n)
ok("88: a 30/12 não há a das 07:20 (aviso)", "07:20" not in partidas("bv__88", "88", D(2026, 12, 30), 1))
a, b = partidas("rb__903", "903", D(2026, 12, 31), 0), partidas("rb__903", "903", D(2026, 12, 30), 0)
ok("903: a 31/12 não há a das 21:30 de Salvaterra (aviso), a 30/12 há", "21:30" not in a and "21:30" in b, (a, b))
ok("65: a tabela partida em duas continua a ter dias e horas", len(LIDOS["bv__65"]["viagens"]) >= 4 and all(len(v["paragens"]) > 3 for v in LIDOS["bv__65"]["viagens"]),
   [len(v["paragens"]) for v in LIDOS["bv__65"]["viagens"]])
ok("703 e 704 lidas do mesmo PDF", {v["linha"] for v in LIDOS["bo__703"]["viagens"]} == {"703", "704"})
e = R.ler_expresso("bo__700", D(2026, 12, 30))
ok("700: colunas por datas", len(e) > 150 and D(2026, 12, 31) in {d for _, _, ds in e for d in ds} and D(2027, 1, 3) in {d for _, _, ds in e for d in ds}, len(e))
im = json.load(open(os.path.join(RAIZ, "rodest_imagens.json"), encoding="utf-8"))
ok("PDFs em imagem: horas a subir em todas as viagens", all([R.minutos(h) for _, h in v[2]] == sorted(R.minutos(h) for _, h in v[2]) for k in im if k != "_" for v in im[k]["viagens"]))
q = H.ler("1178")
ok("TUViana: registo do Estado com horários", len(q["horarios"]) > 300 and all(H.ler_frequencia(h[3]) for h in q["horarios"]))
print("\nTudo OK" if not falhas else f"\n{falhas} FALHA(S)")
sys.exit(1 if falhas else 0)
