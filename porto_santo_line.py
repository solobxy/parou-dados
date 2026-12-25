"""Porto Santo Line (navio Lobo Marinho, Funchal <-> Porto Santo): horário oficial dia a dia -> GTFS.

O operador não publica GTFS. O site de reservas oficial tem uma página por mês com a tabela das partidas de cada
dia (https://reservasc.portosantoline.pt/pt/horarios/ liga para «horarios-dezembro-2026/», «horarios-janeiro-2027/»,
...). Tabela: Data | Dia | FNC/PXO | PXO/FNC, com uma ou mais horas por célula («08:00/16:00»); «–», «n/a» ou célula
vazia = não há viagem nesse sentido. Mês sem página (paragem anual do navio para manutenção) = sem viagens.

Duração: «A viagem tem uma duração de cerca de 2h15» (FAQ do site). Cais: pontos de embarque do OpenStreetMap
(operator=Porto Santo Line), lidos a 16/12/2026. Só usa a biblioteca padrão.
"""
import csv
import datetime as dt
import html as html_mod
import io
import re
import sys
import time
import urllib.request
import zipfile

INDICE = "https://reservasc.portosantoline.pt/pt/horarios/"
UA = "Mozilla/5.0 (compatible; PAROU/1.0; +https://parou.pt)"
DURACAO = 2 * 3600 + 15 * 60
AGENCIA = {"agency_id": "porto_santo_line", "agency_name": "Porto Santo Line", "agency_url": "https://www.portosantoline.pt/",
           "agency_timezone": "Atlantic/Madeira", "agency_lang": "pt", "agency_phone": "+351 291 210 300"}
PARAGENS = {"FNC": ("Funchal (Porto Santo Line)", 32.641388, -16.916663),
            "PXO": ("Porto Santo (Porto de Abrigo)", 33.058950, -16.311419)}
MESES = {"janeiro": 1, "fevereiro": 2, "marco": 3, "março": 3, "abril": 4, "maio": 5, "junho": 6, "julho": 7,
         "agosto": 8, "setembro": 9, "outubro": 10, "novembro": 11, "dezembro": 12}


# Avisos do operador que a tabela do mês ainda não mostra. Última viagem antes da manutenção: a tabela diz 18:00, o aviso na
# página inicial (e o Diário de Notícias da Madeira, 11/12/2026) diz 12:00. Quem confiasse nas 18:00 perdia o último barco.
AVISOS = {dt.date(2027, 1, 3): {"PXO": [12 * 3600]}}


def _get(url, timeout=60, tentativas=3):
    erro = None
    for n in range(tentativas):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as err:  # noqa: BLE001
            erro = err
            time.sleep(2 * (n + 1))
    raise RuntimeError(f"{url}: {erro}")


def paginas_de_meses(html):
    """{(ano, mês): url} das páginas mensais ligadas a partir do índice."""
    out = {}
    for url, mes, ano in re.findall(r'href="(https://reservasc\.portosantoline\.pt/pt/horarios-([a-zç]+)-(\d{4})/?)"', html):
        if mes in MESES:
            out[(int(ano), MESES[mes])] = url
    return out


def _celula(s):
    return re.sub(r"\s+", " ", html_mod.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def ler_mes(html):
    """{date: {"FNC": [seg, ...], "PXO": [seg, ...]}} — só os dias que a tabela tem (lista vazia = sem viagem)."""
    out = {}
    for linha in re.findall(r"<tr[^>]*>(.*?)</tr>", html, flags=re.S | re.I):
        cel = [_celula(c) for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", linha, flags=re.S | re.I)]
        if len(cel) < 4:
            continue
        m = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{2}|\d{4})", cel[0])
        if not m:
            continue
        ano = int(m.group(3)) + (2000 if len(m.group(3)) == 2 else 0)
        dia = dt.date(ano, int(m.group(2)), int(m.group(1)))
        horas = {}
        for chave, txt in (("FNC", cel[2]), ("PXO", cel[3])):
            hs = []
            for h, mi in re.findall(r"\b(\d{1,2})[:h](\d{2})\b", txt):
                h, mi = int(h), int(mi)
                if h > 23 or mi > 59:
                    raise ValueError(f"hora impossível em {dia}: {txt}")
                hs.append(h * 3600 + mi * 60)
            horas[chave] = sorted(hs)
        out[dia] = horas
    return out


def _hhmmss(seg):
    return f"{seg // 3600:02d}:{seg // 60 % 60:02d}:{seg % 60:02d}"


def _csv(campos, linhas):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=campos, lineterminator="\n", extrasaction="ignore")
    w.writeheader()
    w.writerows(linhas)
    return buf.getvalue()


def construir_gtfs(dias_horas, hoje, dias):
    """dias_horas: {date: {"FNC": [...], "PXO": [...]}} -> (bytes do zip, relatório)."""
    datas = [hoje + dt.timedelta(days=n) for n in range(-1, dias)]
    padroes, cal_dates, rel = {}, [], {"viagens_por_dia": 0, "dias_sem_tabela": []}
    for d in datas:
        if d not in dias_horas:
            rel["dias_sem_tabela"].append(d.isoformat())
            continue
        h = dias_horas[d]
        if not h["FNC"] and not h["PXO"]:
            continue
        chave = (tuple(h["FNC"]), tuple(h["PXO"]))
        sid = padroes.setdefault(chave, f"psl_{len(padroes) + 1:02d}")
        cal_dates.append({"service_id": sid, "date": d.strftime("%Y%m%d"), "exception_type": 1})
    trips, times = [], []
    for (fnc, pxo), sid in padroes.items():
        for origem, destino, lista, sentido in (("FNC", "PXO", fnc, 0), ("PXO", "FNC", pxo, 1)):
            for seg in lista:
                tid = f"{sid}_{origem}_{seg // 60:04d}"
                trips.append({"route_id": "PSL", "service_id": sid, "trip_id": tid,
                              "trip_headsign": PARAGENS[destino][0].split(" (")[0], "direction_id": sentido})
                times.append({"trip_id": tid, "arrival_time": _hhmmss(seg), "departure_time": _hhmmss(seg),
                              "stop_id": origem, "stop_sequence": 1})
                times.append({"trip_id": tid, "arrival_time": _hhmmss(seg + DURACAO),
                              "departure_time": _hhmmss(seg + DURACAO), "stop_id": destino, "stop_sequence": 2})
    rel["viagens_por_dia"] = len(trips)
    if not trips:
        raise ValueError("Porto Santo Line: nenhuma viagem nas datas pedidas")
    stops = [{"stop_id": k, "stop_name": v[0], "stop_lat": f"{v[1]:.6f}", "stop_lon": f"{v[2]:.6f}"}
             for k, v in PARAGENS.items()]
    route = {"route_id": "PSL", "agency_id": AGENCIA["agency_id"], "route_short_name": "Lobo Marinho",
             "route_long_name": "Funchal – Porto Santo", "route_type": 4, "route_color": "1A428A",
             "route_text_color": "FFFFFF"}
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("agency.txt", _csv(list(AGENCIA), [AGENCIA]))
        z.writestr("stops.txt", _csv(["stop_id", "stop_name", "stop_lat", "stop_lon"], stops))
        z.writestr("routes.txt", _csv(list(route), [route]))
        z.writestr("trips.txt", _csv(["route_id", "service_id", "trip_id", "trip_headsign", "direction_id"], trips))
        z.writestr("stop_times.txt", _csv(["trip_id", "arrival_time", "departure_time", "stop_id", "stop_sequence"],
                                          times))
        z.writestr("calendar_dates.txt", _csv(["service_id", "date", "exception_type"], cal_dates))
    return buf.getvalue(), rel


def descarregar_e_converter(log=print, hoje=None, dias=17):
    hoje = hoje or dt.date.today()
    paginas = paginas_de_meses(_get(INDICE))
    if not paginas:
        raise RuntimeError("Porto Santo Line: o índice não tem páginas mensais")
    fim = hoje + dt.timedelta(days=dias)
    precisos = set()
    d = hoje - dt.timedelta(days=1)
    while d <= fim:
        precisos.add((d.year, d.month))
        d += dt.timedelta(days=1)
    dias_horas, falhas = {}, []
    proximo = {(hoje.year, hoje.month), ((hoje + dt.timedelta(days=17)).year, (hoje + dt.timedelta(days=17)).month)}
    for chave in sorted(precisos):
        if chave in paginas:
            try:
                dias_horas.update(ler_mes(_get(paginas[chave])))
            except Exception as err:  # noqa: BLE001
                if chave in proximo:
                    raise
                falhas.append(f"{chave}: {err}")  # um mês distante que falhe não deixa a semana que vem sem barcos
    if falhas:
        log(f"Porto Santo Line: {len(falhas)} meses por ler ({falhas[0][:100]})")
    for dia, horas in AVISOS.items():
        if dia in dias_horas:
            dias_horas[dia] = {**dias_horas[dia], **horas}
    corpo, rel = construir_gtfs(dias_horas, hoje, dias)
    log(f"Porto Santo Line: {len(dias_horas)} dias lidos, {rel['viagens_por_dia']} viagens-tipo"
        + (f", {len(rel['dias_sem_tabela'])} dias sem tabela (sem viagens)" if rel["dias_sem_tabela"] else ""))
    return corpo


if __name__ == "__main__":
    open(sys.argv[1] if len(sys.argv) > 1 else "porto_santo_line.zip", "wb").write(descarregar_e_converter())
