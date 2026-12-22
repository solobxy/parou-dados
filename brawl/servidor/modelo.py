"""Modelo de draft treinado com as batalhas de Ranked (numpy, sem mais dependências).

  log-odds(vitória) = Σ força(nossos) - Σ força(deles) + Σ sinergia(pares nossos) - Σ sinergia(pares deles)
                      + Σ confronto(nosso, deles) + rank médio de cada equipa
  força(b)      = geral + faixa de rank + modo + mapa + recente (últimos 3 dias)
  sinergia(a,b) = geral + modo            confronto(a,e) = geral + modo (o de e contra a é o simétrico)

Tudo ajustado ao mesmo tempo (regressão logística com encolhimento por grupo, L-BFGS): o que é da força, do par, do
confronto e da diferença de nível dos jogadores separa-se sozinho. Antes cada parte era uma conta à parte sobre
percentagens. Medido a 22/12/2026 em 1,75 milhões de jogos de um dia que nenhum dos dois viu: AUC 0,627 contra 0,621
da conta antiga com os mesmos dados (0,637 com o rank dos jogadores); pares por mapa ou por faixa não acrescentam
nada (0,627). Só com a força, 0,603.
"""
import time

import numpy as np

B = 128                     # brawlers (id - BASE_ID)
BASE_ID = 16000000
MODOS = ["gemGrab", "brawlBall", "heist", "bounty", "hotZone", "knockout"]
FAIXAS = ["todos", "mitico", "alto", "masters"]   # lobby sem Míticos (escolha às cegas), 13-15, 16-18, 19+
MEIA_VIDA = 7.0
RECENTE_DIAS = 3
LAMBDA = {"S": 2.0, "T": 17.0, "M": 17.0, "P": 33.0, "N": 60.0, "C": 150.0, "CM": 600.0, "K": 150.0, "KM": 600.0, "R": 1.0}
BLOCO = 400_000


def faixa_batalhas(nivel, rk):
    """0 = ninguém de Mítico para cima no lobby (os picks são todos ao mesmo tempo e podem repetir-se entre as duas
    equipas: 30 % de espelhos; com um Mítico no lobby, 0 em 12 milhões); depois pelo rank médio."""
    f = np.where(nivel < 160, 1, np.where(nivel < 185, 2, 3)).astype(np.uint8)
    f[rk.max(1) <= 12] = 0
    return f


class Dados:
    """Colunas compactas para treinar: ~13 bytes por batalha."""

    def __init__(self, mapas):
        self.ids = sorted(mapas)                       # ids dos mapas, pela ordem das linhas das matrizes
        self.modo = np.array([MODOS.index(mapas[i][1]) if mapas[i][1] in MODOS else len(MODOS) for i in self.ids], np.int64)
        self.p = {k: [] for k in ("mapa", "faixa", "rec", "b", "y", "rd", "peso")}

    def juntar(self, col, peso, recente):
        ids = np.array(self.ids)
        ix = np.searchsorted(ids, col["mapa"]).clip(0, len(ids) - 1)
        ok = (ids[ix] == col["mapa"]) & (col["venc"] >= 0) & (col["b"].max(1) < B) & (self.modo[ix] < len(MODOS))
        ix = ix[ok]
        rk = col["rk"][ok].astype(np.float32)
        rd = (rk[:, :3].sum(1) - rk[:, 3:].sum(1)) / 3
        self.p["mapa"].append(ix.astype(np.uint8))
        self.p["faixa"].append(faixa_batalhas(col["nivel"][ok], col["rk"][ok]))
        self.p["rec"].append(np.full(len(ix), 1 if recente else 0, np.uint8))
        self.p["b"].append(col["b"][ok].astype(np.uint8))
        self.p["y"].append((col["venc"][ok] == 0))
        self.p["rd"].append((np.clip(rd, -4, 4) * 30).round().astype(np.int8))
        self.p["peso"].append(np.full(len(ix), peso, np.float32))

    def fechar(self):
        for k in list(self.p):                         # uma coluna de cada vez: nunca há duas cópias de tudo
            v = self.p.pop(k)
            setattr(self, k, np.concatenate(v) if v else np.zeros((0, 6) if k == "b" else 0, np.uint8))
        self.p = None
        self.n = len(self.y)
        return self


class Treino:
    def __init__(self, d):
        self.d = d
        nm, self.nm = len(MODOS), len(d.ids)
        self.f = {"S": (B,), "T": (4, B), "M": (nm, B), "P": (self.nm, B), "N": (B,),
                  "C": (B, B), "CM": (nm, B, B), "K": (B, B), "KM": (nm, B, B), "R": (5,)}
        self.off, o = {}, 0
        for k, s in self.f.items():
            t = int(np.prod(s))
            self.off[k] = (o, o + t)
            o += t
        self.np = o
        self.lam = np.zeros(o)
        for k, (a, b) in self.off.items():
            self.lam[a:b] = LAMBDA[k]
        self.tri = np.triu(np.ones((B, B), bool), 1)

    def partes(self, w):
        return {k: w[a:b].reshape(self.f[k]) for k, (a, b) in self.off.items()}

    def _tabelas(self, w):
        """Pesos somados em tabelas diretas: [mapa, faixa, recente, b], pares [modo, a, b] simétricos/antissimétricos."""
        p = self.partes(w)
        md = self.d.modo
        F = p["S"] + p["T"][None, :, :] + p["M"][md][:, None, :] + p["P"][:, None, :]          # [mapa, faixa, b]
        F = np.stack([F, F + p["N"]], 2)                                                          # [mapa, faixa, rec, b]
        C = np.where(self.tri, p["C"] + p["CM"], 0)
        C = C + C.transpose(0, 2, 1)
        K = np.where(self.tri, p["K"] + p["KM"], 0)
        K = K - K.transpose(0, 2, 1)
        return F.astype(np.float32).ravel(), C.astype(np.float32).ravel(), K.astype(np.float32).ravel(), p["R"]

    def _indices(self, i0, i1):
        d = self.d
        mp = d.mapa[i0:i1].astype(np.int32)
        fx = d.faixa[i0:i1].astype(np.int32)
        b = d.b[i0:i1].astype(np.int32)
        base = ((mp * 4 + fx) * 2 + d.rec[i0:i1]) * B
        md = d.modo[mp].astype(np.int32) * (B * B)
        s = [base + b[:, i] for i in range(6)]
        c = [md + b[:, i] * B + b[:, j] for i, j in ((0, 1), (0, 2), (1, 2), (3, 4), (3, 5), (4, 5))]
        k = [md + b[:, i] * B + b[:, j] for i in range(3) for j in range(3, 6)]
        return s, c, k, fx, d.rd[i0:i1].astype(np.float32) / 30

    def _z(self, tab, ix):
        F, C, K, R = tab
        s, c, k, fx, rd = ix
        z = F[s[0]] + F[s[1]] + F[s[2]] - F[s[3]] - F[s[4]] - F[s[5]]
        z += C[c[0]] + C[c[1]] + C[c[2]] - C[c[3]] - C[c[4]] - C[c[5]]
        for x in k:
            z += K[x]
        z += (R[0] + R[1:][fx]).astype(np.float32) * rd
        return z

    def _espalhar(self, gF, gC, gK, gR, antis=True):
        """Gradiente das tabelas -> gradiente de cada grupo de pesos."""
        d = self.d
        nm = len(MODOS)
        gF = gF.reshape(self.nm, 4, 2, B)
        g = np.zeros(self.np)
        p = self.partes(g)
        porm = gF.sum((1, 2))
        p["S"][:] = porm.sum(0)
        p["T"][:] = gF.sum((0, 2))
        p["P"][:] = porm
        np.add.at(p["M"], d.modo, porm)
        p["N"][:] = gF[:, :, 1].sum((0, 1))
        gC = gC.reshape(nm, B, B)
        gC = np.where(self.tri, gC + gC.transpose(0, 2, 1), 0)
        gK = gK.reshape(nm, B, B)
        gK = np.where(self.tri, gK - gK.transpose(0, 2, 1) if antis else gK + gK.transpose(0, 2, 1), 0)
        p["C"][:], p["CM"][:] = gC.sum(0), gC
        p["K"][:], p["KM"][:] = gK.sum(0), gK
        p["R"][0], p["R"][1:] = gR.sum(), gR
        return g

    def perda(self, w):
        tab = self._tabelas(w)
        nF, nP = self.nm * 8 * B, len(MODOS) * B * B
        gF, gC, gK, gR, L = np.zeros(nF), np.zeros(nP), np.zeros(nP), np.zeros(4), 0.0
        d = self.d
        for i0 in range(0, d.n, BLOCO):
            i1 = min(d.n, i0 + BLOCO)
            ix = self._indices(i0, i1)
            z = self._z(tab, ix)
            y, sw = d.y[i0:i1], d.peso[i0:i1]
            L += float((sw * np.logaddexp(0, np.where(y, -z, z))).sum())
            e = sw * (1 / (1 + np.exp(-z)) - y)
            s, c, k, fx, rd = ix
            for q in range(6):
                m = np.bincount(s[q], e, nF)
                gF += m if q < 3 else -m
                m = np.bincount(c[q], e, nP)
                gC += m if q < 3 else -m
            for x in k:
                gK += np.bincount(x, e, nP)
            gR += np.bincount(fx, e * rd, 4)
        g = self._espalhar(gF, gC, gK, gR) + self.lam * w
        return L + 0.5 * float((self.lam * w * w).sum()), g

    def contagens(self):
        """Batalhas com peso por força [mapa, faixa, b] e por par [modo, a, b] (também serve de escala do ajuste)."""
        d = self.d
        nF, nP = self.nm * 8 * B, len(MODOS) * B * B
        cF, cC, cK, cR = np.zeros(nF), np.zeros(nP), np.zeros(nP), np.zeros(4)
        for i0 in range(0, d.n, BLOCO):
            i1 = min(d.n, i0 + BLOCO)
            s, c, k, fx, rd = self._indices(i0, i1)
            sw = d.peso[i0:i1]
            for q in range(6):
                cF += np.bincount(s[q], sw, nF)
                cC += np.bincount(c[q], sw, nP)
            for x in k:
                cK += np.bincount(x, sw, nP)
            cR += np.bincount(fx, sw * rd * rd, 4)
        self.cF = cF.reshape(self.nm, 4, 2, B).sum(2)
        cC2, cK2 = cC.reshape(-1, B, B), cK.reshape(-1, B, B)
        self.cC, self.cK = cC2 + cC2.transpose(0, 2, 1), cK2 + cK2.transpose(0, 2, 1)
        return self._espalhar(cF, cC, cK, cR, antis=False)

    def ajustar(self, w0=None, iteracoes=30, log=lambda *a: None, prazo=None):
        """L-BFGS com escala diagonal. w0: pesos do treino anterior (arranque quente: chegam poucas voltas)."""
        t0 = time.time()
        esc = 1 / np.sqrt(0.24 * self.contagens() + self.lam + 1e-3)
        x = np.zeros(self.np) if w0 is None or len(w0) != self.np else w0 / esc

        def fg(x):
            f, g = self.perda(x * esc)
            return f, g * esc
        f, g = fg(x)
        S, Y = [], []
        for it in range(iteracoes):
            q = g.copy()
            al = []
            for s, y in reversed(list(zip(S, Y))):
                a = s.dot(q) / y.dot(s)
                al.append(a)
                q -= a * y
            if S:
                q *= S[-1].dot(Y[-1]) / Y[-1].dot(Y[-1])
            for (s, y), a in zip(zip(S, Y), reversed(al)):
                q += s * (a - y.dot(q) / y.dot(s))
            passo, dg = 1.0, -g.dot(q)
            if dg >= 0:
                q, dg, S, Y = g.copy(), -g.dot(g), [], []
            while True:
                xn = x - passo * q
                fn, gn = fg(xn)
                if fn <= f + 1e-4 * passo * dg or passo < 1e-3:
                    break
                passo *= 0.4
            s, y = xn - x, gn - g
            if s.dot(y) > 1e-12:
                S.append(s)
                Y.append(y)
                if len(S) > 10:
                    S.pop(0)
                    Y.pop(0)
            ganho = f - fn
            x, f, g = xn, fn, gn
            if ganho < 2e-7 * abs(f) or (prazo and time.time() - t0 > prazo):
                break
        log(f"modelo: {self.d.n} batalhas, {it + 1} voltas, perda {f / max(1.0, float(self.d.peso.sum())):.5f}, {time.time() - t0:.0f} s")
        return x * esc

    def prever(self, w, com_rank=True):
        tab = self._tabelas(w)
        if not com_rank:
            tab = tab[:3] + (tab[3] * 0,)
        return np.concatenate([self._z(tab, self._indices(i, min(self.d.n, i + BLOCO))) for i in range(0, self.d.n, BLOCO)])


def exportar(tr, w, pop, ban, n_batalhas):
    """Matrizes prontas para o motor (ver motor.py). A parte de cada confronto e de cada par que é igual contra (ou
    com) toda a gente passa para a força: assim a força é o que se espera contra o que se joga nesse mapa e nessa
    faixa, e o confronto só diz o que este inimigo tem de especial."""
    p = tr.partes(w)
    md = tr.d.modo
    nm = len(MODOS)
    C = np.where(tr.tri, p["C"] + p["CM"], 0)
    C = C + C.transpose(0, 2, 1)
    K = np.where(tr.tri, p["K"] + p["KM"], 0)
    K = K - K.transpose(0, 2, 1)
    F = p["S"] + p["N"] + p["T"][:, None, :] + (p["M"][md] + p["P"])[None]                 # [faixa, mapa, b]
    porm = np.zeros((nm, B))
    for f in range(4):
        for m in range(len(md)):
            porm[md[m]] += pop[f, m]
    KE, CE = np.zeros_like(K), np.zeros_like(C)
    for m in range(nm):
        q = porm[m] / max(1e-9, porm[m].sum())
        kq, cq = K[m].dot(q), C[m].dot(q)
        KE[m] = K[m] - kq[:, None] + kq[None, :]
        media = q.dot(C[m]).dot(q)
        CE[m] = C[m] - cq[:, None] - cq[None, :] + media
        F[:, md == m] += 3 * kq + 2 * cq
    for f in range(4):
        for m in range(len(md)):
            F[f, m] -= F[f, m].dot(pop[f, m] / max(1e-9, pop[f, m].sum()))
    return {"ids": np.array(tr.d.ids), "modo": md, "F": F.astype(np.float32), "K": KE.astype(np.float32),
            "C": CE.astype(np.float32), "nF": tr.cF.transpose(1, 0, 2).astype(np.float32), "nK": tr.cK.astype(np.float32),
            "nC": tr.cC.astype(np.float32), "pop": pop.astype(np.float32), "ban": ban.astype(np.float32),
            "R": p["R"].astype(np.float32), "batalhas": np.array(n_batalhas), "w": w.astype(np.float32)}


def popularidade(cont_p, cont_n, cont_b):
    """Hipótese de cada jogador escolher b quando b está livre, por faixa e mapa. cont_p[f, m, b] = vezes escolhido,
    cont_n[f, m] = batalhas, cont_b[f, m, b] = batalhas em que foi banido. Uma faixa com poucos jogos num mapa puxa
    para a mesma faixa em todos os mapas e depois para a faixa de cima."""
    def taxa(p, n, b, prior, k):
        livre = 6 * np.maximum(n[..., None] - b, 0)
        return (p + k * prior) / (livre + k)
    pop, ban = np.zeros_like(cont_p, dtype=float), np.zeros_like(cont_p, dtype=float)
    geral = taxa(cont_p.sum((0, 1)), cont_n.sum(), cont_b.sum((0, 1)), 1 / 110, 50)
    gban = (cont_b.sum((0, 1)) + 0.5) / (cont_n.sum() + 50)
    for f in range(cont_p.shape[0]):
        pf = taxa(cont_p[f].sum(0), cont_n[f].sum(), cont_b[f].sum(0), geral, 3000)
        bf = (cont_b[f].sum(0) + 500 * gban) / (cont_n[f].sum() + 500)
        rel = np.log(np.maximum(1e-6, taxa(cont_p.sum(0), cont_n.sum(0), cont_b.sum(0), geral, 3000)) / np.maximum(1e-6, geral))
        for m in range(cont_p.shape[1]):
            pop[f, m] = taxa(cont_p[f, m], cont_n[f, m], cont_b[f, m], pf * np.exp(0.8 * rel[m]), 3000)
            ban[f, m] = (cont_b[f, m] + 500 * bf) / (cont_n[f, m] + 500)
    return pop, ban
