"""Os três elétricos do Porto (linhas 1, 18 e 22 da STCP).

O ficheiro GTFS que a STCP dá (API e portal aberto) só tem os autocarros; o site da STCP tem os elétricos, com as paragens, o traçado e as
horas em cada paragem (https://stcp.pt/pt/linhas/1). Aqui lê-se isso e junta-se ao GTFS da STCP, com os mesmos códigos de paragem.

Pede-se ao site poucas vezes: a leitura fica guardada em fontes/stcp-eletricos.json (cache do Actions) e só se repete passados
DIAS_ENTRE_LEITURAS dias. Se o site falhar usa-se a última boa, e em último caso a cópia do repositório (stcp_eletricos.json).
"""
import csv
import datetime
import io
import json
import os
import time
import urllib.parse
import urllib.request
import zipfile

LINHAS = ("1", "18", "22")
CORES = {"1": "6E9B2E", "18": "EF7D9C", "22": "005CC8"}  # as do site
NOMES = {"1": "Infante - Passeio Alegre", "18": "Carmo - Passeio Alegre", "22": "Carmo - Batalha"}
SITE = "https://stcp.pt/api"
AQUI = os.path.dirname(os.path.abspath(__file__))
GUARDADO = os.path.join("fontes", "stcp-eletricos.json")
RESERVA = os.path.join(AQUI, "stcp_eletricos.json")
DIAS_ENTRE_LEITURAS = 3
DIAS_LIDOS = 35
MAX_IDADE = 60


def _pedir(caminho, tentativas=3):
    erro = None
    for i in range(tentativas):
        try:
            r = urllib.request.Request(f"{SITE}/{caminho}", headers={"User-Agent": "Mozilla/5.0 (compatible; PAROU.PT)", "Accept": "application/json"})
            with urllib.request.urlopen(r, timeout=30) as f:
                return json.loads(f.read())
        except Exception as e:  # noqa: BLE001
            erro = e
            time.sleep(2 * (i + 1))
    raise erro


def _segundos(h):
    a, b, c = (h.split(":") + ["0"])[:3]
    return int(a) * 3600 + int(b) * 60 + int(c)


ESPERA_MAXIMA = 10 * 60


def viagens_do_horario(paragens, horas):
    """Junta as horas de cada paragem em viagens [(paragem, segundos), …]. `horas` = {paragem: [segundos por ordem]}. Um elétrico que está
    numa paragem é o que chega à seguinte pouco depois (o intervalo entre eles é de 20 ou 30 minutos); os que não aparecem na seguinte
    acabam ali (recolhem ao museu, em Massarelos) e os que aparecem a meio começam ali."""
    feitas, andam = [], []
    for p in paragens:
        livres, seguem = sorted(horas[p]), []
        for v in andam:
            t = next((x for x in livres if v[-1][1] <= x <= v[-1][1] + ESPERA_MAXIMA), None)
            if t is None:
                feitas.append(v)
            else:
                livres.remove(t)
                seguem.append(v + [(p, t)])
        andam = sorted(seguem + [[(p, t)] for t in livres], key=lambda v: v[-1][1])
    return sorted((v for v in feitas + andam if len(v) >= 3), key=lambda v: v[0][1])


def ler_do_site(hoje, pedir=_pedir, pausa=0.15):
    out = {"lido": hoje.isoformat(), "linhas": {}}
    for linha in LINHAS:
        dias = {}
        for k in range(DIAS_LIDOS):
            d = (hoje + datetime.timedelta(days=k)).isoformat()
            dias[d] = pedir(f"route/{linha}/services?date={d}").get("active_service_id")
            time.sleep(pausa)
        servicos, sentidos = sorted({s for s in dias.values() if s}), {}
        for s in ("0", "1"):
            ps = pedir(f"route/{linha}/stops/direction?direction_id={s}").get("stops") or []
            if not ps:
                continue  # a 22 é circular: só tem um sentido
            forma = [[round(float(c["lat"]), 6), round(float(c["lng"]), 6)] for c in pedir(f"route/{linha}/shape?direction_id={s}").get("coordinates") or []]
            horarios = {}
            for sid in servicos:
                horas = {}
                for i, p in enumerate(ps):
                    j = pedir(f"stops/{urllib.parse.quote(p['stop_id'])}/schedule?route_id={linha}&service_id={urllib.parse.quote(sid)}&direction_id={s}")
                    horas.setdefault(p["stop_id"], sorted(_segundos(x["departure_time"]) for h in (j.get("schedule") or {}).values() for x in h if str(x.get("direction_id", s)) == s))
                    time.sleep(pausa)
                horarios[sid] = horas
            sentidos[s] = {"paragens": [{"id": p["stop_id"], "nome": p["stop_name"], "lat": round(float(p["stop_lat"]), 6), "lon": round(float(p["stop_lon"]), 6)} for p in ps],
                           "forma": forma, "horas": horarios}
        out["linhas"][linha] = {"nome": NOMES[linha], "cor": CORES[linha], "dias": dias, "sentidos": sentidos}
    return out


def confere(d):
    """A leitura serve? As três linhas, com paragens, traçado e pelo menos dez viagens num dos dias."""
    for linha in LINHAS:
        x = (d.get("linhas") or {}).get(linha) or {}
        if not x.get("sentidos"):
            return f"linha {linha} sem percurso"
        for s, y in x["sentidos"].items():
            for sid in {v for v in x["dias"].values() if v}:
                n = len(viagens_do_horario([p["id"] for p in y["paragens"]], y["horas"].get(sid) or {p["id"]: [] for p in y["paragens"]}))
                if n < 10:
                    return f"linha {linha} sentido {s}: só {n} viagens ({sid})"
    return ""


def obter(hoje, log=print, ler=ler_do_site):
    """Os elétricos: a leitura guardada se for recente, senão o site, senão a última boa, senão a do repositório."""
    guardadas = []
    for f in (GUARDADO, RESERVA):
        try:
            with open(f, encoding="utf-8") as h:
                d = json.load(h)
            guardadas.append(((hoje - datetime.date.fromisoformat(d["lido"])).days, d))
        except (OSError, ValueError, KeyError):
            continue
    guardadas.sort(key=lambda x: x[0])
    if guardadas and guardadas[0][0] < DIAS_ENTRE_LEITURAS:
        return guardadas[0][1]
    try:
        d = ler(hoje)
        mal = confere(d)
        if mal:
            raise ValueError(mal)
        os.makedirs(os.path.dirname(GUARDADO), exist_ok=True)
        with open(GUARDADO + ".novo", "w", encoding="utf-8") as h:
            json.dump(d, h, ensure_ascii=False)
        os.replace(GUARDADO + ".novo", GUARDADO)
        open(os.path.join(os.path.dirname(GUARDADO), ".stcp-eletricos-atualizada"), "w").close()
        log(f"  stcp: elétricos 1, 18 e 22 lidos do site ({hoje})")
        return d
    except Exception as e:  # noqa: BLE001
        if guardadas and guardadas[0][0] <= MAX_IDADE:
            log(f"AVISO: stcp: elétricos por ler no site ({str(e)[:120]}); fica a leitura de há {guardadas[0][0]} dias")
            return guardadas[0][1]
        log(f"AVISO: stcp: elétricos por ler no site ({str(e)[:120]}) e sem leitura recente: ficam de fora")
        return None


def _hora(s):
    return f"{s // 3600:02d}:{s // 60 % 60:02d}:{s % 60:02d}"


def linhas_gtfs(d, hoje, dias=DIAS_LIDOS):
    """As linhas a juntar a cada ficheiro do GTFS: {ficheiro: [dicionário por linha]}."""
    out = {f: [] for f in ("routes.txt", "stops.txt", "trips.txt", "stop_times.txt", "calendar_dates.txt", "shapes.txt")}
    for linha, x in d["linhas"].items():
        out["routes.txt"].append({"route_id": linha, "route_short_name": linha, "route_long_name": x["nome"], "route_type": "0", "route_color": x["cor"], "route_text_color": "FFFFFF"})
        # depois do último dia lido vale o horário desse dia (a leitura repete-se de 3 em 3 dias, isto só conta se o site falhar)
        ultimo, conhecidos = None, x["dias"]
        for k in range(dias):
            dia = hoje + datetime.timedelta(days=k)
            ultimo = conhecidos.get(dia.isoformat(), ultimo if conhecidos and dia.isoformat() > max(conhecidos) else None)
            if ultimo:
                out["calendar_dates.txt"].append({"service_id": f"ELETRICO_{linha}_{ultimo}", "date": dia.strftime("%Y%m%d"), "exception_type": "1"})
        for s, y in x["sentidos"].items():
            forma = f"ELETRICO_{linha}_{s}"
            for i, (la, lo) in enumerate(y["forma"], 1):
                out["shapes.txt"].append({"shape_id": forma, "shape_pt_lat": f"{la:.6f}", "shape_pt_lon": f"{lo:.6f}", "shape_pt_sequence": str(i)})
            nomes = {p["id"]: p["nome"] for p in y["paragens"]}
            out["stops.txt"] += [{"stop_id": p["id"], "stop_name": p["nome"], "stop_lat": str(p["lat"]), "stop_lon": str(p["lon"])} for p in y["paragens"]]
            for sid, horas in y["horas"].items():
                for n, v in enumerate(viagens_do_horario([p["id"] for p in y["paragens"]], horas), 1):
                    t = f"ELETRICO_{linha}_{s}_{sid}_{n}"
                    out["trips.txt"].append({"route_id": linha, "service_id": f"ELETRICO_{linha}_{sid}", "trip_id": t, "trip_headsign": nomes[v[-1][0]], "direction_id": s, "shape_id": forma if y["forma"] else ""})
                    out["stop_times.txt"] += [{"trip_id": t, "arrival_time": _hora(h), "departure_time": _hora(h), "stop_id": p, "stop_sequence": str(i)} for i, (p, h) in enumerate(v, 1)]
    return out


def em_gtfs(d, hoje, ja=()):
    """GTFS (bytes) só com os elétricos, sem os que o ficheiro da STCP já traga (`ja`). None se não sobrar nenhum.

    Entra na base à parte, depois dos autocarros e com serviços próprios (ELETRICO_…). Junto no mesmo ficheiro estragava os autocarros: os
    dias que o calendário da STCP deixa vazios (12 a 22/1/2027) são preenchidos só quando não há viagem nenhuma, e com os elétricos havia."""
    d = {**d, "linhas": {l: x for l, x in d["linhas"].items() if l not in ja}}
    if not d["linhas"]:
        return None
    saida, vistas = io.BytesIO(), set()
    with zipfile.ZipFile(saida, "w", zipfile.ZIP_DEFLATED) as zo:
        for f, rows in linhas_gtfs(d, hoje).items():
            if f == "stops.txt":
                rows = [r for r in rows if not (r["stop_id"] in vistas or vistas.add(r["stop_id"]))]
            b = io.StringIO()
            if rows:
                w = csv.DictWriter(b, list(rows[0]), lineterminator="\n")
                w.writeheader()
                w.writerows(rows)
            zo.writestr(f, b.getvalue())
    return saida.getvalue()


def gravar(conn, d, agora, ingest):
    """Junta os elétricos ao feed «stcp» que acabou de entrar na base. Devolve quantas viagens. As paragens que já lá estão não mudam."""
    ja = {r[0] for r in conn.execute("SELECT route_short_name FROM routes WHERE feed_id = 'stcp'")}
    corpo = em_gtfs(d, agora.date(), ja)
    if not corpo:
        return 0
    antes = conn.execute("SELECT * FROM stops WHERE feed_id = 'stcp'").fetchall()
    n = ingest(conn, "stcp", corpo, agora, preencher_buracos=False)["trips"]
    conn.executemany(f"INSERT OR REPLACE INTO stops VALUES ({', '.join('?' * len(antes[0]))})", antes) if antes else None
    return n


if __name__ == "__main__":
    d = ler_do_site(datetime.date.today())
    print(confere(d) or json.dumps(d, ensure_ascii=False))
