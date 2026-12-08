"""Confere, no servidor, as horas «a chegar» da app com as das próprias operadoras, onde há tempo real oficial:
STCP (API oficial), Carris Metropolitana (API v2) e UNIR (horários da AMP, a fonte das partidas da app).

Para cada paragem escolhida (as com mais linhas), cada chegada da operadora nos próximos 45 minutos é procurada na app
(mesma linha, hora mais próxima). Diz a diferença em minutos e se a app a mostra como tempo real ou como horário.
Uso: python3 conferir_tempo_real.py
"""
import datetime
import json
import random
import sqlite3
import statistics
import time
import urllib.request
from zoneinfo import ZoneInfo

BASE = "http://127.0.0.1:3000"
LIS = ZoneInfo("Europe/Lisbon")
env = {}
try:
    for linha in open("/etc/parou.env", encoding="utf-8"):
        if "=" in linha:
            k, v = linha.strip().split("=", 1)
            env[k] = v
except OSError:
    pass


def get(url, headers=None, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": "PAROU.PT/conferir (+https://parou.pt)", **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        t = r.read().decode("utf-8", "replace")
    j = json.loads(t)
    if isinstance(j, str):
        j = json.loads(j)
    return j


def app(stop):
    j = get(f"{BASE}/api/stops/{urllib.request.quote(stop, safe=':')}/departures?n=25", timeout=40)
    agora = datetime.datetime.now(LIS)
    out = []
    for d in j.get("departures") or []:
        t = d.get("actual_time") or d.get("scheduled_time")
        if not t:
            continue
        h, m = map(int, t.split(":"))
        x = agora.replace(hour=h, minute=m, second=0, microsecond=0)
        if (x - agora).total_seconds() < -6 * 3600:
            x += datetime.timedelta(days=1)
        out.append({"linha": str(d.get("line_code") or "").strip().upper(), "quando": x, "estado": d.get("state") or "", "atraso": d.get("delay_minutes")})
    return out


db = sqlite3.connect("file:/var/lib/parou/gtfs.db?mode=ro", uri=True)


def mais_linhas(feed, n=40):
    """Paragens com mais partidas (as mais movimentadas), pelos ids da app."""
    if feed == "unir":
        return [r[0] for r in db.execute(
            "SELECT stop_id FROM stop_routes WHERE feed_id = 'unir' GROUP BY stop_id ORDER BY COUNT(DISTINCT route_id) DESC LIMIT ?", (n,))]
    pref = {"stcp": "stcp:", "carris_metropolitana": "cmh:"}[feed]
    fim = pref[:-1] + ";"
    ids = [r[0] for r in db.execute(
        "SELECT stop_id FROM stop_times WHERE stop_id >= ? AND stop_id < ? GROUP BY stop_id ORDER BY COUNT(*) DESC LIMIT ?", (pref, fim, n))]
    return ["cm:" + i[4:] for i in ids] if feed == "carris_metropolitana" else ids


def oficial_stcp(stop):
    cod = stop.split(":", 1)[1]
    j = get(f"https://api.stcp.pt:8443/v1/real/tempos/{urllib.request.quote(cod)}",
            {"X-App-Id": env.get("STCP_APP_ID", ""), "X-Api-Key": env.get("STCP_API_KEY", ""), "Accept": "application/json"})
    out = []
    for a in j if isinstance(j, list) else []:
        if "no" in str(a.get("schedule_relationship", "")).lower() and "data" in str(a.get("schedule_relationship", "")).lower():
            continue
        try:
            q = datetime.datetime.fromisoformat(str(a.get("real_time_arrival_time")).replace("Z", "+00:00")).astimezone(LIS)
        except ValueError:
            continue
        linha = str(a.get("route_id") or "").strip().upper()
        out.append({"linha": linha, "quando": q, "gps": a.get("latitude") is not None})
    return out


def oficial_cm(stop):
    cod = stop.split(":", 1)[1]
    j = get(f"https://api.carrismetropolitana.pt/v2/arrivals/by_stop/{urllib.request.quote(cod)}")
    out = []
    for a in j if isinstance(j, list) else []:
        e = a.get("estimated_arrival_unix") or a.get("scheduled_arrival_unix")
        if not e:
            continue
        out.append({"linha": str(a.get("line_id") or "").strip().upper(), "quando": datetime.datetime.fromtimestamp(int(e), LIS),
                    "gps": bool(a.get("estimated_arrival_unix"))})
    return out


def oficial_unir(stop):
    cod = stop.split(":", 1)[1]
    dia = datetime.datetime.now(LIS).strftime("%Y-%m-%d")
    j = get(f"https://paragens.amp.pt/acarto2/get_horarios_prg?dia={dia}&id={urllib.request.quote(cod)}")
    agora = datetime.datetime.now(LIS)
    out = []
    for h in (j or {}).get("horarios") or []:
        try:
            x = agora.replace(hour=int(h.get("hora")) % 24, minute=int(h.get("minuto")), second=0, microsecond=0)
        except (TypeError, ValueError):
            continue
        out.append({"linha": str(h.get("linha") or "").strip().upper(), "quando": x, "gps": False})
    return out


def comparar(nome, feed, oficial, quantas=10):
    candidatas = mais_linhas(feed)[:25]
    random.Random(int(time.time()) // 3600).shuffle(candidatas)
    difs, faltam, vazias, sem_fonte, linhas_txt = [], [], [], 0, []
    feitas = 0
    tempo_real_app = 0
    for stop in candidatas:
        if feitas >= quantas:
            break
        try:
            of = oficial(stop)
        except Exception as e:  # noqa: BLE001
            sem_fonte += 1
            if sem_fonte <= 2:
                print(f"   {stop}: a operadora não respondeu ({str(e)[:120]})")
            continue
        agora = datetime.datetime.now(LIS)
        of = [a for a in of if -60 <= (a["quando"] - agora).total_seconds() <= 45 * 60]
        if not of:
            continue
        feitas += 1
        try:
            ap = app(stop)
        except Exception:  # noqa: BLE001
            ap = []
        time.sleep(0.3)
        if not ap:
            vazias.append(f"{stop}: a operadora tem {len(of)} chegadas nos próximos 45 min, a app não mostra nenhuma")
            continue
        for a in of:
            mesmas = [p for p in ap if p["linha"] == a["linha"]]
            if not mesmas:
                faltam.append(f"{stop} linha {a['linha']} às {a['quando']:%H:%M}")
                continue
            p = min(mesmas, key=lambda p: abs((p["quando"] - a["quando"]).total_seconds()))
            d = (p["quando"] - a["quando"]).total_seconds() / 60
            if abs(d) > 30:
                faltam.append(f"{stop} linha {a['linha']} às {a['quando']:%H:%M} (a app mais perto: {p['quando']:%H:%M})")
                continue
            difs.append(d)
            if p["estado"] and "program" not in p["estado"].lower():
                tempo_real_app += 1
            if abs(d) >= 3:
                linhas_txt.append(f"{stop} linha {a['linha']}: operadora {a['quando']:%H:%M}, app {p['quando']:%H:%M} ({p['estado']}) → {d:+.0f} min")
    print(f"\n== {nome}: {feitas} paragens, {len(difs)} chegadas comparadas")
    if difs:
        dentro = sum(1 for d in difs if abs(d) <= 2)
        print(f"   diferença mediana {statistics.median([abs(d) for d in difs]):.1f} min · {100 * dentro / len(difs):.0f}% a ±2 min"
              f" · na app {tempo_real_app}/{len(difs)} em tempo real")
    for t in linhas_txt[:10]:
        print("   >2 min:", t)
    for t in faltam[:10]:
        print("   falta na app:", t)
    for t in vazias[:10]:
        print("   paragem vazia:", t)
    if sem_fonte:
        print(f"   ({sem_fonte} paragens sem resposta da operadora)")
    return {"nome": nome, "paragens": feitas, "comparadas": len(difs), "dentro_2min": sum(1 for d in difs if abs(d) <= 2),
            "faltam": len(faltam), "vazias": len(vazias)}


print(f"Tempo real · {datetime.datetime.now(LIS):%Y-%m-%d %H:%M} (Lisboa)")
r = []
if env.get("STCP_APP_ID"):
    r.append(comparar("STCP (API oficial)", "stcp", oficial_stcp))
r.append(comparar("Carris Metropolitana (API)", "carris_metropolitana", oficial_cm))
r.append(comparar("UNIR (horários da AMP)", "unir", oficial_unir))
json.dump(r, open("tempo_real.json", "w"), ensure_ascii=False)
