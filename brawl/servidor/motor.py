"""Motor de draft: recebe o estado do draft e devolve bans e picks recomendados, com a evidência.

Usa o modelo treinado (modelo.py): força de cada brawler no mapa e na faixa de rank, sinergia de cada par de colegas
e confronto com cada inimigo, tudo em log-odds e já separado do nível dos jogadores.

  valor(c) = força(c) + Σ sinergia com os colegas já escolhidos + Σ confronto com os inimigos já escolhidos
             + o que se espera dos lugares que faltam: cada inimigo que falta sai da distribuição do que se joga de
               facto neste mapa e nesta faixa quando está livre (e reage aos nossos picks como os jogadores reais)

O que se mediu (22/12/2026, 12,6 milhões de jogos):
  - Sem ninguém de Mítico para cima no lobby, os picks são todos ao mesmo tempo e podem repetir-se nas duas equipas
    (30 % de espelhos); com um Mítico, um de cada vez e sem repetidos (0 espelhos em 12 milhões).
  - Os jogadores quase não respondem aos picks: o peso do counter na escolha deles é 0,1 (às cegas) a 0,3. O motor
    antigo contava com a resposta perfeita e tirava valor a bons picks por causa de counters que quase ninguém faz.
  - Nas escolhas às cegas descontava-se risco de counter quando ninguém vê os teus picks: aí não se desconta nada,
    conta-se com o que os inimigos costumam jogar.
Para os melhores candidatos avaliam-se TODAS as equipas inimigas possíveis (até ~200 mil trios), cada uma com a sua
probabilidade: daí saem a % média, o pior caso plausível (1 em cada 10) e o melhor.
"""
import copy
import itertools
import json
import math
import threading

import numpy as np

import modelo as mod
import impacto

BASE_ID = mod.BASE_ID
B = mod.B
MIN_N = 40.0            # mínimo de batalhas de um par para o mostrar como razão
MIN_BRAWLER = 300.0     # jogos (com peso) para um brawler poder ser sugerido
BETA_VEZ = 0.6          # peso do counter nos picks deles que ainda vêm, um de cada vez (medido ~0,25 em média, com
                        # metade dos nossos picks à vista; um pouco acima, por segurança)
# peso do inimigo que responde de propósito ao teu pick, pelos picks que lhes faltam. Medido com um modelo à parte e dias
# que o motor não viu (1.º pick, 1800 drafts): 0,3 perde 0,5 pontos contra o que os inimigos escolheram de facto e ganha
# 0,8 contra quem responde sempre com o melhor counter; com 0,5 ou mais só se perde na média
ATENTO = {3: 0.3, 2: 0.25, 1: 0.2}
BETA_ATENTO = 8.0       # quanto esse inimigo procura o counter (log-odds x 8: +7 pontos no confronto = 9x mais provável)
GAMA_PAR = 1.0          # peso da sinergia nas escolhas de quem ainda vai escolher (medido 0,7 a 3)
AVERSAO = 0.12          # um de cada vez, com 2+ picks deles por vir: quanto a nota se aproxima do pior caso plausível
N_CENARIOS = 6          # candidatos avaliados contra todas as equipas inimigas possíveis
# Picks raros. Um brawler que quase ninguém escolhe num mapa é escolhido sobretudo por quem é muito bom com ele: a % de
# vitórias parece melhor do que é, e o 1.º da lista era um destes em metade dos drafts (a 24/12, uma Bibi em Dry Season,
# 1 em 500 picks). Medido em 471 mil jogos de dias que o modelo não viu, só quando estavam no topo da lista: abaixo de
# 0,15 % dos picks prometia 62 % e dava 57 % (o mesmo que a escolha normal seguinte, e isto nas mãos de especialistas);
# de 0,15 a 0,3 %, menos 2 pontos. E em 2,2 milhões de jogos com o histórico do jogador, quem os usa uma vez por outra
# perde mais ~1 ponto do que com um brawler popular. (pick rate, pontos de otimismo, pontos por não o jogares muito)
RAROS = ((0.0009, 5.6, 1.4), (0.0022, 2.2, 1.0), (0.004, 1.0, 0.9), (0.008, 0.6, 0.4), (0.015, 0.0, 0.3), (0.03, 0.0, 0.0))
MIN_PICKS = 0.0015      # abaixo disto não se sugere a quem não o joga com regularidade
JOGOS_REGULAR = 5       # jogos no Ranked com ele para contar como teu
ORDEM = [0, 1, 1, 0, 0, 1]   # quem escolhe em cada pick (0 = equipa que escolhe primeiro)
FAIXAS = {k: i for i, k in enumerate(mod.FAIXAS)}


def logit(p):
    p = min(0.995, max(0.005, p))
    return math.log(p / (1 - p))


def sigm(x):
    return 1 / (1 + math.exp(-x))


def _sig(x):
    return 1 / (1 + np.exp(-x))


def pontos(x):
    """log-odds -> pontos percentuais perto de 50 %."""
    return round(float(x) * 25, 1)


class Contexto:
    """Tudo o que o modelo sabe para um mapa (ou só o modo, ou nada) e uma faixa de rank."""

    def __init__(self, M, faixa, linhas, modo):
        if len(linhas) == 0:
            linhas = np.arange(len(M["ids"]))
        self.s = M["F"][faixa, linhas].mean(0).astype(np.float64)
        self.n = M["nF"][:, linhas].sum((0, 1)).astype(np.float64)
        ms = [modo] if modo is not None else range(M["K"].shape[0])
        self.K = M["K"][ms].mean(0).astype(np.float64)
        self.C = M["C"][ms].mean(0).astype(np.float64)
        self.nK, self.nC = M["nK"][ms].sum(0), M["nC"][ms].sum(0)
        self.pop = M["pop"][faixa, linhas].mean(0).astype(np.float64)
        self.ban = M["ban"][faixa, linhas].mean(0).astype(np.float64)
        r = np.array(RAROS)
        lp = np.log(np.maximum(self.pop, 1e-6))
        self.raro = -np.interp(lp, np.log(r[:, 0]), r[:, 1]) / 25
        self.pouco_teu = -np.interp(lp, np.log(r[:, 0]), r[:, 2]) / 25
        self.vale = M["nF"].sum((0, 1)) >= MIN_BRAWLER          # brawlers que se jogam no Ranked
        self.todos = [int(i) + BASE_ID for i in np.flatnonzero(self.vale)]


class Motor:
    def __init__(self, dados, M, faixa="todos"):
        """dados = a faixa em dados.json (contagens para mostrar); M = matrizes de modelo.exportar()."""
        self.d = dados or {}
        self.M = M
        self.nome_faixa = faixa
        self.faixa = FAIXAS.get(faixa, 0)
        self.glob = self.d.get("global") or {"n": float(M["batalhas"])}
        self.linha = {int(x): i for i, x in enumerate(M["ids"])}
        self._ctx, self._memo, self._lock = {}, {}, threading.Lock()
        self._trios = {}
        self.metricas, self.nomes = self.d, {}

    # --- o que o modelo diz de um mapa ---------------------------------------------------------------
    def _niveis(self, mapa_id, modo):
        i = self.linha.get(int(mapa_id)) if mapa_id is not None else None
        md = mod.MODOS.index(modo) if modo in mod.MODOS else None
        if i is not None:
            md = int(self.M["modo"][i])
        k = (i, md)
        c = self._ctx.get(k)
        if c is None:
            lin = np.array([i]) if i is not None else np.flatnonzero(self.M["modo"] == md) if md is not None else np.arange(0)
            c = self._ctx[k] = Contexto(self.M, self.faixa, lin, md)
        return c

    def _impacto(self, ctx, estado):
        if getattr(ctx, "n_nomes", None) != len(self.nomes):
            n_nomes = len(self.nomes)
            mid = estado.get("mapa_id")
            i = self.linha.get(int(mid)) if mid is not None else None
            md = mod.MODOS[int(self.M["modo"][i])] if i is not None else None
            ctx.perfil = impacto.perfil(self, mid, md, ctx, BASE_ID)
            ctx.n_nomes = n_nomes
        return ctx.perfil

    def mapa_de(self, mapa_id, modo):
        m = self.d.get("mapas", {}).get(str(mapa_id)) if mapa_id is not None else None
        modo = modo or (m or {}).get("modo")
        return m or (self.d.get("modos", {}).get(modo) if modo else None) or self.glob

    def forca(self, ctx, b):
        """(% de vitórias esperada de b aqui contra o que se costuma jogar, n.º de batalhas)."""
        i = int(b) - BASE_ID
        if not 0 <= i < B:
            return 0.5, 0.0
        return sigm(float(ctx.s[i])), float(ctx.n[i])

    def residuo(self, ctx, tabela, a, b):
        """O que o confronto ("contra": a contra b) ou o par ("com") tem de especial, em log-odds, e em quantas
        batalhas se viu."""
        i, j = int(a) - BASE_ID, int(b) - BASE_ID
        if not (0 <= i < B and 0 <= j < B) or i == j:
            return 0.0, 0.0
        if tabela == "contra":
            return float(ctx.K[i, j]), float(ctx.nK[i, j])
        return float(ctx.C[i, j]), float(ctx.nC[i, j])

    def frequencia(self, ctx, b):
        """Hipótese de haver pelo menos um b na equipa deles, se estiver livre."""
        i = int(b) - BASE_ID
        return 1 - (1 - min(0.99, float(ctx.pop[i]))) ** 3 if 0 <= i < B else 0.0

    # --- contas ---------------------------------------------------------------------------------------
    @staticmethod
    def _ix(lista):
        return [int(b) - BASE_ID for b in lista or [] if b is not None and 0 <= int(b) - BASE_ID < B]

    def previsao(self, ctx, nossos, deles):
        """Hipótese de vitória com os picks conhecidos (os que faltam contam como a média do que se joga)."""
        return sigm(self._margem(ctx, self._ix(nossos), self._ix(deles)))

    @staticmethod
    def _margem(ctx, O, E):
        z = float(ctx.s[O].sum() - ctx.s[E].sum())
        for a, b in itertools.combinations(O, 2):
            z += ctx.C[a, b]
        for a, b in itertools.combinations(E, 2):
            z -= ctx.C[a, b]
        for a in O:
            for e in E:
                z += ctx.K[a, e]
        return float(z)

    def _dist(self, ctx, fora, extra):
        """Distribuição de um pick: o que se joga (quando está livre), com o ajuste extra [.., B] em log."""
        lp = np.log(ctx.pop + 1e-9)
        lp = np.where(ctx.vale, lp, -40.0)
        lp[list(fora)] = -40.0
        u = lp + extra
        u = u - u.max(-1, keepdims=True)
        p = np.exp(u)
        return p / p.sum(-1, keepdims=True)

    def _com_atento(self, ctx, pe, fora, contra, com, nE):
        """Junta à distribuição do que se joga a de um inimigo que vê o teu pick e escolhe o que lhe ganha. A 23/12 o
        Trunfo mandou abrir com um pick que em média ganhava 57 %, mas com counters claros por sair: a média conta
        com inimigos distraídos (medido: respondem pouco), e um 1.º pick tem de aguentar também os que respondem."""
        w = ATENTO.get(min(3, nE), 0.4)
        extra = BETA_ATENTO * (contra + 0.5 * com + 0.5 * ctx.s[None, :])
        return (1 - w) * pe + w * self._dist(ctx, fora, np.where(pe > 0, extra, -40.0))

    def _valores(self, ctx, O, E, X, cego, nE, nA):
        """Valor de cada brawler como nosso próximo pick: margem esperada da equipa em log-odds."""
        s, K, C = ctx.s, ctx.K, ctx.C
        com_eq = C[:, O].sum(1) if O else np.zeros(B)              # sinergia de cada um com os nossos já escolhidos
        contra_e = K[:, E].sum(1) if E else np.zeros(B)
        direto = s + com_eq + contra_e
        base = self._margem(ctx, O, E)
        total = base + direto
        fut_e = np.zeros(B)
        pe = None
        if nE:
            # um inimigo que falta: vale a força dele, a sinergia com os deles e o confronto com os nossos (e com c)
            com_d = C[:, E].sum(1) if E else np.zeros(B)
            contra_o = K[:, O].sum(1) if O else np.zeros(B)
            beta = 0.0 if cego else BETA_VEZ
            fora = set(X) | set(E) | (set() if cego else set(O))
            extra = beta * (contra_o[None, :] + K.T) + GAMA_PAR * com_d[None, :]     # K.T[c, e] = vantagem de e sobre c
            if not cego:
                extra = extra + np.where(np.eye(B, dtype=bool), -40.0, 0.0)       # não pode repetir c
            pe = self._dist(ctx, fora, extra)
            if not cego:
                pe = self._com_atento(ctx, pe, fora, contra_o[None, :] + K.T, com_d[None, :], nE)
                np.fill_diagonal(pe, 0.)
                pe /= np.maximum(pe.sum(1, keepdims=True), 1e-12)
            fut_e = nE * (pe * ((s + com_d + contra_o)[None, :] + K.T)).sum(1)
            total = total - fut_e
        fut_a = np.zeros(B)
        if nA:
            fora = set(X) | set(O) | (set() if cego else set(E))
            extra = GAMA_PAR * (com_eq[None, :] + C) + np.where(np.eye(B, dtype=bool), -40.0, 0.0)
            pa = self._dist(ctx, fora, extra)
            fut_a = nA * (pa * (direto[None, :] + C)).sum(1)
            total = total + fut_a
        return {"total": total, "direto": direto, "pe": pe, "fut_e": fut_e, "fut_a": fut_a}

    def _combos(self, m, k):
        """Índices de todos os grupos de k entre m (guardados: são sempre os mesmos)."""
        c = self._trios.get((m, k))
        if c is None:
            if k == 1:
                c = (np.arange(m),)
            elif k == 2:
                c = np.triu_indices(m, 1)
            else:
                i, j = np.triu_indices(m, 1)
                rep = m - 1 - j
                a, b = np.repeat(i, rep), np.repeat(j, rep)
                ini = np.repeat(np.cumsum(rep) - rep, rep)
                c = (a, b, b + 1 + np.arange(len(a)) - ini)
            c = tuple(x.astype(np.int32) for x in c)
            self._trios[(m, k)] = c
        return c

    def _trios_partilhados(self, ctx, O, pe):
        """Mesmos trios para todos os candidatos, antes de excluir o próprio pick.
        As forças e três sinergias de cada trio calculam-se uma única vez.
        """
        pool = np.flatnonzero((pe > 1e-7).any(axis=0))
        if len(pool) < 3:
            return None
        a, b, d = (pool[q] for q in self._combos(len(pool), 3))
        x = ctx.s + ctx.K[:, O].sum(1)
        z = x[a]+x[b]+x[d]+ctx.C[a,b]+ctx.C[a,d]+ctx.C[b,d]
        def avaliar(c, margem):
            p = np.where(pe[c] > 1e-7, pe[c], 0.)
            n = int(np.count_nonzero(p))
            if n < 3:
                return None
            # Exclusões com peso zero. O produto normalizado equivale à soma de logs.
            w = p[a]*p[b]*p[d]
            w /= w.sum()
            k = ctx.K[:,c].copy()
            pr = _sig(margem - z - k[a] - k[b] - k[d])
            h = np.bincount(np.clip((pr*400).astype(np.int32),0,399),w,400).cumsum()
            lo, hi = (np.searchsorted(h, [.10,.90])+.5)/400
            return float((w*pr).sum()), float(lo), float(hi), math.comb(n,3)
        return avaliar

    def _cenarios(self, ctx, c, O, E, pe_c, nE, margem_sem_futuro, quais=False):
        """Todas as equipas inimigas possíveis contra o pick c: (média, pior caso 1 em 10, melhor 1 em 10, quantas).
        quais: junta a equipa mais provável entre as 10 % piores para nós e entre as 10 % melhores."""
        pool = np.flatnonzero(pe_c > 1e-7)
        if len(pool) < nE:
            return None
        Oc = O + [c]
        x = ctx.s[pool] + ctx.K[np.ix_(pool, Oc)].sum(1)
        if E:
            x = x + ctx.C[np.ix_(pool, E)].sum(1)
        x = x.astype(np.float32)
        lw = np.log(pe_c[pool]).astype(np.float32)
        ix = self._combos(len(pool), nE)
        z, w = x[ix[0]].copy(), lw[ix[0]].copy()
        for q in ix[1:]:
            z += x[q]
            w += lw[q]
        if nE > 1:
            CC = ctx.C[np.ix_(pool, pool)].astype(np.float32).ravel()
            m = len(pool)
            for a, b in itertools.combinations(ix, 2):
                z += CC[a.astype(np.int64) * m + b]
        w = np.exp(w - w.max())
        w /= w.sum()
        p = _sig(margem_sem_futuro - z)
        media = float((w * p).sum())
        h = np.bincount(np.clip((p * 400).astype(np.int32), 0, 399), w, 400).cumsum()
        pior = (int(np.searchsorted(h, 0.10)) + 0.5) / 400
        melhor = (int(np.searchsorted(h, 0.90)) + 0.5) / 400
        if quais:
            def uma(mask):
                k = int(np.argmax(np.where(mask, w, -1)))
                return [int(pool[x[k]]) + BASE_ID for x in ix]
            return media, pior, melhor, len(p), uma(p <= pior), uma(p >= melhor)
        return media, pior, melhor, len(p)

    def contra_provaveis(self, estado, n=6):
        """Os nossos picks já feitos contra as equipas inimigas possíveis (picks deles por ver): percentagem média,
        pior e melhor caso, os inimigos mais prováveis neste mapa e quanto cada um nos ganha ou perde.
        É o que se pode saber nos lobbies em que todos escolhem ao mesmo tempo e os picks deles nunca se veem."""
        ctx = self._niveis(estado.get("mapa_id"), estado.get("modo"))
        O, E, X = self._ix(estado.get("nossos"))[:3], self._ix(estado.get("deles"))[:3], self._ix(estado.get("bans"))
        nE = 3 - len(E)
        if not O or not nE:
            return None
        cego = bool(estado.get("simultaneo"))
        extra = GAMA_PAR * ctx.C[:, E].sum(1) if E else np.zeros(B)
        if not cego:
            extra = extra + BETA_VEZ * ctx.K[:, O].sum(1)
        pe = self._dist(ctx, set(X) | set(E) | (set() if cego else set(O)), extra)
        r = self._cenarios(ctx, O[-1], O[:-1], E, pe, nE, self._margem(ctx, O, E) + estado.get("ajuste_plano", 0.), quais=True)
        if not r:
            return None
        ver = 1 - (1 - pe) ** nE
        ordem = [int(e) for e in np.argsort(-pe)[:max(n, 25)] if pe[e] > 0.002]
        return {"prob": round(r[0], 3), "pior": round(r[1], 3), "melhor": round(r[2], 3), "cenarios": r[3],
                "pior_equipa": [e + BASE_ID for e in E] + r[4], "melhor_equipa": [e + BASE_ID for e in E] + r[5],
                "provaveis": [(e + BASE_ID, float(ver[e])) for e in ordem]}

    @staticmethod
    def conforto(x):
        # Desempate conservador. Uma conta não deve anular um counter forte.
        return max(-0.08, min(0.08, float(x[0]))) if x else 0.0

    def _ajuste(self, ctx, mestria=None):
        """(log-odds a juntar à nota de cada brawler, quais não se sugerem) por serem raros neste mapa: ver RAROS."""
        teu = np.zeros(B, bool)
        for k, x in (mestria or {}).items():
            i = int(k) - BASE_ID
            if 0 <= i < B and x and x[2] >= JOGOS_REGULAR:
                teu[i] = True
        return ctx.raro + np.where(teu, 0.0, ctx.pouco_teu), (ctx.pop < MIN_PICKS) & ~teu

    # --- recomendar -----------------------------------------------------------------------------------
    def recomendar(self, estado, n=5):
        """Com memória: durante um draft chegam 3-4 leituras por segundo e os picks quase nunca mudam."""
        try:
            chave = (n, json.dumps(estado, sort_keys=True, default=str))
        except (TypeError, ValueError):
            return self._recomendar(estado, n)
        with self._lock:
            r = self._memo.get(chave)
        if r is None:
            r = self._recomendar(estado, n)
            with self._lock:
                if len(self._memo) > 400:
                    self._memo.clear()
                self._memo[chave] = r
        return copy.deepcopy(r)

    @staticmethod
    def _faltam(estado, n_o, n_e):
        """(cego, picks deles por vir depois do nosso, colegas por escolher)."""
        nA = max(0, 2 - n_o)
        if estado.get("simultaneo"):
            return True, max(0, 3 - n_e), nA
        lado = 0 if estado.get("somos_primeiros") else 1
        slot = estado.get("meu_slot")
        feitos = n_o + n_e
        ini = slot if slot else feitos + 1
        nE = sum(1 for q in ORDEM[ini:] if q != lado) if ini <= 6 else 0
        return False, min(nE, max(0, 3 - n_e)), nA

    def _solo(self, ctx, O, E, X, cego, respostas, pessoal, impacto_mapa):
        """Nota individual. Os aliados bloqueiam picks, nunca dão bónus de par.
        Os coeficientes abaixo são preferências de ordenação, não taxas de vitória.
        """
        # Uma única presa fácil não deve esconder dois confrontos perdidos.
        # Amostras pequenas convergem para neutro. Sem dados não há counter.
        k = np.where(ctx.nK >= MIN_N, ctx.K * ctx.nK / (ctx.nK + MIN_N), 0.)
        duelos = k[:, E]
        conhecidos = duelos.sum(1)
        if E:
            conhecidos += .5 * np.minimum(0., duelos.min(1))
            conhecidos += .04 * (duelos >= .06).sum(1)
        # Risco de picks por conhecer. Só quem escolhe depois de nós pode
        # responder de propósito. Às cegas, os espelhos continuam possíveis.
        futuro = np.zeros(B)
        risco = np.zeros(B)
        if len(E) < 3:
            fora = set(X + E + ([] if cego else O))
            pares = GAMA_PAR * ctx.C[:, E].sum(1)
            legal = np.zeros((B, B))
            if not cego:
                np.fill_diagonal(legal, -np.inf)
            usual = self._dist(ctx, fora, pares + legal)
            faltam = 3 - len(E)
            reagem = 0 if cego else min(respostas, faltam)
            pe = usual
            if reagem:
                normal = self._dist(ctx, fora, pares + legal + BETA_VEZ*k.T)
                atento = self._com_atento(ctx, normal, fora, k.T, pares, reagem)
                pe = usual + (atento-usual)*(reagem/faltam)
            futuro = faltam * (pe*k).sum(1)
            # Severidade quadrática: distingue um counter forte de vários ligeiros.
            risco = .35 * np.sqrt(faltam * (pe*np.minimum(k, 0.)**2).sum(1))
        nota = ctx.s + pessoal + impacto_mapa + conhecidos + futuro - risco
        return nota, conhecidos, futuro, risco

    def _recomendar(self, estado, n=5):
        """estado = {mapa_id, modo, nossos:[ids], deles:[ids], bans:[ids], somos_primeiros:bool, simultaneo:bool,
                     meu_slot:1-6, meus:[ids com nível suficiente], mestria:{id: [log-odds, vitórias, jogos]},
                     fase:'ban'|'pick', equipa:[{meus, mestria, slot, eu}] (fase de bans: tu e os amigos)}"""
        ctx = self._niveis(estado.get("mapa_id"), estado.get("modo"))
        O, E, X = self._ix(estado.get("nossos"))[:2], self._ix(estado.get("deles"))[:3], self._ix(estado.get("bans"))
        if estado.get("fase") == "ban":
            return self._bans(ctx, estado, X, n)
        cego, nE, nA = self._faltam(estado, len(O), len(E))
        v = self._valores(ctx, O, E, X, cego, nE, nA)
        pode = ctx.vale.copy()
        pode[X + O + ([] if cego else E)] = False
        if estado.get("meus") is not None:
            meus = np.zeros(B, bool)
            meus[self._ix(estado["meus"])] = True
            pode &= meus
        mestria = estado.get("mestria") or {}
        mest, raros = self._ajuste(ctx, mestria)
        # Um pick raro mas seguro contra os três ainda pode ser o melhor.
        # Em solo mantém o desconto por raridade, sem cortar a lista pelo top N.
        if not estado.get("solo") and not estado.get("duo") and (pode & ~raros).sum() >= n:
            raros[self._ix([estado.get("plano_meu")])] = False
            pode &= ~raros
        for k, x in mestria.items():
            i = int(k) - BASE_ID
            if 0 <= i < B and x and x[0]:
                mest[i] += self.conforto(x)
        atributos, producao = self._impacto(ctx, estado)
        # Ajustes de ordenação não entram na previsão de vitória.
        extra = np.clip(atributos + producao, -.08, .08)
        solo = bool(estado.get("solo"))
        duo = not solo and bool(estado.get("duo"))
        independente = solo or duo
        if independente:
            individual, duelos, futuro, risco = self._solo(ctx, O, E, X, cego, nE, mest, extra)
            # No duo só conta a sinergia medida com o parceiro, nunca com o terceiro.
            par = [i for i in self._ix([estado.get("parceiro")]) if i in O] if duo else []
            sinergia = ctx.C[:, par].sum(1)
            individual += sinergia
        elif len(O) == 2 and len(E) >= 2:
            # Distribuição das linhas com uma equipa coordenada.
            real = np.where(ctx.nK >= MIN_N, ctx.K, 0.)
            linhas = np.column_stack([np.full(B, a) for a in O] + [np.arange(B)])
            melhor = np.full(B, -np.inf)
            for perm in itertools.permutations(range(3), len(E)):
                melhor = np.maximum(melhor, real[linhas[:, perm], E].min(axis=1))
            extra += AVERSAO * np.clip(melhor, -.5, 0.)
        nota = np.where(pode, v["total"] + mest, -99.0)
        # A previsão de vitória continua a avaliar a equipa inteira. Em solo,
        # ordenar TODOS os candidatos pela nota individual antes de a calcular.
        criterio = np.where(pode, individual, -np.inf) if independente else nota + extra
        ordem = np.argsort(-criterio, kind="stable")
        ordem = ordem[nota[ordem] > -90]
        cand = []
        # O plano comum pode estar fora do top pessoal. Avaliar com o mesmo contexto.
        alvo = [] if solo else self._ix([estado.get("plano_meu")])
        # Um ou dois inimigos em falta: simular TODOS os picks legais.
        # Três: limitar o custo dos trios, incluindo mais opções em empates.
        limite = max(n, N_CENARIOS)
        if not independente and nE == 3 and len(ordem) > limite:
            bruto = (nota + extra)[ordem]
            limite = max(limite, min(10, int((bruto >= bruto[0] - .12).sum())))
        avaliar = list(ordem[:n] if independente else ordem[:limite] if nE == 3 else ordem)
        if alvo and pode[alvo[0]] and alvo[0] not in avaliar:
            avaliar.append(alvo[0])
        trios = self._trios_partilhados(ctx, O, v["pe"]) if nE == 3 and not E and len(avaliar) >= 3 else None
        for c in avaliar:
            c = int(c)
            cen = None
            if nE:
                margem = float(v["total"][c] + v["fut_e"][c]) + mest[c]
                cen = trios(c, margem) if trios else self._cenarios(ctx, c, O, E, v["pe"][c], nE, margem)
            z = float(nota[c])
            if cen:
                z = logit(cen[0])
                if not cego and nE >= 2:
                    z += AVERSAO * (logit(cen[1]) - z)
            cand.append((float(individual[c]) if independente else z + float(extra[c]), c, cen))
        cand.sort(key=lambda t: (bool(alvo and t[1] != alvo[0]), -t[0]))
        out = []
        for z, c, cen in cand[:n]:
            ms = mestria.get(c + BASE_ID) or mestria.get(str(c + BASE_ID))
            item = self._formatar(ctx, c, O, E, v, nE, cen, ms, float(nota[c]))
            item["avaliacao"] = {
                "id": c + BASE_ID, "nota": round(100*sigm(z), 1),
                "mapa": round(100*sigm(float(ctx.s[c] + atributos[c] + producao[c])), 1),
                "pessoal": pontos(self.conforto(ms)) if ms else None,
                "jogos_mapa": ms[3] if ms and len(ms)>3 else None,
                "atributos": pontos(atributos[c]), "producao": pontos(producao[c]),
                "linhas": pontos(extra[c]-np.clip(atributos[c]+producao[c], -.08, .08)),
                "contra": pontos(ctx.K[c,E].sum()), "pares": pontos(ctx.C[c,O].sum()),
                "raridade": pontos(mest[c]-self.conforto(ms)),
                "risco": pontos(z-extra[c]-(logit(cen[0]) if cen else nota[c])),
                "plano": bool(alvo and c == alvo[0])}
            if independente:
                item["com"] = {str(i + BASE_ID): item["com"][str(i + BASE_ID)] for i in par
                               if str(i + BASE_ID) in item["com"]}
                item["avaliacao"].update(solo=solo, duo=duo, pares=pontos(sinergia[c]), contra=pontos(duelos[c]),
                                         futuro=pontos(futuro[c]), risco=-pontos(risco[c]))
            out.append(item)
        return out

    def _formatar(self, ctx, c, O, E, v, nE, cen, mestria, nota):
        i = lambda x: int(x) + BASE_ID
        out = {
            "brawler": i(c), "prob": round(cen[0] if cen else sigm(nota), 3), "n": round(float(ctx.n[c])),
            "mapa": round((sigm(float(ctx.s[c])) - 0.5) * 100, 1),
            "contra": {str(i(e)): [pontos(ctx.K[c, e]), round(float(ctx.nK[c, e]))] for e in E if ctx.nK[c, e] >= MIN_N},
            "com": {str(i(a)): [pontos(ctx.C[c, a]), round(float(ctx.nC[c, a]))] for a in O if ctx.nC[c, a] >= MIN_N},
            "risco": 0.0,
        }
        if nE:
            pe = v["pe"][c]
            peso = pe * np.maximum(0, ctx.K[:, c])                 # quem lhe ganha e aparece mesmo
            ruins = [int(e) for e in np.argsort(-peso)[:3] if ctx.K[e, c] >= 0.06 and pe[e] >= 0.01 and ctx.nK[e, c] >= MIN_N]
            peso = pe * np.maximum(0, ctx.K[c])
            bons = [int(e) for e in np.argsort(-peso)[:3] if ctx.K[c, e] >= 0.06 and pe[e] >= 0.01 and ctx.nK[c, e] >= MIN_N]
            out["perigos"] = [[i(e), pontos(ctx.K[c, e]), round(1 - (1 - float(pe[e])) ** nE, 3)] for e in ruins[:2]]
            out["presas"] = [[i(e), pontos(ctx.K[c, e]), round(1 - (1 - float(pe[e])) ** nE, 3)] for e in bons[:2]]
        if cen:
            out["pior"], out["melhor"], out["cenarios"] = round(cen[1], 3), round(cen[2], 3), cen[3]
        if mestria:
            d, vit, n = mestria[:3]
            out["mestria"] = [pontos(self.conforto(mestria)), vit, n]
        return out

    # Bans. O trio que vocês vão jogar sai da mesma conta que dá os picks a seguir (por isso nunca se contradizem);
    # esses brawlers não se banem. Dos outros, bane-se o que faz mais estragos do lado deles: a força no mapa, o que ganha
    # aos vossos três e a frequência com que o jogam. Medido a 25/12 em 11,6 M de bans de Diamante: contar os três picks
    # em vez de só o teu separa muito melhor os bans que ajudam (z 16 contra 10).
    ANTES = {1: 0, 2: 1, 3: 1, 4: 2, 5: 2, 6: 3}         # picks deles antes de cada pick nosso (Mítico: 1-2-2-1)

    def _slots_membros(self, estado, membros):
        """O número do pick de cada membro (None às cegas). Sem se saber a ordem dentro da equipa, a dos lados."""
        if estado.get("simultaneo"):
            return [None] * len(membros)
        lado = [1, 4, 5] if estado.get("somos_primeiros") else [2, 3, 6]
        sl = [m.get("slot") if m.get("slot") in self.ANTES else None for m in membros]
        for i, q in enumerate(sl):
            if q is None:
                sl[i] = next((k for k in lado if k not in sl), lado[-1])
        return sl

    def plano_bans(self, estado):
        """estado["equipa"]: [{"meus", "mestria", "slot", "eu"}] de quem se sabe o que tem (tu e os amigos com o Trunfo).
        {"trio": [ids pela ordem dos membros], "guardar": [ids que ninguém deve banir], "chega": [hipótese de cada um]}
        Às cegas (Diamante) o trio é vosso se ninguém o banir; um de cada vez (Mítico) só conta como vosso se
        provavelmente ainda lá estiver na vez de quem o joga."""
        eq = estado.get("equipa") or [{"meus": x, "eu": i == 0} for i, x in enumerate(
            estado.get("equipa_meus") or ([estado["meus"]] if estado.get("meus") else []))]
        eq = [m for m in eq[:3] if m.get("meus")]
        nada = {"trio": [], "guardar": [], "chega": [], "membros": eq}
        if not eq:
            return nada
        ctx = self._niveis(estado.get("mapa_id"), estado.get("modo"))
        sl = self._slots_membros(estado, eq)
        e = {k: v for k, v in estado.items() if k not in ("equipa", "equipa_meus", "meus", "mestria", "fase")}
        e.update(nossos=[], deles=[])
        if sl[0] is not None:
            e["meu_slot"] = min(sl)
        if len(eq) == 1:
            trio = [x["brawler"] for x in self.recomendar({**e, "meus": eq[0]["meus"], "mestria": eq[0].get("mestria") or {}}, 1)]
        else:
            # pela ordem dos picks, como no plano dos picks: num empate, a mesma pessoa fica com o mesmo brawler
            o = sorted(range(len(eq)), key=lambda i: sl[i] or 0)
            r = self.conjunto(e, [{**eq[i], "slot": sl[i]} for i in o])
            trio = [r[o.index(i)] for i in range(len(eq))] if r else None
        if not trio:
            return nada
        chega = [1.0 if q is None else float((1 - min(0.9, ctx.pop[b - BASE_ID])) ** self.ANTES[q]) for b, q in zip(trio, sl)]
        return {"trio": trio, "guardar": [b for b, c in zip(trio, chega) if c >= 0.8], "chega": chega, "membros": eq}

    def _bans(self, ctx, estado, X, n):
        plano = estado.get("plano") or self.plano_bans(estado)
        pe = 1 - (1 - np.minimum(ctx.pop, 0.9)) ** 3
        outros = np.minimum(0.95, ctx.ban * 5 / 6)           # os bans são escondidos: o que outro já bane é um ban deitado fora
        trio = [b - BASE_ID for b in plano["trio"]]
        contra = np.maximum(0, np.where(ctx.nK[:, trio] >= MIN_N, ctx.K[:, trio], 0.)).mean(1) if trio else np.zeros(B)
        # Um só adversário que ganha a duas linhas é uma ameaça coletiva.
        comum = np.zeros(B)
        if len(trio) >= 2:
            ganho = np.where(ctx.nK[:, trio] >= MIN_N, ctx.K[:, trio], 0.)
            comum = np.maximum(0., np.sort(ganho, axis=1)[:, -2])
        # Valor incremental face à alternativa típica que eles podem jogar.
        attr, prod = self._impacto(ctx, estado)
        ameaca = ctx.s + np.clip(attr + prod, -.08, .08) + 0.6 * contra + 0.3 * comum
        livres = ctx.vale.copy()
        livres[X] = False
        peso = np.where(livres, ctx.pop, 0.)
        media = np.dot(ameaca, peso) / max(peso.sum(), 1e-9)
        valor = pe * (ameaca - media)
        for b, c in zip(trio, plano["chega"]):               # pode já não cá chegar: banir custa-vos o que ele vos dava
            valor[b] -= c * max(0.0, float(ctx.s[b]))
        valor = np.where(ctx.vale, valor * (1 - outros), -99.0)
        valor[X + [b - BASE_ID for b in plano["guardar"]]] = -99.0
        meu = next((b for b, m in zip(trio, plano["membros"]) if m.get("eu")), None)
        topo = max(1e-9, float(valor.max()))
        out = []
        for b in np.argsort(-valor)[:n]:
            b = int(b)
            if valor[b] <= -90:
                break
            r = {"brawler": b + BASE_ID, "prob": round(sigm(float(ctx.s[b])), 3), "n": round(float(ctx.n[b])),
                 "pick_rate": round(float(pe[b]), 3), "ban_rate": round(float(ctx.ban[b]), 3)}
            # quanto vale o ban (100 = o melhor) e a quem de vocês ele ganha: a % de vitórias sozinha não explica a ordem
            r["margem_ban"] = pontos(valor[b])
            r["ban"] = max(1, round(100 * float(valor[b]) / topo)) if valor[b] > 0 else 1
            pior = max(trio, key=lambda t: ctx.K[b, t]) if trio else None
            if pior is not None and ctx.nK[b, pior] >= MIN_N and ctx.K[b, pior] >= 0.06:
                r["ganha_a"] = pior + BASE_ID
            if meu is not None and ctx.nK[b, meu] >= MIN_N and ctx.K[b, meu] >= 0.06:
                r["ganha_ao_teu"] = [meu + BASE_ID, pontos(ctx.K[b, meu])]
            out.append(r)
        return out

    # --- equipa com amigos -----------------------------------------------------------------------------
    def conjunto(self, estado, membros, n_cada=None):
        """Todos os pares/trios legais, depois respostas à equipa inteira.
        O cache pertence à versão do modelo. Não depende do telefone que pediu o plano.
        """
        if not 1 <= len(membros) <= 3:
            return None
        e = {k: estado.get(k) for k in ("mapa_id", "modo", "nossos", "deles", "bans",
                                        "simultaneo", "somos_primeiros", "meu_slot", "classes")}
        ms = [{k: m.get(k) for k in ("meus", "mestria", "slot")} for m in membros]
        chave = ("equipa", json.dumps([e, ms], default=str))
        with self._lock:
            if chave in self._memo:
                return copy.deepcopy(self._memo[chave])
        r = self._conjunto(e, ms)
        with self._lock:
            if len(self._memo) >= 400:
                self._memo.clear()
            self._memo[chave] = copy.deepcopy(r)
        return r

    def _conjunto(self, estado, membros):
        ctx = self._niveis(estado.get("mapa_id"), estado.get("modo"))
        O, E, X = (self._ix(estado.get(k)) for k in ("nossos", "deles", "bans"))
        if len(O) + len(membros) > 3:
            return None
        cego = bool(estado.get("simultaneo"))
        nE = max(0, 3 - len(E))
        pode = ctx.vale.copy()
        pode[X + O + ([] if cego else E)] = False
        # A força dos adversários futuros é contabilizada UMA vez por equipa.
        attr, prod = self._impacto(ctx, estado)
        direto = ctx.s + ctx.C[:, O].sum(1) + ctx.K[:, E].sum(1) + np.clip(attr + prod, -.08, .08)
        # Incluir a resposta típica no primeiro passe, antes de limitar a simulação.
        esperado = np.zeros(B)
        if nE:
            pe0 = self._dist(ctx, set(X + E + ([] if cego else O)), GAMA_PAR * ctx.C[:, E].sum(1))
            esperado = nE * (pe0[:, None] * ctx.K).sum(0)
        ls, ns = [], []
        for m in membros:
            q = pode.copy()
            if m.get("meus") is not None:
                mm = np.zeros(B, bool)
                mm[self._ix(m["meus"])] = True
                q &= mm
            if not q.any():
                return None
            ajuste, _ = self._ajuste(ctx, m.get("mestria"))
            for k, x in (m.get("mestria") or {}).items():
                i = int(k) - BASE_ID
                if 0 <= i < B:
                    ajuste[i] += self.conforto(x)
            ls.append(np.flatnonzero(q))
            ns.append(np.where(q, direto + ajuste, -np.inf))
        if len(ls) == 1:
            return [int(ns[0].argmax()) + BASE_ID]
        # np.ix_ evita construir uma cópia das três grelhas de índices.
        ix = np.ix_(*ls)
        T = sum(nt[a] - esperado[a] for nt, a in zip(ns, ix))
        for a, b in itertools.combinations(ix, 2):
            T += np.where(a == b, -np.inf, ctx.C[a, b])
        if not np.isfinite(T.max()):
            return None
        # Até seis permutações por trio. Limitamos a simulação, não a lista de cada jogador.
        flat = T.ravel()
        k = min(144, flat.size)
        melhores = np.argpartition(-flat, k-1)[:k]
        ordem = melhores[np.lexsort((melhores, -flat[melhores]))]
        grupos, notas, vistos = [], [], set()
        for idx in ordem:
            if not np.isfinite(flat[idx]):
                break
            t = tuple(int(a[i]) for a, i in zip(ls, np.unravel_index(idx, T.shape)))
            chave = tuple(sorted(t))
            if chave in vistos:
                continue
            vistos.add(chave)
            grupos.append(t)
            notas.append(flat[idx] + esperado[list(t)].sum())
            if len(grupos) == 24:
                break
        equipas = np.array([O + list(t) for t in grupos])
        notas = np.array(notas)
        # Um único papel nas três linhas reduz as opções de rotação. Apenas desempate.
        classes = estado.get("classes") or {}
        if equipas.shape[1] == 3 and classes:
            for i, t in enumerate(equipas):
                papeis = {classes.get(int(b) + BASE_ID) for b in t}
                if len(papeis) == 1 and None not in papeis:
                    notas[i] -= 0.02
        if nE:
            # Distribuição por equipa: em Diamante o adversário não vê a nossa composição.
            contra = ctx.K[:, equipas].sum(2).T
            pares = ctx.C[:, E].sum(1)
            fora = set(X + E)
            extra = GAMA_PAR * pares + (0. if cego else BETA_VEZ) * contra
            if not cego:
                extra[np.arange(len(grupos))[:, None], equipas] = -np.inf
            pe = self._dist(ctx, fora, extra)
            if not cego:
                pe = self._com_atento(ctx, pe, fora, contra, pares, nE)
            ganho = ctx.s + pares + contra
            media = (pe * ganho).sum(1)
            notas -= nE * media
            # Risco de uma resposta que ganha a dois colegas, ponderado pela frequência no mapa.
            duplo = np.sort(np.where(ctx.nK[:, equipas] >= MIN_N, ctx.K[:, equipas], 0.), axis=2)[:, :, -2].T
            notas -= AVERSAO * nE * (pe * np.maximum(0., duplo)).sum(1)
        # Medir se há uma distribuição de linhas que evita sacrificar alguém.
        # Só confrontos com amostra real. Sem dados, o ajuste fica neutro.
        if len(E) >= 2 and equipas.shape[1] == 3:
            observado = np.where(ctx.nK >= MIN_N, ctx.K, 0.)
            melhor_linha = np.full(len(grupos), -np.inf)
            for perm in itertools.permutations(range(3), len(E)):
                forca = observado[equipas[:, perm], E]
                melhor_linha = np.maximum(melhor_linha, forca.min(axis=1))
            notas += AVERSAO * np.minimum(0., melhor_linha)
        melhor = grupos[int(notas.argmax())]
        return self._quem_joga(ctx, membros, ns, melhor, len(E), cego)

    def _quem_joga(self, ctx, membros, ns, trio, nE, cego):
        """O mesmo trio, dividido por quem o tem. Um de cada vez, o brawler que eles mais escolhem fica para quem
        escolhe primeiro (se o tiver): para o último, provavelmente já não estaria cá."""
        sl = [m.get("slot") for m in membros]
        if cego or any(q not in self.ANTES for q in sl):
            return [b + BASE_ID for b in trio]
        ref = [float(np.sort(nt)[-6]) for nt in ns]
        def vale(p):
            t = 0.0
            for nt, b, q, r in zip(ns, p, sl, ref):
                if nt[b] <= -90:
                    return -1e9
                falha = 1 - (1 - min(0.9, float(ctx.pop[b]))) ** max(0, self.ANTES[q] - nE)
                t += float(nt[b]) - falha * max(0.0, float(nt[b]) - max(r, -5.0))
            return t
        return [b + BASE_ID for b in max(itertools.permutations(trio), key=vale)]
