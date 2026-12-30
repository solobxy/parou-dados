"""Metro do Porto: a linha F não acaba na Senhora da Hora, segue até Senhor de Matosinhos.

O horário oficial (PDF e GTFS) divide o mesmo metro em duas viagens: a F «Fânzeres – Senhora da Hora» e uma A «Estádio do Dragão –
Senhor de Matosinhos» que tem, minuto a minuto, a mesma hora em todas as estações comuns. Só há um metro na linha: o que sai de
Fânzeres diz «Senhor de Matosinhos» (visto em Venda Nova a 30/12/2026) e o contrário sai de Matosinhos para Fânzeres.

Aqui a F recebe as estações que faltam, com as horas da A que é o mesmo metro. As viagens A ficam na base (a página da linha A
mostra o horário oficial); a app deixa-as de fora das partidas e dos trajetos quando outra viagem as cobre por inteiro
(viagensGemeas.ts). Só se juntam viagens dos mesmos dias e sentido com todas as estações comuns à mesma hora (±60 s): se o
operador mudar o horário e deixarem de coincidir, nada é tocado."""

import datetime

FEED = "metro_porto"
CURTA, LONGA = "metro_porto:F", "metro_porto:A"
TOLERANCIA_S = 60
MINIMO_COMUNS = 8


def _limpo(texto):
    return " ".join(str(texto or "").lower().split())


def _viagens(conn, rota):
    viagens = {}
    for tid, servico, sentido, sid, cheg, part, seq, pick, drop in conn.execute(
            "SELECT t.trip_id, t.service_id, COALESCE(t.direction_id, 0), st.stop_id, st.arrival_secs, st.departure_secs,"
            " st.stop_sequence, st.pickup_type, st.drop_off_type FROM trips t JOIN stop_times st ON st.trip_id = t.trip_id"
            " WHERE t.feed_id = ? AND t.route_id = ? ORDER BY t.trip_id, st.stop_sequence", (FEED, rota)):
        v = viagens.setdefault(tid, {"id": tid, "servico": servico, "sentido": sentido, "p": []})
        v["p"].append([sid, cheg if cheg is not None else part, part if part is not None else cheg, pick or 0, drop or 0])
    return viagens


def _dias(conn):
    """{serviço: dias em que anda}. Cada linha tem os seus serviços (AU, FU…): emparelham-se pelos dias e não pelo nome."""
    dias = {}
    colunas = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
    for servico, ini, fim, *sem in conn.execute(
            f"SELECT service_id, start_date, end_date, {', '.join(colunas)} FROM calendar WHERE feed_id = ?", (FEED,)):
        d, ate = datetime.datetime.strptime(str(ini), "%Y%m%d").date(), datetime.datetime.strptime(str(fim), "%Y%m%d").date()
        s = dias.setdefault(servico, set())
        while d <= ate:
            if sem[d.weekday()]:
                s.add(d.strftime("%Y%m%d"))
            d += datetime.timedelta(days=1)
    for servico, dia, tipo in conn.execute("SELECT service_id, date, exception_type FROM calendar_dates WHERE feed_id = ?", (FEED,)):
        s = dias.setdefault(servico, set())
        (s.add if tipo == 1 else s.discard)(str(dia))
    return dias


def _coincidem(f, a):
    horas = {p[0]: p[2] for p in a["p"]}
    comuns = [(p[2], horas[p[0]]) for p in f["p"] if p[0] in horas]
    return len(comuns) >= MINIMO_COMUNS and all(x is not None and y is not None and abs(x - y) <= TOLERANCIA_S for x, y in comuns)


def juntar(conn, log=print):
    """Prolonga as viagens da F. Devolve {"f": total, "juntas": n, "ja_juntas": n, "a_sozinhas": n}."""
    curtas, longas = _viagens(conn, CURTA), _viagens(conn, LONGA)
    dias = _dias(conn)
    grupos = {}
    for f_servico in {f["servico"] for f in curtas.values()}:
        if not dias.get(f_servico):
            continue
        for a in longas.values():  # a A tem de andar em todos os dias em que esta F anda
            if dias[f_servico] <= dias.get(a["servico"], set()):
                grupos.setdefault((f_servico, a["sentido"]), []).append(a)
    nomes = dict(conn.execute("SELECT stop_id, stop_name FROM stops WHERE feed_id = ?", (FEED,)))
    usadas, juntas = set(), 0
    # base de reserva (cópia de ontem): a F já vem prolongada
    pontas_a = {p for a in longas.values() for p in (a["p"][0][0], a["p"][-1][0])}
    ja = {f["id"] for f in curtas.values() if any(nomes.get(p) != "Senhora da Hora" and p in pontas_a for p in (f["p"][0][0], f["p"][-1][0]))}
    destino_longe = None
    for f in sorted(curtas.values(), key=lambda v: (v["servico"], v["sentido"], v["p"][0][2] or 0)):
        if f["id"] in ja:
            continue
        par = next((a for a in grupos.get((f["servico"], f["sentido"]), []) if a["id"] not in usadas and _coincidem(f, a)), None)
        if not par:
            continue
        ids_a = [p[0] for p in par["p"]]
        primeira, ultima = f["p"][0][0], f["p"][-1][0]
        antes, depois = [], []
        if ultima in ids_a:  # Fânzeres → Senhora da Hora: junta o que vem a seguir na A
            depois = par["p"][ids_a.index(ultima) + 1:]
        if primeira in ids_a:  # Senhora da Hora → Fânzeres: junta o que vem antes na A
            antes = par["p"][:ids_a.index(primeira)]
        if not antes and not depois:
            continue
        novas = [list(p) for p in antes + f["p"] + depois]
        # nunca andar para trás no tempo (a junção pode ter 60 s de diferença)
        for i in range(1, len(novas)):
            novas[i][1] = max(novas[i][1], novas[i - 1][2])
            novas[i][2] = max(novas[i][2], novas[i][1])
        if depois:
            i = len(antes) + len(f["p"]) - 1  # a Senhora da Hora deixa de ser o fim: já se pode entrar
            novas[i][3] = 0
        if antes:
            novas[len(antes)][4] = 0  # e deixa de ser o princípio: já se pode sair
        conn.execute("DELETE FROM stop_times WHERE trip_id = ?", (f["id"],))
        conn.executemany("INSERT INTO stop_times (feed_id, trip_id, stop_id, arrival_secs, departure_secs, stop_sequence, pickup_type,"
                         " drop_off_type) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                         [(FEED, f["id"], p[0], p[1], p[2], n, p[3], p[4]) for n, p in enumerate(novas, 1)])
        if depois:
            destino_longe = nomes.get(novas[-1][0]) or "Senhor de Matosinhos"
            conn.execute("UPDATE trips SET trip_headsign = ?, shape_id = NULL WHERE trip_id = ?", (destino_longe, f["id"]))
        else:
            conn.execute("UPDATE trips SET shape_id = NULL WHERE trip_id = ?", (f["id"],))
        usadas.add(par["id"])
        juntas += 1
    if destino_longe:
        inicio = "Fânzeres"
        conn.execute("UPDATE routes SET route_long_name = ? WHERE route_id = ?", (f"{inicio} – {destino_longe}", CURTA))
    conn.commit()
    r = {"f": len(curtas), "juntas": juntas, "ja_juntas": len(ja), "a_sozinhas": len(longas) - len(usadas)}
    log(f"Metro do Porto: {juntas} de {len(curtas)} viagens da F seguem até Matosinhos (mais {r['a_sozinhas']} viagens só da A)")
    faltam = len(curtas) - juntas - len(ja)
    if faltam:
        log(f"AVISO: {faltam} viagens da F ficaram como o operador as publica (sem uma A à mesma hora)")
    return r


def desenhar(conn, codificar, descodificar, caminho_de):
    """Desenho das viagens F prolongadas enquanto o workflow «Estradas» não faz o delas: o da F publicada (Fânzeres – Senhora da
    Hora) seguido da parte da A que falta. caminho_de(ids das paragens) devolve o desenho pelos carris dessa sequência, ou None."""
    n = 0
    fim_antigo = "Senhora da Hora"
    for (sentido,) in conn.execute("SELECT DISTINCT COALESCE(direction_id, 0) FROM trips WHERE route_id = ? AND shape_id IS NULL",
                                   (CURTA,)).fetchall():
        modelo = conn.execute(
            "SELECT t.trip_id FROM trips t JOIN stop_times st ON st.trip_id = t.trip_id WHERE t.route_id = ? AND t.shape_id IS NULL AND"
            " COALESCE(t.direction_id, 0) = ? GROUP BY 1 ORDER BY COUNT(*) DESC LIMIT 1", (CURTA, sentido)).fetchone()
        a = conn.execute("SELECT sh.pontos FROM trips t JOIN shapes sh ON sh.shape_id = t.shape_id WHERE t.route_id = ? AND"
                         " COALESCE(t.direction_id, 0) = ? LIMIT 1", (LONGA, sentido)).fetchone()
        ps = conn.execute("SELECT s.stop_id, s.stop_name, s.stop_lat, s.stop_lon FROM stop_times st JOIN stops s ON s.stop_id ="
                          " st.stop_id WHERE st.trip_id = ? ORDER BY st.stop_sequence", modelo).fetchall()
        meio = next((i for i, p in enumerate(ps) if p[1] == fim_antigo), None)
        if not a or meio is None:
            continue
        a_volta = meio < len(ps) / 2  # de Matosinhos para Fânzeres: a Senhora da Hora fica no princípio
        f = caminho_de([p[0] for p in (ps[meio:] if a_volta else ps[:meio + 1])])
        if not f:
            continue
        pontos = descodificar(a[0])
        la, lo = ps[meio][2], ps[meio][3]
        k = min(range(len(pontos)), key=lambda j: (pontos[j][0] - la) ** 2 + ((pontos[j][1] - lo) * 0.75) ** 2)
        linha = list(pontos[:k + 1]) + list(f) if a_volta else list(f) + list(pontos[k:])
        sid = f"metro_porto:F-Matosinhos-{sentido}"
        conn.execute("INSERT OR REPLACE INTO shapes (shape_id, feed_id, pontos) VALUES (?, ?, ?)", (sid, FEED, codificar(linha)))
        n += conn.execute("UPDATE trips SET shape_id = ? WHERE route_id = ? AND shape_id IS NULL AND COALESCE(direction_id, 0) = ?",
                          (sid, CURTA, sentido)).rowcount
    conn.commit()
    return n


def desenhar_parciais(conn, codificar, descodificar):
    """Viagens que só fazem uma parte da linha (nos dias especiais há metros da A que ficam pela Senhora da Hora): o desenho é o
    pedaço que lhes toca no desenho de uma viagem da mesma linha e sentido que passa por todas as estações delas."""
    n, vistas = 0, {}
    sem = conn.execute("SELECT trip_id, route_id, COALESCE(direction_id, 0) FROM trips WHERE feed_id = ? AND shape_id IS NULL", (FEED,)).fetchall()
    if not sem:
        return 0
    paragens = lambda t: conn.execute("SELECT s.stop_id, s.stop_lat, s.stop_lon FROM stop_times st JOIN stops s ON s.stop_id = st.stop_id"
                                      " WHERE st.trip_id = ? ORDER BY st.stop_sequence", (t,)).fetchall()
    modelos = {}
    for tid, rota, sentido in sem:
        ps = paragens(tid)
        ids = tuple(p[0] for p in ps)
        chave = (rota, sentido, ids)
        if chave not in vistas:
            vistas[chave] = None
            if (rota, sentido) not in modelos:
                modelos[(rota, sentido)] = [(tuple(p[0] for p in paragens(m)), forma) for m, forma in conn.execute(
                    "SELECT MIN(t.trip_id), t.shape_id FROM trips t WHERE t.route_id = ? AND COALESCE(t.direction_id, 0) = ? AND t.shape_id"
                    " IS NOT NULL GROUP BY t.shape_id", (rota, sentido))]
            forma = next((f for completa, f in modelos[(rota, sentido)]
                          if any(completa[i:i + len(ids)] == ids for i in range(len(completa) - len(ids) + 1))), None)
            if forma and len(ids) > 1:
                pontos = descodificar(conn.execute("SELECT pontos FROM shapes WHERE shape_id = ?", (forma,)).fetchone()[0])
                perto = lambda p: min(range(len(pontos)), key=lambda j: (pontos[j][0] - p[1]) ** 2 + ((pontos[j][1] - p[2]) * 0.75) ** 2)
                i, j = perto(ps[0]), perto(ps[-1])
                if j > i:
                    vistas[chave] = f"{rota}-parte-{sentido}-{len(vistas)}"
                    conn.execute("INSERT OR REPLACE INTO shapes (shape_id, feed_id, pontos) VALUES (?, ?, ?)",
                                 (vistas[chave], FEED, codificar(pontos[i:j + 1])))
        if vistas[chave]:
            conn.execute("UPDATE trips SET shape_id = ? WHERE trip_id = ?", (vistas[chave], tid))
            n += 1
    conn.commit()
    return n
