#!/usr/bin/env python3
"""Mobicab (Castelo Branco) e Urbanos de Vila Real (pdf_rodonorte.py): horários em PDF -> GTFS. Regiões que faltavam
(01/12/2026). Verifica: épocas por coluna (PE, A, FPE, E, AG…), dias da tabela pela célula ao alto à esquerda de cada
grupo de colunas (dias úteis | domingos), horas coladas com um só espaço, linha sem «Ida», zona de Vila Real fora do
nome, número da linha a partir do nome do ficheiro e os novos códigos de época no calendário.
Uso: python auditoria/test_pdf_rodonorte.py   (a partir da raiz do repositório; falha com exit 1)"""
import datetime as dt, os, sys
sys.path.insert(0, os.getcwd())
import pdf_rodonorte as r
import pdf_vdl as v

falhas = 0
def ok(nome, cond, extra=""):
    global falhas
    if not cond: falhas += 1
    print(("OK     " if cond else "FALHOU "), nome, extra)

t = r.ler_pdf(open("auditoria/amostras/mobicab_104.txt", encoding="utf-8").read(), "104")
ok("nome da linha em duas linhas", t["nome"] == "Castelo Branco - Monforte da Beira (por Lentiscais)", t["nome"])
ida = t["sentidos"]["IDA"]
ok("épocas e dias: dias úteis à esquerda, domingos na última coluna", ida["codigos"] == ["E-U", "A-U", "E-U", "A-U", "A-DF"], str(ida["codigos"]))
ok("horas da 1.ª paragem", ida["paragens"][0] == ("C.C. Transportes C", [39600, 50400, 63900, 68700, 50400]), str(ida["paragens"][0]))
ok("volta lida", t["sentidos"]["VOLTA"]["codigos"] == ["A-U", "E-U"])

t = r.ler_pdf(open("auditoria/amostras/mobicab_103.txt", encoding="utf-8").read(), "103")
ok("horas coladas com um espaço («13:40 17:30»)", t["sentidos"]["IDA"]["paragens"][0] == ("Alcains - Escolas", [49200, 63000]), str(t["sentidos"].get("IDA", {}).get("paragens", [None])[0]))

t = r.ler_pdf(open("auditoria/amostras/vilareal_1e.txt", encoding="utf-8").read(), "1")
p0 = t["sentidos"]["IDA"]["paragens"][0]
ok("Vila Real: a zona não entra no nome", p0[0] == "Lordelo", p0[0])
ok("Vila Real: «-» = não passa", p0[1][2] is None and p0[1][0] == 26400)
ok("Vila Real: época E = dias de aulas", set(t["sentidos"]["IDA"]["codigos"]) == {"E-U"})

ok("número da linha pelo ficheiro (Vila Real)", r.linha_do_ficheiro("vilareal", "l3_axag_14813793216b0d653b16e08.pdf") == "L3")
ok("número da linha pelo ficheiro (Mobicab)", r.linha_do_ficheiro("mobicab", "https://mobicab.pt/wp-content/uploads/2025/07/101.pdf") == "101")
ok("dias da tabela", (r.dias_da_tabela("Dias úteis"), r.dias_da_tabela("Sábados"), r.dias_da_tabela("Domingos ou feriados"),
                      r.dias_da_tabela("Terças, Quartas, Quintas, Sextas (expeto feriados)"), r.dias_da_tabela("Dias Mercado (expeto feriados)"))
   == ("U", "S", "DF", "3456", "MERC"))

D = dt.date
ok("I (inverno) não circula em agosto", v.circula("INV-U", D(2027, 8, 3)) is False and v.circula("INV-U", D(2026, 12, 2)) is True)
ok("V (verão) só em julho e agosto", v.circula("VER-U", D(2027, 7, 5)) is True and v.circula("VER-U", D(2026, 12, 2)) is False)
ok("FE1 = férias menos agosto", v.circula("FEXAGO-U", D(2026, 12, 22)) is True and v.circula("FEXAGO-U", D(2027, 8, 3)) is False)
ok("dias de mercado (sem datas): fora", v.circula("A-MERC", D(2026, 12, 2)) is False)
ok("PDFs conhecidos para quando a página falha", len(r.CONHECIDOS["vilareal"]) >= 15 and len(r.CONHECIDOS["mobicab"]) >= 15)
ok("redes configuradas", {"mobicab", "vilareal"} <= set(v.REDES) and {"mobicab", "vilareal"} <= set(r.REDES))

print(f"\n{'TUDO OK' if not falhas else f'{falhas} FALHAS'}")
sys.exit(1 if falhas else 0)
