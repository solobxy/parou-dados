#!/usr/bin/env python3
"""
AzoresBus (São Miguel, Açores): horários da API pública do operador -> GTFS
==========================================================================

Desde 1 de setembro de 2026 todas as carreiras de São Miguel são da AzoresBus (Vale do Ave Açores). O operador não
publica GTFS: o site tem um PDF por linha (https://azoresbus.pt/Schedule) e o mapa «Percursos e paragens»
(https://tracking.elevensystems.pt/azb) lê uma API pública (https://azb.elevensystems.pt/api) com:
  - /stops                                  todas as paragens, com coordenadas;
  - /routes?active=true&passengerInfo=true  as linhas (número, nome, cor);
  - /routes/<id>/journeys?day=AAAA-MM-DD    as viagens de cada linha nesse dia (dias úteis, sábados, domingos e
                                            feriados já resolvidos pelo operador);
  - /routes/<id>/journeys/<viagem>          horas em cada paragem e o desenho do percurso.

Este módulo pede as viagens dos próximos dias e monta um GTFS (uma viagem por viagem do operador, com os dias em que
circula em calendar_dates). Corre todos os dias no construtor, por isso as mudanças de horário entram sozinhas.
Fuso: as horas são as dos Açores; a app conta-as em Atlantic/Azores pelas coordenadas (getFeedTimezone).

Só usa a biblioteca padrão.
Uso (ensaio): python azoresbus.py saida.zip [dias]
"""

import concurrent.futures
import csv
import datetime
import io
import json
import os
import re
import sys
import time
import urllib.request
import zipfile

import avisos_gtfs

API = "https://azb.elevensystems.pt/api"
PAGINA = "https://azoresbus.pt/Schedule"
UA = "PAROU.PT/1.0 (horarios de transportes; +https://parou.pt)"
AGENCIA = {"agency_id": "azoresbus", "agency_name": "AzoresBus", "agency_url": "https://azoresbus.pt",
           "agency_timezone": "Atlantic/Azores", "agency_lang": "pt"}

# Redes com o mesmo sistema (Eleven Systems): mapa «Percursos e paragens» público em tracking.elevensystems.pt/<mapa>
REDES = {
    "azoresbus": {"api": API, "mapa": "azb", "prefixo": "azb", "pagina": PAGINA, "nome": "AzoresBus", "cor": "2D59A9",
                  "agencia": AGENCIA},
    # Mobiave (Famalicão, Santo Tirso e Trofa, Transdev): o GTFS aberto (ubiwhere) parou em 31/12/2025; a API do mapa
    # tem as linhas e os horários em vigor
    "mobiave": {"api": "https://mave.elevensystems.pt/api", "mapa": "mave", "prefixo": "mave",
                "pagina": "https://mobiave.pt/Schedule", "nome": "Mobiave", "cor": "F04163",
                "agencia": {"agency_id": "mobiave", "agency_name": "Mobiave", "agency_url": "https://mobiave.pt",
                            "agency_timezone": "Europe/Lisbon", "agency_lang": "pt"}},
    # UTC Pico (Açores): o mapa está noutro endereço (pico.elevensystems.pt/tracking); tem também os horários de verão
    # que não estão nos PDFs
    "utc_pico": {"api": "https://pico.elevensystems.pt/api", "referer": "https://pico.elevensystems.pt/tracking",
                 "prefixo": "utcp", "pagina": "https://www.utcpico.pt/Schedule", "nome": "UTC Pico", "cor": "00335C",
                 "agencia": {"agency_id": "utc_pico", "agency_name": "UTC Pico", "agency_url": "https://www.utcpico.pt",
                             "agency_timezone": "Atlantic/Azores", "agency_lang": "pt"}},
    # TSM (Santa Maria, Açores): o mesmo mapa público (tracking.elevensystems.pt/tsm)
    "tsm": {"api": "https://tsm.elevensystems.pt/api", "mapa": "tsm", "prefixo": "tsm",
            "pagina": "https://transportesdesantamaria.com/Schedule", "nome": "TSM", "cor": "17B814",
            "agencia": {"agency_id": "tsm_santa_maria", "agency_name": "TSM - Transportes de Santa Maria",
                        "agency_url": "https://transportesdesantamaria.com", "agency_timezone": "Atlantic/Azores",
                        "agency_lang": "pt"}},
    # Guarda (Transportes Urbanos da Guarda) e Covilhã (Covilhã Mobilidade): o mesmo mapa público (tracking…/etug e …/cov).
    # Juntas a 30/12/2026: eram dois concelhos sem nenhum autocarro local na PAROU.
    "guarda": {"api": "https://etug.elevensystems.pt/api", "mapa": "etug", "prefixo": "tug",
               "pagina": "https://transportes.mun-guarda.pt/Horarios", "nome": "Transportes Urbanos da Guarda", "cor": "1D6F42",
               "agencia": {"agency_id": "tug_guarda", "agency_name": "Transportes Urbanos da Guarda",
                           "agency_url": "https://transportes.mun-guarda.pt", "agency_timezone": "Europe/Lisbon",
                           "agency_lang": "pt"}},
    "covilha": {"api": "https://cov.elevensystems.pt/api", "mapa": "cov", "prefixo": "cov",
                "pagina": "https://covilhamobilidade.pt/Schedule", "nome": "Covilhã Mobilidade", "cor": "00558C",
                "agencia": {"agency_id": "covilha", "agency_name": "Covilhã Mobilidade",
                            "agency_url": "https://covilhamobilidade.pt", "agency_timezone": "Europe/Lisbon",
                            "agency_lang": "pt"}},
    # Viseu Dão Lafões, Lamego, Castelo Branco (Mobicab) e Vila Real: até 30/12/2026 vinham dos PDFs, com as paragens procuradas
    # pelo nome no OpenStreetMap. Perdiam-se paragens (19 % em Viseu) e 15 linhas que não têm PDF (11 em Vila Real). O mapa
    # «Percursos e paragens» que os sites oficiais abrem tem tudo, com as coordenadas do operador. Os PDFs ficam de reserva.
    "vdl": {"api": "https://vdl.elevensystems.pt/api", "mapa": "vdl", "prefixo": "vdl", "separador": ":", "codigos": True,
            "pagina": "https://mobiviseudaolafoes.pt/Schedule", "nome": "MobiViseuDãoLafões", "cor": "0A7C3E",
            "agencia": {"agency_id": "mobi_viseu_dao_lafoes", "agency_name": "MobiViseuDãoLafões",
                        "agency_url": "https://mobiviseudaolafoes.pt", "agency_timezone": "Europe/Lisbon", "agency_lang": "pt"}},
    "lamego": {"api": "https://lam.elevensystems.pt/api", "mapa": "lam", "prefixo": "lam", "separador": ":", "codigos": True,
               "pagina": "https://valedoavelamego.pt/Schedule", "nome": "Transportes de Lamego", "cor": "1D5FA6",
               "agencia": {"agency_id": "lamego", "agency_name": "Transportes de Lamego (Vale do Ave)",
                           "agency_url": "https://valedoavelamego.pt", "agency_timezone": "Europe/Lisbon", "agency_lang": "pt"}},
    "mobicab": {"api": "https://mcb.elevensystems.pt/api", "referer": "https://mcb.elevensystems.pt/tracking", "prefixo": "mcb", "separador": ":", "codigos": True,
                "pagina": "https://mobicab.pt/horarios/", "nome": "Mobicab", "cor": "E30613",
                "agencia": {"agency_id": "mobicab", "agency_name": "Mobicab", "agency_url": "https://mobicab.pt",
                            "agency_timezone": "Europe/Lisbon", "agency_lang": "pt"}},
    "vilareal": {"api": "https://uvr.elevensystems.pt/api", "mapa": "uvr", "prefixo": "tuvr", "separador": ":", "codigos": True,
                 "pagina": "https://www.urbanosvilareal.pt/pt/horarios-pdf/", "nome": "Urbanos de Vila Real", "cor": "0072BC",
                 "agencia": {"agency_id": "urbanos_vila_real", "agency_name": "Urbanos de Vila Real",
                             "agency_url": "https://www.urbanosvilareal.pt", "agency_timezone": "Europe/Lisbon", "agency_lang": "pt"}},
    # MiniBus de Ponta Delgada (Câmara Municipal): 4 linhas às voltas. O mapa público dá as paragens e o intervalo de cada dia
    # («07:30 » 19:30»); as horas certas só existem aos sábados, na descrição da linha. Ver voltas().
    "pdl_minibus": {"api": "https://pdl.elevensystems.pt/api", "mapa": "pdl", "prefixo": "pdlm", "voltas": True,
                    "pagina": "https://www.cm-pontadelgada.pt/municipe/transportes-e-mobilidade/mini-bus", "nome": "MiniBus de Ponta Delgada",
                    "cor": "00964C", "agencia": {"agency_id": "pdl_minibus", "agency_name": "MiniBus de Ponta Delgada",
                                                 "agency_url": "https://www.cm-pontadelgada.pt", "agency_timezone": "Atlantic/Azores", "agency_lang": "pt"}},
    # Carreira do Sabugal (Viúva Monteiro & Irmão): o mesmo mapa público, em tps.elevensystems.pt/tracking
    "sabugal": {"api": "https://tps.elevensystems.pt/api", "referer": "https://tps.elevensystems.pt/tracking", "prefixo": "sab",
                "pagina": "https://www.carreirasabugal.pt/Schedule", "nome": "Carreira do Sabugal", "cor": "B5121B",
                "agencia": {"agency_id": "sabugal", "agency_name": "Carreira do Sabugal (Viúva Monteiro)",
                            "agency_url": "https://www.carreirasabugal.pt", "agency_timezone": "Europe/Lisbon",
                            "agency_lang": "pt"}},
}


FERIADO_COMO_DOMINGO = {"utc_pico", "tsm"}
# Redes com horário próprio de feriado (nem dia útil nem domingo). A Guarda tem 5 viagens nos feriados e 21 ao domingo, e o
# calendário acaba a 31/12: um feriado depois disso leva as viagens do último feriado publicado.
FERIADO_PROPRIO = {"guarda"}


def _get(caminho, tentativas=4, rede="azoresbus"):
    url = REDES[rede]["api"] + caminho
    erro = None
    for n in range(tentativas):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json",
                                                       "Referer": REDES[rede].get("referer") or f"https://tracking.elevensystems.pt/{REDES[rede]['mapa']}/"})
            with urllib.request.urlopen(req, timeout=40) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as err:  # noqa: BLE001
            erro = err
            time.sleep(1.5 * (n + 1))
    raise RuntimeError(f"{url}: {erro}")


# ---------------------------------------------------------------------------
# Nomes: a API tem tudo em maiúsculas («P. DELGADA (LG. ALMIRANTE DUNN)»)
# ---------------------------------------------------------------------------
PEQUENAS = {"da", "de", "do", "das", "dos", "e", "a", "o", "em", "na", "no", "nas", "nos", "via"}
SIGLAS = {"EB1", "EBI", "EB", "ER", "ES", "BPI", "CTT", "GNR", "PSP", "EDA", "SATA", "IPSS", "ESE", "II", "III", "IV"}


def nome_bonito(nome):
    nome = re.sub(r"\s+", " ", str(nome or "")).strip()
    if not nome:
        return ""
    if nome != nome.upper():
        return nome
    out = []
    for i, p in enumerate(re.split(r"(\s+|[()\-/])", nome)):
        if not p or p.isspace() or p in "()-/":
            out.append(p)
            continue
        base = p.rstrip(".,")
        if base in SIGLAS or re.search(r"\d", base) or base == "X":
            out.append(p)
        elif base.lower() in PEQUENAS and i > 0:
            out.append(p.lower())
        else:
            out.append(p[:1].upper() + p[1:].lower())
    s = "".join(out)
    return s[:1].upper() + s[1:]


def hhmmss(seg):
    seg = int(seg)
    return f"{seg // 3600:02d}:{(seg % 3600) // 60:02d}:{seg % 60:02d}"


def horas_a_subir(circ):
    """Horas de chegada e partida (segundos) sempre a subir. Passa a meia-noite e corrige gralhas do operador: na Covilhã a
    30/12/2026 a N1 tinha «Appacdm 08:48, Praça do Município 08:30, Shopping 08:51». Fica a maior sequência que sobe e as
    horas fora dela saem do intervalo entre as vizinhas certas."""
    tempos, salto, antes = [], 0, None
    for c in circ:
        ch = c.get("arrivalTime") if c.get("arrivalTime") is not None else c.get("departureTime")
        pa = c.get("departureTime") if c.get("departureTime") is not None else ch
        ch, pa = int(ch) + salto, int(pa) + salto
        while antes is not None and ch < antes - 6 * 3600:
            ch, pa, salto = ch + 86400, pa + 86400, salto + 86400
        tempos.append((ch, max(ch, pa)))
        antes = ch
    n = len(tempos)
    if all(tempos[i + 1][0] >= tempos[i][1] for i in range(n - 1)):
        return tempos
    melhor, de = [1] * n, [-1] * n
    for i in range(n):
        for j in range(i):
            if tempos[j][1] <= tempos[i][0] and melhor[j] + 1 > melhor[i]:
                melhor[i], de[i] = melhor[j] + 1, j
    i = max(range(n), key=lambda k: melhor[k])
    certos = set()
    while i >= 0:
        certos.add(i)
        i = de[i]
    saida, ordem = list(tempos), sorted(certos)
    for i in range(n):
        if i in certos:
            continue
        a = max((k for k in ordem if k < i), default=None)
        b = min((k for k in ordem if k > i), default=None)
        if a is None:
            t = tempos[b][0]
        elif b is None:
            t = tempos[a][1]
        else:
            t = tempos[a][1] + (tempos[b][0] - tempos[a][1]) * (i - a) // (b - a)
            t -= t % 60 if t - t % 60 >= tempos[a][1] else 0
        saida[i] = (t, t)
    return saida


def descodificar_polyline(txt):
    """Polyline do Google (precisão 5) -> [(lat, lon)]"""
    pontos, i, lat, lon = [], 0, 0, 0
    while i < len(txt):
        for eixo in (0, 1):
            r, s = 0, 0
            while True:
                b = ord(txt[i]) - 63
                i += 1
                r |= (b & 0x1F) << s
                s += 5
                if b < 0x20:
                    break
            d = ~(r >> 1) if r & 1 else (r >> 1)
            if eixo == 0:
                lat += d
            else:
                lon += d
        pontos.append((lat / 1e5, lon / 1e5))
    return pontos


def _csv(nome, campos, linhas):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=campos, lineterminator="\n", extrasaction="ignore")
    w.writeheader()
    for r in linhas:
        w.writerow(r)
    return nome, buf.getvalue()


PASTA_CACHE = "fontes"
DIAS_NA_CACHE = 45


def juntar_linhas_vistas(linhas, rede, hoje, log=print, pasta=None):
    """Linhas de hoje + as vistas nos últimos DIAS_NA_CACHE dias (fontes/eleven-linhas-<rede>.json).
    Devolve (linhas, ids_que_vieram_só_da_cache) e grava a cache atualizada."""
    pasta = pasta or PASTA_CACHE
    caminho = os.path.join(pasta, f"eleven-linhas-{rede}.json")
    try:
        cache = json.load(open(caminho, encoding="utf-8"))
    except Exception:  # noqa: BLE001
        cache = {}
    hoje_iso = hoje.isoformat()
    for r in linhas:
        cache[str(r["id"])] = {"linha": r, "visto": hoje_iso}
    limite = (hoje - datetime.timedelta(days=DIAS_NA_CACHE)).isoformat()
    cache = {k: v for k, v in cache.items() if v.get("visto", "") >= limite}
    ids_hoje = {str(r["id"]) for r in linhas}
    extra = {v["linha"]["id"] for k, v in cache.items() if k not in ids_hoje}
    if extra:
        log(f"  {rede}: +{len(extra)} linhas que hoje não circulam (vistas nos últimos {DIAS_NA_CACHE} dias)")
    try:
        os.makedirs(pasta, exist_ok=True)
        with open(caminho, "w", encoding="utf-8") as f:
            json.dump(cache, f, ensure_ascii=False)
        open(os.path.join(pasta, ".eleven-atualizada"), "w").close()
    except OSError as err:
        log(f"  {rede}: não deu para guardar a cache das linhas ({err})")
    return linhas + [v["linha"] for k, v in cache.items() if k not in ids_hoje], extra


def copiar_feriado(linhas, por_dia, datas, pedir_dias):
    """Feriado da janela sem nenhuma viagem publicada: vale o último feriado que o operador publicou (até um ano antes)."""
    from acores_ilhas import feriado
    com = lambda d: any(por_dia.get((r["id"], d)) for r in linhas)
    vazios = [d for d in datas if feriado(d) and not com(d)]
    if not vazios:
        return
    d = min(vazios) - datetime.timedelta(days=1)
    for _ in range(366):
        if feriado(d):
            if not any((r["id"], d) in por_dia for r in linhas):
                pedir_dias([d])
            if com(d):
                for v in vazios:
                    for r in linhas:
                        por_dia[(r["id"], v)] = list(por_dia.get((r["id"], d)) or [])
                return
        d -= datetime.timedelta(days=1)


def ultima_semana_publicada(com_viagens, datas, rede, hoje, pasta=None):
    """Dias a pedir também quando o calendário do operador acaba antes do fim da janela (UTC Pico e TSM, 31/12/2026).

    O construtor prolonga o horário pelo último dia igual da semana, e para isso tem de ver um sábado e um domingo: a
    29/12/2026 só via dias úteis e os fins de semana de janeiro ficavam sem autocarros. O último dia com viagens fica guardado,
    porque daqui a uma semana já não cabe na janela."""
    caminho = os.path.join(pasta or PASTA_CACHE, f"eleven-linhas-ultimo-{rede}.json")
    try:
        guardado = datetime.date.fromisoformat(open(caminho, encoding="utf-8").read().strip())
    except (OSError, ValueError):
        guardado = None
    ultimo = max([d for d in (*com_viagens, guardado) if d], default=None)
    if not ultimo:
        return []
    try:
        os.makedirs(pasta or PASTA_CACHE, exist_ok=True)
        with open(caminho, "w", encoding="utf-8") as f:
            f.write(ultimo.isoformat())
    except OSError:
        pass
    if (max(datas) - ultimo).days < 4 or (hoje - ultimo).days > 400:
        return []
    return [d for d in (ultimo - datetime.timedelta(days=n) for n in range(9)) if d not in datas]


def voltas(linhas, por_dia, viagens):
    """Linhas que andam às voltas (type «frequency»: só a hora de início e de fim). Aos sábados a descrição da linha traz as horas
    de saída; nos dias úteis a Câmara só diz «das 7:30 às 19:30», e então fica uma volta de cada vez (a duração que o mapa dá, mais
    a paragem no fim, em múltiplos de 5 minutos). O nome da linha diz que essas horas são aproximadas."""
    por_id = {r["id"]: r for r in linhas}
    novas = {}
    for (rid, jid), det in list(viagens.items()):
        if (det or {}).get("type") != "frequency":
            continue
        r = por_id[rid]
        circ = sorted(det["circulations"], key=lambda c: c.get("sequence") or 0)
        dias = [d for (x, d), js in por_dia.items() if x == rid and any(str(j["id"]) == jid for j in js)]
        sabado = bool(dias) and all(d.weekday() == 5 for d in dias)
        m = re.search(r"S[ÁA]BADOS? [ÀA]S ([\d:, E]+)", r.get("description") or "", re.I)
        if sabado and m:
            saidas = [int(a) * 3600 + int(b) * 60 for a, b in re.findall(r"(\d{1,2}):(\d\d)", m[1])]
        else:
            volta = int(circ[-1].get("arrivalTime") or circ[-1].get("departureTime") or 0)
            passo = ((volta + 299) // 300 + 1) * 300
            saidas = list(range(int(det["startTime"]), int(det["endTime"]) + 1, passo))
            r["name"] = re.sub(r"\bLinha ([a-d])\b", lambda m: "Linha " + m[1].upper(), nome_bonito(re.sub(r" \(.*", "", r["name"]))).replace(" - ", " – ") + " (dias úteis 7:30–19:30, horas aproximadas)"
        for n, t in enumerate(saidas):
            nj = f"{jid}v{n + 1}"
            novas[(rid, nj)] = {**det, "id": nj, "circulations": [{**c, "arrivalTime": t + int(c.get("arrivalTime") or 0), "departureTime": t + int(c.get("departureTime") or 0)} for c in circ]}
        for (x, d), js in por_dia.items():
            if x == rid and any(str(j["id"]) == jid for j in js):
                por_dia[(x, d)] = [j for j in js if str(j["id"]) != jid] + [{"id": f"{jid}v{n + 1}"} for n in range(len(saidas))]
        del viagens[(rid, jid)]
    viagens.update(novas)


def descarregar(hoje=None, dias=14, log=print, trabalhadores=6, rede="azoresbus"):
    """Pede à API as paragens, as linhas e as viagens de cada dia. Devolve um dicionário com tudo."""
    hoje = hoje or datetime.date.today()
    nome = REDES[rede]["nome"]
    paragens = _get("/stops", rede=rede)
    # «isActive» só diz se a linha circula HOJE. Até 30/12/2026 as outras eram postas de lado: num domingo faltavam metade das
    # linhas da AzoresBus e, nas férias de Natal, as linhas escolares da Covilhã, de Viseu e da Mobiave para a janela toda,
    # incluindo o regresso às aulas. Contam todas; as viagens de cada dia dizem quais andam.
    linhas = _get("/routes?active=true&passengerInfo=true", rede=rede)
    log(f"  {rede}: {len(paragens)} paragens, {len(linhas)} linhas na API")
    # Por segurança junta também as linhas vistas nos últimos dias (cache privada do construtor).
    linhas, extra = juntar_linhas_vistas(linhas, rede, hoje, log=log)
    # desde ontem: as viagens de ontem depois da meia-noite (24:xx) ainda passam hoje de madrugada
    datas = [hoje + datetime.timedelta(days=n) for n in range(-1, dias)]
    pedidos = []
    por_dia = {}  # (route_id, data) -> [viagens]
    falhas = []

    def um_dia(p):
        rid, d = p
        return p, _get(f"/routes/{rid}/journeys?day={d.isoformat()}", rede=rede)

    def pedir_dias(dias_pedidos):
        novos = [(r["id"], d) for r in linhas for d in dias_pedidos]
        pedidos.extend(novos)
        with concurrent.futures.ThreadPoolExecutor(trabalhadores) as ex:
            futs = {ex.submit(um_dia, p): p for p in novos}
            for fut in concurrent.futures.as_completed(futs):
                try:
                    p, js = fut.result()
                    por_dia[p] = js or []
                except Exception as err:  # noqa: BLE001
                    if futs[fut][0] not in extra:  # linha só da cache: pode já não existir
                        falhas.append(str(err))

    pedir_dias(datas)
    mais = ultima_semana_publicada({d for (_, d), js in por_dia.items() if js}, datas, rede, hoje)
    if mais:
        log(f"  {rede}: o calendário acaba antes da janela; mais {len(mais)} dias da última semana publicada")
        pedir_dias(mais)
        datas = sorted({*datas, *mais})
    if rede in FERIADO_PROPRIO:
        copiar_feriado(linhas, por_dia, datas, pedir_dias)
    pedidos = [p for p in pedidos if p[0] not in extra or p in por_dia]
    if falhas:
        log(f"  {rede}: {len(falhas)} pedidos de dias falharam (ex.: {falhas[0][:160]})")
    if len(falhas) > len(pedidos) * 0.1:
        raise RuntimeError(f"demasiadas falhas na API da {nome} ({len(falhas)}/{len(pedidos)})")
    viagens = {}  # (route_id, journey_id) -> detalhe
    pares = sorted({(rid, str(j["id"])) for (rid, _), js in por_dia.items() for j in js})

    def detalhe(par):
        rid, jid = par
        return par, _get(f"/routes/{rid}/journeys/{jid}", rede=rede)

    falhas_v = []
    with concurrent.futures.ThreadPoolExecutor(trabalhadores) as ex:
        for fut in concurrent.futures.as_completed([ex.submit(detalhe, p) for p in pares]):
            try:
                par, det = fut.result()
                viagens[par] = det
            except Exception as err:  # noqa: BLE001
                falhas_v.append(str(err))
    if falhas_v:
        log(f"  {rede}: {len(falhas_v)} viagens sem detalhe (ex.: {falhas_v[0][:160]})")
    if pares and len(falhas_v) > len(pares) * 0.1:
        raise RuntimeError(f"demasiadas viagens sem detalhe na API da {nome} ({len(falhas_v)}/{len(pares)})")
    if REDES[rede].get("voltas"):
        voltas(linhas, por_dia, viagens)
    as_voltas = sorted({r["nameShort"] for r in linhas for (x, _), v in viagens.items() if x == r["id"] and (v or {}).get("type") == "frequency" and not REDES[rede].get("voltas")})
    if as_voltas:
        log(f"  ATENÇÃO {rede}: linhas às voltas tratadas como uma só viagem: {', '.join(as_voltas)}")
    return {"paragens": paragens, "linhas": linhas, "por_dia": por_dia, "viagens": viagens, "datas": datas}


def construir_gtfs(dados, rede="azoresbus"):
    """Monta o GTFS a partir de descarregar(). Devolve (bytes do zip, relatório)."""
    cfg = REDES[rede]
    pre, agencia = cfg["prefixo"], cfg["agencia"]
    # redes que antes vinham dos PDFs: os mesmos ids de linha («vdl:350») e, com «codigos», de paragem («vdl:TND_0012», o código
    # do operador), para as páginas, os favoritos e as ligações do Google continuarem a abrir
    sep = cfg.get("separador", "_")
    linhas = {str(r["id"]): r for r in dados["linhas"]}
    paragens = {str(p["id"]): p for p in dados["paragens"] if p.get("position")}
    codigos = {}
    if cfg.get("codigos"):
        vezes = {}
        for p in dados["paragens"]:
            vezes[p.get("nameShort")] = vezes.get(p.get("nameShort"), 0) + 1
        codigos = {str(p["id"]): p["nameShort"].strip() for p in dados["paragens"] if p.get("nameShort") and vezes[p["nameShort"]] == 1}

    def id_paragem(i):
        return f"{pre}{sep}{codigos.get(i, i)}"

    # dias de cada viagem
    dias_da_viagem = {}
    for (rid, d), js in dados["por_dia"].items():
        for j in js:
            dias_da_viagem.setdefault((str(rid), str(j["id"])), set()).add(d)
    if rede in FERIADO_COMO_DOMINGO:
        # Num feriado nacional a API destas redes devolve na mesma as viagens dos dias úteis (a UTC Pico soma-as às de domingo:
        # 13 + 4 a 25/12/2026; a TSM dá um dia útil inteiro). Os horários em PDF dizem «domingos e feriados»: sai do feriado
        # o que anda noutros dias úteis e não anda em nenhum domingo da janela.
        from acores_ilhas import feriado
        for datas in dias_da_viagem.values():
            de_semana = {d for d in datas if d.weekday() < 5 and not feriado(d)}
            if de_semana and not any(d.weekday() == 6 for d in datas):
                datas -= {d for d in datas if d.weekday() < 5 and feriado(d)}
        dias_da_viagem = {k: v for k, v in dias_da_viagem.items() if v}
    servicos = {}  # tuplo de datas -> service_id
    routes, trips, stop_times, shapes = {}, [], [], []
    usadas = {}
    sem_detalhe = 0
    for (rid, jid), datas in sorted(dias_da_viagem.items()):
        det = dados["viagens"].get((rid, jid))
        r = linhas.get(rid)
        circ = sorted((det or {}).get("circulations") or [], key=lambda c: c.get("sequence") or 0)
        if not det or not r or len(circ) < 2:
            sem_detalhe += 1
            continue
        chave = tuple(sorted(datas))
        sid = servicos.setdefault(chave, f"{pre}_s{len(servicos) + 1}")
        route_id = f"{pre}{sep}{r['nameShort']}"
        routes[route_id] = {"route_id": route_id, "agency_id": agencia["agency_id"], "route_short_name": r["nameShort"],
                            "route_long_name": nome_bonito(r.get("name")), "route_type": 3,
                            "route_color": (r.get("color") or cfg["cor"]).lstrip("#")[:6],
                            "route_text_color": "FFFFFF", "route_url": cfg["pagina"]}
        tid = f"{pre}_{rid}_{jid}"
        shape_id = ""
        if det.get("shape"):
            try:
                pts = descodificar_polyline(det["shape"])
                if len(pts) >= 2:
                    shape_id = f"{pre}_sh_{rid}_{jid}"
                    for n, (la, lo) in enumerate(pts):
                        shapes.append({"shape_id": shape_id, "shape_pt_lat": f"{la:.6f}", "shape_pt_lon": f"{lo:.6f}",
                                       "shape_pt_sequence": n + 1})
            except Exception:  # noqa: BLE001
                shape_id = ""
        ultima = circ[-1]["stage"]
        circular = str(circ[0]["stage"]["id"]) == str(ultima["id"])
        trips.append({"route_id": route_id, "service_id": sid, "trip_id": tid,
                      "trip_headsign": nome_bonito(ultima.get("name")) if not circular else nome_bonito(r.get("name")).split(" (dias úteis")[0],
                      "direction_id": int(det.get("direction") or 0) % 2, "shape_id": shape_id})
        for n, (c, (chegada, partida)) in enumerate(zip(circ, horas_a_subir(circ))):
            st = c["stage"]
            sid_p = str(st["id"])
            if sid_p not in paragens and st.get("position"):
                paragens[sid_p] = st
            usadas[sid_p] = True
            stop_times.append({"trip_id": tid, "arrival_time": hhmmss(chegada), "departure_time": hhmmss(partida),
                               "stop_id": id_paragem(sid_p), "stop_sequence": n + 1})
    calendar_dates = [{"service_id": sid, "date": d.strftime("%Y%m%d"), "exception_type": 1}
                      for chave, sid in servicos.items() for d in chave]
    stops = [{"stop_id": id_paragem(i), "stop_code": p.get("nameShort") or "", "stop_name": nome_bonito(p.get("name")) or "Paragem",
              "stop_lat": f"{p['position']['lat']:.6f}", "stop_lon": f"{p['position']['lon']:.6f}"}
             for i, p in paragens.items() if i in usadas and p.get("position")]
    ficheiros = [
        _csv("agency.txt", list(agencia), [agencia]),
        _csv("stops.txt", ["stop_id", "stop_code", "stop_name", "stop_lat", "stop_lon"], stops),
        _csv("routes.txt", ["route_id", "agency_id", "route_short_name", "route_long_name", "route_type", "route_color",
                            "route_text_color", "route_url"], sorted(routes.values(), key=lambda x: x["route_short_name"])),
        _csv("trips.txt", ["route_id", "service_id", "trip_id", "trip_headsign", "direction_id", "shape_id"], trips),
        _csv("stop_times.txt", ["trip_id", "arrival_time", "departure_time", "stop_id", "stop_sequence"], stop_times),
        _csv("calendar_dates.txt", ["service_id", "date", "exception_type"], calendar_dates),
        _csv("shapes.txt", ["shape_id", "shape_pt_lat", "shape_pt_lon", "shape_pt_sequence"], shapes),
        _csv("feed_info.txt", ["feed_publisher_name", "feed_publisher_url", "feed_lang", "feed_version"],
             [{"feed_publisher_name": f"PAROU.PT (a partir da API pública de horários da {cfg['nome']})",
               "feed_publisher_url": "https://parou.pt", "feed_lang": "pt",
               "feed_version": datetime.date.today().isoformat()}]),
    ]
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for nome, txt in ficheiros:
            z.writestr(nome, txt)
    rel = (f"{len(routes)} linhas, {len(trips)} viagens, {len(stops)} paragens, {len(servicos)} calendários"
           + (f", {sem_detalhe} viagens sem detalhe" if sem_detalhe else ""))
    return buf.getvalue(), rel


def descarregar_e_converter(log=print, hoje=None, dias=14, rede="azoresbus"):
    dados = descarregar(hoje=hoje, dias=dias, log=log, rede=rede, trabalhadores=8 if rede != "azoresbus" else 6)
    corpo, rel = construir_gtfs(dados, rede=rede)
    log(f"  {rede}: {rel}")
    if not dados["viagens"]:
        raise RuntimeError(f"a API da {REDES[rede]['nome']} não devolveu viagens")
    return avisos_gtfs.aplicar(corpo, rede, avisos=avisos_da_rede(dados["linhas"], rede, hoje or datetime.date.today()), log=log)


def avisos_da_rede(linhas, rede, hoje):
    """Avisos com datas: os escritos à mão (avisos_datas.json) e os que o operador põe na descrição de cada linha («Nos dias 24
    e 31 de dezembro todas as circulações terminarão até às 19h00»), que a API não tira das viagens."""
    with open(avisos_gtfs.FICHEIRO, encoding="utf-8") as f:
        avisos = list(json.load(f).get(rede, []))
    for r in linhas:
        a = avisos_gtfs.ler_texto(r.get("description"), hoje)
        if a:
            avisos.append({**a, "linhas": [r["nameShort"]]})
    return avisos


if __name__ == "__main__":
    saida = sys.argv[1] if len(sys.argv) > 1 else "azoresbus.zip"
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 14
    with open(saida, "wb") as f:
        f.write(descarregar_e_converter(dias=n))
    print("escrito", saida)
