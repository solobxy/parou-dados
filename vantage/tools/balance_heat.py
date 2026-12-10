#!/usr/bin/env python3
"""TURF - mapa de calor das mortes depois de plantar, a partir de server/test/map_balance.mjs --json=...
Pontos vermelhos: defensores mortos a retomar (traço fino até quem os matou); azuis: atacantes mortos a segurar;
cruzes amarelas: onde a spike foi plantada. Serve para ver por onde as retomas morrem (portas em funil, ângulos).

Uso: python3 tools/balance_heat.py <resultado.json> <nome no json> <mapa.json> <saida.png> [site]
"""
import json, sys
from PIL import Image, ImageDraw

res, name, mp, dst = sys.argv[1:5]
only = sys.argv[5] if len(sys.argv) > 5 else None
r = json.load(open(res))[name]
m = json.load(open(mp))
X0, Z0, X1, Z1 = m["meta"]["bounds"]
S = 6
img = Image.new("RGB", (int((X1 - X0) * S), int((Z1 - Z0) * S)), (20, 22, 26))
dr = ImageDraw.Draw(img, "RGBA")
P = lambda x, z: ((x - X0) * S, (z - Z0) * S)
for b in sorted(m["boxes"], key=lambda b: b[4]):
    if b[0] < X0 or b[3] > X1 or b[2] < Z0 or b[5] > Z1: continue
    h = b[4]
    if h > 3.2: col = (34, 36, 42)            # paredes
    elif h > 0.05: col = (110 + int(40 * min(h, 2.5) / 2.5), 100, 80)   # cobertura (mais clara = mais alta)
    else: col = (70, 72, 76)                   # chão
    dr.rectangle([*P(b[0], b[2]), *P(b[3], b[5])], fill=col)
for k, q in m["meta"]["sites"].items():
    dr.rectangle([*P(q[0], q[1]), *P(q[2], q[3])], outline=(255, 220, 0))
    dr.text(P(q[0] + 0.5, q[1] + 0.5), k, fill=(255, 220, 0))
for k, ds in r["deaths"].items():
    if only and k != only: continue
    for d in ds:
        de, vx, vz, kx, kz = d
        if de:
            dr.line([P(vx, vz), P(kx, kz)], fill=(255, 140, 60, 50), width=1)
            x, y = P(vx, vz); dr.ellipse([x - 2, y - 2, x + 2, y + 2], fill=(255, 60, 60, 170))
        else:
            x, y = P(vx, vz); dr.ellipse([x - 2, y - 2, x + 2, y + 2], fill=(80, 160, 255, 170))
for k, sp in r.get("spikes", {}).items():
    if only and k != only: continue
    for x, z in sp:
        a, b = P(x, z); dr.line([a - 3, b - 3, a + 3, b + 3], fill=(255, 255, 0)); dr.line([a - 3, b + 3, a + 3, b - 3], fill=(255, 255, 0))
for n, x, z in m["meta"].get("callouts", []):
    dr.text(P(x, z), n, fill=(220, 220, 220))
img.save(dst)
print(dst)
