"""Litter and stains for the pavements: game/assets/city_extra/litter.png (4 x 4 cells of 256 px, RGBA).

Cells: 0-2 oil stains, 3-4 wet patches, 5-6 newspapers, 7-8 crushed cans, 9-10 dead leaves,
11 cigarette butts, 12 crisp packet, 13-14 cracks, 15 gum spots.
Usage: python3 tools/litter_tex.py
"""
import math
import os
import random

from PIL import Image, ImageDraw, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "game", "assets", "city_extra", "litter.png")
S = 256
rnd = random.Random(11)


def cell():
    return Image.new("RGBA", (S, S), (0, 0, 0, 0))


def blotch(color, alpha, blur, n=14, spread=60):
    im = cell()
    m = Image.new("L", (S, S), 0)
    d = ImageDraw.Draw(m)
    for _ in range(n):
        r = rnd.randint(18, 55)
        x = S // 2 + rnd.randint(-spread, spread)
        y = S // 2 + rnd.randint(-spread, spread)
        d.ellipse([x - r, y - r * 0.8, x + r, y + r * 0.8], fill=255)
    m = m.filter(ImageFilter.GaussianBlur(blur))
    fade = Image.radial_gradient("L").resize((S, S)).point(lambda v: 255 - v)
    m = Image.composite(m, Image.new("L", (S, S), 0), fade)
    im = Image.new("RGBA", (S, S), color + (0,))
    im.putalpha(m.point(lambda v: int(v * alpha)))
    return im


def newspaper():
    im = cell()
    d = ImageDraw.Draw(im)
    w, h = rnd.randint(120, 170), rnd.randint(90, 130)
    page = Image.new("RGBA", (w, h), (226, 222, 210, 255))
    pd = ImageDraw.Draw(page)
    pd.rectangle([8, 8, w - 8, 22], fill=(40, 40, 40, 255))
    for y in range(30, h - 8, 7):
        for x0 in (8, w // 2 + 3):
            pd.line([(x0, y), (x0 + w // 2 - 14, y)], fill=(120, 120, 120, 255), width=2)
    pd.rectangle([w // 2 + 3, 30, w - 8, 60], fill=(150, 160, 170, 255))
    page = page.rotate(rnd.uniform(0, 360), expand=True, resample=Image.BICUBIC)
    im.alpha_composite(page, ((S - page.size[0]) // 2, (S - page.size[1]) // 2))
    # crease shadow
    d.line([(S // 2 - 40, S // 2 - 30), (S // 2 + 40, S // 2 + 30)], fill=(0, 0, 0, 40), width=3)
    return im


def can(col):
    im = cell()
    body = Image.new("RGBA", (70, 34), col + (255,))
    bd = ImageDraw.Draw(body)
    bd.rectangle([0, 0, 8, 34], fill=(190, 190, 195, 255))
    bd.rectangle([62, 0, 70, 34], fill=(170, 170, 175, 255))
    bd.line([(10, 8), (60, 8)], fill=(255, 255, 255, 140), width=3)
    bd.polygon([(30, 0), (38, 34), (42, 34), (34, 0)], fill=tuple(int(c * 0.6) for c in col) + (255,))
    body = body.rotate(rnd.uniform(0, 360), expand=True, resample=Image.BICUBIC)
    shadow = Image.new("RGBA", body.size, (0, 0, 0, 0))
    shadow.putalpha(body.split()[3].point(lambda v: v // 3))
    im.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(3)), ((S - body.size[0]) // 2 + 4, (S - body.size[1]) // 2 + 4))
    im.alpha_composite(body, ((S - body.size[0]) // 2, (S - body.size[1]) // 2))
    return im


def leaves():
    im = cell()
    for _ in range(26):
        lf = Image.new("RGBA", (34, 20), (0, 0, 0, 0))
        c = rnd.choice([(170, 90, 30), (200, 130, 40), (140, 70, 30), (190, 150, 60), (110, 60, 25)])
        ImageDraw.Draw(lf).ellipse([0, 0, 33, 19], fill=c + (235,))
        ImageDraw.Draw(lf).line([(2, 10), (32, 10)], fill=tuple(v // 2 for v in c) + (255,), width=1)
        lf = lf.rotate(rnd.uniform(0, 360), expand=True, resample=Image.BICUBIC)
        a = rnd.uniform(0, 2 * math.pi)
        r = rnd.uniform(0, 85)
        im.alpha_composite(lf, (int(S / 2 + math.cos(a) * r - 17), int(S / 2 + math.sin(a) * r - 17)))
    return im


def butts():
    im = cell()
    d = ImageDraw.Draw(im)
    for _ in range(11):
        x, y = rnd.randint(50, 206), rnd.randint(50, 206)
        a = rnd.uniform(0, math.pi)
        dx, dy = math.cos(a) * 9, math.sin(a) * 9
        d.line([(x - dx, y - dy), (x, y)], fill=(225, 220, 210, 255), width=5)
        d.line([(x, y), (x + dx * 0.7, y + dy * 0.7)], fill=(205, 140, 70, 255), width=5)
    return im


def packet():
    im = cell()
    p = Image.new("RGBA", (64, 88), (220, 40, 50, 255))
    pd = ImageDraw.Draw(p)
    pd.rectangle([0, 0, 64, 10], fill=(200, 200, 205, 255))
    pd.rectangle([0, 78, 64, 88], fill=(200, 200, 205, 255))
    pd.ellipse([14, 28, 50, 60], fill=(255, 210, 60, 255))
    p = p.rotate(rnd.uniform(0, 360), expand=True, resample=Image.BICUBIC)
    im.alpha_composite(p, ((S - p.size[0]) // 2, (S - p.size[1]) // 2))
    return im


def crack():
    im = cell()
    d = ImageDraw.Draw(im)
    x, y = 20, rnd.randint(90, 160)
    pts = [(x, y)]
    while x < S - 20:
        x += rnd.randint(10, 22)
        y += rnd.randint(-14, 14)
        pts.append((x, y))
        if rnd.random() < 0.25:
            bx, by = x, y
            for _ in range(3):
                bx += rnd.randint(6, 14)
                by += rnd.choice([-1, 1]) * rnd.randint(6, 14)
                d.line([pts[-1], (bx, by)], fill=(20, 20, 20, 190), width=2)
    d.line(pts, fill=(15, 15, 15, 220), width=3)
    return im.filter(ImageFilter.GaussianBlur(0.6))


def gum():
    im = cell()
    d = ImageDraw.Draw(im)
    for _ in range(14):
        x, y, r = rnd.randint(30, 226), rnd.randint(30, 226), rnd.randint(4, 8)
        d.ellipse([x - r, y - r, x + r, y + r], fill=(60, 58, 55, 200))
    return im


def main():
    cells = [blotch((12, 10, 8), 0.85, 10), blotch((18, 14, 10), 0.7, 14, 9), blotch((8, 8, 12), 0.75, 8, 18, 80),
             blotch((25, 28, 32), 0.55, 18, 10), blotch((20, 22, 26), 0.5, 22, 16, 75),
             newspaper(), newspaper(), can((200, 30, 40)), can((30, 90, 200)), leaves(), leaves(), butts(), packet(),
             crack(), crack(), gum()]
    atlas = Image.new("RGBA", (S * 4, S * 4), (0, 0, 0, 0))
    for i, c in enumerate(cells):
        atlas.paste(c, ((i % 4) * S, (i // 4) * S))
    atlas.save(OUT)
    print("litter cells", len(cells))


if __name__ == "__main__":
    main()
