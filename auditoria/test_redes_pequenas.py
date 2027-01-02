"""Barcos do Algarve, Figueira, Arruda, Moimenta, Armamar, Tarouca, Melgaço e Portalegre–Estação: o que sai do circuitos.json é o que está
nos folhetos (dias, primeira e última partida), sem saltos impossíveis, e o vigia avisa antes de um horário acabar."""
import datetime, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import circuitos, stepp, tuba_barcelos
from rodest import em_aulas
D = datetime.date
C, erros = circuitos.ler(), 0


def ok(nome, x, ver=""):
    global erros
    erros += not x
    print("OK     " if x else "FALHOU ", nome, "" if x else ver)


def partidas(rede, linha, dia, de, hora_em=0):
    """horas a que se parte de `de` nesse dia"""
    f, r = tuba_barcelos.feriado, []
    aulas = em_aulas(dia, tuba_barcelos.dia_de_aulas, f)
    for li in C[rede]["linhas"]:
        if li["linha"] != linha or "datas" in li or not circuitos.circula(li["dias"], dia, f) or not circuitos.na_epoca(li, dia):
            continue
        if "aulas" in li and li["aulas"] != aulas:
            continue
        r += [f"{v[0][1] // 60:02d}:{v[0][1] % 60:02d}" for v in circuitos.viagens(li) if v[0][0] == de]
    return sorted(r)


SEG, QUI, SAB, DOM = D(2027, 1, 11), D(2027, 1, 14), D(2027, 1, 9), D(2027, 1, 10)
p = partidas("barcos_algarve", "Guadiana", SEG, "Vila Real de Santo António (cais)")
ok("Guadiana: hora de Portugal, 09:30 a 17:00", p[0] == "09:30" and p[-1] == "17:00" and len(p) == 9, p)
p = partidas("barcos_algarve", "Guadiana", DOM, "Ayamonte (cais)")
ok("Guadiana ao domingo: 6 barcos, o primeiro às 10:15", len(p) == 6 and p[0] == "10:15", p)
ok("Armona no inverno", partidas("barcos_algarve", "Armona", SEG, "Olhão (cais)") == ["08:30", "12:00", "15:00", "17:00"])
p = partidas("barcos_algarve", "Armona", D(2027, 7, 14), "Olhão (cais)")
ok("Armona em julho: 13 barcos", len(p) == 13 and p[-1] == "20:00", p)
ok("Armona: o das 07:15 não anda ao sábado", "07:15" in partidas("barcos_algarve", "Armona", D(2027, 7, 14), "Ilha da Armona (cais)") and "07:15" not in partidas("barcos_algarve", "Armona", D(2027, 7, 17), "Ilha da Armona (cais)"))
ok("Culatra/Farol no inverno: 4 barcos", partidas("barcos_algarve", "Culatra", SEG, "Olhão (cais)") == ["07:00", "11:00", "15:00", "18:30"])
ok("Culatra/Farol em agosto: 7 barcos", len(partidas("barcos_algarve", "Culatra", D(2027, 8, 11), "Olhão (cais)")) == 7)
ok("Praia de Faro em janeiro", partidas("barcos_algarve", "Praia de Faro", SEG, "Praia de Faro (cais)") == ["10:30", "11:40", "12:50", "15:00", "16:20"])
ok("Praia de Faro todos os meses", all(partidas("barcos_algarve", "Praia de Faro", D(2027, m, 15), "Faro (Porta Nova)") for m in range(1, 13)))
ok("Ilha Deserta e Tavira no inverno", len(partidas("barcos_algarve", "Ilha Deserta", SEG, "Faro (Porta Nova)")) == 5 and len(partidas("barcos_algarve", "Quatro Águas", SEG, "Quatro Águas (cais)")) == 7)
p = partidas("barco_figueira", "Barco", SAB, "Figueira da Foz (cais norte)")
ok("Figueira: 15 barcos, o último depois da meia-noite", len(p) == 15 and p[-1] == "24:10", p)
ok("Arruda: C1 à segunda, C3 à quinta", len(partidas("tua_casa_arruda", "C1", SEG, "Arruda (Terminal)")) == 2 and not partidas("tua_casa_arruda", "C1", QUI, "Arruda (Terminal)") and len(partidas("tua_casa_arruda", "C3", QUI, "Arruda (Terminal)")) == 2)
ok("Moimenta: urbano 6 voltas ao dia útil", partidas("moimenta_sim", "Urbano", QUI, "Central de Camionagem") == ["07:40", "09:00", "11:20", "14:00", "17:15", "18:30"])
ok("Moimenta: Alvite só à quinta", partidas("moimenta_sim", "Alvite", QUI, "Porto da Nave") == ["08:35"] and not partidas("moimenta_sim", "Alvite", SEG, "Porto da Nave"))
ok("Armamar: Goujoim à quinta", partidas("armamar_sim", "Goujoim", QUI, "Goujoim") == ["09:13"])
ok("Tarouca nas aulas: linha 1 às 07:10 e 08:10", partidas("tarouca_municipal", "1", SEG, "Várzea da Serra") == ["07:10", "08:10"])
ok("Tarouca nas férias: outra rede", not partidas("tarouca_municipal", "1", D(2026, 12, 30), "Várzea da Serra") and partidas("tarouca_municipal", "F6", D(2026, 12, 30), "Várzea da Serra") == ["07:50"])
ok("Melgaço: nas férias só segundas e sextas", not partidas("melgaco_municipal", "ME02", D(2026, 12, 30), "Castro Laboreiro") and partidas("melgaco_municipal", "ME02", D(2026, 12, 28), "Castro Laboreiro") == ["08:05"])
ok("Portalegre – Estação da CP todos os dias", len(partidas("smat_portalegre", "Estação CP", SEG, "Tarro")) == 4 and len(partidas("smat_portalegre", "Estação CP", DOM, "Tarro")) == 4)
ok("ATF linha 7 com a ponte do Ourondinho cortada", partidas("atf_fundao", "7", SEG, "Bouça") == ["07:15", "08:05", "12:45", "17:30"], partidas("atf_fundao", "7", SEG, "Bouça"))
ok("ATF linha 1: Covilhã nas aulas", partidas("atf_fundao", "1", SEG, "Covilhã") == ["11:00", "13:30", "17:30", "18:30"], partidas("atf_fundao", "1", SEG, "Covilhã"))
ok("ATF: nada ao fim de semana", not any(partidas("atf_fundao", l, d, o) for d in (SAB, DOM) for l, o in (("1", "Covilhã"), ("3", "Barco"), ("17", "Seia"), ("Vide", "Vide"))))
ok("ATF linha 20 nas férias: só à quarta", partidas("atf_fundao", "20", D(2026, 12, 30), "Seia") == ["12:15"] and not partidas("atf_fundao", "20", D(2026, 12, 29), "Seia"))
ok("ATF 15 linhas", len({x["linha"] for x in C["atf_fundao"]["linhas"]}) == 15)
p = partidas("sintra_434", "434", DOM, "Sintra (Estação)")
ok("Sintra 434: 08:50 a 18:40, de 10 em 10 minutos, todos os dias", p[0] == "08:50" and p[-1] == "18:40" and len(p) == 60, p)
v = [x for li in C["sintra_434"]["linhas"] for x in circuitos.viagens(li)]
ok("Sintra: último da Pena às 19:08 e de Monserrate às 18:52", max(m for x in v for q, m, *_ in x if q == "Palácio da Pena") == 19 * 60 + 8 and max(m for x in v for q, m, *_ in x if q == "Palácio de Monserrate") == 18 * 60 + 52)
ok("Flexibus: Caparica só nas aulas, Pêra nos dias úteis", len(partidas("flexibus_almada", "Caparica", SEG, "Lazarim (Alma Sã)")) == 8 and not partidas("flexibus_almada", "Caparica", D(2026, 12, 30), "Lazarim (Alma Sã)") and len(partidas("flexibus_almada", "Pêra", D(2026, 12, 30), "Funchalinho")) == 8)
ok("Nisa: Falagueira à segunda, Alpalhão à sexta, nada à quinta", partidas("nisa_social", "Seg M", SEG, "Falagueira") == ["09:00"] and partidas("nisa_social", "Sex", D(2027, 1, 15), "Alpalhão") == ["13:30"] and not any(partidas("nisa_social", l["linha"], QUI, l["grelha"][0][0]) for l in C["nisa_social"]["linhas"]))
ok("Nisa: regressos às 11:30 e às 15:45", {l["grelha"][0][1] for l in C["nisa_social"]["linhas"] if l["sentido"] == 1} == {"11:30", "15:45"})
p = partidas("moura_urbano", "TU", SEG, "Largo de São Francisco")
ok("Moura: 8 voltas entre as 8h e as 13h", len(p) == 8 and p[0] == "08:00" and p[-1] == "12:22", p)
ok("ligação nova numa página dos folhetos dá aviso", circuitos.ligacoes('<a href="/wp-content/uploads/2027/01/NOVO.pdf">', C["atf_fundao"]["paginas"]["https://atf.pt/covilha-barco/"]["padrao"]) == ["wp-content/uploads/2027/01/NOVO.pdf"])
mal = []
for rede in ("barcos_algarve", "barco_figueira", "tua_casa_arruda", "moimenta_sim", "armamar_sim", "tarouca_municipal", "melgaco_municipal"):
    for li in C[rede]["linhas"]:
        for v in circuitos.viagens(li):
            ps = circuitos.com_lugar(v, C[rede]["sitios"])
            for a, b in zip(ps, ps[1:]):
                m = stepp.metros(a[1:3], b[1:3])
                if b[3] < a[3] or (m > 2500 and m * .06 / max(b[3] - a[3], 1) > 90):
                    mal.append((rede, li["linha"], a[0], b[0], round(m), b[3] - a[3]))
ok("sem saltos impossíveis nem horas a andar para trás", not mal, mal)
so_natal = {"smat_portalegre": {**C["smat_portalegre"], "linhas": [x for x in C["smat_portalegre"]["linhas"] if "datas" in x]}}
ok("o vigia avisa antes de o horário acabar", ("smat_portalegre", "2", D(2027, 1, 3)) in circuitos.a_acabar(so_natal, D(2026, 12, 31)))
ok("e cala-se quando o horário seguinte já está lido (a_partir)", not [x for x in circuitos.a_acabar(C, D(2026, 12, 31)) if x[0] == "smat_portalegre"])
ok("o vigia avisa do fim do inverno nos barcos", {x[1] for x in circuitos.a_acabar(C, D(2027, 3, 20)) if x[0] == "barcos_algarve"} >= {"Ilha Deserta"} or C["barcos_algarve"]["linhas"][-1].get("ate") != "03-27")
sys.exit(1 if erros else 0)
