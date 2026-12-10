#!/usr/bin/env python3
"""Pós-processamento das imagens geradas pelo Meshy (art/meshy/ui/*.png): tira o fundo de cor lisa (magenta/verde)
e corta as folhas com vários ícones em ficheiros separados. Não desenha nada: só recorta, tira o fundo e redimensiona.

  python3 tools/ai_cutout.py icons <folha.png> <saída1.png,saída2.png,...> [--size=256] [--global] [--t=90] [--pad=0.06]
      ícones por ordem de leitura (linhas de cima para baixo, da esquerda para a direita); '-' salta um ícone.
      --global tira também o fundo fechado dentro do ícone (molduras com o meio vazio).
  python3 tools/ai_cutout.py panels <folha> x|y <saída1,...> --crop=WxH [--fy=..] [--fx=..] [--sub=0:0.7,-,...]
      painéis separados por faixas escuras; --sub fica só com essa fração do painel (na outra direção)
  python3 tools/ai_cutout.py cells <folha.png> <RxC> <saída1,...> [--crop=WxH] [--alpha] (corta em células iguais;
      --crop corta cada célula ao centro para essa proporção e tamanho; --alpha tira o fundo como em icons)
"""
import os, sys
import numpy as np
from PIL import Image
from scipy import ndimage


def opts():
    a = [x for x in sys.argv[1:] if not x.startswith('--')]
    o = dict(x[2:].split('=', 1) if '=' in x else (x[2:], '1') for x in sys.argv[1:] if x.startswith('--'))
    return a, o


def bg_color(rgb):
    b = np.concatenate([rgb[0], rgb[-1], rgb[:, 0], rgb[:, -1]])
    return np.median(b, axis=0)


def cut_alpha(rgb, t=90.0, glob=False, holes=0.0):
    """alfa a partir da distância à cor do fundo; o fundo é o que toca na borda (ou tudo, com glob)"""
    bg = bg_color(rgb)
    d = np.sqrt(((rgb - bg) ** 2).sum(-1))
    near = d <= t
    if glob:
        bgm = near
    elif holes:
        # fundo que tocou na borda + buracos fechados quase da cor exata do fundo (miolo de anéis, argolas)
        lab, n = ndimage.label(near)
        edge = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))) - {0}
        bgm = np.isin(lab, list(edge)) | ndimage.binary_opening(d <= holes, iterations=2)
    else:
        lab, n = ndimage.label(near)
        edge = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))) - {0}
        bgm = np.isin(lab, list(edge))
    a = np.where(bgm, 0.0, 1.0)
    # orla suave: píxeis de fundo junto ao desenho ganham alfa pela distância (antialiasing do Meshy)
    ring = bgm & ndimage.binary_dilation(~bgm, iterations=2)
    a[ring] = np.clip((d[ring] - t * 0.45) / (t * 0.55), 0, 1)
    edge_fg = (~bgm) & ndimage.binary_dilation(bgm, iterations=1)
    a[edge_fg] = np.clip(d[edge_fg] / (t * 1.4), 0.35, 1.0)
    # tira a cor do fundo que ficou nas orlas
    aa = np.maximum(a, 1e-3)[..., None]
    col = np.clip((rgb - (1 - aa) * bg) / aa, 0, 255)
    col = np.where(a[..., None] > 0.98, rgb, col)
    # despill nos 3 px junto ao fundo: magenta (R e B acima do G) ou verde (G acima de R e B)
    near_bg = ndimage.binary_dilation(bgm, iterations=3) & (a > 0)
    R, G, B = col[..., 0], col[..., 1], col[..., 2]
    if bg[1] < min(bg[0], bg[2]):
        ex = np.clip(np.minimum(R, B) - G, 0, None) * near_bg
        col[..., 0] -= ex; col[..., 2] -= ex
    elif bg[1] > max(bg[0], bg[2]):
        ex = np.clip(G - np.maximum(R, B), 0, None) * near_bg
        col[..., 1] -= ex
    return np.dstack([col, a * 255]).astype(np.uint8)


def components(alpha, min_frac=0.004, max_aspect=99.0):
    m = alpha > 40
    m = ndimage.binary_dilation(m, iterations=6)
    lab, n = ndimage.label(m)
    objs = ndimage.find_objects(lab)
    out = []
    tot = m.size
    for i, sl in enumerate(objs):
        area = (lab[sl] == i + 1).sum()
        if area < tot * min_frac: continue
        h, w = sl[0].stop - sl[0].start, sl[1].stop - sl[1].start
        if w > h * max_aspect: continue      # legendas (texto largo e baixo)
        out.append((sl, i + 1))
    # ordem de leitura: linhas pelo centro em y (tolerância de meia altura média)
    if not out: return []
    hs = np.median([s[0].stop - s[0].start for s, _ in out])
    out.sort(key=lambda o: (o[0][0].start + o[0][0].stop) / 2)
    rows, cur = [], [out[0]]
    for o in out[1:]:
        cy = (o[0][0].start + o[0][0].stop) / 2
        py = np.mean([(c[0][0].start + c[0][0].stop) / 2 for c in cur])
        if abs(cy - py) < hs * 0.5: cur.append(o)
        else: rows.append(cur); cur = [o]
    rows.append(cur)
    res = []
    for r in rows: res += sorted(r, key=lambda o: o[0][1].start)
    return [(sl, lab) for sl, lab in [(o[0], o[1]) for o in res]], lab


def save_icon(rgba, sl, labid, lab, path, size, pad, fixed=None):
    if fixed:
        # tamanho fixo à volta do centro do desenho: todos os ícones da folha ficam à mesma escala
        fw, fh = fixed
        cy, cx = (sl[0].start + sl[0].stop) // 2, (sl[1].start + sl[1].stop) // 2
        H, W = rgba.shape[:2]
        can = np.zeros((fh, fw, 4), np.uint8)
        keep = ndimage.binary_dilation(lab == labid, iterations=2)
        y0, x0 = cy - fh // 2, cx - fw // 2
        ys0, xs0 = max(0, y0), max(0, x0)
        ys1, xs1 = min(H, y0 + fh), min(W, x0 + fw)
        part = rgba[ys0:ys1, xs0:xs1].copy()
        part[..., 3] = np.where(keep[ys0:ys1, xs0:xs1], part[..., 3], 0)
        can[ys0 - y0:ys1 - y0, xs0 - x0:xs1 - x0] = part
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        Image.fromarray(can, 'RGBA').save(path, optimize=True)
        return
    sub = rgba[sl].copy()
    keep = ndimage.binary_dilation(lab[sl] == labid, iterations=2)
    sub[..., 3] = np.where(keep, sub[..., 3], 0)
    h, w = sub.shape[:2]
    side = int(max(h, w) * (1 + 2 * pad))
    can = np.zeros((side, side, 4), np.uint8)
    y0, x0 = (side - h) // 2, (side - w) // 2
    can[y0:y0 + h, x0:x0 + w] = sub
    im = Image.fromarray(can, 'RGBA')
    if size: im = im.resize((size, size), Image.LANCZOS)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    im.save(path, optimize=True)


def main():
    a, o = opts()
    mode, src = a[0], a[1]
    rgb = np.asarray(Image.open(src).convert('RGB')).astype(np.float32)
    t = float(o.get('t', 90))
    if 'erase' in o:
        # faixas horizontais com legendas que o gerador escreveu sem se pedir: passam a cor do fundo
        bc = bg_color(rgb)
        for band in o['erase'].split(','):
            y0, y1 = map(int, band.split(':'))
            rgb[y0:y1] = bc
    if mode == 'icons':
        outs = a[2].split(',')
        rgba = cut_alpha(rgb, t, 'global' in o, float(o.get('holes', 0)))
        comps, lab = components(rgba[..., 3].astype(np.float32), float(o.get('minfrac', 0.004)), float(o.get('maxaspect', 99)))
        print(len(comps), 'ícones encontrados,', len(outs), 'pedidos')
        for (sl, lid), p in zip(comps, outs):
            if p == '-': continue
            save_icon(rgba, sl, lid, lab, p, int(o.get('size', 256)), float(o.get('pad', 0.06)),
                      tuple(map(int, o['fixed'].split('x'))) if 'fixed' in o else None)
            print(' ', p)
    elif mode == 'panels':
        # painéis separados por faixas escuras (cartões): x = lado a lado, y = de cima para baixo
        axis, outs = a[2], a[3].split(',')
        tw, th = map(int, o['crop'].split('x'))
        # moldura lisa à volta da folha toda (o Meshy às vezes põe uma borda cinzenta): corta-se
        bc = bg_color(rgb)
        far = np.sqrt(((rgb - bc) ** 2).sum(-1)) > 30
        ys = np.where(far.mean(1) > 0.05)[0]; xs = np.where(far.mean(0) > 0.05)[0]
        if bc.mean() > 60 and ys.size and xs.size:
            rgb = rgb[ys[0]:ys[-1] + 1, xs[0]:xs[-1] + 1]
        lum = rgb.mean(-1)
        dark = (lum < 45).mean(axis=0 if axis == 'x' else 1)
        L = dark.size
        # fronteiras: perto de k*L/N, a faixa mais escura (os painéis vêm quase iguais mas não exatos)
        N = len(outs)
        sm = np.convolve(dark, np.ones(7) / 7, mode='same')
        bounds = [0]
        for k in range(1, N):
            c = int(k * L / N); w = int(L * 0.1 / N * 2)
            bounds.append(c - w + int(np.argmax(sm[c - w:c + w])))
        bounds.append(L)
        segs = list(zip(bounds[:-1], bounds[1:]))
        fys = [float(x) for x in o.get('fy', '0.5').split(',')]
        for k, ((s0, s1), p) in enumerate(zip(segs, outs)):
            if p == '-': continue
            ins = 3
            if axis == 'x': im = Image.fromarray(rgb[:, s0 + ins:s1 - ins].astype(np.uint8))
            else: im = Image.fromarray(rgb[s0 + ins:s1 - ins].astype(np.uint8))
            # tira a margem escura que sobra nos outros lados
            arr = np.asarray(im).mean(-1)
            def edge_run(v, cap):
                # faixas escuras só a partir das pontas, no máximo cap píxeis
                a0 = 0
                while a0 < cap and v[a0] > 0.97: a0 += 1
                b0 = 0
                while b0 < cap and v[-1 - b0] > 0.97: b0 += 1
                return a0, b0
            r0, r1 = edge_run((arr < 45).mean(1), int(arr.shape[0] * 0.06))
            c0, c1 = edge_run((arr < 45).mean(0), int(arr.shape[1] * 0.06))
            im = im.crop((c0 + ins, r0 + ins, arr.shape[1] - c1 - ins, arr.shape[0] - r1 - ins))
            # --sub=a:b,... só uma parte do painel na outra direção (frações; '-' = tudo): painéis com 2 desenhos
            subs = o.get('sub', '').split(',') if 'sub' in o else []
            if k < len(subs) and subs[k] not in ('', '-'):
                f0, f1 = map(float, subs[k].split(':'))
                if axis == 'x': im = im.crop((0, int(im.height * f0), im.width, int(im.height * f1)))
                else: im = im.crop((int(im.width * f0), 0, int(im.width * f1), im.height))
            ar = tw / th
            cw, ch = im.size
            if cw / ch > ar: nw, nh = int(ch * ar), ch
            else: nw, nh = cw, int(cw / ar)
            fy = fys[k] if k < len(fys) else fys[-1]
            fx = float(o.get('fx', 0.5))
            x0, y0 = int((cw - nw) * fx), int((ch - nh) * fy)
            im = im.crop((x0, y0, x0 + nw, y0 + nh)).resize((tw, th), Image.LANCZOS)
            os.makedirs(os.path.dirname(os.path.abspath(p)), exist_ok=True)
            im.convert('RGB').save(p, quality=90)
            print(' ', p, (s1 - s0), (cw, ch))
    elif mode == 'cells':
        R, C = map(int, a[2].lower().split('x'))
        outs = a[3].split(',')
        H, W = rgb.shape[:2]
        img = cut_alpha(rgb, t, 'global' in o, float(o.get('holes', 0))) if 'alpha' in o else rgb.astype(np.uint8)
        k = 0
        for r in range(R):
            for c in range(C):
                if k >= len(outs): break
                p = outs[k]; k += 1
                if p == '-': continue
                cell = img[r * H // R:(r + 1) * H // R, c * W // C:(c + 1) * W // C]
                im = Image.fromarray(cell)
                if 'inset' in o:
                    i = int(o['inset']); im = im.crop((i, i, im.width - i, im.height - i))
                if 'crop' in o:
                    tw, th = map(int, o['crop'].split('x'))
                    ar = tw / th
                    cw, ch = im.size
                    if cw / ch > ar: nw, nh = int(ch * ar), ch
                    else: nw, nh = cw, int(cw / ar)
                    fy = float(o.get('fy', 0.5))
                    x0, y0 = (cw - nw) // 2, int((ch - nh) * fy)
                    im = im.crop((x0, y0, x0 + nw, y0 + nh)).resize((tw, th), Image.LANCZOS)
                os.makedirs(os.path.dirname(os.path.abspath(p)), exist_ok=True)
                if p.endswith('.jpg'): im.convert('RGB').save(p, quality=90)
                else: im.save(p, optimize=True)
                print(' ', p)


if __name__ == '__main__':
    main()
