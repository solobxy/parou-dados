#!/usr/bin/env python3
"""Alto Minho (altominho.py) e as redes copiadas de folhetos (circuitos.py: Lezíria, São Jorge, Flores, Gouveia).

Uso: python auditoria/test_folhetos_e_altominho.py   (a partir da raiz do repositório; falha com exit 1)"""
import collections
import datetime
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import altominho as A  # noqa: E402
import circuitos as C  # noqa: E402
import stepp  # noqa: E402
import tuba_barcelos as T  # noqa: E402

falhas = 0


def ok(nome, cond, extra=""):
    global falhas
    falhas += 0 if cond else 1
    print(("OK     " if cond else "FALHOU "), nome, extra if not cond else "")


D = datetime.date
U = {0, 1, 2, 3, 4}
# as frases da legenda dos PDFs da CIM Alto Minho
for txt, dias, epoca in (
        ("De Segunda a Sexta-feira, no período escolar.", U, "aulas"), ("Segunda, Quarta e Sexta-feira, fora do período escolar", {0, 2, 4}, "ferias"),
        ("Durante o período escolar.", U, "aulas"), ("Fora do período escolar, exceto o mês de agosto.", U, "ferias"),
        ("Segunda a sexta-feira, exepto feriados.", U, "ano"), ("Todas as quartas feiras.", {2}, "ano"),
        ("Quartas-feiras em tempo de férias escolares.", {2}, "ferias"), ("Durante o período escolar, excepto feriados e 4ªs feiras.", {0, 1, 3, 4}, "aulas"),
        ("Durante o período escolar, às 2ª, 3ª e 5ª feira, exeto feriados.", {0, 1, 3}, "aulas"), ("P.E. (Ensino Regular e Profissional)", U, "aulas")):
    r = A.dias_da_letra(txt)
    ok(f"legenda: {txt}", r and len(r) == 1 and r[0]["dias"] == dias and r[0]["epoca"] == epoca and r[0]["feriados"] is False, r)
r = A.dias_da_letra("Fora do perído escolar só se efetuas às segundas e quartas-feiras")
ok("legenda com aulas e férias diferentes", r and len(r) == 2 and r[0]["dias"] == U and r[1]["dias"] == {0, 2}, r)
ok("de 15 em 15 dias fica de fora", A.dias_da_letra("Quarta-feira de 15 em 15 dias") == [])
r = A.dias_da_letra("Segunda a sexta-feira, exceto feriados, 3ª feira de Carnaval, 24 e 31 de dezembro")
ok("sem 24 e 31 de dezembro", r and {(12, 24), (12, 31)} <= set(r[0]["sem"]) and r[0]["dias"] == U, r)
# aviso de Natal da AV Minho
v = lambda a, b, h: [(a, h), (b, h + 40)]
ok("31/12: a das 18:30 para Ponte de Lima não anda", D(2026, 12, 31) not in A.aviso_avminho(v("Viana do Castelo", "Ponte de Lima", 1110), {D(2026, 12, 30), D(2026, 12, 31)}, True))
ok("31/12: a das 17:30 anda", D(2026, 12, 31) in A.aviso_avminho(v("Viana do Castelo", "Ponte de Lima", 1050), {D(2026, 12, 30)}, True))
ok("31/12: a de período escolar continua parada", D(2026, 12, 31) not in A.aviso_avminho(v("Darque", "Viana do Castelo", 1050), {D(2027, 1, 4)}, False))

# folhetos: as horas sobem sempre, os sítios existem e não há saltos impossíveis
dados = C.ler()
for rede, c in dados.items():
    mau = []
    for li in c["linhas"]:
        for x in C.viagens(li):
            h = [t for _, t, _ in x if t is not None]
            if h != sorted(h):
                mau.append((li["linha"], x[0], "horas a descer"))
            ps = C.com_lugar(x, c["sitios"])
            for a, b in zip(ps, ps[1:]):
                km, m = stepp.metros(a[1:3], b[1:3]) / 1000, b[3] - a[3] + 1  # os folhetos arredondam ao minuto: «1 min» pode ser quase 2
                if km > 1.5 and km / m * 60 > 100:
                    mau.append((li["linha"], a[0], b[0], round(km / m * 60)))
    ok(f"{rede}: horas certas e sem saltos", not mau, mau[:5])
    # de onde vem: folhetos (com o sha256) ou o texto de uma página oficial (com o que lá tem de continuar escrito)
    ok(f"{rede}: a fonte é vigiada", (c["folhetos"] or c.get("paginas")) and all(len(x) == 64 for x in c["folhetos"].values())
       and all(x.get("padrao") and (x.get("links") or c["folhetos"]) for x in (c.get("paginas") or {}).values()))


def no_dia(rede, d, aulas):
    datas = [d]
    m = stepp.Montador("t", [("t", "t")], "https://parou.pt/")
    n, _ = C.juntar(m, rede, datas, T.feriado, "t", aulas=lambda x: aulas, log=lambda *a: None)
    return collections.Counter(t["route_id"][2:] for t in m.trips)


a, b = no_dia("leziria", D(2027, 1, 6), True), no_dia("leziria", D(2027, 3, 31), False)
ok("Scalabus 1: 43 circulações num dia de aulas (20 + 20 + 3 das escolas)", a["Scalabus_1"] == 43, a)
ok("Scalabus 1: nas férias ficam 32", b["Scalabus_1"] == 32, b)
ok("Scalabus 3: a das 08:22 só vai ao Politécnico nas férias", b["Scalabus_3"] == 12 + 12, b)
ok("Rápida Laranja: 8 para Lisboa e 8 de volta", a["Rápida_Laranja"] == 16, a)
ok("TUA de Almeirim: 14 voltas num dia útil", a["TUA"] == 14, a)
s, dom, dom2 = no_dia("leziria", D(2027, 1, 9), False), no_dia("leziria", D(2027, 1, 3), False), no_dia("leziria", D(2027, 1, 10), False)
ok("TUA: só no primeiro domingo do mês", dom["TUA"] == 8 and dom2["TUA"] == 0 and s["TUA"] == 0, (dom, dom2))
ok("Scalabus aos sábados: 7 e 8", s["Scalabus_1"] == 15, s)
ok("São Jorge: nada ao domingo nem em feriados", not no_dia("sao_jorge", D(2027, 1, 3), False) and not no_dia("sao_jorge", D(2027, 1, 1), False))
ok("São Jorge: 10 num dia útil, 4 ao sábado", (sum(no_dia("sao_jorge", D(2027, 1, 6), True).values()), sum(no_dia("sao_jorge", D(2027, 1, 9), True).values())) == (10, 4))
ok("Flores: a linha 5 só em julho e agosto", no_dia("flores_utc", D(2027, 7, 6), False)["5"] == 4 and no_dia("flores_utc", D(2027, 1, 6), True)["5"] == 0)
ok("Gouveia: 11 voltas num dia útil", no_dia("gouveia_estrelinha", D(2027, 1, 6), True)["Estrelinha"] == 11)
ok("Bragança: 14 voltas em cada linha urbana num dia útil e nada ao fim de semana", [no_dia("stub_braganca", D(2027, 1, 6), True)[x] for x in ("U1", "U2", "U3")] == [14] * 3 and not no_dia("stub_braganca", D(2027, 1, 9), True))
ok("Bragança: a R9 só às quintas", no_dia("stub_braganca", D(2027, 1, 7), True)["R9"] == 2 and no_dia("stub_braganca", D(2027, 1, 6), True)["R9"] == 0)
p = [no_dia("smat_portalegre", D(2026, 12, 30), False), no_dia("smat_portalegre", D(2026, 12, 31), False), no_dia("smat_portalegre", D(2027, 1, 4), True)]
ok("Portalegre: 36 da linha 2 num dia útil de Natal, 13 com tolerância de ponto", (p[0]["2"], p[1]["2"]) == (36, 13), p)
ok("Portalegre: a 4/1 volta o horário normal (linhas 2, 2A, 4, 12, 13, Azul e as cinco suburbanas)", {k: n for k, n in p[2].items() if k != "Estação_CP"} == {"2": 40, "2A": 14, "4": 1, "13": 5, "Linha_Azul": 10, "PTGI014": 3, "PTGI015": 3, "PTGI016": 3, "PTGI017": 4, "PTGI018": 4}, p[2])
ps = [no_dia("smat_portalegre", D(2027, 1, 9), True), no_dia("smat_portalegre", D(2027, 1, 10), True), no_dia("smat_portalegre", D(2027, 1, 3), False)]
ok("Portalegre: fins de semana de janeiro iguais aos do folheto e o de 3/1 sem viagens a dobrar", all((x["2"], x["12"], x["13"]) == (13, 2, 3) for x in ps), ps)
ok("Sines: 13 voltas; Elvas: 12", (no_dia("sines_urbano", D(2027, 1, 6), True)["Urbano"], no_dia("elvas_urbano", D(2027, 1, 6), True)["Urbano"]) == (13, 12))
av = {d: no_dia("aveirobus", D(*d), x) for d, x in (((2027, 1, 6), True), ((2026, 12, 30), False), ((2026, 12, 31), False), ((2027, 1, 1), False), ((2027, 1, 2), False), ((2027, 1, 3), False), ((2027, 7, 1), False), ((2027, 8, 4), False))}
ok("Aveiro: linhas 1 a 12, Azul, Verde e o ferry num dia de aulas", set(av[2027, 1, 6]) == {"1", "2", "3", "4", "5", "6", "7", "8", "10", "11", "12", "Azul", "Verde", "Ferry"} and av[2027, 1, 6]["Azul"] == 23, av[2027, 1, 6])
ok("Aveiro: a linha 12 é só para as aulas; as escolas de Aradas e de Cacia não tiram viagens nas férias", av[2026, 12, 30]["12"] == 0 and av[2026, 12, 30]["3"] == av[2027, 1, 6]["3"] == 25, av[2026, 12, 30])
ok("Aveiro: a 1 de janeiro só o ferry das 9:30 às 16:50", dict(av[2027, 1, 1]) == {"Ferry": 12}, av[2027, 1, 1])
ok("Aveiro: a 31 de dezembro acaba mais cedo", (av[2026, 12, 31]["Azul"], av[2026, 12, 31]["Verde"], av[2026, 12, 31]["Ferry"]) == (19, 20, 20), av[2026, 12, 31])
ok("Aveiro: a linha 11 anda ao domingo e não ao sábado; em agosto para", (av[2027, 1, 2]["11"], av[2027, 1, 3]["11"], av[2027, 7, 1]["11"], av[2027, 8, 4]["11"]) == (0, 18, 30, 0))
ok("Aveiro: domingo antes de uma segunda feriado passa a linha 11 para a segunda", not C.circula("N", D(2027, 10, 31), T.feriado) and C.circula("N", D(2027, 11, 1), T.feriado) and C.circula("N", D(2027, 1, 10), T.feriado))
mv = {d: no_dia("muv_viseu", D(*d), x) for d, x in (((2027, 1, 6), True), ((2027, 1, 9), False), ((2027, 1, 10), False), ((2027, 2, 9), False), ((2027, 3, 29), False))}
ok("Viseu: as 22 linhas da MUV num dia útil, com 39 voltas em cada circular", len(mv[2027, 1, 6]) == 22 and mv[2027, 1, 6]["C1"] == mv[2027, 1, 6]["C2"] == 39, mv[2027, 1, 6])
ok("Viseu: 17 voltas da C1 ao sábado e 11 ao domingo", (mv[2027, 1, 9]["C1"], mv[2027, 1, 10]["C1"]) == (17, 11))
ok("Viseu: terça de Carnaval e segunda de Páscoa têm o horário de domingo", mv[2027, 2, 9] == mv[2027, 3, 29] == mv[2027, 1, 10])
ok("Páscoa: 2026, 2027 e 2028", [C.pascoa(a) for a in (2026, 2027, 2028)] == [D(2026, 4, 5), D(2027, 3, 28), D(2028, 4, 16)])
tg = {d: no_dia("tumg", D(*d), True) for d in ((2027, 1, 6), (2027, 1, 9), (2027, 1, 10), (2026, 12, 31))}
ok("Marinha Grande: 12 voltas da linha 1 num dia útil e 3 ao sábado; nada ao domingo", (tg[2027, 1, 6]["1"], tg[2027, 1, 9]["1"], sum(tg[2027, 1, 10].values())) == (12, 3, 0), tg)
ok("Marinha Grande: a linha 4 das 08:00 só ao sábado", (tg[2027, 1, 6]["4"], tg[2027, 1, 9]["4"]) == (9, 3))
ok("Marinha Grande: a linha da noite às sextas, sábados e vésperas de feriado", (tg[2027, 1, 6]["N"], tg[2027, 1, 9]["N"], tg[2026, 12, 31]["N"]) == (0, 8, 8))
ok("São João da Madeira: 13 voltas num dia útil, 6 ao sábado, nada ao domingo", [no_dia("tus_sjm", D(2027, 1, d), True)["Azul"] for d in (6, 9, 10)] == [13, 6, 0])
ok("Régua: 12 voltas num dia útil, 10 ao sábado", [no_dia("tupr_regua", D(2027, 1, d), True)["Verde"] for d in (6, 9, 10)] == [12, 10, 0])
ok("Seia: o circuito da cidade só em aulas; o de São Romão todo o ano", (dict(no_dia("vaievem_seia", D(2027, 1, 6), True)), dict(no_dia("vaievem_seia", D(2026, 12, 30), False))) == ({"Seia": 15, "São_Romão": 11}, {"São_Romão": 11}))
ok("Anadia: uma zona por dia da semana", [set(no_dia("anadiasim", D(2027, 1, d), True)) - {"Urbano", "Sangalhos"} for d in (4, 5, 6, 7, 8, 9)] == [{"Segunda-feira"}, {"Terça-feira"}, {"Quarta-feira"}, {"Quinta-feira"}, {"Sexta-feira"}, set()])
vm = no_dia("vieiramob", D(2026, 12, 31), False), no_dia("vieiramob", D(2026, 12, 30), False), no_dia("vieiramob", D(2027, 1, 6), True)
ok("Vieira do Minho: a 31 de dezembro nada começa depois das 18 h; a 114 só em aulas", (vm[0]["100"], vm[1]["100"], vm[1]["114"], vm[2]["114"]) == (7, 10, 0, 2), vm)
ok("Alcácer do Sal: 8 partidas por circuito, só em dias úteis", (dict(no_dia("nonio_alcacer", D(2027, 1, 6), True)), sum(no_dia("nonio_alcacer", D(2027, 1, 9), True).values())) == ({"Este": 8, "Norte": 8, "Sul": 8}, 0))
ok("Trancoso: uma zona por dia da semana (terças e sextas duas), nada em feriados nem ao fim de semana", [{k: v for k, v in no_dia("trancoso_sim", D(*d), True).items() if v} for d in ((2027, 1, 4), (2027, 1, 5), (2027, 1, 6), (2027, 1, 7), (2027, 1, 8), (2027, 1, 9), (2027, 1, 1))] == [{"Sebadelhe": 2}, {"Guilheiro": 2, "Aldeia_Nova": 2}, {"Póvoa": 2}, {"Ribeira": 2}, {"Vilares": 2, "À_do_Cavalo": 2}, {}, {}], [no_dia("trancoso_sim", D(2027, 1, x), True) for x in (4, 5, 8)])
tgl = [sum(no_dia("transfer_golega", D(*d), a).values()) for d, a in (((2027, 1, 5), True), ((2027, 1, 6), True), ((2026, 12, 30), False), ((2026, 12, 31), False), ((2027, 1, 9), True))]
ok("Golegã: 11 viagens em aulas, 12 à quarta, 9 nas férias, nada a 31 de dezembro (edital 68/2026) nem ao sábado", tgl == [11, 12, 9, 0, 0], tgl)
sys.exit(1 if falhas else 0)
