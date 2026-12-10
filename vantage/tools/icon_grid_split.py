# Ícones de habilidades gerados no Meshy (text-to-image, nano-banana-pro): cada imagem é uma grelha 2×2 de glifos
# brancos em fundo preto (C, Q, E, X). Este passo só recorta: separa os 4 quartos, tira as linhas divisórias que a IA
# às vezes desenha (manchas que tocam a borda do quarto), corta à volta do glifo, centra num quadrado com margem e
# grava em branco com o alfa tirado do brilho (orla suave), como os SVG de game-icons.net que já estão no jogo.
# Uso: python3 -I tools/icon_grid_split.py <grelha.png> <pasta de saída> <nome_c> <nome_q> <nome_e> <nome_x>
import sys, os
import numpy as np
from PIL import Image
from scipy import ndimage

src, out, names = sys.argv[1], sys.argv[2], sys.argv[3:7]
S = 256                       # lado do PNG final
MARGIN = 0.1                  # margem à volta do glifo (fração do lado)
im = np.asarray(Image.open(src).convert('L')).astype(np.float32) / 255.0
H, W = im.shape
for qi, name in enumerate(names):
    y0, x0 = (qi // 2) * H // 2, (qi % 2) * W // 2
    q = im[y0:y0 + H // 2, x0:x0 + W // 2].copy()
    h, w = q.shape
    mask = q > 0.45
    lab, n = ndimage.label(mask)
    keep = np.zeros_like(mask)
    edge = max(3, int(0.02 * w))
    for i in range(1, n + 1):
        comp = lab == i
        ys, xs = np.nonzero(comp)
        if ys.size < 30: continue                                              # pó
        touches = ys.min() < edge or xs.min() < edge or ys.max() >= h - edge or xs.max() >= w - edge
        thin = min(np.ptp(ys) + 1, np.ptp(xs) + 1) < 0.04 * w and max(np.ptp(ys) + 1, np.ptp(xs) + 1) > 0.5 * w
        if touches or thin: continue                                           # linha divisória da grelha
        keep |= comp
    keep = ndimage.binary_dilation(keep, iterations=3)
    alpha = np.clip((q - 0.15) / 0.55, 0, 1) * keep
    ys, xs = np.nonzero(alpha > 0.05)
    if ys.size == 0: raise SystemExit(f'{name}: quarto vazio')
    a = alpha[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    side = int(max(a.shape) / (1 - 2 * MARGIN))
    sq = np.zeros((side, side), np.float32)
    oy, ox = (side - a.shape[0]) // 2, (side - a.shape[1]) // 2
    sq[oy:oy + a.shape[0], ox:ox + a.shape[1]] = a
    al = Image.fromarray((sq * 255).astype(np.uint8)).resize((S, S), Image.LANCZOS)
    rgba = Image.merge('RGBA', [Image.new('L', (S, S), 255)] * 3 + [al])
    rgba.save(os.path.join(out, f'ab_{name}.png'), optimize=True)
    print('ok', name, a.shape)
