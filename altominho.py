#!/usr/bin/env python3
"""Alto Minho: as linhas intermunicipais e municipais que a autoridade de transportes (CIM Alto Minho) publica, um PDF por linha -> GTFS.

https://www.cim-altominho.pt/pt/transportes-publicos/ tem uma página para as linhas intermunicipais e uma por concelho. Cada PDF traz as
paragens à esquerda, as horas em colunas e uma letra por cima de cada uma («a) De Segunda a Sexta-feira, no período escolar»), a versão,
a data e o operador (Courense, Salvador, AV Minho, AV Melgaço, Transcunha, Minho Bus, Barquense, Transdev…).
Doze PDFs são imagens: estão copiados em altominho_imagens.json com o sha256. Coordenadas do STePP, com o OSM e os locais da PAROU a completar.
Juntas a 30/12/2026: Caminha, Cerveira, Valença, Monção, Melgaço e Paredes de Coura não tinham nenhum autocarro local na PAROU."""
import collections
import datetime
import hashlib
import html
import json
import os
import re
import sys
import tempfile
import time
import urllib.parse

import stepp
import stepp_horarios
from barraqueiro_oeste import _get
from rodalentejo import em_linhas, palavras, sequencias
from transdev_pdf import colocar, sem_gralhas

SITE = "https://www.cim-altominho.pt"
RAIZ = "/pt/transportes-publicos/"
PAGINAS = ["linhas-inter-regionais-e-intermunicipais"] + ["linhas-municipais-" + c for c in (
    "arcos-de-valdevez", "caminha", "melgaco", "moncao", "paredes-de-coura", "ponte-da-barca", "ponte-de-lima", "valenca", "viana-do-castelo", "vila-nova-de-cerveira")]
STEPP = [41, 3, 46, 73, 15, 192, 67, 16, 13, 66, 141, 109]
CAIXA = (41.4, 42.2, -8.95, -8.05)
DIAS_GTFS = 45
COR = "0F5BB5"
HORA = re.compile(r"(\d{1,2})[:.h](\d{2})$")
LETRA = re.compile(r"([a-z])\)$")


def minutos(t):
    m = HORA.match(t)
    return int(m.group(1)) * 60 + int(m.group(2)) if m and int(m.group(1)) < 25 and int(m.group(2)) < 60 else None


def dias_da_letra(txt):
    """Lista de regras {"dias", "feriados", "epoca"…} (quase sempre uma); None se não se perceber, [] se os dias não tiverem data certa"""
    t = stepp_horarios.sem_acentos(txt)
    t = re.sub(r"\s*(?:versao|data|operador):?.*$", "", t).strip(" .")
    if re.search(r"de 15 em 15|quinzenal", t):
        return []
    if re.search(r"fora do peri?do escolar so se efetua\w* as segundas e quartas", t):
        return [{"dias": {0, 1, 2, 3, 4}, "feriados": False, "epoca": "aulas", "sem": set()}, {"dias": {0, 2}, "feriados": False, "epoca": "ferias", "sem": set()}]
    t = re.sub(r"fora do peri?i?o?do escolar?|em tempo de ferias escolares|no periodo de ferias escolar(?:es)?", "periodo nao escolar", t)
    t = re.sub(r"(?:somente )?durante o periodo escolar|no periodo escolar|p\.e\. \(ensino.*\)", "periodo escolar", t)
    t = re.sub(r"horarios? realizados? (?:somente )?(?:em )?|realizado em |, durante todo o ano|\bso as? |^as? |\btodas as |\bde feira em .*?(?=,|$)|\ba (?=[2-6]ªs)|(?<=,) as ", " ", t)
    t = re.sub(r"\bde (?=segundas?,)|exeto mes|exceto o mes|exeto o mes", lambda m: "" if m.group(0).startswith("de") else "exceto mes", t)
    sem = {(12, 24), (12, 31)} if "24 e 31" in t else set()
    dois = "julho e agosto" in t
    t = re.sub(r",? ?(?:e )?24 e 31 (?:de )?dezembro|exc?ep?to julho e agosto", "", t)
    t = re.sub(r"\(nao se realiza na 3ª feira de carnaval,?\)?", ", 3ª feira de carnaval", t)
    if "carnaval" in t and not re.search(r"exc?ep?to", t):
        t = "exceto " + t
    if not re.search(r"\b(?:segunda|terca|quarta|quinta|sexta|sabado|domingo)s?\b|\b[2-6] ?ª|uteis|diari|todos os dias", re.sub(r"exc?ep?to.*", "", t)):
        t = "dias uteis " + t  # «durante o período escolar»: sem dizer os dias, são os úteis
    r = stepp_horarios.ler_frequencia(t.strip(" ,."))
    if r is None:
        return None
    if r["dias"] == set(range(7)):  # «durante o período escolar», «exceto feriados»: sem dizer os dias, são os úteis
        r["dias"] = {0, 1, 2, 3, 4}
    r["feriados"] = False
    r["sem"] = set(r["sem"]) | sem
    if dois:
        r["sem_meses"] = {7, 8}
    return [r]


def ler_pdf(pdf):
    """{"operador", "data", "legenda": {letra: texto}, "tabelas": [{"cods": [...], "linhas": [[paragem, hora|"-"…]]}]}"""
    ls = em_linhas(palavras(pdf))
    texto = "\n".join(li["txt"] for li in ls)
    op, data = re.search(r"Operador(?:es)?:\s*(.+)", texto), re.search(r"Data:\s*(\d{4}-\d{2}-\d{2})", texto)
    leg, atual = {}, None
    # a legenda pode estar à direita das horas, na mesma linha: separa-se
    partidas = []
    for li in ls:
        ps = li["p"]
        c = next((k for k, p in enumerate(ps) if re.match(r"(?:Versão|Data|Operador(?:es)?):", p[5]) or (
            LETRA.match(p[5].lower()) and k + 1 < len(ps) and re.match(r"^\w{2,}", ps[k + 1][5]) and minutos(ps[k + 1][5]) is None and not LETRA.match(ps[k + 1][5].lower())
            and not any(minutos(q[5]) is not None for q in ps[k + 1:]))), None)
        if c:
            partidas.append({**li, "p": ps[:c]})
            partidas.append({**li, "p": ps[c:]})
        else:
            partidas.append(li)
    ls = partidas
    for li in ls:
        ps = [p[5] for p in li["p"]]
        # a legenda é «a) texto»; as letras das colunas vêm sozinhas ou antes de horas
        for k, p in enumerate(ps):
            m = LETRA.match(p.lower())
            if m and k + 1 < len(ps) and not LETRA.match(ps[k + 1].lower()) and not any(minutos(x) is not None for x in ps):
                leg[m.group(1)] = " ".join(ps[k + 1:])
                atual = m.group(1)
                break
        else:
            if atual and ps and not any(minutos(x) is not None for x in ps) and re.match(r"^[a-zà-ú]", ps[0]):
                leg[atual] += " " + " ".join(ps)
            else:
                atual = None
    tabelas, letras, abertas, ordem = [], [], {}, []
    for li in ls:
        ps = li["p"]
        so_letras = [(LETRA.match(p[5].lower()).group(1), (p[1] + p[3]) / 2) for p in ps if LETRA.match(p[5].lower())]
        hs = [p for p in ps if minutos(p[5]) is not None]
        if so_letras and not hs and len(so_letras) == len(ps):
            letras, abertas = so_letras, {}
            ordem.append(letras)
            continue
        if not hs:
            if abertas and len(ps) and any(re.search(r"[A-Za-z]{3}", p[5]) for p in ps):
                abertas = {}
            continue
        # «nome hora hora nome hora»: cada nome começa um lado
        lados, nome, dentro = [], [], []
        for k, p in enumerate(ps):
            traco = p[5] in ("-", "–", "x", "X", "—")
            if minutos(p[5]) is not None or (traco and (dentro or (nome and k + 1 < len(ps) and (minutos(ps[k + 1][5]) is not None or (p[5] in "xX" and ps[k + 1][5] in "xX"))))):
                dentro.append(p)
            elif LETRA.match(p[5].lower()):
                letras = [(LETRA.match(p[5].lower()).group(1), None)]
                abertas = {}
            else:
                if dentro:
                    lados.append((nome, dentro))
                    nome, dentro = [], []
                nome.append(p)
        lados.append((nome, dentro))
        for k, (nm, ds) in enumerate(lados):
            if not nm or not ds:
                continue
            t = abertas.get(k)
            if t is None:
                t = abertas[k] = {"xs": [], "l": [], "letras": list(letras)}
                tabelas.append(t)
                ordem.append(t)
            t["l"].append((" ".join(p[5] for p in nm), [((p[1] + p[3]) / 2, p[5]) for p in ds]))
    # em Viana do Castelo as letras vêm por baixo de cada tabela: a primeira tabela não tem nenhuma por cima
    if ordem and isinstance(ordem[0], dict) and any(isinstance(x, list) for x in ordem):
        for k, x in enumerate(ordem):
            if isinstance(x, dict):
                x["letras"] = next((y for y in ordem[k + 1:] if isinstance(y, list)), [])
    if not any(isinstance(x, list) for x in ordem) and not leg:
        m = re.search(r"Horários? realizados? em dias úteis|Segunda a sexta-feira", texto, re.I)
        if m:
            leg[""] = m.group(0)
    if not leg and any(x for x in ordem if isinstance(x, list)):
        m = re.search(r"\b[a-z]\)\s*((?:De )?Segunda a sexta-feira[^\n]*|Dias úteis[^\n]*)", texto, re.I)
        if m:
            leg["a"] = m.group(1)
    saida = []
    for t in tabelas:
        xs = []
        for _, ds in t["l"]:
            for x, _ in ds:
                if not any(abs(x - y) < 12 for y in xs):
                    xs.append(x)
        xs.sort()
        cods = []
        for x in xs:
            # «a) b)» por cima da mesma coluna: valem as duas
            meus = [c for c, y in t["letras"] if y is not None and abs(y - x) == min(abs(y - z) for z in xs) and abs(y - x) < 45]
            cods.append("".join(meus) or (t["letras"][0][0] if len({c for c, _ in t["letras"]}) == 1 else None))
        linhas = []
        for nome, ds in t["l"]:
            v = ["-"] * len(xs)
            for x, h in ds:
                v[min(range(len(xs)), key=lambda i: abs(xs[i] - x))] = h if minutos(h) is not None else "-"
            linhas.append([nome, *v])
        if len(linhas) > 1:
            saida.append({"cods": cods, "linhas": linhas})
    return {"operador": op.group(1).strip() if op else "", "data": data.group(1) if data else "", "legenda": leg, "tabelas": saida}


def viagens(doc):
    """[{"regras", "paragens", "sentido", "fora"}], [avisos]"""
    r, avisos, primeira = [], [], None
    for t in doc["tabelas"]:
        for c, cod in enumerate(t["cods"]):
            par = [(x[0], minutos(x[c + 1])) for x in t["linhas"] if minutos(x[c + 1]) is not None]
            if len(par) < 2:
                continue
            par = sem_gralhas(par)
            if par is None:
                avisos.append(f"horas a descer ({t['linhas'][0][0]}, coluna {c + 1})")
                continue
            textos = [doc["legenda"].get(x) for x in cod] if cod else [doc["legenda"].get("") or (next(iter(doc["legenda"].values())) if len(doc["legenda"]) == 1 else None)]
            regras, txt = [], " + ".join(str(x) for x in textos)
            for x in textos:
                q = dias_da_letra(x) if x else None
                if q is None:
                    regras = None
                    break
                regras += q
            if regras is None:
                avisos.append(f"dias por perceber: {cod}) {txt}")
                continue
            if not regras:
                avisos.append(f"dia sem data: {txt}")
                continue
            primeira = primeira or [n for n, _ in par]
            ps = [primeira.index(n) for n, _ in par if n in primeira]
            r.append({"regras": regras, "paragens": par, "fora": [x[0] for x in t["linhas"] if x[c + 1] == "-"],
                      "sentido": 0 if sum(1 if b > a else -1 for a, b in zip(ps, ps[1:])) >= 0 else 1})
    return r, avisos


def nome_da_linha(n):
    n = re.sub(r"\s*[–-]\s+|\s+[–-]\s*", " – ", re.sub(r"\s+", " ", n)).strip(" –")
    return re.sub(r"\bC\.?c\.?t\b\.?", "CCT", stepp.nome_bonito(n.upper())) if n == n.upper() else n


def ligacoes():
    r, vistas = [], set()
    for p in PAGINAS:
        h = _get(f"{SITE}{RAIZ}{p}/").decode("utf-8", "replace")
        for a, b in re.findall(r'<a[^>]+href="([^"]+\.pdf[^"]*)"[^>]*>([\s\S]*?)</a>', h[h.find("<h1"):]):
            n = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.unescape(b))).strip()
            u = html.unescape(a)
            if n and u not in vistas and not re.search(r"(?i)tarif|regulamento|relat", n):  # uma ligação sem texto é a versão antiga de um PDF
                vistas.add(u)
                r.append((p, n, urllib.parse.quote(urllib.parse.urljoin(SITE, u), safe=":/%?=&")))
        time.sleep(0.5)
    return r


def descarregar(pasta, log=print):
    fs = []
    for k, (p, n, u) in enumerate(ligacoes()):
        try:
            time.sleep(0.4)
            b = _get(u)
            if b.lstrip()[:5] != b"%PDF-":
                raise ValueError("não é um PDF")
            f = os.path.join(pasta, f"{k}.pdf")
            with open(f, "wb") as fh:
                fh.write(b)
            fs.append((p, n, f))
        except Exception as e:  # noqa: BLE001
            log(f"  alto minho: {n}: {e}")
    return fs


def converter(fs, hoje=None, log=print, lugares=None, locais=None):
    import tuba_barcelos
    from rodest import em_aulas
    hoje = hoje or datetime.date.today()
    datas = [hoje + datetime.timedelta(days=n) for n in range(-1, DIAS_GTFS)]
    aulas, feriado = tuba_barcelos.dia_de_aulas, tuba_barcelos.feriado
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "altominho_imagens.json"), encoding="utf-8") as f:
        imagens = {x["sha256"]: x for x in json.load(f)["folhetos"].values()}
    a, b, lo, hi = CAIXA
    seqs = [x for x in sequencias([o for o in STEPP if os.path.exists(os.path.join(stepp.PASTA, f"{o}.json.gz"))]) if any(a < p[1] < b and lo < p[2] < hi for p in x[5])]
    indice = stepp.Indice([x[5] for x in seqs], lugares if lugares is not None else stepp.lugares_osm(), locais if locais is not None else stepp.locais_parou(), CAIXA)
    m = stepp.Montador("am", [("alto_minho", "Alto Minho (CIM Alto Minho)")], SITE + RAIZ)
    rel, problemas = collections.Counter(), []
    for k, (pag, nome, f) in enumerate(fs):
        if DA_TRANSDEV.search(stepp_horarios.sem_acentos(nome)):
            continue
        with open(f, "rb") as fh:
            sha = hashlib.sha256(fh.read()).hexdigest()
        try:
            doc = imagens.get(sha) or ler_pdf(f)
        except Exception as e:  # noqa: BLE001
            problemas.append((nome, "PDF não lido", repr(e)[:90]))
            continue
        if "Viação do Minho" in doc["operador"] and "a" not in doc["legenda"]:  # a Castelo do Neiva tem «a)» em todas as colunas e falta a nota; nas outras linhas da empresa diz isto
            doc["legenda"]["a"] = "Segunda a sexta-feira, exceto feriados."
        vs, av = viagens(doc)
        problemas += [(nome, x) for x in av]
        if not vs:
            if not av:
                problemas.append((nome, "sem horas (imagem por copiar?)"))
            continue
        rel["PDFs"] += 1
        cache, cod = {}, re.sub(r"[^a-z0-9]+", "_", stepp_horarios.sem_acentos(nome)).strip("_")[:60]
        for v in vs:
            rel["lidas"] += 1
            dias = sorted({d for d in datas for q in v["regras"] if stepp_horarios.circula(q, None, 0, d, aulas, feriado) and not (q.get("sem_meses") and d.month in q["sem_meses"])
                           and (q["epoca"] == "ano" or em_aulas(d, aulas, feriado) == (q["epoca"] == "aulas"))})
            if "Viação do Minho" in doc["operador"]:
                uteis = any(q["dias"] >= {0, 1, 2, 3, 4} and q["epoca"] != "aulas" for q in v["regras"])
                dias = sorted(aviso_avminho(v["paragens"], dias, uteis) & set(datas))
            if not dias:
                rel["fora da época"] += 1
                continue
            ps = colocar(v, seqs, [], indice, cache, rel, problemas, nome)
            if not ps:
                rel["fora"] += 1
                continue
            op = re.sub(r",? ?(?:Sociedade Unipesso.*|Lda\.?|S\.A\.)$", "", doc["operador"]).strip()
            rid = m.linha(cod, CURTOS.get(pag.replace("linhas-municipais-", ""), "INT"), nome_da_linha(nome) + (f" ({op})" if op else ""), "alto_minho", COR)
            if m.viagem(rid, dias, ps, destino=v["paragens"][-1][0], sentido=v["sentido"]):
                rel["viagens"] += 1
    rel["linhas"], rel["paragens"] = len({t["route_id"] for t in m.trips}), len(m.stops)
    log(f"  alto minho: {dict(rel)}")
    return m.zip("a partir dos horários publicados pela CIM Alto Minho"), rel, problemas


# estas linhas estão no site da Transdev com horários mais novos (2026): vêm de transdev_pdf.py
DA_TRANSDEV = re.compile(r"^cadem|^gondufe|^freixo \(por rebordoes|^labruja|^mato \(por|^ponte de lima . paredes de coura")

# AV Minho, «Horários Natal e Ano Novo» (21/12/2026): a 24 e 31/12 fazem-se todos os horários, exceto estes (origem, destino, partida)
AVM_DATAS = {"2026-12-24", "2026-12-31"}
AVM_CORTES = [("forjaes", "viana", "18:00"), ("viana", "forjaes", "18:40"), ("corredouras", "viana", "17:55"), ("viana", "corredouras", "18:35"), ("portela", "viana", "17:05"),
              ("viana", "portela", "18:30"), ("fragoso", "viana", "17:45"), ("viana", "fragoso", "18:30"), ("viana", "ponte de lima", "18:30"), ("viana", "ponte de lima", "19:30"),
              ("ponte de lima", "viana", "18:30"), ("ponte de lima", "viana", "19:30"), ("neiva", "viana", "18:00"), ("neiva", "viana", "19:00"), ("viana", "neiva", "18:30"),
              ("viana", "neiva", "19:30"), ("vilar do monte", "ponte de lima", "17:40"), ("ponte de lima", "vilar do monte", "18:30"), ("estoraos", "ponte de lima", "17:40"),
              ("ponte de lima", "estoraos", "18:30")]


def aviso_avminho(par, dias, uteis):
    """Dias em que a viagem anda, com o aviso de Natal da AV Minho aplicado; uteis: a viagem é de dias úteis (e não só de aulas)"""
    a, b, h = stepp_horarios.sem_acentos(par[0][0]), stepp_horarios.sem_acentos(par[-1][0]), f"{par[0][1] // 60:02d}:{par[0][1] % 60:02d}"
    corta = any(x in a and y in b and h == z for x, y, z in AVM_CORTES)
    r = {d for d in dias if d.isoformat() not in AVM_DATAS}
    return r if corta or not uteis else r | {datetime.date.fromisoformat(x) for x in AVM_DATAS}


CURTOS = {"arcos-de-valdevez": "AVV", "caminha": "CMN", "melgaco": "MLG", "moncao": "MNC", "paredes-de-coura": "PCR", "ponte-da-barca": "PTB", "ponte-de-lima": "PTL",
          "valenca": "VLN", "viana-do-castelo": "VCT", "vila-nova-de-cerveira": "VNC"}


def descarregar_e_converter(log=print, hoje=None):
    with tempfile.TemporaryDirectory() as pasta:
        z, rel, pr = converter(descarregar(pasta, log=log), hoje=hoje, log=log)
    c = collections.Counter(p[1].split(":")[0] for p in pr)
    if c:
        log(f"  alto minho: por resolver {dict(c)}")
    if rel["linhas"] < 65 or rel["viagens"] < 250:
        raise RuntimeError(f"Alto Minho: horário incompleto ({dict(rel)})")
    return z


if __name__ == "__main__" and sys.argv[1] == "gtfs":
    # python altominho.py gtfs <pasta com fich.json> saida.zip [lugares-osm.json]
    d = json.load(open(os.path.join(sys.argv[2], "fich.json"), encoding="utf-8"))
    z, rel, pr = converter([(x[0][0], x[0][1], os.path.join(sys.argv[2], f)) for f, x in d.items() if x[0][1]], lugares=json.load(open(sys.argv[4])) if len(sys.argv) > 4 else None)
    open(sys.argv[3], "wb").write(z)
    for x in pr:
        print("  ", x)
