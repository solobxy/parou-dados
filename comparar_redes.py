#!/usr/bin/env python3
"""Que linhas existem em Portugal e a PAROU não tem? Corre todas as semanas (comparar-redes.yml), sem ninguém pedir.

Compara a base publicada com duas listas feitas por outros:
  1. o OpenStreetMap (percursos-osm.json.gz, release «osm»): autocarros, metros, elétricos, comboios urbanos e barcos com as paragens;
  2. o registo nacional de carreiras do IMT (STePP), só as que têm horário deste ano ou do anterior.
Uma linha conta como coberta quando uma linha da PAROU passa em 60% das paragens dela (200 m; barcos e comboios 500 m).
As que ficam de fora e já foram vistas uma a uma estão em comparar_conhecidas.json, com o motivo. Uma nova -> aviso (código 2).

Uso: python comparar_redes.py gtfs.db percursos-osm.json.gz relatorio.md [--sem-stepp]"""
import collections
import datetime
import gzip
import json
import math
import os
import sqlite3
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
CONHECIDAS = os.path.join(AQUI, "comparar_conhecidas.json")
MINIMO = 0.6
K_LAT, K_LON = 111320.0, 111320.0 * math.cos(math.radians(39.5))


def sem_prefixo(x):
    """As viagens da Carris Metropolitana e da UNIR estão em «cmh:»/«unirh:»; as linhas e as paragens em «cm:»/«unir:»."""
    return (x or "").replace("cmh:", "cm:", 1).replace("unirh:", "unir:", 1)


class Rede:
    """Paragens servidas da PAROU numa grelha de 500 m, com as linhas de cada uma."""

    def __init__(self, conn):
        self.nomes = {r[0]: f"{r[1]} {r[2] or ''} {r[3] or ''}".strip() for r in conn.execute("SELECT route_id, feed_id, route_short_name, route_long_name FROM routes")}
        lugar = {r[0]: (r[1] * K_LAT, r[2] * K_LON) for r in conn.execute("SELECT stop_id, stop_lat, stop_lon FROM stops WHERE stop_lat IS NOT NULL")}
        linhas = collections.defaultdict(set)
        for s, r in conn.execute("SELECT stop_id, route_id FROM stop_routes"):
            linhas[s].add(r)
        rota = dict(conn.execute("SELECT trip_id, route_id FROM trips"))
        for t, s in conn.execute("SELECT trip_id, stop_id FROM stop_times"):
            r = rota.get(t)
            if r:
                linhas[sem_prefixo(s)].add(sem_prefixo(r))
        self.grelha = collections.defaultdict(list)
        for s, ls in linhas.items():
            if s in lugar:
                x, y = lugar[s]
                self.grelha[int(x // 500), int(y // 500)].append((x, y, ls))

    def linhas_perto(self, lat, lon, raio):
        x, y = lat * K_LAT, lon * K_LON
        i, j, r = int(x // 500), int(y // 500), set()
        for a in (-1, 0, 1):
            for b in (-1, 0, 1):
                for px, py, ls in self.grelha.get((i + a, j + b), ()):
                    if (px - x) ** 2 + (py - y) ** 2 <= raio * raio:
                        r |= ls
        return r

    def cobertura(self, pontos, raio):
        """(parte das paragens servida pela melhor linha, essa linha)"""
        n = collections.Counter()
        for la, lo in pontos:
            for l in self.linhas_perto(la, lo, raio):
                n[l] += 1
        if not n:
            return 0.0, None
        l, k = n.most_common(1)[0]
        return k / len(pontos), l


def do_osm(caminho):
    """[(chave, descrição, [(lat, lon)], raio)]"""
    with gzip.open(caminho, "rt", encoding="utf-8") as f:
        for r in json.load(f):
            ps = [(p[0], p[1]) for p in r["paragens"]]
            if len(ps) >= 2:
                raio = 200 if r["route"] in ("bus", "trolleybus", "tram", "share_taxi") else 500
                yield f"osm:{r['id']}", f"{r.get('operator') or r.get('network') or '?'} · {r.get('ref') or ''} {r.get('name') or ''}".strip(), ps, raio


def do_stepp(ano):
    """Carreiras do registo do IMT com horário deste ano ou do anterior"""
    import stepp
    com = set()
    for op in [x["attributes"] for x in stepp._todas(2, "1=1", "id_opr")]:
        o = 0
        while True:
            d = stepp._consulta(6, f"idoperador={op['id_opr']} AND anofrequencia>={ano - 1}", returnDistinctValues="true", outFields="idservico",
                                orderByFields="idservico", resultRecordCount=1000, resultOffset=o)["features"]
            com |= {x["attributes"]["idservico"] for x in d}
            o += len(d)
            if len(d) < 1000:
                break
    ids, nomes, pontos = sorted(com), {}, collections.defaultdict(list)
    for i in range(0, len(ids), 40):
        lote = ",".join(map(str, ids[i:i + 40]))
        for x in stepp._todas(3, f"r_id IN ({lote})", "r_id"):
            a = x["attributes"]
            nomes[a["r_id"]] = f"{(a.get('nome') or '').strip()} · {(a.get('codcaroperador') or '').strip()} {(a.get('designacao') or '').strip()}"
        for x in stepp._todas(0, f"r_id IN ({lote})", "r_id,sentido,ordem", "r_id,sentido,ordem", True):
            g = x.get("geometry") or {}
            if g.get("x") and 30 < g["y"] < 43:
                pontos[x["attributes"]["r_id"]].append((g["y"], g["x"]))
    for i in ids:
        if len(pontos[i]) >= 2:
            yield f"stepp:{i}", nomes.get(i, str(i)), pontos[i], 250


def comparar(rede, listas, conhecidas):
    """{nome da lista: (total, cobertas, [novas], [conhecidas])}"""
    r = {}
    for nome, linhas in listas:
        total, boas, novas, velhas = 0, 0, [], []
        for chave, desc, pontos, raio in linhas:
            total += 1
            c, melhor = rede.cobertura(pontos, raio)
            if c >= MINIMO:
                boas += 1
            else:
                (velhas if chave in conhecidas else novas).append((chave, desc, round(c, 2), rede.nomes.get(melhor, "")))
        r[nome] = (total, boas, novas, velhas)
    return r


def relatorio(r, hoje):
    t = [f"# Linhas que existem e a PAROU não tem ({hoje.isoformat()})", ""]
    for nome, (total, boas, novas, velhas) in r.items():
        t += [f"## {nome}", f"{boas} de {total} cobertas; {len(velhas)} de fora já vistas (comparar_conhecidas.json); **{len(novas)} novas**.", ""]
        t += [f"- `{c}` {d} — {round(100 * k)}% das paragens" + (f" (a mais parecida: {m})" if m else "") for c, d, k, m in sorted(novas, key=lambda x: x[1])] + [""]
    return "\n".join(t)


def principal(argv):
    hoje = datetime.date.today()
    with open(CONHECIDAS, encoding="utf-8") as f:
        conhecidas = json.load(f)["linhas"]
    with sqlite3.connect(f"file:{argv[1]}?mode=ro", uri=True) as conn:
        rede = Rede(conn)
    listas = [("OpenStreetMap", do_osm(argv[2]))]
    if "--sem-stepp" not in argv:
        listas.append(("Registo nacional de carreiras (IMT)", do_stepp(hoje.year)))
    r = comparar(rede, listas, conhecidas)
    with open(argv[3], "w", encoding="utf-8") as f:
        f.write(relatorio(r, hoje))
    for nome, (total, boas, novas, velhas) in r.items():
        print(f"{nome}: {boas}/{total} cobertas, {len(velhas)} conhecidas, {len(novas)} novas")
        if total < 500:
            raise SystemExit(f"{nome}: lista incompleta ({total})")
    return 2 if any(x[2] for x in r.values()) else 0


if __name__ == "__main__":
    sys.exit(principal(sys.argv))
