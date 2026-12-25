#!/usr/bin/env python3
"""Leitura automática dos avisos dos dias festivos (festivos_leitor.py), com os textos publicados em dezembro de 2026.
Uso: python auditoria/test_festivos_leitor.py   (a partir da raiz do repositório)"""
import datetime, os, sys
sys.path.insert(0, os.getcwd())
import festivos_leitor as fl
falhas = 0
def ok(nome, cond, extra=""):
    global falhas
    falhas += not cond; print("OK     " if cond else "FALHOU ", nome, "" if cond else extra)
D = datetime.date
REF, V, N, X, A = D(2026, 12, 23), D(2026, 12, 24), D(2026, 12, 25), D(2026, 12, 31), D(2027, 1, 1)
def le(t): return {d: {k: v for k, v in r.items() if k != "parte"} for d, r in fl.regras_do_texto(t, REF).items()}
def caso(nome, texto, esperado):
    r = {d: x for d, x in le(texto).items() if x}
    ok(nome, r == esperado, r)

caso("TUB (Braga)", """Alterações de horários: Natal e Passagem de Ano 2026
Dia 24 de dezembro: Serão praticados os horários de sábado e interrompemos a atividade a partir das 18h;
Dia 25 de dezembro: iniciamos a atividade a partir das 10h:
Dia 31 de dezembro: Serão praticados os horários de sábado e a atividade será interrompida a partir das 19h;
Dia 1 de janeiro de 2027: Iniciamos a atividade a partir das 10h
Alterações de horários das linhas 2, 7, 40, 41, 45, 66, 95 e 96 podem ser consultados nas imagens abaixo:""",
     {V: {"base": "sabado", "fecha": "18:00"}, N: {"abre": "10:00"}, X: {"base": "sabado", "fecha": "19:00"}, A: {"abre": "10:00"}})
caso("Mobilis (Leiria)", "18 de Dezembro de 2026\nAviso: Horários Época Festiva 2026/2027\nNos dias 24 e 31 de dezembro apenas se realizam os serviços até às 18h35. Nos feriados de 25 dezembro e 01 janeiro, não se realiza qualquer serviço.",
     {V: {"ultima": "18:35"}, X: {"ultima": "18:35"}, N: {"base": "nenhum"}, A: {"base": "nenhum"}})
caso("TCB (Barreiro)", """Informamos que, entre 21 e 31 de dezembro , estarão em vigor os horários correspondentes ao período de Férias Escolares. 📅 24 e 31 de dezembro
Considerando as tolerâncias de ponto concedidas pelo Governo, nestes dois dias serão aplicados os horários de «Dias Úteis», com a supressão dos serviços Expresso e das Carreiras 4 e 8.
Na véspera de Natal e na véspera de Ano Novo, o serviço dos TCB será suspenso a partir das 21h00 , mantendo-se até essa hora as circulações programadas.
⚠️ A circulação da Carreira 6, com partida de Coina às 21h01, será assegurada.""",
     {V: {"base": "dia", "fecha": "21:00"}, X: {"base": "dia", "fecha": "21:00"}})
caso("SMTUC (Coimbra)", """informam que nos dias 24 e 31 de dezembro, vigoram os horários referentes aos sábados. No dia 24 de dezembro, a rede não vai funcionar no período noturno, fazendo as últimas viagens até cerca das 21h00.
26 de dezembro 2026 e 2 de janeiro 2027
Vigoram os horários referentes aos domingos e feriados em toda a rede de transportes.""",
     {V: {"base": "sabado"}, X: {"base": "sabado"}, D(2026, 12, 26): {"base": "domingo"}, D(2027, 1, 2): {"base": "domingo"}} | {V: {"base": "sabado", **({"ultima": "21:00"} if "ultima" in le("No dia 24 de dezembro, fazendo as últimas viagens até cerca das 21h00.").get(V, {}) else {})}})
caso("TUBA (Barcelos): sem serviço; os últimos por linha ficam para conferir", """a oferta de serviços Tuba Urbano, sofrerá alterações.
Assim, dia 25 de dezembro de 2026 e 1 de janeiro de 2027 , não serão realizados serviços de transporte.
Nos dias 24 e 31 de dezembro de 2026 , não se realizarão todos os serviços. Segue baixo a informação relativa ao último serviço a realizar por linha:
• U1 - O último horário será às 17h45 Estádio e término às 18h45 Estádio. Os horários das 18h15 em diante não se realizarão.""",
     {N: {"base": "nenhum"}, A: {"base": "nenhum"}})
caso("Busway (Aveiro)", """os horários das nossas linhas sofrem ajustes nos dias 24/dez, 25/dez, 31/dez e 1/jan.
Dias 24 e 31 de dezembro serão realizados horários de domingo , com a exceção da linha 19 onde serão praticados horários de sábado . As últimas partidas serão pelas 18h00 com os detalhes listados abaixo. Nestes dias a nossa Bilheteira no Terminal Rodoviário de Aveiro encerra às 18h00.
Nos dias 25 de dezembro e 1 de janeiro apenas estarão em operação as linhas 18 e 36
conforme os horários ilustrados abaixo.""",
     {V: {"base": "domingo", "ultima": "18:00"}, X: {"base": "domingo", "ultima": "18:00"}, N: {"so_linhas": ["18", "36"]}, A: {"so_linhas": ["18", "36"]}})
caso("Cávado Mobilidade (PDF)", """ Nos dias 25 de dezembro de 2026 e 1 de janeiro de 2027, não haverá serviços disponíveis.

 Nos dias 24 e 31 de dezembro de 2026, os serviços serão realizados como habitualmente,
 com exceção dos seguintes serviços que não se realizarão:
 100 19:30 Braga - Arcos""", {N: {"base": "nenhum"}, A: {"base": "nenhum"}})
caso("Funchal", "Dia 24/12/2026 . Serviço - Sábado. Dia 25/12/2026 (Natal) . Não se efetuam viagens. Dia 31/12/2026 . Serviço – Sábado. Dia 01/01/2027 . Serviço - Domingo/Feriado.",
     {V: {"base": "sabado"}, N: {"base": "nenhum"}, X: {"base": "sabado"}, A: {"base": "domingo"}})
caso("horário das bilheteiras não é horário dos autocarros", "Dia 24 e 31 de dezembro 2026: a bilheteira funciona até às 17h00. Dia 25 de dezembro de 2026, as bilheteiras estarão encerradas.", {})
caso("texto sem dias festivos não dá regras", "A partir de 2 de novembro o Terminal passará a funcionar 24 horas por dia.", {})

UNIR = """UNIR com horários especiais de Natal
A rede UNIR vai funcionar com horários especiais nos dias 24 e 25 de dezembro.
Lote 1 – Matosinhos, Maia e Trofa
Nos concelhos de Matosinhos, Maia e Trofa, no dia 24 de dezembro (véspera de Natal), o serviço termina às 18h00.
No dia 25 de dezembro (dia de Natal), as operações terão início às 08h00.
Lote 2 – Gondomar, Valongo, Paredes e Santo Tirso
Nos municípios de Gondomar, Valongo, Paredes e Santo Tirso, o serviço também termina às 18h00 no dia 24 de dezembro.
No dia de Natal, os autocarros começam a circular a partir das 08h00.
Lote 3 – Vila do Conde e Póvoa de Varzim
Nos concelhos de Vila do Conde e Póvoa de Varzim, o serviço termina mais cedo na véspera de Natal, estando previsto o encerramento da operação às 17h30 do dia 24 de dezembro.
Já no dia 25 de dezembro, não haverá serviço de transporte neste lote.
Lote 4 – Vila Nova de Gaia e Espinho
Em Vila Nova de Gaia e Espinho, os autocarros vão circular até às 18h30 no dia 24 de dezembro.
No dia de Natal, a operação será retomada a partir das 08h00.
Lote 5 – Santa Maria da Feira, São João da Madeira
o serviço também termina às 18h00 no dia 24 de dezembro.
No dia de Natal, os autocarros não circulam.
A UNIR recomenda aos passageiros que tenham em consideração estas alterações."""
r = fl.regras_da_unir(UNIR, REF)
ok("UNIR: os 5 lotes, véspera e dia", r == {"1": {V: {"ultima": "18:00"}, N: {"abre": "08:00"}}, "2": {V: {"ultima": "18:00"}, N: {"abre": "08:00"}}, "3": {V: {"ultima": "17:30"}, N: {"base": "nenhum"}},
                                            "4": {V: {"ultima": "18:30"}, N: {"abre": "08:00"}}, "5": {V: {"ultima": "18:00"}, N: {"base": "nenhum"}}}, r)

conf = [{"feeds": ["tub_braga"], "dias": ["2026-12-31"], "fecha": "19:00", "linhas": {}}, {"feeds": ["unirh"], "dias": ["2027-01-01"], "operadores": ["A", "B"], "abre": "08:00", "previsto": ["2027-01-01"]}]
lidas = [{"feeds": ["tub_braga"], "dias": ["2026-12-31"], "fecha": "20:00"}, {"feeds": ["unirh"], "dias": ["2027-01-01"], "operadores": ["A"], "abre": "10:00"}, {"feeds": ["guimabus"], "dias": ["2026-12-31"], "ultima": "20:00"}]
c = fl.combinar(conf, lidas)
ok("a regra conferida ganha à lida", [x["fecha"] for x in c if x["feeds"] == ["tub_braga"]] == ["19:00"])
ok("uma hora só prevista dá lugar à publicada, empresa a empresa", sorted((x["operadores"][0], x["abre"]) for x in c if x["feeds"] == ["unirh"]) == [("A", "10:00"), ("B", "08:00")], c)
ok("um operador novo entra sozinho", any(x["feeds"] == ["guimabus"] for x in c))

PAG = {"https://www.mobilis.pt/": b'<a href="https://mobilis.pt/n/aviso-horarios-epoca-festiva/">Aviso: Hor\xc3\xa1rios \xc3\x89poca Festiva</a><a href="/loja-natal">Loja de Natal</a>',
       "https://mobilis.pt/n/aviso-horarios-epoca-festiva/": "<p>Nos dias 24 e 31 de dezembro apenas se realizam os serviços até às 18h35.</p>".encode()}
def pedir(u):
    if u in PAG: return PAG[u]
    raise RuntimeError("HTTP 403")
regras, por_ler, fal = fl.ler(REF, pedir=pedir, log=lambda *_: None)
ok("do site à regra, e os sites em baixo não param os outros", [(x["feeds"], x["dias"], x["ultima"]) for x in regras] == [(["mobilis_leiria"], ["2026-12-24"], "18:35"), (["mobilis_leiria"], ["2026-12-31"], "18:35")] and len(fal) >= 9, (regras, fal))
PAG["https://www.transportes-online.info/2026/12/"] = ("<div>" + UNIR.replace("\n", "</div><div>") + "</div>").encode()
u = [x for x in fl.ler(REF, pedir=pedir, log=lambda *_: None)[0] if x["feeds"] == ["unirh"]]
ok("UNIR: o resumo diz a zona", {x["resumo"] for x in u if x["operadores"] == ["VZAS3"]} == {"Gaia e Espinho: termina às 18h30", "Gaia e Espinho: começa às 08h00"}, u)
sys.exit(1 if falhas else 0)
