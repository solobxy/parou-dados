"""Metro do Porto: horários especiais de alguns dias (greves, obras), que o operador publica só em PDF na página «Mapas e horários».

A 30/12/2026 a página tinha «Horários (Sábado 02.01.2027)» e «Horários (04.01 a 08.01.2027)», por causa da greve dos maquinistas: a
linha E, do aeroporto, passava de 67 para 37 viagens em cada sentido. O GTFS não muda, e a app ia mostrar metros que não circulam.

Cada build procura estes ficheiros, lê as tabelas (uma linha por viagem, uma coluna por estação) e troca as viagens dessas linhas
nesses dias. Só se aceita um PDF que se leia por inteiro: todas as filas com o número certo de colunas, horas que só avançam, e os
dois sentidos de cada linha. Se alguma coisa não bater, ficam as viagens do GTFS e o registo diz porquê. As linhas que o PDF não traz
(a D, em janeiro de 2027) ficam como estão."""
import datetime
import html
import os
import re
import subprocess
import tempfile
import unicodedata

FEED = "metro_porto"
PAGINA = "https://www.metrodoporto.pt/pages/337"
SITIO = "https://www.metrodoporto.pt"
CELULA = re.compile(r"(?<![\d:])(\d{1,2}):(\d{2})(?![\d:])|(?<!\S)[-–—|](?!\S)")


def _limpo(t):
    t = "".join(c for c in unicodedata.normalize("NFD", str(t or "").lower()) if unicodedata.category(c) != "Mn")
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", t).split())


def dias_do_titulo(titulo):
    """«Horários (04.01 a 08.01.2027)» → 5 dias; «Horários (Sábado 02.01.2027)» → 1. Outros títulos → []."""
    m = re.search(r"(\d{1,2})[./](\d{1,2})(?:[./](\d{4}))?\s*(?:a|-|–|e)\s*(\d{1,2})[./](\d{1,2})[./](\d{4})", titulo)
    try:
        if m:
            d1, m1, a1, d2, m2, a2 = m.groups()
            fim = datetime.date(int(a2), int(m2), int(d2))
            ini = datetime.date(int(a1 or a2), int(m1), int(d1))
            if ini > fim and not a1:
                ini = ini.replace(year=ini.year - 1)
            n = (fim - ini).days
            return [ini + datetime.timedelta(days=i) for i in range(n + 1)] if 0 <= n <= 31 else []
        m = re.search(r"(\d{1,2})[./](\d{1,2})[./](\d{4})", titulo)
        return [datetime.date(int(m.group(3)), int(m.group(2)), int(m.group(1)))] if m else []
    except ValueError:
        return []


def ficheiros_na_pagina(pagina):
    """[(título, url do PDF, [dias])] dos horários com datas no título."""
    out = []
    for m in re.finditer(r'<a\b[^>]*href="([^"]+\.pdf[^"]*)"[^>]*>(.*?)</a>', pagina, re.S | re.I):
        titulo = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", m.group(2))).split())
        if not re.search(r"hor[áa]rio", titulo, re.I) or re.search(r"partir de|alternativ|frequ", titulo, re.I):
            continue
        dias = dias_do_titulo(titulo)
        if dias:
            url = m.group(1) if m.group(1).startswith("http") else SITIO + m.group(1)
            out.append((titulo, url, dias))
    return out


def paginas_do_pdf(corpo):
    with tempfile.TemporaryDirectory() as pasta:
        f = os.path.join(pasta, "h.pdf")
        with open(f, "wb") as fh:
            fh.write(corpo)
        t = subprocess.run(["pdftotext", "-layout", f, "-"], capture_output=True, timeout=120, check=True).stdout.decode("utf-8", "replace")
    return t.split("\f")


def ler_pagina(texto):
    """{"linha", "destino", "filas": [[segundos ou None, …]], "colunas"} de uma página de horário, ou None (capa)."""
    filas = []
    for linha in texto.split("\n"):
        cel = [(int(m.group(1)) * 3600 + int(m.group(2)) * 60) if m.group(1) else None for m in CELULA.finditer(linha)]
        if sum(c is not None for c in cel) >= 4:
            filas.append(cel)
    if len(filas) < 5:
        return None
    return {"filas": filas, "colunas": max(len(f) for f in filas), "texto": _limpo(CELULA.sub(" ", texto))}


def depois_da_meia_noite(fila):
    """As horas depois da meia-noite vêm como 00:54: passam a 24:54 (o dia do metro começa às 5h e tal e acaba perto da 1h). None se as
    horas andarem para trás."""
    primeira = next((h for h in fila if h is not None), None)
    out, ant, soma = [], None, 86400 if primeira is not None and primeira < 4 * 3600 else 0
    for h in fila:
        if h is None:
            out.append(None)
            continue
        if ant is not None and h + soma < ant - 12 * 3600:
            soma += 86400
        if ant is not None and h + soma < ant:
            return None
        ant = h + soma
        out.append(ant)
    return out


def padroes(conn):
    """{(linha, sentido): {"destino", "paragens"}} com a sequência mais comprida de cada linha no GTFS."""
    p = {}
    for rota, sentido, tid, n in conn.execute(
            "SELECT t.route_id, COALESCE(t.direction_id, 0), t.trip_id, COUNT(*) FROM trips t JOIN stop_times st ON st.trip_id = t.trip_id"
            " WHERE t.feed_id = ? GROUP BY t.trip_id", (FEED,)):
        k = (rota.split(":")[1], sentido)
        if k not in p or n > p[k]["n"]:
            p[k] = {"n": n, "trip": tid, "rota": rota}
    for v in p.values():
        v["paragens"] = [r[0] for r in conn.execute("SELECT stop_id FROM stop_times WHERE trip_id = ? ORDER BY stop_sequence", (v["trip"],))]
        v["nomes"] = [_limpo(r[0]) for r in conn.execute("SELECT s.stop_name FROM stop_times st JOIN stops s ON s.stop_id = st.stop_id"
                                                          " WHERE st.trip_id = ? ORDER BY st.stop_sequence", (v["trip"],))]
    return p


def ler_pdf(conn, corpo):
    """{(linha, sentido): [[segundos por paragem do padrão]]}. Levanta ValueError com o motivo se alguma página não se ler por inteiro."""
    pads = padroes(conn)
    paginas = {}
    for i, texto in enumerate(paginas_do_pdf(corpo), 1):
        pag = ler_pagina(texto)
        if not pag:
            continue
        linhas = {k[0] for k, v in pads.items() if v["n"] == pag["colunas"] and all(n in pag["texto"] for n in v["nomes"])}
        if len(linhas) != 1:
            raise ValueError(f"página {i}: não sei que linha é ({pag['colunas']} colunas, {sorted(linhas)})")
        linha = linhas.pop()
        viagens = []
        for f in pag["filas"]:
            if len(f) != pag["colunas"]:
                raise ValueError(f"página {i} ({linha}): uma fila com {len(f)} colunas em vez de {pag['colunas']}")
            h = depois_da_meia_noite(f)
            if h is None or sum(x is not None for x in h) < 4:
                raise ValueError(f"página {i} ({linha}): horas que andam para trás")
            viagens.append(h)
        paginas.setdefault(linha, []).append(viagens)
    if not paginas:
        raise ValueError("sem tabelas de horário")
    tabelas = {}
    for linha, dois in paginas.items():
        if len(dois) != 2:
            raise ValueError(f"linha {linha}: {len(dois)} páginas em vez de uma por sentido")
        # o sentido de cada página: os tempos de estação a estação são os do GTFS nesse sentido (as duas páginas ao mesmo tempo)
        erros = {o: sum(_distancia(conn, pads[(linha, s)], dois[i]) for i, s in enumerate(o)) / 2 for o in ((0, 1), (1, 0))}
        ordem = min(erros, key=erros.get)
        if erros[ordem] > 45 or erros[ordem] > 0.85 * max(erros.values()):
            raise ValueError(f"linha {linha}: não sei o sentido das páginas ({erros})")
        for i, sentido in enumerate(ordem):
            tabelas[(linha, sentido)] = dois[i]
    return tabelas


def _distancia(conn, pad, filas):
    """Diferença média (s) entre os tempos de estação a estação do PDF e os do GTFS nesse sentido."""
    ref = [r[0] for r in conn.execute("SELECT departure_secs FROM stop_times WHERE trip_id = ? ORDER BY stop_sequence", (pad["trip"],))]
    difs = []
    for f in filas:
        if len(f) != len(ref):
            continue
        for i in range(1, len(f)):
            if f[i] is not None and f[i - 1] is not None:
                difs.append(abs((f[i] - f[i - 1]) - (ref[i] - ref[i - 1])))
    return sum(difs) / len(difs) if len(difs) >= 20 else 999.0  # poucos tempos para comparar: não se sabe


def servicos_no_dia(conn, dia):
    ymd = dia.strftime("%Y%m%d")
    col = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")[dia.weekday()]
    ativos = {r[0] for r in conn.execute(f"SELECT service_id FROM calendar WHERE feed_id = ? AND start_date <= ? AND end_date >= ? AND {col} = 1", (FEED, ymd, ymd))}
    for s, t in conn.execute("SELECT service_id, exception_type FROM calendar_dates WHERE feed_id = ? AND date = ?", (FEED, ymd)):
        (ativos.add if t == 1 else ativos.discard)(s)
    return ativos


def aplicar_tabelas(conn, tabelas, dias, nome):
    """Troca as viagens das linhas da tabela nestes dias. Devolve {linha: (antes, depois)} por dia (os dois sentidos juntos)."""
    pads = padroes(conn)
    servico = f"especial-{nome}"
    linhas = {k[0] for k in tabelas}
    expresso = pads.get(("Bexp", 0))
    resumo = {}
    for (linha, sentido), viagens in tabelas.items():
        pad = pads[(linha, sentido)]
        for n, horas in enumerate(viagens):
            ps = [(pad["paragens"][i], h) for i, h in enumerate(horas) if h is not None]
            saltou = any(horas[i] is None for i in range(horas.index(ps[0][1]), len(horas) - horas[::-1].index(ps[-1][1])))
            rota = expresso["rota"] if linha == "B" and saltou and expresso else pad["rota"]
            fim = conn.execute("SELECT stop_name FROM stops WHERE stop_id = ?", (ps[-1][0],)).fetchone()[0]
            tid = f"{FEED}:esp{nome}-{linha}{sentido}-{n}"
            conn.execute("INSERT OR REPLACE INTO trips (trip_id, feed_id, route_id, service_id, trip_headsign, direction_id, shape_id) VALUES (?,?,?,?,?,?,NULL)",
                         (tid, FEED, rota, f"{servico}-{linha}", fim, sentido))
            conn.execute("DELETE FROM stop_times WHERE trip_id = ?", (tid,))
            conn.executemany("INSERT INTO stop_times (feed_id, trip_id, stop_id, arrival_secs, departure_secs, stop_sequence, pickup_type, drop_off_type)"
                             " VALUES (?,?,?,?,?,?,0,0)", [(FEED, tid, s, h, h, i) for i, (s, h) in enumerate(ps, 1)])
    for dia in dias:
        ymd = dia.strftime("%Y%m%d")
        ativos = servicos_no_dia(conn, dia)
        for linha in sorted(linhas):
            rotas = {pads[(linha, 0)]["rota"]} | ({expresso["rota"]} if linha == "B" and expresso else set())
            usados = {r[0] for r in conn.execute(f"SELECT DISTINCT service_id FROM trips WHERE feed_id = ? AND route_id IN ({','.join('?' * len(rotas))})", (FEED, *rotas))} & ativos
            usados.discard(f"{servico}-{linha}")
            outros = {r[0] for r in conn.execute(f"SELECT DISTINCT service_id FROM trips WHERE feed_id = ? AND route_id NOT IN ({','.join('?' * len(rotas))})", (FEED, *rotas))}
            if usados & outros:
                raise ValueError(f"o serviço {sorted(usados & outros)} é de mais do que uma linha")
            antes = sum(conn.execute("SELECT COUNT(*) FROM trips WHERE feed_id = ? AND service_id = ?", (FEED, s)).fetchone()[0] for s in usados)
            for s in usados:
                conn.execute("DELETE FROM calendar_dates WHERE feed_id = ? AND service_id = ? AND date = ?", (FEED, s, ymd))
                conn.execute("INSERT INTO calendar_dates (feed_id, service_id, date, exception_type) VALUES (?,?,?,2)", (FEED, s, ymd))
            conn.execute("DELETE FROM calendar_dates WHERE feed_id = ? AND service_id = ? AND date = ?", (FEED, f"{servico}-{linha}", ymd))
            conn.execute("INSERT INTO calendar_dates (feed_id, service_id, date, exception_type) VALUES (?,?,?,1)", (FEED, f"{servico}-{linha}", ymd))
            resumo.setdefault(ymd, {})[linha] = (antes, len(tabelas[(linha, 0)]) + len(tabelas[(linha, 1)]))
    return resumo


def aplicar(conn, hoje, descarregar, log=print, dias_a_frente=20):
    """Procura os horários especiais na página do operador e aplica os dos próximos dias. Nunca levanta exceções."""
    try:
        pagina = descarregar(PAGINA).decode("utf-8", "replace")
    except Exception as e:  # noqa: BLE001
        log(f"AVISO: Metro do Porto sem horários especiais (a página não abriu: {str(e)[:100]})")
        return {}
    tudo = {}
    for titulo, url, dias in ficheiros_na_pagina(pagina):
        dias = [d for d in dias if -1 <= (d - hoje).days <= dias_a_frente]
        if not dias:
            continue
        nome = dias[0].strftime("%Y%m%d")
        if conn.execute("SELECT 1 FROM trips WHERE feed_id = ? AND service_id LIKE ? LIMIT 1", (FEED, f"especial-{nome}-%")).fetchone():
            log(f"Metro do Porto: «{titulo}» já estava aplicado (base de reserva)")
            continue
        conn.execute("SAVEPOINT especial")
        try:
            tabelas = ler_pdf(conn, descarregar(url))
            r = aplicar_tabelas(conn, tabelas, dias, nome)
            for ymd, linhas in r.items():
                for l, (antes, depois) in linhas.items():
                    if not antes or depois < 0.25 * antes or depois > 1.5 * antes:
                        raise ValueError(f"linha {l} com {depois} viagens em vez de {antes} a {ymd}")
            conn.execute("RELEASE especial")
            tudo.update(r)
            log(f"Metro do Porto: «{titulo}» aplicado a {len(r)} dia(s): " + ", ".join(f"{l} {a}→{d}" for l, (a, d) in sorted(next(iter(r.values())).items())))
        except Exception as e:  # noqa: BLE001
            conn.execute("ROLLBACK TO especial")
            conn.execute("RELEASE especial")
            log(f"AVISO: Metro do Porto: «{titulo}» por aplicar ({str(e)[:160]}); fica o horário normal")
    conn.commit()
    return tudo
