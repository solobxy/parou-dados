#!/usr/bin/env python3
"""Redes Eleven Systems (AzoresBus, Mobiave, UTC Pico, TSM): a API só lista as linhas que circulam no próprio dia.
Falha encontrada a 02/12/2026: nos dados feitos a um domingo ou feriado faltavam metade das linhas (AzoresBus 27 de 55,
Mobiave 50 de 85) para a janela toda, por isso na segunda-feira a seguir não apareciam. Regra: juntar as linhas vistas
nos últimos dias; as viagens de cada dia continuam a vir dia a dia; uma linha que já não existe não faz falhar.
Uso: python auditoria/test_eleven_linhas.py   (a partir da raiz do repositório; falha com exit 1)"""
import datetime as dt, os, sys, tempfile
sys.path.insert(0, os.getcwd())
import azoresbus as a

falhas = 0
def ok(nome, cond, extra=""):
    global falhas
    if not cond: falhas += 1
    print(("OK     " if cond else "FALHOU "), nome, extra)

pasta = tempfile.mkdtemp()
a.PASTA_CACHE = pasta
SEG, DOM = dt.date(2026, 11, 30), dt.date(2026, 12, 6)
L1 = {"id": 1, "nameShort": "101", "name": "PONTA DELGADA - LAGOA", "isActive": True}
L2 = {"id": 2, "nameShort": "202", "name": "ESCOLAR", "isActive": True}  # só dias úteis
L9 = {"id": 9, "nameShort": "909", "name": "ANTIGA", "isActive": True}

estado = {"linhas": [L1, L2], "hoje": SEG}

def falso_get(caminho, tentativas=4, rede="azoresbus"):
    if caminho == "/stops":
        return [{"id": 10, "name": "A", "position": {"lat": 37.74, "lng": -25.67}},
                {"id": 11, "name": "B", "position": {"lat": 37.75, "lng": -25.66}}]
    if caminho.startswith("/routes?"):
        return estado["linhas"]
    if "/journeys?day=" in caminho:
        rid = int(caminho.split("/")[2])
        if rid == 9:
            raise RuntimeError("404 linha já não existe")
        d = dt.date.fromisoformat(caminho.split("day=")[1])
        if rid == 2 and d.weekday() >= 5:
            return []
        return [{"id": f"{rid}{d:%m%d}"}]
    if "/journeys/" in caminho:
        return {"circulations": [{"sequence": 1, "stopId": 10, "time": 28800}, {"sequence": 2, "stopId": 11, "time": 29400}]}
    raise RuntimeError(caminho)

a._get = falso_get
d1 = a.descarregar(hoje=SEG, dias=3, log=lambda *x: None)
ok("dia útil: as duas linhas", {r["id"] for r in d1["linhas"]} == {1, 2})

# Domingo: a API só devolve a linha 1, mas a linha 2 (vista na segunda) tem viagens na segunda seguinte
estado["linhas"] = [L1]
d2 = a.descarregar(hoje=DOM, dias=3, log=lambda *x: None)
ok("domingo: a linha só de dias úteis continua lá", {r["id"] for r in d2["linhas"]} == {1, 2}, str([r["id"] for r in d2["linhas"]]))
seg = dt.date(2026, 12, 7)
ok("e tem as viagens de segunda", bool(d2["por_dia"].get((2, seg))), str(d2["por_dia"].get((2, seg))))

# Linha antiga na cache que já não existe na API: não faz falhar
import json
c = json.load(open(os.path.join(pasta, "eleven-linhas-azoresbus.json")))
c["9"] = {"linha": L9, "visto": (DOM - dt.timedelta(days=3)).isoformat()}
json.dump(c, open(os.path.join(pasta, "eleven-linhas-azoresbus.json"), "w"))
try:
    a.descarregar(hoje=DOM, dias=3, log=lambda *x: None)
    ok("linha da cache que dá erro não faz falhar", True)
except Exception as e:
    ok("linha da cache que dá erro não faz falhar", False, str(e))

# Linha não vista há mais de 45 dias sai da cache
c = json.load(open(os.path.join(pasta, "eleven-linhas-azoresbus.json")))
c["9"]["visto"] = (DOM - dt.timedelta(days=60)).isoformat()
json.dump(c, open(os.path.join(pasta, "eleven-linhas-azoresbus.json"), "w"))
d4 = a.descarregar(hoje=DOM, dias=3, log=lambda *x: None)
ok("linha não vista há 60 dias sai", 9 not in {r["id"] for r in d4["linhas"]})

# O calendário do operador acaba a 31/12 (UTC Pico e TSM em 2026): pede-se também a última semana publicada, para o construtor ter um
# sábado e um domingo de onde continuar; e três semanas depois ainda se sabe qual foi.
FIM = dt.date(2026, 12, 31)
antes_get = a._get
def get_com_fim(caminho, tentativas=4, rede="azoresbus"):
    if "/journeys?day=" in caminho and dt.date.fromisoformat(caminho.split("day=")[1]) > FIM:
        return []
    return antes_get(caminho, tentativas, rede)
a._get = get_com_fim
for hoje in (dt.date(2026, 12, 29), dt.date(2027, 1, 20)):
    d3 = a.descarregar(hoje=hoje, dias=17, log=lambda *x: None)
    dias_vistos = {d for (_, d), js in d3["por_dia"].items() if js}
    ok(f"calendário acabado, visto a {hoje}: há um sábado e um domingo", {5, 6} <= {d.weekday() for d in dias_vistos}, str(sorted(dias_vistos)))
a._get = antes_get

print(f"\n{'TUDO OK' if not falhas else f'{falhas} FALHAS'}")
sys.exit(1 if falhas else 0)
