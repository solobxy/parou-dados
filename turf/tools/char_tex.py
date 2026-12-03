#!/usr/bin/env python3
"""Textures for the character kit: skin/hair/eyes from Quaternius Universal Base Characters (CC0) and a fabric
array (8 tiles, 512 px) from ambientCG (CC0). Fabric tiles are stored as luminance detail around 0.85 so the
shader can tint them with any paint colour; the plaid tile keeps its colours.

Usage: python3 tools/char_tex.py      -> game/assets/chars2/tex/
"""
import os, json
from PIL import Image, ImageStat

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'game', 'assets', 'chars2', 'tex')
U = '/home/claude/dl/ubc/Universal Base Characters[Standard]/'
T = U + 'Base Characters/Textures/'
N = T + 'Normals Unity - Godot/'
HT = U + 'Hairstyles/Textures/'
ACG = '/home/claude/dl/acgfab/'
FABRICS = ['Fabric030', 'Fabric023', 'Fabric039', 'Fabric048', 'Leather027', 'Fabric044', 'Fabric032', 'Fabric050']
KEEP_COLOUR = {'Fabric050'}
SIZE = 1024
TILE = 512


def acg(name, kind):
    for repo in os.listdir(ACG):
        p = os.path.join(ACG, repo, name, '1K-JPG', '%s_1K-JPG_%s.jpg' % (name, kind))
        if os.path.exists(p): return p
    raise SystemExit('missing ' + name + ' ' + kind)


def save(im, name, size=None):
    if size: im = im.resize((size, size), Image.LANCZOS)
    im.save(os.path.join(OUT, name), optimize=True)


def main():
    os.makedirs(OUT, exist_ok=True)
    save(Image.open(T + 'T_Superhero_Male_Dark.png').convert('RGB'), 'skin_m.png', SIZE)
    save(Image.open(T + 'T_Superhero_Female_Dark_BaseColor.png').convert('RGB'), 'skin_f.png', SIZE)
    save(Image.open(N + 'T_Superhero_Male_Normal.png').convert('RGB'), 'skin_m_n.png', SIZE)
    save(Image.open(N + 'T_Superhero_Female_Normal.png').convert('RGB'), 'skin_f_n.png', SIZE)
    save(Image.open(HT + 'T_Hair_1_BaseColor.png').convert('RGB'), 'hair1.png', 512)
    save(Image.open(HT + 'T_Hair_2_BaseColor.png').convert('RGB'), 'hair2.png', 512)
    save(Image.open(T + 'T_Eye_Brown.png').convert('RGB'), 'eyes.png', 256)
    # reference skin colour: mean of the saturated (skin) pixels of the male texture
    im = Image.open(os.path.join(OUT, 'skin_m.png')).convert('HSV')
    rgb = Image.open(os.path.join(OUT, 'skin_m.png')).convert('RGB')
    px, rp = im.getdata(), rgb.getdata()
    acc = [0, 0, 0]; n = 0
    for (h, s, v), (r, g, b) in zip(px, rp):
        if s > 70 and v > 60:
            acc[0] += r; acc[1] += g; acc[2] += b; n += 1
    ref = [round(c / n / 255.0, 4) for c in acc]
    # fabric arrays: 4 x 2 tiles
    alb = Image.new('RGB', (TILE * 4, TILE * 2))
    nrm = Image.new('RGB', (TILE * 4, TILE * 2))
    for i, f in enumerate(FABRICS):
        x, y = (i % 4) * TILE, (i // 4) * TILE
        c = Image.open(acg(f, 'Color')).convert('RGB').resize((TILE, TILE), Image.LANCZOS)
        if f not in KEEP_COLOUR:
            l = c.convert('L')
            mean = ImageStat.Stat(l).mean[0] or 1.0
            # detail around 0.85 with the contrast softened a bit
            l = l.point(lambda v: max(0, min(255, int(217 + (v - mean) * 0.75))))
            c = Image.merge('RGB', (l, l, l))
        alb.paste(c, (x, y))
        nrm.paste(Image.open(acg(f, 'NormalGL')).convert('RGB').resize((TILE, TILE), Image.LANCZOS), (x, y))
    alb.save(os.path.join(OUT, 'fabric.png'), optimize=True)
    nrm.save(os.path.join(OUT, 'fabric_n.png'), optimize=True)
    json.dump({'skin_ref': ref, 'fabrics': FABRICS}, open(os.path.join(OUT, 'tex.json'), 'w'), indent=1)
    print('skin_ref', ref)


if __name__ == '__main__':
    main()
