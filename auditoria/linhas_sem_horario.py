#!/usr/bin/env python3
"""Linhas que a app tem (paragens e percurso) e que ficaram sem horas, mas que a fonte oficial diz que circulam.

Visto a 13/12/2026: 43 linhas da UNIR (Póvoa de Varzim e Vila do Conde, ex.: 3535) apareciam na app sem nenhuma hora,
porque o ficheiro juntado da TML deixou de trazer a UT3. Nas operadoras com um só ficheiro oficial isto já é conferido
hora a hora (conferir_horarios.py); o risco está onde as paragens vêm de uma fonte e as horas de outra:
  - Carris Metropolitana: linhas da API, horas do "cmh" (GTFS da CM). Conferido com valid_on de cada percurso na API.
  - UNIR: linhas e paragens da AMP, horas do "unirh" (planos da plataforma GO da TML). Conferido com cada plano ativo.
Uma linha sem horas que a fonte oficial também não tem a circular (praia, verão, escolas, eventos) não conta como falha.

Corre no servidor (lê /var/lib/parou/gtfs.db só para leitura). Escreve linhas-sem-horario.json e sai com 1 se houver
linhas em falta de verdade.
Uso: python3 linhas_sem_horario.py [caminho da base] [ficheiro de saída]"""
import csv
import datetime
import io
import json
import sqlite3
import sys
import urllib.request
import zipfile
from zoneinfo import ZoneInfo

BASE = sys.argv[1] if len(sys.argv) > 1 else "/var/lib/parou/gtfs.db"
SAIDA = sys.argv[2] if len(sys.argv) > 2 else "linhas-sem-horario.json"
DIAS = 7
LIS = ZoneInfo("Europe/Lisbon")
CM_API = "https://api.carrismetropolitana.pt/v2"
UNIR_PLANOS = "https://go.tmlmobilidade.pt/hub/api/v1/53JAZ/plans"
DIAS_SEMANA = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")


def obter(url, timeout=120):
    req = urllib.request.Request(url, headers={"User-Agent": "PAROU.PT conferir (https://parou.pt)"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def dias_seguintes(n):
    hoje = datetime.datetime.now(LIS).date()
    return [hoje + datetime.timedelta(days=i) for i in range(n)]


def servicos_ativos(db, dias):
    ativos = set()
    txt = [d.strftime("%Y%m%d") for d in dias]
    for feed, sid, ini, fim, *sem in db.execute(
            "SELECT feed_id, service_id, start_date, end_date, " + ", ".join(DIAS_SEMANA) + " FROM calendar"):
        for d, t in zip(dias, txt):
            if str(ini) <= t <= str(fim) and str(sem[d.weekday()]) == "1":
                ativos.add((feed, sid))
                break
    marcas = ",".join("?" * len(txt))
    for feed, sid in db.execute(f"SELECT feed_id, service_id FROM calendar_dates WHERE exception_type = 1 AND date IN ({marcas})", txt):
        ativos.add((feed, sid))
    return ativos


def linhas_sem_horas(db, dias, feeds_horas=None):
    """{(feed, número da linha): nome} das linhas sem nenhuma viagem ativa nos dias dados.
    Carris Metropolitana e UNIR contam as viagens do cmh e do unirh (ligadas pelo número da linha)."""
    ativos = servicos_ativos(db, dias)
    com = set()
    for feed, rota, sid in db.execute("SELECT feed_id, route_id, service_id FROM trips"):
        if (feed, sid) not in ativos:
            continue
        if feed == "cmh":
            com.add("cm:" + rota[4:])
        elif feed == "unirh":
            com.add("unir:" + rota[6:])
        else:
            com.add(rota)
    sem = {}
    for feed, rota, num, nome in db.execute(
            "SELECT feed_id, route_id, route_short_name, route_long_name FROM routes WHERE feed_id NOT IN ('cmh', 'unirh')"):
        if feeds_horas and feed not in feeds_horas:
            continue
        if rota not in com:
            sem[(feed, num or rota)] = nome or ""
    return sem


def cm_em_falta(sem_cm, dias):
    """Linhas da CM sem horas na app que, pela API oficial, circulam num destes dias."""
    txt = {d.strftime("%Y%m%d") for d in dias}
    linhas = {x["id"]: x for x in json.loads(obter(f"{CM_API}/lines"))}
    falta = []
    for num in sem_cm:
        datas = set()
        for p in (linhas.get(num) or {}).get("pattern_ids", []):
            d = json.loads(obter(f"{CM_API}/patterns/{p}", 60))
            for x in (d if isinstance(d, list) else [d]):
                datas |= set(x.get("valid_on") or [])
        if datas & txt:
            falta.append(num)
    return falta


def unir_em_falta(sem_unir, dias):
    """Linhas da UNIR sem horas na app que um plano ativo da plataforma GO tem com viagens nestes dias."""
    hoje = int(dias[0].strftime("%Y%m%d"))
    planos = json.loads(obter(UNIR_PLANOS)).get("data") or []
    ativos = {}
    for p in planos:
        if int(p.get("active_from") or 0) <= hoje <= int(p.get("active_until") or 0) and p.get("operation_gtfs_normalized_url"):
            ativos[p["agency_code"]] = p
    com = set()
    for p in ativos.values():
        with zipfile.ZipFile(io.BytesIO(obter(p["operation_gtfs_normalized_url"], 300))) as zf:
            ler = lambda n: list(csv.DictReader(io.TextIOWrapper(zf.open(n), "utf-8-sig")))
            nomes = {n.split("/")[-1]: n for n in zf.namelist()}
            rotas = {r["route_id"]: r["route_short_name"] for r in ler(nomes["routes.txt"])}
            # só conta uma viagem de um dia destes: nas férias, as linhas das escolas estão no plano e não circulam (alarme falso de
            # 96 linhas a 21/12/2026)
            txt = [d.strftime("%Y%m%d") for d in dias]
            anda = {t: set() for t in txt}
            for c in (ler(nomes["calendar.txt"]) if "calendar.txt" in nomes else []):
                for d, t in zip(dias, txt):
                    if c["start_date"] <= t <= c["end_date"] and c[DIAS_SEMANA[d.weekday()]] == "1":
                        anda[t].add(c["service_id"])
            for c in (ler(nomes["calendar_dates.txt"]) if "calendar_dates.txt" in nomes else []):
                if c["date"] in anda:
                    (anda[c["date"]].add if c["exception_type"] == "1" else anda[c["date"]].discard)(c["service_id"])
            ativos_hoje = set().union(*anda.values())
            for t in ler(nomes["trips.txt"]):
                if t["service_id"] in ativos_hoje:
                    com.add(rotas.get(t["route_id"], ""))
    return [n for n in sem_unir if n in com]


def main():
    db = sqlite3.connect(f"file:{BASE}?mode=ro", uri=True)
    dias = dias_seguintes(DIAS)
    sem = linhas_sem_horas(db, dias)
    # o cmh só tem 3 dias de propósito: a CM confere-se nesses 3 dias
    sem_cm3 = [n for (f, n) in linhas_sem_horas(db, dias[:3], {"carris_metropolitana"})]
    sem_unir = [n for (f, n) in sem if f == "unir"]
    res = {"quando": datetime.datetime.now(LIS).isoformat(timespec="minutes"), "dias": DIAS,
           "sem_horas": {}, "em_falta": {}, "erros": {}}
    for (f, n), nome in sorted(sem.items()):
        res["sem_horas"].setdefault(f, []).append(f"{n} {nome}".strip())
    for nome, fn, lista, d in (("carris_metropolitana", cm_em_falta, sem_cm3, dias[:3]), ("unir", unir_em_falta, sem_unir, dias)):
        try:
            falta = fn(lista, d)
            if falta:
                res["em_falta"][nome] = falta
        except Exception as err:  # noqa: BLE001 — uma fonte em baixo não é uma linha em falta
            res["erros"][nome] = str(err)[:200]
    with open(SAIDA, "w") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    total = sum(len(v) for v in res["sem_horas"].values())
    print(f"Linhas sem horas nos próximos {DIAS} dias: {total} (a maioria sazonais ou de dias certos; lista em {SAIDA})")
    for k, v in res["erros"].items():
        print(f"AVISO  não consegui conferir {k}: {v}")
    for k, v in res["em_falta"].items():
        print(f"FALHOU {k}: {len(v)} linhas que a fonte oficial diz que circulam e a app não tem horas: {' '.join(v[:40])}")
    if not res["em_falta"]:
        print("OK     nenhuma linha em falta: as que não têm horas também não circulam segundo a fonte oficial")
    sys.exit(1 if res["em_falta"] else 0)


if __name__ == "__main__":
    main()
