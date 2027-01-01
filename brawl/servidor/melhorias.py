"""O que subir a seguir: que brawlers, hypercharges e peças ajudam mais ESTA conta no Ranked.

Como se decide (nada de listas de "top tier" iguais para toda a gente):
1. Pega-se em drafts reais do último dia, no rank da pessoa, com os bans e os picks que houve, e pára-se o draft na vez
   dela (`Ensaio`). O motor dá a nota de todos os brawlers nesse momento, a mesma conta que faz as sugestões do draft.
2. Vê-se o que a pessoa pode escolher hoje (nível 11) e o que mudava com mais um brawler. Ganho = quanto sobe a hipótese
   de vitória, em média, por draft. Um brawler fortíssimo que faz o mesmo que outro que ela já tem vale pouco aqui.
3. Escolhe-se um de cada vez, já a contar com os anteriores, pelo ganho por moeda. Primeiro os que já têm o hypercharge
   desbloqueado (poupam 5000 moedas e ficam completos no nível 11), só depois os outros.

Medido a 01/01/2027 (modelo treinado até 29/12, drafts e juiz de 31/12, 150 contas inventadas por formato): com os 5
brawlers desta lista a hipótese de vitória sobe 1,68 pontos por draft no Diamante e 1,17 no Mítico; com os 5 de maior % de
vitórias que a conta não tem (uma "tier list") sobe 1,31 e 1,05; com os 5 mais jogados, 0,17 e 0,29. O juiz viu dias
diferentes, mas é o mesmo tipo de modelo: não prova quanto ganha uma pessoa em concreto.

Limites: a conta não sabe quantas moedas a pessoa tem (a API da Supercell não diz) nem se joga bem com o brawler. As
percentagens de cada brawler vêm de quem o joga no Ranked, quase sempre com o hypercharge: sem ele rende menos.
"""
import json
import os
import threading
import time

import numpy as np

import builds
import compacto
import modelo as mod
import motor as mt

B, BASE_ID = mod.B, mod.BASE_ID
DRAFTS = 1200
# para passar do nível i ao i+1: (pontos de poder, moedas)
NIVEIS = [(20, 20), (30, 35), (50, 75), (80, 140), (130, 290), (210, 480), (340, 800), (550, 1250), (890, 1875), (1440, 2800)]
GADGET, STAR, HYPER = 1000, 2000, 5000
MIN_EM100 = 3.0           # tem de entrar nas 3 sugestões em pelo menos 3 de cada 100 drafts
MIN_PECA = 1.0            # pontos de vitória entre o item que falta e o que a pessoa tem
CLASSES = {"Damage Dealer": ("de dano", "de dano"), "Controller": ("controlador", "controladores"), "Support": ("suporte", "suportes"),
           "Assassin": ("assassino", "assassinos"), "Tank": ("tanque", "tanques"), "Marksman": ("atirador", "atiradores"),
           "Artillery": ("lançador", "lançadores")}
MODOS = {"gemGrab": "Gem Grab", "brawlBall": "Brawl Ball", "heist": "Heist", "bounty": "Bounty", "hotZone": "Hot Zone",
         "knockout": "Knockout"}


def custo(nivel, ate=11):
    """(pontos de poder, moedas) para levar um brawler do nível `nivel` até `ate`."""
    p = NIVEIS[max(1, int(nivel or 1)) - 1:ate - 1]
    return sum(x[0] for x in p), sum(x[1] for x in p)


def batalhas_recentes(pasta, quantas=60_000, blocos=12):
    """Batalhas espalhadas pelas últimas ~24 h, sem ler o ficheiro todo (200 MB por dia)."""
    fs = sorted(f for f in os.listdir(pasta) if f.endswith(".bin"))[-2:] if os.path.isdir(pasta) else []
    partes = []
    for f in fs:
        c = os.path.join(pasta, f)
        n = os.path.getsize(c) // compacto.DT.itemsize
        if not n:
            continue
        m = np.memmap(c, compacto.DT, "r", shape=(n,))
        k = min(n, max(1, quantas // (blocos * len(fs))))
        for i in np.linspace(0, n - k, blocos).astype(int):
            partes.append(np.array(m[i:i + k]))
        del m
    return np.concatenate(partes) if partes else np.zeros(0, compacto.DT)


class Ensaio:
    """A nota de cada brawler em N drafts reais, parados na vez de alguém. Igual para toda a gente do mesmo rank: só
    depois se cruza com o que cada conta tem."""

    def __init__(self, motor, bat, n=DRAFTS, semente=7):
        M = motor.M
        ids = np.asarray(M["ids"])
        ix = np.searchsorted(ids, bat["mapa"]).clip(0, len(ids) - 1)
        fx = mod.faixa_batalhas(bat["nivel"], bat["rk"])
        ok = (ids[ix] == bat["mapa"]) & (bat["venc"] >= 0) & (bat["b"].max(1) < B)
        cego = motor.faixa == 0
        ok &= (fx == 0) if cego else (fx == motor.faixa)
        q = np.flatnonzero(ok)
        rng = np.random.default_rng(semente)
        q = rng.choice(q, n, replace=False) if len(q) > n else q
        self.mapa = ix[q]
        self.S = np.full((len(q), B), -99.0, np.float32)
        self.feito = time.time()
        for j, i in enumerate(q):
            b, lado = bat["b"][i].astype(int), int(rng.integers(2))
            O = [int(x) for x in rng.permutation(b[3 * lado:3 * lado + 3])]
            E = [int(x) for x in rng.permutation(b[3 - 3 * lado:6 - 3 * lado])]
            X = [int(x) for x in set(bat["ban"][i].tolist()) if x < B]
            meu = int(rng.integers(3))                           # quantos colegas já escolheram
            if cego:
                feitos_e, nE = 0, 3
            else:
                somos = int(rng.integers(2))                     # 0 = escolhemos primeiro
                slots = [s for s in range(6) if mt.ORDEM[s] == somos]
                feitos_e = sum(1 for s in range(slots[meu]) if mt.ORDEM[s] != somos)
                nE = 3 - feitos_e
            O, E = O[:meu], E[:feitos_e]
            ctx = motor._niveis(int(ids[ix[i]]), None)
            v = motor._valores(ctx, O, E, X, cego, nE, 2 - meu)
            aj, raros = motor._ajuste(ctx)
            s = v["total"] + aj
            s[~ctx.vale | raros] = -99.0
            s[X + O + ([] if cego else E)] = -99.0
            self.S[j] = s
            if j % 20 == 19:
                time.sleep(0.004)                                # há drafts a serem lidos no mesmo processo: dar-lhes a vez
        self.P = np.where(self.S > -90, 1 / (1 + np.exp(-self.S.astype(np.float64))), 0.0)

    def melhor(self, tenho):
        """(a melhor hipótese com o que se tem, a 3.ª melhor: entrar acima dela é aparecer nas 3 sugestões)."""
        if not tenho:
            z = np.zeros(len(self.P))
            return z, z
        p = np.sort(self.P[:, sorted(tenho)], 1)
        return p[:, -1], p[:, -3] if p.shape[1] >= 3 else np.zeros(len(p))


def _indices(perfil):
    return {int(b["id"]) - BASE_ID: b for b in (perfil or {}).get("brawlers", [])
            if b.get("id") and 0 <= int(b["id"]) - BASE_ID < B}


def _onde(ens, c, terceiro, mapas, ids):
    """Os mapas onde c mais entra nas 3 sugestões: [[nome, modo, em 100]]."""
    r = []
    for m in np.unique(ens.mapa):
        q = ens.mapa == m
        if q.sum() < 15:
            continue
        f = 100 * float((ens.P[q, c] > terceiro[q]).mean())
        i = mapas.get(str(int(ids[m]))) or {}
        if f >= 10 and i.get("nome"):
            r.append([i["nome"], i.get("modo"), round(f)])
    return sorted(r, key=lambda x: -x[2])[:3]


def _escolher(ens, tenho, grupos, custos, maximo):
    """Um de cada vez, pelo ganho por moeda, a contar com os que já entraram. Os grupos vão por ordem."""
    cur = ens.melhor(tenho)[0].copy()
    terceiro = ens.melhor(tenho)[1]
    fora = []
    for grupo in grupos:
        resta = [c for c in grupo if 100 * float((ens.P[:, c] > terceiro).mean()) >= MIN_EM100]
        feitos = 0
        while resta and feitos < maximo:
            g = {c: float(np.maximum(ens.P[:, c] - cur, 0).mean()) for c in resta}
            c = max(resta, key=lambda c: g[c] / custos[c])
            if g[c] < 0.0005:                                # menos de 0,05 pontos por draft: não vale as moedas
                break
            fora.append((c, g[c]))
            cur = np.maximum(cur, ens.P[:, c])
            resta.remove(c)
            feitos += 1
    return fora


def aconselhar(ens, motor, perfil, nomes, classes, todos=None, maximo=5):
    """Tudo o que a app mostra em "Sobe a seguir". Textos em português, prontos a mostrar."""
    bs = _indices(perfil)
    ids = np.asarray(motor.M["ids"])
    mapas = (motor.metricas or {}).get("mapas") or motor.d.get("mapas") or {}
    nome = lambda c: nomes.get(c + BASE_ID) or nomes.get(str(c + BASE_ID)) or "?"
    hc = lambda c: bool(bs.get(c, {}).get("hyperCharges"))
    prontos = {c for c, b in bs.items() if b.get("power", 0) >= 11}
    if len(ens.P) < 50 or not bs:
        return {"subir": [], "hyper": [], "pecas": [], "novos": [], "fraco": None, "prontos": len(prontos)}
    _, terceiro = ens.melhor(prontos)
    em100 = lambda c, t=terceiro: 100 * float((ens.P[:, c] > t).mean())
    por_classe = {}
    for c in prontos:
        k = classes.get(c + BASE_ID)
        por_classe[k] = por_classe.get(k, 0) + 1

    def item(c, ganho, moedas, pp, porque):
        onde = _onde(ens, c, terceiro, mapas, ids)
        return {"brawler": c + BASE_ID, "nome": nome(c), "nivel": bs.get(c, {}).get("power", 0), "hyper": hc(c),
                "em100": round(em100(c)), "ganho": round(100 * ganho, 2), "moedas": moedas, "pontos": pp,
                "onde": onde, "porque": porque}

    def razao(c):
        k = classes.get(c + BASE_ID)
        r = f"Entrava nas tuas 3 sugestões em {round(em100(c))} de cada 100 drafts"
        onde = _onde(ens, c, terceiro, mapas, ids)
        if onde:
            r += f", mais em {onde[0][0]}" + (f" e {onde[1][0]}" if len(onde) > 1 else "")
        r += "."
        n = por_classe.get(k, 0)
        if k in CLASSES and n <= 4 and k != "Damage Dealer":
            r += f" Só tens {n} {CLASSES[k][n != 1]} no nível 11." if n else f" Não tens nenhum {CLASSES[k][0]} no nível 11."
        return r

    # 1) subir de nível: primeiro quem já tem o hypercharge
    baixos = [c for c in bs if c not in prontos]
    custos = {c: custo(bs[c].get("power", 1))[1] + (0 if hc(c) else HYPER) for c in baixos}
    sub = _escolher(ens, prontos, [[c for c in baixos if hc(c)], [c for c in baixos if not hc(c)]], custos, maximo)
    subir = []
    for c, g in sub:
        pp, mo = custo(bs[c].get("power", 1))
        subir.append(item(c, g, mo + (0 if hc(c) else HYPER), pp, razao(c)))

    # 2) hypercharges que faltam nos brawlers já no nível 11: pela frequência com que o Trunfo os sugere
    usados = sorted(((em100(c, terceiro - 1e-9), c) for c in prontos), reverse=True)
    hyper = [dict(item(c, 0.0, HYPER, 0, f"Já está no nível 11 e é das tuas 3 sugestões em {round(f)} de cada 100 drafts. "
                                         "Só lhe falta o hypercharge."), em100=round(f)) for f, c in usados if not hc(c) and f >= MIN_EM100][:maximo]

    # 3) gadget ou star power em falta que ganha claramente mais do que o que se tem
    pecas = []
    for f, c in usados:
        if f < MIN_EM100 or not todos or len(pecas) >= maximo:
            continue
        geral = builds.recomendar(todos, c + BASE_ID, None, None)
        for chave, tipo, campo, preco in (("gadget", "gadget", "gadgets", GADGET), ("star", "star power", "starPowers", STAR)):
            g = (geral.get(chave) or {}).get("itens") or []
            tem = {x.get("id") for x in bs[c].get(campo) or []}
            if not g or g[0]["id"] in tem or not tem and not g:
                continue
            meu = (builds.recomendar(todos, c + BASE_ID, None, bs[c]).get(chave) or {}).get("itens") or []
            dif = 100 * (g[0]["wr"] - meu[0]["wr"]) if meu else None
            if dif is not None and dif < MIN_PECA:
                continue
            pecas.append({"brawler": c + BASE_ID, "nome": nome(c), "item": g[0]["id"], "item_nome": g[0]["nome"], "tipo": tipo,
                          "moedas": preco, "em100": round(f), "dif": None if dif is None else round(dif, 1),
                          "porque": (f"Não tens nenhum {tipo} nele e é das tuas sugestões em {round(f)} de cada 100 drafts."
                                     if dif is None else
                                     f"Quem usa este {tipo} ganha mais {str(round(dif, 1)).replace('.', ',')} pontos do que com o que tens.")})
    pecas = sorted(pecas, key=lambda p: -(p["em100"] * (p["dif"] or 3)) / p["moedas"])[:maximo]

    # 4) brawlers que a conta ainda não tem
    faltam = [c for c in range(B) if c not in bs and nomes.get(c + BASE_ID) and (ens.P[:, c] > 0).any()]
    novos = [item(c, g, custo(1)[1] + HYPER, custo(1)[0], razao(c))
             for c, g in _escolher(ens, prontos, [faltam], {c: 1 for c in faltam}, 3)]

    return {"subir": subir, "hyper": hyper, "pecas": pecas, "novos": novos, "prontos": len(prontos),
            "fraco": _fraco(ens, motor, prontos, subir), "drafts": len(ens.P),
            "em100": {str(c + BASE_ID): round(em100(c, terceiro - 1e-9 if c in prontos else terceiro)) for c in bs}}


def melhores_no_mapa(motor, perfil, mapa_id, quantos=3):
    """Os brawlers prontos da pessoa que mais ganham num mapa (sem draft nenhum), para quando um mapa entra na rotação."""
    ctx = motor._niveis(int(mapa_id), None)
    aj, raros = motor._ajuste(ctx)
    s = np.where(ctx.vale & ~raros, ctx.s + aj, -99.0)
    meus = [c for c, b in _indices(perfil).items() if b.get("power", 0) >= 11 and s[c] > -90]
    return [c + BASE_ID for c in sorted(meus, key=lambda c: -s[c])[:quantos]]


def _fraco(ens, motor, prontos, subir):
    """O modo onde a conta fica mais longe do melhor pick possível, e quem da lista ajuda mais lá."""
    meu, _ = ens.melhor(prontos)
    dif = ens.P.max(1) - meu
    modo = np.asarray(motor.M["modo"])[ens.mapa]
    r = sorted(((float(dif[modo == m].mean()), int(m)) for m in np.unique(modo) if (modo == m).sum() >= 40), reverse=True)
    if not r or r[0][0] < 0.005:
        return None
    d, m = r[0]
    q = modo == m
    ajuda = sorted(((float(np.maximum(ens.P[q, s["brawler"] - BASE_ID] - meu[q], 0).mean()), s) for s in subir),
                   key=lambda x: -x[0])
    quem = ajuda[0][1] if ajuda and ajuda[0][0] > 0.001 else None
    return {"modo": mod.MODOS[m], "nome": MODOS[mod.MODOS[m]], "pontos": round(100 * d, 1),
            "brawler": quem["brawler"] if quem else None, "brawler_nome": quem["nome"] if quem else None}


class Melhorias:
    """Guarda um ensaio por faixa de rank (refeito de 6 em 6 horas, em segundo plano: ~2 s de conta)."""
    VALE = 6 * 3600

    def __init__(self, pasta_dias, log=lambda *a: None):
        self.pasta, self.log = pasta_dias, log
        self._e, self._lock = {}, threading.Lock()
        self._rot_f = os.path.join(os.path.dirname(pasta_dias.rstrip("/")), "rotacao.json")
        self._rot = None

    def ensaio(self, motor):
        """O ensaio do rank do motor. Velho: serve-se na mesma e refaz-se em segundo plano; só a 1.ª vez se espera."""
        k = motor.nome_faixa
        e = self._e.get(k)
        if e is None:
            with self._lock:
                return self._e.get(k) or self._fazer(motor)
        if time.time() - e.feito >= self.VALE and self._lock.acquire(blocking=False):
            def bg():
                try:
                    self._fazer(motor)
                except Exception as x:                          # fica o anterior, tenta no próximo pedido
                    self.log(f"melhorias: {x!r}")
                finally:
                    self._lock.release()
            threading.Thread(target=bg, daemon=True, name="melhorias").start()
        return e

    def _fazer(self, motor):
        t0 = time.time()
        bat = batalhas_recentes(self.pasta)
        e = Ensaio(motor, bat)
        self._e[motor.nome_faixa] = e
        self._ver_rotacao(bat)
        self.log(f"melhorias: {len(e.P)} drafts de {motor.nome_faixa} em {time.time() - t0:.1f} s")
        return e

    def de(self, motor, perfil, nomes, classes, todos=None):
        return aconselhar(self.ensaio(motor), motor, perfil, nomes, classes, todos)

    # --- mapas que entram na rotação do Ranked ------------------------------------------------------------
    def _ver_rotacao(self, bat, agora=None):
        """Aponta quando se viu cada mapa pela primeira e pela última vez. Conta a partir de 0,5 % dos jogos."""
        if len(bat) < 5000:
            return
        agora = agora or time.time()
        rot = self._ler_rotacao()
        primeira = not rot
        ids, n = np.unique(bat["mapa"], return_counts=True)
        for i, k in zip(ids, n):
            if k >= 0.005 * len(bat):
                x = rot.setdefault(str(int(i)), {"desde": 0 if primeira else int(agora)})
                if x.get("visto") and agora - x["visto"] > 5 * 86400:
                    x["desde"] = int(agora)                          # esteve fora e voltou
                x["visto"] = int(agora)
        self._rot = rot
        try:
            with open(self._rot_f + ".tmp", "w") as f:
                json.dump(rot, f)
            os.replace(self._rot_f + ".tmp", self._rot_f)
        except OSError:
            pass

    def _ler_rotacao(self):
        if self._rot is None:
            try:
                with open(self._rot_f) as f:
                    self._rot = json.load(f)
            except (OSError, ValueError):
                self._rot = {}
        return self._rot

    def mapas_novos(self, agora=None, dias=4):
        """[(id, desde)] dos mapas que entraram no Ranked nos últimos dias."""
        agora = agora or time.time()
        return sorted(((int(k), x["desde"]) for k, x in self._ler_rotacao().items()
                       if x.get("desde") and agora - x["desde"] < dias * 86400), key=lambda t: -t[1])
