#!/usr/bin/env python3
# Textura própria das sebes de chá do BRUMA (procedural, sem fontes externas): python3 tools/tex_tea_leaves.py game/assets/tex/tea_leaves.jpg
# depois: python3 tools/tex_normals.py tea_leaves
import numpy as np, math, sys
from PIL import Image, ImageDraw, ImageFilter
N = 512; rng = np.random.default_rng(7)
img = Image.new("RGB", (N, N), (38, 62, 30))
for layer in range(3):
    big = Image.new("RGBA", (N * 3, N * 3), (0, 0, 0, 0)); d = ImageDraw.Draw(big)
    for _ in range(2600):
        x, y = rng.uniform(0, N, 2); a = rng.uniform(0, math.pi); L = rng.uniform(10, 22); W = L * rng.uniform(0.38, 0.5)
        v = rng.uniform(0.55, 1.15) * (0.75 + 0.15 * layer)
        col = (int(min(255, 64 * v)), int(min(255, 112 * v)), int(min(255, 46 * v)), 255)
        pts = [(math.cos(t) * L / 2, math.sin(t) * W / 2) for t in np.linspace(0, 2 * math.pi, 14)]
        for ox in (-N, 0, N):
            for oy in (-N, 0, N):
                q = [(N + x + ox + px * math.cos(a) - py * math.sin(a), N + y + oy + px * math.sin(a) + py * math.cos(a)) for px, py in pts]
                d.polygon(q, fill=col)
                # nervura clara
                d.line([(N + x + ox - math.cos(a) * L * 0.4, N + y + oy - math.sin(a) * L * 0.4), (N + x + ox + math.cos(a) * L * 0.4, N + y + oy + math.sin(a) * L * 0.4)], fill=(min(255, col[0] + 30), min(255, col[1] + 34), min(255, col[2] + 18), 255), width=1)
    tile = big.crop((N, N, 2 * N, 2 * N))
    shade = Image.new("RGBA", (N, N), (0, 0, 0, 70))
    img = Image.alpha_composite(Image.alpha_composite(img.convert("RGBA"), shade), tile).convert("RGB")
img = img.filter(ImageFilter.SMOOTH)
img.save(sys.argv[1], quality=90)
a = np.asarray(img).astype(float) / 255; print("lum", (0.2126 * a[..., 0] + 0.7152 * a[..., 1] + 0.0722 * a[..., 2]).mean())
