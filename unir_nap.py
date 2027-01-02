"""UNIR: horário oficial de 2027 (1/1 a 31/8), do ponto de acesso a dados da própria UNIR (NAP).

O tempo real e os planos da UNIR vêm da plataforma GO da TML, mas a 31/12/2026 todos os planos acabaram lá sem haver os de 2027, e a app
ficou com uma cópia de dezembro. A TMP publicou o de 2027 no NAP a 22/12/2026. Aqui:
  preparar(zip do NAP) -> unir/horarios-oficiais.zip, no mesmo formato do da TML (operador por lote, viagens «[NAP][operador]código»);
  escolher(corpo da TML) -> cada lote vem da TML enquanto lá tiver plano (só esses códigos batem com o tempo real) e deste ficheiro quando
  não tiver. Os barcos do Douro (lote 6) só existem aqui.

Ficheiro novo: python3 unir_nap.py gtfs-unir.zip   (o endereço do NAP é uma partilha da TMP: não fica escrito neste repositório, que é público)"""
import collections
import csv
import datetime as dt
import io
import math
import os
import re
import sys
import zipfile

PASTA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "unir")
FICHEIRO = os.path.join(PASTA, "horarios-oficiais.zip")
OPERADORES = {"ut1": ("KJTOU", "UT1", "Vianorbus"), "ut2": ("1H6XC", "UT2", "NEX Continental"), "ut3": ("OP1VZ", "UT3", "Porto Mobilidade"),
              "ut4": ("VZAS3", "UT4", "Transportes Beira Douro"), "ut5": ("8NDX4", "UT5", "Xerbus"), "ut6": ("0AMEO", "UT6", "Barcos do Douro")}
# O número na rota é o de sempre (ln:1608) e o do autocarro mudou (162): a linha fica com o código antigo por dentro (unir/linhas.json tem o novo)
NUMERO_NA_ROTA = {"Barco Andante 1", "Barco Andante 2", "162", "163", "164", "165", "166"}


def _linhas(zf, nome):
    if nome not in zf.namelist():
        return []
    return csv.DictReader(io.TextIOWrapper(zf.open(nome), "utf-8-sig"))


def _hora(h):
    a, b, c = (h.strip().split(":") + ["00"])[:3]
    return int(a) * 3600 + int(b) * 60 + int(c)


def simplificar(ps, metros=6.0):
    """Douglas-Peucker: o desenho fica a menos de `metros` do original"""
    if len(ps) < 3:
        return ps
    k = math.cos(math.radians(ps[0][0])) * 111320
    xy = [(lo * k, la * 111320) for la, lo in ps]
    fica, pilha = {0, len(ps) - 1}, [(0, len(ps) - 1)]
    while pilha:
        a, b = pilha.pop()
        (x1, y1), (x2, y2) = xy[a], xy[b]
        dx, dy = x2 - x1, y2 - y1
        n2, pior, onde = dx * dx + dy * dy, metros, None
        for i in range(a + 1, b):
            x, y = xy[i]
            t = max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / n2)) if n2 else 0.0
            d = math.hypot(x - x1 - t * dx, y - y1 - t * dy)
            if d > pior:
                pior, onde = d, i
        if onde is not None:
            fica.add(onde)
            pilha += [(a, onde), (onde, b)]
    return [ps[i] for i in sorted(fica)]


def preparar(corpo):
    """(bytes do zip no formato da TML, relatório)"""
    zf = zipfile.ZipFile(io.BytesIO(corpo))
    rotas = {r["route_id"]: r for r in _linhas(zf, "routes.txt")}
    viagens, sem_lote = {}, 0
    for t in _linhas(zf, "trips.txt"):
        ut = t["service_id"].split(":")[0].lower()
        if ut not in OPERADORES or t["route_id"] not in rotas:
            sem_lote += 1
            continue
        viagens[t["trip_id"]] = (t, ut)
    usadas_rotas = {(t["route_id"], ut) for t, ut in viagens.values()}
    servicos = {t["service_id"] for t, _ in viagens.values()}
    formas = {t["shape_id"] for t, _ in viagens.values() if t.get("shape_id")}
    pre = lambda ut: f"[NAP][{OPERADORES[ut][0]}]"
    saida = {}
    saida["agency.txt"] = (["agency_id", "agency_name", "agency_url", "agency_timezone", "agency_lang", "agency_code"],
                           [[a, "UNIR", "https://www.unirmobilidade.pt", "Europe/Lisbon", "pt", c] for a, c, _ in OPERADORES.values()])
    def numero(r):
        curto = r["route_short_name"].strip()
        return r["route_id"].split(":")[1] if curto in NUMERO_NA_ROTA else curto
    saida["routes.txt"] = (["route_id", "agency_id", "route_short_name", "route_long_name", "route_type", "route_color"],
                           [[f"[{OPERADORES[ut][0]}]{rid}", OPERADORES[ut][0], numero(rotas[rid]), rotas[rid]["route_long_name"], rotas[rid]["route_type"],
                             rotas[rid].get("route_color") or ""] for rid, ut in sorted(usadas_rotas)])
    saida["trips.txt"] = (["trip_id", "route_id", "service_id", "trip_headsign", "direction_id", "shape_id"],
                          [[pre(ut) + tid, f"[{OPERADORES[ut][0]}]{t['route_id']}", pre(ut) + t["service_id"], t["trip_headsign"], t.get("direction_id") or "0",
                            "[NAP]" + t["shape_id"] if t.get("shape_id") else ""] for tid, (t, ut) in sorted(viagens.items())])
    dias = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
    dono = {t["service_id"]: ut for t, ut in viagens.values()}
    saida["calendar.txt"] = (["service_id", *dias, "start_date", "end_date"],
                             [[pre(dono[c["service_id"]]) + c["service_id"], *[c[d] for d in dias], c["start_date"], c["end_date"]] for c in _linhas(zf, "calendar.txt") if c["service_id"] in servicos])
    saida["calendar_dates.txt"] = (["service_id", "date", "exception_type"],
                                   [[pre(dono[c["service_id"]]) + c["service_id"], c["date"], c["exception_type"]] for c in _linhas(zf, "calendar_dates.txt") if c["service_id"] in servicos])
    horas, paragens, ant = [], set(), {}
    for s in _linhas(zf, "stop_times.txt"):
        v = viagens.get(s["trip_id"])
        if not v:
            continue
        paragens.add(s["stop_id"])
        horas.append([pre(v[1]) + s["trip_id"], s["arrival_time"], s["departure_time"], s["stop_id"], s["stop_sequence"]])
        ant.setdefault(s["trip_id"], []).append((int(s["stop_sequence"]), _hora(s["departure_time"])))
    tras = [t for t, l in ant.items() if [h for _, h in sorted(l)] != sorted(h for _, h in l)]
    saida["stop_times.txt"] = (["trip_id", "arrival_time", "departure_time", "stop_id", "stop_sequence"], horas)
    saida["stops.txt"] = (["stop_id", "stop_code", "stop_name", "stop_lat", "stop_lon", "zone_id", "legacy_ids"],
                          [[s["stop_id"], re.sub(r"^prg:", "", s["stop_id"]), s["stop_name"], s["stop_lat"], s["stop_lon"], (s.get("zone_id") or "").replace("anda:", ""), "NAP-" + s["stop_id"]]
                           for s in _linhas(zf, "stops.txt") if s["stop_id"] in paragens])
    pontos = collections.defaultdict(list)
    for s in _linhas(zf, "shapes.txt"):
        if s["shape_id"] in formas:
            pontos[s["shape_id"]].append((int(s["shape_pt_sequence"]), float(s["shape_pt_lat"]), float(s["shape_pt_lon"])))
    desenho = []
    for sid, ps in sorted(pontos.items()):
        for i, (la, lo) in enumerate(simplificar([(a, b) for _, a, b in sorted(ps)]), 1):
            desenho.append(["[NAP]" + sid, f"{la:.5f}", f"{lo:.5f}", i])
    saida["shapes.txt"] = (["shape_id", "shape_pt_lat", "shape_pt_lon", "shape_pt_sequence"], desenho)
    inicio = next((i.get("feed_start_date") for i in _linhas(zf, "feed_info.txt")), "") or ""
    o = io.BytesIO()
    with zipfile.ZipFile(o, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zo:
        zo.comment = inicio.encode()  # primeiro dia em que este horário vale
        for nome, (cab, ls) in saida.items():
            t = io.StringIO()
            w = csv.writer(t, lineterminator="\n")
            w.writerow(cab)
            w.writerows(ls)
            zo.writestr(zipfile.ZipInfo(nome, (2027, 1, 1, 0, 0, 0)), t.getvalue(), zipfile.ZIP_DEFLATED, 9)
    return o.getvalue(), {"viagens": len(viagens), "linhas": len({numero(rotas[r]) for r, _ in usadas_rotas}), "paragens": len(paragens), "sem_lote": sem_lote,
                          "horas_para_tras": tras[:5], "pontos": len(desenho)}


def validade(corpo):
    """{código do operador: último dia (aaaammdd) em que tem viagens}"""
    zf = zipfile.ZipFile(io.BytesIO(corpo))
    agencia = {r["route_id"]: r.get("agency_id") or "" for r in _linhas(zf, "routes.txt")}
    de = {t["service_id"]: agencia.get(t["route_id"], "") for t in _linhas(zf, "trips.txt")}
    fim = collections.defaultdict(str)
    for c in _linhas(zf, "calendar.txt"):
        if c["service_id"] in de and any(c.get(d) == "1" for d in ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")):
            fim[de[c["service_id"]]] = max(fim[de[c["service_id"]]], c["end_date"])
    for c in _linhas(zf, "calendar_dates.txt"):
        if c["exception_type"] == "1" and c["service_id"] in de:
            fim[de[c["service_id"]]] = max(fim[de[c["service_id"]]], c["date"])
    return {re.sub(r"^(\[[^\]]*\])+", "", a) or a.strip("[]"): d for a, d in fim.items() if d}


def so_operadores(corpo, ficam):
    """O mesmo GTFS só com as viagens dos operadores `ficam`"""
    zf = zipfile.ZipFile(io.BytesIO(corpo))
    limpo = lambda a: re.sub(r"^(\[[^\]]*\])+", "", a or "") or (a or "").strip("[]")
    rotas = {r["route_id"] for r in _linhas(zf, "routes.txt") if limpo(r.get("agency_id")) in ficam}
    viagens = {t["trip_id"]: t["service_id"] for t in _linhas(zf, "trips.txt") if t["route_id"] in rotas}
    servicos = set(viagens.values())
    guarda = {"routes.txt": ("route_id", rotas), "trips.txt": ("trip_id", viagens), "stop_times.txt": ("trip_id", viagens),
              "calendar.txt": ("service_id", servicos), "calendar_dates.txt": ("service_id", servicos)}
    o = io.BytesIO()
    with zipfile.ZipFile(o, "w", zipfile.ZIP_DEFLATED) as zo:
        for nome in zf.namelist():
            if nome not in guarda:
                zo.writestr(nome, zf.read(nome))
                continue
            col, quais = guarda[nome]
            ler = csv.DictReader(io.TextIOWrapper(zf.open(nome), "utf-8-sig"))
            t = io.StringIO()
            w = csv.DictWriter(t, fieldnames=ler.fieldnames, lineterminator="\n")
            w.writeheader()
            w.writerows(r for r in ler if r[col] in quais)
            zo.writestr(nome, t.getvalue())
    return o.getvalue()


def escolher(corpo, hoje, juntar, log=print, ficheiro=FICHEIRO):
    """corpo: GTFS da TML (ou None). Devolve o GTFS a usar. `juntar(principal, extra, prefixo)` é o juntar_gtfs do construtor."""
    if not os.path.exists(ficheiro):
        return corpo
    with open(ficheiro, "rb") as f:
        nap = f.read()
    dia, no_nap = hoje.strftime("%Y%m%d"), validade(nap)
    if dia < zipfile.ZipFile(io.BytesIO(nap)).comment.decode():
        return corpo
    na_tml = validade(corpo) if corpo else {}
    ficam = {a for a, fim in na_tml.items() if fim >= dia}
    daqui = {a for a, fim in no_nap.items() if fim >= dia and a not in ficam}
    if not daqui:
        return corpo
    log(f"  unirh: horário oficial da UNIR (NAP) para {sorted(daqui)}; da plataforma da TML para {sorted(ficam) or 'nenhum'}")
    nosso = so_operadores(nap, daqui) if set(no_nap) - daqui else nap
    if not corpo:
        return nosso
    # operadores sem plano em lado nenhum continuam com o último que houve (a ponte do construtor trata deles)
    da_tml = set(na_tml) - daqui
    return juntar(so_operadores(corpo, da_tml), nosso, "") if da_tml else nosso


if __name__ == "__main__":
    with open(sys.argv[1], "rb") as f:
        novo, rel = preparar(f.read())
    with open(FICHEIRO, "wb") as f:
        f.write(novo)
    print(rel, f"{len(novo) / 1e6:.1f} MB", validade(novo))
