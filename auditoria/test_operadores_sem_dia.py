#!/usr/bin/env python3
"""Um operador dentro de um ficheiro com vários (UNIR, Carris Metropolitana) sem horário nuns dias, com os outros a andar.
Os casos são os de 21/12/2026: planos até 31/12, Beira Douro sem dias úteis nas férias, e um último dia com restos.
Uso: python auditoria/test_operadores_sem_dia.py   (a partir da raiz do repositório)"""
import datetime, os, sys
sys.path.insert(0, os.getcwd())
import construir_dados as cd
falhas = 0
def ok(nome, cond, extra=""):
    global falhas
    falhas += not cond; print("OK     " if cond else "FALHOU ", nome, "" if cond else extra)

D = lambda s: datetime.date(*map(int, s.split("-")))
def dias(de, ate, wd):
    d = D(de)
    while d <= D(ate):
        if d.weekday() in wd: yield d.strftime("%Y%m%d")
        d += datetime.timedelta(days=1)
U, S, F = range(5), (5,), (6,)
adds, trips = {}, {}
def serv(sid, n, *blocos):
    trips[sid] = n
    for de, ate, wd in blocos:
        for y in dias(de, ate, wd): adds.setdefault(y, set()).add(sid)
serv("[P1][NEX]U", 2569, ("2026-12-01", "2026-12-24", U), ("2026-12-28", "2026-12-31", U)); serv("[P1][NEX]D", 790, ("2026-12-01", "2026-12-31", F), ("2026-12-25", "2026-12-25", U)); serv("[P1][NEX]S", 1062, ("2026-12-01", "2026-12-31", S))
serv("[P2][DOURO]AU", 1200, ("2026-12-01", "2026-12-18", U)); serv("[P2][DOURO]AS", 908, ("2026-12-01", "2026-12-31", S)); serv("[P2][DOURO]AD", 644, ("2026-12-01", "2026-12-31", F), ("2026-12-25", "2026-12-25", U))
serv("[P3][XER]U", 688, ("2026-12-01", "2026-12-24", U), ("2026-12-28", "2026-12-31", U)); serv("[P3][XER]D", 104, ("2026-12-01", "2026-12-31", F))
serv("[P4][CMX]U", 5872, ("2026-12-01", "2026-12-24", U), ("2026-12-28", "2026-12-30", U)); serv("[P4][CMX]resto", 653, ("2026-12-31", "2026-12-31", U))
serv("[P5][MAR]U", 712, ("2026-12-01", "2027-01-31", U)); serv("[P5][MAR]D", 241, ("2026-12-01", "2027-01-31", F))
adds["20270101"].discard("[P5][MAR]U"); adds["20270101"].add("[P5][MAR]D")
adds0 = {y: set(s) for y, s in adds.items()}
removes, cal_dates = {}, [("unirh", s, y, 1) for y, ss in adds.items() for s in ss]
active_on = lambda ymd, wd: adds.get(ymd, set()) - removes.get(ymd, set())
cd.WINDOW_DAYS = 16
feito = cd.preencher_por_operador("unirh", datetime.datetime(2026, 12, 21), adds, removes, cal_dates, trips, active_on)
def n(ymd, op): return sum(trips[s] for s in active_on(ymd, 0) if f"[{op}]" in s)
ok("Beira Douro volta a ter dias úteis nas férias", [n(y, "DOURO") for y in ("20261221", "20261222", "20261224", "20261230")] == [1200] * 4)
ok("1/1 com o horário de domingo de cada operador", [n("20270101", o) for o in ("NEX", "DOURO", "XER")] == [790, 644, 104], [n("20270101", o) for o in ("NEX", "DOURO", "XER")])
ok("sábado 2/1 com o último sábado", n("20270102", "NEX") == 1062)
ok("segunda 4/1 com o último dia útil", n("20270104", "NEX") == 2569)
ok("o último dia com restos é trocado, não somado", n("20261231", "CMX") == 5872, n("20261231", "CMX"))
ok("Natal sem viagens fica como o operador publicou", n("20261225", "XER") == 0)
ok("dias publicados não mudam", n("20261228", "NEX") == 2569 and n("20261225", "NEX") == 790 and n("20270104", "MAR") == 712 and "MAR" not in feito)
# Dias depois: a 25/12 a janela começa a 24/12 e já não vê os dias preenchidos nas construções anteriores
adds2 = {y: set(s) for y, s in adds0.items()}; removes2, cd2 = {}, [("unirh", s, y, 1) for y, ss in adds2.items() for s in ss]
act2 = lambda ymd, wd: adds2.get(ymd, set()) - removes2.get(ymd, set())
cd.preencher_por_operador("unirh", datetime.datetime(2026, 12, 25), adds2, removes2, cd2, trips, act2)
g = lambda ymd: sum(trips[s] for s in act2(ymd, 0) if "[DOURO]" in s)
ok("Beira Douro (Gaia e Espinho) continua com dias úteis na construção de 25/12", [g(y) for y in ("20261224", "20261228", "20261231", "20270104", "20270108")] == [1200] * 5, [g(y) for y in ("20261224", "20261228", "20261231", "20270104")])
pares = [(c[1], c[2]) for c in cal_dates]
ok("cada serviço tem uma só linha por dia", len(pares) == len(set(pares)))
sys.exit(1 if falhas else 0)
