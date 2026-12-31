"""Horários especiais de dias festivos que os operadores anunciam fora do GTFS (véspera e dia de Natal, passagem de ano…).

A 25/12/2026 a app mostrava em Braga, Barcelos, Aveiro e Barreiro o dia 31 como um dia útil normal, com autocarros depois da
hora a que a rede fecha, e no dia 1 autocarros em cidades onde não há serviço. Os avisos oficiais dizem-no; o GTFS não.

As regras vêm de `festivos.json` (lidas e conferidas nos avisos) e de `festivos_leitor.py` (lidas sozinhas todos os dias nos
sites oficiais). Aplicam-se à base já construída: nenhuma viagem é apagada nem muda de código (o tempo real precisa dele); a
viagem que não anda num dia festivo passa para uma cópia do seu serviço sem esse dia.

Regra: feeds, dias, base (dia | sabado | domingo | util | nenhum), abre (saídas antes não se realizam), fecha (saídas a partir
desta hora não se realizam), ultima (a última saída, inclusive), so_linhas, sem_linhas, operadores (UNIR: código da empresa),
sem_partidas {linha: ["18:30 Braga > Arcos"]} (ou só "18:30") e linhas {linha: {base, abre, ultima (hora ou por sentido), partidas (por
sentido, as únicas que andam), parciais (viagens que começam ou acabam a meio, com o nome da paragem), mais}},
extras {linha: {sentido: ["22:15"]}} (partidas a mais, que não estão no GTFS: cópia da viagem mais próxima dessa linha e sentido, à
hora nova), desde/ate/em (em vez de dias: mudança que fica, ver _com_dias) cortes [{linhas, paragens | codigos, inicio, fim, salta, de, ate}]
(paragens não servidas nesse período, ver _cortar), prolonga "27:00" (serviço até mais tarde sem horas publicadas) e muda [{linha, sentido, partida, para}] (viagem que nesse dia sai a outra hora; depois da meia-noite, "25:00")."""
import datetime
import json
import os
import re
import unicodedata

FICHEIRO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "festivos.json")
COLUNAS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
MARCA = "~fest"


def carregar(caminho=FICHEIRO):
    with open(caminho, encoding="utf-8") as f:
        return [_com_dias(r) for r in json.load(f)["regras"]]


def _com_dias(r):
    """Uma mudança de horário que fica, anunciada antes de o operador a pôr no GTFS: {"desde", "ate", "em": "util"} -> os dias. Quando o
    GTFS novo chegar, a viagem da hora antiga já não existe e a regra deixa de fazer efeito. Não é um dia especial: a app não o anuncia."""
    if "desde" not in r:
        return r
    a, b = datetime.date.fromisoformat(r["desde"]), datetime.date.fromisoformat(r["ate"])
    dias = [a + datetime.timedelta(days=n) for n in range((b - a).days + 1)]
    import tuba_barcelos  # (o construir_dados lê estas regras quando arranca: ainda não se lhe pode pedir os feriados)
    serve = {"util": lambda d: d.weekday() < 5 and not tuba_barcelos.feriado(d), "todos": lambda d: True}[r.get("em", "todos")]
    return {**r, "dias": [d.isoformat() for d in dias if serve(d)]}


def segundos(hhmm):
    h, m = hhmm.split(":")
    return int(h) * 3600 + int(m) * 60


def _limpo(t):
    t = unicodedata.normalize("NFD", (t or "").lower())
    return re.sub(r"[^a-z0-9]+", " ", "".join(c for c in t if unicodedata.category(c) != "Mn")).strip()


def _feriado(d):
    import construir_dados
    return construir_dados.feriado_nacional(d)


def dias_de_referencia(dia, base):
    """Os sábados (domingos, dias úteis) normais à volta do dia, do mais perto para o mais longe."""
    serve = {"sabado": lambda d: d.weekday() == 5, "domingo": lambda d: d.weekday() == 6,
             "util": lambda d: d.weekday() < 5}[base]
    vesperas = {(12, 24), (12, 31)}
    perto = sorted((dia + datetime.timedelta(days=k) for k in range(-14, 15) if k), key=lambda d: (abs((d - dia).days), d))
    return [d for d in perto if serve(d) and not _feriado(d) and (d.month, d.day) not in vesperas]


def bases_da_regra(regra):
    return {b for b in [regra.get("base")] + [x.get("base") for x in (regra.get("linhas") or {}).values()] if b in ("sabado", "domingo", "util")}


def servicos_a_guardar(feed, regras, dias_janela, active_on):
    """Serviços de sábado ou domingo de que uma regra precisa e que podem não andar em mais nenhum dia da janela (os sábados
    dos SMTUC entre o Natal e os Reis são todos de domingo): sem isto as viagens deles eram postas de parte."""
    ficam = set()
    for r in regras:
        if feed not in r["feeds"]:
            continue
        for iso in r["dias"]:
            d = datetime.date.fromisoformat(iso)
            if d.strftime("%Y%m%d") not in dias_janela:
                continue
            for b in bases_da_regra(r):
                for ref in dias_de_referencia(d, b):
                    ficam |= set(active_on(ref.strftime("%Y%m%d"), ref.weekday()))
    return ficam


class _Feed:
    def __init__(self, conn, feed):
        self.conn, self.feed, self.ref = conn, feed, {}
        self.viagens = {}
        rotas = dict(conn.execute("SELECT route_id, route_short_name FROM routes WHERE feed_id = ?", (feed,)))
        for tid, sid, rid, sent, ini in conn.execute(
                "SELECT t.trip_id, t.service_id, t.route_id, t.direction_id, (SELECT MIN(departure_secs) FROM stop_times s WHERE s.trip_id = t.trip_id)"
                " FROM trips t WHERE t.feed_id = ?", (feed,)):
            if ini is not None:
                self.viagens[tid] = (sid, (rotas.get(rid) or rid.split(":", 1)[-1]), int(sent or 0), ini)
        self.por_servico = {}
        for tid, v in self.viagens.items():
            self.por_servico.setdefault(v[0], set()).add(tid)

    def servicos(self, d):
        y = d.strftime("%Y%m%d")
        on = {r[0] for r in self.conn.execute(
            f"SELECT service_id FROM calendar WHERE feed_id = ? AND start_date <= ? AND end_date >= ? AND {COLUNAS[d.weekday()]} = 1", (self.feed, y, y))}
        for sid, tipo in self.conn.execute("SELECT service_id, exception_type FROM calendar_dates WHERE feed_id = ? AND date = ? ORDER BY exception_type", (self.feed, y)):
            (on.add if tipo == 1 else on.discard)(sid)
        return on

    def ativas(self, d):
        return set().union(*(self.por_servico.get(s, set()) for s in self.servicos(d)), set())

    def do_tipo(self, d, base):
        """As viagens do sábado (domingo, dia útil) normal mais completo à volta. None se não houver nenhum na base."""
        if (d, base) not in self.ref:
            melhor = set()
            for ref in dias_de_referencia(d, base):
                on = self.ativas(ref)
                if len(on) > len(melhor):
                    melhor = on
            self.ref[(d, base)] = melhor or None
        return self.ref[(d, base)]

    def pontas(self, tid):
        q = "SELECT st.stop_name FROM stop_times s LEFT JOIN stops st ON st.stop_id = s.stop_id WHERE s.trip_id = ? ORDER BY s.stop_sequence {} LIMIT 1"
        return tuple(_limpo((self.conn.execute(q.format(o), (tid,)).fetchone() or [""])[0]) for o in ("", "DESC"))


def _aplicar_regra(f, regra, d, atuais, avisos):
    """(viagens que andam, viagens a meio [(tid, desde, ate)]) neste dia, dentro do âmbito da regra."""
    ops = regra.get("operadores")
    def no_ambito(tid):
        if not ops:
            return True
        m = re.match(r"^\[[^\]]*\]\[([^\]]*)\]", f.viagens[tid][0] or "")
        return bool(m and m.group(1) in ops)
    fora = {t for t in atuais if not no_ambito(t)}
    def base_de(nome):
        if nome == "nenhum":
            return set()
        if nome in (None, "dia"):
            return {t for t in atuais if no_ambito(t)}
        ref = f.do_tipo(d, nome)
        if ref is None:
            avisos.append(f"{f.feed} {d}: sem nenhum dia «{nome}» na base; fica o horário publicado")
            return None
        return {t for t in ref if no_ambito(t)}
    candidatas = base_de(regra.get("base"))
    if candidatas is None:
        return atuais, []
    linhas, so, sem = regra.get("linhas") or {}, regra.get("so_linhas"), set(regra.get("sem_linhas") or [])
    for nome, l in linhas.items():
        if l.get("base"):
            outra = base_de(l["base"])
            if outra is not None:
                candidatas = {t for t in candidatas if f.viagens[t][1] != nome} | {t for t in outra if f.viagens[t][1] == nome}
    ficam, parciais, vistas = set(), [], set()
    for t in candidatas:
        _, linha, sentido, ini = f.viagens[t]
        l = linhas.get(linha) or {}
        if linha in sem or (so and linha not in so):
            continue
        for x in l.get("mais") or []:
            hora, _, origem = x.partition(" ")
            if ini == segundos(hora) and _limpo(origem) in f.pontas(t)[0]:
                ficam.add(t)
        if "partidas" in l:
            hora = f"{ini // 3600:02d}:{ini // 60 % 60:02d}"
            if hora in (l["partidas"].get(str(sentido)) or []):
                ficam.add(t)
                vistas.add((linha, str(sentido), hora))
            for p in l.get("parciais") or []:
                if p["sentido"] == sentido and p["partida"] == hora:
                    parciais.append((t, p.get("desde"), p.get("ate")))
                    vistas.add((linha, "p", hora))
            continue
        abre, fecha, ultima = l.get("abre", regra.get("abre")), l.get("fecha", regra.get("fecha")), l.get("ultima", regra.get("ultima"))
        if isinstance(ultima, dict):
            ultima = ultima.get(str(sentido), regra.get("ultima"))
        if (abre and ini < segundos(abre)) or (fecha and ini >= segundos(fecha)) or (ultima and ini > segundos(ultima)):
            continue
        ficam.add(t)
    for nome, l in linhas.items():
        for s, horas in (l.get("partidas") or {}).items():
            falta = [h for h in horas if (nome, s, h) not in vistas]
            if falta:
                avisos.append(f"{f.feed} {d}: linha {nome} sentido {s} sem viagem publicada às {', '.join(falta)}")
        falta = [p["partida"] for p in l.get("parciais") or [] if (nome, "p", p["partida"]) not in vistas]
        if falta:
            avisos.append(f"{f.feed} {d}: linha {nome} sem a viagem parcial das {', '.join(falta)}")
    for nome, lista in (regra.get("sem_partidas") or {}).items():
        for x in lista:
            hora, _, resto = x.partition(" ")
            de, _, para = (_limpo(p) for p in resto.partition(">"))
            iguais = [t for t in ficam if f.viagens[t][1] == nome and f.viagens[t][3] == segundos(hora)]
            for t in iguais:
                a, b = f.pontas(t)
                if not resto.strip() or (de in a and para in b):  # só a hora: todas as dessa linha a essa hora
                    ficam.discard(t)
    return fora | ficam, parciais


def _copias(f, regra, d, andam, avisos):
    """[(viagem a copiar, partida nova em segundos)] das partidas extra e das que mudam de hora (estas saem de `andam`)."""
    copias = []
    for x in regra.get("muda") or []:
        quais = [t for t in andam if f.viagens[t][1:] == (x["linha"], x["sentido"], segundos(x["partida"]))]
        if not quais:
            avisos.append(f"{f.feed} {d}: linha {x['linha']} sem a viagem das {x['partida']} que muda de hora")
        for t in quais:
            andam.discard(t)
            copias.append((t, segundos(x["para"])))
    for linha, sentidos in (regra.get("extras") or {}).items():
        for s, horas in sentidos.items():
            iguais = [t for t in andam if f.viagens[t][1:3] == (linha, int(s))]
            if not iguais:
                avisos.append(f"{f.feed} {d}: linha {linha} sentido {s} sem nenhuma viagem de onde copiar as partidas extra")
                continue
            for h in horas:
                ini = segundos(h)
                if any(f.viagens[t][3] == ini for t in iguais):
                    continue  # o operador já a pôs no GTFS
                copias.append((min(iguais, key=lambda t: (abs(f.viagens[t][3] - ini), t)), ini))
    if regra.get("prolonga"):
        copias += _prolongar(f, segundos(regra["prolonga"]), andam)
    return copias


def _prolongar(f, ate, andam):
    """Serviço até mais tarde sem horas publicadas (Metro de Lisboa até às 3h na passagem de ano): em cada linha e sentido repete o
    ritmo da última hora até `ate`. São horas aproximadas; a app já as mostra como serviço reduzido por causa da greve."""
    grupos, copias = {}, []
    for t in andam:
        grupos.setdefault(f.viagens[t][1:3], []).append(t)
    for quais in grupos.values():
        quais.sort(key=lambda t: (f.viagens[t][3], t))
        fim = f.viagens[quais[-1]][3]
        horas = sorted({f.viagens[t][3] for t in quais if f.viagens[t][3] >= fim - 3600})
        if len(horas) < 3:
            continue  # linha sem ritmo (uma ou duas viagens): não se inventa
        ritmo = round((horas[-1] - horas[0]) / (len(horas) - 1) / 60) * 60
        ini = fim + ritmo
        while ritmo > 0 and ini <= ate:
            copias.append((quais[-1], ini))
            ini += ritmo
    return copias


def _mudar_dias(conn, f, mudancas, etiqueta=""):
    """mudancas {viagem: {aaaammdd: anda?}}: cada grupo de viagens passa para uma cópia do seu serviço com essas exceções."""
    grupos = {}
    for t, m in mudancas.items():
        grupos.setdefault((f.viagens[t][0], tuple(sorted(m.items()))), []).append(t)
    for n, ((sid, datas), tids) in enumerate(sorted(grupos.items(), key=lambda g: (str(g[0][0]), g[0][1]))):
        novo = f"{sid}{MARCA}{etiqueta}{n}"
        conn.execute("INSERT INTO calendar SELECT feed_id, ?, monday, tuesday, wednesday, thursday, friday, saturday, sunday, start_date, end_date"
                     " FROM calendar WHERE feed_id = ? AND service_id = ?", (novo, f.feed, sid))
        conn.execute("INSERT INTO calendar_dates SELECT feed_id, ?, date, exception_type FROM calendar_dates WHERE feed_id = ? AND service_id = ?", (novo, f.feed, sid))
        conn.executemany("INSERT OR REPLACE INTO calendar_dates (feed_id, service_id, date, exception_type) VALUES (?, ?, ?, ?)",
                         [(f.feed, novo, y, 1 if anda else 2) for y, anda in datas])
        conn.executemany("UPDATE trips SET service_id = ? WHERE trip_id = ?", [(novo, t) for t in tids])


def _cortar(conn, feed, d, cortes, avisos):
    """Paragens que nesse dia, entre `de` e `ate`, não são servidas por aquelas linhas (festas, provas, obras): a viagem parte-se aí e só
    ficam os pedaços que andam (com 3 paragens ou mais). Vale em todas as variantes da linha. Cada corte: linhas; paragens (começo do nome)
    ou codigos; inicio e fim (código da paragem onde a linha passa a começar e a acabar, igual para os dois sentidos ou {"0": …, "1": …});
    salta (a viagem segue inteira por outro caminho, só não pára ali). Devolve (viagens mudadas, pedaços)."""
    f, y = _Feed(conn, feed), d.strftime("%Y%m%d")
    linhas = {l for c in cortes for l in c["linhas"]}
    tirar, pedacos, vistas = {}, [], set()
    existem = {r[0] for r in conn.execute("SELECT stop_id FROM stops WHERE feed_id = ?", (feed,))}
    def ponta(c, qual, sentido):
        x = c.get(qual)
        x = x.get(str(sentido)) if isinstance(x, dict) else x
        if x and f"{feed}:{x}" not in existem:
            avisos.append(f"{feed} {d}: a paragem {x} não existe")
            return None
        return f"{feed}:{x}" if x else None
    for t in sorted(t for t in f.ativas(d) if f.viagens[t][1] in linhas):
        sentido = f.viagens[t][2]
        par = conn.execute("SELECT s.id, s.departure_secs, st.stop_name, s.stop_id FROM stop_times s LEFT JOIN stops st ON st.stop_id = s.stop_id WHERE s.trip_id = ?"
                           " ORDER BY s.stop_sequence", (t,)).fetchall()
        fechadas = {}
        for c in (c for c in cortes if f.viagens[t][1] in c["linhas"]):
            nomes, codigos = [_limpo(x) for x in c.get("paragens") or []], {f"{feed}:{x}" for x in c.get("codigos") or []}
            quais = [i for i, p in enumerate(par) if p[3] in codigos or any(_limpo(p[2]).startswith(n) for n in nomes)]
            if quais and max(par[i][1] for i in quais) >= segundos(c.get("de", "00:00")) and min(par[i][1] for i in quais) < segundos(c.get("ate", "48:00")):
                for i in quais:
                    fechadas.setdefault(i, c)
        if not fechadas:
            continue
        vistas.add(f.viagens[t][1])
        tirar[t] = {y: False}
        # troço = [paragens que ficam, começo novo, fim novo]; começo e fim novos = (paragem, hora, linha de stop_times a copiar)
        troco, i, ultimo = [[], None, None], 0, len(par) - 1
        def fechar():
            if len(troco[0]) >= 3:
                pedacos.append((t, [par[k][0] for k in troco[0]], troco[1], troco[2], troco[0][-1] == ultimo))
        while i <= ultimo:
            c = fechadas.get(i)
            if not c:
                troco[0].append(i)
                i += 1
                continue
            j = i
            while j < ultimo and fechadas.get(j + 1) is c:
                j += 1
            if not c.get("salta"):
                fim, ini = ponta(c, "fim", sentido), ponta(c, "inicio", sentido)
                if troco[0] and fim and fim != par[troco[0][-1]][3]:
                    troco[2] = (fim, max(par[j if j == ultimo else i][1], par[troco[0][-1]][1] + 60), par[i][0])
                fechar()
                troco = [[], None, None]
                if j < ultimo and ini and ini != par[j + 1][3]:
                    troco[1] = (ini, min(par[0 if i == 0 else j][1], par[j + 1][1] - 60), par[j][0])
            i = j + 1
        fechar()
    for l in sorted(linhas - vistas):
        avisos.append(f"{feed} {d}: linha {l} sem nenhuma viagem para cortar")
    _mudar_dias(conn, f, tirar, f"c{y}n")  # (nome próprio: os das outras regras já podem existir na mesma base)
    todas = [r[1] for r in conn.execute("PRAGMA table_info(stop_times)") if r[1] not in ("id", "trip_id")]
    sid, cols = f"{MARCA}corte{y}", ", ".join(todas)
    if pedacos:
        conn.execute("INSERT OR REPLACE INTO calendar_dates (feed_id, service_id, date, exception_type) VALUES (?, ?, ?, 1)", (feed, sid, y))
    for n, (t, ids, ini, fim, ate_ao_fim) in enumerate(pedacos):
        novo = f"{t}{MARCA}c{n}d{y}"
        conn.execute("INSERT INTO trips (trip_id, feed_id, route_id, service_id, trip_headsign, direction_id, shape_id)"
                     " SELECT ?, feed_id, route_id, ?, trip_headsign, direction_id, shape_id FROM trips WHERE trip_id = ?", (novo, sid, t))
        def outra(x):
            v = ", ".join("?" if c in ("stop_id", "arrival_secs", "departure_secs") else c for c in todas)
            conn.execute(f"INSERT INTO stop_times (trip_id, {cols}) SELECT ?, {v} FROM stop_times WHERE id = ?",
                         (novo, *[x[0] if c == "stop_id" else x[1] for c in todas if c in ("stop_id", "arrival_secs", "departure_secs")], x[2]))
        if ini:
            outra(ini)
        conn.executemany(f"INSERT INTO stop_times (trip_id, {cols}) SELECT ?, {cols} FROM stop_times WHERE id = ?", [(novo, i) for i in ids])
        if fim:
            outra(fim)
        if fim or not ate_ao_fim:
            conn.execute("UPDATE trips SET trip_headsign = COALESCE((SELECT st.stop_name FROM stop_times s JOIN stops st ON st.stop_id = s.stop_id"
                         " WHERE s.trip_id = ? ORDER BY s.stop_sequence DESC LIMIT 1), trip_headsign) WHERE trip_id = ?", (novo, novo))
    return len(tirar), len(pedacos)


def aplicar(conn, hoje, regras, log=print, dias_atras=1, dias_a_frente=20):
    """Aplica as regras à base. Devolve [{feed, dia, antes, depois}]."""
    feito = []
    primeiro, ultimo = hoje - datetime.timedelta(days=dias_atras), hoje + datetime.timedelta(days=dias_a_frente)
    por_feed = {}
    for r in regras:
        for feed in r["feeds"]:
            for iso in r["dias"]:
                d = datetime.date.fromisoformat(iso)
                if primeiro <= d <= ultimo:
                    por_feed.setdefault(feed, {}).setdefault(d, []).append(r)
    for feed, dias in sorted(por_feed.items()):
        if conn.execute("SELECT 1 FROM trips WHERE feed_id = ? AND service_id LIKE ? LIMIT 1", (feed, f"%{MARCA}%")).fetchone():
            continue  # horário trazido da base de ontem, já com as regras
        f, avisos = _Feed(conn, feed), []
        if not f.viagens:
            continue
        mudancas, meias, copias = {}, [], []
        for d, lista in sorted(dias.items()):
            antes = f.ativas(d)
            depois = set(antes)
            for r in lista:
                depois, parciais = _aplicar_regra(f, r, d, depois, avisos)
                meias += [(d, *p) for p in parciais]
                depois = set(depois)
                copias += [(d, *c) for c in _copias(f, r, d, depois, avisos)]
            for t in antes ^ depois:
                mudancas.setdefault(t, {})[d.strftime("%Y%m%d")] = t in depois
            feito.append({"feed": feed, "dia": d.isoformat(), "antes": len(antes), "depois": len(depois) + sum(m[0] == d for m in meias + copias)})
        _mudar_dias(conn, f, mudancas)
        for d, t, desde, ate in meias:
            y = d.strftime("%Y%m%d")
            sid, novo = f"{MARCA}meia{y}", f"{t}{MARCA}{y}"
            conn.execute("INSERT OR REPLACE INTO calendar_dates (feed_id, service_id, date, exception_type) VALUES (?, ?, ?, 1)", (feed, sid, y))
            conn.execute("INSERT INTO trips (trip_id, feed_id, route_id, service_id, trip_headsign, direction_id, shape_id)"
                         " SELECT ?, feed_id, route_id, ?, trip_headsign, direction_id, shape_id FROM trips WHERE trip_id = ?", (novo, sid, t))
            paragens = conn.execute("SELECT s.id, st.stop_name FROM stop_times s LEFT JOIN stops st ON st.stop_id = s.stop_id WHERE s.trip_id = ?"
                                    " ORDER BY s.stop_sequence", (t,)).fetchall()
            nomes = [_limpo(p[1]) for p in paragens]
            i = next((k for k, n in enumerate(nomes) if n.startswith(_limpo(desde))), None) if desde else 0
            j = next((k for k in range(len(nomes) - 1, -1, -1) if nomes[k].startswith(_limpo(ate))), None) if ate else len(nomes) - 1
            if i is None or j is None or j <= i:
                avisos.append(f"{feed} {d}: viagem parcial {t} sem a paragem «{desde or ate}»; ficou inteira")
                i, j = 0, len(nomes) - 1
            cols = ", ".join(r[1] for r in conn.execute("PRAGMA table_info(stop_times)") if r[1] not in ("id", "trip_id"))
            conn.executemany(f"INSERT INTO stop_times (trip_id, {cols}) SELECT ?, {cols} FROM stop_times WHERE id = ?",
                             [(novo, p[0]) for p in paragens[i:j + 1]])
            if ate:
                conn.execute("UPDATE trips SET trip_headsign = COALESCE((SELECT st.stop_name FROM stop_times s JOIN stops st ON st.stop_id = s.stop_id"
                             " WHERE s.trip_id = ? ORDER BY s.stop_sequence DESC LIMIT 1), trip_headsign) WHERE trip_id = ?", (novo, novo))
        for d, t, ini in copias:
            y = d.strftime("%Y%m%d")
            sid, novo = f"{MARCA}extra{y}", f"{t}{MARCA}{y}h{ini // 3600:02d}{ini // 60 % 60:02d}"
            if conn.execute("SELECT 1 FROM trips WHERE trip_id = ?", (novo,)).fetchone():
                continue
            conn.execute("INSERT OR REPLACE INTO calendar_dates (feed_id, service_id, date, exception_type) VALUES (?, ?, ?, 1)", (feed, sid, y))
            conn.execute("INSERT INTO trips (trip_id, feed_id, route_id, service_id, trip_headsign, direction_id, shape_id)"
                         " SELECT ?, feed_id, route_id, ?, trip_headsign, direction_id, shape_id FROM trips WHERE trip_id = ?", (novo, sid, t))
            soma = ini - f.viagens[t][3]
            cols = [r[1] for r in conn.execute("PRAGMA table_info(stop_times)") if r[1] not in ("id", "trip_id")]
            valores = ", ".join(f"{c} + {soma}" if c in ("arrival_secs", "departure_secs") else c for c in cols)
            conn.execute(f"INSERT INTO stop_times (trip_id, {', '.join(cols)}) SELECT ?, {valores} FROM stop_times WHERE trip_id = ? ORDER BY stop_sequence", (novo, t))
        for d, lista in sorted(dias.items()):
            cortes = [c for r in lista for c in r.get("cortes") or []]
            if cortes:
                n, m = _cortar(conn, feed, d, cortes, avisos)
                log(f"  festivos: {feed} {d}: {n} viagens encurtadas ({m} pedaços)")
        for a in avisos:
            log(f"  AVISO festivos: {a}")
    conn.commit()
    for x in feito:
        log(f"  festivos: {x['feed']} {x['dia']}: {x['antes']} -> {x['depois']} viagens")
    return feito


CARRIS_LINHAS = "https://www.carris.pt/viaje/carreiras/"


def linhas_da_carris(pedir=None):
    """Carreiras que a Carris tem no site (maiúsculas). Conjunto vazio se o site não responder."""
    import urllib.request
    try:
        if pedir is None:
            r = urllib.request.Request(CARRIS_LINHAS, headers={"User-Agent": "PAROU.PT/1.0 (+https://parou.pt)", "Accept-Language": "pt-PT"})
            html = urllib.request.urlopen(r, timeout=30).read().decode("utf-8", "replace")
        else:
            html = pedir(CARRIS_LINHAS)
        return {x.upper() for x in re.findall(r"/viaje/carreiras/([0-9a-z]+)/", html)}
    except Exception:  # noqa: BLE001
        return set()


def linhas_em_falta(conn, feed, hoje, existem, dias_a_frente=20, log=print):
    """Carreiras muito frequentes que o ficheiro do operador se esqueceu de pôr num tipo de dia útil. Devolve regras (o dia útil normal
    dessas carreiras).

    A 30/12/2026 o ficheiro da Carris punha de 28 a 31 de dezembro o horário «Verão», onde faltam a 25E, a 12E e a 79B e a 736 e a 714 têm 4
    e 2 viagens em vez de 212 e 142. Na rua andavam 11 autocarros da 736 e 10 da 714. Só conta se a rede anda quase toda nesse dia (não é
    um sábado nem uma greve) e se o operador ainda tem a carreira no site (a 770, que já não existe, fica de fora)."""
    f = _Feed(conn, feed)
    if not f.viagens or not existem:
        return []
    dias = [d for d in (hoje + datetime.timedelta(days=k) for k in range(-1, dias_a_frente)) if d.weekday() < 5 and not _feriado(d)]
    conta = {}
    for d in dias:
        n = {}
        for t in f.ativas(d):
            n[f.viagens[t][1]] = n.get(f.viagens[t][1], 0) + 1
        if n:
            conta[d] = n
    regras = []
    meio = lambda v: sorted(v)[len(v) // 2]
    if len(conta) < 5:
        return []
    total = meio([sum(n.values()) for n in conta.values()])
    for d, n in conta.items():
        if sum(n.values()) < 0.7 * total:
            continue
        faltam = {}
        for linha in set().union(*conta.values()):
            ref = meio([x.get(linha, 0) for k, x in conta.items() if k != d])
            if ref >= 20 and n.get(linha, 0) < 0.15 * ref and linha.upper() in existem:
                faltam[linha] = {"base": "util"}
        if faltam:
            log(f"  AVISO {feed} {d}: o ficheiro do operador quase não tem {', '.join(sorted(faltam))}; ficam com o dia útil normal")
            regras.append({"feeds": [feed], "dias": [d.isoformat()], "linhas": faltam, "resumo": "", "fonte": CARRIS_LINHAS})
    return regras


def resumo_para_app(regras, hoje):
    """O que a app diz às pessoas: [{feeds, dia, resumo, fonte, previsto}] a partir de hoje."""
    return [{"feeds": r["feeds"], "dia": iso, "resumo": r["resumo"], "fonte": r["fonte"], "previsto": iso in (r.get("previsto") or [])}
            for r in regras if "desde" not in r and r.get("resumo") for iso in r["dias"] if iso >= hoje.isoformat()]
