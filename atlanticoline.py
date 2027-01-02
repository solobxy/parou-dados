#!/usr/bin/env python3
"""Atlânticoline (barcos entre as ilhas dos Açores): tabela pública do site de reservas -> GTFS.

https://booking.atlanticoline.pt/timetable/ mostra, para cada ligação e dia, as partidas e as chegadas e se a viagem se mantém.
Pede-se cada par de portos nos próximos dias (ida e volta vêm na mesma página) e juntam-se os troços do mesmo barco: Horta 09:00 →
Madalena 09:25 e Horta 09:00 → Velas 11:15 são uma só viagem com paragem na Madalena.
Triângulo (Faial, Pico, São Jorge) e Flores–Corvo andam todo o ano; as ligações à Terceira e à Graciosa só de maio a outubro.
Uso: python atlanticoline.py saida.zip [dias]"""
import collections
import concurrent.futures
import csv
import datetime as dt
import io
import re
import sys
import time
import urllib.parse
import urllib.request
import zipfile

PAGINA = "https://booking.atlanticoline.pt/timetable/"
UA = "PAROU.PT/1.0 (horarios de transportes; +https://parou.pt)"
PORTOS = {  # código do site: (nome, lat, lon)
    "HOR": ("Horta (Terminal Marítimo)", 38.54064, -28.62070), "MAD": ("Madalena do Pico (Terminal Marítimo)", 38.53521, -28.53008),
    "CPD": ("São Roque do Pico (Cais do Pico)", 38.53131, -28.32103), "VEL": ("Velas (Terminal Marítimo)", 38.67896, -28.20360),
    "CAL": ("Calheta de São Jorge (Porto)", 38.60026, -28.01022), "ADH": ("Angra do Heroísmo (Porto Pipas)", 38.65176, -27.21481),
    "PRV": ("Praia da Vitória (Porto)", 38.71135, -27.05246), "PRG": ("Graciosa (Porto da Praia)", 39.05336, -27.96938),
    "SCF": ("Santa Cruz das Flores (Porto)", 39.45141, -31.12595), "VNC": ("Vila do Corvo (Porto da Casa)", 39.67191, -31.10993)}
TODO_O_ANO = [("HOR", "MAD"), ("HOR", "VEL"), ("MAD", "VEL"), ("HOR", "CPD"), ("CPD", "VEL"), ("SCF", "VNC")]
SO_NO_VERAO = [("HOR", "ADH"), ("MAD", "ADH"), ("CPD", "ADH"), ("VEL", "ADH"), ("CAL", "ADH"), ("HOR", "CAL"), ("MAD", "CAL"), ("CPD", "CAL"),
               ("HOR", "PRV"), ("CPD", "PRV"), ("VEL", "PRV"), ("PRG", "PRV"), ("HOR", "PRG"), ("CPD", "PRG"), ("VEL", "PRG"), ("PRG", "ADH")]
LINHAS = [  # (portos possíveis, código, nome, cor): a primeira que contém todos os portos da viagem
    ({"HOR", "MAD"}, "Azul", "Horta – Madalena", "0070C0"), ({"SCF", "VNC"}, "Rosa", "Flores – Corvo", "E36BAE"),
    ({"CPD", "VEL"}, "Laranja", "São Roque do Pico – Velas", "ED7D31"), ({"HOR", "MAD", "CPD", "VEL"}, "Verde", "Horta – Pico – Velas", "2E9E4F"),
    ({"HOR", "MAD", "CPD", "VEL", "CAL", "ADH"}, "Lilás", "Triângulo – Calheta – Angra do Heroísmo", "8E5BB5"),
    (set(PORTOS), "Branca", "Triângulo – Graciosa – Terceira", "808080")]
AGENCIA = {"agency_id": "atlanticoline", "agency_name": "Atlânticoline", "agency_url": "https://www.atlanticoline.pt",
           "agency_timezone": "Atlantic/Azores", "agency_lang": "pt", "agency_phone": "292 242 000"}


def _get(url, prazo=45):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=prazo) as r:
        return r.read().decode("utf-8", "replace")


def ler_tudo(pedidos, ler, limite_s=400, voltas=(15, 25, 40), pausa=5):
    """{pedido: resultado} dos que responderam, e o último erro. O site deixa às vezes umas páginas penduradas: cada volta só repete
    as que faltam, com mais paciência, e o tempo total tem limite (a 1 e 2/1/2027 meia dúzia de páginas presas gastavam os 480 s
    do construtor e perdia-se tudo)."""
    fim, lidas, erro = time.monotonic() + limite_s, {}, ""
    for volta, prazo in enumerate(voltas):
        faltam = [p for p in pedidos if p not in lidas]
        if not faltam or time.monotonic() >= fim:
            break
        if volta:
            time.sleep(pausa)
        ex = concurrent.futures.ThreadPoolExecutor(3)
        try:
            tarefas = {ex.submit(ler, p, prazo): p for p in faltam}
            for f in concurrent.futures.as_completed(tarefas, timeout=max(1, fim - time.monotonic())):
                try:
                    lidas[tarefas[f]] = f.result()
                except Exception as err:  # noqa: BLE001
                    erro = str(err)[:140]
        except concurrent.futures.TimeoutError:
            erro = erro or f"passou de {limite_s} s"
        finally:
            ex.shutdown(wait=False, cancel_futures=True)
    return lidas, erro


def tapar(lidas, pedidos):
    """As páginas que não responderam ficam com o mesmo dia da semana mais perto (os barcos repetem-se de semana a semana). Devolve as que
    nem assim têm horário: um barco que desaparece sem aviso é pior do que ficar com a cópia de ontem."""
    sem, tapadas = [], 0
    for par, d in [p for p in pedidos if p not in lidas]:
        n = next((n for n in (7, -7, 14, -14) if (par, d + dt.timedelta(days=n)) in lidas), None)
        if n is None:
            sem.append((par, d))
            continue
        perto = (d + dt.timedelta(days=n)).isoformat()
        lidas[par, d] = [(de, para, d.isoformat(), a, b) for de, para, dia, a, b in lidas[par, d + dt.timedelta(days=n)] if dia == perto]
        tapadas += 1
    return sem, tapadas


def ler_pagina(html):
    """[(de, para, dia, partida, chegada)] em minutos; as viagens canceladas ficam de fora."""
    fora = []
    if "cw-timetable-journey-wrapper" not in html:
        raise ValueError("a página dos horários mudou")
    for tr in re.findall(r'<tr class="cw-timetable-departures (.*?)</tr>', html, flags=re.S):
        classe = tr.split('"', 1)[0]
        de, para = re.search(r"portfrom-P_(\w+)", classe), re.search(r"portto-P_(\w+)", classe)
        p = re.search(r'data-timetable-departure="(\d{4}-\d\d-\d\d)T(\d\d):(\d\d)', tr)
        c = re.search(r'cw-timetable-arrival"[^>]*>\s*<span[^>]*>\s*(\d\d):(\d\d)', tr)
        if not (de and para and p and c) or re.search(r"departure-(cancel|closed_cancel)", classe):
            continue
        a, b = int(p[2]) * 60 + int(p[3]), int(c[1]) * 60 + int(c[2])
        fora.append((de[1], para[1], p[1], a, b if b > a else b + 1440))
    return fora


def viagens_do_dia(trocos):
    """Troços de um dia -> viagens [(porto, chegada, partida)]: junta os que saem do mesmo porto à mesma hora e tira os que já lá estão."""
    trocos = set(trocos)
    saidas = collections.defaultdict(dict)
    for de, para, a, b in trocos:
        saidas[de, a][para] = b
    fora = []
    for (de, a), dest in saidas.items():
        passos = [[de, a, a]]
        for porto, chega in sorted(dest.items(), key=lambda x: x[1]):
            ult = passos[-1]
            if ult[0] != de:
                # o barco segue desse porto para este? A partida é a que chega aqui à mesma hora
                seg = [x for x in trocos if x[0] == ult[0] and x[1] == porto and x[2] >= ult[1] and x[3] == chega]
                if not seg:
                    continue
                ult[2] = min(x[2] for x in seg)
            passos.append([porto, chega, chega])
        fora.append([tuple(x) for x in passos])
    fora.sort(key=len, reverse=True)
    ficam = []
    for v in fora:
        pares = {(x[0], x[2], y[0], y[1]) for i, x in enumerate(v) for y in v[i + 1:]}
        if any(pares <= w[1] for w in ficam):
            continue
        ficam.append((v, pares))
    return sorted((v for v, _ in ficam), key=lambda v: v[0][2])


def linha_de(portos):
    portos = set(portos)
    return next(x for x in LINHAS if portos <= x[0])


def _csv(campos, linhas):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=campos, lineterminator="\n", extrasaction="ignore")
    w.writeheader()
    w.writerows(linhas)
    return buf.getvalue()


def hhmmss(m):
    return f"{m // 60:02d}:{m % 60:02d}:00"


def construir_gtfs(por_dia):
    """{data: [troços]} -> (bytes do zip, relatório). A mesma viagem em vários dias é uma só, com as datas em calendar_dates."""
    datas = collections.defaultdict(set)
    for d, trocos in por_dia.items():
        for v in viagens_do_dia(trocos):
            datas[tuple(v)].add(d)
    if not datas:
        raise ValueError("nenhuma viagem")
    trips, times, cal, rotas, portos, serv = [], [], [], {}, set(), {}
    for v, ds in sorted(datas.items(), key=lambda x: (x[0][0][2], x[0])):
        _, cod, nome, cor = linha_de(p for p, _, _ in v)
        ch = tuple(sorted(ds))
        if ch not in serv:
            serv[ch] = f"atl_s{len(serv) + 1}"
            cal += [{"service_id": serv[ch], "date": d.strftime("%Y%m%d"), "exception_type": 1} for d in ch]
        rotas[cod] = {"route_id": f"atl:{cod}", "agency_id": "atlanticoline", "route_short_name": cod, "route_long_name": nome, "route_type": 4,
                      "route_color": cor, "route_text_color": "FFFFFF", "route_url": PAGINA}
        tid = "atl_" + "_".join(f"{p}{a:04d}" + (f"-{b:04d}" if b != a else "") for p, a, b in v)
        ordem = ["SCF", "VNC", "HOR", "MAD", "CPD", "VEL", "CAL", "PRG", "ADH", "PRV"]
        trips.append({"route_id": f"atl:{cod}", "service_id": serv[ch], "trip_id": tid, "trip_headsign": PORTOS[v[-1][0]][0].split(" (")[0],
                      "direction_id": 0 if ordem.index(v[0][0]) < ordem.index(v[-1][0]) else 1})
        for k, (p, a, b) in enumerate(v):
            portos.add(p)
            times.append({"trip_id": tid, "arrival_time": hhmmss(a), "departure_time": hhmmss(b), "stop_id": f"atl:{p}", "stop_sequence": k + 1})
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("agency.txt", _csv(list(AGENCIA), [AGENCIA]))
        z.writestr("stops.txt", _csv(["stop_id", "stop_name", "stop_lat", "stop_lon"],
                                     [{"stop_id": f"atl:{p}", "stop_name": PORTOS[p][0], "stop_lat": PORTOS[p][1], "stop_lon": PORTOS[p][2]} for p in sorted(portos)]))
        z.writestr("routes.txt", _csv(list(next(iter(rotas.values()))), rotas.values()))
        z.writestr("trips.txt", _csv(["route_id", "service_id", "trip_id", "trip_headsign", "direction_id"], trips))
        z.writestr("stop_times.txt", _csv(["trip_id", "arrival_time", "departure_time", "stop_id", "stop_sequence"], times))
        z.writestr("calendar_dates.txt", _csv(["service_id", "date", "exception_type"], cal))
    return buf.getvalue(), {"linhas": len(rotas), "viagens": len(trips), "portos": len(portos)}


def verao(d):
    return dt.date(d.year, 5, 1) <= d <= dt.date(d.year, 10, 31)


def descarregar_e_converter(log=print, hoje=None, dias=17):
    hoje = hoje or dt.date.today()
    datas = [hoje + dt.timedelta(days=n) for n in range(-1, dias)]
    pedidos = [(par, d) for d in datas for par in TODO_O_ANO + (SO_NO_VERAO if verao(d) else [])]
    por_dia = collections.defaultdict(list)

    def um(p, prazo):
        (a, b), d = p
        return ler_pagina(_get(PAGINA + "?" + urllib.parse.urlencode({
            "cw_timetable_bookingflow": "RETURN", "cw_timetable_route": f"P~{a}-P~{b}", "cw_timetable_datefrom": d.isoformat(),
            "cw_timetable_datefromreturn": d.isoformat()}), prazo))

    lidas, erro = ler_tudo(pedidos, um)
    falhas = len(pedidos) - len(lidas)
    sem, _ = tapar(lidas, pedidos)
    if sem or falhas > len(pedidos) * 0.25:
        raise RuntimeError(f"demasiadas páginas por ler ({falhas}/{len(pedidos)}, {len(sem)} sem dia parecido; ex.: {erro})")
    for trocos in lidas.values():
        for de, para, dia, a, b in trocos:
            if de in PORTOS and para in PORTOS:
                por_dia[dt.date.fromisoformat(dia)].append((de, para, a, b))
    corpo, rel = construir_gtfs({d: t for d, t in por_dia.items() if d in datas})
    log(f"  atlanticoline: {rel}, {len([d for d in datas if por_dia.get(d)])}/{len(datas)} dias com barcos" + (f", {falhas} páginas tapadas com a semana ao lado" if falhas else ""))
    return corpo


if __name__ == "__main__":
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 17
    with open(sys.argv[1] if len(sys.argv) > 1 else "atlanticoline.zip", "wb") as f:
        f.write(descarregar_e_converter(dias=n))
