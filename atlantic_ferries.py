"""Atlantic Ferries (travessia do Sado, Setúbal <-> Tróia): horários em PDF -> GTFS.

O operador não publica GTFS. O site oficial (https://www.atlanticferries.pt/) tem, na página inicial, um PDF por
época e serviço (ficheiros «Catamaran_EpocaAlta_2026.pdf», «Ferries_EpocaBaixa_2026.pdf», ...) e, ao lado de cada
link, as datas da época em texto («1 JANEIRO – 3 JULHO 7 SETEMBRO – 31 DEZEMBRO»).

Formato dos PDFs (2026): o cabeçalho é desenho (não tem texto), as horas são texto. A página divide-se em duas
metades, «Partidas de Setúbal» à esquerda e «Partidas de Tróia» à direita. Cada metade tem uma coluna (todos os dias)
ou duas (dias úteis | fins de semana e feriados nos catamarãs; segunda a quinta | sexta, fins de semana e feriados
nos ferries). Cada linha da tabela é uma hora e os minutos à frente: «10 00 30» = 10:00 e 10:30. Horas depois da
meia-noite no fim da coluna (catamarã de 24 horas) contam como serviço da noite anterior (24:00, 25:00, ...).

Terminais (site: «Os terminais dos Ferries localizam-se na Avenida Jaime Rebelo (Doca do Comércio), em Setúbal e no
Cais Sul em Troia ... Os terminais dos Catamarans localizam-se na Rua Teotónio Banha em Setúbal e junto à Marina de
Troia»); coordenadas dos pontos de embarque do OpenStreetMap (operator=Atlantic Ferries), lidas a 16/12/2026.
Tempos de viagem do site: catamarã 15 min, ferry 25 min.

Só usa a biblioteca padrão e o `pdftotext` (poppler-utils), como pdf_vdl.py e pdf_rodonorte.py.
"""
import datetime as dt
import html as html_mod
import io
import re
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile

PAGINA = "https://www.atlanticferries.pt/"
UA = "Mozilla/5.0 (compatible; PAROU/1.0; +https://parou.pt)"
TZ = "Europe/Lisbon"
AGENCIA = {"agency_id": "atlantic_ferries", "agency_name": "Atlantic Ferries", "agency_url": PAGINA,
           "agency_timezone": TZ, "agency_lang": "pt", "agency_phone": "+351 265 235 101"}

# (stop_id, nome, lat, lon) — pontos de embarque do OSM com operator=Atlantic Ferries
PARAGENS = {
    "set_cat": ("Setúbal (Cais 3) – Catamarã", 38.520357, -8.889280),
    "tro_cat": ("Tróia (Ponta do Adoxe) – Catamarã", 38.494816, -8.900965),
    "set_fer": ("Setúbal (Doca do Comércio) – Ferry", 38.521419, -8.885183),
    "tro_fer": ("Tróia (Cais Sul) – Ferry", 38.467326, -8.863070),
}
SERVICOS = {
    # serviço: (route_id, nome curto, nome longo, cor, paragem Setúbal, paragem Tróia, minutos de viagem,
    #           dias da 1.ª coluna quando a metade tem duas colunas (0 = segunda), a 2.ª coluna fica com o resto)
    "Catamaran": ("CAT", "Catamarã", "Setúbal – Tróia (catamarã, só passageiros)", "1B9E3E", "set_cat", "tro_cat",
                  15, {0, 1, 2, 3, 4}),
    "Ferries": ("FER", "Ferry", "Setúbal – Tróia (ferry, passageiros e viaturas)", "0B6E2F", "set_fer", "tro_fer",
                25, {0, 1, 2, 3}),
}
MESES = {"JAN": 1, "FEV": 2, "MAR": 3, "ABR": 4, "MAI": 5, "JUN": 6, "JUL": 7, "AGO": 8, "SET": 9, "OUT": 10,
         "NOV": 11, "DEZ": 12}


def _get(url, timeout=60, tentativas=3):
    erro = None
    for n in range(tentativas):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as err:  # noqa: BLE001
            erro = err
            time.sleep(2 * (n + 1))
    raise RuntimeError(f"{url}: {erro}")


def _pascoa(ano):
    a, b, c = ano % 19, ano // 100, ano % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    mes = (h + l - 7 * m + 114) // 31
    return dt.date(ano, mes, (h + l - 7 * m + 114) % 31 + 1)


def feriado(day):
    """Feriados nacionais (iguais aos de construir_dados.feriado_nacional)."""
    if (day.month, day.day) in {(1, 1), (4, 25), (5, 1), (6, 10), (8, 15), (10, 5), (11, 1), (12, 1), (12, 8), (12, 25)}:
        return True
    p = _pascoa(day.year)
    return day in (p - dt.timedelta(days=2), p, p + dt.timedelta(days=60))


# ---------------------------------------------------------------------------------------------
# Página: links dos PDFs e datas de cada época
# ---------------------------------------------------------------------------------------------
def _texto_pagina(html):
    s = re.sub(r"<script.*?</script>|<style.*?</style>", " ", html, flags=re.S | re.I)
    s = re.sub(r'<a [^>]*href="\s*([^"]+?\.pdf)\s*"[^>]*>', r" [[PDF \1]] ", s, flags=re.I)
    s = html_mod.unescape(re.sub(r"<[^>]+>", " ", s))
    return re.sub(r"\s+", " ", s)


def _intervalos(texto, ano):
    """«1 JANEIRO – 3 JULHO 7 SETEMBRO – 31 DEZEMBRO» -> [(date, date), ...]"""
    out = []
    for m in re.finditer(r"(\d{1,2})\s*([A-ZÇ]{3})[A-ZÇ]*\.?\s*[–—-]\s*(\d{1,2})\s*([A-ZÇ]{3})[A-ZÇ]*", texto.upper()):
        d1, m1, d2, m2 = int(m.group(1)), MESES.get(m.group(2)), int(m.group(3)), MESES.get(m.group(4))
        if m1 and m2:
            out.append((dt.date(ano, m1, d1), dt.date(ano, m2, d2)))
    return out


def epocas_da_pagina(html):
    """[{url, servico, ano, intervalos}] — um por PDF de horário com as datas escritas a seguir ao link."""
    texto = _texto_pagina(html)
    partes = re.split(r"\[\[PDF ([^\]]+)\]\]", texto)
    out, vistos = [], set()
    for i in range(1, len(partes), 2):
        url, depois = partes[i].strip(), partes[i + 1]
        m = re.search(r"/(Catamaran|Ferries)_[A-Za-z]+_(\d{4})\.pdf$", url)
        if not m or url in vistos:
            continue
        vistos.add(url)
        ano = int(m.group(2))
        # as datas vêm logo a seguir ao link, antes do próximo link ou de «TARIFÁRIO»
        trecho = re.split(r"TARIF|HOR[ÁA]RIO", depois, maxsplit=1)[0][:200]
        out.append({"url": url, "servico": m.group(1), "ano": ano, "intervalos": _intervalos(trecho, ano)})
    return out


# ---------------------------------------------------------------------------------------------
# PDF: horas por coluna
# ---------------------------------------------------------------------------------------------
def palavras_pdf(pdf_bytes):
    """(largura da página, [(x, y, texto)]) a partir do `pdftotext -bbox`."""
    with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
        f.write(pdf_bytes)
        f.flush()
        out = subprocess.run(["pdftotext", "-bbox", "-f", "1", "-l", "1", f.name, "-"], capture_output=True,
                             check=True, timeout=60).stdout.decode("utf-8", "replace")
    m = re.search(r'<page width="([\d.]+)"', out)
    largura = float(m.group(1)) if m else 540.0
    pal = [(float(a), float(b), html_mod.unescape(t)) for a, b, t in
           re.findall(r'<word xMin="([\d.]+)" yMin="([\d.]+)"[^>]*>([^<]*)</word>', out)]
    return largura, pal


def ler_pdf(largura, palavras):
    """{"setubal": [col, ...], "troia": [col, ...]}, cada coluna uma lista de segundos desde a meia-noite do dia de
    serviço (horas da madrugada no fim da coluna passam das 24:00). Uma ou duas colunas por metade."""
    # Desde 2027 o cabeçalho também é texto («13 SETEMBRO A 31 DEZEMBRO 2027»): a tabela começa por baixo de HORA | HOUR
    topo = max((y for _, y, t in palavras if t.upper() in ("HORA", "HOUR")), default=-1.0)
    quarto = largura / 4
    por_quarto = {q: [] for q in range(4)}
    # Cada HORA escrita é o começo de uma coluna; com uma só por metade, a hora e os minutos podem calhar em quartos diferentes da página
    horas = sorted({round(x) for x, _, t in palavras if t.upper() == "HORA"})
    if len(horas) in (2, 4):
        quais = [0, 2] if len(horas) == 2 else [0, 1, 2, 3]
        coluna = lambda x: quais[max([i for i, h in enumerate(horas) if x >= h - 15], default=0)]
    else:
        coluna = lambda x: min(3, int(x // quarto))
    for x, y, t in palavras:
        if y > topo and re.fullmatch(r"\d{2}", t):
            por_quarto[coluna(x)].append((x, y, int(t)))
    usados = [q for q in range(4) if por_quarto[q]]
    if not usados:
        raise ValueError("PDF sem horas")
    colunas = []
    for q in usados:
        ws = por_quarto[q]
        x_hora = min(x for x, _, _ in ws)
        linhas = {}
        for x, y, v in ws:
            linhas.setdefault(round(y), []).append((x, v))
        tempos, ultima = [], -1
        for y in sorted(linhas):
            toks = sorted(linhas[y])
            if abs(toks[0][0] - x_hora) > 3:
                raise ValueError(f"linha sem hora na coluna {q} (y={y})")
            hora = toks[0][1]
            if hora > 23 or any(m > 59 for _, m in toks[1:]):
                raise ValueError(f"hora impossível: {toks}")
            while ultima >= 0 and hora * 3600 < ultima - 6 * 3600:  # passou a meia-noite
                hora += 24
            for _, mnt in toks[1:]:
                seg = hora * 3600 + mnt * 60
                tempos.append(seg)
                ultima = max(ultima, seg)
            if len(toks) == 1:
                ultima = max(ultima, hora * 3600)
        colunas.append(sorted(tempos))
    esquerda = [c for q, c in zip(usados, colunas) if q < 2]
    direita = [c for q, c in zip(usados, colunas) if q >= 2]
    if len(esquerda) != len(direita) or len(esquerda) not in (1, 2):
        raise ValueError(f"colunas inesperadas: {len(esquerda)} | {len(direita)}")
    return {"setubal": esquerda, "troia": direita}


def dias_da_coluna(servico, n_colunas, indice, day):
    """A coluna `indice` (de `n_colunas` na metade) circula neste dia?"""
    if n_colunas == 1:
        return True
    primeira = (day.weekday() in SERVICOS[servico][7]) and not feriado(day)
    return primeira if indice == 0 else not primeira


# ---------------------------------------------------------------------------------------------
# GTFS
# ---------------------------------------------------------------------------------------------
def _hhmmss(seg):
    return f"{seg // 3600:02d}:{seg // 60 % 60:02d}:{seg % 60:02d}"


def dias_pedidos(epocas, hoje, dias):
    """Os dias da janela e, se a época acaba antes do fim dela (31/12), a última semana publicada: o construtor prolonga o
    horário pelo último dia igual da semana e precisa de ter visto um sábado e um domingo. A 29/12/2026 só via dias úteis e
    os fins de semana de janeiro ficavam sem barcos."""
    datas = {hoje + dt.timedelta(days=n) for n in range(-1, dias)}
    ultimo = max((b for e in epocas for _, b in e["intervalos"] if b < max(datas)), default=None)
    if ultimo and not any(a <= max(datas) <= b for e in epocas for a, b in e["intervalos"]):
        datas |= {ultimo - dt.timedelta(days=n) for n in range(9)}
    return sorted(datas)


def construir_gtfs(epocas, hoje, dias):
    """epocas: [{servico, intervalos, tabela (ler_pdf)}] -> bytes do zip GTFS (e um relatório)."""
    datas = dias_pedidos(epocas, hoje, dias)
    trips, times, cal_dates, usados_rotas = [], [], [], set()
    rel = {"viagens": 0, "dias_sem_horario": {}}
    for e in epocas:
        rid, _, _, _, p_set, p_tro, mins, _ = SERVICOS[e["servico"]]
        nome_ep = e["url"].rsplit("/", 1)[-1].rsplit(".", 1)[0]
        for sentido, origem, destino in (("setubal", p_set, p_tro), ("troia", p_tro, p_set)):
            cols = e["tabela"][sentido]
            for ci, col in enumerate(cols):
                sid = f"{nome_ep}_{sentido}_{ci}"
                dias_on = [d for d in datas if any(a <= d <= b for a, b in e["intervalos"])
                           and dias_da_coluna(e["servico"], len(cols), ci, d)]
                if not dias_on:
                    continue
                for d in dias_on:
                    cal_dates.append({"service_id": sid, "date": d.strftime("%Y%m%d"), "exception_type": 1})
                for k, seg in enumerate(col):
                    tid = f"{sid}_{k:03d}"
                    trips.append({"route_id": rid, "service_id": sid, "trip_id": tid,
                                  "trip_headsign": PARAGENS[destino][0].split(" (")[0],
                                  "direction_id": 0 if sentido == "setubal" else 1})
                    times.append({"trip_id": tid, "arrival_time": _hhmmss(seg), "departure_time": _hhmmss(seg),
                                  "stop_id": origem, "stop_sequence": 1})
                    fim = seg + mins * 60
                    times.append({"trip_id": tid, "arrival_time": _hhmmss(fim), "departure_time": _hhmmss(fim),
                                  "stop_id": destino, "stop_sequence": 2})
                    usados_rotas.add(e["servico"])
                    rel["viagens"] += 1
    cobertos = {r["date"] for r in cal_dates}
    rel["dias_sem_horario"] = [d.isoformat() for d in datas if d >= hoje and d.strftime("%Y%m%d") not in cobertos]
    if not trips:
        raise ValueError("nenhuma viagem nas datas pedidas")

    import csv

    def _csv(campos, linhas):
        buf = io.StringIO()
        w = csv.DictWriter(buf, fieldnames=campos, lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        w.writerows(linhas)
        return buf.getvalue()

    routes = [{"route_id": v[0], "agency_id": AGENCIA["agency_id"], "route_short_name": v[1], "route_long_name": v[2],
               "route_type": 4, "route_color": v[3], "route_text_color": "FFFFFF"}
              for k, v in SERVICOS.items() if k in usados_rotas]
    stops = [{"stop_id": k, "stop_name": v[0], "stop_lat": f"{v[1]:.6f}", "stop_lon": f"{v[2]:.6f}"}
             for k, v in PARAGENS.items()]
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("agency.txt", _csv(list(AGENCIA), [AGENCIA]))
        z.writestr("stops.txt", _csv(["stop_id", "stop_name", "stop_lat", "stop_lon"], stops))
        z.writestr("routes.txt", _csv(["route_id", "agency_id", "route_short_name", "route_long_name", "route_type",
                                       "route_color", "route_text_color"], routes))
        z.writestr("trips.txt", _csv(["route_id", "service_id", "trip_id", "trip_headsign", "direction_id"], trips))
        z.writestr("stop_times.txt", _csv(["trip_id", "arrival_time", "departure_time", "stop_id", "stop_sequence"],
                                          times))
        z.writestr("calendar_dates.txt", _csv(["service_id", "date", "exception_type"], cal_dates))
    return buf.getvalue(), rel


def descarregar_e_converter(log=print, hoje=None, dias=17):
    """Página -> PDFs -> GTFS (bytes do zip)."""
    hoje = hoje or dt.date.today()
    html = _get(PAGINA).decode("utf-8", "replace")
    epocas = epocas_da_pagina(html)
    if not epocas:
        raise RuntimeError("Atlantic Ferries: a página não tem os PDFs dos horários")
    lidas = []
    for e in epocas:
        if not e["intervalos"]:
            log(f"Atlantic Ferries: {e['url']} sem datas na página — fica de fora")
            continue
        largura, pal = palavras_pdf(_get(e["url"]))
        e["tabela"] = ler_pdf(largura, pal)
        lidas.append(e)
    corpo, rel = construir_gtfs(lidas, hoje, dias)
    log(f"Atlantic Ferries: {len(lidas)} PDFs, {rel['viagens']} viagens"
        + (f", {len(rel['dias_sem_horario'])} dias sem horário publicado" if rel["dias_sem_horario"] else ""))
    return corpo


if __name__ == "__main__":
    z = descarregar_e_converter()
    open(sys.argv[1] if len(sys.argv) > 1 else "atlantic_ferries.zip", "wb").write(z)
