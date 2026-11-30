#!/usr/bin/env python3
"""Faial (Farias) e Pico (UTC Pico): das tabelas transcritas dos PDFs ao GTFS (sem rede).
Uso: python auditoria/test_acores_ilhas.py"""
import csv
import datetime
import io
import os
import re
import sys
import zipfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import acores_ilhas as A  # noqa: E402

falhas = 0


def ok(nome, cond, extra=""):
    global falhas
    if not cond:
        falhas += 1
    print("OK     " if cond else "FALHOU ", nome, extra if not cond else "")


D = datetime.date
QUA = D(2026, 12, 2)    # quarta, período escolar
QUI = D(2026, 12, 3)    # quinta, período escolar
SAB = D(2026, 12, 5)
DOM = D(2026, 12, 6)
FER = D(2026, 12, 8)    # terça, feriado nacional
FERIAS = D(2026, 12, 22)  # terça, férias de Natal


def gtfs(rede, hoje=D(2026, 11, 30), dias=400):
    corpo, rel = A.construir_gtfs(rede, hoje=hoje, dias=dias)
    z = zipfile.ZipFile(io.BytesIO(corpo))
    ler = lambda n: list(csv.DictReader(io.StringIO(z.read(n).decode())))  # noqa: E731
    return {n[:-4]: ler(n) for n in z.namelist()}, rel


def seg(hms):
    h, m, s = map(int, hms.split(":"))
    return h * 3600 + m * 60 + s


def viagens_do_dia(g, d):
    servs = {c["service_id"] for c in g["calendar_dates"] if c["date"] == f"{d:%Y%m%d}" and c["exception_type"] == "1"}
    return [t for t in g["trips"] if t["service_id"] in servs]


def partidas(g, d, nome_paragem, rota=None):
    """Horas (HH:MM) a que as viagens do dia passam numa paragem com este nome."""
    ids = {t["trip_id"] for t in viagens_do_dia(g, d) if rota is None or t["route_id"] == rota}
    pid = {s["stop_id"] for s in g["stops"] if s["stop_name"] == nome_paragem}
    return sorted(x["departure_time"][:5] for x in g["stop_times"] if x["trip_id"] in ids and x["stop_id"] in pid)


# ---------------------------------------------------------------- calendário
ok("Páscoa de 2027 a 28/3", A.pascoa(2027) == D(2027, 3, 28))
ok("Dia dos Açores 2027 (17/5) é feriado", A.feriado(D(2027, 5, 17)) and not A.feriado(D(2027, 5, 18)))
ok("Corpo de Deus e Sexta-feira Santa são feriados", A.feriado(D(2027, 5, 27)) and A.feriado(D(2027, 3, 26)))
ok("período escolar: 2/12 sim, férias de Natal e Carnaval não", A.escolar(QUA) and not A.escolar(FERIAS) and not A.escolar(D(2027, 2, 9)))
ok("período escolar acaba a 11/6/2027 e recomeça a meio de setembro",
   A.escolar(D(2027, 6, 11)) and not A.escolar(D(2027, 6, 14)) and not A.escolar(D(2027, 9, 10)) and A.escolar(D(2027, 9, 13)))
_cal, oficial = A.calendario_escolar(2027)
ok("ano letivo 2027/28 sem calendário oficial: regra aproximada (para a vigia avisar)", not oficial)
ok("tipos de dia: escolar 2.ª/3.ª/5.ª só à quinta (não à quarta)", A.ativo(A.UE124, QUI, "pico") and not A.ativo(A.UE124, QUA, "pico"))
ok("tipos de dia: 2.ª/3.ª/4.ª/6.ª à quarta, não à quinta", A.ativo(A.UE1235, QUA, "pico") and not A.ativo(A.UE1235, QUI, "pico"))
ok("feriado: só horário de domingo", A.ativo(A.D, FER, "pico") and not A.ativo(A.S, FER, "pico") and not A.ativo(A.U, FER, "faial"))
ok("Pico em julho e agosto: sem viagens (horários extraordinários à parte)",
   not any(A.ativo(t, D(2027, 7, 14), "pico") for t in A.TIPOS) and A.ativo(A.U, D(2027, 7, 14), "faial"))

# ---------------------------------------------------------------- PDFs
for rede, lista in A.PDFS.items():
    for nome, url, sha in lista:
        ok(f"{rede} {nome}: SHA-256 do PDF", bool(re.fullmatch(r"[0-9a-f]{64}", sha)))
        ok(f"{rede} {nome}: endereço oficial", url is None or url.startswith("https://"))

# ---------------------------------------------------------------- Faial
g, rel = gtfs(A.FAIAL)
print("  ", "; ".join(rel))
ok("Faial: agência no fuso dos Açores", g["agency"][0]["agency_timezone"] == "Atlantic/Azores")
ok("Faial: 4 linhas (1 a 4)", sorted(r["route_short_name"] for r in g["routes"]) == ["1", "2", "3", "4"])
ok("Faial: paragens todas no Faial", all(38.49 < float(s["stop_lat"]) < 38.66 and -28.85 < float(s["stop_lon"]) < -28.58 for s in g["stops"]),
   str([s for s in g["stops"] if not (38.49 < float(s["stop_lat"]) < 38.66)][:3]))
por_viagem = {}
for x in g["stop_times"]:
    por_viagem.setdefault(x["trip_id"], []).append(x)
ok("Faial: horas sempre a andar para a frente",
   all(seg(a["departure_time"]) <= seg(b["departure_time"]) for v in por_viagem.values() for a, b in zip(v, v[1:])))
ok("Faial: viagens com várias paragens do percurso", min(len(v) for v in por_viagem.values()) >= 5, str(min(len(v) for v in por_viagem.values())))
n = len(viagens_do_dia(g, QUA))
ok("Faial: 21 viagens numa quarta de aulas", n == 21, str(n))
n = len(viagens_do_dia(g, FERIAS))
ok("Faial: 21 viagens numa terça de férias (troca as de aulas pelas de fora)", n == 21, str(n))
ok("Faial: 7 viagens ao sábado, 0 ao domingo e no feriado",
   (len(viagens_do_dia(g, SAB)), len(viagens_do_dia(g, DOM)), len(viagens_do_dia(g, FER))) == (7, 0, 0),
   str((len(viagens_do_dia(g, SAB)), len(viagens_do_dia(g, DOM)), len(viagens_do_dia(g, FER)))))
ok("Faial linha 2: Cedros (Praça) às 7h25, 13h25 e 13h55 numa quarta",
   {"07:25", "13:25", "13:55"} <= set(partidas(g, QUA, "Cedros (Praça)", "far_2")), str(partidas(g, QUA, "Cedros (Praça)", "far_2")))
ok("Faial linha 2: saída do Hospital às 15h20 só em aulas, às 16h00 só nas férias",
   "15:20" in partidas(g, QUA, "Hospital da Horta", "far_2") and "16:00" not in partidas(g, QUA, "Hospital da Horta", "far_2")
   and "16:00" in partidas(g, FERIAS, "Hospital da Horta", "far_2") and "15:20" not in partidas(g, FERIAS, "Hospital da Horta", "far_2"))
ok("Faial linha 2: das 16h10 de Cedros pela Rua de Cima (percurso C), em aulas",
   "16:10" in partidas(g, QUA, "Cedros (Polivalente)", "far_2") and any(p.startswith("16:") for p in partidas(g, QUA, "Rua de Cima", "far_2")))
ok("Faial linha 3: Castelo Branco às 8h35 e Capelo às 7h30", "08:35" in partidas(g, QUA, "Castelo Branco (Igreja)", "far_3")
   and "07:30" in partidas(g, QUA, "Capelo (Igreja)", "far_3"))
cb = partidas(g, SAB, "Castelo Branco (Igreja)", "far_3")
ok("Faial linha 3: gralha do sábado (C. Branco 13h55) fica calculada entre 13h15 e 13h55", any("13:16" <= p < "13:55" for p in cb) and "13:55" not in cb, str(cb))
ok("Faial linha 4: Pedro Miguel e Praia ao sábado", partidas(g, SAB, "Pedro Miguel (Igreja)", "far_4") == ["07:25", "13:30"]
   and partidas(g, SAB, "Praia (Largo Coronel Silva Leal)", "far_4") == ["07:35", "13:40"])
ok("Faial linha 1: Flamengos às 9h25 e 15h40", partidas(g, QUA, "Flamengos (Praça)", "far_1") == ["09:25", "15:40"])
st = [x for x in g["stop_times"] if x["timepoint"] == "1"]
ok("Faial: pontos da tabela marcados como horas exatas", len(st) >= 80, str(len(st)))
ok("Faial: calendário cobre a janela pedida", max(c["date"] for c in g["calendar_dates"]) >= "20271201")

# ---------------------------------------------------------------- Pico
g, rel = gtfs(A.PICO)
print("  ", "; ".join(rel))
ok("Pico: agência no fuso dos Açores", g["agency"][0]["agency_timezone"] == "Atlantic/Azores")
ok("Pico: linhas 1 e 2", sorted(r["route_short_name"] for r in g["routes"]) == ["1", "2"])
ok("Pico: paragens todas no Pico", all(38.38 < float(s["stop_lat"]) < 38.58 and -28.56 < float(s["stop_lon"]) < -28.0 for s in g["stops"]))
ok("Pico: Rossio (sem sítio no mapa) fica de fora", not any("Rossio" in s["stop_name"] for s in g["stops"]))
ok("Pico: 34 paragens, sem repetidas", len(g["stops"]) == 34 and len({s["stop_id"] for s in g["stops"]}) == 34, str(len(g["stops"])))
por_viagem = {}
for x in g["stop_times"]:
    por_viagem.setdefault(x["trip_id"], []).append(x)
ok("Pico: horas sempre a andar para a frente",
   all(seg(a["departure_time"]) <= seg(b["departure_time"]) for v in por_viagem.values() for a, b in zip(v, v[1:])))
contas = {d: len(viagens_do_dia(g, d)) for d in (QUA, QUI, SAB, DOM, FER, FERIAS)}
# contadas à mão nas tabelas: quarta de aulas L1 4+6, L2 5+7 (à quinta sai a 2.ª/3.ª/4.ª/6.ª da L1 e da L2 e entra a 2.ª/3.ª/5.ª); férias L1 3+4, L2 3+3
ok("Pico: viagens por dia (quarta, quinta, sábado, domingo, feriado, férias)",
   contas == {QUA: 22, QUI: 21, SAB: 8, DOM: 4, FER: 4, FERIAS: 13}, str(contas))
ok("Pico linha 1: Madalena às 8h00, 15h15 e 17h50 (chegadas) e 17h45 (partida) numa quarta",
   {"08:00", "15:15", "17:50", "17:45"} <= set(partidas(g, QUA, "Madalena", "utcp_1")))
ok("Pico linha 2: Lajes do Pico às 6h45 e 14h05", {"06:45", "14:05"} <= set(partidas(g, QUA, "Lajes do Pico", "utcp_2")))
ok("Pico linha 2: Ribeira do Meio às 17h50 só à quinta (escolar 2.ª/3.ª/5.ª)",
   "17:50" in partidas(g, QUI, "Ribeira do Meio", "utcp_2") and "17:50" not in partidas(g, QUA, "Ribeira do Meio", "utcp_2"))
cand = partidas(g, QUA, "Candelária", "utcp_2")
ok("Pico linha 2: gralha da Candelária (15h50) calculada entre 14h50 e 15h05", any("14:50" <= p <= "15:05" for p in cand) and "15:50" not in cand, str(cand))
ok("Pico: domingo só com o horário de domingos e feriados", partidas(g, DOM, "Madalena", "utcp_1") == ["09:15", "14:50"])
ok("Pico: julho sem viagens", len(viagens_do_dia(g, D(2027, 7, 14))) == 0)

# ---------------------------------------------------------------- construtor diário
import construir_dados as C  # noqa: E402
feeds = {f["id"]: f for f in C.SEED_FEEDS}
ok("construtor: Faial pelos PDFs; Pico pela API pública do mapa da UTC, com os PDFs de reserva",
   feeds.get("farias_faial", {}).get("formato") == "pdf_acores" and feeds.get("utc_pico", {}).get("formato") == "api_eleven"
   and feeds.get("utc_pico", {}).get("reserva_formato") == "pdf_acores")

# ---------------------------------------------------------------- construtor: carregar na base como no dia a dia
import sqlite3  # noqa: E402


def na_base(rede, hoje, dias=120):
    c = sqlite3.connect(":memory:")
    c.executescript(C.SCHEMA_TABLES)
    corpo, _ = A.construir_gtfs(rede, hoje=hoje, dias=dias)
    C.ingest_gtfs(c, "x", corpo, datetime.datetime(hoje.year, hoje.month, hoje.day, 6, 0), preencher_buracos=False)
    return c


def viagens_na_base(c, d):
    return c.execute("""SELECT COUNT(*) FROM trips WHERE feed_id = 'x' AND service_id IN (
        SELECT service_id FROM calendar_dates WHERE feed_id = 'x' AND date = ? AND exception_type = 1)""",
                     (f"{d:%Y%m%d}",)).fetchone()[0]


c = na_base(A.FAIAL, D(2026, 11, 30), dias=17)
n = (viagens_na_base(c, QUA), viagens_na_base(c, DOM), viagens_na_base(c, FER))
ok("base: Faial numa quarta de aulas com 21 viagens (sem as «fora do período escolar»), 0 ao domingo e no feriado",
   n == (21, 0, 0), str(n))
g17, _ = gtfs(A.FAIAL, dias=17)
datas = {x["service_id"] for x in g17["calendar_dates"]}
ok("Faial: nenhuma viagem com serviço sem datas (o construtor associava far_UN a far_U)",
   all(t["service_id"] in datas for t in g17["trips"]))
c = na_base(A.PICO, D(2027, 6, 28))
n = (viagens_na_base(c, D(2027, 6, 29)), viagens_na_base(c, D(2027, 7, 6)), viagens_na_base(c, D(2027, 8, 31)))
ok("base: Pico com viagens em junho e sem viagens em julho e agosto (não copia junho)", n[0] > 0 and n[1:] == (0, 0), str(n))

print(f"\n{falhas} falhas")
sys.exit(1 if falhas else 0)
