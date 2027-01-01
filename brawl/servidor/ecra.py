"""O draft ainda está ali por baixo?

Durante o draft abre-se a janela dos gadgets e star powers (ou o chat, ou um aviso): tapa o "VS" e o painel vermelho, mas o
jogo só escurece o resto, e a faixa de cima (a fase, o modo, o mapa, a pesquisa) e a de baixo ficam à vista. Comparam-se
essas duas faixas com as da última vez que se viu o draft. A comparação não liga a brilho nem a contraste, por isso escurecer
não conta. Medido a 1/1/2027 nas capturas guardadas: com a janela verdadeira aberta dá 0,93 ou mais; o ecrã de carregar, a
partida, o lobby, os resultados e a preparação final ficam todos abaixo de 0,73.

De 27/12 a 1/1 não havia esta prova: 2,5 s sem ver o "VS" contavam como "alguém saiu" e o Trunfo apagava tudo a meio do draft
(8 dos 19 drafts de um amigo a 1/1).
"""
import cv2
import numpy as np

ALTURA = 108
FAIXAS = ((0, 14), (99, 108))        # de cima e de baixo, em linhas de 108
SIM, NAO = 0.85, 0.75


def marca(img):
    """A captura em pequeno e a cinzento, para comparar depois."""
    if img is None or getattr(img, "ndim", 0) != 3:
        return None
    h, w = img.shape[:2]
    p = cv2.resize(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), (max(8, int(w * ALTURA / h)), ALTURA), interpolation=cv2.INTER_AREA)
    return cv2.GaussianBlur(p, (0, 0), 1).astype(np.float32)


def _ncc(a, b, m):
    a, b = a[m], b[m]
    a, b = a - a.mean(), b - b.mean()
    d = float(np.linalg.norm(a) * np.linalg.norm(b))
    return float((a * b).sum() / d) if d > 1e-3 else 0.0


def _tapar(m, tapa, esc):
    if tapa:
        x, y, w, h = (float(v) * esc for v in tapa)
        m[max(0, int(y) - 1):int(y + h) + 2, max(0, int(x) - 1):int(x + w) + 2] = False


def semelhanca(antes, agora, tapa_antes=None, tapa=None, esc=ALTURA / 540):
    """(faixa de cima, faixa de baixo), cada uma de -1 a 1, ou None onde o cartão do Trunfo não deixa comparar."""
    if antes is None or agora is None or antes.shape != agora.shape:
        return None, None
    r = []
    for y0, y1 in FAIXAS:
        m = np.zeros(antes.shape, bool)
        m[y0:y1] = True
        cheia = int(m.sum())
        _tapar(m, tapa_antes, esc)
        _tapar(m, tapa, esc)
        r.append(_ncc(antes, agora, m) if m.sum() >= cheia * 0.3 else None)
    return r[0], r[1]


def e_o_draft(antes, agora, tapa_antes=None, tapa=None, esc=ALTURA / 540):
    """True: o draft está ali, tapado. False: é outro ecrã. None: não dá para dizer. E a semelhança medida."""
    cima, baixo = semelhanca(antes, agora, tapa_antes, tapa, esc)
    if cima is None and baixo is None:
        return None, None
    if cima is None:
        return (True if baixo >= 0.9 else None), round(baixo, 2)
    if cima >= SIM:
        return True, round(cima, 2)
    if cima < NAO and (baixo is None or baixo < 0.9):
        return False, round(cima, 2)
    return None, round(cima, 2)
