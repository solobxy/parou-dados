#!/usr/bin/env python3
"""Faial (Farias) e Pico (UTC Pico): horários dos PDFs oficiais -> GTFS.

Nenhum dos dois operadores publica GTFS nem uma API aberta (pedido de dados feito à Farias a 30/11/2026). Os horários
públicos são PDFs: os da Farias têm texto mas em colunas soltas, os da UTC Pico são só imagem. Por isso as tabelas estão
transcritas aqui, à mão, de cada PDF, e cada PDF fica identificado pelo SHA-256. A vigia diária (auditoria/vigiar_ilhas.py)
descarrega os PDFs e falha quando um muda: aí volta-se a transcrever a tabela e a atualizar o SHA-256.

Paragens:
  Faial: os percursos da Farias estão completos no OpenStreetMap (relações com as paragens por ordem). Cada viagem segue
         a relação do seu percurso; as horas das paragens do meio são interpoladas pela distância entre as horas da
         tabela (como no barraqueiro_oeste.py).
  Pico:  o OpenStreetMap não tem os percursos da UTC; cada ponto da tabela (as localidades) fica numa paragem do mapa
         no centro da localidade, ou no próprio lugar quando ainda não há paragem desenhada. «Rossio» (linha 1) não tem
         sítio conhecido no mapa e fica de fora.
  Coordenadas em acores_ilhas_osm.json (gerado por auditoria/acores_osm.py a partir do extrato dos Açores).

Dias: feriados nacionais e o Dia dos Açores (segunda-feira de Pentecostes). Os feriados municipais não estão contados.
Período escolar: calendário escolar dos Açores de 2026/27; para os anos seguintes uma regra aproximada (das férias de
Natal, Carnaval e Páscoa) até o calendário oficial ser copiado para aqui (a vigia avisa a partir de julho).
Julho e agosto no Pico: a UTC publica horários extraordinários à parte, que não estão nos PDFs; nesses meses o Pico
fica sem viagens em vez de mostrar horas que podem não existir.
"""
import csv
import datetime
import io
import json
import os
import zipfile

FICHEIRO_OSM = "acores_ilhas_osm.json"
PAGINA = "https://www.farias.pt/network-and-schedules"
TZ = "Atlantic/Azores"

# PDFs oficiais (url, sha256 do ficheiro transcrito). URL None: PDF público sem endereço fixo conhecido.
PDFS = {
    "farias_faial": [
        ("Linha 1A", None, "f0f5c9fcf88f23cdad5c1029364fde57797ffc83138788fa08798f9f3504d292"),
        ("Linha 2", "https://ubirider-operator-websites-schedules.s3.eu-west-1.amazonaws.com/farias/2_Horta_Ribeira_Funda_Norte.pdf",
         "29625f272f85fb4d66756b00b371d1e2f9976576780d753cf5779a291f4bd89c"),
        ("Linha 3", "https://ubirider-operator-websites-schedules.s3.eu-west-1.amazonaws.com/farias/3_Horta_Ribeira_Funda_Sul.pdf",
         "e777e71d0e5f87beabf630b306d9d07c2ffeedcbd63636b0c503291ba8bf5d60"),
        ("Linha 4", "https://ubirider-operator-websites-schedules.s3.eu-west-1.amazonaws.com/farias/4_Horta_Praia_Almoxarife_Horta.pdf",
         "0e5760d06f827a7a11eaed44c6dd89cbbb3b695a619d9db666d343f33f6dd7cf"),
    ],
    "utc_pico": [
        ("Linha 1", "https://downloads.utcpico.pt/schedules/Linha_1.pdf",
         "f318be5de54a1d77796e1f718f0d9784088e369d509fac856fd310084a5ca499"),
        ("Linha 2", "https://downloads.utcpico.pt/schedules/Linha_2.pdf",
         "385f96e6bc4a413cc744dac408f37b41c4e48066fe95c8a87e333cdfcb4defb1"),
    ],
}

# Tipos de dia (notas dos PDFs)
U = "U"            # segunda a sexta
S = "S"            # segunda a sábado
SAB = "SAB"        # sábado
D = "D"            # domingos e feriados
UE = "UE"          # segunda a sexta, só em período escolar
UN = "UN"          # segunda a sexta, só fora do período escolar
UE1235 = "UE1235"  # período escolar, 2.ª, 3.ª, 4.ª e 6.ª
UE124 = "UE124"    # período escolar, 2.ª, 3.ª e 5.ª
TIPOS = (U, S, SAB, D, UE, UN, UE1235, UE124)


def _t(*horas):
    return list(horas)


# ---------------------------------------------------------------------------
# Faial — Farias (PDFs de março de 2025, em vigor)
# Pontos da tabela -> paragem do percurso no OpenStreetMap (por ordem de preferência). «Horta» é o início ou o fim.
# ---------------------------------------------------------------------------
FAIAL_PONTOS = {
    "Cedros": ["Cedros (Praça)", "Cedros (Polivalente)"],
    "Ribeirinha": ["Ribeirinha (Igreja)"],
    "Capelo": ["Capelo (Igreja)"],
    "Castelo Branco": ["Castelo Branco (Igreja)"],
    "Flamengos": ["Flamengos (Praça)"],
    "Pedro Miguel": ["Pedro Miguel (Igreja)"],
    "Praia do Almoxarife": ["Praia (Largo Coronel Silva Leal)"],
    "Hospital": ["Hospital da Horta"],
    "Ribeira Funda": ["Ribeira Funda"],
}

FAIAL = {
    "id": "farias", "nome": "Farias", "url": "https://www.farias.pt", "prefixo": "far",
    "linhas": [
        {"ref": "1", "nome": "Castelo Branco - Flamengos - Horta", "cor": "6B1A0E", "viagens": [
            {"tipo": U, "relacao": 10121982, "pontos": ["Castelo Branco", "Flamengos", "Horta"], "horas": _t("09:00", "09:25", "09:40")},
            # Percurso B (pela Praça dos Flamengos), só esta viagem
            {"tipo": U, "relacao": 10121981, "pontos": ["Horta", "Flamengos", "Castelo Branco"], "horas": _t("15:20", "15:40", "16:05")},
            {"tipo": SAB, "relacao": 10121982, "pontos": ["Castelo Branco", "Flamengos", "Horta"], "horas": _t("09:00", "09:25", "09:40")},
        ]},
        {"ref": "2", "nome": "Horta - Ribeira Funda (Norte)", "cor": "6B1A0E", "viagens": [
            *[{"tipo": tp, "relacao": 5334794, "pontos": ["Ribeira Funda", "Cedros", "Ribeirinha", "Horta"], "horas": h}
              for tp, h in [(U, _t("07:15", "07:25", "07:45", "08:15")), (U, _t("13:40", "13:55", "14:10", "14:40")),
                            (UN, _t("17:00", "17:10", "17:30", "18:00")), (SAB, _t("08:00", "08:10", "08:30", "09:00"))]],
            # Percurso C (pela Rua de Cima), só em período escolar, de Cedros para a Horta
            {"tipo": UE, "relacao": 10122038, "pontos": ["Cedros", "Ribeirinha", "Horta"], "horas": _t("16:10", "16:30", "16:50")},
            *[{"tipo": tp, "relacao": 5334757, "pontos": ["Horta", "Ribeirinha", "Cedros", "Ribeira Funda"], "horas": h}
              for tp, h in [(U, _t("12:45", "13:10", "13:25", "13:40")), (UE, _t("16:40", "17:05", "17:20", "17:35")),
                            (U, _t("18:10", "18:35", "18:50", "19:10")), (SAB, _t("13:10", "13:35", "13:50", "14:05"))]],
            # Partidas do Hospital
            {"tipo": UE, "relacao": 10122037, "pontos": ["Hospital", "Ribeirinha", "Cedros"], "horas": _t("15:20", "15:50", "16:10")},
            {"tipo": UN, "relacao": 10122037, "pontos": ["Hospital", "Ribeirinha", "Cedros", "Ribeira Funda"], "horas": _t("16:00", "16:30", "16:50", "17:00")},
        ]},
        {"ref": "3", "nome": "Horta - Ribeira Funda (Sul)", "cor": "6B1A0E", "viagens": [
            *[{"tipo": tp, "relacao": 5334298, "pontos": ["Ribeira Funda", "Capelo", "Castelo Branco", "Horta"], "horas": h}
              for tp, h in [(U, _t("07:15", "07:30", "07:45", "08:15")), (U, _t(None, None, "08:35", "08:55")),
                            (U, _t("13:40", "13:55", "14:10", "14:40")), (U, _t(None, None, "16:10", "16:40")),
                            (UN, _t("17:00", "17:20", "17:40", "18:00")), (SAB, _t("08:00", "08:15", "08:30", "09:00"))]],
            *[{"tipo": tp, "relacao": 5333096, "pontos": ["Horta", "Castelo Branco", "Capelo", "Ribeira Funda"], "horas": h}
              for tp, h in [(U, _t("08:15", "08:35", None, None)), (U, _t("12:45", "13:05", "13:25", "13:40")),
                            (UN, _t("16:00", "16:20", "16:40", "17:00")), (UE, _t("16:40", "17:00", "17:20", "17:40")),
                            (U, _t("18:10", "18:30", "18:50", "19:00")),
                            # O PDF diz Castelo Branco 13h55 (o mesmo que Capelo, que fica 20 min depois): gralha, fica interpolado
                            (SAB, _t("13:15", None, "13:55", "14:05"))]],
        ]},
        {"ref": "4", "nome": "Horta - Praia do Almoxarife - Horta", "cor": "6B1A0E", "viagens": [
            {"tipo": tp, "relacao": 5334474, "pontos": ["Horta", "Pedro Miguel", "Praia do Almoxarife", "Horta"], "horas": h}
            for tp, h in [(U, _t("07:10", "07:25", "07:35", "08:00")), (U, _t("12:40", "12:55", "13:05", "13:30")),
                          (U, _t("16:40", "16:55", "17:05", "17:30")), (U, _t("18:10", "18:25", "18:35", "19:00")),
                          (SAB, _t("07:10", "07:25", "07:35", "08:00")), (SAB, _t("13:15", "13:30", "13:40", "14:15"))]
        ]},
    ],
}

# ---------------------------------------------------------------------------
# Pico — UTC Pico (PDFs de setembro de 2026). Cada ponto da tabela -> nó do OpenStreetMap.
# ---------------------------------------------------------------------------
PICO_PARAGENS = {
    "Madalena": 25270683, "Cabeço Chão": 5626568337, "Bandeiras": 3077977860, "Aeroporto": 11243279633,
    "Santa Luzia": 11243295379, "Santana": 5520057260, "São Vicente": 13173182111, "Santo António": 13173182103,
    "Cais do Pico": 13173645842, "São Roque": 11231278576, "São Miguel Arcanjo": 13173845054,
    "Prainha de Cima": 13173871543, "Prainha de Baixo": 4439444924, "Rossio": None, "Santo Amaro": 13184140013,
    "Terra Alta": 13184603846, "Ribeirinha": 13184705762, "Piedade": 13227550783,
    "Calheta": 13227550756, "Pontas Negras": 13227761360, "Santa Cruz": 13227978101, "Santa Bárbara": 13227860891,
    "Arrife": 13227860886, "Lajes": 13765263105, "Ribeira do Meio": 3714211618, "Silveira": 3714211621,
    "São João": 2147821068, "Terra do Pão": 3714211624, "São Caetano": 3077961416, "São Mateus": 6456116131,
    "Ramal das Relvas": 5610416644, "Mirateca": 3718716878, "Candelária": 614866739, "Monte": 5610418374,
    "Criação Velha": 13765313601,
}
PICO_NOMES = {"Santa Cruz": "Santa Cruz das Ribeiras", "Lajes": "Lajes do Pico", "Calheta": "Calheta de Nesquim",
              "Cais do Pico": "São Roque (Cais do Pico)"}

L1_PS = ["Piedade", "Ribeirinha", "Terra Alta", "Santo Amaro", "Rossio", "Prainha de Baixo", "Prainha de Cima",
         "São Miguel Arcanjo", "São Roque", "Cais do Pico", "Santo António", "São Vicente", "Santana", "Santa Luzia",
         "Aeroporto", "Bandeiras", "Cabeço Chão", "Madalena"]
L2_RM = ["Ribeirinha", "Piedade", "Calheta", "Pontas Negras", "Santa Cruz", "Santa Bárbara", "Arrife", "Lajes",
         "Ribeira do Meio", "Silveira", "São João", "Terra do Pão", "São Caetano", "São Mateus", "Ramal das Relvas",
         "Mirateca", "Candelária", "Monte", "Criação Velha", "Madalena"]
_ = None


def _col(tipo, ordem, horas):
    assert len(horas) == len(ordem), (ordem[0], horas)
    return {"tipo": tipo, "pontos": ordem, "horas": list(horas)}


PICO = {
    "id": "utc_pico", "nome": "UTC Pico", "url": "https://www.utcpico.pt", "prefixo": "utcp",
    "linhas": [
        {"ref": "1", "nome": "Madalena - São Roque - Piedade", "cor": "E30613", "viagens": [
            _col(S, L1_PS, ["06:15", "06:20", "06:30", "06:41", "06:46", "06:50", "06:55", "07:08", "07:13", "07:16",
                            "07:20", "07:22", "07:24", "07:27", "07:37", "07:41", "07:47", "08:00"]),
            _col(UE, L1_PS, [_, _, "07:30", "07:35", "07:40", "07:45", "07:50", "07:55", "08:00", _, _, _, _, _, _, _, _, _]),
            _col(S, L1_PS, ["13:30", "13:35", "13:45", "13:56", "14:01", "14:05", "14:10", "14:23", "14:28", "14:30",
                            "14:32", "14:37", "14:39", "14:42", "14:52", "14:56", "15:02", "15:15"]),
            _col(U, L1_PS, [_, _, _, _, _, _, _, _, "17:00", "17:05", "17:07", "17:14", "17:16", "17:20", "17:32",
                            "17:36", "17:42", "17:50"]),
            _col(D, L1_PS, ["13:00", "13:05", "13:15", "13:26", "13:31", "13:35", "13:40", "13:53", "13:58", "14:00",
                            "14:02", "14:07", "14:09", "14:12", "14:22", "14:26", "14:32", "14:50"]),
            # Madalena -> Piedade
            _col(U, L1_PS[::-1], ["07:20", "07:28", "07:31", "07:36", "07:43", "07:53", "07:56", "07:57", "08:04", "08:05",
                                  _, _, _, _, _, _, _, _]),
            _col(S, L1_PS[::-1], ["10:00", "10:15", "10:18", "10:23", "10:30", "10:40", "10:43", "10:45", "10:52", "10:53",
                                  "10:56", "11:04", "11:10", "11:15", "11:17", "11:21", "11:34", "11:45"]),
            _col(U, L1_PS[::-1], ["13:35", "13:47", "13:52", "13:57", "14:02", "14:07", "14:12", "14:17", "14:27", "14:30",
                                  _, _, _, _, _, _, _, _]),
            _col(UE1235, L1_PS[::-1], ["16:30", "16:40", "16:45", _, _, _, _, _, _, _, _, _, _, _, _, _, _, _]),
            _col(UE, L1_PS[::-1], [_, _, _, _, _, _, _, _, _, "17:00", "17:06", "17:17", "17:25", "17:30", "17:32",
                                   "17:40", _, _]),
            _col(S, L1_PS[::-1], ["17:45", "18:00", "18:03", "18:08", "18:15", "18:25", "18:28", "18:32", "18:37", "18:38",
                                  "18:41", "18:49", "18:55", "19:00", "19:02", "19:06", "19:19", "19:30"]),
            _col(D, L1_PS[::-1], ["09:15", "09:30", "09:33", "09:38", "09:45", "09:55", "09:58", "10:00", "10:06", "10:08",
                                  "10:11", "10:19", "10:25", "10:30", "10:32", "10:36", "10:49", "11:00"]),
        ]},
        {"ref": "2", "nome": "Madalena - Lajes - Ribeirinha", "cor": "1D3E8C", "viagens": [
            _col(S, L2_RM, ["05:40", "05:50", "06:00", "06:18", "06:24", "06:30", "06:35", "06:45", "06:46", "06:49",
                            "07:00", "07:13", "07:18", "07:22", "07:27", "07:34", "07:35", "07:44", "07:48", "08:00"]),
            _col(UE, L2_RM, ["07:20", "07:30", "07:40", "07:54", "08:00", "08:05", "08:08", "08:18", "08:19",
                             _, _, _, _, _, _, _, _, _, _, _]),
            # Candelária 15h50 no PDF (entre 14h50 e 15h05): gralha, fica interpolada
            _col(S, L2_RM, ["13:10", "13:15", "13:25", "13:35", "13:45", "13:55", "14:00", "14:05", "14:10", "14:15",
                            "14:20", "14:30", "14:40", "14:45", "14:45", "14:50", _, "15:05", "15:10", "15:15"]),
            _col(UE, L2_RM, [_, _, _, _, _, _, _, _, "16:10", "16:20", "16:30", _, _, _, _, _, _, _, _, _]),
            _col(U, L2_RM, [_, _, _, _, _, _, _, "17:50", "17:51", "17:54", "18:03", "18:10", "18:14", "18:17", "18:22",
                            "18:27", "18:28", "18:34", "18:38", "18:45"]),
            _col(D, L2_RM, ["12:30", "12:40", "12:50", "13:08", "13:14", "13:20", "13:25", "13:35", "13:36", "13:39",
                            "13:50", "14:03", "14:08", "14:12", "14:17", "14:24", "14:25", "14:34", "14:38", "14:50"]),
            # Madalena -> Ribeirinha
            _col(UE, L2_RM[::-1], [_, _, _, _, _, _, _, _, _, "07:20", "07:28", "07:38", _, _, _, _, _, _, _, _]),
            _col(S, L2_RM[::-1], ["10:00", "10:08", "10:10", "10:17", "10:22", "10:27", "10:29", "10:34", "10:38", "10:46",
                                  "10:51", "10:58", "11:01", "11:11", "11:14", "11:19", "11:26", "11:37", "11:44", "11:49"]),
            _col(U, L2_RM[::-1], ["13:35", "13:41", "13:44", "13:49", "13:52", "13:56", "13:58", "14:01", "14:04", "14:11",
                                  "14:15", "14:21", "14:24", _, _, _, _, _, _, _]),
            _col(UE, L2_RM[::-1], [_, _, _, _, _, _, _, _, _, _, _, "13:55", "13:58", "14:08", "14:11", "14:16", "14:24",
                                   "14:36", "14:48", "14:52"]),
            _col(UE, L2_RM[::-1], [_, _, _, _, _, _, _, _, _, _, _, "16:10", "16:13", "16:23", "16:26", "16:31", "16:39",
                                   "16:51", "17:03", "17:07"]),
            _col(UE1235, L2_RM[::-1], ["16:30", "16:35", "16:38", "16:45", "16:51", "16:55", "16:57", "17:01", "17:06",
                                       _, _, _, _, _, _, _, _, _, _, _]),
            _col(UE124, L2_RM[::-1], [_, _, _, _, _, _, _, _, _, _, _, "17:50", "17:53", "18:03", "18:06", "18:11", "18:19",
                                      "18:31", "18:43", "18:47"]),
            _col(S, L2_RM[::-1], ["17:45", "17:53", "17:55", "18:02", "18:07", "18:12", "18:14", "18:19", "18:23", "18:31",
                                  "18:36", "18:44", "18:46", "18:56", "18:59", "19:04", "19:11", "19:22", "19:29", "19:34"]),
            _col(D, L2_RM[::-1], ["09:15", "09:23", "09:25", "09:32", "09:37", "09:42", "09:44", "09:49", "09:53", "10:01",
                                  "10:06", "10:13", "10:16", "10:26", "10:29", "10:34", "10:41", "10:52", "10:59", "11:04"]),
        ]},
    ],
}


# ---------------------------------------------------------------------------
# Calendário
# ---------------------------------------------------------------------------
def pascoa(y):
    a, b, c = y % 19, y // 100, y % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    return datetime.date(y, (h + l - 7 * m + 114) // 31, ((h + l - 7 * m + 114) % 31) + 1)


def feriado(d):
    """Feriados nacionais e o Dia dos Açores (segunda-feira do Espírito Santo, 50 dias depois da Páscoa)."""
    if (d.month, d.day) in {(1, 1), (4, 25), (5, 1), (6, 10), (8, 15), (10, 5), (11, 1), (12, 1), (12, 8), (12, 25)}:
        return True
    return (d - pascoa(d.year)).days in (-2, 0, 50, 60)


D_ = datetime.date
# Calendário escolar dos Açores (anos copiados do calendário oficial): início, fim e interrupções
CALENDARIO_ESCOLAR = {
    2026: {"inicio": D_(2026, 9, 14), "fim": D_(2027, 6, 11),
           "pausas": [(D_(2026, 12, 21), D_(2027, 1, 1)), (D_(2027, 2, 8), D_(2027, 2, 10)), (D_(2027, 3, 22), D_(2027, 4, 2))]},
}


def _dia_da_semana_n(ano, mes, dia_semana, n):
    d = D_(ano, mes, 1)
    while d.weekday() != dia_semana:
        d += datetime.timedelta(days=1)
    return d + datetime.timedelta(days=7 * (n - 1))


def calendario_escolar(ano):
    """Ano letivo que começa em setembro de `ano`. Sem calendário oficial copiado: regra aproximada dos últimos anos."""
    if ano in CALENDARIO_ESCOLAR:
        return CALENDARIO_ESCOLAR[ano], True
    p = pascoa(ano + 1)
    return {"inicio": _dia_da_semana_n(ano, 9, 0, 2), "fim": _dia_da_semana_n(ano + 1, 6, 4, 2),
            "pausas": [(D_(ano, 12, 21), D_(ano + 1, 1, 1)), (p - datetime.timedelta(days=48), p - datetime.timedelta(days=46)),
                       (p - datetime.timedelta(days=6), p + datetime.timedelta(days=5))]}, False


def escolar(d):
    cal, _oficial = calendario_escolar(d.year if d.month >= 8 else d.year - 1)
    if not (cal["inicio"] <= d <= cal["fim"]):
        return False
    return not any(a <= d <= b for a, b in cal["pausas"])


def ativo(tipo, d, ilha):
    if ilha == "pico" and d.month in (7, 8):
        return False
    f, wd = feriado(d), d.weekday()
    if tipo == D:
        return wd == 6 or f
    if f:
        return False
    if tipo == S:
        return wd <= 5
    if tipo == SAB:
        return wd == 5
    if wd > 4:
        return False
    if tipo == U:
        return True
    if tipo == UN:
        return not escolar(d)
    e = escolar(d)
    return e and (tipo == UE or (tipo == UE1235 and wd in (0, 1, 2, 4)) or (tipo == UE124 and wd in (0, 1, 3)))


# ---------------------------------------------------------------------------
# Viagens
# ---------------------------------------------------------------------------
def minutos(hhmm):
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def distancia_m(a, b):
    import math
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    x = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371000 * math.asin(math.sqrt(x))


def hhmmss(m):
    s = int(round(m * 60))
    return f"{s // 3600:02d}:{(s % 3600) // 60:02d}:{s % 60:02d}"


def pontos_validos(pontos, horas):
    """Só os pontos com hora; uma hora que anda para trás (gralha) é ignorada."""
    saida, ultima = [], -1
    for p, h in zip(pontos, horas):
        if h is None:
            continue
        m = minutos(h)
        if m < ultima:
            continue
        saida.append((p, m))
        ultima = m
    return saida


def indice_no_percurso(rotulo, paragens, inicio):
    for nome in FAIAL_PONTOS[rotulo]:
        for i in range(inicio, len(paragens)):
            if paragens[i]["nome"] == nome:
                return i
    return None


def viagem_faial(v, osm):
    """Paragens e horas (minutos) de uma viagem da Farias, cortada entre o primeiro e o último ponto com hora."""
    paragens = osm["relacoes"][str(v["relacao"])]
    pts = pontos_validos(v["pontos"], v["horas"])
    idx = []
    inicio = 0
    for k, (rotulo, m) in enumerate(pts):
        if rotulo == "Horta":
            # a Horta é o início do percurso quando a tabela começa nela, senão o fim
            i = 0 if k == 0 and v["pontos"][0] == "Horta" else len(paragens) - 1
        else:
            i = indice_no_percurso(rotulo, paragens, inicio)
        if i is None:
            raise ValueError(f"Faial {v['relacao']}: «{rotulo}» não está no percurso")
        idx.append((i, m))
        inicio = i + 1
    if any(b[0] <= a[0] for a, b in zip(idx, idx[1:])):
        raise ValueError(f"Faial {v['relacao']}: pontos fora de ordem {idx}")
    i0, i1 = idx[0][0], idx[-1][0]
    acum = [0.0]
    for a, b in zip(paragens, paragens[1:]):
        acum.append(acum[-1] + distancia_m((a["lat"], a["lon"]), (b["lat"], b["lon"])))
    horas = {}
    for (ia, ta), (ib, tb) in zip(idx, idx[1:]):
        dist = acum[ib] - acum[ia]
        for i in range(ia, ib + 1):
            f = (acum[i] - acum[ia]) / dist if dist > 0 else (i - ia) / (ib - ia)
            horas[i] = ta + (tb - ta) * f
    pontos_tabela = {i for i, _ in idx}
    return [(paragens[i], horas[i], i in pontos_tabela) for i in range(i0, i1 + 1)]


def viagem_pico(v, osm):
    """Paragens e horas de uma viagem da UTC Pico. Uma hora em falta ou que anda para trás no meio da viagem (gralha do
    PDF) é calculada pela distância entre as horas vizinhas; pontos sem sítio no mapa (Rossio) ficam de fora."""
    pts = []
    ultima = -1
    for p, h in zip(v["pontos"], v["horas"]):
        m = minutos(h) if h is not None else None
        if m is not None and m < ultima:
            m = None
        if m is not None:
            ultima = m
        pts.append([p, m, m is not None])
    com = [i for i, (_, m, _) in enumerate(pts) if m is not None]
    if len(com) < 2:
        return []
    pts = pts[com[0]:com[-1] + 1]
    no = lambda p: osm["nos"][str(PICO_PARAGENS[p])] if PICO_PARAGENS[p] else None  # noqa: E731
    pts = [x for x in pts if no(x[0])]
    for i, (p, m, _) in enumerate(pts):
        if m is not None:
            continue
        a = max(j for j in range(i) if pts[j][1] is not None)
        b = min(j for j in range(i + 1, len(pts)) if pts[j][1] is not None)
        c = lambda j: (no(pts[j][0])["lat"], no(pts[j][0])["lon"])  # noqa: E731
        da, db = distancia_m(c(a), c(i)), distancia_m(c(i), c(b))
        pts[i][1] = pts[a][1] + (pts[b][1] - pts[a][1]) * (da / (da + db) if da + db else 0.5)
    saida = []
    for p, m, da_tabela in pts:
        n = no(p)
        saida.append(({"id": f"pico_{PICO_PARAGENS[p]}", "nome": PICO_NOMES.get(p, p), "lat": n["lat"], "lon": n["lon"]},
                      m, da_tabela))
    return saida


# ---------------------------------------------------------------------------
# GTFS
# ---------------------------------------------------------------------------
def _csv(nome, campos, linhas):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=campos, lineterminator="\n")
    w.writeheader()
    for r in linhas:
        w.writerow(r)
    return nome, buf.getvalue()


def carregar_osm(caminho=None):
    caminho = caminho or os.path.join(os.path.dirname(os.path.abspath(__file__)), FICHEIRO_OSM)
    with open(caminho, encoding="utf-8") as f:
        return json.load(f)


def construir_gtfs(rede, osm=None, hoje=None, dias=30):
    """rede: FAIAL ou PICO. Devolve (bytes do zip GTFS, relatório)."""
    osm = osm or carregar_osm()
    hoje = hoje or datetime.date.today()
    ilha = "pico" if rede is PICO or rede["id"] == "utc_pico" else "faial"
    pre = rede["prefixo"]
    agencia = {"agency_id": rede["id"], "agency_name": rede["nome"], "agency_url": rede["url"],
               "agency_timezone": TZ, "agency_lang": "pt"}
    stops, routes, trips, stop_times = {}, [], [], []
    usados = set()
    relatorio = []
    for linha in rede["linhas"]:
        rid = f"{pre}_{linha['ref']}"
        routes.append({"route_id": rid, "agency_id": rede["id"], "route_short_name": linha["ref"],
                       "route_long_name": linha["nome"], "route_type": 3, "route_color": linha["cor"],
                       "route_text_color": "FFFFFF"})
        n = 0
        for k, v in enumerate(linha["viagens"]):
            if ilha == "pico":
                percurso = viagem_pico(v, osm)
            else:
                percurso = viagem_faial(v, osm)
            if len(percurso) < 2:
                raise ValueError(f"{rede['nome']} {linha['ref']}: viagem {k + 1} com menos de 2 paragens")
            tid = f"{pre}_{linha['ref']}_{k + 1:02d}"
            sid = f"{pre}_{v['tipo']}"
            usados.add(v["tipo"])
            fim = percurso[-1][0]["nome"]
            trips.append({"route_id": rid, "service_id": sid, "trip_id": tid, "trip_headsign": fim,
                          "direction_id": 0 if v["pontos"][0] in ("Horta", "Madalena") else 1})
            for seq, (p, m, ponto) in enumerate(percurso):
                sid_p = p["id"] if str(p["id"]).startswith("pico_") else f"faial_{p['id']}"
                stops[sid_p] = {"stop_id": sid_p, "stop_name": p["nome"] or "Paragem", "stop_lat": p["lat"], "stop_lon": p["lon"]}
                stop_times.append({"trip_id": tid, "arrival_time": hhmmss(m), "departure_time": hhmmss(m),
                                   "stop_id": sid_p, "stop_sequence": seq + 1, "timepoint": 1 if ponto else 0})
            n += 1
        relatorio.append(f"{rede['nome']} linha {linha['ref']}: {n} viagens")

    calendar_dates = []
    for i in range(-1, dias + 1):
        d = hoje + datetime.timedelta(days=i)
        for tipo in sorted(usados):
            if ativo(tipo, d, ilha):
                calendar_dates.append({"service_id": f"{pre}_{tipo}", "date": f"{d:%Y%m%d}", "exception_type": 1})
    # Um serviço sem nenhum dia no período (ex.: «fora do período escolar» em pleno ano letivo) sai do ficheiro com as
    # suas viagens: o construtor diário associava serviços sem datas a outros de nome parecido (far_UN -> far_U).
    com_datas = {c["service_id"] for c in calendar_dates}
    tirar = {t["trip_id"] for t in trips if t["service_id"] not in com_datas}
    trips = [t for t in trips if t["trip_id"] not in tirar]
    stop_times = [x for x in stop_times if x["trip_id"] not in tirar]
    usadas = {x["stop_id"] for x in stop_times}
    stops = {k: v for k, v in stops.items() if k in usadas}

    ficheiros = [
        _csv("agency.txt", list(agencia), [agencia]),
        _csv("stops.txt", ["stop_id", "stop_name", "stop_lat", "stop_lon"], stops.values()),
        _csv("routes.txt", ["route_id", "agency_id", "route_short_name", "route_long_name", "route_type",
                            "route_color", "route_text_color"], routes),
        _csv("trips.txt", ["route_id", "service_id", "trip_id", "trip_headsign", "direction_id"], trips),
        _csv("stop_times.txt", ["trip_id", "arrival_time", "departure_time", "stop_id", "stop_sequence", "timepoint"],
             stop_times),
        _csv("calendar_dates.txt", ["service_id", "date", "exception_type"], calendar_dates),
        _csv("feed_info.txt", ["feed_publisher_name", "feed_publisher_url", "feed_lang", "feed_version"],
             [{"feed_publisher_name": f"PAROU.PT (a partir dos horários em PDF da {rede['nome']} e do OpenStreetMap)",
               "feed_publisher_url": "https://parou.pt", "feed_lang": "pt", "feed_version": f"{hoje:%Y%m%d}"}]),
    ]
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for nome, conteudo in ficheiros:
            z.writestr(nome, conteudo)
    return out.getvalue(), relatorio


def converter(feed_id, log=print, hoje=None, dias=30):
    rede = FAIAL if feed_id == "farias_faial" else PICO
    corpo, relatorio = construir_gtfs(rede, hoje=hoje, dias=dias)
    for r in relatorio:
        log(f"  {feed_id}: {r}")
    return corpo
