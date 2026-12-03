"""Graffiti atlas for the city walls: game/assets/city_extra/graffiti.png (4 x 4 cells of 512 x 256).

Throw-ups (bubble letters with gradient fill, double outline, shadow and drips), quick tags and
stencils. Fonts are SIL OFL (Archivo Black, Anton, Comic Relief); only the rendered pixels ship.
Usage: python3 tools/graffiti_tex.py
"""
import math
import os
import random

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "game", "assets", "city_extra", "graffiti.png")
GF = "/usr/share/fonts/truetype/google-fonts/ofl"
F_BLOCK = GF + "/archivoblack/ArchivoBlack-Regular.ttf"
F_TALL = GF + "/anton/Anton-Regular.ttf"
F_HAND = GF + "/comicrelief/ComicRelief-Bold.ttf"
CW, CH = 512, 256
COLS, ROWS = 4, 4

PALETTES = [
    # fill top, fill bottom, inner outline, outer outline, shadow
    ((255, 214, 64), (255, 120, 30), (25, 18, 30), (250, 250, 250), (60, 20, 90)),
    ((90, 230, 255), (40, 110, 255), (15, 20, 40), (255, 240, 90), (20, 30, 80)),
    ((255, 110, 190), (190, 40, 220), (30, 10, 35), (120, 255, 220), (40, 10, 60)),
    ((140, 255, 110), (20, 170, 90), (10, 30, 20), (255, 255, 255), (10, 60, 40)),
    ((255, 90, 70), (170, 20, 40), (20, 10, 10), (255, 220, 120), (60, 10, 10)),
    ((250, 250, 250), (170, 190, 210), (20, 20, 25), (255, 80, 120), (30, 30, 40)),
    ((255, 170, 60), (240, 70, 140), (25, 10, 25), (90, 220, 255), (50, 15, 50)),
    ((180, 140, 255), (90, 60, 220), (15, 10, 35), (255, 200, 80), (25, 15, 70)),
]
THROWUPS = ["TURF", "CALDER", "KINGZ", "RAW", "DOCKS", "LOWKEY", "4EVA", "NOVA"]
TAGS = ["Zeke", "MOB", "Rizo", "D-Z", "Kaz", "Vex"]
STENCILS = ["NO COPS", "PORT CALDER"]


def gradient(size, top, bot):
    g = Image.new("RGBA", size)
    d = ImageDraw.Draw(g)
    for y in range(size[1]):
        t = y / max(1, size[1] - 1)
        d.line([(0, y), (size[0], y)], fill=tuple(int(a + (b - a) * t) for a, b in zip(top, bot)) + (255,))
    return g


def letters_mask(word, font, size, wobble, rnd):
    """Each letter drawn on its own, slightly rotated and bounced: hand-painted feel."""
    m = Image.new("L", size, 0)
    widths = [font.getbbox(ch)[2] - font.getbbox(ch)[0] for ch in word]
    overlap = int(font.size * 0.12)
    total = sum(widths) - overlap * (len(word) - 1)
    x = (size[0] - total) // 2
    for ch, w in zip(word, widths):
        tile = Image.new("L", (int(w * 1.8) + 40, int(font.size * 1.9)), 0)
        bb = font.getbbox(ch)
        ImageDraw.Draw(tile).text((20 - bb[0] + int(w * 0.4), int(font.size * 0.3) - bb[1] + 10), ch, font=font, fill=255)
        tile = tile.rotate(rnd.uniform(-wobble, wobble), resample=Image.BICUBIC, expand=False)
        dy = int(rnd.uniform(-1, 1) * font.size * 0.08)
        m.paste(255, (x - 20 - int(w * 0.4), (size[1] - tile.size[1]) // 2 + dy), tile)
        x += w - overlap
    return m


def grow(mask, r):
    return mask.filter(ImageFilter.MaxFilter(r * 2 + 1)) if r > 0 else mask


def drips(mask, color, rnd, n, base):
    """Paint runs hanging from the lowest filled pixels."""
    d = ImageDraw.Draw(base)
    w, h = mask.size
    px = mask.load()
    for _ in range(n):
        x = rnd.randrange(int(w * 0.12), int(w * 0.88))
        y = None
        for yy in range(h - 1, 0, -1):
            if px[x, yy] > 128:
                y = yy
                break
        if y is None:
            continue
        ln = rnd.randrange(10, 42)
        wd = rnd.choice([3, 4, 5])
        d.rounded_rectangle([x - wd // 2, y - 4, x + wd // 2, min(h - 4, y + ln)], radius=wd // 2, fill=color)
        d.ellipse([x - wd, min(h - 4, y + ln) - wd, x + wd, min(h - 4, y + ln) + wd // 2], fill=color)


def throwup(word, pal, rnd):
    top, bot, inner, outer, shadow = pal
    img = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
    fsize = 150 if len(word) <= 4 else 118 if len(word) <= 5 else 100
    font = ImageFont.truetype(F_BLOCK, fsize)
    core = letters_mask(word, font, (CW, CH), 9, rnd)
    core = core.filter(ImageFilter.GaussianBlur(3)).point(lambda v: 255 if v > 110 else 0)   # rounder, bubblier
    o1 = grow(core, 6)
    o2 = grow(o1, 6)
    sh = Image.new("L", (CW, CH), 0)
    sh.paste(o2, (9, 9))
    img.paste(shadow + (255,), (0, 0), sh)
    img.paste(outer + (255,), (0, 0), o2)
    drips(o1, inner + (255,), rnd, 5, img)
    img.paste(inner + (255,), (0, 0), o1)
    img.paste(gradient((CW, CH), top, bot), (0, 0), core)
    # highlights: short white strokes on the upper left of the letters
    hl = Image.new("L", (CW, CH), 0)
    hd = ImageDraw.Draw(hl)
    for _ in range(26):
        x, y = rnd.randrange(30, CW - 30), rnd.randrange(30, CH // 2)
        hd.line([(x, y), (x + rnd.randrange(6, 16), y - rnd.randrange(2, 6))], fill=255, width=4)
    hl = Image.composite(hl, Image.new("L", (CW, CH), 0), grow(core, -1).point(lambda v: v))
    img.paste((255, 255, 255, 230), (0, 0), hl)
    # a few overspray dots round the piece
    dd = ImageDraw.Draw(img)
    for _ in range(60):
        x, y = rnd.randrange(8, CW - 8), rnd.randrange(8, CH - 8)
        if o2.getpixel((x, y)) == 0:
            r = rnd.choice([1, 1, 2])
            dd.ellipse([x - r, y - r, x + r, y + r], fill=outer + (rnd.randrange(60, 160),))
    return img


def tag(word, color, rnd):
    img = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
    font = ImageFont.truetype(F_HAND, 120)
    m = Image.new("L", (CW, CH), 0)
    d = ImageDraw.Draw(m)
    bb = font.getbbox(word)
    d.text(((CW - (bb[2] - bb[0])) // 2 - bb[0], (CH - (bb[3] - bb[1])) // 2 - bb[1] - 10), word, font=font, fill=255)
    m = m.transform((CW, CH), Image.AFFINE, (1, 0.32, -40, 0, 1, 0), resample=Image.BICUBIC)   # slant
    # underline swoosh
    d = ImageDraw.Draw(m)
    pts = [(70 + i * 9, 200 + int(10 * math.sin(i / 5.0))) for i in range(42)]
    d.line(pts, fill=255, width=7)
    halo = m.filter(ImageFilter.GaussianBlur(5))
    img.paste(color + (90,), (0, 0), halo)
    img.paste(color + (255,), (0, 0), m)
    drips(m, color + (255,), rnd, 6, img)
    return img


def stencil(text, rnd):
    img = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
    font = ImageFont.truetype(F_TALL, 110 if len(text) < 8 else 84)
    m = Image.new("L", (CW, CH), 0)
    d = ImageDraw.Draw(m)
    bb = font.getbbox(text)
    d.text(((CW - (bb[2] - bb[0])) // 2 - bb[0], (CH - (bb[3] - bb[1])) // 2 - bb[1]), text, font=font, fill=255)
    # stencil bridges: thin horizontal gaps through the letters
    for y in (CH // 2 - 6, CH // 2 + 22):
        d.rectangle([0, y, CW, y + 5], fill=0)
    spray = m.filter(ImageFilter.GaussianBlur(4))
    img.paste((15, 15, 18, 110), (0, 0), spray)
    img.paste((15, 15, 18, 245), (0, 0), m)
    return img


def main():
    rnd = random.Random(42)
    atlas = Image.new("RGBA", (CW * COLS, CH * ROWS), (0, 0, 0, 0))
    cells = []
    for i, w in enumerate(THROWUPS):
        cells.append(throwup(w, PALETTES[i % len(PALETTES)], rnd))
    tag_cols = [(255, 255, 255), (20, 20, 24), (255, 70, 90), (60, 200, 255), (255, 220, 60), (150, 255, 120)]
    for i, w in enumerate(TAGS):
        cells.append(tag(w, tag_cols[i], rnd))
    for s in STENCILS:
        cells.append(stencil(s, rnd))
    for i, c in enumerate(cells[: COLS * ROWS]):
        atlas.paste(c, ((i % COLS) * CW, (i // COLS) * CH))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    atlas.save(OUT)
    print("graffiti cells", len(cells), OUT)


if __name__ == "__main__":
    main()
