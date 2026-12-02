"""Dados de fora (SeeMeta, só páginas públicas) como ponto de partida enquanto a nossa recolha cresce.

Duas páginas por dia, nada mais:
  /en/brawl-stars/maps       -> os 10 melhores brawlers de cada mapa de Ranked (vitórias, uso, picks)
  /en/brawl-stars/tier-list  -> por brawler: vitórias e picks gerais, melhores colegas e confrontos difíceis
                                 (pares com pelo menos 300 jogos nos últimos 30 dias)
O motor usa isto como "opinião prévia" com peso reduzido: os nossos jogos, mais recentes, mandam assim que
houver volume. Resultado em ext.json.
"""
import html as html_lib
import json
import os
import re
import time
import urllib.request

BASE = "https://seemeta.com/en/brawl-stars"
UA = os.environ.get("BRAWL_UA_EXTERNO", "TrunfoBot/1.0 (app privada; 2 pedidos por dia)")
PESO_MAPA = 0.5        # cada pick do SeeMeta vale meio jogo nosso
N_PAR = 300            # o SeeMeta só mostra pares com >= 300 jogos (não diz quantos)


def _texto(h):
    t = re.sub(r"<script.*?</script>", "", h, flags=re.S)
    t = re.sub(r"<style.*?</style>", "", t, flags=re.S)
    t = re.sub(r"<h3[^>]*>", "|H3:", t)
    t = re.sub(r"<[^>]+>", "|", t)
    t = html_lib.unescape(t)
    return re.sub(r"\|(\s*\|)+", "|", t)


def _num(s):
    return float(s.replace(" ", "").replace(" ", "").replace("\xa0", "").replace("%", "").replace(",", "."))


def _buscar(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html"})
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.read().decode("utf-8", "replace")


def ler_mapas(h):
    """{nome_mapa: [(brawler, vitorias, uso, picks), ...]}"""
    t = _texto(h)
    out = {}
    padrao = r"Best brawlers on ([^|]+)\|Brawler\|Tier\|Win rate\|Use rate\|Picks\|(.*?)(?=\|Best trios on|\|All brawlers on|$)"
    for m in re.finditer(padrao, t, flags=re.S):
        mapa = m.group(1).strip()
        linhas = re.findall(r"\s*([^|]+?)\|[SA-F][+-]?\|([\d.,]+)%\|([\d.,]+)%\|([\d \u202f\xa0]+)\|", m.group(2) + "|")
        out[mapa] = [(n.strip(), _num(v) / 100, _num(u) / 100, int(_num(p))) for n, v, u, p in linhas]
    return out


def ler_tier(h):
    """{"brawlers": {nome: (vitorias, picks)}, "com": [(a, b, real)], "contra": [(a, b, real)]}"""
    t = _texto(h)
    brawlers, com, contra = {}, [], []
    for bloco in t.split("|H3:")[1:]:
        nome = bloco.split("|", 1)[0].strip()
        wr = re.search(r"\|Win rate\|([\d.,]+)%", bloco)
        pk = re.search(r"\|Picks\|([\d  \xa0]+)\|", bloco)
        if not wr:
            continue
        brawlers[nome] = (_num(wr.group(1)) / 100, int(_num(pk.group(1))) if pk else 0)
        par = r"\s*([^|]+?)\|([\d.,]+)%\s*\|expected ([\d.,]+)%"
        mc = re.search(r"Best teammates\|(.*?)(?:\|Hardest matchups|\|All matchups|$)", bloco, flags=re.S)
        if mc:
            for b, real, _ in re.findall(par, mc.group(1)):
                com.append((nome, b.strip(), _num(real) / 100))
        mm = re.search(r"Hardest matchups\|(.*?)(?:\|All matchups|\|Stats at|$)", bloco, flags=re.S)
        if mm:
            for b, real, _ in re.findall(par, mm.group(1)):
                contra.append((nome, b.strip(), _num(real) / 100))
    return {"brawlers": brawlers, "com": com, "contra": contra}


def _chave(n):
    return re.sub(r"[^A-Z0-9]", "", n.upper())


def montar(mapas, tier, ids_brawlers, ids_mapas):
    """Converte nomes em ids e contagens no formato das estatísticas (n, vitórias)."""
    bid = {_chave(n): i for n, i in ids_brawlers.items()}
    mid = {_chave(n): i for n, i in ids_mapas.items()}
    out_mapas = {}
    for nome, linhas in mapas.items():
        m = mid.get(_chave(nome))
        if m is None:
            continue
        bs = {}
        for b, wr, uso, picks in linhas:
            i = bid.get(_chave(b))
            if i is None or picks <= 0:
                continue
            n = picks * PESO_MAPA
            bs[str(i)] = [round(n, 1), round(n * wr, 1)]
        if bs:
            out_mapas[str(m)] = {"nome": nome, "brawlers": bs}
    contra, com = {}, {}
    for a, b, real in tier["contra"]:
        ia, ib = bid.get(_chave(a)), bid.get(_chave(b))
        if ia is None or ib is None:
            continue
        contra[f"{ia}-{ib}"] = [N_PAR, round(N_PAR * real, 1)]
        contra.setdefault(f"{ib}-{ia}", [N_PAR, round(N_PAR * (1 - real), 1)])
    for a, b, real in tier["com"]:
        ia, ib = bid.get(_chave(a)), bid.get(_chave(b))
        if ia is None or ib is None:
            continue
        com[f"{min(ia, ib)}-{max(ia, ib)}"] = [N_PAR, round(N_PAR * real, 1)]
    return {"gerado": int(time.time()), "fonte": "seemeta.com (Ranked, todos os ranks, últimos 30 dias)",
            "mapas": out_mapas, "contra": contra, "com": com,
            "brawlers_n": len(tier["brawlers"]), "mapas_n": len(out_mapas)}


def atualizar(caminho, ids_brawlers, ids_mapas, log=print):
    try:
        mapas = ler_mapas(_buscar(BASE + "/maps"))
        time.sleep(5)
        tier = ler_tier(_buscar(BASE + "/tier-list"))
        d = montar(mapas, tier, ids_brawlers, ids_mapas)
        if d["mapas_n"] == 0 and not d["contra"]:
            log("externo: páginas lidas mas sem dados (o formato mudou?)")
            return None
        with open(caminho + ".novo", "w") as f:
            json.dump(d, f, separators=(",", ":"))
        os.replace(caminho + ".novo", caminho)
        log(f"externo: {d['mapas_n']} mapas, {len(d['contra'])} confrontos, {len(d['com'])} pares de colegas")
        return d
    except Exception as e:
        log(f"externo: falhou ({e})")
        return None
