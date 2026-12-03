"""Four big wall murals for blank sides of buildings: game/assets/city_extra/murals.png (2 x 2 cells of 512 px).

0 harbour sunset with cranes and PORT CALDER, 1 bold geometric shapes, 2 waves and koi,
3 TURF in big block letters on stripes. Original artwork, drawn here.
Usage: python3 tools/murals_tex.py
"""
import math
import os
import random

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "game", "assets", "city_extra", "murals.png")
GF = "/usr/share/fonts/truetype/google-fonts/ofl"
S = 512
rnd = random.Random(3)


def sunset():
    im = Image.new("RGB", (S, S))
    d = ImageDraw.Draw(im)
    top, mid, bot = (40, 30, 90), (240, 90, 90), (255, 190, 90)
    for y in range(S):
        t = y / (S * 0.62)
        c = [int(a + (b - a) * min(t, 1) ** 1.2) for a, b in zip(top, mid)] if t < 0.6 else \
            [int(a + (b - a) * min((t - 0.6) / 0.4, 1)) for a, b in zip(mid, bot)]
        d.line([(0, y), (S, y)], fill=tuple(c))
    d.ellipse([S * 0.32, S * 0.36, S * 0.68, S * 0.72], fill=(255, 220, 120))
    for i in range(7):                                   # sun stripes
        y = int(S * 0.56 + i * 9)
        d.rectangle([0, y, S, y + 3 + i], fill=(250, 120, 95))
    d.rectangle([0, int(S * 0.66), S, S], fill=(30, 40, 90))
    for i in range(14):                                  # sea glints
        y = int(S * 0.68 + i * 11)
        w = int(S * 0.3 * (1 - i / 16))
        d.line([(S // 2 - w // 2, y), (S // 2 + w // 2, y)], fill=(255, 170, 110), width=3)
    sil = (20, 18, 40)
    for x0, h in ((40, 170), (360, 200)):                # harbour cranes
        d.rectangle([x0, S * 0.66 - h, x0 + 14, S * 0.66], fill=sil)
        d.rectangle([x0 - 50, S * 0.66 - h, x0 + 120, S * 0.66 - h + 12], fill=sil)
        d.line([(x0 + 7, S * 0.66 - h - 40), (x0 + 120, S * 0.66 - h)], fill=sil, width=4)
        d.line([(x0 + 7, S * 0.66 - h - 40), (x0 - 50, S * 0.66 - h)], fill=sil, width=4)
        d.rectangle([x0 + 90, S * 0.66 - h + 12, x0 + 93, S * 0.66 - h + 80], fill=sil)
    f = ImageFont.truetype(GF + "/anton/Anton-Regular.ttf", 74)
    t = "PORT CALDER"
    bb = f.getbbox(t)
    x = (S - (bb[2] - bb[0])) // 2
    d.text((x + 4, 30 + 4), t, font=f, fill=(20, 18, 40))
    d.text((x, 30), t, font=f, fill=(255, 240, 200))
    return im


def shapes():
    im = Image.new("RGB", (S, S), (245, 235, 215))
    d = ImageDraw.Draw(im)
    cols = [(240, 80, 70), (40, 120, 200), (255, 200, 40), (30, 30, 35), (60, 180, 140), (240, 140, 180)]
    for _ in range(26):
        c = rnd.choice(cols)
        x, y, r = rnd.randint(0, S), rnd.randint(0, S), rnd.randint(30, 110)
        k = rnd.random()
        if k < 0.35:
            d.ellipse([x - r, y - r, x + r, y + r], fill=c)
        elif k < 0.65:
            d.polygon([(x, y - r), (x + r, y + r), (x - r, y + r)], fill=c)
        elif k < 0.85:
            d.rectangle([x - r, y - r // 3, x + r, y + r // 3], fill=c)
        else:
            for i in range(5):
                d.arc([x - r + i * 8, y - r + i * 8, x + r - i * 8, y + r - i * 8], 180, 360, fill=c, width=6)
    for i in range(0, S, 32):                             # zig-zag band
        d.line([(i, 470), (i + 16, 450), (i + 32, 470)], fill=(30, 30, 35), width=6)
    return im


def waves():
    im = Image.new("RGB", (S, S), (20, 60, 110))
    d = ImageDraw.Draw(im)
    for row in range(10):
        y0 = row * 56 - 20
        col = [(30, 90, 150), (60, 140, 190), (240, 240, 230)][row % 3]
        for x in range(-60, S + 60, 60):
            d.arc([x, y0, x + 120, y0 + 120], 180, 360, fill=col, width=10)
    for (cx, cy, ang, c) in ((170, 200, 20, (250, 120, 40)), (340, 330, 200, (245, 245, 240)), (300, 130, 150, (240, 70, 60))):
        fish = Image.new("RGBA", (200, 90), (0, 0, 0, 0))
        fd = ImageDraw.Draw(fish)
        fd.ellipse([20, 15, 150, 75], fill=c + (255,))
        fd.polygon([(140, 45), (195, 10), (185, 45), (195, 80)], fill=c + (255,))
        fd.ellipse([40, 32, 52, 44], fill=(20, 20, 20, 255))
        for k in range(4):
            fd.ellipse([70 + k * 16, 25 + (k % 2) * 14, 86 + k * 16, 41 + (k % 2) * 14], fill=(250, 250, 250, 200) if c[1] < 200 else (240, 90, 40, 220))
        fish = fish.rotate(ang, expand=True, resample=Image.BICUBIC)
        im.paste(fish, (cx - fish.size[0] // 2, cy - fish.size[1] // 2), fish)
    return im


def turf():
    im = Image.new("RGB", (S, S))
    d = ImageDraw.Draw(im)
    cols = [(255, 90, 60), (255, 170, 40), (250, 220, 70), (60, 200, 150), (50, 140, 230), (150, 80, 220)]
    for i in range(12):
        d.rectangle([0, i * S // 12, S, (i + 1) * S // 12], fill=cols[i % len(cols)])
    f = ImageFont.truetype(GF + "/archivoblack/ArchivoBlack-Regular.ttf", 150)
    t = "TURF"
    bb = f.getbbox(t)
    x, y = (S - (bb[2] - bb[0])) // 2 - bb[0], (S - (bb[3] - bb[1])) // 2 - bb[1]
    for k in range(14, 0, -1):                           # 3D extrusion
        d.text((x + k, y + k), t, font=f, fill=(25, 20, 30))
    d.text((x, y), t, font=f, fill=(255, 255, 250), stroke_width=6, stroke_fill=(25, 20, 30))
    return im


def main():
    atlas = Image.new("RGB", (S * 2, S * 2))
    for i, fn in enumerate((sunset, shapes, waves, turf)):
        img = fn().filter(ImageFilter.GaussianBlur(0.6))
        atlas.paste(img, ((i % 2) * S, (i // 2) * S))
    atlas.save(OUT)
    print("murals 4")


if __name__ == "__main__":
    main()
