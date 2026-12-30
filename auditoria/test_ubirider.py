#!/usr/bin/env python3
"""Évora e Beja (ubirider.py): calendários, feriados e horário das férias escolares, com os dados do site em pequeno.
Também as horas trocadas da Covilhã e o feriado da Guarda (azoresbus.py).

Uso: python auditoria/test_ubirider.py   (a partir da raiz do repositório; falha com exit 1)"""
import csv
import datetime
import io
import os
import sys
import zipfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import azoresbus as A  # noqa: E402
import ubirider as U  # noqa: E402

falhas = 0


def ok(nome, cond, extra=""):
    global falhas
    falhas += 0 if cond else 1
    print(("OK     " if cond else "FALHOU "), nome, extra if not cond else "")


def cal(nome, dias, **k):
    return {"name": nome, **{d: str(i) in dias for i, d in enumerate(U.DIAS)}, "startDate": "2025-12-15T00:00:00.000Z",
            "endDate": "2027-12-31T00:00:00.000Z", "isActive": True, **k}


def rede(calendarios, horarios, exc, parados=()):
    seq = [1, 2, 3]
    return {"base": {"routes": [{"id": 1, "shortName": "1", "name": "URBANA 1", "color": "#C8D300", "textColor": "#000000"}],
                     "stops": [{"id": i, "name": f"PARAGEM {i}", "lat": 38 + i / 100, "lng": -7.9} for i in seq]},
            "detalhes": {1: {"patterns": {"entities": {"5": {"patternID": 5, "name": "GARE", "stopSequence": seq, "shapeID": 9}}}, "shapes": {}}},
            "horarios": {(1, 5): {"calendars": calendarios, "schedules": horarios, "exceptions": exc}}, "parados": set(parados)}


def viagens(corpo):
    z = zipfile.ZipFile(io.BytesIO(corpo))
    ler = lambda n: list(csv.DictReader(io.StringIO(z.read(n).decode())))
    serv = {}
    for t in ler("trips.txt"):
        serv[t["service_id"]] = serv.get(t["service_id"], 0) + 1
    cals, exc = ler("calendar.txt"), ler("calendar_dates.txt")

    def no_dia(d):
        ymd = d.strftime("%Y%m%d")
        s = {c["service_id"] for c in cals if c[U.DIAS[d.weekday()]] == "1" and c["start_date"] <= ymd <= c["end_date"]}
        s -= {e["service_id"] for e in exc if e["date"] == ymd and e["exception_type"] == "2"}
        s |= {e["service_id"] for e in exc if e["date"] == ymd and e["exception_type"] == "1"}
        return sum(serv[x] for x in s)
    return no_dia


H = lambda *h: [[f"{x}:00", f"{x[:3]}{int(x[3:]) + 1:02d}:00", f"{x[:3]}{int(x[3:]) + 2:02d}:00"] for x in h]
D = datetime.date
# Évora: no feriado anda o calendário de domingos e feriados
n = viagens(U.construir_gtfs(rede({"1": cal("A-U", "01234"), "2": cal("A-DF", "6")}, {"1": H("07:00", "08:00", "09:00"), "2": H("10:00")},
                                  {"dates": {"11": "2027-01-01T00:00:00.000Z"}, "ids": {"11": "2"}}), "trevo_evora")[0])
ok("Évora: dia útil", n(D(2026, 12, 30)) == 3)
ok("Évora: domingo", n(D(2027, 1, 3)) == 1)
ok("Évora: feriado leva o horário de domingos e feriados", n(D(2027, 1, 1)) == 1, n(D(2027, 1, 1)))
# Beja: aulas e férias com as mesmas datas; o site diz qual está parado
par = [("3", D(2026, 12, 30)), ("3", D(2026, 12, 31)), ("5", D(2027, 1, 4)), ("7", D(2027, 1, 3))]
hoje = datetime.date.today
n = viagens(U.construir_gtfs(rede({"3": cal("E-U", "01234"), "5": cal("FE-U", "01234"), "7": cal("E-DF", "6")},
                                  {"3": H("07:00", "07:20", "07:40"), "5": H("07:20", "08:00"), "7": H("19:40")},
                                  {"dates": {"6": "2027-05-27T00:00:00.000Z"}, "ids": {"6": "7"}}, par), "urbanas_beja")[0])
ok("Beja: férias escolares só o horário das férias", n(D(2026, 12, 30)) == 2, n(D(2026, 12, 30)))
ok("Beja: aulas só o horário das aulas", n(D(2027, 1, 4)) == 3, n(D(2027, 1, 4)))
ok("Beja: feriado marcado pelo operador", n(D(2027, 5, 27)) == 1)
if datetime.date.today() <= D(2027, 1, 1):
    ok("Beja: Ano Novo sem autocarros (o PDF diz «exceto domingos, feriados e Carnaval»)", n(D(2027, 1, 1)) == 0, n(D(2027, 1, 1)))
# Terceira: nos feriados (e no Dia dos Açores) anda o horário dos domingos, mesmo sem o site os marcar
n = viagens(U.construir_gtfs(rede({"17": cal("Dias Úteis", "01234"), "18": cal("Sábado", "5"), "16": cal("Domingo", "6")},
                                  {"17": H("07:00", "08:00", "09:00"), "18": H("07:00", "08:00"), "16": H("10:00")}, {"dates": {}, "ids": {}}), "mobiazores")[0])
ok("Terceira: dia útil, sábado e domingo", (n(D(2027, 1, 5)), n(D(2027, 1, 9)), n(D(2027, 1, 10))) == (3, 2, 1))
if datetime.date.today() <= D(2027, 5, 17):
    ok("Terceira: Dia dos Açores (17/05/2027) como um domingo", n(D(2027, 5, 17)) == 1, n(D(2027, 5, 17)))
if datetime.date.today() <= D(2027, 1, 1):
    ok("Terceira: Ano Novo como um domingo", n(D(2027, 1, 1)) == 1, n(D(2027, 1, 1)))
ok("Carnaval de 2027 a 9 de fevereiro", U.carnaval(D(2027, 2, 9)) and not U.carnaval(D(2027, 2, 16)))

# Covilhã: gralha do operador no meio da viagem
c = lambda *t: [{"arrivalTime": x * 60, "departureTime": x * 60} for x in t]
m = lambda r: [a // 60 for a, _ in r]
ok("horas certas ficam iguais", m(A.horas_a_subir(c(480, 485, 490))) == [480, 485, 490])
ok("Covilhã N1: 08:48, 08:30, 08:51 passa a subir", m(A.horas_a_subir(c(526, 527, 528, 510, 531, 532))) == [526, 527, 528, 529, 531, 532],
   m(A.horas_a_subir(c(526, 527, 528, 510, 531, 532))))
ok("passagem da meia-noite", m(A.horas_a_subir(c(1430, 1438, 2, 6))) == [1430, 1438, 1442, 1446])
# Guarda: feriado depois do fim do calendário
por_dia = {("a", D(2026, 12, 25)): [{"id": 9}], ("a", D(2026, 12, 31)): [{"id": 1}, {"id": 2}]}
A.copiar_feriado([{"id": "a"}], por_dia, [D(2026, 12, 31), D(2027, 1, 1), D(2027, 1, 2)], lambda dias: None)
ok("Guarda: o Ano Novo leva as viagens do último feriado publicado", por_dia.get(("a", D(2027, 1, 1))) == [{"id": 9}])
ok("Guarda: um sábado sem horário não é mexido", ("a", D(2027, 1, 2)) not in por_dia)
import construir_dados as C  # noqa: E402
fe = {f["id"]: f for f in C.SEED_FEEDS}
ok("construtor: Évora, Beja, Guarda e Covilhã registadas", all(x in fe for x in ("trevo_evora", "urbanas_beja", "guarda", "covilha")))
print("\nTudo OK" if not falhas else f"\n{falhas} FALHA(S)")
sys.exit(1 if falhas else 0)
