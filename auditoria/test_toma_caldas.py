#!/usr/bin/env python3
"""TOMA (Caldas da Rainha): horários lidos dos PDFs da Câmara (toma_caldas.py), pedido na Comunidade a 30/12/2026.
Uso: python auditoria/test_toma_caldas.py   (a partir da raiz do repositório; falha com exit 1)"""
import csv, datetime as dt, io, json, os, sys, zipfile
sys.path.insert(0, os.getcwd())
import construir_dados as cd
import toma_caldas as t

falhas = 0
def ok(nome, cond, extra=""):
    global falhas
    falhas += not cond
    print(("OK     " if cond else "FALHOU "), nome, extra)

W = json.load(open("auditoria/fixtures/toma_caldas/palavras.json", encoding="utf-8"))
T = {k: t.viagens(k, [tuple(w) for w in ws]) for k, ws in W.items()}
conta = lambda k, d: sum(1 for x, _ in T[k] if x == d)
ok("viagens por linha (úteis, sábado)", [(conta(k, "du"), conta(k, "sab")) for k in ("laranja", "verde", "azul_np", "azul_pn")] == [(19, 9), (20, 10), (15, 6), (15, 6)])
hm = lambda s: int(s[:-2]) * 60 + int(s[-2:])
L = lambda k, i: dict(zip(t.LINHAS[k][4].split(), T[k][i][1]))
ok("Laranja 7h30: Biblioteca 7h42, Câmara 8h08", (L("laranja", 0)["biblioteca"], L("laranja", 0)["camara"]) == (hm("742"), hm("808")))
ok("Azul para o Rugby: 8h02 não para no Rugby e acaba no Pinheiro Manso; 9h42 acaba no Rugby",
   L("azul_np", 0)["rugby"] is None and L("azul_np", 0)["pmanso"] == hm("833") and L("azul_np", 3)["rugby"] == hm("1007") and L("azul_np", 3)["pmanso"] is None)
ok("reforço escolar 7h48–7h55", T["reforco"][0][1] == [hm(x) for x in ("748", "750", "751", "752", "753", "755")])

z = zipfile.ZipFile(io.BytesIO(t.construir(T, dt.date(2026, 12, 23), 40)))
R = lambda f: list(csv.DictReader(io.TextIOWrapper(z.open(f), "utf-8")))
serv = {x["service_id"]: x["trip_id"] for x in R("trips.txt")}
fim = {}
for x in R("stop_times.txt"): fim[x["trip_id"]] = max(fim.get(x["trip_id"], ""), x["departure_time"])
dia = lambda d: [serv[x["service_id"]] for x in R("calendar_dates.txt") if x["date"] == d]
ok("31/12: a última Laranja acaba às 16h08 e a última Verde às 16h02 (aviso da RDO)",
   max(fim[v] for v in dia("20261231") if v.startswith("laranja")) == "16:08:00" and max(fim[v] for v in dia("20261231") if v.startswith("verde")) == "16:02:00")
ok("sem serviço a 25 e 26/12, 1/1 e domingo", not any(dia(d) for d in ("20261225", "20261226", "20270101", "20270103")))
ok("sábado 2/1 com 31 viagens", len(dia("20270102")) == 31, str(len(dia("20270102"))))
ok("o reforço só em dias de aulas", not any(v.startswith("reforco") for v in dia("20261230")) and any(v.startswith("reforco") for v in dia("20270104")))
try:
    t.ler_tabela([tuple(w) for w in W["laranja"]], 24); ok("tabela com outro número de colunas é recusada", False)
except ValueError:
    ok("tabela com outro número de colunas é recusada", True)
ok("está na lista de operadores", any(f["id"] == "toma_caldas" for f in cd.SEED_FEEDS))
print("\nTUDO OK" if not falhas else f"\n{falhas} FALHAS")
sys.exit(1 if falhas else 0)
