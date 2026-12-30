#!/usr/bin/env python3
"""Horários completos a partir do STePP (IMT), para os operadores que lá registam as partidas do ano em curso.

O registo do Estado tem, por carreira e sentido, as paragens com coordenadas, o tempo de percurso de cada troço e as horas de
partida com a frequência («Dias Úteis, período escolar») e os períodos do ano. Aqui juntam-se as três coisas num GTFS.
  python3 stepp_horarios.py descarregar 113 1178 …     grava stepp/h<operador>.json.gz (também corre no GitHub, ver atualizar)
  python3 stepp_horarios.py gtfs oeste saida.zip
Regra: uma frequência que não se percebe com certeza fica de fora e é contada; nunca se inventa um dia ou uma hora."""
import collections
import datetime
import gzip
import json
import os
import re
import sys
import unicodedata

import stepp

DIAS_GTFS = 45
PAGINA = "https://www.stepp.pt/sigweb/"

# rede: operadores do STePP, agência de cada carreira e cor
REDES = {
    "oeste": {
        "ops": [113], "nome": "Barraqueiro Oeste, Boa Viagem e Mafrense", "pagina": "https://www.barraqueirotransportes.pt/",
        "agencias": [("oeste_bo", "Barraqueiro Oeste"), ("oeste_bv", "Boa Viagem"), ("oeste_mf", "Mafrense")],
        "agencia": lambda cod: "oeste_bv" if len(re.sub(r"\D", "", cod)) <= 2 else "oeste_mf" if cod.startswith("2") else "oeste_bo",
        "cor": lambda cod: "00843D" if len(re.sub(r"\D", "", cod)) <= 2 else "1D4F91" if cod.startswith("2") else "C8102E",
        "autoridade": "OESTE", "minimo": (60, 900),
    },
    "tuviana": {
        "ops": [1178], "nome": "TUViana – Transportes Urbanos de Viana do Castelo", "pagina": "https://www.cm-viana-castelo.pt/",
        "agencias": [("tuviana", "TUViana")], "agencia": lambda cod: "tuviana", "cor": lambda cod: "0B6FA4", "minimo": (8, 150),
    },
}


def sem_acentos(t):
    return "".join(c for c in unicodedata.normalize("NFD", t or "") if unicodedata.category(c) != "Mn").lower()


# ---------------------------------------------------------------------------
# Descarregar
# ---------------------------------------------------------------------------
def descarregar(op):
    """Só as carreiras com partidas deste ano ou do próximo. Devolve (carreiras, partidas)."""
    ano = datetime.date.today().year
    h = [x["attributes"] for x in stepp._todas(6, f"idoperador={op} AND anofrequencia>={ano}", "idservico,idsentido,partida,idfrequencia")]
    ids = sorted({x["idservico"] for x in h})
    r, s, g = [], [], []
    for i in range(0, len(ids), 40):
        w = f"r_id IN ({','.join(map(str, ids[i:i + 40]))})"
        r += [x["attributes"] for x in stepp._todas(3, w, "r_id")]
        s += [{**x["attributes"], "p": x.get("geometry") or {}} for x in stepp._todas(0, w, "r_id,sentido,ordem", "r_id,sentido,ordem,designacao,localidade", True)]
        g += [x["attributes"] for x in stepp._todas(1, w, "r_id,sentido,ordem", "r_id,sentido,ordem,tempopercursomin,tempopercursomed,tempopercursomax,extensao")]
    par, seg = collections.defaultdict(list), collections.defaultdict(dict)
    for x in s:
        par[(x["r_id"], x["sentido"])].append((x["ordem"] or 0, (x["designacao"] or x["localidade"] or "").strip(), round(x["p"].get("y") or 0, 5), round(x["p"].get("x") or 0, 5)))
    for x in g:
        seg[(x["r_id"], x["sentido"])][x["ordem"]] = (x["tempopercursomin"] or 0, x["tempopercursomed"] or 0, x["tempopercursomax"] or 0, x["extensao"] or 0)
    car = []
    for x in r:
        c = {"id": x["r_id"], "cod": (x["codcaroperador"] or "").strip(), "tipo": x["r_type"], "nome": re.sub(r"\s+", " ", x["designacao"] or "").strip(),
             "aut": x.get("autoridade"), "estado": x.get("estadocarreira"), "sentidos": {}}
        for (rid, sent), ps in par.items():
            if rid == x["r_id"]:
                ps = sorted(ps)
                c["sentidos"][sent] = [[*p[1:], *seg[(rid, sent)].get(p[0], (0, 0, 0, 0))] for p in ps]  # tempos até à paragem seguinte
        car.append(c)
    hor = sorted({json.dumps([x["idservico"], x["sentido"], x["partida"][:5], re.sub(r"\s+", " ", x["frequencia"]).strip(), x["anofrequencia"], x["periodoinicial"], x["periodofinal"]], ensure_ascii=False) for x in h if x.get("partida")})
    dados = {"carreiras": car, "horarios": [json.loads(x) for x in hor]}
    os.makedirs(stepp.PASTA, exist_ok=True)
    with open(os.path.join(stepp.PASTA, f"h{op}.json.gz"), "wb") as f:
        f.write(gzip.compress(json.dumps(dados, ensure_ascii=False, separators=(",", ":")).encode(), 9, mtime=0))
    return len(car), len(hor)


def ler(op):
    with gzip.open(os.path.join(stepp.PASTA, f"h{op}.json.gz"), "rt", encoding="utf-8") as f:
        return json.load(f)


# ---------------------------------------------------------------------------
# Frequências
# ---------------------------------------------------------------------------
def ler_frequencia(txt):
    """«Dias Úteis, período escolar» ou «E-2345» -> {"dias": {0..6}, "feriados", "epoca", "sem"}; None se não se perceber."""
    t = sem_acentos(txt)
    # as ligações a outras carreiras e «se tiver passageiros» não mudam os dias
    t = re.sub(r",? ?(?:da|recebe|efectua|efetua) ligacao.*", "", t)
    t = re.sub(r",? ?(?:vai|so vai|passa) a.*passageiros.*", "", t)
    t = re.sub(r",? ?no cruzamento da n8.*", "", t)
    t = re.sub(r",? ?no periodo escolar$", "", t) if "ligacao" in sem_acentos(txt) and not re.search(r"efec?tua-se|so no", sem_acentos(txt)) else t
    m = re.fullmatch(r"\s*(a|e|fe|x)(x[0-9]+)?(?:-(u|s|df|sdf|[2-7]+|26dez))?\s*", t)
    if m:
        ep, fora, dia = m.groups()
        if ep == "x":
            return {"dias": {0, 1, 2, 3, 4}, "feriados": False, "epoca": "ano", "sem": {(12, 26)}} if dia == "26dez" else None
        r = {"dias": {"u": {0, 1, 2, 3, 4}, "s": {5}, "df": {6}, "sdf": {5, 6}, None: {0, 1, 2, 3, 4} if ep == "e" else set(range(7))}.get(dia)
             or {int(x) - 2 for x in dia}, "feriados": dia in ("df", "sdf") or (dia is None and ep == "a"), "epoca": {"a": "ano", "e": "aulas", "fe": "ferias"}[ep], "sem": set()}
        if fora == "x8":
            r["sem_mes"] = 8
        elif fora == "x2431":
            r["sem"] = {(12, 24), (12, 31)}
        elif fora:
            return None
        return r
    dias, fer = set(), False
    if re.search(r"todos os dias|diario|diariamente", t):
        dias, fer = set(range(7)), True
    if "uteis" in t or "util" in t:
        dias |= {0, 1, 2, 3, 4}
    if re.search(r"\bsabados?\b", t):
        dias.add(5)
    if re.search(r"\bdomingos?\b", t):
        dias.add(6)
    if re.search(r"\bferiados?\b", t):
        fer = True
    certos = {int(x) - 2 for x in re.findall(r"\b([2-6])[ªa]+s?\b", t)}
    if certos:
        dias = certos
    if not dias or re.search(r"\bexc|\bmenos\b|\bnao se\b", t):
        return None
    ep = "ferias" if re.search(r"nao escolar|ferias", t) else "aulas" if "escolar" in t else "verao" if "verao" in t else "ano"
    return {"dias": dias, "feriados": fer, "epoca": ep, "sem": set()}


def periodos(ini, fim):
    """Os inícios e os fins vêm soltos e fora de ordem («2026-09-14;2026-01-05»): ordenam-se e juntam-se um a um."""
    a = sorted(x for x in (ini or "").split(";") if x)
    b = sorted(x for x in (fim or "").split(";") if x)
    if len(a) != len(b) or any(x > y for x, y in zip(a, b)):
        return None
    return [(datetime.date.fromisoformat(x), datetime.date.fromisoformat(y)) for x, y in zip(a, b)]


def circula(f, per, ano, d, aulas, feriado):
    if feriado(d):
        if not f["feriados"]:
            return False
    elif d.weekday() not in f["dias"]:
        return False
    if (d.month, d.day) in f["sem"] or f.get("sem_mes") == d.month:
        return False
    if (d.month, d.day) in ((12, 25), (1, 1)) and not f["feriados"]:
        return False
    if per and d.year == ano:  # o próprio registo diz em que datas do ano circula
        return any(a <= d <= b for a, b in per)
    if f["epoca"] == "ano":
        return True
    if f["epoca"] == "verao":  # o período de verão do registo, no ano seguinte
        return any((a.month, a.day) <= (d.month, d.day) <= (b.month, b.day) for a, b in per or [])
    from rodest import em_aulas
    return em_aulas(d, aulas, feriado) == (f["epoca"] == "aulas")


# ---------------------------------------------------------------------------
# GTFS
# ---------------------------------------------------------------------------
def tempos(ps):
    """Minutos desde a partida em cada paragem. Usa o tempo médio do registo; um troço sem tempo, ou impossível (>100 km/h em linha
    reta), leva o que a distância pede a 40 km/h."""
    t, saida = 0.0, [0.0]
    for a, b in zip(ps, ps[1:]):
        km = stepp.metros((a[1], a[2]), (b[1], b[2])) / 1000
        med = a[4] or 0
        if a[3] and med and not (min(a[3], a[5] or med) <= med <= max(a[3], a[5] or med)):  # mínimo e médio trocados no registo
            med = sorted((a[3], med, a[5] or med))[1]
        if km > 0.25 and med * 100 / 60 < km:
            med = max(med, km * 1.25 / 40 * 60)
        t += med
        saida.append(t)
    return saida


def converter(rede, hoje=None, log=print):
    import tuba_barcelos
    c = REDES[rede]
    hoje = hoje or datetime.date.today()
    datas = [hoje + datetime.timedelta(days=n) for n in range(-1, DIAS_GTFS)]
    aulas, feriado = c.get("aulas") or tuba_barcelos.dia_de_aulas, tuba_barcelos.feriado
    m = stepp.Montador(rede, c["agencias"], c["pagina"])
    rel, fora = collections.Counter(), collections.Counter()
    for op in c["ops"]:
        d = ler(op)
        car = {x["id"]: x for x in d["carreiras"] if x["estado"] == "Validado" and (not c.get("autoridade") or x["aut"] == c["autoridade"])
               and (not c.get("so") or x["cod"] in c["so"])}
        ano_max = {}
        for h in d["horarios"]:
            ano_max[h[0]] = max(ano_max.get(h[0], 0), h[4])
        nomes = {}
        for x in sorted(car.values(), key=lambda x: (x["tipo"] != "Base", len(x["nome"]))):
            nomes.setdefault(x["cod"], re.sub(r"\s*\((?:sem|com|só|directa|direta)\b.*$", "", x["nome"], flags=re.I))
        # a mesma partida aparece com várias frequências («Dias Úteis» e «período escolar»): juntam-se os dias
        partidas = collections.defaultdict(set)
        for sid, sent, hora, freq, ano, ini, fim in d["horarios"]:
            if sid not in car or ano != ano_max[sid]:
                continue
            rel["partidas lidas"] += 1
            f, per = ler_frequencia(freq), periodos(ini, fim)
            if not f or (per is None):
                fora[freq if not f else "períodos trocados"] += 1
                continue
            dias = {x for x in datas if circula(f, per, ano, x, aulas, feriado)}
            if dias:
                partidas[(sid, sent, int(hora[:2]) * 60 + int(hora[3:]))] |= dias
        for (sid, sent, t0), dias in sorted(partidas.items(), key=str):
            x = car[sid]
            ps = [p for p in x["sentidos"].get(sent, []) if 36 < p[1] < 43 and -10 < p[2] < -6]
            if len(ps) < 2:
                fora["sem paragens"] += 1
                continue
            tt = tempos(ps)
            par = [(p[0], p[1], p[2], t0 + round(t), True) for p, t in zip(ps, tt)]
            rid = m.linha(x["cod"].replace(" ", ""), x["cod"], nomes[x["cod"]], c["agencia"](x["cod"]), c["cor"](x["cod"]))
            if m.viagem(rid, dias, par, sentido=0 if sent == "Ida" else 1):
                rel["viagens"] += 1
    rel["linhas"], rel["paragens"] = len({t["route_id"] for t in m.trips}), len(m.stops)
    log(f"  {rede}: {dict(rel)}" + (f"; fora: {dict(fora)}" if fora else ""))
    if rel["linhas"] < c["minimo"][0] or rel["viagens"] < c["minimo"][1]:
        raise RuntimeError(f"{rede}: STePP incompleto ({dict(rel)})")
    return m.zip("a partir do registo de carreiras do IMT"), rel, fora


def descarregar_e_converter(rede, log=print, hoje=None):
    """Tenta o registo ao vivo; se não responder, usa a última cópia guardada no repositório."""
    for op in REDES[rede]["ops"]:
        antes = ler(op)
        try:
            if os.environ.get("PAROU_STEPP_COPIA") != "1":
                n, h = descarregar(op)
                if h < 0.7 * len(antes["horarios"]):  # um registo a meio (ou o ano novo ainda por preencher) não substitui o bom
                    raise RuntimeError(f"só {h} partidas (tinha {len(antes['horarios'])})")
        except Exception as e:  # noqa: BLE001
            log(f"  {rede}: STePP {op} ao vivo: {e}; uso a cópia guardada")
            with open(os.path.join(stepp.PASTA, f"h{op}.json.gz"), "wb") as f:
                f.write(gzip.compress(json.dumps(antes, ensure_ascii=False, separators=(",", ":")).encode(), 9, mtime=0))
    return converter(rede, hoje=hoje, log=log)[0]


if __name__ == "__main__":
    if sys.argv[1] == "descarregar":
        for o in sys.argv[2:]:
            print(o, descarregar(int(o)))
    else:
        z, rel, fora = converter(sys.argv[2])
        open(sys.argv[3], "wb").write(z)
