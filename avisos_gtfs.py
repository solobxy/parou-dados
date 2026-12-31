"""Avisos com datas («a 31/12 os autocarros acabam às 19h») aplicados a um GTFS já montado.

avisos_datas.json: {rede: [{"fonte": …, "datas": ["2026-12-31", …], "depois": "19:00"}]}: nessas datas não se fazem as viagens que
acabam depois dessa hora; com "nada": true não se faz nenhuma; com "linhas": ["1", …] só nessas. Datas passadas não fazem nada."""
import collections
import csv
import io
import json
import os
import re
import unicodedata
import zipfile

FICHEIRO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "avisos_datas.json")


MESES = {m: i + 1 for i, m in enumerate("janeiro fevereiro marco abril maio junho julho agosto setembro outubro novembro dezembro".split())}


def ler_texto(texto, hoje):
    """«Nos dias 24, 25 e 31 de dezembro e 1 de janeiro, todas as circulações terminarão até às 19h00.» -> regra, ou None.
    Só frases destas, inteiras: um texto com exceções («exceto a linha 3») ou sem hora fica para uma pessoa ler."""
    t = unicodedata.normalize("NFD", texto or "").encode("ascii", "ignore").decode().lower()
    t = re.sub(r"\s+", " ", t)
    m = re.search(r"\bn?os? dias? ((?:\d{1,2}(?: de [a-z]+)?(?:, | e )?)+),? (?:todas )?(?:as )?(?:circulacoes|viagens|carreiras) "
                  r"(?:terminam|terminarao|acabam|acabarao) (?:ate )?as (\d{1,2})(?:h|:)(\d{2})?", t)
    if not m or re.search(r"\b(exceto|excecao|salvo|apenas)\b", t):
        return None
    datas, soltos = [], []
    for dia, mes in re.findall(r"(\d{1,2})(?: de ([a-z]+))?", m[1]):
        soltos.append(int(dia))
        if mes:
            if mes not in MESES:
                return None
            for d in soltos:
                try:
                    op = [hoje.replace(year=hoje.year + k, month=MESES[mes], day=d) for k in (-1, 0, 1)]
                except ValueError:
                    return None
                datas.append(min(op, key=lambda x: abs((x - hoje).days)))
            soltos = []
    if soltos or not datas:
        return None
    return {"fonte": texto.strip()[:200], "datas": [d.isoformat() for d in datas], "depois": f"{int(m[2]):02d}:{m[3] or '00'}"}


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
    curto = {}
    if any(a.get("linhas") for a in avisos):
        curto = {x["route_id"]: x.get("route_short_name") for x in csv.DictReader(io.StringIO(z.read("routes.txt").decode("utf-8-sig")))}
    for t in tab["trips.txt"][1]:
        fora = {d.replace("-", "") for a in avisos if not a.get("linhas") or curto.get(t["route_id"]) in a["linhas"] if a.get("nada") or fim.get(t["trip_id"], "") > a["depois"].zfill(5) + ":00" for d in a["datas"]}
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
