#!/usr/bin/env python3
"""Redes urbanas com o site da Ubirider (Évora, Beja): horários, paragens e percursos do próprio site do operador -> GTFS.

Os sites https://www.trevo.com.pt e https://www.urbanasbeja.pt (Rodoviária do Alentejo) mostram as linhas, as paragens e os
horários a partir de um serviço público sem chave (external-website-bff.api.ubirider.com/network/getInfo):
  network/getNetwork         linhas e paragens com coordenadas
  network/getRouteDetails    variantes («patterns») com a sequência de paragens e o traçado
  network/getRouteSchedules  por variante: calendários semanais com datas, feriados e as horas em cada paragem
Só se leem estes três. Juntas a 30/12/2026: Évora e Beja não tinham nenhum autocarro local na PAROU."""
import concurrent.futures
import csv
import datetime
import io
import json
import sys
import time
import urllib.request
import zipfile

import tuba_barcelos
from azoresbus import _csv, descodificar_polyline, nome_bonito

API = "https://external-website-bff.api.ubirider.com/network/getInfo"
UA = "PAROU.PT/1.0 (horarios de transportes; +https://parou.pt)"
DIAS_VISTOS = 24
DIAS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")

REDES = {
    "trevo_evora": {"operador": "EBUS", "agencia_id": 133, "prefixo": "trevo", "pagina": "https://www.trevo.com.pt/",
                    "nome": "TREVO (Évora)", "cor": "30BBCA", "minimo": (10, 200, 150)},
    "urbanas_beja": {"operador": "BEJA", "agencia_id": 140, "prefixo": "ubeja",
                     "pagina": "https://www.urbanasbeja.pt/", "nome": "Urbanas de Beja", "cor": "E30613",
                     "minimo": (5, 100, 120), "feriados_todos": True},
    # Ilha Terceira (EVT): urbanas de Angra e da Praia e as carreiras da ilha toda
    "mobiazores": {"operador": "MOBIAZORES", "agencia_id": 250, "prefixo": "evt", "pagina": "https://www.mobiazores.pt/",
                   "nome": "MobiAzores (Terceira)", "cor": "0E8AA0", "minimo": (18, 350, 350),
                   "feriado_domingo": True},
}


def _pedir(rede, endpoint, tentativas=4, **params):
    cfg = REDES[rede]
    corpo = json.dumps({"operatorID": cfg["operador"], "endpoint": f"network/{endpoint}",
                        "params": {"agencyID": cfg["agencia_id"], **params}}).encode()
    erro = None
    for n in range(tentativas):
        try:
            req = urllib.request.Request(API, data=corpo, headers={
                "User-Agent": UA, "Content-Type": "application/json", "Accept": "application/json",
                "Origin": cfg["pagina"].rstrip("/"), "Referer": cfg["pagina"]})
            with urllib.request.urlopen(req, timeout=40) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as err:  # noqa: BLE001
            erro = err
            time.sleep(1.5 * (n + 1))
    raise RuntimeError(f"{rede} {endpoint} {params}: {erro}")


def descarregar(rede, hoje=None, log=print, trabalhadores=5):
    hoje = hoje or datetime.date.today()
    dia = hoje.isoformat()
    base = _pedir(rede, "getNetwork")
    detalhes, horarios = {}, {}
    with concurrent.futures.ThreadPoolExecutor(trabalhadores) as ex:
        for r, det in zip(base["routes"], ex.map(lambda r: _pedir(rede, "getRouteDetails", routeID=r["id"]), base["routes"])):
            detalhes[r["id"]] = det
        pares = [(rid, p["patternID"]) for rid, d in detalhes.items() for p in ((d.get("patterns") or {}).get("entities") or {}).values()]
        # Num feriado o site só devolve o que anda nesse dia: pede-se sempre um dia normal
        while feriado_no_site(rede, pares, dia):
            dia = (datetime.date.fromisoformat(dia) + datetime.timedelta(days=1)).isoformat()
        for par, h in zip(pares, ex.map(lambda p: _pedir(rede, "getRouteSchedules", routeID=p[0], patternID=p[1], date=dia), pares)):
            horarios[par] = h
        # Beja tem um horário para as aulas (E-U) e outro para as férias (FE-U), com as mesmas datas: só o campo «isActive»,
        # pedido dia a dia, diz qual anda. Basta uma variante por cada calendário.
        falta, amostra = {c for h in horarios.values() for c in (h.get("calendars") or {})}, []
        while falta:
            par = max(pares, key=lambda q: len(falta & set(horarios[q].get("calendars") or {})))
            falta -= set(horarios[par].get("calendars") or {})
            amostra.append(par)
        parados = set()
        pedidos = [(par, hoje + datetime.timedelta(days=n)) for n in range(-1, DIAS_VISTOS) for par in amostra]
        for (par, d), h in zip(pedidos, ex.map(lambda q: _pedir(rede, "getRouteSchedules", routeID=q[0][0], patternID=q[0][1],
                                                                date=q[1].isoformat()), pedidos)):
            if not h.get("isExceptionDate"):
                parados |= {(c, d) for c, v in (h.get("calendars") or {}).items() if v.get("isActive") is False}
    log(f"  {rede}: {len(base['routes'])} linhas, {len(base['stops'])} paragens, {len(pares)} variantes no site")
    return {"base": base, "detalhes": detalhes, "horarios": horarios, "parados": parados}


def feriado_no_site(rede, pares, dia):
    return bool(pares) and bool(_pedir(rede, "getRouteSchedules", routeID=pares[0][0], patternID=pares[0][1], date=dia).get("isExceptionDate"))


def carnaval(d):
    a, b, c = d.year % 19, d.year // 100, d.year % 100
    h = (19 * a + b - b // 4 - (b - (b + 8) // 25 + 1) // 3 + 15) % 30
    l = (32 + 2 * (b % 4) + 2 * (c // 4) - h - c % 4) % 7
    m = (a + 11 * h + 22 * l) // 451
    pascoa = datetime.date(d.year, (h + l - 7 * m + 114) // 31, (h + l - 7 * m + 114) % 31 + 1)
    return d == pascoa - datetime.timedelta(days=47)


def domingo_perto(d):
    n = (6 - d.weekday()) % 7
    return d + datetime.timedelta(days=n if n <= 3 else n - 7)


def _hora(txt):
    h, m, s = (int(x) for x in txt.split(":"))
    return h * 3600 + m * 60 + s


def _hhmmss(seg):
    return f"{seg // 3600:02d}:{seg % 3600 // 60:02d}:{seg % 60:02d}"


def construir_gtfs(dados, rede):
    cfg = REDES[rede]
    pre = cfg["prefixo"]
    agencia = {"agency_id": rede, "agency_name": cfg["nome"], "agency_url": cfg["pagina"],
               "agency_timezone": "Europe/Lisbon", "agency_lang": "pt"}
    paragens = {p["id"]: p for p in dados["base"]["stops"]}
    routes, trips, stop_times, shapes, usadas = [], [], [], [], set()
    calendarios, excecoes, vistas, tracados, ids = {}, set(), set(), set(), set()
    saltadas = 0
    especiais = {}  # data -> calendário que substitui todos os outros nesse dia
    for r in dados["base"]["routes"]:
        det = dados["detalhes"][r["id"]]
        nome = nome_bonito(r["name"])
        curto = (r.get("shortName") or "").strip() or nome.replace("Linha ", "")
        rid = f"{pre}_{r['id']}"
        n_viagens = 0
        for p in ((det.get("patterns") or {}).get("entities") or {}).values():
            h = dados["horarios"].get((r["id"], p["patternID"])) or {}
            seq = p["stopSequence"]
            for cid, viagens in (h.get("schedules") or {}).items():
                cal = (h.get("calendars") or {}).get(str(cid))
                if not cal:
                    saltadas += len(viagens)
                    continue
                sid = f"{pre}_{cid}"
                calendarios[sid] = {"service_id": sid, **{d: int(bool(cal[d])) for d in DIAS},
                                    "start_date": cal["startDate"][:10].replace("-", ""),
                                    "end_date": cal["endDate"][:10].replace("-", "")}
                exc = h.get("exceptions") or {}
                if isinstance(exc, dict):  # «ids» diz qual é o calendário que anda nessa data (o de domingos e feriados)
                    for k, data in (exc.get("dates") or {}).items():
                        servico = (exc.get("ids") or {}).get(k)
                        if servico:
                            especiais[data[:10]] = str(servico)
                for horas in viagens:
                    if len(horas) != len(seq) or len(seq) < 2 or any(s not in paragens for s in seq):
                        saltadas += 1
                        continue
                    chave = (rid, sid, tuple(seq), tuple(horas))
                    if chave in vistas:
                        continue
                    vistas.add(chave)
                    tid = f"{pre}_{r['id']}_{p['patternID']}_{cid}_{horas[0].replace(':', '')}"
                    while tid in ids:
                        tid += "b"
                    ids.add(tid)
                    sh = ""
                    linha = (det.get("shapes") or {}).get(str(p.get("shapeID"))) if isinstance(det.get("shapes"), dict) else None
                    if linha:
                        sh = f"{pre}_sh_{p['shapeID']}"
                        if sh not in tracados:
                            tracados.add(sh)
                            for n, (la, lo) in enumerate(descodificar_polyline(linha)):
                                shapes.append({"shape_id": sh, "shape_pt_lat": f"{la:.6f}", "shape_pt_lon": f"{lo:.6f}", "shape_pt_sequence": n + 1})
                    trips.append({"route_id": rid, "service_id": sid, "trip_id": tid, "trip_headsign": nome_bonito(p["name"]),
                                  "direction_id": 0, "shape_id": sh})
                    n_viagens += 1
                    antes = -1
                    for n, (s, hora) in enumerate(zip(seq, horas)):
                        t = _hora(hora)
                        while t < antes - 6 * 3600:
                            t += 86400
                        t = max(t, antes)
                        antes = t
                        usadas.add(s)
                        stop_times.append({"trip_id": tid, "arrival_time": _hhmmss(t), "departure_time": _hhmmss(t),
                                           "stop_id": f"{pre}_{s}", "stop_sequence": n + 1})
        if n_viagens:
            routes.append({"route_id": rid, "agency_id": rede, "route_short_name": curto, "route_long_name": nome, "route_type": 3,
                           "route_color": (r.get("color") or cfg["cor"]).lstrip("#")[:6],
                           "route_text_color": (r.get("textColor") or "FFFFFF").lstrip("#")[:6], "route_url": cfg["pagina"]})
    if especiais and cfg.get("feriados_todos"):
        # O site só tem parte dos feriados (em 2027 faltam o Ano Novo, a Sexta-Feira Santa e o Carnaval) e o PDF do operador
        # diz «exceto domingos, feriados e dia de Carnaval»: os que faltam levam o mesmo calendário dos outros feriados.
        comum = max(set(especiais.values()), key=list(especiais.values()).count)
        ate = max(c["end_date"] for c in calendarios.values())
        d = datetime.date.today() - datetime.timedelta(days=2)
        while d.strftime("%Y%m%d") <= ate:
            if tuba_barcelos.feriado(d) or carnaval(d):
                # o de domingos e feriados de Beja só anda em tempo de aulas; no Ano Novo não há nenhum autocarro
                especiais.setdefault(d.isoformat(), "" if (comum, domingo_perto(d)) in (dados.get("parados") or ()) else comum)
            d += datetime.timedelta(days=1)
    if cfg.get("feriado_domingo"):  # «nos feriados só se efetuam as viagens marcadas para domingos» (horários da EVT); o site não os marca
        d = datetime.date.today() - datetime.timedelta(days=2)
        ate = max((c["end_date"] for c in calendarios.values()), default="")
        while d.strftime("%Y%m%d") <= ate:
            if tuba_barcelos.feriado(d) or carnaval(d - datetime.timedelta(days=97)):  # a segunda-feira do Espírito Santo é o Dia dos Açores
                dom = [k for k, c in calendarios.items() if c["sunday"] and not c["monday"] and c["start_date"] <= d.strftime("%Y%m%d") <= c["end_date"]]
                if len(dom) == 1:
                    especiais.setdefault(d.isoformat(), dom[0][len(pre) + 1:])
            d += datetime.timedelta(days=1)
    for cid, d in dados.get("parados") or ():
        c = calendarios.get(f"{pre}_{cid}")
        ymd = d.strftime("%Y%m%d")
        if c and d.isoformat() not in especiais and c[DIAS[d.weekday()]] and c["start_date"] <= ymd <= c["end_date"]:
            excecoes.add((c["service_id"], ymd, 2))
    for data, servico in especiais.items():
        d = datetime.date.fromisoformat(data)
        for sid, c in calendarios.items():
            anda = bool(c[DIAS[d.weekday()]]) and c["start_date"] <= d.strftime("%Y%m%d") <= c["end_date"]
            if anda != (sid == f"{pre}_{servico}"):
                excecoes.add((sid, d.strftime("%Y%m%d"), 2 if anda else 1))
    stops = [{"stop_id": f"{pre}_{s}", "stop_name": nome_bonito(paragens[s]["name"]), "stop_lat": f"{paragens[s]['lat']:.6f}",
              "stop_lon": f"{paragens[s]['lng']:.6f}"} for s in sorted(usadas)]
    ficheiros = [
        _csv("agency.txt", list(agencia), [agencia]),
        _csv("stops.txt", ["stop_id", "stop_name", "stop_lat", "stop_lon"], stops),
        _csv("routes.txt", ["route_id", "agency_id", "route_short_name", "route_long_name", "route_type", "route_color",
                            "route_text_color", "route_url"], routes),
        _csv("trips.txt", ["route_id", "service_id", "trip_id", "trip_headsign", "direction_id", "shape_id"], trips),
        _csv("stop_times.txt", ["trip_id", "arrival_time", "departure_time", "stop_id", "stop_sequence"], stop_times),
        _csv("calendar.txt", ["service_id", *DIAS, "start_date", "end_date"], list(calendarios.values())),
        _csv("calendar_dates.txt", ["service_id", "date", "exception_type"],
             [{"service_id": a, "date": b, "exception_type": c} for a, b, c in sorted(excecoes)]),
        _csv("shapes.txt", ["shape_id", "shape_pt_lat", "shape_pt_lon", "shape_pt_sequence"], shapes),
        _csv("feed_info.txt", ["feed_publisher_name", "feed_publisher_url", "feed_lang", "feed_version"],
             [{"feed_publisher_name": f"PAROU.PT (a partir dos horários do site {cfg['pagina']})",
               "feed_publisher_url": "https://parou.pt", "feed_lang": "pt", "feed_version": datetime.date.today().isoformat()}]),
    ]
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for nome, txt in ficheiros:
            z.writestr(nome, txt)
    return buf.getvalue(), {"linhas": len(routes), "paragens": len(stops), "viagens": len(trips), "saltadas": saltadas}


def descarregar_e_converter(rede, log=print, hoje=None):
    corpo, rel = construir_gtfs(descarregar(rede, hoje=hoje, log=log), rede)
    log(f"  {rede}: {rel}")
    ml, mp, mv = REDES[rede]["minimo"]
    if rel["linhas"] < ml or rel["paragens"] < mp or rel["viagens"] < mv:
        raise RuntimeError(f"{rede}: horário incompleto no site do operador ({rel})")
    if rel["saltadas"] > rel["viagens"] * 0.02:
        raise RuntimeError(f"{rede}: demasiadas viagens sem paragens certas ({rel})")
    return corpo


if __name__ == "__main__":
    with open(sys.argv[2] if len(sys.argv) > 2 else f"{sys.argv[1]}.zip", "wb") as f:
        f.write(descarregar_e_converter(sys.argv[1]))
