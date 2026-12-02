#!/usr/bin/env python3
"""Compara as paragens da PAROU com as do OpenStreetMap, no país todo (Continente, Madeira e Açores).
Para cada operadora: que parte das paragens tem uma paragem ou estação do OSM a 30, 100 e 300 m.
Suspeitas de coordenadas erradas: zona mapeada no OSM, nada a menos de 150 m, mas uma paragem com o mesmo nome a
200 m – 3 km (o operador pôs a paragem no sítio errado ou com o nome de outra).
Uso: python auditoria/paragens_osm.py <gtfs.db> <pasta_de_saida> [paragens_osm.geojsonseq]
Com o 3.º argumento, as paragens do OSM vêm desse ficheiro (extrato da Geofabrik filtrado com o osmium, ver
.github/workflows/paragens-osm.yml); sem ele, do Overpass em quadrados de 1 grau (lento quando o Overpass está cheio)."""
import csv, json, math, os, re, sqlite3, sys, time, unicodedata, urllib.parse, urllib.request
from collections import defaultdict

SERVIDORES = ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter",
              "https://maps.mail.ru/osm/tools/overpass/api/interpreter"]
ZONAS = [(36.9, 42.2, -9.6, -6.1), (32.3, 33.2, -17.4, -16.2), (36.8, 39.8, -31.5, -24.9)]  # Continente, Madeira, Açores
FILTRO = ('node["highway"="bus_stop"]{b};node["public_transport"~"^(platform|stop_position|station)$"]{b};'
          'node["railway"~"^(station|halt|tram_stop|stop)$"]{b};node["amenity"="ferry_terminal"]{b};'
          'way["public_transport"~"^(platform|station)$"]{b};way["railway"~"^(station|platform)$"]{b};'
          'way["amenity"="ferry_terminal"]{b};')


def quadrados():
    for la0, la1, lo0, lo1 in ZONAS:
        la = la0
        while la < la1:
            lo = lo0
            while lo < lo1:
                yield (la, lo, min(la + 1, la1), min(lo + 1, lo1))
                lo += 1
            la += 1


def overpass(q):
    erro = None
    for volta in range(3):
        for url in SERVIDORES:
            try:
                req = urllib.request.Request(url, data=urllib.parse.urlencode({"data": q}).encode(),
                                             headers={"User-Agent": "parou.pt verificacao de paragens (dinis@parou.pt)"})
                with urllib.request.urlopen(req, timeout=200) as r:
                    return json.loads(r.read())
            except Exception as e:  # noqa: BLE001
                erro = e
                time.sleep(10 + 20 * volta)
    raise RuntimeError(f"Overpass indisponível: {erro}")


def norm(s):
    s = unicodedata.normalize("NFD", s or "").encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    s = re.sub(r"\b(paragem|estacao|apeadeiro|av|avenida|r|rua|largo|lg|de|da|do|das|dos|e|a|o)\b", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def dist(a, b, c, d):
    x = math.radians(d - b) * math.cos(math.radians((a + c) / 2))
    y = math.radians(c - a)
    return math.hypot(x, y) * 6371000


def main():
    db, saida = sys.argv[1], sys.argv[2]
    os.makedirs(saida, exist_ok=True)
    pontos, falhados = [], []
    qs = [] if len(sys.argv) > 3 else list(quadrados())
    if len(sys.argv) > 3:
        for linha in open(sys.argv[3], encoding="utf-8"):
            linha = linha.strip().lstrip("\x1e")
            if not linha:
                continue
            f = json.loads(linha)
            g = f.get("geometry") or {}
            c = g.get("coordinates")
            while isinstance(c, list) and c and isinstance(c[0], list):  # linha ou polígono: o 1.º ponto chega
                c = c[0]
            if isinstance(c, list) and len(c) >= 2:
                pontos.append((c[1], c[0], (f.get("properties") or {}).get("name", "")))
        print(f"{len(pontos)} pontos do OSM (ficheiro)", flush=True)
    for i, (s, w, n, e) in enumerate(qs, 1):
        b = f"({s},{w},{n},{e})"
        try:
            dados = overpass(f"[out:json][timeout:180];({FILTRO.format(b=b)});out center tags qt;")
            for el in dados.get("elements", []):
                lat = el.get("lat", (el.get("center") or {}).get("lat"))
                lon = el.get("lon", (el.get("center") or {}).get("lon"))
                if lat is not None:
                    pontos.append((lat, lon, (el.get("tags") or {}).get("name", "")))
            print(f"[{i}/{len(qs)}] {b}: {len(pontos)} pontos do OSM até agora", flush=True)
        except Exception as err:  # noqa: BLE001
            falhados.append(b)
            print(f"[{i}/{len(qs)}] {b}: FALHOU ({err})", flush=True)
        time.sleep(3)
    if len(falhados) > len(qs) // 4:
        print(f"Demasiados quadrados sem OSM ({len(falhados)}): não dá para comparar")
        sys.exit(1)

    CEL = 0.01
    grade = defaultdict(list)
    for p in pontos:
        grade[(math.floor(p[0] / CEL), math.floor(p[1] / CEL))].append(p)

    def vizinhos(lat, lon, r):
        i0, j0 = math.floor(lat / CEL), math.floor(lon / CEL)
        for i in range(i0 - r, i0 + r + 1):
            for j in range(j0 - r, j0 + r + 1):
                yield from grade.get((i, j), ())

    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    por_op = defaultdict(lambda: [0, 0, 0, 0])
    suspeitas = []
    for stop_id, nome, lat, lon, feed in con.execute(
            "SELECT stop_id, stop_name, stop_lat, stop_lon, feed_id FROM stops WHERE stop_lat IS NOT NULL"):
        o = por_op[feed or stop_id.split(":")[0]]
        o[0] += 1
        perto = min((dist(lat, lon, p[0], p[1]) for p in vizinhos(lat, lon, 2)), default=math.inf)
        o[1] += perto <= 30
        o[2] += perto <= 100
        o[3] += perto <= 300
        if perto > 150:
            n = norm(nome)
            if len(n) < 4:
                continue
            igual = min(((dist(lat, lon, p[0], p[1]), p) for p in vizinhos(lat, lon, 3)
                         if norm(p[2]) == n and 200 < dist(lat, lon, p[0], p[1]) < 3000), default=None, key=lambda x: x[0])
            if igual:
                suspeitas.append({"operadora": feed, "stop_id": stop_id, "nome": nome, "lat": lat, "lon": lon,
                                  "nada_a_menos_de_m": round(perto) if perto != math.inf else "",
                                  "osm_mesmo_nome_a_m": round(igual[0]), "osm_lat": igual[1][0], "osm_lon": igual[1][1]})

    # Ao contrário: paragens do OSM sem nenhuma paragem da PAROU a 500 m (zonas sem operadora na PAROU), por quadrado de ~10 km
    nossa = defaultdict(list)
    for la, lo in con.execute("SELECT stop_lat, stop_lon FROM stops WHERE stop_lat IS NOT NULL"):
        nossa[(math.floor(la / CEL), math.floor(lo / CEL))].append((la, lo))
    sem = defaultdict(list)
    for la, lo, nome in pontos:
        i0, j0 = math.floor(la / CEL), math.floor(lo / CEL)
        if not any(dist(la, lo, a, b) <= 500 for i in range(i0 - 1, i0 + 2) for j in range(j0 - 1, j0 + 2)
                   for a, b in nossa.get((i, j), ())):
            sem[(round(la, 1), round(lo, 1))].append(nome)
    zonas_sem = sorted(sem.items(), key=lambda kv: -len(kv[1]))
    with open(os.path.join(saida, "zonas_sem_paragens.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["lat", "lon", "paragens_osm_sem_parou", "exemplos"])
        for (la, lo), nomes in zonas_sem:
            w.writerow([la, lo, len(nomes), "; ".join(sorted({n for n in nomes if n})[:6])])

    linhas = [f"Pontos do OSM: {len(pontos)}  (quadrados sem resposta: {len(falhados)})", "",
              "operadora | paragens | OSM a 30 m | 100 m | 300 m"]
    for op, (t, a, b2, c) in sorted(por_op.items(), key=lambda kv: -kv[1][0]):
        linhas.append(f"{op} | {t} | {100 * a / t:.0f}% | {100 * b2 / t:.0f}% | {100 * c / t:.0f}%")
    conta = defaultdict(int)
    for s in suspeitas:
        conta[s["operadora"]] += 1
    linhas += ["", f"Suspeitas (mesmo nome no OSM longe, nada perto): {len(suspeitas)}",
               ", ".join(f"{k}: {v}" for k, v in sorted(conta.items(), key=lambda kv: -kv[1]))]
    total_sem = sum(len(v) for _, v in zonas_sem)
    linhas += ["", f"Paragens do OSM sem paragem da PAROU a 500 m: {total_sem} de {len(pontos)}",
               "Zonas (~10 km) com mais paragens do OSM sem cobertura:"]
    linhas += [f"  {la},{lo}: {len(n)}  ({'; '.join(sorted({x for x in n if x})[:4])})" for (la, lo), n in zonas_sem[:30]]
    open(os.path.join(saida, "resumo.txt"), "w").write("\n".join(linhas) + "\n")
    suspeitas.sort(key=lambda s: (s["operadora"] or "", s["osm_mesmo_nome_a_m"]))
    with open(os.path.join(saida, "suspeitas.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["operadora", "stop_id", "nome", "lat", "lon", "nada_a_menos_de_m",
                                          "osm_mesmo_nome_a_m", "osm_lat", "osm_lon"])
        w.writeheader()
        w.writerows(suspeitas)
    print("\n".join(linhas))


if __name__ == "__main__":
    main()
