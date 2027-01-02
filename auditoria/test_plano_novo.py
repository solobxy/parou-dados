"""plano_novo.py: pede a compilação só quando há um plano em vigor mais novo do que a base publicada."""
import datetime as dt, os, sys
sys.path.insert(0, os.path.join(os.getcwd(), "auditoria"))
import plano_novo as P
falhas = 0
def ok(nome, cond, extra=""):
    global falhas
    falhas += not cond
    print("OK     " if cond else "FALHOU ", nome, extra)
T = lambda *a: dt.datetime(*a, tzinfo=dt.timezone.utc)
ms = lambda t: int(t.timestamp() * 1000)
base, agora = T(2027, 1, 2, 11, 42), T(2027, 1, 3, 9)
p = lambda i, ag, de, ate, criado: {"_id": i, "agency_id": ag, "agency_name": ag, "active_from": de, "active_until": ate, "created_at": ms(criado)}
velho = p("9PBPN", "VZAS3", 20261111, 20261231, T(2026, 11, 14))
ok("plano acabado não conta", P.novos([velho], base, agora) == [] and P.sem_plano([velho], agora) == ["VZAS3"])
novo = p("NOVO1", "VZAS3", 20270101, 20270331, T(2027, 1, 3, 8))
ok("plano de 2027 carregado depois da base", [x[0] for x in P.novos([velho, novo], base, agora)] == ["NOVO1"] and P.sem_plano([velho, novo], agora) == [])
ok("o mesmo plano já na base não volta a pedir", P.novos([velho, novo], T(2027, 1, 3, 8, 30), agora) == [])
ok("só começa na semana que vem: espera pela noite", P.novos([p("F", "VZAS3", 20270111, 20270331, T(2027, 1, 3, 8))], base, agora) == [])
ok("operador que a app não lê daqui não conta", P.novos([p("X", "IA2N9", 20270101, 20270331, T(2027, 1, 3, 8))], base, agora) == [])
print("TUDO OK" if not falhas else f"{falhas} FALHAS")
sys.exit(1 if falhas else 0)
