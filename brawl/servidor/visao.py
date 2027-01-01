"""Leitura do ecrã do draft do Ranked (a partir de uma captura enviada pela app).

Coordenadas de referência: ecrã com 1159 px de altura (as capturas do Dinis, 2576x1159). Tudo escala pela
altura e é deslocado pela posição do emblema "VS" (âncora), por isso funciona noutros formatos de ecrã
(16:9, 20:9, 21:9, tablets) e com o recorte do notch.

Imagens de referência (Brawlify CDN, repositório público no GitHub, mantido em dia pelo servidor):
  borderless  -> picks dos inimigos (quadrados) e base para a escala dos retratos
  portraits   -> picks da nossa equipa (linhas grandes, arte ampliada e cortada)
  emoji       -> bans (ícones pequenos com o sinal de proibido)
"""
import difflib
import json
import os
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor

_POOL = ThreadPoolExecutor(max_workers=4)
_POOL_CALMO = ThreadPoolExecutor(max_workers=1)     # o que se prepara antes de fazer falta

import cv2
import numpy as np

import equipa
import ocr
import ordem

AQUI = os.path.dirname(os.path.abspath(__file__))
REF_H = 1159.0
VS_REF = (440, 775)                       # canto superior esquerdo do "VS" nas capturas de referência
LINHAS_Y = [132, 352, 572]                # topo de cada linha da nossa equipa
LINHA_ARTE = (110, 6, 340, 212)           # x0, dy0, x1, dy1 da arte dentro da linha
QUAD_X = [190, 412, 622]                  # picks dos inimigos
QUAD_Y = 882
QUAD_T = 160
BAN_NOS = [(170, 320, 740, 910), (380, 540, 740, 910), (590, 740, 720, 890)]   # y0, y1, x0, x1
BAN_ELES = [(1005, 1145, 200, 345), (1005, 1145, 430, 575), (1005, 1145, 640, 785)]
NUM_NOS = [(270, 345, 790, 870), (490, 565, 790, 870), (705, 785, 770, 850)]  # caixas com o n.º de pick

F_LINHA = 4          # redução das linhas (velocidade)
S_QUAD = 48
E_BAN = 44
LIMIAR_LINHA = 0.72
LIMIAR_QUAD = 0.60
MARGEM_FRACA = 0.14   # retrato meio tapado ou com skin: chega esta folga para o 2.º (os errados nunca a têm)
LIMIAR_BAN = 0.65
K_LINHA = 1.15       # tamanho do borderless (em px da linha) / 170, valor típico (varia 1.0-1.3)
# Sem texto (funciona em qualquer língua do jogo):
# - visto verde de "pick confirmado" ao lado do n.º de cada pick (nossos) e no canto de cada quadrado (deles)
CENTRO_NOS = [(845, 312), (828, 532), (815, 747)]     # centro do número de cada linha nossa
CENTRO_DELES = (140, 1027)                            # centro do número dentro de cada quadrado deles (x a partir dele)
FRONTEIRAS = [130, 349, 567, 785]                     # riscas de cima e de baixo das 3 linhas (moldura de quem joga)
PAINEL_NOS = (131.5, 657)                              # topo e altura do painel azul das nossas 3 linhas
TRANCA_NOS = [(y0 - 20, y1 + 15, x0, x1 + 60) for (y0, y1, x0, x1) in NUM_NOS]
TRANCA_DELES = [(QUAD_Y + 100, QUAD_Y + 168, x + 145, x + 205) for x in QUAD_X]
LIMIAR_TRANCA = 150  # px verdes (em px de referência); confirmado ~450-1400, por confirmar 0-25
# - ícone do modo no cabeçalho (ids das imagens game-modes do Brawlify), para quando o nome do mapa vem traduzido
MODOS_ICONE = {48000000: "gemGrab", 48000002: "heist", 48000003: "bounty", 48000005: "brawlBall",
               48000017: "hotZone", 48000020: "knockout"}
MODO_CAIXA = (0, 130, 900, 1090)
# Painel vermelho dos picks inimigos (em baixo à esquerda): o draft continua no ecrã mesmo quando o "VS" fica
# tapado (bolha do quick chat, um aviso do jogo, o próprio cartão do Trunfo num ecrã pequeno). Medido nas
# capturas: draft 0,76-0,96 de vermelho; lobby 0,0; ecrã escurecido da moeda ao ar 0,0
PAINEL_DELES = (790, 1150, 0, 400)
LIMIAR_PAINEL = 0.35
VS_TOLERANCIA = 25.0     # s: até quanto tempo depois de ver o "VS" ele pode ficar tapado sem o draft acabar


def _ler_png(caminho):
    im = cv2.imread(caminho, cv2.IMREAD_UNCHANGED)
    if im is None:
        return None
    if im.ndim == 2:
        im = cv2.cvtColor(im, cv2.COLOR_GRAY2BGRA)
    if im.shape[2] == 3:
        im = cv2.cvtColor(im, cv2.COLOR_BGR2BGRA)
    return im


def _ncc_max(img, tpl, mask=None):
    if tpl.shape[0] > img.shape[0] or tpl.shape[1] > img.shape[1]:
        return -1.0, (0, 0)
    r = cv2.matchTemplate(img, tpl, cv2.TM_CCOEFF_NORMED, mask=mask)
    r = np.nan_to_num(r, nan=-1, posinf=-1, neginf=-1)
    _, mx, _, loc = cv2.minMaxLoc(r)
    return float(mx), loc


def _preparar(tpl, mask):
    """O que a comparação com máscara precisa da imagem de referência, feito uma vez só."""
    M = (mask > 0).astype(np.float32)
    n = max(1.0, float(M.sum()))
    x = tpl.astype(np.float32) - 128.0
    x = (x - (x * M[:, :, None]).sum((0, 1)) / n) * M[:, :, None]
    return x, M, n, max(1.0, float((x * x).sum()))


def _recorte_pronto(img):
    x = img[:, :, :3].astype(np.float32) - 128.0
    return x, (x * x).sum(2), cv2.split(x)


def _ncc_pronto(rec, ref):
    """A mesma conta do _ncc_max com máscara (diferença < 0,001), com as duas partes já preparadas: 40 % menos tempo.
    Ler os 6 bans quando se revelam é o momento mais pesado do draft, e calha na vez de quem abre."""
    x, x2, canais = rec
    T, M, n, nT = ref
    if T.shape[0] > x.shape[0] or T.shape[1] > x.shape[1]:
        return -1.0
    den = cv2.matchTemplate(x2, M, cv2.TM_CCORR)
    for c in canais:
        s = cv2.matchTemplate(c, M, cv2.TM_CCORR)
        den -= s * s / n
    return float((cv2.matchTemplate(x, T, cv2.TM_CCORR) / np.sqrt(np.maximum(den, 1.0) * nT)).max())


class Banco:
    """Muitas imagens do mesmo tamanho comparadas de uma vez com um recorte. É a mesma conta do cv2.matchTemplate
    (TM_CCOEFF_NORMED com máscara), feita em matrizes para as ~110 imagens ao mesmo tempo. Só compensa com imagens
    pequenas (o numpy do servidor não tem BLAS rápido). Ler as caixas dos bans era 90 % da 1.ª leitura de cada draft
    (1,1 a 2,4 s, medido em 43 drafts)."""

    def __init__(self, chaves, imagens, mascaras):
        self.chaves = list(chaves)
        self.ix = {k: i for i, k in enumerate(self.chaves)}
        t = np.stack(imagens).astype(np.float32) - 128.0          # [k, h, w, 3]
        self.h, self.w = t.shape[1:3]
        m = np.stack([(x > 0) for x in mascaras]).astype(np.float32)
        self.M = m.reshape(len(t), -1)
        self.nM = np.maximum(self.M.sum(1), 1.0)
        t = t.reshape(len(t), -1, 3).transpose(2, 0, 1)           # [canal, k, px]
        media = (t * self.M).sum(2) / self.nM
        self.T = (t - media[:, :, None]) * self.M
        self.nT = (self.T ** 2).sum((0, 2))

    def comparar(self, img, so=None):
        """Melhor valor de cada imagem (ou só das de "so") em qualquer posição do recorte."""
        linhas = slice(None) if so is None else np.array([self.ix[k] for k in so])
        n = len(self.chaves) if so is None else len(so)
        if img.shape[0] < self.h or img.shape[1] < self.w:
            return np.full(n, -1.0)
        M, nM = self.M[linhas], self.nM[linhas]
        x = img[:, :, :3].astype(np.float32) - 128.0
        jan = np.lib.stride_tricks.sliding_window_view(x, (self.h, self.w), (0, 1))      # [y, x, canal, h, w]
        num = den = 0.0
        for c in range(3):
            W = jan[:, :, c].reshape(-1, self.h * self.w)
            num = num + W @ self.T[c][linhas].T
            s1 = W @ M.T
            den = den + (W * W) @ M.T - s1 * s1 / nM
        r = num / np.sqrt(np.maximum(den, 1.0) * np.maximum(self.nT[linhas], 1.0))
        return r.max(0)


class Recursos:
    """Imagens de referência já preparadas + calibração das escalas dos retratos (guardada em disco)."""

    def __init__(self, pasta_cdn, pasta_estado):
        self.pasta = pasta_cdn
        os.makedirs(pasta_estado, exist_ok=True)
        self.cal_f = os.path.join(pasta_estado, "calibracao.json")
        self.lock = threading.Lock()
        try:
            with open(self.cal_f) as f:
                self.cal = json.load(f)
        except (OSError, ValueError):
            self.cal = {"sb": {}, "linha": {}}
        self.carregar()
        self.aprend = self._carregar_aprendidos(pasta_estado)

    def carregar(self):
        b = os.path.join(self.pasta, "brawlers")
        self.quad, self.port, self.emo = {}, {}, {}
        for f in sorted(os.listdir(os.path.join(b, "borderless"))) if os.path.isdir(os.path.join(b, "borderless")) else []:
            k = f[:-4]
            t = _ler_png(os.path.join(b, "borderless", f))
            if t is None:
                continue
            r = cv2.resize(t, (S_QUAD, S_QUAD), interpolation=cv2.INTER_AREA)
            self.quad[k] = r[:, :, :3]
            p = _ler_png(os.path.join(b, "portraits", f))
            if p is not None:
                a = p[:, :, 3:4].astype(np.float32) / 255
                rgb = (p[:, :, :3].astype(np.float32) * a).astype(np.uint8)
                self.port[k] = cv2.resize(rgb, (max(1, rgb.shape[1] // 2), max(1, rgb.shape[0] // 2)), interpolation=cv2.INTER_AREA)
            e = _ler_png(os.path.join(b, "emoji", f))
            if e is not None:
                h, w = e.shape[:2]
                s = E_BAN / max(h, w)
                rr = cv2.resize(e, (max(1, int(w * s)), max(1, int(h * s))), interpolation=cv2.INTER_AREA)
                c = np.zeros((E_BAN, E_BAN, 4), np.uint8)
                y, x = (E_BAN - rr.shape[0]) // 2, (E_BAN - rr.shape[1]) // 2
                c[y:y + rr.shape[0], x:x + rr.shape[1]] = rr
                self.emo[k] = c
        # o jogo usa outro desenho nos bans destes (o Griff com cifrões nos olhos, a Piper com a flor do outro lado): em 50
        # drafts, 13 dos 24 bans por ler eram deles (26/12). Tirados do próprio ecrã do draft
        b = os.path.join(AQUI, "modelos", "bans")
        for f in sorted(os.listdir(b)) if os.path.isdir(b) else []:
            e = _ler_png(os.path.join(b, f))
            if e is not None and f[:-4] in self.emo:
                self.emo[f[:-4]] = e
        self.modos = {}
        for mid, nome in MODOS_ICONE.items():
            ic = _ler_png(os.path.join(self.pasta, "game-modes", "regular", f"{mid}.png"))
            if ic is not None and ic.shape[2] == 4:
                self.modos[nome] = ic
        m = os.path.join(AQUI, "modelos")
        self.vs = cv2.imread(os.path.join(m, "vs.png"))
        self.vazio_linha = cv2.imread(os.path.join(m, "vazio_linha.png"))
        self.vazio_quad = cv2.imread(os.path.join(m, "vazio_quad.png"))
        mq = np.ones((S_QUAD, S_QUAD), np.uint8) * 255
        mq[int(S_QUAD * 0.6):, int(S_QUAD * 0.6):] = 0      # número e visto no canto
        mq[:int(S_QUAD * 0.25), int(S_QUAD * 0.75):] = 0    # círculo da caveira (1.º pick)
        mq[int(S_QUAD * 0.85):, :] = 0                      # ícone do ban por baixo
        self.mask_quad = mq
        self.zoom = {}

    def _carregar_aprendidos(self, pasta_estado):
        """Retratos vistos em drafts reais e confirmados pelo battlelog (skins, arte nova): {tipo: {id: [(ficheiro, img)]}}."""
        self.pasta_aprend = os.path.join(pasta_estado, "aprendidos")
        out = {"quad": {}, "linha": {}}
        for tipo in out:
            p = os.path.join(self.pasta_aprend, tipo)
            if not os.path.isdir(p):
                continue
            for f in sorted(os.listdir(p)):
                try:
                    bid = int(f.split("_")[0])
                except ValueError:
                    continue
                im = cv2.imread(os.path.join(p, f)) if f.endswith(".png") else None
                if im is not None:
                    out[tipo].setdefault(bid, []).append((f, im))
        return out

    def recarregar_aprendidos(self):
        """Volta a ler as imagens aprendidas se a pasta mudou (no máximo 1 vez por minuto)."""
        agora = time.time()
        if agora - getattr(self, "_aprend_visto", 0) < 60:
            return False
        self._aprend_visto = agora
        mt = 0.0
        for tipo in ("quad", "linha"):
            try:
                mt = max(mt, os.stat(os.path.join(self.pasta_aprend, tipo)).st_mtime)
            except OSError:
                pass
        if mt and mt != getattr(self, "_aprend_mt", None):
            self._aprend_mt = mt
            self.aprend = self._carregar_aprendidos(os.path.dirname(self.pasta_aprend))
            return True
        return False

    def aprender(self, tipo, bid, img):
        """Mais uma imagem de referência deste brawler (um retrato que o draft mostrou e que não se reconheceu, e
        que o battlelog do jogo confirmou). Até 8 por brawler; sai a mais antiga."""
        with self.lock:
            p = os.path.join(self.pasta_aprend, tipo)
            os.makedirs(p, exist_ok=True)
            nome = f"{int(bid)}_{int(time.time() * 1000)}.png"
            cv2.imwrite(os.path.join(p, nome), img)
            todos = dict(self.aprend.get(tipo) or {})          # cópia nova: quem está a ler não vê a lista a mudar
            lst = list(todos.get(int(bid)) or []) + [(nome, img)]
            while len(lst) > 8:
                velho, _ = lst.pop(0)
                try:
                    os.remove(os.path.join(p, velho))
                except OSError:
                    pass
            todos[int(bid)] = lst
            self.aprend = dict(self.aprend, **{tipo: todos})

    def guardar_cal(self):
        with self.lock:
            tmp = self.cal_f + ".novo"
            with open(tmp, "w") as f:
                json.dump(self.cal, f)
            os.replace(tmp, self.cal_f)

    def sb(self, k):
        """Tamanho do quadrado borderless dentro do ficheiro do retrato (em múltiplos de 170 px)."""
        v = self.cal["sb"].get(k)
        if v:
            return v
        p = self.port.get(k)
        b = _ler_png(os.path.join(self.pasta, "brawlers", "borderless", k + ".png"))
        if p is None or b is None:
            return None
        # procura a cara do borderless dentro do retrato (já guardado a metade da resolução)
        p2 = p
        melhor = (-1, None)
        for s in np.linspace(0.3, 4.0, 60):
            w = int(85 * s)
            if w < 12 or w >= min(p2.shape[:2]):
                continue
            bt = cv2.resize(b[:, :, :3], (w, w), interpolation=cv2.INTER_AREA)
            mt = cv2.resize(b[:, :, 3], (w, w))
            v, _ = _ncc_max(p2, bt, mt)
            if v > melhor[0]:
                melhor = (v, float(s))
        if melhor[1]:
            with self.lock:
                self.cal["sb"][k] = melhor[1]
        return melhor[1]

    def preparar_tudo(self):
        n = 0
        for k in list(self.port):
            if k not in self.cal["sb"]:
                self.sb(k)
                n += 1
        if n:
            self.guardar_cal()
        return n


class Leitor:
    def __init__(self, rec):
        self.rec = rec
        self._cache_ps = {}
        self._numeros_ref = None
        self._mod_relogio = None

    def _port_escalado(self, k, p, fator):
        ch = (k, round(fator, 4))
        ps = self._cache_ps.get(ch)
        if ps is None:
            w, h = int(p.shape[1] * fator), int(p.shape[0] * fator)
            ps = cv2.resize(p, (max(1, w), max(1, h)), interpolation=cv2.INTER_AREA)
            if len(self._cache_ps) > 4000:
                self._cache_ps.clear()
            self._cache_ps[ch] = ps
        return ps

    # --- geometria ---------------------------------------------------------------------------
    def _vs_escalado(self, f):
        ch = ("vs", round(f, 5))
        t = self._cache_ps.get(ch)
        if t is None:
            vs = self.rec.vs
            t = cv2.resize(vs, (max(8, int(vs.shape[1] * f)), max(8, int(vs.shape[0] * f))), interpolation=cv2.INTER_AREA)
            self._cache_ps[ch] = t
        return t

    def _ancora_rapida(self, img, f, loc):
        """O "VS" não sai do sítio durante o draft: procura só numa janela à volta da posição anterior
        (o valor é o mesmo da procura no ecrã todo, em ~1/50 do tempo)."""
        t = self._vs_escalado(f)
        m = max(12, int(30 * f))
        x0, y0 = max(0, loc[0] - m), max(0, loc[1] - m)
        jan = img[y0:loc[1] + t.shape[0] + m, x0:loc[0] + t.shape[1] + m]
        if jan.shape[0] < t.shape[0] or jan.shape[1] < t.shape[1]:
            return None
        v, l2 = _ncc_max(jan, t)
        if v < 0.75:
            return None
        lx, ly = x0 + l2[0], y0 + l2[1]
        return f, lx - VS_REF[0] * f, ly - VS_REF[1] * f, v, (lx, ly)

    def _ancora(self, img, f_sessao=None):
        return self._ancora_loc(img, f_sessao)[:4]

    def _ancora_loc(self, img, f_sessao=None):
        """Escala e deslocamento pela posição e tamanho do emblema "VS"; o 5.º valor é onde ele está.
        A escala base vem da altura do ecrã; procura também escalas menores e maiores, para ecrãs onde o
        jogo ajusta a interface pela largura (16:9, tablets) em vez de pela altura."""
        base = img.shape[0] / REF_H
        vs = self.rec.vs
        y_ini = int(img.shape[0] * 0.45)
        zona = img[y_ini:, :int(img.shape[1] * 0.5)]

        def medir(z, f, meio=1):
            t = cv2.resize(vs, (max(8, int(vs.shape[1] * f / meio)), max(8, int(vs.shape[0] * f / meio))),
                           interpolation=cv2.INTER_AREA)
            return _ncc_max(z, t)
        if f_sessao:
            v, loc = medir(zona, f_sessao)
            f = f_sessao
            if v < 0.6:
                return base, 0, 0, v, None
            jan, jx, jy = zona, 0, 0
        else:
            # a escala procura-se a metade do tamanho (4x menos contas) e afina-se à volta do que se achou
            z2 = cv2.resize(zona, (zona.shape[1] // 2, zona.shape[0] // 2), interpolation=cv2.INTER_AREA)
            grosso = sorted(((*medir(z2, base * s, 2), base * s) for s in (0.62, 0.7, 0.78, 0.86, 0.93, 1.0, 1.07, 1.15)),
                            reverse=True)[:3]
            v, f, loc, jan, jx, jy = -1.0, base, (0, 0), zona, 0, 0
            for vg, lg, fg in grosso:
                if vg < 0.4:
                    continue
                m, tw, th = 12, int(vs.shape[1] * fg * 1.05), int(vs.shape[0] * fg * 1.05)
                x0, y0 = max(0, lg[0] * 2 - m), max(0, lg[1] * 2 - m)
                j = zona[y0:y0 + th + 2 * m, x0:x0 + tw + 2 * m]
                v2, l2 = medir(j, fg)
                if v2 > v:
                    v, f, loc, jan, jx, jy = v2, fg, l2, j, x0, y0
            if v < 0.5:
                return base, 0, 0, v, None
        # afinação fina da escala à volta da melhor
        for f2 in (f * 0.97, f * 1.03):
            v2, loc2 = medir(jan, f2)
            if v2 > v:
                v, f, loc = v2, f2, loc2
        if v < 0.6:
            return base, 0, 0, v, None
        loc = (loc[0] + jx, loc[1] + jy)
        dx = loc[0] - VS_REF[0] * f
        dy = loc[1] + y_ini - VS_REF[1] * f
        return f, dx, dy, v, (loc[0], loc[1] + y_ini)

    def prep(self, img):
        """Ecrã FINAL PREPARATION (escolha de skin, gadget, star power e gears), logo a seguir ao último pick.
        O título está no canto de cima à esquerda, como o cabeçalho do draft."""
        h = img.shape[0]
        c = img[: max(2, int(h * 0.11)), : min(img.shape[1], int(h * 0.95))]
        t = re.sub(r"[^A-Z]", "", self._ocr(self._altura(c, 52)).upper())
        if not t:
            return False
        return "PREPAR" in t or "FINALP" in t or difflib.SequenceMatcher(None, t[:20], "FINALPREPARATION").ratio() >= 0.6

    def carregar(self, img):
        """O ecrã de carregar a partida (o nome do jogo no canto de cima, à esquerda, seja qual for a imagem da temporada): o
        draft acabou, de certeza. Medido: 1,0 nas 11 capturas dele e no máximo 0,36 em todos os outros ecrãs."""
        t = getattr(self, "_logo", None)
        if t is None:
            t = self._logo = cv2.imread(os.path.join(AQUI, "modelos", "carregar.png"), cv2.IMREAD_GRAYSCALE)
        if t is None or img is None:
            return False
        h = img.shape[0]
        z = cv2.cvtColor(img[int(h * .055):int(h * .234), :int(h * .289)], cv2.COLOR_BGR2GRAY)
        if h != 540:
            z = cv2.resize(z, None, fx=540 / h, fy=540 / h, interpolation=cv2.INTER_AREA)
        return z.shape[0] >= t.shape[0] and z.shape[1] >= t.shape[1] and \
            float(cv2.matchTemplate(z, t, cv2.TM_CCOEFF_NORMED).max()) >= 0.75

    def sonda(self, zona, altura):
        """Teste rápido fora do draft: a app manda só a zona onde aparece o "VS" (metade esquerda, parte de baixo)
        em tamanho pequeno. altura = altura da captura inteira, na mesma escala da zona. Devolve a confiança."""
        base = altura / REF_H
        vs = self.rec.vs
        melhor = -1.0
        for s in (0.62, 0.7, 0.78, 0.86, 0.93, 1.0, 1.07, 1.15):
            f = base * s
            t = cv2.resize(vs, (max(8, int(vs.shape[1] * f)), max(8, int(vs.shape[0] * f))), interpolation=cv2.INTER_AREA)
            if t.shape[0] > zona.shape[0] or t.shape[1] > zona.shape[1]:
                continue
            v, _ = _ncc_max(zona, t)
            melhor = max(melhor, v)
            if melhor >= 0.85:
                break
        return melhor

    @staticmethod
    def _cortar(img, g, y0, y1, x0, x1):
        f, dx, dy = g
        Y0, Y1 = int(round(y0 * f + dy)), int(round(y1 * f + dy))
        X0, X1 = int(round(x0 * f + dx)), int(round(x1 * f + dx))
        Y0, X0 = max(0, Y0), max(0, X0)
        return img[Y0:max(Y0 + 1, Y1), X0:max(X0 + 1, X1)]

    # --- picks da nossa equipa ------------------------------------------------------------------
    def aquecer(self):
        """Deixa prontos os retratos redimensionados das linhas (não dependem do aparelho: a linha é sempre
        reduzida a 58x52). Sem isto, o 1.º draft depois de o servidor reiniciar demorava 1-2 s por leitura."""
        x0, dy0, x1, dy1 = LINHA_ARTE
        ch, alt_ref = 52, dy1 - dy0
        n = 0
        for k, p in self.rec.port.items():
            cal = self.rec.cal["linha"].get(k)
            if cal:
                escalas = [cal * 0.97, cal, cal * 1.03]
            else:
                sb = self.rec.sb(k)
                if not sb:
                    continue
                escalas = [K_LINHA / sb * e for e in (0.84, 0.92, 1.0, 1.09, 1.18)]
            meias = escalas[1:2] if len(escalas) == 3 else escalas[::2]
            for esc, meio in [(e, 1) for e in escalas] + [(e, 2) for e in meias]:
                fator = 2 * esc * ch / alt_ref / meio
                if int(p.shape[1] * fator) >= 8 and int(p.shape[0] * fator) >= 8:
                    self._port_escalado(k, p, fator)
                    n += 1
        return n

    def _linha_recorte(self, img, g, i):
        """Arte da linha i reduzida a 58x52 e a máscara (sem a bolha do canto)."""
        y = LINHAS_Y[i]
        x0, dy0, x1, dy1 = LINHA_ARTE
        c = self._cortar(img, g, y + dy0, y + dy1, x0, x1)
        ch, cw = 52, 58
        if c.size == 0:
            return None, None
        c = cv2.resize(c, (cw, ch), interpolation=cv2.INTER_AREA)
        m = np.ones((ch, cw), np.uint8) * 255
        m[:int(ch * 0.40), :int(cw * 0.38)] = 0   # bolha "?"/caveira no canto
        return c, m

    def _aprendido(self, tipo, c, mascara, recorte_centro=None):
        """Melhor brawler entre as imagens aprendidas: (id, valor, margem) ou None."""
        aprend = (getattr(self.rec, "aprend", None) or {}).get(tipo) or {}
        if not aprend:
            return None
        sc = {}
        for bid, lst in list(aprend.items()):
            for _, a in lst:
                t = a
                if recorte_centro:
                    o = (a.shape[0] - recorte_centro) // 2
                    t = a[o:o + recorte_centro, o:o + recorte_centro]
                if t.shape[0] > c.shape[0] or t.shape[1] > c.shape[1] or (mascara is not None and t.shape[:2] != mascara.shape[:2]):
                    continue
                v, _ = _ncc_max(c, t, mascara)
                if v > sc.get(bid, -1.0):
                    sc[bid] = v
        if not sc:
            return None
        top = sorted(((v, b) for b, v in sc.items()), reverse=True)
        v1, b1 = top[0]
        return b1, v1, v1 - (top[1][0] if len(top) > 1 else 0.0)

    def _linha(self, img, g, i, anterior=None):
        """anterior: (brawler, conf) lido antes nesta linha. A linha volta a ler-se sempre que o recorte muda
        (brilho do visto, bolhas, animações); se o retrato de antes continua a bater quase igual, é o mesmo e
        não se compara com os ~100 retratos."""
        y = LINHAS_Y[i]
        x0, dy0, x1, dy1 = LINHA_ARTE
        ch, cw = 52, 58
        c, m = self._linha_recorte(img, g, i)
        if c is None:
            return None, 0.0, 0.0
        # vazio?
        vz = self.rec.vazio_linha
        sil = self._cortar(img, g, y + 70, y + 212, 150, 310)
        if sil.size and vz is not None:
            s2 = cv2.resize(sil, (vz.shape[1] // 4, vz.shape[0] // 4), interpolation=cv2.INTER_AREA)
            v2 = cv2.resize(vz, (vz.shape[1] // 4, vz.shape[0] // 4), interpolation=cv2.INTER_AREA)
            if _ncc_max(s2, v2)[0] > 0.75:
                return None, 0.0, 0.0
        # retratos aprendidos (skins confirmadas pelo battlelog): se um bate muito bem, é esse
        ap = self._aprendido("linha", c, m)
        if ap and ap[1] >= 0.85 and ap[2] >= 0.1:
            return int(ap[0]), ap[1], ap[2]
        alt_ref = (dy1 - dy0)               # altura da arte em px de referência
        escalas_de = {}
        for k in self.rec.port:
            cal = self.rec.cal["linha"].get(k)
            if cal:
                escalas_de[k] = [cal * 0.97, cal, cal * 1.03]
            else:
                sb = self.rec.sb(k)
                if sb:
                    base = K_LINHA / sb
                    escalas_de[k] = [base * e for e in (0.84, 0.92, 1.0, 1.09, 1.18)]

        def melhor(k, cc, mm, meio):
            p = self.rec.port[k]
            best = (-1.0, None)
            esc_k = escalas_de[k]
            if meio > 1:
                # a metade do tamanho chegam menos escalas: calibrado, a do meio; sem calibrar, 3 das 5
                esc_k = esc_k[1:2] if len(esc_k) == 3 else esc_k[::2]
            for esc in esc_k:
                # esc = px da linha (referência) por px do ficheiro do retrato
                fator = 2 * esc * ch / alt_ref / meio   # x2: o retrato está guardado a metade da resolução
                if int(p.shape[1] * fator) < cc.shape[1] or int(p.shape[0] * fator) < cc.shape[0]:
                    continue
                ps = self._port_escalado(k, p, fator)
                v, _ = _ncc_max(ps, cc, mm)
                if v > best[0]:
                    best = (v, esc)
            return best
        if anterior and anterior[0] and str(anterior[0]) in escalas_de:
            v, esc = melhor(str(anterior[0]), c, m, 1)
            if v >= max(0.80, (anterior[1] or 0) - 0.05):
                return int(anterior[0]), v, None
        # 1.ª passagem a metade do tamanho (16x menos contas); os 10 melhores voltam a ser medidos a sério
        c2 = cv2.resize(c, (cw // 2, ch // 2), interpolation=cv2.INTER_AREA)
        m2 = cv2.resize(m, (cw // 2, ch // 2), interpolation=cv2.INTER_NEAREST)
        grosso = sorted(((melhor(k, c2, m2, 2)[0], k) for k in escalas_de), reverse=True)[:10]
        res = []
        for _, k in grosso:
            v, esc = melhor(k, c, m, 1)
            res.append((v, k, esc))
        res.sort(reverse=True)
        if not res:
            return None, 0.0, 0.0
        if res[0][0] < 0.75:
            # há retratos que só batem certo com 1 % de diferença na escala: os primeiros medem-se de 1 em 1 %. (25/12: o Rico
            # dava 0,51 a 0,56 conforme a captura e o lugar dele no cartão aparecia e desaparecia)
            fina = []
            for v, k, esc in res[:4]:
                p = self.rec.port[k]
                for e in np.arange(0.95, 1.051, 0.01) if esc else ():
                    fator = 2 * esc * e * ch / alt_ref
                    if int(p.shape[1] * fator) >= c.shape[1] and int(p.shape[0] * fator) >= c.shape[0]:
                        x = _ncc_max(self._port_escalado(k, p, fator), c, m)[0]
                        if x > v:
                            v = x
                fina.append((v, k, esc))
            res = sorted(fina + res[4:], key=lambda r: -r[0])
        (v1, k1, e1), v2 = res[0], (res[1][0] if len(res) > 1 else 0)
        if anterior and anterior[0] and v1 >= 0.40:
            # o que já se tinha reconhecido aqui fica, enquanto nada bater claramente melhor (o brilho do visto, a bolha
            # "NEXT" e os avisos por cima estragam uma leitura, não mudam o pick)
            va = next((v for v, k, _ in res if k == str(anterior[0])), -1.0)
            if va >= max(0.38, v1 - 0.05):
                return int(anterior[0]), va, None
        if (v1 >= LIMIAR_LINHA and v1 - v2 > 0.12) or (v1 >= 0.55 and v1 - v2 > 0.18) or (v1 >= 0.48 and v1 - v2 > MARGEM_FRACA):
            with self.rec.lock:
                antigo = self.rec.cal["linha"].get(k1)
                self.rec.cal["linha"][k1] = e1 if not antigo else 0.7 * antigo + 0.3 * e1
                guardar = time.time() - getattr(self.rec, "_cal_gravada", 0) > 300
                if guardar:
                    self.rec._cal_gravada = time.time()
            if guardar:
                # a escala de cada retrato fica no disco: depois de reiniciar, 3 escalas em vez de 5 (mais rápido)
                try:
                    self.rec.guardar_cal()
                except OSError:
                    pass
            return int(k1), v1, v1 - v2
        return None, v1, v1 - v2

    # --- picks dos inimigos ---------------------------------------------------------------------
    def _quad_recorte(self, img, g, i):
        x = QUAD_X[i]
        c = self._cortar(img, g, QUAD_Y - 6, QUAD_Y + QUAD_T + 6, x - 2, x + QUAD_T + 10)
        if c.size == 0:
            return None
        lado = int(S_QUAD * (QUAD_T + 12) / QUAD_T)
        return cv2.resize(c, (lado, lado), interpolation=cv2.INTER_AREA)

    def _quad(self, img, g, i):
        c = self._quad_recorte(img, g, i)
        if c is None:
            return None, 0.0, 0.0
        vz = self.rec.vazio_quad
        if vz is not None:
            t = cv2.resize(vz, (int(S_QUAD * 100 / QUAD_T), int(S_QUAD * 100 / QUAD_T)), interpolation=cv2.INTER_AREA)
            if _ncc_max(c, t)[0] > 0.8:
                return None, 0.0, 0.0
        melhor = {}
        for k, t in self.rec.quad.items():
            v, _ = _ncc_max(c, t, self.rec.mask_quad)
            melhor[int(k)] = v
        # retratos aprendidos (skins confirmadas pelo battlelog): contam como mais uma imagem do mesmo brawler
        aprend = (getattr(self.rec, "aprend", None) or {}).get("quad") or {}
        for bid, lst in list(aprend.items()):
            for _, a in lst:
                o = (a.shape[0] - S_QUAD) // 2
                t = a[o:o + S_QUAD, o:o + S_QUAD]
                if t.shape[:2] != (S_QUAD, S_QUAD):
                    continue
                v, _ = _ncc_max(c, t, self.rec.mask_quad)
                if v > melhor.get(bid, -1.0):
                    melhor[bid] = v
        if not melhor:
            return None, 0.0, 0.0
        res = sorted(((v, k) for k, v in melhor.items()), reverse=True)
        v1, k1 = res[0]
        if v1 < 0.8:
            r = self._quad_zoom(c, [k for _, k in res[:16]]) or self._quad_zoom(c, self._zoom_todos(c))
            if r:
                return r
        v2 = res[1][0] if len(res) > 1 else 0.0
        # 3.ª regra: skins ficam mais longe do retrato normal, mas o brawler certo continua o 1.º com folga
        # (Sandy com skin a 3/12: 0,45 com 0,16 de folga, e ficava por reconhecer o draft inteiro)
        if (v1 >= LIMIAR_QUAD and v1 - v2 > 0.1) or (v1 >= 0.48 and v1 - v2 > 0.12) or (v1 >= 0.42 and v1 - v2 >= 0.15):
            return int(k1), v1, v1 - v2
        return None, v1, v1 - v2

    def _zoom_todos(self, c):
        """Os 8 retratos que melhor batem quando o jogo os desenha mais afastados, vistos todos a metade do tamanho. A Emz
        (25/12) nem ficava nos 16 primeiros sem zoom e com zoom dava 0,89."""
        c2 = cv2.resize(c, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)
        r = []
        for k, t in self.rec.quad.items():
            v = -1.0
            for e in (0.375, 0.42):
                ch = (k, e)
                par = self._mini_quads.get(ch) if hasattr(self, "_mini_quads") else None
                if par is None:
                    if not hasattr(self, "_mini_quads"):
                        self._mini_quads = {}
                    n = int(t.shape[0] * e)
                    par = self._mini_quads[ch] = (cv2.resize(t, (n, n), interpolation=cv2.INTER_AREA),
                                                  cv2.resize(self.rec.mask_quad, (n, n), interpolation=cv2.INTER_NEAREST))
                v = max(v, _ncc_max(c2, par[0], par[1])[0])
            r.append((v, int(k)))
        return [k for _, k in sorted(r, reverse=True)[:8]]

    def _quad_zoom(self, c, ids):
        """O jogo desenha alguns retratos mais afastados do que a imagem de referência (Bea, Dynamike e Leon a 84 %,
        Sandy e Bo a 90 %): à medida normal a Bea dava 0,57 contra 0,56 da Pam e ficava por reconhecer (24/12). Na
        medida certa dá 0,96. Só para os 16 mais parecidos e quando a 1.ª passagem ficou em dúvida."""
        m = {}
        for k in ids:
            t = self.rec.quad.get(str(k))
            if t is None:
                continue
            for n in (34, 37, 40, 43, 46):
                z = self.rec.zoom.get((k, n))
                if z is None:
                    z = self.rec.zoom[(k, n)] = cv2.resize(t, (n, n), interpolation=cv2.INTER_AREA)
                mk = self.rec.zoom.get(n)
                if mk is None:
                    mk = self.rec.zoom[n] = cv2.resize(self.rec.mask_quad, (n, n), interpolation=cv2.INTER_NEAREST)
                v = _ncc_max(c, z, mk)[0]
                if v > m.get(k, -1.0):
                    m[k] = v
        r = sorted(((v, k) for k, v in m.items()), reverse=True)
        if len(r) > 1 and r[0][0] >= 0.8 and r[0][0] - r[1][0] >= 0.15:
            return int(r[0][1]), r[0][0], r[0][0] - r[1][0]
        return None

    # --- bans -----------------------------------------------------------------------------------
    def _emo(self, k, n):
        """Emoji do brawler k a n x n px, com a máscara (sem o sinal de proibido), guardado para as próximas."""
        ch = ("emo", k, n)
        r = self._cache_ps.get(ch)
        if r is None:
            tt = cv2.resize(self.rec.emo[k], (n, n), interpolation=cv2.INTER_AREA)
            m = tt[:, :, 3].copy()
            m[int(n * 0.45):, int(n * 0.45):] = 0
            m[int(n * 0.7):, :] = 0
            r = (np.ascontiguousarray(tt[:, :, :3]), m)
            self._cache_ps[ch] = r
        return r

    def _emo_pronto(self, k, n):
        ch = ("pronto", k, n)
        r = self._cache_ps.get(ch)
        if r is None:
            r = self._cache_ps[ch] = _preparar(*self._emo(k, n))
        return r

    def _aquecer_bans(self, f):
        """Prepara as imagens dos bans para o tamanho deste ecrã enquanto o jogo ainda está a abrir o draft."""
        for esc in (1.8, 2.0, 2.2, 2.4, 2.6, 2.8):
            if 5 <= round(E_BAN * esc * f / 4):
                self._banco_emo(round(E_BAN * esc * f / 4))
        for esc in (1.8, 2.2, 2.6):
            n = int(E_BAN * esc * f / 2)
            for k in list(self.rec.emo) if n >= 10 else []:
                self._emo_pronto(k, n)

    def _banco_emo(self, n):
        ch = ("banco", n)
        b = self._cache_ps.get(ch)
        if b is None:
            pares = [self._emo(k, n) for k in self.rec.emo]
            b = self._cache_ps[ch] = Banco(self.rec.emo, [p[0] for p in pares], [p[1] for p in pares])
        return b

    def _ban(self, img, g, caixa, parte=0):
        """Brawler banido numa caixa. Primeiro a caixa justa (como sempre); se nada passar e a caixa tiver alguma
        coisa, outra vez com folga à volta e a escala 1,6: no tablet o emoji do ban fica mais pequeno e encostado ao
        canto, meio de fora da caixa (o Rico de um colega dava 0,42 e o Trunfo sugeria-o banido; 10/12). Com folga:
        0,69 contra 0,54 do 2.º. Testado nas capturas guardadas: nenhuma leitura que já dava mudou, e as caixas
        vazias (desvio ~17) ficam abaixo de 0,64.
        parte: 0 as duas; 1 só a caixa justa; 2 só com folga (3x mais lenta: fica para a leitura seguinte)."""
        jan = self._cortar(img, g, *caixa)
        dp = float(cv2.cvtColor(jan, cv2.COLOR_BGR2GRAY).std()) if jan.size else 0.0
        if dp < 24:
            return None, 0.0            # caixa vazia
        v = 0.0
        if parte != 2:
            todas = (1.8, 2.0, 2.2, 2.4, 2.6, 2.8)
            # neste aparelho os bans têm sempre o mesmo tamanho: primeiro só à volta do que já deu certo (metade do tempo)
            ch = ("esc", round(g[0], 2), caixa[1] - caixa[0])
            certa = self._cache_ps.get(ch)
            if certa:
                k, v = self._ban_escalas(img, g, caixa, tuple(e for e in todas if abs(e - certa) < 0.25))
                if k is not None:
                    return k, v
            k, v = self._ban_escalas(img, g, caixa, todas, guardar=ch)
            if k is not None or parte == 1:
                return k, (v if dp >= 30 else 0.0)
        if dp < 30:
            return None, v
        y0, y1, x0, x1 = caixa
        k2, v2 = self._ban_escalas(img, g, (y0 - 24, y1 + 24, x0 - 24, x1 + 24), (1.6, 1.8, 2.0, 2.2, 2.4, 2.6, 2.8),
                                   folga=True)
        if k2 is None:
            k2, v2 = self._ban_sinal(img, g, caixa)
        return (k2, v2) if k2 is not None else (None, v)

    @staticmethod
    def _sinal(jan, f):
        """Centro (x, y) do sinal vermelho de proibido, ou None. Em 581 caixas de drafts reais, o cartão do Trunfo e as bolhas do
        chat nunca o têm (26/12): com ele há um ban de certeza e só falta saber de quem."""
        m = ((jan[:, :, 2] > 190) & (jan[:, :, 1] < 75) & (jan[:, :, 0] < 75)).astype(np.uint8)
        n, _, st, ce = cv2.connectedComponentsWithStats(m, connectivity=8)
        for s, c in sorted(zip(st[1:n].tolist(), ce[1:n].tolist()), reverse=True, key=lambda q: q[0][4]):
            if s[4] >= 700 * f * f and 38 * f <= s[2] <= 70 * f and 38 * f <= s[3] <= 70 * f:
                return c
        return None

    def _ban_sinal(self, img, g, caixa):
        """Última tentativa, quando se vê o sinal de banido. O emoji está sempre no mesmo sítio em relação ao sinal (3 píxeis de
        diferença em 567 bans), por isso comparam-se ali todos os brawlers, a sério. As outras passagens escolhem primeiro por uma
        miniatura, e nela a Nori ficava sempre de fora (8 em 8), e às vezes a Bibi, o Buzz e o Brock."""
        y0, y1, x0, x1 = caixa
        f = g[0]
        jan = self._cortar(img, g, y0 - 30, y1 + 30, x0 - 30, x1 + 30)
        c = self._sinal(jan, f) if jan.size else None
        if c is None:
            return None, 0.0
        x, y = c[0] + (-45 if y0 > 900 else -30) * f, c[1] - 28.5 * f

        def notas(ks, escalas):
            r = []
            for k in ks:
                v, cor = -1.0, 1.0
                for e in escalas:
                    m = E_BAN * e / 2 * f + 8 * f            # só à volta do sítio certo, para cada tamanho
                    z = jan[max(0, int(y - m)):int(y + m) + 1, max(0, int(x - m)):int(x + m) + 1]
                    v1, c1 = self._ban_cor(z, k, (e,), f)
                    if v1 > v:
                        v, cor = v1, c1
                r.append((v - cor, v, cor, k))
            return sorted(r, reverse=True)
        fim = notas([q[3] for q in notas(list(self.rec.emo), (1.76, 1.92, 2.08, 2.24, 2.4, 2.56, 2.72, 2.86))[:8]], np.arange(1.7, 2.91, 0.05))
        if len(fim) < 2:
            return None, 0.0
        nota, v, cor, k = fim[0]
        return (int(k), v) if v >= 0.60 and cor <= 0.21 and nota - fim[1][0] >= 0.05 else (None, v)

    def _ban_cor(self, jan, k, escalas, f):
        """(semelhança, diferença de cor 0-1) do brawler k no sítio e no tamanho em que melhor encaixa. O sinal vermelho de
        banido não conta para a cor."""
        x, x2, canais = _recorte_pronto(jan)
        melhor = (-1.0, 0, 0, 0)
        for esc in escalas:
            n = int(E_BAN * esc * f)
            if n < 10 or n > jan.shape[0] or n > jan.shape[1]:
                continue
            T, M, nM, nT = self._emo_pronto(k, n)
            den = cv2.matchTemplate(x2, M, cv2.TM_CCORR)
            for c in canais:
                s = cv2.matchTemplate(c, M, cv2.TM_CCORR)
                den -= s * s / nM
            _, v, _, (px, py) = cv2.minMaxLoc(cv2.matchTemplate(x, T, cv2.TM_CCORR) / np.sqrt(np.maximum(den, 1.0) * nT))
            if v > melhor[0]:
                melhor = (float(v), n, px, py)
        v, n, px, py = melhor
        if v < 0:
            return -1.0, 1.0
        e, m = self._emo(k, n)[:2]
        w = jan[py:py + n, px:px + n, :3].astype(np.int16)
        sinal = ((w[:, :, 2] > 195) & (w[:, :, 1] < 70) & (w[:, :, 0] < 70)).astype(np.uint8)
        vale = ((m if m.ndim == 2 else m[:, :, 0]) > 0) & (cv2.dilate(sinal, np.ones((3, 3), np.uint8)) == 0)
        if vale.sum() < 10:
            return v, 1.0
        return v, float(np.median(np.abs(w - e[:, :, :3].astype(np.int16)).mean(2)[vale])) / 255.0

    def _ban_escalas(self, img, g, caixa, escalas, folga=False, guardar=None):
        y0, y1, x0, x1 = caixa
        jan = self._cortar(img, g, y0, y1, x0, x1)
        f = g[0]

        def pequeno(meio):
            return cv2.resize(jan, (max(1, jan.shape[1] // meio), max(1, jan.shape[0] // meio)), interpolation=cv2.INTER_AREA)

        prontos = {}

        def melhor(k, j, meio, esc_k):
            if meio not in prontos:
                prontos[meio] = _recorte_pronto(j)
            best = -1.0
            for esc in esc_k:
                n = int(E_BAN * esc * f / meio)
                if n < 10 or n > j.shape[0] or n > j.shape[1]:
                    continue
                best = max(best, _ncc_pronto(prontos[meio], self._emo_pronto(k, n)))
            return best
        # do grosso ao fino: todos a um quarto do tamanho (de uma vez), os 32 melhores a metade e os 7 melhores a sério
        j4, r4 = pequeno(4), None
        for esc in escalas:
            n = round(E_BAN * esc * f / 4)
            if 5 <= n <= min(j4.shape[:2]):
                v = self._banco_emo(n).comparar(j4)
                r4 = v if r4 is None else np.maximum(r4, v)
        chaves = list(self.rec.emo)
        so = [chaves[i] for i in np.argsort(-r4)[:32]] if r4 is not None else chaves
        j2 = pequeno(2)
        meio = sorted(((melhor(k, j2, 2, escalas[::2]), k) for k in so), reverse=True)[:10]
        res = sorted(((melhor(k, jan, 1, escalas), k) for _, k in meio), reverse=True)
        if len(res) < 2:
            return None, res[0][0] if res else 0.0
        # A comparação vê o desenho e não a cor: o Crow, quase todo preto, dava 0,70 em qualquer fundo escuro. O Griff (0,72)
        # ficava por ler e um ban da Piper passou por Crow (25/12). Dos finalistas vê-se também se as cores batem certo: em 113
        # bans das capturas guardadas, os certos ficam até 0,18 e o Crow falso acima de 0,23
        fim = []
        for v0, k in res:
            v1, cor = self._ban_cor(jan, k, [e for e in np.arange(escalas[0], escalas[-1] + 0.01, 0.1)] if v0 >= res[0][0] - 0.12
                                    else escalas, f)
            fim.append((v1 - cor, v1, cor, k))
        fim.sort(reverse=True)
        res = [(fim[0][1], fim[0][3])]
        a, folga_2 = fim[0][1], fim[0][0] - fim[1][0]
        # um desenho menos parecido (o Griff e a Piper têm outra cara no jogo) só com as cores mesmo certas
        ok = (a >= 0.66 and fim[0][2] <= 0.20 and folga_2 >= (0.14 if folga else 0.11)) or \
            (a >= 0.60 and fim[0][2] <= 0.10 and folga_2 >= 0.16) or (a >= 0.60 and fim[0][2] <= 0.19 and folga_2 >= 0.22)
        if ok and guardar:
            self._cache_ps[guardar] = max(escalas, key=lambda e: melhor(res[0][1], jan, 1, (e,)))
        return (int(res[0][1]), a) if ok else (None, a)

    # --- texto ----------------------------------------------------------------------------------
    @staticmethod
    def _altura(img, h):
        if img.size == 0 or img.shape[0] < 2:
            return img
        return cv2.resize(img, (max(2, int(img.shape[1] * h / img.shape[0])), h), interpolation=cv2.INTER_AREA)

    @staticmethod
    def _ocr(img, psm=7, limiar=170, inverter=True, extra=None):
        if img.size == 0:
            return ""
        gr = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        _, b = cv2.threshold(gr, limiar, 255, cv2.THRESH_BINARY_INV if inverter else cv2.THRESH_BINARY)
        b = cv2.copyMakeBorder(b, 10, 10, 10, 10, cv2.BORDER_CONSTANT, value=255)
        return ocr.ler(b, psm, extra)        # motor carregado uma vez (mesmo texto que o programa tesseract)

    def _relogio(self, img, g):
        """Os segundos do relógio do draft, ou None. É sempre a mesma letra, amarela, no mesmo sítio: compara-se com
        os números desenhados nessa letra (modelos/relogio.png, 0 a 30). O leitor de texto dava "Olls" a "11s" e 4 a
        "14s": a 23/12 a vez de um jogador esteve 11 s sem relógio e o cartão dizia 2 com 11 no jogo."""
        z = self._numero_relogio(self._cortar(img, g, 12, 124, 770, 925), g[0])
        if z is None:
            return None
        if self._mod_relogio is None:
            m = cv2.imread(os.path.join(AQUI, "modelos", "relogio.png"), cv2.IMREAD_GRAYSCALE).astype(np.float32)
            t = np.stack([np.roll(m[i:i + 20], d, 1) for i in range(0, m.shape[0], 20) for d in (-1, 0, 1)])
            t = t.reshape(len(t), -1)
            t -= t.mean(1, keepdims=True)
            self._mod_relogio = t / np.sqrt((t * t).sum(1, keepdims=True))
        z = z.ravel() - z.mean()
        n = np.sqrt((z * z).sum())
        if n < 1e-6:
            return None
        r = (self._mod_relogio @ (z / n)).reshape(-1, 3).max(1)
        a, b = np.argsort(-r)[:2]
        return int(a) if r[a] >= 0.82 and r[a] - r[b] >= 0.015 else None

    @staticmethod
    def _numero_relogio(c, f):
        """O número amarelo sozinho (sem a moeda do relógio ao lado), com 20 px de altura numa faixa de 56."""
        if c.size == 0 or f < 0.25:              # mais pequeno do que isto os algarismos confundem-se (7 com 1)
            return None
        if f < 0.6:
            # numa janela pequena os algarismos têm 10-15 px: ampliados, as formas não se colam nem se partem
            c = cv2.resize(c, None, fx=0.6 / f, fy=0.6 / f, interpolation=cv2.INTER_CUBIC)
            f = 0.6
        c = c.astype(np.float32)
        b, g, r = c[..., 0], c[..., 1], c[..., 2]
        # a forma vem do brilho (no JPEG a cor tem metade da nitidez); a cor só diz que é amarelo e não a moeda laranja
        y = 0.114 * b + 0.587 * g + 0.299 * r
        fundo = np.percentile(y, 20)
        amarelo = (np.minimum(r, g) - b > 45) & (g >= 0.8 * r)
        if amarelo.sum() < 12:
            return None
        topo = np.percentile(y[amarelo], 90)
        if topo - fundo < 40:
            return None
        y = np.clip((y - fundo) / (topo - fundo), 0, 1)
        n, lab, st, _ = cv2.connectedComponentsWithStats((y > 0.5).astype(np.uint8), connectivity=8)
        forca = np.bincount(lab.ravel(), (np.minimum(r, g) - b).clip(0).ravel(), n) / np.maximum(1, st[:, 4])
        cor = np.bincount(lab.ravel(), amarelo.ravel(), n) / np.maximum(1, st[:, 4])
        cand = [i for i in range(1, n) if cor[i] >= 0.3 and st[i, 3] >= 18 * f]
        forte = max((forca[i] for i in cand), default=0)
        bons = [i for i in cand if forca[i] >= 0.72 * forte]          # a moeda é bem menos amarela
        altos = [i for i in bons if 34 * f <= st[i, 3] <= 62 * f and st[i, 2] <= 130 * f]
        if not altos:
            return None
        i0 = min(altos, key=lambda i: st[i, 0])
        x0, y0, h0 = int(st[i0, 0]), int(st[i0, 1]), int(st[i0, 3])
        base = y0 + h0
        # o algarismo mais à esquerda e o que está à direita dele na mesma linha de base
        sim = [i for i in bons if st[i, 0] >= x0 and abs(st[i, 1] + st[i, 3] - base) <= 6 * f + 1
               and st[i, 3] >= 18 * f and st[i, 1] >= y0 - 4 * f - 1]
        deles = np.isin(lab, sim)
        y = y * (deles | ((lab == 0) & (cv2.dilate(deles.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0)))
        m = y > 0.5
        ls, cs = np.where(m.sum(1) >= 2)[0], np.where(m.sum(0) >= 2)[0]
        if len(ls) < 6 or len(cs) < 4:
            return None
        y = y[ls[0]:ls[-1] + 1, cs[0]:cs[-1] + 1]
        w = max(3, round(y.shape[1] * 20 / y.shape[0]))
        if w > 56:
            return None
        o = np.zeros((20, 56), np.float32)
        o[:, :w] = cv2.resize(y, (w, 20), interpolation=cv2.INTER_AREA if y.shape[0] > 20 else cv2.INTER_LINEAR)
        return o

    def _fase(self, img, g, sessao=None):
        # o cabeçalho sem o relógio (esse muda a cada segundo e lê-se à parte, pelos números desenhados)
        t = self._texto(sessao if sessao is not None else {}, "cab", self._cortar(img, g, 15, 120, 100, 745),
                        lambda: self._ocr(self._altura(self._cortar(img, g, 15, 120, 100, 900), 52)))
        tu = re.sub(r"[^A-Z0-9 ]", "", t.upper())
        compacto = tu.replace(" ", "")
        tempo = self._relogio(img, g)
        if "BAN" in compacto and "BRAWLER" in compacto:
            fase = "ban"
        elif "YOURPICK" in compacto or re.search(r"Y?OURP[I1L]C?K", compacto):
            fase = "minha_vez"
        elif "TURN" in compacto:
            fase = "pick"
        else:
            fase = None
        return fase, tempo, t

    def _mapa(self, img, g, nomes_mapas):
        """Nome do mapa. O título é branco, mas o fundo atrás dele muda com o mapa: com o limiar fixo (170), num
        fundo claro o texto colava ao fundo ("* Siieaicy Flalda:" em vez de "Sneaky Fields", o draft inteiro sem
        mapa a 4/12). Tenta outros limiares até o texto bater claramente com um mapa."""
        c = self._altura(self._cortar(img, g, 60, 120, 1050, 1300), 36)
        # só o branco: o menor dos 3 canais apaga qualquer cor viva. Em cinzento, o laranja da Eliminação ficava quase no
        # limiar e "Belle's Rock" lia-se "felesmeck" no telemóvel de um amigo, o draft inteiro sem mapa (23/12)
        branco = cv2.cvtColor(c.min(2), cv2.COLOR_GRAY2BGR) if c.size else c
        if not c.size or float((branco[:, :, 0] > 130).mean()) < 0.01:
            return None, "", None               # nada escrito ali: o jogo ainda está a abrir o draft
        comp = {n: re.sub(r"[^A-Z0-9]", "", n.upper()) for n in (nomes_mapas or [])}
        textos, melhor = [], []
        for z, lim in ((branco, 170), (branco, 130), (c, 170), (c, 210), (c, 230), (c, 190)):
            if len(textos) == 2 and not any(textos):
                break                           # nem uma letra: ainda não há título (o draft está a abrir)
            t = self._ocr(z, limiar=lim)
            textos.append(t)
            tc = re.sub(r"[^A-Z0-9]", "", t.upper())
            if len(tc) < 3 or not comp:
                continue
            notas = sorted(((difflib.SequenceMatcher(None, tc, cn).ratio(), n) for n, cn in comp.items()), reverse=True)
            margem = notas[0][0] - (notas[1][0] if len(notas) > 1 else 0)
            if notas[0][0] >= 0.7 and margem >= 0.08:
                melhor.append((notas[0][0], notas[0][1], t))
                if notas[0][0] >= 0.9:
                    break                       # leitura limpa: não é preciso tentar mais
        if melhor:
            r, nome, t = max(melhor)
            return nome, t, None
        # nenhum mapa conhecido (outra língua: o nome aprende-se depois do jogo): fica o texto mais completo
        t = max(textos, key=lambda x: len(re.sub(r"[^A-Za-z]", "", x))) if textos else ""
        return None, t, None

    @staticmethod
    def _tinta(c):
        """O texto claro de um recorte, a preto e branco e pequeno: dois recortes com a mesma tinta têm o mesmo texto."""
        return cv2.resize((c.min(2) > 150).astype(np.uint8) * 255, (128, 20), interpolation=cv2.INTER_AREA).astype(np.int16) \
            if c.size else None

    def _texto(self, sessao, chave, c, ler):
        """Lê um texto só quando ele muda no ecrã (o leitor de texto é o que mais demora no servidor)."""
        t = self._tinta(c)
        velho = sessao.setdefault("textos", {}).get(chave)
        if velho and t is not None and velho[0] is not None and float(np.abs(t - velho[0]).mean()) < 1.6:
            return velho[1]
        r = ler()
        sessao["textos"][chave] = (t, r)
        return r

    def _nomes(self, img, g, sessao=None):
        """Nomes dos 3 jogadores da nossa equipa (texto branco por baixo do retrato)."""
        nomes = []
        for i, y in enumerate(LINHAS_Y):
            c = self._cortar(img, g, y + 145, y + 205, 360, 770)
            t = self._texto(sessao if sessao is not None else {}, f"nome{i}", c,
                            lambda: self._ocr(self._altura(c, 46), limiar=200))
            t = t.split("|")[0].strip()
            nomes.append(t if len(t) >= 2 else None)
        return nomes

    @staticmethod
    def _juntar_nomes(novos, velhos, com_picks):
        """Os nomes das 3 linhas depois desta leitura. Quando dois trocam de lugar basta ler um deles no lugar novo (o outro
        pode ter letras que não se leem ou estar tapado). Com picks já feitos um nome só muda de sítio ou preenche um lugar por
        ler: uma bolha do chat por cima não é um jogador novo."""
        base = [v or n for n, v in zip(novos, velhos)] if com_picks else [n or v for n, v in zip(novos, velhos)]
        de = [next((j for j, v in enumerate(velhos) if n and v and equipa.parecido(n, v)), None) for n in novos]
        if any(d is not None and d != i and velhos[i] and equipa.parecido(novos[i], velhos[i]) for i, d in enumerate(de)):
            return base                      # dois nomes quase iguais na equipa: não se adivinha
        if None not in de and len(set(de)) == 3:
            return [velhos[d] for d in de]
        mudou = [i for i in range(3) if de[i] is not None and de[i] != i]
        if not mudou:
            return base
        i, j = mudou[0], de[mudou[0]]
        certo = list(velhos)
        certo[i], certo[j] = velhos[j], velhos[i]
        if any(de[k] is not None and de[k] != {i: j, j: i}.get(k, k) for k in range(3)):
            return base
        return [c or n for c, n in zip(certo, novos)]

    def _afinar(self, img, f, dx, dy):
        """Escala exata pela altura do painel azul das nossas 3 linhas (657 px de referência). O emblema "VS" é pequeno
        e dá a escala com até 3 % de erro: numa janela pequena os recortes do outro lado do painel saíam até 25 px
        ao lado e liam-se números e vistos errados (23/12). Devolve (f, dx, dy) ou None se o painel não se vê todo."""
        c = self._cortar(img, (f, dx, dy), 50, 850, 590, 730)
        if c.shape[0] < 60 or c.shape[1] < 10:
            return None
        b, vd, vm = (c[:, :, i].astype(np.float32) for i in range(3))
        # quanto de cada linha de píxeis é azul do painel (ou branco/amarelo da moldura), de 0 a 1
        p = np.maximum(np.minimum((b - vm) / 160, (b - vd) / 110), np.minimum(vm, vd) / 200).clip(0, 1).mean(1)
        k = np.flatnonzero(p > 0.5)
        # troços seguidos: as letras do cabeçalho dão troços curtos e não contam
        a = [q for q in np.split(k, np.flatnonzero(np.diff(k) > max(2, 4 * f)) + 1) if q[-1] - q[0] >= 22 * f] if len(k) else []
        while len(a) > 1 and a[0][-1] - a[0][0] < 60 * f and a[1][0] - a[0][-1] > 12 * f:
            a.pop(0)                       # letras do cabeçalho: entre elas e o painel há uma faixa preta
        if not a:
            return None
        i, j = int(a[0][0]), int(a[-1][-1])
        if i < 1 or j + 1 >= len(p):
            return None
        # as bordas à fração do píxel
        y0 = i - (p[i] - 0.5) / max(1e-3, p[i] - p[i - 1])
        y1 = j + (p[j] - 0.5) / max(1e-3, p[j] - p[j + 1])
        f2 = float(y1 - y0) / PAINEL_NOS[1]
        if not 0.86 < f2 / f < 1.16:
            return None
        y = max(0, int(round(50 * f + dy))) + float(y0) + 0.5
        h, w = self.rec.vs.shape[:2]
        cx = dx + (VS_REF[0] + w / 2) * f
        return f2, cx - (VS_REF[0] + w / 2) * f2, y - PAINEL_NOS[0] * f2

    def _vs_em(self, img, g):
        """Quanto o emblema "VS" bate no sítio e no tamanho exatos que esta medida diz (-1 a 1). Amplia-se a imagem para o
        tamanho do modelo, e não o contrário: numa janela pequena o modelo arredondado ao píxel enganava-se em 6 %. Em 109
        casos a medida certa nunca perdeu mais de 0,01 para outra; 3 % ao lado perde 0,02."""
        f, dx, dy = g
        t = getattr(self, "_vs_60", None)
        if t is None:
            t = self._vs_60 = cv2.resize(self.rec.vs, None, fx=0.6, fy=0.6, interpolation=cv2.INTER_AREA)
        k, (h, w) = f / 0.6, t.shape[:2]
        m = np.float32([[k, 0, dx + VS_REF[0] * f - 5 * k], [0, k, dy + VS_REF[1] * f - 5 * k]])
        return _ncc_max(cv2.warpAffine(img, m, (w + 10, h + 10), flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP), t)[0]

    @staticmethod
    def _medida(sessao, m):
        """A medida exata do draft a usar a partir desta imagem, ou None para ficar a que está. Mede-se em todas as imagens: a
        25/12, em Hot Potato, a única medida foi tirada com o draft ainda a abrir, saiu 3 % pequena e ficou para o draft todo.
        O Trunfo não viu os vistos deles e sugeriu sem contar com o Mico. Uma medida diferente só entra à 3.ª vez em 5."""
        if not m:
            return None
        def igual(a, b):
            return abs(a[0] / b[0] - 1) < 0.004 and abs(a[1] - b[1]) < 2.5 and abs(a[2] - b[2]) < 2.5
        h = sessao.setdefault("medidas", [])
        h.append(m)
        del h[:-5]
        atual = sessao.get("fino")
        if atual and igual(m, atual):
            return None
        if not atual and abs(m[0] / sessao["f"] - 1) <= 0.012:
            return m                    # bate com a do "VS" (ou com a do draft anterior neste aparelho)
        iguais = sorted(x for x in h if igual(x, m))
        # (a 1.ª de um draft também espera, se não bater: até lá lê-se com a do "VS")
        return iguais[len(iguais) // 2] if len(iguais) >= (3 if atual else 2) else None

    # --- ordem dos picks e vez, sem ler texto ------------------------------------------------------
    @staticmethod
    def _claro(c):
        """Branco ou amarelo (a moldura de quem está a jogar pisca entre os dois)."""
        return cv2.inRange(c, (0, 120, 120), (255, 255, 255)) > 0

    def _moldura(self, img, g):
        """O jogo põe uma moldura branca em quem está a jogar: numa linha nossa ou num quadrado deles. Nos bans (e no
        Diamante, com todos a escolher ao mesmo tempo) a moldura está na minha linha. Devolve ("nos", i),
        ("deles", i) ou None. Vale em qualquer língua, com qualquer nome e em janelas pequenas."""
        def risca(eixo, y0, y1, x0, x1):
            c = self._cortar(img, g, y0, y1, x0, x1)
            if c.size == 0 or min(c.shape[:2]) < 3:
                return False
            return bool(self._claro(c).mean(eixo).max() >= 0.88)
        deles = [i for i, x in enumerate(QUAD_X)
                 if risca(1, QUAD_Y - 22, QUAD_Y - 3, x + 30, x + 125)
                 and (risca(0, QUAD_Y + 25, QUAD_Y + 95, x - 22, x - 2)
                      or risca(0, QUAD_Y + 25, QUAD_Y + 95, x + 168, x + 190))]
        r = [risca(1, y - 16, y + 16, 570, 740) for y in FRONTEIRAS]
        nos = [i for i in range(3) if r[i] and r[i + 1]]
        if not nos:                                 # uma das riscas tapada
            nos = [0] if r == [True, False, False, False] else [2] if r == [False, False, False, True] else []
        if len(nos) + len(deles) != 1:
            return None
        return ("nos", nos[0]) if nos else ("deles", deles[0])

    def _caixas(self, img, g):
        """A caixa do número de cada linha nossa está branca? (nos bans estão as 3; depois só a de quem escolhe)"""
        r = []
        for cx, cy in CENTRO_NOS:
            # à direita e por cima do número (só à direita, numa janela pequena, apanhava-se a moldura)
            r.append(all(c.size and np.median(c.min(2)) > 105 for c in (
                self._cortar(img, g, cy - 14, cy + 14, cx + 19, cx + 28),
                self._cortar(img, g, cy - 27, cy - 21, cx - 12, cx + 14))))
        return r

    def _digito(self, img, g, cx, cy, alt):
        """Número (1-6) centrado perto de (cx, cy), com alt px de altura: (número, certeza 0-1). Preto no branco,
        branco no preto ou vermelho no vermelho: conta a forma, não a cor."""
        c = self._cortar(img, g, cy - alt * 0.95, cy + alt * 0.95, cx - alt * 0.85, cx + alt * 0.85)
        if c.shape[0] < 7 or c.shape[1] < 7:
            return None, 0.0
        mi = c[c.shape[0] // 6: -(c.shape[0] // 6), c.shape[1] // 5: -(c.shape[1] // 5), 2]
        if int(mi.max()) - int(mi.min()) < 70:
            return None, 0.0                        # caixa vazia (Diamante: sem números)
        z = cv2.resize(c[:, :, 2], (51, 57), interpolation=cv2.INTER_AREA if c.shape[0] > 57 else cv2.INTER_CUBIC)
        if self._numeros_ref is None:
            m = cv2.imread(os.path.join(AQUI, "modelos", "numeros.png"), cv2.IMREAD_GRAYSCALE)
            self._numeros_ref = {}
            for e in (28, 30, 32):                   # altura do algarismo em 57 px de recorte (30 = o esperado)
                k = e / 72
                self._numeros_ref[e] = [cv2.resize(m[6:90, 72 * d + 8:72 * d + 64], (int(56 * k), int(84 * k)),
                                                   interpolation=cv2.INTER_AREA) for d in range(6)]
        v = [0.0] * 6
        for ms in self._numeros_ref.values():
            for d, t in enumerate(ms):
                r = cv2.matchTemplate(z, t, cv2.TM_CCOEFF_NORMED)
                lo, hi, _, _ = cv2.minMaxLoc(r)
                v[d] = max(v[d], hi, -lo)
        o = sorted(range(6), key=lambda d: -v[d])
        a, b = v[o[0]], v[o[1]]
        if a < 0.72 or a - b < 0.05:
            return None, 0.0
        return o[0] + 1, round(min(1.0, (a - b) * 4) * min(1.0, a / 0.9), 2)

    def _numeros_todos(self, img, g, tn, td):
        """Números à vista: os das nossas 3 linhas e os dos 3 quadrados deles (um visto por cima tapa o número)."""
        nos = [(None, 0.0) if tn[i] else self._digito(img, g, cx, cy, 35.5) for i, (cx, cy) in enumerate(CENTRO_NOS)]
        deles = [(None, 0.0) if td[i] else self._digito(img, g, x + CENTRO_DELES[0], CENTRO_DELES[1], 32.5)
                 for i, x in enumerate(QUAD_X)]
        return nos, deles

    # --- sem texto: confirmações, bans revelados, modo ------------------------------------------
    @staticmethod
    def _verde(c, f):
        """Píxeis verde-vivo do visto de confirmação, em px de referência (não depende da resolução)."""
        if c.size == 0:
            return 0
        b, g, r = (c[:, :, i].astype(np.int16) for i in range(3))
        return int(((g > 150) & (g > r + 50) & (g > b + 40)).sum() / max(f * f, 1e-6))

    @staticmethod
    def _visto(c, f, largura_min):
        """Há um visto verde neste recorte? Mancha verde com área e largura de visto (o brilho verde à volta da
        linha de quem está a escolher, no tablet, é uma faixa estreita encostada à borda: não conta)."""
        if c.size == 0:
            return False
        b, g, r = (c[:, :, i].astype(np.int16) for i in range(3))
        m = (g > 150) & (g > r + 50) & (g > b + 40) if f > 0.4 else (g > 115) & (g > r + 25) & (g > b + 20)
        if m.sum() / max(f * f, 1e-6) < LIMIAR_TRANCA:
            return False
        ys, xs = np.nonzero(m)
        return bool((xs.max() - xs.min()) / f >= largura_min and (ys.max() - ys.min()) / f >= 25)

    def _trancados(self, img, g):
        """Que picks já estão confirmados (visto verde), na nossa equipa (linhas) e na deles (quadrados).
        Nas linhas só conta o que está dentro da caixa do número: o visto sai dela para a direita, mas aí já se vê a
        lista de brawlers, e ao correr a lista os cartões e gadgets verdes contavam como visto. A 24/12, na vez do
        Dinis, a app andou 17 s a trocar entre "a tua vez" e "espera"."""
        f = g[0]
        nos = [self._visto(self._cortar(img, g, y0 + 15, y0 + 95, cx - 10, cx + 45), f, 25)
               for (y0, _, _, _), (cx, _) in zip(TRANCA_NOS, CENTRO_NOS)]
        deles = [self._visto(self._cortar(img, g, *cx), f, 15) for cx in TRANCA_DELES]
        return nos, deles

    def _painel(self, img, g):
        """Fração de vermelho vivo no painel dos picks inimigos (0-1). Barato: o recorte é reduzido a 40x36."""
        c = self._cortar(img, g, *PAINEL_DELES)
        if c.size == 0 or c.shape[0] < 4 or c.shape[1] < 4:
            return 0.0
        hsv = cv2.cvtColor(cv2.resize(c, (40, 36), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2HSV)
        h, s, v = hsv[:, :, 0], hsv[:, :, 1], hsv[:, :, 2]
        return float((((h <= 8) | (h >= 170)) & (s > 90) & (v > 40)).mean())

    def _bans_revelados(self, img, g):
        """Os bans da outra equipa só aparecem depois da fase de bans: caixas vazias são lisas (desvio ~16),
        com o emoji do brawler banido passam de 35."""
        n = 0
        for cx in BAN_ELES:
            c = self._cortar(img, g, *cx)
            if c.size and float(cv2.cvtColor(c, cv2.COLOR_BGR2GRAY).std()) > 30:
                n += 1
        return n >= 2

    def _modo(self, img, g):
        """Modo pelo ícone do cabeçalho (igual em todas as línguas). Devolve (modo, confiança)."""
        if not self.rec.modos:
            return None, 0.0
        jan = self._cortar(img, g, *MODO_CAIXA)
        f = g[0]
        res = []
        for nome, ic in self.rec.modos.items():
            best = -1.0
            for alt in (100, 110, 120, 130):
                fx = alt * f / max(ic.shape[:2])
                tt = self._port_escalado("modo" + nome, ic, fx)
                if tt.shape[0] > jan.shape[0] or tt.shape[1] > jan.shape[1] or min(tt.shape[:2]) < 8:
                    continue
                v, _ = _ncc_max(jan, tt[:, :, :3], (tt[:, :, 3] > 128).astype(np.uint8) * 255)
                best = max(best, v)
            res.append((best, nome))
        res.sort(reverse=True)
        if len(res) > 1 and res[0][0] >= 0.7 and res[0][0] - res[1][0] >= 0.12:
            return res[0][1], res[0][0]
        return None, res[0][0] if res else 0.0

    # --- tudo -----------------------------------------------------------------------------------
    @staticmethod
    def _miniatura(c):
        if c.size == 0:
            return None
        g = cv2.cvtColor(cv2.resize(c, (24, 24), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
        return g.astype(np.int16)

    def _igual(self, sessao, chave, c):
        """True se o recorte é igual ao da última leitura (reaproveita o resultado)."""
        m = self._miniatura(c)
        ant = sessao.get("mini", {}).get(chave)
        sessao.setdefault("mini", {})[chave] = m
        return ant is not None and m is not None and float(np.abs(m - ant).mean()) < 5.0

    @staticmethod
    def _por_ler(r, agora):
        """Há lá um retrato e não se reconheceu: volta a tentar-se de segundo a segundo, mesmo com a imagem igual."""
        return not r.get("brawler") and r.get("conf", 0) > 0.3 and agora - r.get("t", 0) > 1.0

    @staticmethod
    def _tapados(g, tapa):
        """O que o próprio cartão do Trunfo tapa nesta captura (a captura do Android apanha-o por cima do jogo). tapa:
        (x, y, largura, altura) em px da imagem, ou None. Um sítio tapado não se lê: fica o que se sabia dele."""
        if not tapa:
            return set()
        f, dx, dy = g
        x, y, w, h = tapa
        # (y0, y1, x0, x1) em px de referência, como os recortes
        sitios = {"mapa": (60, 120, 1050, 1300)}
        for i, ly in enumerate(LINHAS_Y):
            sitios[f"n{i}"] = (ly + 6, ly + 212, 110, 340)
            sitios[f"nome{i}"] = (ly + 145, ly + 205, 360, 770)
            sitios[f"nossos{i}"] = BAN_NOS[i]
            cx, cy = CENTRO_NOS[i]
            sitios[f"v{i}"] = (cy - 42, cy + 42, cx - 40, cx + 45)
            sitios[f"e{i}"] = (QUAD_Y, QUAD_Y + QUAD_T, QUAD_X[i], QUAD_X[i] + QUAD_T)
            sitios[f"deles{i}"] = BAN_ELES[i]
        fora = set()
        for ch, (y0, y1, x0, x1) in sitios.items():
            X0, X1, Y0, Y1 = x0 * f + dx, x1 * f + dx, y0 * f + dy, y1 * f + dy
            ix = max(0.0, min(X1, x + w) - max(X0, x))
            iy = max(0.0, min(Y1, y + h) - max(Y0, y))
            # um retrato reconhece-se com a ponta tapada; um nome, um número ou o ícone de um ban não
            if ix * iy > (0.08 if ch[:-1] in ("n", "e") else 0.01) * (X1 - X0) * (Y1 - Y0):
                fora.add(ch)
        return fora

    def ler(self, img, nomes_mapas=None, sessao=None):
        """sessao: dicionário guardado entre leituras do mesmo draft (evita repetir trabalho)."""
        sessao = sessao if sessao is not None else {}
        if sessao.get("altura") != img.shape[0] or sessao.get("larg", img.shape[1]) != img.shape[1]:
            # o jogo passou de ecrã inteiro para janela (ou voltou): se já se leu neste tamanho, a posição é a que era
            for k in ("f", "loc", "fino", "medidas"):
                sessao.pop(k, None)
            sessao.update((sessao.get("geos") or {}).get(img.shape[:2]) or {})
            sessao["altura"] = img.shape[0]
        sessao["larg"] = img.shape[1]
        geo = bool(sessao.get("f") and sessao.get("loc"))      # posição do "VS" já conhecida neste aparelho
        r = self._ancora_rapida(img, sessao["f"], sessao["loc"]) if geo else None
        if r:
            f, dx, dy, conf, _ = r
        else:
            f, dx, dy, conf, loc = self._ancora_loc(img, sessao.get("f"))
            if conf < 0.6 and sessao.get("f"):
                f, dx, dy, conf, loc = self._ancora_loc(img)
            if conf >= 0.8:
                sessao["f"] = f
                sessao["loc"] = loc
                sessao.pop("fino", None)
        out = {"ancora": round(conf, 2)}
        agora = time.time()
        # a meio de um draft: viu-se o "VS" há pouco (e a leitura anterior também deu draft)
        recente = agora - sessao.get("visto_t", 0) < VS_TOLERANCIA and agora - sessao.get("ok_t", 0) < 10
        # posição guardada do "VS" (a do draft; não se mexe durante o draft): com o "VS" pouco nítido ou tapado lê-se
        # por ela, e não pelo sítio onde a procura achou alguma coisa parecida
        gs = None
        if sessao.get("f") and sessao.get("loc"):
            fs, (lx, ly) = sessao["f"], sessao["loc"]
            gs = (fs, lx - VS_REF[0] * fs, ly - VS_REF[1] * fs)
        painel = None
        ok = False
        if conf >= 0.9:
            ok = True
        elif conf >= 0.6:
            # "VS" pouco nítido: num draft novo só com 0,8 e o painel vermelho à vista (um ecrã do lobby deu 0,74, e
            # depois de um draft cancelado outro ecrã deu 0,63 no telemóvel de um amigo e passava por fase de bans)
            painel = self._painel(img, gs or (f, dx, dy))
            ok = painel >= LIMIAR_PAINEL and (conf >= 0.8 or recente)
            if ok and gs:
                f, dx, dy = gs
        elif recente and geo and gs:
            # "VS" tapado (bolha do quick chat, aviso, o cartão do Trunfo num ecrã pequeno) mas o painel continua no
            # sítio: é o mesmo draft. Antes 2 leituras assim davam o draft por cancelado e tudo recomeçava (6 vezes em
            # 4 min no telemóvel de um amigo a 3/12, uma delas com 24 s sem leituras na vez dele)
            painel = self._painel(img, gs)
            if painel >= LIMIAR_PAINEL:
                ok = True
                f, dx, dy = gs
                out["oculto"] = True
        if painel is not None:
            out["painel"] = round(painel, 2)
        if not ok:
            out["draft"] = False
            return out
        if conf >= 0.6:
            sessao["visto_t"] = agora
        sessao["ok_t"] = agora
        if sessao.get("f") and conf >= 0.8:
            med = self._afinar(img, f, dx, dy)
            fino = self._medida(sessao, med)
            if med and not sessao.get("fino"):
                # 1.ª imagem neste tamanho (acabou de passar para janela): se o emblema "VS" confirma a medida do painel, vale já.
                # Com a medida aproximada viam-se vistos que não existiam e, nos bans, o Trunfo dizia para escolher (25/12)
                if not fino and self._vs_em(img, med) >= max(0.88, self._vs_em(img, (f, dx, dy)) - 0.011):
                    fino = med
            elif fino and self._vs_em(img, fino) < self._vs_em(img, sessao["fino"]) - 0.004:
                # só se troca de medida para melhor. 25/12, Belle's Rock, com o jogo numa janela: cada medida saía mais pequena
                # do que a anterior (0,374 → 0,317) e deixou de se ler o draft
                fino = None
            if fino:
                if sessao.get("fino"):
                    # o que se viu com a medida errada não conta (vistos, de quem era a vez, a ordem)
                    sessao["medida_nova"] = True
                    for k in ("_ordem", "vistos_livres"):
                        sessao.pop(k, None)
                sessao["g0"] = (f, dx, dy)
                f, dx, dy = fino
                sessao["f"], sessao["fino"] = f, fino
                sessao["loc"] = (int(round(dx + VS_REF[0] * f)), int(round(dy + VS_REF[1] * f)))
        fino = sessao.get("fino")
        if fino and fino[0] == f and abs(fino[1] - dx) <= 1.6 and abs(fino[2] - dy) <= 1.6:
            _, dx, dy = fino             # o "VS" mede-se ao pixel: sem isto os recortes saltavam 1 px e relia-se tudo
        g = (f, dx, dy)
        if sessao.get("fino"):
            geos = sessao.setdefault("geos", {})
            geos[img.shape[:2]] = {k: sessao[k] for k in ("f", "loc", "fino", "g0") if k in sessao}
            if len(geos) > 8:
                geos.pop(next(iter(geos)))
        out["draft"] = True
        tapado = self._tapados(g, sessao.get("_tapa"))
        out["tapados"] = sorted(tapado)
        out["trancados_nos"], out["trancados_deles"] = self._trancados(img, g)
        out["bans_revelados"] = self._bans_revelados(img, g)
        # vistos e revelação dos bans por baixo do cartão: vale o que se viu na última vez que se viu
        sv = sessao.setdefault("vistos_livres", {})
        for lado, letra in (("trancados_nos", "v"), ("trancados_deles", "e")):
            for i in range(3):
                if f"{letra}{i}" in tapado:
                    out[lado][i] = sv.get(f"{letra}{i}", False)
                else:
                    sv[f"{letra}{i}"] = out[lado][i]
        if sum(f"deles{i}" in tapado for i in range(3)) >= 2:
            out["bans_revelados"] = sv.get("rev", False)
        else:
            sv["rev"] = out["bans_revelados"]
        if tapado and not out["bans_revelados"] and not any(
                out[lado][i] for lado, letra in (("trancados_nos", "v"), ("trancados_deles", "e")) for i in range(3) if f"{letra}{i}" not in tapado):
            # ainda nos bans: ninguém escolheu (um visto lembrado por baixo do cartão era do draft anterior)
            out["trancados_nos"], out["trancados_deles"] = [False] * 3, [False] * 3
            for i in range(3):
                sv[f"v{i}"] = sv[f"e{i}"] = False
        # 1.ª leitura de um draft que ainda está nos bans: só o que a sugestão de bans precisa (fase, mapa e modo). Os
        # nomes, os números, as linhas e os bans dos colegas vêm na leitura seguinte, ~0,3 s depois
        # e enquanto o mapa não aparece no ecrã (nos primeiros segundos o jogo ainda está a abrir o draft) não se perde
        # tempo com o resto: medido a 22-24/12, a leitura em que o mapa aparecia demorava 0,5 a 1,5 s
        nos_bans = not out["bans_revelados"] and not any(out["trancados_nos"]) and not any(out["trancados_deles"])
        primeira = not sessao.get("lido_1")
        leve = nos_bans and (primeira or (not sessao.get("mapa") and sessao.get("mapa_estranho", 0) < 3))
        sessao["lido_1"] = True
        if primeira:
            _POOL_CALMO.submit(self._aquecer_bans, g[0])
        # textos (OCR) em paralelo com a comparação das imagens
        t_fase = _POOL.submit(self._fase, img, g, sessao)
        t_mapa = _POOL.submit(self._mapa, img, g, nomes_mapas) if not sessao.get("mapa") and "mapa" not in tapado else None
        # nomes: em todas as leituras (só se relê o que mudou no ecrã). Desde novembro de 2026 dois colegas podem trocar de lugar
        # até ao último pick; a 26/12 deixava-se de os ler ao 1.º pick da equipa e quem trocou ficou "o último a escolher"
        t_nomes = _POOL.submit(self._nomes, img, g, sessao) if not (leve and primeira) else None
        # de quem é a vez e a ordem dos picks: moldura branca e números, em todas as leituras (~8 ms)
        t_nums = _POOL.submit(self._numeros_todos, img, g, out["trancados_nos"], out["trancados_deles"])
        out["moldura"] = self._moldura(img, g)
        # None: a caixa do número está por baixo do cartão (não é "não está branca")
        out["caixas"] = [None if f"v{i}" in tapado else x for i, x in enumerate(self._caixas(img, g))]
        t_modo = None
        if not sessao.get("modo_icone") and sessao.get("tent_modo", 0) < 6:
            sessao["tent_modo"] = sessao.get("tent_modo", 0) + 1
            t_modo = _POOL.submit(self._modo, img, g)
        res = sessao.setdefault("res", {})
        tarefas = {}
        for i in range(0 if leve else 3):
            y = LINHAS_Y[i]
            c = self._cortar(img, g, y + 6, y + 212, 110, 340)
            ch = f"n{i}"
            if ch in tapado:
                continue
            if not (self._igual(sessao, ch, c) and ch in res) or self._por_ler(res[ch], agora):
                ant = res.get(ch) or {}
                if not ant.get("brawler"):
                    ant = sessao.setdefault("ult_pick", {}).get(ch) or {}
                tarefas[ch] = _POOL.submit(self._linha, img, g, i, (ant.get("brawler"), ant.get("conf")))
        for i in range(0 if leve else 3):
            x = QUAD_X[i]
            c = self._cortar(img, g, QUAD_Y, QUAD_Y + QUAD_T, x, x + QUAD_T)
            ch = f"e{i}"
            if ch in tapado:
                continue
            if not (self._igual(sessao, ch, c) and ch in res) or ch in sessao.get("_reler_e", ()) or self._por_ler(res[ch], agora):
                tarefas[ch] = _POOL.submit(self._quad, img, g, i)
        bans = sessao.setdefault("bans", {})
        tarefas_ban = {}
        # caixas que a passagem rápida não reconheceu: uma por leitura leva a passagem com folga. Sem isto a leitura em
        # que os bans se revelam chegava a 1,3 s
        folga, feitas_folga = sessao.setdefault("ban_folga", {}), set()
        ler_bans = out["bans_revelados"] or sessao.get("fase_ant") in ("pick", "minha_vez")
        # Descartar tentativas da fase anterior. Não perder uma tentativa sob o cartão.
        for ch in list(folga):
            if ch.startswith("bf") == ler_bans or bans.get(ch):
                folga.pop(ch)
        visiveis = [ch for ch in folga if ch.replace("bf", "nossos") not in tapado]
        com_folga = set(visiveis[:2 if ler_bans else 1])
        if ler_bans:
            for lado, caixas in (("nossos", BAN_NOS), ("deles", BAN_ELES)):
                for i, cx in enumerate(caixas):
                    ch = f"{lado}{i}"
                    if ch in tapado:
                        amigo = (sessao.get("bans_amigo") or {}).get(ch)
                        if amigo and not bans.get(ch):
                            bans[ch] = amigo             # o telemóvel de um amigo vê o que o cartão aqui tapa
                        continue
                    # uma caixa por reconhecer (vazia: o jogador não baniu) só se tenta outra vez se mudar;
                    # antes era a cada leitura (~0,4 s cada no servidor, durante todo o draft)
                    tentados = sessao.setdefault("bans_tentados", set())
                    if not bans.get(ch) and not (self._igual(sessao, "b" + ch, self._cortar(img, g, *cx))
                                                 and ch in tentados):
                        tentados.add(ch)
                        if (sessao.get("bans_amigo") or {}).get(ch):
                            bans[ch] = sessao["bans_amigo"][ch]      # o telemóvel de um amigo neste draft já o leu
                            continue
                        ja = (sessao.get("bans_fase") or {}).get(f"bf{i}") if lado == "nossos" else None
                        mi, mf = sessao["mini"].get("b" + ch), sessao["mini"].get(f"bf{i}")
                        if ja and mi is not None and mf is not None and float(np.abs(mi - mf).mean()) < 5.0:
                            bans[ch] = ja           # a mesma imagem que já se tinha lido enquanto ele escolhia
                            continue
                        tarefas_ban[ch] = _POOL.submit(self._ban, img, g, cx, 1)
                    elif not bans.get(ch) and ch in com_folga:
                        feitas_folga.add(ch)
                        tarefas_ban[ch] = _POOL.submit(self._ban, img, g, cx, 2)
        # na fase de bans vê-se o ban que cada colega está a escolher (caixa ao lado da linha dele): para não
        # banirem os dois o mesmo. Só se relê a caixa que mudou
        tarefas_bf = {}
        if not ler_bans and not leve:
            bf = sessao.setdefault("bans_fase", {})
            for i, cx in enumerate(BAN_NOS):
                ch = f"bf{i}"
                if f"nossos{i}" in tapado:
                    amigo = (sessao.get("bf_amigo") or {}).get(ch)
                    if amigo:
                        bf[ch] = amigo
                    continue
                c = self._cortar(img, g, *cx)
                if not (self._igual(sessao, ch, c) and ch in bf):
                    tarefas_bf[ch] = _POOL.submit(self._ban, img, g, cx, 1)
                elif ch in com_folga:
                    feitas_folga.add(ch)
                    tarefas_bf[ch] = _POOL.submit(self._ban, img, g, cx, 2)
        out["fase"], out["tempo"], out["cabecalho"] = t_fase.result()
        sessao["fase_ant"] = out["fase"]
        if t_mapa:
            mp = t_mapa.result()
            # num ecrã escurecido (moeda ao ar no início do draft, avisos) o nome lê-se mal: tenta no próximo
            if self._painel(img, g) >= LIMIAR_PAINEL:
                sessao["mapa"], sessao["mapa_texto"], sessao["modo_texto"] = mp
                if not mp[0] and len(re.sub(r"[^A-Za-z]", "", mp[1] or "")) >= 4:
                    sessao["mapa_estranho"] = sessao.get("mapa_estranho", 0) + 1      # há título, mas noutra língua
        out["mapa"], out["mapa_texto"], out["modo_texto"] = sessao.get("mapa"), sessao.get("mapa_texto"), sessao.get("modo_texto")
        if t_modo:
            sessao["modo_icone"] = t_modo.result()[0]
        out["modo_icone"] = sessao.get("modo_icone")
        for ch, fut in tarefas.items():
            k, v, mg = fut.result()
            if not k and v > 0.3 and sessao.get("g0"):
                # retrato visto mas por reconhecer: outra vez com a medida do "VS" (há retratos que só batem certo
                # com menos de 1 % de diferença na escala: a Rico dava 0,51 numa e 0,92 na outra)
                k2, v2, mg2 = (self._linha(img, sessao["g0"], int(ch[1]), (None, None)) if ch[0] == "n"
                               else self._quad(img, sessao["g0"], int(ch[1])))
                if k2:
                    k, v, mg = k2, v2, mg2
            if k:
                sessao.setdefault("ult_pick", {})[ch] = {"brawler": k, "conf": v, "mini": sessao["mini"].get(ch)}
            elif v <= 0:
                sessao.setdefault("ult_pick", {}).pop(ch, None)         # vazio: já não há ninguém neste lugar
            elif ch[0] == "n" and out["trancados_nos"][int(ch[1])]:
                # pick confirmado que já se tinha lido e a imagem é a mesma: não se esquece por uma leitura fraca (25/12: o
                # lugar do Rico ficou 27 s só com o número)
                u, mi = sessao.get("ult_pick", {}).get(ch), sessao["mini"].get(ch)
                if u and u.get("mini") is not None and mi is not None and u["mini"].shape == mi.shape and float(np.abs(u["mini"] - mi).mean()) < 14:
                    k = u["brawler"]
            res[ch] = {"t": agora, "brawler": k, "conf": round(v, 2), "margem": round(mg, 2) if mg is not None else (res.get(ch) or {}).get("margem")}
        caixas_de = {**{f"nossos{i}": cx for i, cx in enumerate(BAN_NOS)}, **{f"deles{i}": cx for i, cx in enumerate(BAN_ELES)},
                     **{f"bf{i}": cx for i, cx in enumerate(BAN_NOS)}}
        for ch in feitas_folga:
            folga.pop(ch, None)
        for ch, fut in tarefas_ban.items():
            k, v = fut.result()
            if k:
                bans[ch] = k
                folga.pop(ch, None)
            elif v > 0 and ch not in feitas_folga:
                folga[ch] = caixas_de[ch]
        if tarefas_bf:
            for ch, fut in tarefas_bf.items():
                k, v = fut.result()
                sessao["bans_fase"][ch] = k
                if k:
                    folga.pop(ch, None)
                elif v > 0 and ch not in feitas_folga:
                    folga[ch] = caixas_de[ch]
        if sessao.get("_espreita") and folga:
            # imagem tirada com o cartão escondido: a próxima já o tem outra vez por cima. O que ficou para ler com folga na
            # leitura seguinte lê-se já nesta
            for ch in [c for c in folga if c.replace("bf", "nossos") in (sessao.get("_tapado_ant") or ())]:
                k, _ = self._ban(img, g, folga.pop(ch), 2)
                if k and ch.startswith("bf"):
                    sessao["bans_fase"][ch] = k
                elif k:
                    bans[ch] = k
        out["bans_por_ler"] = len(folga) if ler_bans else 0
        # bans que lá estão e não se sabe quais são (por baixo do cartão, ou por reconhecer): uma caixa lisa é de quem não baniu
        out["bans_duvida"] = sum(1 for lado, caixas in (("nossos", BAN_NOS), ("deles", BAN_ELES)) for i, cx in enumerate(caixas)
                                 if not bans.get(f"{lado}{i}") and (f"{lado}{i}" in tapado or float(self._cortar(img, g, *cx).std()) >= 30)) \
            if out["bans_revelados"] else 0
        if not ler_bans:
            out["bans_a_escolher"] = [sessao.get("bans_fase", {}).get(f"bf{i}") for i in range(3)]
        vazio = {"brawler": None, "conf": 0.0, "margem": 0.0}
        out["nossos"] = [res.get(f"n{i}") or dict(vazio) for i in range(3)]
        out["deles"] = [res.get(f"e{i}") or dict(vazio) for i in range(3)]
        # retrato de cada pick confirmado (igual em 2 leituras seguidas: sem animação nem bolha a passar), para o
        # servidor aprender a reconhecê-lo se o battlelog do jogo mostrar que ficou por reconhecer (skins)
        if not out.get("oculto"):
            rc = sessao.setdefault("recortes", {})
            for i in range(3):
                if out["trancados_deles"][i]:
                    q = self._quad_recorte(img, g, i)
                    if q is not None and self._igual(sessao, f"rce{i}", q):
                        rc[f"e{i}"] = q
                if out["trancados_nos"][i]:
                    q, _ = self._linha_recorte(img, g, i)
                    if q is not None and self._igual(sessao, f"rcn{i}", q):
                        rc[f"n{i}"] = q
        if ler_bans or bans:
            out["bans_nossos"] = [bans.get(f"nossos{i}") for i in range(3)]
            out["bans_deles"] = [bans.get(f"deles{i}") for i in range(3)]
        if t_nomes:
            novos = [None if f"nome{i}" in tapado else n for i, n in enumerate(t_nomes.result())]
            velhos = sessao.get("nomes") or [None] * 3
            # o que se leu agora manda; uma linha que desta vez não se leu fica com o nome anterior
            sessao["nomes"] = self._juntar_nomes(novos, velhos, any(out["trancados_nos"]))
        out["nomes"] = sessao.get("nomes") or [None] * 3
        out["numeros"], out["numeros_deles"] = t_nums.result()
        for k, letra in (("numeros", "v"), ("numeros_deles", "e")):
            out[k] = [(None, 0.0) if f"{letra}{i}" in tapado else x for i, x in enumerate(out[k])]
        if tapado:
            sessao["_tapado_ant"] = tapado
        ordem.atualizar(sessao, out)
        return out
