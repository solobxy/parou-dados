#!/usr/bin/env python3
"""Carris Metropolitana: uma área cujo plano acaba a 31/12 sem o seguinte publicado (área 2 a 24/12/2026) não pode ficar
sem viagens no planeador a partir de 1/1. Uso: python auditoria/test_cm_area_sem_plano.py (falha com exit 1)"""
import datetime, io, os, sys, zipfile
sys.path.insert(0, os.getcwd())
import construir_dados as cd
falhas = 0
def ok(nome, cond, extra=""):
    global falhas
    if not cond: falhas += 1
    print(("OK     " if cond else "FALHOU "), nome, extra)
D = datetime.date
def dias(a, b): return [a + datetime.timedelta(days=i) for i in range((b - a).days + 1)]
def zipar(cal):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("routes.txt", "agency_id,route_id,route_short_name\nA1,r1,1001\nA2,r2,2001\n")
        z.writestr("trips.txt", "route_id,service_id,trip_id\nr1,u1,a\n" + "".join(f"r2,esc,e{i}\n" for i in range(5))
                   + "r2,fer,f1\nr2,fer,f2\nr2,sab,s1\nr2,dom,d1\n")
        z.writestr("calendar_dates.txt", "date,exception_type,service_id\n" + cal)
    return b.getvalue()
def linha(d, s): return f"{d:%Y%m%d},1,{s}\n"
def area2(fim):
    t = ""
    for d in dias(D(2026, 11, 20), fim):
        t += linha(d, "dom" if d.weekday() == 6 or cd.feriado_nacional(d) else "sab" if d.weekday() == 5 else "fer" if d > D(2026, 12, 18) else "esc")
    return t
def le(b):
    o = {}
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        for r in cd.gtfs_rows(z, "calendar_dates.txt"): o.setdefault(r["date"], set()).add(r["service_id"])
    return o
a1 = "".join(linha(d, "u1") for d in dias(D(2026, 12, 22), D(2027, 3, 1)))
hoje = D(2026, 12, 24)
o = le(cd.completar_cm(zipar(a1 + area2(D(2026, 12, 31))), hoje))
ok("1/1 (feriado) usa o domingo", o["20270101"] == {"u1", "dom"}, o["20270101"])
ok("2/1 usa o sábado", o["20270102"] == {"u1", "sab"})
ok("4/1 usa o dia de aulas, não o das férias", o["20270104"] == {"u1", "esc"}, o["20270104"])
o3 = le(cd.completar_cm(zipar(a1 + area2(D(2026, 12, 31))), D(2027, 3, 10)))
ok("dois meses depois, com o plano seguinte por publicar, a área continua", all("esc" in o3.get(f"{d:%Y%m%d}", ()) for d in (D(2027, 3, 10), D(2027, 3, 16))), sorted(o3)[-3:])
ok("31/12 fica como o operador publicou", o["20261231"] == {"u1", "fer"})
b = zipar(a1 + area2(D(2026, 12, 31)) + "".join(linha(d, "esc") for d in dias(D(2027, 1, 4), D(2027, 3, 1))))
ok("com o plano novo publicado não mexe em nada", cd.completar_cm(b, hoje) is b)
b = zipar(a1 + area2(D(2026, 11, 25)))
ok("uma área que acabou há mais de ano e pouco não ressuscita", cd.completar_cm(b, D(2028, 6, 1)) is b)
print("Tudo certo" if not falhas else f"{falhas} falhas"); sys.exit(1 if falhas else 0)
