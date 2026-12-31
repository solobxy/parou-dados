#!/usr/bin/env python3
"""Horários oficiais da plataforma GO (hub público da TML, https://go.tmlmobilidade.pt): GTFS de cada operador, por planos com datas.

O hub já não é só da região de Lisboa: tem 28 operadores do país. Cada um publica planos («de 25/11 a 31/12», «de 1/1 a 31/12/2027»), às
vezes semanas antes do seu próprio site: a 31/12/2026 o ficheiro do site do TCB (Barreiro) acabava nesse dia e o plano de 2027 já lá
estava; e a RMTejo II tinha 162 linhas e 4966 paragens, quando o PDF da MEIO só dava 119 e 1241.

Junta os planos que apanham a janela, cada um só nos seus dias (o que começa depois manda), num só GTFS com as datas em
calendar_dates. As linhas e as paragens com o mesmo id nos dois planos são a mesma.
Uso: python planos_hub.py lista | python planos_hub.py <rede> saida.zip [AAAA-MM-DD]"""
import collections
import csv
import datetime as dt
import io
import json
import sys
import time
import urllib.request
import zipfile

LISTA = "https://go.tmlmobilidade.pt/hub/api/v1/Y4FLB/plans"
UA = "PAROU.PT/1.0 (horarios de transportes; +https://parou.pt)"
REDES = {  # rede da PAROU: (código do operador, nome no hub, mínimo de viagens para se confiar no ficheiro)
    "tcb_barreiro": ("8", "Transportes Colectivos do Barreiro", 1500),
    "meio_tejo": ("24", "RMTejo II", 700),
}
# ids que as páginas e os favoritos já usavam (do tempo dos PDFs), pelo número da linha
ID_DA_LINHA = {"meio_tejo": ("meio_", "00857A")}
# Operadores do hub que a PAROU já tem por outra fonte (oficial). Um que não esteja aqui nem em REDES é um operador por juntar.
POR_OUTRA_FONTE = {
    ("1", "Carris"), ("1", "Horários do Funchal"), ("1", "Transdev"), ("2", "Expressdiagram"), ("3", "Etapas Remotas"), ("4", "Rota da Razão"),
    ("15", "Fertagus"), ("16", "Metro Transportes do Sul"), ("2", "Metropolitano de Lisboa"), ("2", "Rodoeste"), ("21", "MobiCascais"),
    ("3", "Comboios de Portugal"), ("3", "Companhia de Autocarros da Madeira"), ("4", "Transtejo Soflusa"), ("41", "Viação Alvorada"),
    ("42", "Rodoviária de Lisboa"), ("43", "Transportes Sul do Tejo"), ("44", "Alsa Todi"), ("59", "Flaviamobil"), ("91", "CIRA Busway"),
    ("UT1", "Vianorbus"), ("UT2", "NEX Continental"), ("UT3", "Porto Mobilidade"), ("UT4", "Transportes Beira Douro"), ("UT5", "Xerbus"),
    ("sit", "SIT Metropolitano da Região de Coimbra")}


def _get(url, timeout=120, tentativas=3):
    erro = None
    for n in range(tentativas):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=timeout) as r:
                return r.read()
        except Exception as err:  # noqa: BLE001
            erro = err
            time.sleep(2 * (n + 1))
    raise RuntimeError(f"{url[:90]}: {erro}")


def planos():
    d = json.loads(_get(LISTA, timeout=60))
    return d["data"] if isinstance(d, dict) else d


def por_juntar(lista, hoje):
    """Operadores com plano a valer que a PAROU ainda não tem: [(código, nome)]."""
    dia = int(hoje.strftime("%Y%m%d"))
    tem = POR_OUTRA_FONTE | {(c, n) for c, n, _ in REDES.values()}
    return sorted({(str(p.get("agency_code")), p.get("agency_name")) for p in lista if int(p.get("active_until") or 0) >= dia} - tem, key=str)


def data(n):
    return dt.datetime.strptime(str(n), "%Y%m%d").date()


def escolher(lista, codigo, nome, de, ate):
    """[(plano, primeiro dia, último dia)] que cobrem de..ate, sem se sobreporem: num dia com dois planos manda o que começa depois
    (e, a começar no mesmo dia, o publicado por último). Sem plano para o fim da janela, os dias que faltam ficam por cobrir."""
    meus = [p for p in lista if str(p.get("agency_code")) == codigo and p.get("agency_name") == nome
            and (p.get("operation_gtfs_normalized_url") or p.get("operation_gtfs_original_url"))
            and data(p["active_from"]) <= ate and data(p["active_until"]) >= de]
    dono = {}
    for p in sorted(meus, key=lambda p: (p["active_from"], p.get("created_at") or 0)):
        d = max(de, data(p["active_from"]))
        while d <= min(ate, data(p["active_until"])):
            dono[d] = p
            d += dt.timedelta(days=1)
    fora = []
    for d in sorted(dono):
        if fora and fora[-1][0] is dono[d] and fora[-1][2] == d - dt.timedelta(days=1):
            fora[-1][2] = d
        else:
            fora.append([dono[d], d, d])
    return [tuple(x) for x in fora]


def _linhas(z, nome):
    alvo = next((n for n in z.namelist() if n.rsplit("/", 1)[-1].lower() == nome), None)
    return list(csv.DictReader(io.TextIOWrapper(z.open(alvo), "utf-8-sig"))) if alvo else []


def servicos_por_dia(z, de, ate):
    """{service_id: {datas}} entre de e ate."""
    dias = [de + dt.timedelta(days=n) for n in range((ate - de).days + 1)]
    cols = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
    r = collections.defaultdict(set)
    for c in _linhas(z, "calendar.txt"):
        r[c["service_id"]] |= {d for d in dias if c["start_date"] <= d.strftime("%Y%m%d") <= c["end_date"] and c[cols[d.weekday()]] == "1"}
    validos = {d.strftime("%Y%m%d"): d for d in dias}
    for x in _linhas(z, "calendar_dates.txt"):
        if x["date"] in validos:
            (r[x["service_id"]].add if x["exception_type"] == "1" else r[x["service_id"]].discard)(validos[x["date"]])
    return {k: v for k, v in r.items() if v}


def juntar(partes):
    """[(bytes do GTFS, primeiro dia, último dia)] -> bytes de um só GTFS, com cada plano só nos seus dias."""
    tab = {n: ([], {}) for n in ("agency.txt", "stops.txt", "routes.txt")}
    soltas = {n: ([], []) for n in ("trips.txt", "stop_times.txt", "shapes.txt", "frequencies.txt", "calendar_dates.txt")}

    def cab(c, r):
        for k in r:
            if k not in c:
                c.append(k)
    chave = {"agency.txt": "agency_id", "stops.txt": "stop_id", "routes.txt": "route_id"}
    for i, (corpo, de, ate) in enumerate(partes):
        pre = f"p{i + 1}." if len(partes) > 1 else ""
        with zipfile.ZipFile(io.BytesIO(corpo)) as z:
            serv = servicos_por_dia(z, de, ate)
            viagens = [t for t in _linhas(z, "trips.txt") if t["service_id"] in serv]
            ids, rotas, formas = {t["trip_id"] for t in viagens}, {t["route_id"] for t in viagens}, {t.get("shape_id") for t in viagens}
            horas = [h for h in _linhas(z, "stop_times.txt") if h["trip_id"] in ids]
            usadas = {h["stop_id"] for h in horas}
            for n in chave:
                for r in _linhas(z, n):
                    if (n == "routes.txt" and r["route_id"] not in rotas) or (n == "stops.txt" and r["stop_id"] not in usadas and r.get("location_type") != "1"):
                        continue
                    cab(tab[n][0], r)
                    tab[n][1][r.get(chave[n]) or ""] = r
            for n, linhas in (("trips.txt", viagens), ("stop_times.txt", horas),
                              ("shapes.txt", [s for s in _linhas(z, "shapes.txt") if s["shape_id"] in formas]),
                              ("frequencies.txt", [f for f in _linhas(z, "frequencies.txt") if f["trip_id"] in ids]),
                              ("calendar_dates.txt", [{"service_id": s, "date": d.strftime("%Y%m%d"), "exception_type": "1"} for s, ds in serv.items() for d in sorted(ds)])):
                for r in linhas:
                    for c in ("trip_id", "service_id", "shape_id", "block_id"):
                        if r.get(c):
                            r[c] = pre + r[c]
                    cab(soltas[n][0], r)
                soltas[n][1].extend(linhas)
    saida = io.BytesIO()
    with zipfile.ZipFile(saida, "w", zipfile.ZIP_DEFLATED) as z:
        for n, (campos, linhas) in [(n, (c, list(m.values()))) for n, (c, m) in tab.items()] + list(soltas.items()):
            if not linhas:
                continue
            t = io.StringIO()
            w = csv.DictWriter(t, campos, extrasaction="ignore", lineterminator="\n")
            w.writeheader()
            w.writerows(linhas)
            z.writestr(n, t.getvalue())
    return saida.getvalue()


def renomear_linhas(corpo, prefixo, cor):
    """route_id = prefixo + número da linha; linhas com o mesmo número ficam numa só. Sem cor no ficheiro, a da rede."""
    saida = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(corpo)) as z, zipfile.ZipFile(saida, "w", zipfile.ZIP_DEFLATED) as o:
        novo = {r["route_id"]: prefixo + r["route_short_name"].strip().replace(" ", "_") for r in _linhas(z, "routes.txt")}
        for n in z.namelist():
            if n not in ("routes.txt", "trips.txt"):
                o.writestr(n, z.read(n))
                continue
            linhas, vistas = [], set()
            for r in _linhas(z, n):
                r["route_id"] = novo[r["route_id"]]
                if n == "routes.txt":
                    if r["route_id"] in vistas:
                        continue
                    vistas.add(r["route_id"])
                    if (r.get("route_color") or "").upper() in ("", "FFFFFF", "000000"):
                        r["route_color"], r["route_text_color"] = cor, "FFFFFF"
                linhas.append(r)
            t = io.StringIO()
            w = csv.DictWriter(t, list(linhas[0]), extrasaction="ignore", lineterminator="\n")
            w.writeheader()
            w.writerows(linhas)
            o.writestr(n, t.getvalue())
    return saida.getvalue()


def descarregar_e_converter(rede, log=print, hoje=None, dias=17):
    hoje = hoje or dt.date.today()
    codigo, nome, minimo = REDES[rede]
    lista = planos()
    for c, n in por_juntar(lista, hoje):
        log(f"  AVISO hub: operador por juntar: {n} ({c})")
    escolhidos = escolher(lista, codigo, nome, hoje - dt.timedelta(days=1), hoje + dt.timedelta(days=dias))
    if not escolhidos:
        raise RuntimeError(f"{nome}: nenhum plano a valer no hub")
    partes = []
    for p, de, ate in escolhidos:
        corpo = _get(p.get("operation_gtfs_normalized_url") or p["operation_gtfs_original_url"], timeout=300)
        partes.append((corpo, de, ate))
        log(f"  {rede}: plano {p['_id']} de {data(p['active_from'])} a {data(p['active_until'])}, usado de {de} a {ate}")
    corpo = juntar(partes)
    if rede in ID_DA_LINHA:
        corpo = renomear_linhas(corpo, *ID_DA_LINHA[rede])
    with zipfile.ZipFile(io.BytesIO(corpo)) as z:
        n = len(_linhas(z, "trips.txt"))
        log(f"  {rede}: {len(_linhas(z, 'routes.txt'))} linhas, {len(_linhas(z, 'stops.txt'))} paragens, {n} viagens")
    if n < minimo:
        raise RuntimeError(f"{nome}: só {n} viagens (esperava pelo menos {minimo})")
    return corpo


if __name__ == "__main__":
    if sys.argv[1] == "lista":
        print(json.dumps(por_juntar(planos(), dt.date.today()), ensure_ascii=False))
    else:
        h = dt.date.fromisoformat(sys.argv[3]) if len(sys.argv) > 3 else None
        with open(sys.argv[2], "wb") as f:
            f.write(descarregar_e_converter(sys.argv[1], hoje=h))
