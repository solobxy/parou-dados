#!/usr/bin/env python3
"""Escolha do ficheiro de horários quando o portal tem vários (Porto: Metro, STCP, Mobiave).
Falha encontrada a 01/12/2026: o Metro do Porto estava com o horário de abril a julho (prolongado semana a semana) em vez
do horário de inverno (7/9 a 31/12), porque o ficheiro antigo tinha feriados marcados até ao Natal no calendar_dates e
isso contava como «calendário mais recente». Regras:
 - feriados soltos no calendar_dates não esticam o fim do calendário;
 - um ficheiro só com calendar_dates (sem calendar.txt) acaba no último dia com serviço regular;
 - o ficheiro com o horário em vigor ganha ao antigo;
 - o GTFS que o próprio operador publica no site (página de horários) entra como candidato.
Uso: python auditoria/test_fim_calendario.py   (a partir da raiz do repositório; falha com exit 1)"""
import datetime, io, os, sys, zipfile
sys.path.insert(0, os.getcwd())
import construir_dados as cd

falhas = 0
def ok(nome, cond, extra=""):
    global falhas
    if not cond: falhas += 1
    print(("OK     " if cond else "FALHOU "), nome, extra)

def zipar(calendar=None, datas=None):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("stops.txt", "stop_id,stop_name,stop_lat,stop_lon\nA,Trindade,41.152,-8.609\n")
        if calendar is not None:
            z.writestr("calendar.txt", "service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,start_date,end_date\n"
                       + "\n".join(calendar) + "\n")
        if datas is not None:
            z.writestr("calendar_dates.txt", "service_id,date,exception_type\n" + "\n".join(datas) + "\n")
    return b.getvalue()

# Como o ficheiro de 07-04-2026 do Metro do Porto: semana de abril a julho + feriados do ano todo
antigo = zipar(["AU,1,1,1,1,1,0,0,20260406,20260719", "AS,0,0,0,0,0,1,0,20260406,20260719", "ADF,0,0,0,0,0,0,1,20260406,20260719"],
               ["ADF,20260101,1", "ADF,20261005,1", "ADF,20261201,1", "ADF,20261208,1", "ADF,20261225,1", "AU,20261225,2"])
# Como o ficheiro do site do Metro (horário de inverno)
inverno = zipar(["AU,1,1,1,1,1,0,0,20260907,20261231", "AS,0,0,0,0,0,1,0,20260907,20261231", "ADF,0,0,0,0,0,0,1,20260907,20261231"],
                ["ADF,20261208,1", "AU,20261208,2"])
# Como o ficheiro de 07-09-2026 do portal (inverno até 25/10)
outono = zipar(["AU,1,1,1,1,1,0,0,20260907,20261025", "AS,0,0,0,0,0,1,0,20260907,20261025"], ["AS,20261005,1"])
# Só calendar_dates (várias operadoras fazem assim): todos os dias de 1/12 a 20/12 e um feriado solto a 1/5/2027
so_datas = zipar(None, [f"X,202612{d:02d},1" for d in range(1, 21)] + ["X,20270501,1"])
# Só aos sábados (carreira rural)
sabados = zipar(["S,0,0,0,0,0,1,0,20261201,20270227"])

ok("feriados soltos não esticam o calendário", cd.calendar_end(antigo) == "20260719", cd.calendar_end(antigo))
ok("horário de inverno acaba a 31/12", cd.calendar_end(inverno) == "20261231", cd.calendar_end(inverno))
ok("ficheiro de outubro acaba no último sábado (24/10, sem domingos)", cd.calendar_end(outono) == "20261024", cd.calendar_end(outono))
ok("só calendar_dates: último dia com serviço regular", cd.calendar_end(so_datas) == "20261220", cd.calendar_end(so_datas))
ok("carreira só aos sábados: último sábado", cd.calendar_end(sabados) == "20270227", cd.calendar_end(sabados))
ordem = sorted([("antigo", cd.calendar_end(antigo)), ("inverno", cd.calendar_end(inverno)), ("outono", cd.calendar_end(outono))],
               key=lambda x: x[1], reverse=True)
ok("o horário em vigor ganha ao antigo", [n for n, _ in ordem] == ["inverno", "outono", "antigo"], str(ordem))

# GTFS publicado na página do operador (o número do ficheiro muda quando o Metro põe um novo)
html = ('<a href="/metrodoporto/uploads/document/file/807/horarios_setembro_26.pdf">PDF</a>'
        '<a class="x" href="/metrodoporto/uploads/document/file/794/google_transit.zip">GTFS Horários (para aplicações)</a>')
ok("encontra o GTFS na página do operador",
   cd.gtfs_na_pagina(html, "https://www.metrodoporto.pt/pages/337")
   == "https://www.metrodoporto.pt/metrodoporto/uploads/document/file/794/google_transit.zip",
   str(cd.gtfs_na_pagina(html, "https://www.metrodoporto.pt/pages/337")))
ok("página sem GTFS: nada", cd.gtfs_na_pagina('<a href="/x.pdf">x</a>', "https://www.metrodoporto.pt/pages/337") is None)
mp = next(f for f in cd.SEED_FEEDS if f["id"] == "metro_porto")
ok("Metro do Porto vai buscar o GTFS ao site do operador", bool(mp.get("pagina_gtfs")), str(mp.get("pagina_gtfs")))

print(f"\n{'TUDO OK' if not falhas else f'{falhas} FALHAS'}")
sys.exit(1 if falhas else 0)
