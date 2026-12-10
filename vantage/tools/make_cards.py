#!/usr/bin/env python3
"""Cartões de jogador do TURF (arte 2D nossa, feita aqui): 2 padrão + 4 por agente (trilho de mestria), cada um em
duas formas: alto (320x640, cartão do grupo no PLAY e escolha) e largo (720x120, linhas do ecrã VS e da tabela).
Também a arte dos mapas para o cartão do mapa antes da escolha de agentes (a partir das vistas aéreas do --dev=mapview).

Entradas: game/data/agents.json e mastery.json, retratos assets/ui/agents/<agente>.png (--dev=portraits),
ícones das habilidades assets/icons/ab_*.svg (rsvg-convert), letras assets/fonts.
Saída: game/assets/ui/cards/<id>.jpg e <id>_w.jpg; game/assets/ui/maps/<mapa>.jpg

Uso: python3 tools/make_cards.py [--only=kairo] [--maps=/tmp/ms_map]  (mapas: lumen_0_look0.png, kiln_1_look1.png, lota_0_look0.png, bruma_1_look1.png)
"""
import json, math, os, subprocess, sys, tempfile
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageChops, ImageEnhance

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'game')
OUT = os.path.join(ROOT, 'assets', 'ui', 'cards')
FONT = lambda n, s: ImageFont.truetype(os.path.join(ROOT, 'assets', 'fonts', n), s)
DISPLAY = 'Antonio-Bold.ttf'
COND = 'SofiaSansCondensed-Bold.ttf'
INK = (11, 14, 20)
GOLD = (245, 196, 81)
TEAL = (47, 230, 200)
RED = (255, 84, 104)
TALL = (320, 640)
WIDE = (720, 120)


def hexc(h):
    h = h.lstrip('#')
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def grad(size, stops, angle=90.0):
    """gradiente linear com várias paragens [(t, cor)], angle em graus (90 = de cima para baixo)"""
    W, H = size
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    a = math.radians(angle)
    d = (xx - W / 2) * math.cos(a) + (yy - H / 2) * math.sin(a)
    span = abs(W * math.cos(a)) + abs(H * math.sin(a))
    t = np.clip(d / span + 0.5, 0, 1)
    out = np.zeros((H, W, 3), np.float32)
    ts = [s[0] for s in stops]
    for c in range(3):
        out[..., c] = np.interp(t, ts, [s[1][c] for s in stops])
    return Image.fromarray(out.astype(np.uint8), 'RGB')


def glow(size, center, radius, color, alpha, squash=1.0):
    W, H = size
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.sqrt(((xx - center[0]) / radius) ** 2 + ((yy - center[1]) / (radius * squash)) ** 2)
    a = np.clip(1 - d, 0, 1) ** 2 * alpha
    img = np.zeros((H, W, 4), np.uint8)
    img[..., :3] = color
    img[..., 3] = (a * 255).astype(np.uint8)
    return Image.fromarray(img, 'RGBA')


def stripes(size, spacing, width, color, alpha, angle=60, phase=0):
    W, H = size
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    a = math.radians(angle)
    d = (xx * math.cos(a) + yy * math.sin(a) + phase) % spacing
    m = (d < width).astype(np.float32) * alpha
    img = np.zeros((H, W, 4), np.uint8)
    img[..., :3] = color
    img[..., 3] = (m * 255).astype(np.uint8)
    return Image.fromarray(img, 'RGBA')


def grain(img, amt=7, seed=1):
    rng = np.random.default_rng(seed)
    a = np.asarray(img.convert('RGB')).astype(np.int16)
    n = rng.normal(0, amt, a.shape[:2])[..., None]
    return Image.fromarray(np.clip(a + n, 0, 255).astype(np.uint8), 'RGB')


def vignette(img, k=0.55):
    W, H = img.size
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2)
    m = 1 - np.clip((d - 0.55) / 0.9, 0, 1) * k
    a = np.asarray(img.convert('RGB')).astype(np.float32) * m[..., None]
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), 'RGB')


def over(base, layer, pos=(0, 0)):
    base = base.convert('RGBA')
    tmp = Image.new('RGBA', base.size, (0, 0, 0, 0))
    tmp.paste(layer.convert('RGBA'), pos)   # cópia direta (com máscara, o alfa ficava ao quadrado)
    return Image.alpha_composite(base, tmp)


def text_layer(size, txt, font, color, alpha=255, pos=(0, 0), anchor='la', rotate=0, spacing=0):
    W, H = size
    lay = Image.new('RGBA', size, (0, 0, 0, 0))
    if rotate:
        tw = int(font.getlength(txt)) + 40 + spacing * len(txt)
        th = int(font.size * 1.4)
        t = Image.new('RGBA', (tw, th), (0, 0, 0, 0))
        ImageDraw.Draw(t).text((20, 0), txt, font=font, fill=color + (alpha,))
        t = t.rotate(rotate, expand=True, resample=Image.BICUBIC)
        lay.paste(t, pos)
        return lay
    ImageDraw.Draw(lay).text(pos, txt, font=font, fill=color + (alpha,), anchor=anchor)
    return lay


def fit_font(name, txt, max_w, size, min_size=10):
    while size > min_size and FONT(name, size).getlength(txt) > max_w:
        size -= 2
    return FONT(name, size)


_portraits = {}


def portrait(key):
    if key not in _portraits:
        p = os.path.join(ROOT, 'assets', 'ui', 'agents', key + '.png')
        im = Image.open(p).convert('RGBA')
        _portraits[key] = im.crop(im.getbbox())
    return _portraits[key]


def place_portrait(size, key, height_k, x_k, bottom_k=1.0, tint=None, tint_a=0.0, rim=None):
    """retrato escalado à altura height_k*H, centrado em x_k*W, com a base em bottom_k*H. tint pinta-o por cima
    (silhueta); rim acrescenta um contorno de luz na cor dada"""
    W, H = size
    p = portrait(key)
    h = int(H * height_k)
    w = int(p.width * h / p.height)
    p = p.resize((w, h), Image.LANCZOS)
    if tint is not None:
        col = Image.new('RGBA', p.size, tint + (255,))
        p = Image.composite(Image.blend(p, col, tint_a), Image.new('RGBA', p.size, (0, 0, 0, 0)), p.split()[3])
    lay = Image.new('RGBA', size, (0, 0, 0, 0))
    pos = (int(W * x_k - w / 2), int(H * bottom_k - h))
    if rim is not None:
        a = p.split()[3].filter(ImageFilter.GaussianBlur(max(2, h // 90)))
        r = Image.new('RGBA', p.size, rim + (0,))
        r.putalpha(a.point(lambda v: int(min(255, v * 0.45))))
        lay.paste(r, (pos[0] - 2, pos[1] - 2))
    return over(lay, p, pos)


_icons = {}


def icon(key, px):
    k = (key, px)
    if k not in _icons:
        svg = os.path.join(ROOT, 'assets', 'icons', 'ab_' + key + '.svg')
        with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as f:
            tmp = f.name
        subprocess.run(['rsvg-convert', '-w', str(px), '-h', str(px), '-o', tmp, svg], check=True)
        im = Image.open(tmp).convert('RGBA')
        os.unlink(tmp)
        _icons[k] = im.split()[3]   # só a forma (máscara)
    return _icons[k]


def colored(mask, color, alpha=1.0):
    im = Image.new('RGBA', mask.size, color + (0,))
    im.putalpha(mask.point(lambda v: int(v * alpha)))
    return im


def frame(img, color, w=2, inset=0, alpha=255, chamfer=0):
    lay = Image.new('RGBA', img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    W, H = img.size
    i = inset
    if chamfer:
        c = chamfer
        pts = [(i + c, i), (W - 1 - i, i), (W - 1 - i, H - 1 - i - c), (W - 1 - i - c, H - 1 - i), (i, H - 1 - i), (i, i + c), (i + c, i)]
        d.line(pts, fill=color + (alpha,), width=w)
    else:
        d.rectangle([i, i, W - 1 - i, H - 1 - i], outline=color + (alpha,), width=w)
    return over(img, lay)


# ------------------------------------------------------------------ desenhos
def card_field(size, ag, name):
    """1 — Field: a cor do agente a descer, riscas finas, o nome enorme e esbatido, o agente da cintura para cima"""
    W, H = size
    tall = H > W
    col = hexc(ag['color'])
    img = grad(size, [(0, mix(col, INK, 0.35)), (0.55, mix(col, INK, 0.78)), (1, INK)], 90 if tall else 0)
    img = over(img, stripes(size, 18, 2, (255, 255, 255), 0.07, 62))
    # faixa diagonal larga na cor do agente
    band = Image.new('RGBA', size, (0, 0, 0, 0))
    d = ImageDraw.Draw(band)
    if tall:
        d.polygon([(0, H * 0.58), (W, H * 0.36), (W, H * 0.5), (0, H * 0.72)], fill=mix(col, (255, 255, 255), 0.15) + (70,))
        d.polygon([(0, H * 0.75), (W, H * 0.53), (W, H * 0.545), (0, H * 0.765)], fill=mix(col, (255, 255, 255), 0.5) + (150,))
    else:
        d.polygon([(W * 0.52, H), (W * 0.62, 0), (W * 0.7, 0), (W * 0.6, H)], fill=mix(col, (255, 255, 255), 0.15) + (70,))
    img = over(img, band)
    img = over(img, glow(size, (W * (0.5 if tall else 0.78), H * (0.42 if tall else 0.5)), W * (0.6 if tall else 0.22), col, 0.75, 1.4 if tall else 1.0))
    nm = ag['name']
    if tall:
        f = fit_font(DISPLAY, nm, H * 0.95, int(W * 0.62))
        img = over(img, text_layer(size, nm, f, mix(col, INK, 0.8), 120, pos=(-int(W * 0.1), int(H * 0.02)), rotate=-90))
        img = over(img, place_portrait(size, ag['key'], 0.62, 0.52, 1.0, rim=mix(col, (255, 255, 255), 0.3)))
    else:
        f = FONT(DISPLAY, int(H * 0.95))
        img = over(img, text_layer(size, nm, f, mix(col, (255, 255, 255), 0.6), 26, pos=(int(W * 0.03), int(H * 0.5)), anchor='lm'))
        img = over(img, place_portrait(size, ag['key'], 1.7, 0.8, 1.55, rim=mix(col, (255, 255, 255), 0.3)))
    return img


def card_signature(size, ag, name):
    """2 — Signature: a habilidade de assinatura (E) em grande sobre anéis concêntricos, padrão do ícone em fundo"""
    W, H = size
    tall = H > W
    col = hexc(ag['color'])
    ab = ag['abilities']['e']
    img = grad(size, [(0, mix(col, INK, 0.86)), (1, mix(col, INK, 0.6))], 90 if tall else 0)
    # padrão: o ícone pequeno repetido em quincôncio, muito ténue
    s = max(28, int(min(W, H) * (0.16 if tall else 0.3)))
    m = icon(ab['key'], s)
    tile = colored(m, mix(col, (255, 255, 255), 0.5), 0.12)
    for j, y in enumerate(range(-s, H + s, int(s * 1.5))):
        for x in range(-s + (j % 2) * int(s * 0.9), W + s, int(s * 1.8)):
            img = over(img, tile, (x, y))
    c = (W * 0.5, H * 0.44) if tall else (W * 0.74, H * 0.5)
    R = W * 0.42 if tall else H * 0.72
    img = over(img, glow(size, c, R * 1.7, col, 0.8 if sum(col) < 600 else 0.35))
    lay = Image.new('RGBA', size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    for k in range(1, 6):
        r = R * (0.45 + k * 0.22)
        d.ellipse([c[0] - r, c[1] - r, c[0] + r, c[1] + r], outline=mix(col, (255, 255, 255), 0.5) + (int(200 / k ** 0.8),), width=3 if k == 1 else 2)
    # traços de mira nos anéis
    for a in range(0, 360, 30):
        r0, r1 = R * 0.9, R * (1.02 if a % 90 else 1.16)
        ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
        d.line([(c[0] + ca * r0, c[1] + sa * r0), (c[0] + ca * r1, c[1] + sa * r1)], fill=(255, 255, 255, 160), width=2)
    img = over(img, lay)
    big = int(R * 1.15)
    mb = icon(ab['key'], big)
    sh = colored(mb.filter(ImageFilter.GaussianBlur(big // 14)), col, 1.0)
    img = over(img, sh, (int(c[0] - big / 2), int(c[1] - big / 2)))
    img = over(img, colored(mb, mix(col, (255, 255, 255), 0.65), 1.0), (int(c[0] - big / 2), int(c[1] - big / 2)))
    nm = ab['name'].upper()
    if tall:
        f = fit_font(DISPLAY, nm, W * 0.84, 46)
        img = over(img, text_layer(size, nm, f, (255, 255, 255), 235, pos=(W // 2, int(H * 0.82)), anchor='mm'))
        img = over(img, text_layer(size, ag['name'] + '  ·  SIGNATURE', FONT(COND, 16), mix(col, (255, 255, 255), 0.5), 230, pos=(W // 2, int(H * 0.88)), anchor='mm'))
    else:
        f = fit_font(DISPLAY, nm, W * 0.5, 58)
        img = over(img, text_layer(size, nm, f, (255, 255, 255), 30, pos=(int(W * 0.04), int(H * 0.5)), anchor='lm'))
    return img


def contours(size, seed, levels=16):
    """linhas de nível de um relevo inventado (soma de colinas gaussianas), para o cartão da cidade"""
    W, H = size
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    z = np.zeros((H, W), np.float32)
    sc = max(W, H)
    for _ in range(9):
        cx, cy = rng.uniform(-0.2, 1.2) * W, rng.uniform(-0.2, 1.2) * H
        r = rng.uniform(0.15, 0.45) * sc
        z += rng.uniform(0.5, 1.0) * np.exp(-((xx - cx) ** 2 + (yy - cy) ** 2) / (2 * r * r))
    z = (z - z.min()) / (z.max() - z.min() + 1e-6)
    band = (z * levels) % 1.0
    line = np.clip(1 - np.minimum(band, 1 - band) / 0.06, 0, 1)
    major = ((np.floor(z * levels) % 4) == 0).astype(np.float32)
    return line, major, z


def card_origin(size, ag, name):
    """3 — Origin: mapa de relevo inventado com a cidade dele, linhas de nível na cor do agente e a silhueta"""
    W, H = size
    tall = H > W
    col = hexc(ag['color'])
    seed = sum(map(ord, ag['key']))
    img = grad(size, [(0, (14, 19, 28)), (1, (8, 10, 15))], 90)
    line, major, z = contours(size, seed, 18 if tall else 10)
    a = np.clip(line * (0.32 + 0.4 * major), 0, 1)
    lay = np.zeros((H, W, 4), np.uint8)
    lay[..., :3] = col
    lay[..., 3] = (a * 255).astype(np.uint8)
    img = over(img, Image.fromarray(lay, 'RGBA'))
    # grelha fina de mapa
    g = Image.new('RGBA', size, (0, 0, 0, 0))
    d = ImageDraw.Draw(g)
    step = 40 if tall else 32
    for x in range(0, W, step):
        d.line([(x, 0), (x, H)], fill=(255, 255, 255, 24), width=1)
    for y in range(0, H, step):
        d.line([(0, y), (W, y)], fill=(255, 255, 255, 24), width=1)
    img = over(img, g)
    # marcador no ponto mais alto
    iy, ix = np.unravel_index(np.argmax(z), z.shape)
    mk = Image.new('RGBA', size, (0, 0, 0, 0))
    d = ImageDraw.Draw(mk)
    for r, al in ((14, 60), (8, 120)):
        d.ellipse([ix - r, iy - r, ix + r, iy + r], outline=col + (al,), width=2)
    d.ellipse([ix - 3, iy - 3, ix + 3, iy + 3], fill=col + (255,))
    img = over(img, mk)
    city, country = (ag.get('origin', '') + ', ').split(', ')[:2]
    if tall:
        img = over(img, place_portrait(size, ag['key'], 0.5, 0.56, 1.0, tint=mix(col, INK, 0.25), tint_a=0.82))
        f = fit_font(DISPLAY, city.upper(), W * 0.86, 64)
        img = over(img, text_layer(size, city.upper(), f, (255, 255, 255), 240, pos=(int(W * 0.08), int(H * 0.08)), anchor='la'))
        img = over(img, text_layer(size, country.upper(), FONT(COND, 18), col, 240, pos=(int(W * 0.08), int(H * 0.08) + f.size + 10), anchor='la'))
    else:
        img = over(img, place_portrait(size, ag['key'], 1.5, 0.84, 1.45, tint=mix(col, INK, 0.25), tint_a=0.82))
        f = fit_font(DISPLAY, city.upper(), W * 0.5, 64)
        img = over(img, text_layer(size, city.upper(), f, (255, 255, 255), 30, pos=(int(W * 0.04), int(H * 0.5)), anchor='lm'))
    return img


def card_mastery(size, ag, name):
    """4 — Mastery (nível 10): preto e ouro, raios atrás do agente, moldura dupla dourada e o X de mestria"""
    W, H = size
    tall = H > W
    col = hexc(ag['color'])
    img = grad(size, [(0, (20, 16, 10)), (0.6, (9, 9, 11)), (1, (4, 4, 6))], 90 if tall else 0)
    c = (W * 0.5, H * 0.4) if tall else (W * 0.78, H * 0.45)
    # raios dourados
    lay = Image.new('RGBA', size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    R = max(W, H) * 1.2
    for k in range(24):
        a0 = math.radians(k * 15)
        a1 = a0 + math.radians(5)
        d.polygon([c, (c[0] + math.cos(a0) * R, c[1] + math.sin(a0) * R), (c[0] + math.cos(a1) * R, c[1] + math.sin(a1) * R)], fill=GOLD + (34 if k % 2 else 18,))
    img = over(img, lay)
    img = over(img, glow(size, c, W * (0.7 if tall else 0.22), GOLD, 0.5))
    img = over(img, glow(size, c, W * (0.45 if tall else 0.15), col, 0.6))
    if tall:
        img = over(img, place_portrait(size, ag['key'], 0.64, 0.5, 0.96, rim=GOLD))
        # placa de baixo
        pl = Image.new('RGBA', size, (0, 0, 0, 0))
        d = ImageDraw.Draw(pl)
        d.rectangle([0, int(H * 0.8), W, H], fill=(6, 6, 8, 235))
        d.line([(0, int(H * 0.8)), (W, int(H * 0.8))], fill=GOLD + (255,), width=2)
        img = over(img, pl)
        img = over(img, text_layer(size, 'X', FONT(DISPLAY, 74), GOLD, 255, pos=(W // 2, int(H * 0.885)), anchor='mm'))
        for s in (-1, 1):
            ch = Image.new('RGBA', size, (0, 0, 0, 0))
            d = ImageDraw.Draw(ch)
            x0 = W // 2 + s * 46
            for k in range(3):
                x = x0 + s * k * 16
                d.line([(x, int(H * 0.86)), (x + s * 10, int(H * 0.885)), (x, int(H * 0.91))], fill=GOLD + (220 - k * 60,), width=3)
            img = over(img, ch)
        img = over(img, text_layer(size, ag['name'] + ' MASTERY', FONT(COND, 15), GOLD, 220, pos=(W // 2, int(H * 0.955)), anchor='mm'))
    else:
        img = over(img, place_portrait(size, ag['key'], 1.6, 0.78, 1.5, rim=GOLD))
        img = over(img, text_layer(size, 'X', FONT(DISPLAY, int(H * 0.9)), GOLD, 40, pos=(int(W * 0.05), int(H * 0.5)), anchor='lm'))
    img = frame(img.convert('RGB'), GOLD, 2, 5, 230)
    img = frame(img.convert('RGB'), GOLD, 1, 10, 110)
    return img


def card_turf(size, night=False):
    """padrões: TURF (teal, a marca e riscas) e Night Shift (azul-noite, prédios e uma linha vermelha)"""
    W, H = size
    tall = H > W
    if not night:
        img = grad(size, [(0, (18, 44, 48)), (0.6, (11, 20, 26)), (1, INK)], 90 if tall else 0)
        img = over(img, stripes(size, 30, 10, TEAL, 0.05, 62))
        img = over(img, glow(size, (W * 0.5, H * (0.38 if tall else 0.5)), W * (0.6 if tall else 0.25), TEAL, 0.25))
        # a marca: T de duas peças e o ponto de mira
        lay = Image.new('RGBA', size, (0, 0, 0, 0))
        d = ImageDraw.Draw(lay)
        s = W * 0.62 if tall else H * 0.7
        ox, oy = (W / 2 - s / 2, H * 0.38 - s / 2) if tall else (W * 0.92 - s / 2, H * 0.5 - s / 2)
        P = lambda pts: [(ox + x * s, oy + y * s) for x, y in pts]
        d.polygon(P([(0.2, 0.24), (0.8, 0.24), (0.75, 0.35), (0.25, 0.35)]), fill=TEAL + (235,))
        d.polygon(P([(0.445, 0.385), (0.555, 0.385), (0.535, 0.7), (0.5, 0.74), (0.465, 0.7)]), fill=(236, 232, 225, 235))
        r = s * 0.035
        cx, cy = ox + 0.5 * s, oy + 0.81 * s
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=RED + (255,))
        img = over(img, lay)
        if tall:
            img = over(img, text_layer(size, 'TURF', FONT(DISPLAY, 72), (236, 232, 225), 235, pos=(W // 2, int(H * 0.72)), anchor='mm'))
            img = over(img, text_layer(size, 'STANDARD ISSUE', FONT(COND, 16), TEAL, 220, pos=(W // 2, int(H * 0.79)), anchor='mm'))
        else:
            img = over(img, text_layer(size, 'TURF', FONT(DISPLAY, int(H * 0.9)), (255, 255, 255), 22, pos=(int(W * 0.04), int(H * 0.5)), anchor='lm'))
        return img
    img = grad(size, [(0, (16, 22, 44)), (0.7, (9, 12, 24)), (1, (5, 6, 12))], 90 if tall else 0)
    rng = np.random.default_rng(7)
    lay = Image.new('RGBA', size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    for _ in range(60 if tall else 80):
        x, y = rng.uniform(0, W), rng.uniform(0, H * 0.55)
        r = rng.uniform(0.6, 1.6)
        d.ellipse([x - r, y - r, x + r, y + r], fill=(220, 230, 255, int(rng.uniform(60, 200))))
    img = over(img, lay)
    img = over(img, glow(size, (W * 0.7, H * (0.3 if tall else 0.3)), W * (0.35 if tall else 0.08), (230, 236, 255), 0.25))
    # prédios
    sky = Image.new('RGBA', size, (0, 0, 0, 0))
    d = ImageDraw.Draw(sky)
    base = H * (0.78 if tall else 0.95)
    x = -10
    while x < W:
        bw = rng.uniform(0.08, 0.2) * (W if tall else W * 0.3)
        bh = rng.uniform(0.12, 0.42) * (H if tall else H * 2.2)
        top = base - bh
        d.rectangle([x, top, x + bw, H], fill=(22, 30, 58, 255))
        d.line([(x, top), (x + bw, top)], fill=(70, 90, 150, 255), width=1)
        for wy in np.arange(top + 8, base - 6, 12):
            for wx in np.arange(x + 5, x + bw - 6, 9):
                if rng.random() < 0.3:
                    d.rectangle([wx, wy, wx + 3, wy + 4], fill=(255, 196, 120, int(rng.uniform(90, 200))))
        x += bw + rng.uniform(1, 6)
    img = over(img, sky)
    l2 = Image.new('RGBA', size, (0, 0, 0, 0))
    ImageDraw.Draw(l2).line([(0, base), (W, base)], fill=RED + (230,), width=3)
    img = over(img, l2)
    if tall:
        img = over(img, text_layer(size, 'NIGHT SHIFT', FONT(DISPLAY, 50), (236, 232, 225), 235, pos=(W // 2, int(H * 0.88)), anchor='mm'))
    return img


def finish(img, seed):
    img = vignette(img.convert('RGB'), 0.45)
    return grain(img, 5, seed)


def save(img, path):
    img.convert('RGB').save(path, 'JPEG', quality=88, optimize=True, progressive=True)


def make_maps(src):
    out = os.path.join(ROOT, 'assets', 'ui', 'maps')
    os.makedirs(out, exist_ok=True)
    for name, f, crop in (('lumen', 'lumen_0_look0.png', (0.0, 0.08)), ('kiln', 'kiln_1_look1.png', (0.0, 0.1)),
                         ('lota', 'lota_0_look0.png', (0.0, 0.1)), ('bruma', 'bruma_1_look1.png', (0.0, 0.1))):
        p = os.path.join(src, f)
        if not os.path.exists(p):
            print('sem', p)
            continue
        im = Image.open(p).convert('RGB')
        W, H = im.size
        im = im.crop((0, int(H * crop[1]), W, H)).resize((1280, int(1280 * (H - int(H * crop[1])) / W)), Image.LANCZOS)
        im = ImageEnhance.Contrast(im).enhance(1.35)
        im = ImageEnhance.Color(im).enhance(1.25)
        # luz quente de fim de tarde a vir de um lado e azul frio do outro
        w2, h2 = im.size
        warm = grad((w2, h2), [(0, (255, 170, 90)), (1, (60, 90, 160))], 20)
        im = Image.blend(im, ImageChops.multiply(im, warm), 0.45)
        im = ImageEnhance.Brightness(im).enhance(1.15)
        im = vignette(im, 0.6)
        im = grain(im, 4, 3)
        im.save(os.path.join(out, name + '.jpg'), 'JPEG', quality=86, optimize=True, progressive=True)
        print('mapa', name, im.size)


def main():
    only = None
    maps = None
    for a in sys.argv[1:]:
        if a.startswith('--only='):
            only = a[7:].split(',')
        if a.startswith('--maps='):
            maps = a[7:]
    if maps:
        make_maps(maps)
    os.makedirs(OUT, exist_ok=True)
    agents = json.load(open(os.path.join(ROOT, 'data', 'agents.json')))['list']
    mastery = json.load(open(os.path.join(ROOT, 'data', 'mastery.json')))
    n = 0
    if not only:
        for night, cid in ((False, 'turf'), (True, 'turf_night')):
            for size, suf in ((TALL, ''), (WIDE, '_w')):
                save(finish(card_turf(size, night), n), os.path.join(OUT, cid + suf + '.jpg'))
                n += 1
    designs = [card_field, card_signature, card_origin, card_mastery]
    for ag in agents:
        if only and ag['key'] not in only:
            continue
        names = mastery['agents'][ag['key']]['cards']
        for i, fn in enumerate(designs):
            for size, suf in ((TALL, ''), (WIDE, '_w')):
                img = fn(size, ag, names[i])
                save(finish(img, n), os.path.join(OUT, '%s_%d%s.jpg' % (ag['key'], i + 1, suf)))
                n += 1
    print('cartões', n)


if __name__ == '__main__':
    main()
