"""Confere as horas que a PAROU mostra com as fontes oficiais de cada operadora (país todo).

Parte 1 (aqui, no GitHub): descarrega o ficheiro de horários de cada operadora pelos mesmos caminhos do construtor
(construir_dados.process_feed, com a gravação na base trocada por uma cópia do ficheiro), escolhe paragens com partidas
nas próximas 2 horas e calcula, com uma leitura própria e independente do GTFS (calendar, calendar_dates, frequencies,
viagens de depois da meia-noite), as horas de partida que lá devem aparecer. Grava tudo em esperado.json.

Parte 2 (no servidor, conferir_no_servidor.py): pede à app as partidas dessas paragens e compara hora a hora.

Uso: python auditoria/conferir_horarios.py <pasta de saída> [minutos até ao início da janela]
"""
import csv
import datetime
import io
import json
import os
import random
import re
import sys
import time
import unicodedata
import urllib.request
import zipfile
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import construir_dados as cd  # noqa: E402

LISBOA = ZoneInfo("Europe/Lisbon")
SAIDA = sys.argv[1] if len(sys.argv) > 1 else "conferir"
INICIO_MIN = int(sys.argv[2]) if len(sys.argv) > 2 else 20
DURACAO_MIN = 120
PARAGENS_POR_OPERADORA = 10
os.makedirs(SAIDA, exist_ok=True)
FICHEIROS = os.path.join(SAIDA, "ficheiros")
os.makedirs(FICHEIROS, exist_ok=True)


def hms(t):
    if not t:
        return None
    try:
        h, m, s = t.strip().split(":")
        return int(h) * 3600 + int(m) * 60 + int(s)
    except ValueError:
        return None


def ler(zf, nome):
    alvo = [n for n in zf.namelist() if os.path.basename(n).lower() == nome]
    if not alvo:
        return
    with zf.open(alvo[0]) as f:
        yield from csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig", errors="replace"))


def servicos_ativos(zf, dia):
    """service_id que correm no dia (date) segundo calendar.txt e calendar_dates.txt.

    Feriados nacionais que o operador não marca: como o construtor da PAROU (de propósito, visto na TUB e no Metro de
    Lisboa a 01/12/2026), vale o horário do domingo mais perto; se o operador acrescentou serviços nesse dia sem tirar
    os dos dias úteis, saem os do calendário semanal que não andam ao domingo."""
    cal = {}
    for r in ler(zf, "calendar.txt"):
        dias = [r.get(k, "0").strip() == "1" for k in ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")]
        cal[r["service_id"]] = (dias, r.get("start_date", ""), r.get("end_date", ""))
    adds, rems = {}, {}
    for r in ler(zf, "calendar_dates.txt"):
        x = r.get("exception_type", "").strip()
        (adds if x == "1" else rems if x == "2" else {}).setdefault(r.get("date", "").strip(), set()).add(r["service_id"])

    def no_dia(d):
        ymd = d.strftime("%Y%m%d")
        on = {sid for sid, (dias, a, b) in cal.items() if a <= ymd <= b and dias[d.weekday()]}
        return (on | adds.get(ymd, set())) - rems.get(ymd, set())

    ymd = dia.strftime("%Y%m%d")
    ativos = no_dia(dia)
    # Ficheiro só com datas (sem calendário semanal): o operador diz dia a dia o que anda, e um feriado sem nada é mesmo sem serviço (a 1/1/2027
    # a AzoresBus, a Mobiave e a TAC davam «0 % certas»; a API delas tem 0 viagens a 25/12 e a 1/1 e horário de domingo a 1/12 e a 8/12)
    if not cd.feriado_nacional(dia) or not any(any(dias) for dias, _, _ in cal.values()):
        return ativos
    if ymd in adds or ymd in rems:
        if adds.get(ymd):
            ativos -= {sid for sid, (dias, a, b) in cal.items() if a <= ymd <= b and dias[dia.weekday()] and not dias[6] and sid not in adds[ymd]}
        return ativos
    wd = dia.weekday()
    seguinte, anterior = (6 - wd) % 7 or 7, -((wd + 1) % 7 or 7)
    for delta in (seguinte, anterior, seguinte + 7, anterior - 7):
        ref = dia + datetime.timedelta(days=delta)
        if ref.weekday() != 6 or cd.feriado_nacional(ref):
            continue
        dom = no_dia(ref)
        if dom:
            return dom
    return ativos


def nome_simples(x):
    """«AV. ALIADOS*» = «AV.ALIADOS»: a STCP escreve o mesmo sítio de várias maneiras."""
    x = unicodedata.normalize("NFD", str(x or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]", "", x)


def esperado_do_gtfs(body, agora):
    """{stop_id: {'deve': [HH:MM...], 'pode': [HH:MM...]}} na janela; 'pode' inclui chegadas ao fim e sem embarque."""
    zf = zipfile.ZipFile(io.BytesIO(cd.unwrap_zip(body)))
    fuso = cd.desvio_de_fuso(zf, agora.date())[0]  # AUTNA (Porto – Vigo): ficheiro na hora de Espanha, app na de Portugal
    hoje = agora.date()
    ontem = hoje - datetime.timedelta(days=1)
    amanha = hoje + datetime.timedelta(days=1)
    agora_s = agora.hour * 3600 + agora.minute * 60 + agora.second
    ini, fim = agora_s + INICIO_MIN * 60, agora_s + (INICIO_MIN + DURACAO_MIN) * 60
    janelas = {}  # service_id -> [(ini, fim, desvio para pôr no dia de hoje)]
    # dia de serviço de ontem (horas depois das 24:00) e de amanhã (janela que passa da meia-noite)
    for dia, desvio in ((hoje, 0), (ontem, 86400), (amanha, -86400)):
        for sid in servicos_ativos(zf, dia):
            janelas.setdefault(sid, []).append((ini + desvio, fim + desvio, desvio))
    viagem_servico = {}
    linha_da_viagem = {}
    destino_da_viagem = {}
    for r in ler(zf, "trips.txt"):
        if r.get("service_id") in janelas:
            destino_da_viagem[r["trip_id"]] = nome_simples(r.get("trip_headsign"))
            viagem_servico[r["trip_id"]] = r["service_id"]
            linha_da_viagem[r["trip_id"]] = r.get("route_id", "")
    freq = {}
    for r in ler(zf, "frequencies.txt"):
        if r.get("trip_id") in viagem_servico:
            freq.setdefault(r["trip_id"], []).append((hms(r["start_time"]), hms(r["end_time"]), int(float(r["headway_secs"]))))
    paragens = {}
    antigos = {}  # UNIR: código antigo da AMP (legacy_ids "KJTOU-prg:aro:446" -> "aro:446"), que é o id na app
    legados = {}  # todos os códigos antigos de cada paragem (Carris Metropolitana: 360005 -> ["060005"])
    for r in ler(zf, "stops.txt"):
        paragens[r["stop_id"]] = r.get("stop_name", "")
        for x in (r.get("legacy_ids") or "").split("|"):
            x = x.strip()
            if x:
                legados.setdefault(r["stop_id"], []).append(x)
            cod = x.split("-", 1)[1] if "-" in x else x
            cod = cod[4:] if cod.startswith("prg:") else cod
            if cod and ":" in cod and r["stop_id"] not in antigos:
                antigos[r["stop_id"]] = cod
    linhas = {r["route_id"]: (r.get("route_short_name") or r.get("route_long_name") or "").strip() for r in ler(zf, "routes.txt")}
    # stop_times: só as viagens que correm; guarda a hora de cada paragem e o último número de ordem de cada viagem
    ultimo = {}
    fim_viagem = {}  # última paragem: quem já está na estação de destino não «apanha» esse autocarro (Carris, Campo Grande)
    primeiro = {}
    linhas_st = []
    sem_hora = set()
    for r in ler(zf, "stop_times.txt"):
        tid = r.get("trip_id")
        if tid not in viagem_servico:
            continue
        seq = int(float(r.get("stop_sequence") or 0))
        t = hms(r.get("departure_time")) or hms(r.get("arrival_time"))
        t = t + fuso if t is not None else None
        if seq > ultimo.get(tid, -1):
            ultimo[tid] = seq
            fim_viagem[tid] = r["stop_id"]
        if t is None:
            sem_hora.add(r["stop_id"])
            continue
        if tid not in primeiro or seq < primeiro[tid][0]:
            primeiro[tid] = (seq, t)
        linhas_st.append((tid, seq, r["stop_id"], t, (r.get("pickup_type") or "0").strip()))
    # a mesma viagem marcada duas vezes seguidas na mesma paragem (parada < 5 min): a app mostra uma só passagem
    visitas = {}
    for tid, seq, stop, t, pickup in linhas_st:
        visitas.setdefault((tid, stop), []).append(t)
    res = {}
    for tid, seq, stop, t, pickup in linhas_st:
        repetida = any(0 < t - x < 300 for x in visitas[(tid, stop)])
        sid = viagem_servico[tid]
        partidas = [t]
        if tid in freq and tid in primeiro:
            off = t - primeiro[tid][1]
            partidas = []
            for a, b, h in freq[tid]:
                if a is None or b is None or h <= 0:
                    continue
                x = a
                while x < b:
                    partidas.append(x + off)
                    x += h
        for p in partidas:
            for a, b, desvio in janelas[sid]:
                # 3 minutos de margem nas pontas: uma partida da app mesmo no fim da janela não conta como «a mais»
                if a - 180 <= p <= b + 180:
                    s = p - desvio
                    hhmm = f"{(s // 3600) % 24:02d}:{(s % 3600) // 60:02d}"
                    d = res.setdefault(stop, {"deve": [], "pode": [], "linhas": {}})
                    d["pode"].append(hhmm)
                    if seq != ultimo.get(tid) and nome_simples(paragens.get(stop)) not in (nome_simples(paragens.get(fim_viagem.get(tid))), destino_da_viagem.get(tid)) and pickup != "1" and not repetida and a <= p <= b:
                        d["deve"].append(hhmm)
                        d["linhas"].setdefault(hhmm, set()).add(linhas.get(linha_da_viagem.get(tid), "?"))
    for stop in list(res):
        if stop in sem_hora:
            del res[stop]  # paragens com horas a adivinhar (interpoladas): a app pode calcular diferente
    return res, paragens, antigos, legados


def ids_cm_da_app():
    """Ids das paragens da Carris Metropolitana como a app os tem (a app constrói-as da API /stops,
    construir_dados.process_carris_metropolitana). None se a API não responder."""
    try:
        _, body = cd.http_get(f"{cd.CM_API}/stops", timeout=180)
        return {str(s["id"]) for s in json.loads(body) if s.get("id") is not None}
    except Exception as err:  # noqa: BLE001
        cd.log(f"  carris_metropolitana: API /stops não respondeu ({str(err)[:120]})")
        return None


def id_cm(stop_id, legados, na_app):
    """O GTFS da CM renumerou paragens (360005, legacy_ids=060005) e a API, de onde vêm as da app, usa os
    números antigos. Escolhe o número que a app conhece; sem a lista da API, prefere o antigo."""
    candidatos = [stop_id] + list(legados.get(stop_id, []))
    if na_app is not None:
        return next((c for c in candidatos if c in na_app), None)
    return (legados.get(stop_id) or [stop_id])[0]


def escolher(res, rng):
    com = [s for s, d in res.items() if len(d["deve"]) >= 1]
    com.sort(key=lambda s: -len(res[s]["deve"]))
    escolhidas = com[:6]
    resto = [s for s in com[6:] if len(res[s]["deve"]) >= 2]
    rng.shuffle(resto)
    escolhidas += resto[: max(0, PARAGENS_POR_OPERADORA - len(escolhidas))]
    return escolhidas


def com_horario_especial(fid, dia):
    """O operador tem hoje um horário que o ficheiro dele não diz (véspera, Natal, Ano Novo): comparar com o ficheiro dava alarmes
    falsos. Essas regras têm testes próprios (test_festivos.py, test_dias_especiais.py)."""
    fid = {"unir": "unirh", "carris_metropolitana": "cmh"}.get(fid, fid)
    ymd, mmdd = dia.strftime("%Y%m%d"), dia.strftime("%m-%d")
    return (any(fid in r["feeds"] and dia.isoformat() in r["dias"] for r in cd.REGRAS_FESTIVOS)
            or mmdd in cd.DIAS_ESPECIAIS_OPERADOR.get(fid, {}) or ymd in cd.JANELAS_ESPECIAIS.get(fid, {})
            or any(mmdd in dias for dias in cd.DIAS_ESPECIAIS_LINHA.get(fid, {}).values()))


def metro_porto_especial(dia):
    """O Metro do Porto publica horários para dias certos num PDF (2/1/2027, 4 a 8/1/2027); a base usa-os (metro_especiais.py) e o GTFS
    dele não os tem: comparar com o GTFS dava 87 % num dia em que estava tudo certo. Sem resposta do site, compara-se na mesma."""
    import metro_especiais as M
    try:
        req = urllib.request.Request(M.PAGINA, headers={"User-Agent": "Mozilla/5.0 (compatible; PAROU/1.0; +https://parou.pt)"})
        with urllib.request.urlopen(req, timeout=30) as r:
            return any(dia in dias for _, _, dias in M.ficheiros_na_pagina(r.read().decode("utf-8", "replace")))
    except Exception:  # noqa: BLE001
        return False


def contar_linhas(body, nome):
    """Linhas de um ficheiro do GTFS (sem o cabeçalho); 0 se não existe."""
    try:
        with zipfile.ZipFile(io.BytesIO(cd.unwrap_zip(body))) as zf:
            alvo = next((n for n in zf.namelist() if n.rsplit("/", 1)[-1] == nome), None)
            return max(0, sum(1 for _ in zf.open(alvo)) - 1) if alvo else 0
    except (zipfile.BadZipFile, OSError):
        return 0


def ficheiros_das_operadoras(agora):
    """Corre o construtor com a gravação trocada: devolve {feed_id: (bytes do GTFS, url, formato)}."""
    capturados = {}
    original = cd.ingest_gtfs

    def apanhar(conn, fid, body, today_dt, **kw):
        capturados[fid] = body
        # as contagens têm de ser verdadeiras: com zeros a porta de segurança (28/12/2026) recusava todos os ficheiros e a
        # conferência ficava com a última reserva de cada operador (cópias antigas: SMTUC, Guimabus, STCP, Metro do Porto)
        return {"routes": 0, "stops": contar_linhas(body, "stops.txt"), "trips": contar_linhas(body, "trips.txt"), "stop_times": 0, "valid_from": None, "valid_until": None,
                "expired": False, "extended": False, "past_end": False, "filled_days": 0, "aliases": {},
                "sem_calendario": 0, "mode": "Autocarro"}

    cd.ingest_gtfs = apanhar
    import sqlite3
    conn = sqlite3.connect(":memory:")
    conn.executescript(cd.SCHEMA_TABLES)
    catalog = cd.load_catalog()
    feeds = []
    for seed in cd.SEED_FEEDS:
        feed = dict(seed)
        mirror = cd.catalog_mirror(catalog, seed.get("mdb", []), seed.get("mdb_exclude"))
        if mirror and not feed.get("mirror"):
            feed["mirror"] = mirror
        feeds.append(feed)
    seed_urls = {f.get("url") for f in cd.SEED_FEEDS if f.get("url")}
    vistos = {f["id"] for f in feeds}
    for feed in cd.discovered_feeds(catalog, seed_urls):
        if feed["id"] not in vistos:
            feeds.append(feed)
            vistos.add(feed["id"])
    hoje_dt = agora.replace(tzinfo=None)
    info = {}
    for feed in feeds:
        t0 = time.time()
        try:
            row = cd.process_feed(conn, feed, hoje_dt, False)
            info[feed["id"]] = {"url": (row or {}).get("url"), "formato": feed.get("formato") or "gtfs",
                                "erro": (row or {}).get("last_error") if feed["id"] not in capturados else None,
                                "s": round(time.time() - t0)}
        except Exception as err:  # noqa: BLE001
            info[feed["id"]] = {"erro": str(err)[:300], "formato": feed.get("formato") or "gtfs"}
    cd.ingest_gtfs = original
    # Carris Metropolitana e UNIR: os horários vêm à parte (o planeador usa estes GTFS)
    for fid, url in (("carris_metropolitana", cd.CM_GTFS), ("unir", cd.UNIR_GTFS)):
        try:
            _, body = cd.http_get(url, timeout=600)
            capturados[fid] = body
            info[fid] = {"url": url, "formato": "gtfs"}
        except Exception as err:  # noqa: BLE001
            info[fid] = {"erro": str(err)[:300], "formato": "gtfs"}
    return capturados, info


def main():
    rng = random.Random(int(time.time()) // 86400)
    t0 = time.time()
    agora0 = datetime.datetime.now(LISBOA)
    capturados, info = ficheiros_das_operadoras(agora0)
    cd.log(f"Ficheiros: {len(capturados)} operadoras em {round(time.time() - t0)} s")
    # a janela conta a partir de agora (depois dos downloads), para a parte 2 correr logo a seguir
    agora = datetime.datetime.now(LISBOA)
    saida = {"gerado": agora.isoformat(), "inicio_min": INICIO_MIN, "duracao_min": DURACAO_MIN, "operadoras": {}}
    cd.ler_festivos(agora.date())
    for fid, body in sorted(capturados.items()):
        if com_horario_especial(fid, agora.date()) or (fid == "metro_porto" and metro_porto_especial(agora.date())):
            saida["operadoras"][fid] = {**info.get(fid, {}), "erro": "hoje tem horário especial, anunciado fora do ficheiro"}
            continue
        try:
            res, nomes, antigos, legados = esperado_do_gtfs(body, agora)
        except Exception as err:  # noqa: BLE001
            saida["operadoras"][fid] = {**info.get(fid, {}), "erro_leitura": str(err)[:300]}
            continue
        if fid == "unir":
            # na app as paragens da UNIR são as da AMP: só as que têm o código antigo
            res = {s: d for s, d in res.items() if s in antigos}
        cm_ids = {}
        if fid == "carris_metropolitana":
            na_app = ids_cm_da_app()
            cm_ids = {s: id_cm(s, legados, na_app) for s in res}
            sem_par = [s for s, v in cm_ids.items() if v is None]
            if sem_par:
                cd.log(f"  carris_metropolitana: {len(sem_par)} paragens do GTFS sem id na API (ex.: {sem_par[:5]})")
            res = {s: d for s, d in res.items() if cm_ids.get(s)}
        escolhidas = escolher(res, rng)

        def id_na_app(s):
            if fid == "carris_metropolitana":
                return f"cm:{cm_ids[s]}"
            if fid == "unir":
                return f"unir:{antigos[s]}"
            return f"{fid}:{s}"
        saida["operadoras"][fid] = {
            **info.get(fid, {}),
            "paragens_com_partidas": len(res),
            "paragens": [{
                "id": id_na_app(s), "nome": nomes.get(s, ""),
                "deve": sorted(set(res[s]["deve"])), "pode": sorted(set(res[s]["pode"])),
                "linhas": {h: sorted(v) for h, v in res[s]["linhas"].items()},
            } for s in escolhidas],
        }
        cd.log(f"  {fid}: {len(res)} paragens com partidas na janela; {len(escolhidas)} escolhidas")
    for fid, i in info.items():
        if fid not in saida["operadoras"]:
            saida["operadoras"][fid] = {**i, "sem_ficheiro": True}
    with open(os.path.join(SAIDA, "esperado.json"), "w", encoding="utf-8") as f:
        json.dump(saida, f, ensure_ascii=False)
    cd.log(f"esperado.json: {len(saida['operadoras'])} operadoras")


if __name__ == "__main__":
    main()
