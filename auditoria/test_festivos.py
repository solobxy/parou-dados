#!/usr/bin/env python3
"""Horários dos dias festivos anunciados fora do GTFS (festivos.py e festivos.json).
Os casos são os avisos oficiais do Natal e da passagem de ano de 2026 (TUB, Busway, TUBA, TCB, SMTUC, Cávado, UNIR).
Uso: python auditoria/test_festivos.py   (a partir da raiz do repositório)"""
import datetime, os, sqlite3, sys
sys.path.insert(0, os.getcwd())
import construir_dados as cd
import festivos
import festivos_leitor
falhas = 0
def ok(nome, cond, extra=""):
    global falhas
    falhas += not cond; print("OK     " if cond else "FALHOU ", nome, "" if cond else extra)

D = datetime.date
S = festivos.segundos
UTIL, SAB, DOM = (1, 1, 1, 1, 1, 0, 0), (0, 0, 0, 0, 0, 1, 0), (0, 0, 0, 0, 0, 0, 1)

def base(feed, servicos, viagens, datas=()):
    """viagens: (id, serviço, linha, sentido, ["paragem hh:mm", …])"""
    c = sqlite3.connect(":memory:"); c.executescript(cd.SCHEMA_TABLES)
    for s, dias in servicos.items():
        c.execute("INSERT INTO calendar VALUES (?,?,?,?,?,?,?,?,?,?,?)", (feed, s, *dias, "20261201", "20270131"))
    c.executemany("INSERT INTO calendar_dates VALUES (?,?,?,?)", [(feed, *d) for d in datas])
    for t, s, l, sent, pp in viagens:
        c.execute("INSERT OR IGNORE INTO routes (route_id, feed_id, route_short_name) VALUES (?,?,?)", (f"{feed}:{l}", feed, l))
        c.execute("INSERT INTO trips VALUES (?,?,?,?,?,?,NULL)", (t, feed, f"{feed}:{l}", s, pp[-1].rsplit(" ", 1)[0], sent))
        for n, p in enumerate(pp):
            nome, h = p.rsplit(" ", 1)
            c.execute("INSERT OR IGNORE INTO stops (stop_id, feed_id, stop_name) VALUES (?,?,?)", (f"{feed}:{nome}", feed, nome))
            c.execute("INSERT INTO stop_times (feed_id, trip_id, stop_id, arrival_secs, departure_secs, stop_sequence) VALUES (?,?,?,?,?,?)", (feed, t, f"{feed}:{nome}", S(h), S(h), n))
    return c

def andam(c, feed, d):
    return cd.viagens_ativas(c, d).get(feed, 0), festivos._Feed(c, feed).ativas(d)

VAZIO = lambda *_a, **_k: None
regra = lambda feed, dias, **k: [{"feeds": [feed], "dias": dias, "resumo": "", "fonte": "", **k}]
SERV = {"U": UTIL, "S": SAB, "D": DOM}
V = [("u1", "U", "2", 0, ["A 09:00", "B 09:30"]), ("u2", "U", "2", 0, ["A 20:00", "B 20:30"]),
     ("s1", "S", "2", 0, ["A 18:59", "B 19:20"]), ("s2", "S", "2", 0, ["A 19:00", "B 19:30"]),
     ("d1", "D", "2", 0, ["A 09:45", "M 10:10", "B 10:30"]), ("d2", "D", "2", 0, ["A 10:00", "M 10:20", "B 10:40"]), ("d3", "D", "7", 1, ["B 11:00", "M 11:15", "A 11:30"])]
FER = [("U", "20270101", 2), ("D", "20270101", 1)]

c = base("tub_braga", SERV, V, FER)
antes = {k: andam(c, "tub_braga", D(2026, 12, 25) + datetime.timedelta(k)) for k in range(20)}
festivos.aplicar(c, D(2026, 12, 25), regra("tub_braga", ["2026-12-31"], base="sabado", fecha="19:00") + regra("tub_braga", ["2027-01-01"], abre="10:00"), log=VAZIO)
ok("31/12 com o horário de sábado, sem as saídas a partir das 19h", andam(c, "tub_braga", D(2026, 12, 31))[1] == {"s1"}, andam(c, "tub_braga", D(2026, 12, 31)))
ok("1/1 só com as saídas a partir das 10h", andam(c, "tub_braga", D(2027, 1, 1))[1] == {"d2", "d3"}, andam(c, "tub_braga", D(2027, 1, 1)))
ok("os outros dias ficam iguais", all(andam(c, "tub_braga", D(2026, 12, 25) + datetime.timedelta(k)) == v for k, v in antes.items() if k not in (6, 7)))
ok("os códigos das viagens não mudam (tempo real)", {r[0] for r in c.execute("SELECT trip_id FROM trips")} == {v[0] for v in V})
festivos.aplicar(c, D(2026, 12, 26), regra("tub_braga", ["2027-01-01"], base="nenhum"), log=VAZIO)
ok("horário trazido de ontem, já com regras, não se mexe outra vez", andam(c, "tub_braga", D(2027, 1, 1))[1] == {"d2", "d3"})

c = base("f", SERV, V, FER)
festivos.aplicar(c, D(2026, 12, 25), regra("f", ["2027-01-01"], abre="10:00", linhas={"2": {"partidas": {"0": ["10:00"]}, "parciais": [{"sentido": 0, "partida": "09:45", "desde": "M"}]},
                                                                                         "7": {"partidas": {}, "parciais": [{"sentido": 1, "partida": "11:00", "ate": "M"}]}}), log=VAZIO)
n, v = andam(c, "f", D(2027, 1, 1))
def paragens(t): return [r[0] for r in c.execute("SELECT stop_id FROM stop_times WHERE trip_id = ? ORDER BY stop_sequence", (t,))]
ok("viagem que começa a meio: só as paragens a partir daí", paragens("d1~fest20270101") == ["f:M", "f:B"], v)
ok("viagem que acaba a meio, com o destino certo", paragens("d3~fest20270101") == ["f:B", "f:M"] and c.execute("SELECT trip_headsign FROM trips WHERE trip_id='d3~fest20270101'").fetchone()[0] == "M")
ok("as viagens inteiras continuam nos domingos", {"d1", "d3"} <= andam(c, "f", D(2027, 1, 3))[1] and len(v) == 3)

# carreiras que o ficheiro do operador se esqueceu num tipo de dia útil (Carris, 28 a 31/12/2026: 736, 714, 25E…)
N = {"I": (0, 0, 0, 0, 0, 0, 0), "V": (0, 0, 0, 0, 0, 0, 0)}
muitas = lambda s, l, n: [(f"{s}{l}-{k}", s, l, 0, [f"A {6 + k // 6:02d}:{k % 6 * 10:02d}", f"B {7 + k // 6:02d}:{k % 6 * 10:02d}"]) for k in range(n)]
dv, di = ["20261229", "20261230", "20261231"], ["20270104", "20270105", "20270106", "20270107", "20270108", "20270111", "20270112", "20270113"]
c = base("carris", N, muitas("I", "736", 60) + muitas("I", "770", 24) + muitas("I", "758", 144) + muitas("I", "742", 144) + muitas("I", "88C", 6) + muitas("V", "736", 2) + muitas("V", "758", 144) + muitas("V", "742", 144),
         [("V", d, 1) for d in dv] + [("I", d, 1) for d in di])
r = festivos.linhas_em_falta(c, "carris", D(2026, 12, 30), {"736", "758", "742", "88C"}, log=VAZIO)
ok("só a 736: a 770 já não existe no site e a 88C é de poucas viagens", {tuple(x["linhas"]) for x in r} == {("736",)} and [x["dias"][0] for x in r] == ["2026-12-29", "2026-12-30", "2026-12-31"], r)
festivos.aplicar(c, D(2026, 12, 30), r, log=VAZIO)
v = andam(c, "carris", D(2026, 12, 31))[1]
ok("fica com as 60 viagens do dia útil normal, e as outras não mudam", sum("736" in t for t in v) == 60 and sum("758" in t for t in v) == 144 and len(v) == 348, len(v))
ok("em janeiro não muda nada", len(andam(c, "carris", D(2027, 1, 5))[1]) == 378)
ok("com o site em baixo não se mexe", festivos.linhas_em_falta(c, "carris", D(2026, 12, 30), set(), log=VAZIO) == [])

# mudança que fica, anunciada antes de chegar ao GTFS (SMTUC, 4/1/2027)
r = festivos._com_dias({"feeds": ["f"], "desde": "2027-01-04", "ate": "2027-01-11", "em": "util", "muda": [{"linha": "2", "sentido": 0, "partida": "09:00", "para": "09:10"}], "resumo": "", "fonte": ""})
ok("desde/até: só os dias úteis", r["dias"] == ["2027-01-04", "2027-01-05", "2027-01-06", "2027-01-07", "2027-01-08", "2027-01-11"], r["dias"])
c = base("f", SERV, V, FER)
festivos.aplicar(c, D(2026, 12, 30), [r], log=VAZIO)
ok("a hora nova só a partir desse dia", andam(c, "f", D(2026, 12, 30))[1] == {"u1", "u2"} and all(andam(c, "f", D(2027, 1, d))[1] == {"u2", f"u1~fest2027010{d}h0910"} for d in (4, 5, 8)), andam(c, "f", D(2027, 1, 5)))
ok("não é anunciada como dia especial nem tapa a leitura do Carnaval", not festivos.resumo_para_app([r], D(2026, 12, 30)) and len(festivos_leitor.combinar([r], [{"feeds": ["f"], "dias": ["2027-01-05"], "base": "sabado"}])) == 2)

# partidas a mais (TTSL na passagem de ano) e viagens que mudam de hora (CAM: as das 23:30 saem à 1h00)
c = base("f", SERV, V, FER)
festivos.aplicar(c, D(2026, 12, 25), regra("f", ["2026-12-31"], extras={"2": {"0": ["20:00", "22:15"]}}, muda=[{"linha": "2", "sentido": 0, "partida": "09:00", "para": "25:00"}]), log=VAZIO)
v31 = andam(c, "f", D(2026, 12, 31))[1]
def horas(t): return [r[0] for r in c.execute("SELECT departure_secs FROM stop_times WHERE trip_id = ? ORDER BY stop_sequence", (t,))]
ok("partida extra: cópia da viagem mais próxima à hora nova; a que já existe não se repete", v31 == {"u2", "u2~fest20261231h2215", "u1~fest20261231h2500"}, v31)
ok("a cópia leva as mesmas paragens e o mesmo tempo de viagem", horas("u2~fest20261231h2215") == [S("22:15"), S("22:45")] and horas("u1~fest20261231h2500") == [S("25:00"), S("25:30")])
ok("nos outros dias fica tudo igual", andam(c, "f", D(2026, 12, 30))[1] == {"u1", "u2"} and andam(c, "f", D(2027, 1, 4))[1] == {"u1", "u2"})
avisos = []
festivos.aplicar(base("f", SERV, V, FER), D(2026, 12, 25), regra("f", ["2026-12-31"], muda=[{"linha": "2", "sentido": 0, "partida": "11:11", "para": "25:00"}]), log=avisos.append)
ok("uma viagem que não existe dá aviso", any("11:11" in x for x in avisos), avisos)

c = base("f", SERV, V, FER)
festivos.aplicar(c, D(2026, 12, 25), regra("f", ["2027-01-01"], base="nenhum"), log=VAZIO)
ok("sem serviço: nenhuma viagem nesse dia", andam(c, "f", D(2027, 1, 1))[0] == 0 and andam(c, "f", D(2027, 1, 3))[0] == 3)

c = base("f", SERV, V, FER)
festivos.aplicar(c, D(2026, 12, 25), regra("f", ["2026-12-31"], linhas={"2": {"ultima": "09:00"}}), log=VAZIO)
ok("última partida de uma linha (inclusive)", andam(c, "f", D(2026, 12, 31))[1] == {"u1"})
c = base("f", SERV, V, FER)
festivos.aplicar(c, D(2026, 12, 25), regra("f", ["2027-01-01"], so_linhas=["7"]), log=VAZIO)
ok("só andam as linhas indicadas", andam(c, "f", D(2027, 1, 1))[1] == {"d3"})

c = base("f", {"U": UTIL}, [("i", "U", "101", 0, ["Braga (Central) 18:00", "Guimarães 18:40"]), ("v", "U", "101", 1, ["Guimarães 18:00", "Braga (Central) 18:40"])])
festivos.aplicar(c, D(2026, 12, 25), regra("f", ["2026-12-31"], sem_partidas={"101": ["18:00 Guimarães > Braga"]}), log=VAZIO)
ok("viagem suprimida: a do sentido certo, não a da mesma hora em sentido contrário", andam(c, "f", D(2026, 12, 31))[1] == {"i"})

c = base("unirh", {"[P][KJTOU]D": DOM, "[P][OP1VZ]D": DOM}, [("m", "[P][KJTOU]D", "5", 0, ["A 07:30", "B 08:10"]), ("m2", "[P][KJTOU]D", "5", 0, ["A 08:00", "B 08:40"]), ("p", "[P][OP1VZ]D", "3", 0, ["C 12:00", "E 12:30"])],
         [("[P][KJTOU]D", "20270101", 1), ("[P][OP1VZ]D", "20270101", 1)])
festivos.aplicar(c, D(2026, 12, 25), regra("unirh", ["2027-01-01"], operadores=["KJTOU"], abre="08:00") + regra("unirh", ["2027-01-01"], operadores=["OP1VZ"], base="nenhum"), log=VAZIO)
ok("UNIR: cada empresa com a sua regra", andam(c, "unirh", D(2027, 1, 1))[1] == {"m2"}, andam(c, "unirh", D(2027, 1, 1)))

# Coimbra: entre o Natal e os Reis os sábados têm horário de domingo; o sábado a sério é o de 9/1
c = base("smtuc", {}, [("u", "U", "1", 0, ["A 09:00", "B 09:30"]), ("d", "D", "1", 0, ["A 10:00", "B 10:30"]), ("s", "S", "1", 0, ["A 11:00", "B 11:30"]), ("s2", "S", "1", 0, ["A 23:00", "B 23:30"]), ("e", "E", "1", 0, ["A 11:00", "B 11:30"])],
         [("D", "20261226", 1), ("E", "20261231", 1), ("D", "20270102", 1), ("S", "20270109", 1)])
festivos.aplicar(c, D(2026, 12, 25), regra("smtuc", ["2026-12-31"], base="sabado"), log=VAZIO)
ok("Coimbra: 31/12 com o sábado normal, com serviço noturno", andam(c, "smtuc", D(2026, 12, 31))[1] == {"s", "s2"})
on = lambda y, wd: {"20270109": {"S"}, "20270102": {"D"}, "20261226": {"D"}}.get(y, set())
ok("Coimbra: as viagens de sábado ficam na base", "S" in festivos.servicos_a_guardar("smtuc", festivos.carregar(), {"20261231"}, on))

# Metro de Lisboa até às 3h00 na passagem de ano, sem horas publicadas: repete o ritmo da última hora em cada linha e sentido
c = base("ml", {"U": UTIL}, [(f"a{i}", "U", "Az", 0, [f"A {h}", f"B {h[:3]}{int(h[3:]) + 5:02d}"]) for i, h in enumerate(["12:00", "24:10", "24:20", "24:30", "24:40"])] + [("z", "U", "Vd", 1, ["C 23:00", "D 23:20"])])
festivos.aplicar(c, D(2026, 12, 25), regra("ml", ["2026-12-31"], prolonga="25:30"), log=VAZIO)
novas = sorted(r[0] for r in c.execute("SELECT MIN(departure_secs) FROM stop_times WHERE trip_id LIKE 'a4%h%' GROUP BY trip_id"))
ok("serviço prolongado: mesmo ritmo até à hora do operador", novas == [S(x) for x in ("24:50", "25:00", "25:10", "25:20", "25:30")], [x / 3600 for x in novas])
ok("serviço prolongado: uma linha com uma viagem só não ganha viagens inventadas", not c.execute("SELECT 1 FROM trips WHERE trip_id LIKE 'z_%'").fetchone())
ok("serviço prolongado: os outros dias ficam iguais", len(andam(c, "ml", D(2026, 12, 30))[1]) == 6)

# Carris na passagem de ano: a partir das 16h há paragens fechadas na Baixa; as linhas partem-se aí, nos dois sentidos
P = ["Restelo", "Belem", "Santos", "Cais Sodré", "Pç. Comércio", "Rossio", "Sta. Apolónia", "Beato", "Oriente"]
def linha(tid, h, nomes, sentido):
    return (tid, "U", "728", sentido, [f"{n} {h + i // 60:02d}:{i % 60:02d}" for i, n in zip(range(0, 90, 10), nomes)])
c = base("cc", {"U": UTIL}, [linha("cedo", 9, P, 0), linha("tarde", 18, P, 0), linha("volta", 18, P[::-1], 1), linha("apanha", 15, P, 0), ("curta", "U", "728", 0, ["Cais Sodré 19:00", "Pç. Comércio 19:05", "Sta. Apolónia 19:10", "Beato 19:20", "Oriente 19:30"]), ("outra", "U", "714", 0, ["Rossio 18:00", "Santos 18:10", "Belem 18:20"])])
R1 = regra("cc", ["2026-12-31"], linhas={"714": {"fecha": "20:00"}}, cortes=[{"linhas": ["728"], "de": "16:00", "paragens": ["Pç. Comércio", "Rossio"]}])
festivos.aplicar(c, D(2026, 12, 25), R1, log=VAZIO)
nomes = {}
for t, h, sec in c.execute("SELECT s.trip_id, p.stop_name, s.departure_secs FROM stop_times s JOIN stops p ON p.stop_id = s.stop_id ORDER BY s.trip_id, s.stop_sequence"):
    nomes.setdefault(t, []).append(h)
dia = andam(c, "cc", D(2026, 12, 31))[1]
pedacos = sorted((t.split("~")[0], nomes[t][0], nomes[t][-1]) for t in dia if "~" in t)
ok("paragens fechadas: ida e volta partem-se em dois; uma ponta com 1 paragem não anda", pedacos == sorted([("tarde", "Restelo", "Cais Sodré"), ("tarde", "Sta. Apolónia", "Oriente"), ("volta", "Oriente", "Sta. Apolónia"), ("volta", "Cais Sodré", "Restelo"), ("curta", "Sta. Apolónia", "Oriente")]), pedacos)
ok("paragens fechadas: antes da hora, e nas outras linhas, fica tudo inteiro", {"cedo", "apanha", "outra"} <= dia and "tarde" not in dia and "volta" not in dia, dia)
ok("paragens fechadas: nos outros dias nada muda", andam(c, "cc", D(2026, 12, 30))[1] == {"cedo", "tarde", "volta", "apanha", "curta", "outra"})
ok("paragens fechadas: o destino do pedaço que não chega ao fim é o sítio onde acaba", c.execute("SELECT trip_headsign FROM trips WHERE trip_id LIKE 'tarde~%' ORDER BY trip_id LIMIT 1").fetchone()[0] == "Cais Sodré")

# STCP na passagem de ano: a linha começa e acaba noutra paragem (que pode nem estar no percurso), e há linhas que só saltam paragens
c = base("pt", {"U": UTIL}, [
    ("ida", "U", "600", 0, ["Aliados 20:00", "Trindade 20:03", "Lapa 20:10", "Amial 20:20", "Maia 20:40"]),
    ("volta", "U", "600", 1, ["Maia 20:00", "Amial 20:20", "Lapa 20:30", "Trindade 20:37", "Aliados 20:40"]),
    ("meio", "U", "207", 0, ["Campanha 20:00", "Heroismo 20:05", "Batalha 20:10", "Aliados 20:15", "Carmo 20:20", "Palacio 20:25", "Foz 20:45"]),
    ("salta", "U", "11M", 0, ["Hospital 20:00", "Lapa 20:10", "Trindade 20:15", "Aliados 20:18", "Gaia 20:30"]),
    ("bolhao", "U", "701", 0, ["Bolhao 20:00", "Marques 20:10", "Areosa 20:20"])])
cod = lambda n: c.execute("SELECT stop_id FROM stops WHERE feed_id = 'pt' AND stop_name = ?", (n,)).fetchone()[0].split(":", 1)[1]
festivos.aplicar(c, D(2026, 12, 25), regra("pt", ["2026-12-31"], cortes=[
    {"linhas": ["600"], "codigos": [cod("Aliados"), cod("Trindade")], "inicio": cod("Bolhao"), "fim": cod("Bolhao"), "de": "18:00"},
    {"linhas": ["207"], "codigos": [cod("Aliados")], "inicio": {"1": cod("Bolhao")}, "de": "18:00"},
    {"linhas": ["11M"], "codigos": [cod("Trindade"), cod("Aliados")], "salta": True, "de": "18:00"}]), log=VAZIO)
fica = {}
for t, h, sec in c.execute("SELECT s.trip_id, p.stop_name, s.departure_secs FROM stop_times s JOIN stops p ON p.stop_id = s.stop_id WHERE s.trip_id LIKE '%~%' ORDER BY s.trip_id, s.stop_sequence"):
    fica.setdefault(t, []).append(f"{h} {sec // 3600:02d}:{sec // 60 % 60:02d}")
de = lambda x: sorted(" ".join(v) for t, v in fica.items() if t.startswith(x + "~"))
ok("começo novo: sai de lá à hora do horário", de("ida") == ["Bolhao 20:00 Lapa 20:10 Amial 20:20 Maia 20:40"], de("ida"))
ok("fim novo: acaba lá, e o destino passa a ser esse", de("volta") == ["Maia 20:00 Amial 20:20 Lapa 20:30 Bolhao 20:40"] and c.execute("SELECT trip_headsign FROM trips WHERE trip_id LIKE 'volta~%'").fetchone()[0] == "Bolhao", de("volta"))
ok("linha partida ao meio: começo novo só no sentido indicado", de("meio") == ["Campanha 20:00 Heroismo 20:05 Batalha 20:10", "Carmo 20:20 Palacio 20:25 Foz 20:45"], de("meio"))
ok("a linha que só muda de caminho segue inteira, sem as paragens fechadas", de("salta") == ["Hospital 20:00 Lapa 20:10 Gaia 20:30"], de("salta"))

R = festivos.carregar()
paragens_das_regras = lambda c: [x for x in [c.get("inicio"), c.get("fim")] if isinstance(x, str)] + [v for x in [c.get("inicio"), c.get("fim")] if isinstance(x, dict) for v in x.values()]
ok("cada corte tem linhas e paragens fechadas", all(c["linhas"] and (c.get("paragens") or c.get("codigos")) for r in R for c in r.get("cortes") or []))
ok("nenhuma linha começa ou acaba numa paragem fechada", all(x not in (c.get("codigos") or []) for r in R for c in r.get("cortes") or [] for x in paragens_das_regras(c)))
ok("regras completas: feed, dias, resumo e fonte https", all(r["feeds"] and r["dias"] and r["resumo"] and r["fonte"].startswith("https://") for r in R))
ok("todas as horas são válidas", all(S(h) < 86400 for r in R for h in [r.get(k) for k in ("abre", "fecha", "ultima")] if h))
ids = {f["id"] for f in cd.SEED_FEEDS} | {"unirh"}
ok("os operadores das regras existem", {f for r in R for f in r["feeds"]} <= ids, {f for r in R for f in r["feeds"]} - ids)
sys.exit(1 if falhas else 0)
