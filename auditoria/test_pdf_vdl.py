#!/usr/bin/env python3
"""MobiViseuDãoLafões (pdf_vdl.py): horários em PDF -> GTFS. Região que faltava (01/12/2026: ~6 mil paragens do OSM sem
nenhuma da PAROU a 500 m). Verifica: leitura das duas tabelas lado a lado (IDA e VOLTA), «-» = não passa, continuação
na página seguinte com as mesmas colunas, dias de cada código (escolar, férias, dias da semana, feriados), encaixe das
paragens no OSM pelo nome e pela ordem (sem ir buscar uma paragem com o mesmo nome noutra aldeia) e o GTFS final.
Uso: python auditoria/test_pdf_vdl.py   (a partir da raiz do repositório; falha com exit 1)"""
import csv, datetime as dt, io, os, sys, zipfile
sys.path.insert(0, os.getcwd())
import pdf_vdl as v

falhas = 0
def ok(nome, cond, extra=""):
    global falhas
    if not cond: falhas += 1
    print(("OK     " if cond else "FALHOU "), nome, extra)

t350 = v.ler_pdf(open("auditoria/amostras/vdl_350.txt", encoding="utf-8").read())
ok("linha e nome", (t350["linha"], t350["nome"]) == ("350", "Caparrosa - Tondela"), str((t350["linha"], t350["nome"])))
ida, volta = t350["sentidos"]["IDA"], t350["sentidos"]["VOLTA"]
ok("códigos da ida", ida["codigos"] == ["FE-U", "FE-2", "E-U", "A-2", "E-2356"], str(ida["codigos"]))
ok("códigos da volta", volta["codigos"] == ["A-2", "E-4", "FE-U", "E-2356"], str(volta["codigos"]))
p0 = ida["paragens"][0]
ok("1.ª paragem da ida", p0[0] == "Caparrosa - Rotunda" and p0[1][:4] == [7*3600+600, 7*3600+1200, 7*3600+49*60, 11*3600+55*60] and p0[1][4] is None, str(p0))
v0 = volta["paragens"][0]
ok("1.ª paragem da volta (tabela da direita)", v0[0] == "Tondela - Centro Coordenação de Transportes" and v0[1] == [11*3600, 13*3600+50*60, 17*3600+50*60, 18*3600+5*60], str(v0))
v4 = volta["paragens"][4]
ok("«-» = não passa", v4[0] == "Molelos - Salgueiral" and v4[1] == [None, None, 17*3600+54*60, None], str(v4))

t11 = v.ler_pdf(open("auditoria/amostras/vdl_11.txt", encoding="utf-8").read())
ok("continuação na página seguinte junta-se à mesma tabela", len(t11["sentidos"]["IDA"]["paragens"]) == 7 and t11["sentidos"]["IDA"]["paragens"][-1][0] == "Cubos",
   str([n for n, _ in t11["sentidos"]["IDA"]["paragens"]]))

D = dt.date
ok("E-U num dia de aulas", v.circula("E-U", D(2026, 12, 2)) is True)
ok("E-U nas férias de Natal", v.circula("E-U", D(2026, 12, 22)) is False)
ok("FE-U nas férias de Natal", v.circula("FE-U", D(2026, 12, 22)) is True)
ok("A-U num feriado (8/12)", v.circula("A-U", D(2026, 12, 8)) is False)
ok("A-2 só à segunda", v.circula("A-2", D(2026, 12, 7)) is True and v.circula("A-2", D(2026, 12, 9)) is False)
ok("E-2356 não à quarta", v.circula("E-2356", D(2026, 12, 9)) is False and v.circula("E-2356", D(2026, 12, 10)) is True)
ok("A-S ao sábado", v.circula("A-S", D(2026, 12, 5)) is True and v.circula("A-S", D(2026, 12, 6)) is False)
ok("EPAR só em meses pares", v.circula("EPAR-U", D(2026, 12, 2)) is True and v.circula("EIMP-U", D(2026, 12, 2)) is False)
ok("mercado de Aguiar da Beira (datas não publicadas): fora", v.circula("A-MAGB", D(2026, 12, 7)) is False)
ok("código desconhecido: None", v.circula("ZZ-U", D(2026, 12, 2)) is None)

# Encaixe no OSM: «Grijó (X)» existe em duas aldeias; tem de escolher a que fica perto das outras paragens
osm = [[40.80, -7.93, "Adenodeiro (Centro)", "CDR_1605", "MobiViseuDãoLafões", ""],
       [40.805, -7.925, "Cela (X)", "CDR_1", "MobiViseuDãoLafões", ""],
       [40.81, -7.92, "Grijó (X)", "CDR_2", "MobiViseuDãoLafões", ""],
       [40.60, -7.70, "Grijó (X)", "XX_9", "MobiViseuDãoLafões", ""],
       [40.815, -7.915, "Mamouros (Largo Café Estrela)", "CDR_3", "MobiViseuDãoLafões", ""]]
P = v.Paragens(osm)
nomes = ["Adenodeiro - Centro", "Cela (X)", "Grijó (X)", "Mamouros - Tv. da Estrela", "Aldeia Inexistente"]
horas = [[7*3600], [7*3600+120], [7*3600+240], [7*3600+360], [7*3600+420]]
e = P.encaixar(nomes, horas)
ok("nome do PDF «Adenodeiro - Centro» = OSM «Adenodeiro (Centro)»", e[0] and e[0][0]["ref"] == "CDR_1605" and e[0][1], str(e[0]))
ok("«Grijó (X)» da aldeia certa, não o de 25 km", e[2] and e[2][0]["ref"] == "CDR_2", str(e[2] and e[2][0]["ref"]))
ok("paragem da mesma localidade quando o nome não bate (aproximada)", e[3] and e[3][0]["ref"] == "CDR_3" and not e[3][1], str(e[3]))
ok("sem correspondência: fica de fora", e[4] is None)

corpo, rel = v.construir_gtfs([t350], osm + [[40.70, -8.10, "Caparrosa (Rotunda)", "TND_1", "MobiViseuDãoLafões", ""],
                                         [40.705, -8.105, "Caparrosa - Centro", "TND_2", "MobiViseuDãoLafões", ""]],
                              D(2026, 12, 2), 7, log=lambda *a: None)
z = zipfile.ZipFile(io.BytesIO(corpo))
ok("GTFS com os ficheiros todos", {"agency.txt", "stops.txt", "routes.txt", "trips.txt", "stop_times.txt", "calendar_dates.txt"} <= set(z.namelist()))
paragens = list(csv.DictReader(io.TextIOWrapper(z.open("stops.txt"), "utf-8")))
ok("paragens com o nome do horário oficial", any(p["stop_name"] == "Caparrosa - Rotunda" for p in paragens), str([p["stop_name"] for p in paragens]))

# Lamego: cabeçalho em duas linhas («IDA  E A E E» por cima de «OUTBOUND  U U 235 46»)
tl = v.ler_pdf(open("auditoria/amostras/lamego_101.txt", encoding="utf-8").read())
ok("Lamego: cabeçalho de duas linhas", tl["linha"] == "101" and tl["sentidos"]["IDA"]["codigos"] == ["E-U", "A-U", "E-235", "E-46", "FE-U", "E-U", "FE-U"],
   str(tl["sentidos"].get("IDA", {}).get("codigos")))
ok("Lamego: horas na coluna certa", tl["sentidos"]["IDA"]["paragens"][0][1] == [None, 39600, 50400, 50400, 50400, 62400, 62400],
   str(tl["sentidos"]["IDA"]["paragens"][0]))
ok("Lamego: configurada", v.REDES["lamego"]["ficheiro"].format(n=101) == "LINHA_101.pdf")

ok("lista de linhas conhecidas (a página só as mostra com JavaScript)", len(v.LINHAS_CONHECIDAS) >= 150 and "901" in v.LINHAS_CONHECIDAS)

# Encaixe pelo percurso da linha no OSM (encaixe_percursos.py): 692 Penalva do Castelo - Viseu
import encaixe_percursos as E  # noqa: E402
perc = [[(40.68, -7.70, "Penalva do Castelo (Junta de Freguesia de Ínsua)", "PCT_0011", "platform"), (40.681, -7.71, "EM603 (Ínsua)", "PCT_0007", "platform"),
         (40.682, -7.72, "EM603 (Urgueirinho)", "PCT_0006", "platform"), (40.683, -7.73, "EM603 (Quinta da Regada da Pedra)", "PCT_1017", "platform"),
         (40.684, -7.735, "EM603 (Quinta da Regada da Pedra)", "PCT_1016", "platform"), (40.685, -7.74, "EM603 (Roriz)", "PCT_1008", "platform"),
         (40.686, -7.75, "N16-Prime A", "VIS_3014-1", "platform"), (40.687, -7.76, "EM603 (Atalaia)", "PCT_1010", "platform")]]
pdf = ["Penalva do Castelo - J. F. de Ínsua", "Ínsua", "Urgueirinho", "Quinta da Regada da Pedra - Café Rato", "Quinta da Regada da Pedra - R. do Cambão",
       "Roriz - Fontanário", "Fábrica das Tintas", "Atalaia - Bairro Novo"]
r = E.encaixar(pdf, [[28800 + 60 * i] for i in range(8)], perc)
ok("alinhado por ordem: cada paragem no seu sítio, sem duas no mesmo", [x and x[3] for x in r] == ["PCT_0011", "PCT_0007", "PCT_0006", "PCT_1017", "PCT_1016", "PCT_1008", "VIS_3014-1", "PCT_1010"], str([x and x[3] for x in r]))
r = E.encaixar(pdf[:3] + ["Aldeia Que Não Está", "Outra Aldeia"] + pdf[7:], [[28800 + 60 * i] for i in range(6)], perc)
ok("sem certeza (nº de paragens diferente entre âncoras) fica sem lugar", r[3] is None and r[4] is None and r[5] and r[5][3] == "PCT_1010", str(r))
ok("percurso de outra linha não serve", E.encaixar(["Porto", "Gaia", "Espinho"], [[1], [2], [3]], perc) == [None] * 3)

print(f"\n{'TUDO OK' if not falhas else f'{falhas} FALHAS'}")
sys.exit(1 if falhas else 0)
