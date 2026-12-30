"""Avisos com datas («a 31/12 os autocarros acabam às 19h») aplicados a um GTFS já montado.

avisos_datas.json: {rede: [{"fonte": …, "datas": ["2026-12-31", …], "depois": "19:00"}]}: nessas datas não se fazem as viagens que
acabam depois dessa hora; com "nada": true não se faz nenhuma. Datas passadas não fazem nada."""
import collections
import csv
import io
import json
import os
import zipfile

FICHEIRO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "avisos_datas.json")


def aplicar(corpo, rede, avisos=None, log=print):
    if avisos is None:
        with open(FICHEIRO, encoding="utf-8") as f:
            avisos = json.load(f).get(rede, [])
    if not avisos:
        return corpo
    z = zipfile.ZipFile(io.BytesIO(corpo))
    tab = {}
    for n in ("trips.txt", "stop_times.txt", "calendar.txt", "calendar_dates.txt"):
        r = csv.DictReader(io.StringIO(z.read(n).decode("utf-8-sig"))) if n in z.namelist() else None
        tab[n] = (r.fieldnames, list(r)) if r else (None, [])
    fim = {}
    for x in tab["stop_times.txt"][1]:
        fim[x["trip_id"]] = max(fim.get(x["trip_id"], ""), x["arrival_time"].zfill(8))
    cal = {x["service_id"]: x for x in tab["calendar.txt"][1]}
    datas = collections.defaultdict(list)
    for x in tab["calendar_dates.txt"][1]:
        datas[x["service_id"]].append(x)
    novos, cortadas = {}, 0
    for t in tab["trips.txt"][1]:
        fora = {d.replace("-", "") for a in avisos if a.get("nada") or fim.get(t["trip_id"], "") > a["depois"].zfill(5) + ":00" for d in a["datas"]}
        sid = t["service_id"]
        if not fora:
            continue
        ch = (sid, tuple(sorted(fora)))
        if ch not in novos:
            nid = novos[ch] = f"{sid}_av{len(novos) + 1}"
            if sid in cal:
                tab["calendar.txt"][1].append({**cal[sid], "service_id": nid})
            for x in datas[sid]:
                if x["date"] not in fora:
                    tab["calendar_dates.txt"][1].append({**x, "service_id": nid})
            if sid in cal:
                for d in sorted(fora):
                    tab["calendar_dates.txt"][1].append({"service_id": nid, "date": d, "exception_type": "2"})
        t["service_id"] = novos[ch]
        cortadas += 1
    if not cortadas:
        return corpo
    log(f"  {rede}: {cortadas} viagens que não se fazem em datas de aviso")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as s:
        for n in z.namelist():
            if n in ("trips.txt", "calendar.txt", "calendar_dates.txt"):
                continue
            s.writestr(n, z.read(n))
        for n in ("trips.txt", "calendar.txt", "calendar_dates.txt"):
            campos, linhas = tab[n]
            if n == "calendar_dates.txt" and not campos and linhas:
                campos = ["service_id", "date", "exception_type"]
            if campos:
                o = io.StringIO()
                w = csv.DictWriter(o, campos, lineterminator="\n")
                w.writeheader()
                w.writerows(linhas)
                s.writestr(n, o.getvalue())
    return buf.getvalue()
