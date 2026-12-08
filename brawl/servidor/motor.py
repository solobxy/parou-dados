"""Motor de draft: recebe o estado do draft e devolve bans e picks recomendados, com a evidência.

Modelo (log-odds, tipo Bradley-Terry):
  força(c)        = logit(% vitórias de c no mapa), encolhida para o modo, o modo para o global e o
                    global para 50 % (com poucas batalhas a % puxa para a média)
  counter(c, e)   = logit(% de c contra e) - (força(c) - força(e))      -> o que o confronto acrescenta
  sinergia(c, a)  = logit(% de c com a)  - (força(c) + força(a))         -> o que o par acrescenta
  risco(c)        = o melhor counter que os inimigos ainda podem escolher contra c, a pesar pelos picks
                    inimigos que faltam depois do nosso
  total(c)        = força + Σ counters + Σ sinergias - risco   ->  probabilidade = sigmoid(total)
Os confrontos e pares só entram com peso suficiente (MIN_N); abaixo disso valem 0 (sem dados, sem palpite).
"""
import copy
import json
import math
import threading

K_PRIOR = 40.0      # força do encolhimento da % de cada brawler (em batalhas com peso)
K_PAR = 80.0        # pares (confrontos/colegas) têm mais ruído: encolhimento mais forte
# encolhimento do que um confronto ou um par de colegas acrescenta às forças (resíduo). Medido em jogos que o
# motor nunca viu (3/12/2026; treino até ao dia anterior, 1350 jogos de Mítico+ e 317 de Diamante em 3 dias):
# AUC da previsão da partida 0,561 com 20 (o valor antigo, pior do que só as forças: 0,582), 0,595 com 250,
# 0,599 com 800, 0,593 com 3000. Com 20, o ruído dos pares mudava a ordem das sugestões
K_RES = 400.0
MIN_N = 40.0        # mínimo de batalhas para um confronto/par contar
ORDEM = [0, 1, 1, 0, 0, 1]   # quem escolhe em cada pick (0 = equipa que escolhe primeiro)


def logit(p):
    p = min(0.995, max(0.005, p))
    return math.log(p / (1 - p))


def sigm(x):
    return 1 / (1 + math.exp(-x))


def _enc(nw, prior, k=K_PRIOR):
    n, w = nw if nw else (0.0, 0.0)
    return (w + k * prior) / (n + k), n


class Motor:
    def __init__(self, dados, ext=None):
        """dados = uma faixa de estatisticas.calcular()["faixas"]; ext = dados de fora (externo.py), opcional.
        Os de fora entram como opinião prévia: o mapa deles fica entre o nosso modo e o nosso mapa, e os pares
        (colegas/confrontos) deles ficam por baixo do nosso global."""
        self.d = dados
        self._memo, self._memo_lock = {}, threading.Lock()
        self.glob = dados.get("global", {})
        self.ext = ext or {}
        self.ext_pares = {"contra": self.ext.get("contra", {}), "com": self.ext.get("com", {})} if self.ext else None

    def _niveis(self, mapa_id, modo):
        m = self.d.get("mapas", {}).get(str(mapa_id)) if mapa_id is not None else None
        modo = modo or (m or {}).get("modo")
        md = self.d.get("modos", {}).get(modo) if modo else None
        em = self.ext.get("mapas", {}).get(str(mapa_id)) if mapa_id is not None else None
        return [x for x in (m, em, md, self.glob, self.ext_pares) if x]

    def mapa_de(self, mapa_id, modo):
        """Os números do mapa (ou do modo, ou globais) para pick/ban rates. Antes ficava guardado no motor pela
        última chamada a _niveis: o motor é partilhado por todos os pedidos, e com dois drafts ao mesmo tempo os
        bans de um saíam com as % de pick do mapa do outro."""
        m = self.d.get("mapas", {}).get(str(mapa_id)) if mapa_id is not None else None
        modo = modo or (m or {}).get("modo")
        md = self.d.get("modos", {}).get(modo) if modo else None
        return m or md or self.glob

    def _par(self, niveis, tabela, chave, prior):
        """% encolhida do par, do nível mais geral para o mais específico; devolve (p, n_total)."""
        p, n_tot = prior, 0.0
        k = K_PRIOR if tabela == "brawlers" else K_PAR
        for nv in reversed(niveis):
            nw = nv.get(tabela, {}).get(chave)
            if nw:
                p, n = _enc(nw, p, k)
                n_tot = max(n_tot, n)
        return p, n_tot

    def forca(self, niveis, b):
        return self._par(niveis, "brawlers", str(b), 0.5)

    def residuo(self, niveis, tabela, a, b):
        """O que o confronto (tabela "contra": a contra b) ou o par de colegas ("com") acrescenta, em log-odds, ao
        que as forças de a e b já explicam. Nível a nível, do geral para o específico, cada um comparado com as
        forças DESSE nível e encolhido para o nível de cima (score de 1 passo com prior; sem dados vale 0).
        Antes comparava a % do par (quase toda global, o mapa tem poucos jogos de cada par) com as forças do MAPA:
        um brawler fraco no mapa (Gene a 26 % no Open Business) ganhava ~+1 por cada inimigo e cada colega e
        saía recomendado em 1.º (visto em 2 rankeds reais a 3/12). Devolve (delta, n do nível com mais jogos)."""
        chave = f"{a}-{b}" if tabela == "contra" else f"{min(a, b)}-{max(a, b)}"
        r, n_tot = 0.0, 0.0
        # os pares dos dados de fora (nível sem forças próprias) comparam-se com as forças globais, não com 50 %:
        # senão um brawler forte em geral parecia fazer counter a toda a gente (medido: AUC igual, mas é o certo)
        bw = self.glob.get("brawlers") or {}
        pa, pb = _enc(bw.get(str(a)), 0.5)[0], _enc(bw.get(str(b)), 0.5)[0]
        k0 = K_RES
        for nv in reversed(niveis):
            bw = nv.get("brawlers")
            if bw:
                pa = _enc(bw.get(str(a)), pa)[0]
                pb = _enc(bw.get(str(b)), pb)[0]
            nw = nv.get(tabela, {}).get(chave)
            if not nw or not nw[0]:
                continue
            n, w = nw
            esp = logit(pa) - logit(pb) if tabela == "contra" else logit(pa) + logit(pb)
            q = sigm(esp)
            r = (w - n * q + k0 * r) / (n * q * (1 - q) + k0)
            n_tot = max(n_tot, n)
        return r, n_tot

    def avaliar(self, niveis, c, aliados, inimigos, picks_inimigos_depois, disponiveis):
        p_c, n_c = self.forca(niveis, c)
        f_c = logit(p_c)
        partes = {"mapa": f_c, "contra": {}, "com": {}, "risco": 0.0, "n": round(n_c)}
        total = f_c
        # com picks deles ainda por vir, um counter aos 1-2 inimigos conhecidos pesa menos: eles ainda respondem e a
        # equipa deles não está feita (a 8/12, no 2.º pick em Hideout, a Starr Nova a 49,5 % no mapa subiu a 2.ª
        # sugestão só por ganhar ao Grom). Grau C: ajuste de bom senso, não medido
        peso_contra = 1.0 if not picks_inimigos_depois else (0.8 if picks_inimigos_depois == 1 else 0.6)
        for e in inimigos:
            dlt, n = self.residuo(niveis, "contra", c, e)
            if n >= MIN_N:
                partes["contra"][e] = (dlt * peso_contra, round(n))
                total += dlt * peso_contra
        for a in aliados:
            dlt, n = self.residuo(niveis, "com", c, a)   # só a parte que vem do par
            if n >= MIN_N:
                partes["com"][a] = (dlt, round(n))
                total += dlt
        if picks_inimigos_depois:
            piores = []
            for e in disponiveis:
                if e == c:
                    continue
                dlt, n = self.residuo(niveis, "contra", c, e)
                if n >= MIN_N:
                    piores.append(dlt)
            piores.sort()
            # o inimigo escolhe o pior para nós, mas não é perfeito: média dos 3 piores, a 60 %
            if piores:
                r = -sum(piores[:3]) / min(3, len(piores)) * 0.6 * min(1, picks_inimigos_depois / 2)
                r = max(0.0, r)
                partes["risco"] = r
                total -= r
        partes["total"] = total
        partes["prob"] = sigm(total)
        return partes

    def recomendar(self, estado, n=5):
        """Com memória: durante um draft chegam 2-3 leituras por segundo e os picks quase nunca mudam (cada
        pick demora ~20 s); com o mesmo estado devolve a resposta já calculada (~80 ms cada no servidor).
        A memória é deste motor: quando as estatísticas recarregam, o motor novo começa vazio."""
        try:
            chave = (n, json.dumps(estado, sort_keys=True, default=str))
        except (TypeError, ValueError):
            return self._recomendar(estado, n)
        with self._memo_lock:
            r = self._memo.get(chave)
        if r is None:
            r = self._recomendar(estado, n)
            with self._memo_lock:
                if len(self._memo) > 400:
                    self._memo.clear()
                self._memo[chave] = r
        return copy.deepcopy(r)    # quem recebe pode mexer na lista sem estragar a memória

    def _recomendar(self, estado, n=5):
        """estado = {mapa_id, modo, nossos:[ids], deles:[ids], bans:[ids], somos_primeiros:bool,
                     meus:[ids com nível suficiente] (opcional), fase:'ban'|'pick'}"""
        niveis = self._niveis(estado.get("mapa_id"), estado.get("modo"))
        nossos, deles = list(estado.get("nossos", [])), list(estado.get("deles", []))
        bans = set(estado.get("bans", []))
        todos = {int(k) for nv in niveis for k in nv.get("brawlers", {})}
        usados = bans | set(nossos) | set(deles)
        disponiveis = sorted(todos - usados)
        if estado.get("fase") == "ban":
            return self._bans(niveis, disponiveis, n, self.mapa_de(estado.get("mapa_id"), estado.get("modo")))
        lado = 0 if estado.get("somos_primeiros") else 1
        feitos = len(nossos) + len(deles)
        slot = estado.get("meu_slot")   # 1..6 quando se sabe qual é a minha vez
        if estado.get("simultaneo"):
            # Diamante: todos escolhem ao mesmo tempo e os picks deles só se veem no fim: os 3 contam como "depois"
            depois = max(0, 3 - len(deles))
        elif slot:
            depois = sum(1 for q in ORDEM[slot:] if q != lado)
        else:
            depois = sum(1 for q in ORDEM[feitos + 1:] if q != lado) if feitos < 6 else 0
        candidatos = disponiveis
        if estado.get("meus"):
            meus = set(estado["meus"])
            candidatos = [c for c in disponiveis if c in meus]
        mestria = estado.get("mestria") or {}
        res = []
        for c in candidatos:
            a = self.avaliar(niveis, c, nossos, deles, depois, disponiveis)
            ms = mestria.get(c) or mestria.get(str(c))
            if ms and ms[0]:
                # o que o jogador domina conta, encolhido e limitado (ver pessoal.py)
                a["mestria"] = ms
                a["total"] += ms[0]
                a["prob"] = sigm(a["total"])
            res.append((a["total"], c, a))
        # rede de segurança: um brawler que perde claramente NESTE mapa (menos de 45 % com 300+ jogos) nunca fica
        # à frente dos outros, digam o que disserem os counters (foi assim que o Gene a 26 % apareceu em 1.º)
        res.sort(key=lambda x: (not (x[2]["n"] >= 300 and sigm(x[2]["mapa"]) < 0.45), x[0]), reverse=True)
        # e abaixo de 50 % neste mapa (com 300+ jogos) nunca fica nas 3 primeiras, se houver 3 melhores do que isso
        bons = [x for x in res if not (x[2]["n"] >= 300 and sigm(x[2]["mapa"]) < 0.5)]
        if len(bons) >= 3:
            res = bons[:3] + [x for x in res if x not in bons[:3]]
        return [self._formatar(c, a) for _, c, a in res[:n]]

    def _bans(self, niveis, disponiveis, n, m):
        """Banir quem é forte NESTE mapa e aparece muito (escolhido ou banido pelos outros).
        Forte mas raro não vale um ban; muito banido sem ganhar muito também não."""
        res = []
        total_n = max(1.0, m.get("n", 1.0))
        for b in disponiveis:
            p, nb = self.forca(niveis, b)
            pick = (m.get("brawlers", {}).get(str(b)) or (0, 0))[0] / total_n   # % de jogos em que é escolhido
            ban = m.get("bans", {}).get(str(b), 0.0) / total_n                  # % de jogos em que é banido
            # quanto aparece quando não está banido (o Edgar escolhido em 19 % dos jogos mas banido em 78 % é
            # escolhido quase sempre que fica livre) e a hipótese de o ban ser desperdiçado (os bans são ao mesmo
            # tempo: se a outra equipa também o banir, o nosso não serviu para nada). Antes, ser muito banido pelos
            # outros dava pontos a mais para o banir também, o contrário do que interessa
            livre = max(0.05, 1.0 - min(0.95, ban))
            presenca = min(1.0, 3 * pick / livre)
            desperdicio = min(0.95, ban / 2)
            valor = (p - 0.5) * presenca * (1 - desperdicio)
            res.append((valor, b, p, nb, pick, ban))
        res.sort(reverse=True)
        return [{"brawler": b, "prob": round(p, 3), "n": round(nb), "pick_rate": round(pk, 3),
                 "ban_rate": round(bn, 3)} for _, b, p, nb, pk, bn in res[:n]]

    @staticmethod
    def _formatar(c, a):
        pct = lambda x: round(x * 25, 1)  # aproximação: 1 de logit ~ 25 pontos percentuais perto de 50 %
        out = {
            "brawler": c, "prob": round(a["prob"], 3), "n": a["n"],
            "mapa": pct(a["mapa"]),
            "contra": {str(e): [pct(d), n] for e, (d, n) in a["contra"].items()},
            "com": {str(e): [pct(d), n] for e, (d, n) in a["com"].items()},
            "risco": pct(a["risco"]),
        }
        if a.get("mestria"):
            d, v, n = a["mestria"]
            out["mestria"] = [pct(d), v, n]
        return out
