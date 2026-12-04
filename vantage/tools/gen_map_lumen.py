#!/usr/bin/env python3
"""VANTAGE - mapa LUMEN: mesma planta e lógica do mapa mais jogado do Valorant (três caminhos, pátio no meio,
dois sites), com nomes e aspeto próprios. A planta é decalcada do minimapa público (valorant-api.com) para uma
grelha de 0,5 m; tudo o que não é chão vira parede; os objetos fechados dentro do chão viram caixas de cobertura.

Uso: python3 tools/gen_map_lumen.py <minimapa.png> <maps.json>
Escreve game/data/map_lumen.json e tools/out/lumen.png (vista de cima para rever).
"""
import json, os, sys
from collections import deque
from PIL import Image, ImageDraw

png, meta_json = sys.argv[1], sys.argv[2]
here = os.path.dirname(os.path.abspath(__file__))
im = Image.open(png).convert("RGBA")
W, H = im.size
px = im.load()
m = [x for x in json.load(open(meta_json))["data"] if x["displayName"] == "Ascent"][0]
S = abs(m["xMultiplier"]) * W * 100.0   # pixels por metro
MPP = 1.0 / S                           # metros por pixel

def to_px(c):
    x, y = c["location"]["x"], c["location"]["y"]
    u = y * m["xMultiplier"] + m["xScalarToAdd"]; v = x * m["yMultiplier"] + m["yScalarToAdd"]
    return u * W, v * H

# --- classificar pixels ---
INSIDE, OUTLINE, SITE = 1, 2, 4
cls = [[0] * W for _ in range(H)]
for y in range(H):
    for x in range(W):
        r, g, b, a = px[x, y]
        if a < 100: continue
        c = INSIDE
        if min(r, g, b) > 215: c |= OUTLINE
        elif r - b > 22 and g - b > 18: c |= SITE
        cls[y][x] = c

# --- objetos: caixas desenhadas com enchimento mais claro que o chão (e retangulares) ---
OBJ = [[False] * W for _ in range(H)]
for y in range(H):
    for x in range(W):
        r, g, b_, a_ = px[x, y]
        if a_ > 100 and 127 <= min(r, g, b_) <= 200 and max(r, g, b_) - min(r, g, b_) < 30: OBJ[y][x] = True
seen = [[False] * W for _ in range(H)]
bbox = {}
cid = 0
for y in range(H):
    for x in range(W):
        if OBJ[y][x] and not seen[y][x]:
            q = deque([(x, y)]); seen[y][x] = True; n = 0; bb = [x, y, x, y]
            while q:
                a2, b2 = q.popleft(); n += 1
                bb = [min(bb[0], a2), min(bb[1], b2), max(bb[2], a2), max(bb[3], b2)]
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = a2 + dx, b2 + dy
                    if 0 <= nx < W and 0 <= ny < H and OBJ[ny][nx] and not seen[ny][nx]:
                        seen[ny][nx] = True; q.append((nx, ny))
            bw, bh = (bb[2] - bb[0] + 1) * MPP, (bb[3] - bb[1] + 1) * MPP
            fill = n / ((bb[2] - bb[0] + 1) * (bb[3] - bb[1] + 1))
            if 0.6 <= bw <= 6.5 and 0.6 <= bh <= 6.5 and fill > 0.7:
                bbox[cid] = bb; cid += 1
# --- grelha de 0,5 m ---
CELL = 0.5
cpx = CELL * S
GW, GH = int(W / cpx) + 1, int(H / cpx) + 1
walk = [[0] * GW for _ in range(GH)]
site = [[0] * GW for _ in range(GH)]
for gy in range(GH):
    for gx in range(GW):
        tot = ins = st = 0
        y0, y1 = int(gy * cpx), min(H, int((gy + 1) * cpx))
        x0, x1 = int(gx * cpx), min(W, int((gx + 1) * cpx))
        for y in range(y0, y1):
            for x in range(x0, x1):
                tot += 1
                if cls[y][x] & INSIDE: ins += 1
                if cls[y][x] & SITE: st += 1
        if tot and ins / tot >= 0.5: walk[gy][gx] = 1
        if tot and st / tot >= 0.4: site[gy][gx] = 1

# limites do mapa (em células) e centro
ys = [gy for gy in range(GH) if any(walk[gy])]; xs = [gx for gx in range(GW) if any(walk[gy][gx] for gy in range(GH))]
gx0, gx1, gy0, gy1 = min(xs) - 2, max(xs) + 3, min(ys) - 2, max(ys) + 3
cxm = (gx0 + gx1) / 2 * CELL; czm = (gy0 + gy1) / 2 * CELL
def wx(gx): return round(gx * CELL - cxm, 3)
def wz(gy): return round(gy * CELL - czm, 3)
def px2w(u, v): return (u * MPP - cxm, v * MPP - czm)

M_FLOOR, M_WALL, M_TRIM, M_CRATE, M_METAL, M_SITE_A, M_SITE_B, M_ATK, M_DEF, M_PLAT, M_MID = range(11)
boxes = []
def box(x0, y0, z0, x1, y1, z1, mt): boxes.append([round(x0, 3), round(y0, 3), round(z0, 3), round(x1, 3), round(y1, 3), round(z1, 3), mt])

def greedy(pred, x0, x1, y0, y1):
    used = set(); out = []
    for gy in range(y0, y1):
        for gx in range(x0, x1):
            if (gx, gy) in used or not pred(gx, gy): continue
            w = 1
            while gx + w < x1 and (gx + w, gy) not in used and pred(gx + w, gy): w += 1
            h = 1
            while gy + h < y1 and all((gx + k, gy + h) not in used and pred(gx + k, gy + h) for k in range(w)): h += 1
            for dy in range(h):
                for dx in range(w): used.add((gx + dx, gy + dy))
            out.append((gx, gy, gx + w, gy + h))
    return out

def W_(gx, gy): return 0 <= gx < GW and 0 <= gy < GH and walk[gy][gx] == 1

# callouts com nomes próprios
RENAME = {("A", "Tree"): "Olive", ("A", "Lobby"): "A Lobby", ("A", "Main"): "A Main", ("A", "Window"): "Arch", ("A", "Site"): "A Site",
          ("Attacker Side", "Spawn"): "Attacker Spawn", ("B", "Lobby"): "B Lobby", ("B", "Main"): "B Main", ("B", "Boat House"): "Dock",
          ("Mid", "Bottom"): "Mid Bottom", ("B", "Site"): "B Site", ("Mid", "Catwalk"): "Bridge", ("Mid", "Cubby"): "Nook",
          ("Defender Side", "Spawn"): "Defender Spawn", ("A", "Garden"): "Terrace", ("Mid", "Market"): "Bazaar", ("Mid", "Courtyard"): "Plaza",
          ("Mid", "Link"): "Mid Link", ("Mid", "Pizza"): "Bakery", ("A", "Rafters"): "Balcony", ("Mid", "Top"): "Mid Top", ("A", "Wine"): "Cellar"}
calls = []
for c in m["callouts"]:
    u, v = to_px(c)
    x, z = px2w(u, v)
    calls.append([RENAME.get((c["superRegionName"], c["regionName"]), c["regionName"]), round(x, 2), round(z, 2)])
cpos = {n: (x, z) for n, x, z in calls}

# sites: caixas envolventes das zonas amarelas, separadas pelo callout mais perto
site_cells = {"A": [], "B": []}
for gy in range(GH):
    for gx in range(GW):
        if site[gy][gx] and walk[gy][gx]:
            x, z = wx(gx) + 0.25, wz(gy) + 0.25
            da = (x - cpos["A Site"][0]) ** 2 + (z - cpos["A Site"][1]) ** 2
            db = (x - cpos["B Site"][0]) ** 2 + (z - cpos["B Site"][1]) ** 2
            site_cells["A" if da < db else "B"].append((gx, gy))
sites = {}
for k, cells in site_cells.items():
    gxs = [c[0] for c in cells]; gys = [c[1] for c in cells]
    sites[k] = [wx(min(gxs)), wz(min(gys)), wx(max(gxs) + 1), wz(max(gys) + 1)]

def in_rect(x, z, r): return r[0] <= x <= r[2] and r[1] <= z <= r[3]
ds, as_ = cpos["Defender Spawn"], cpos["Attacker Spawn"]
buy = {"def": [round(ds[0] - 7, 2), round(ds[1] - 9, 2), round(ds[0] + 9, 2), round(ds[1] + 9, 2)],
       "atk": [round(as_[0] - 9, 2), round(as_[1] - 7, 2), round(as_[0] + 9, 2), round(as_[1] + 7, 2)]}

def floor_mat(gx, gy):
    x, z = wx(gx) + 0.25, wz(gy) + 0.25
    if site[gy][gx]:
        return M_SITE_A if in_rect(x, z, sites["A"]) else M_SITE_B
    if in_rect(x, z, buy["atk"]): return M_ATK
    if in_rect(x, z, buy["def"]): return M_DEF
    if abs(x - cpos["Plaza"][0]) < 12 and abs(z - cpos["Plaza"][1]) < 10: return M_MID
    return M_FLOOR

# zonas não caminháveis pequenas e rodeadas de chão são objetos (caixas), não paredes
objcell = {}
seen = set()
for gy in range(gy0, gy1):
    for gx in range(gx0, gx1):
        if W_(gx, gy) or (gx, gy) in seen: continue
        q = deque([(gx, gy)]); seen.add((gx, gy)); cells = []; border = False
        while q:
            a, b = q.popleft(); cells.append((a, b))
            if a <= gx0 or b <= gy0 or a >= gx1 - 1 or b >= gy1 - 1: border = True
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                n = (a + dx, b + dy)
                if gx0 <= n[0] < gx1 and gy0 <= n[1] < gy1 and n not in seen and not W_(*n):
                    seen.add(n); q.append(n)
        if not border and len(cells) * CELL * CELL <= 24.0:
            area = len(cells) * CELL * CELL
            h = 1.0 if area < 2.5 else (1.6 if area < 6 else 2.4)
            for c in cells: objcell[c] = h
# dentro dos sites, as caixas aparecem como manchas sem amarelo: também são objetos
for k, r in sites.items():
    for gy in range(gy0, gy1):
        for gx in range(gx0, gx1):
            x, z = wx(gx) + 0.25, wz(gy) + 0.25
            if not (r[0] + 0.5 <= x <= r[2] - 0.5 and r[1] + 0.5 <= z <= r[3] - 0.5): continue
            if not W_(gx, gy) or site[gy][gx] or (gx, gy) in objcell: continue
            q = deque([(gx, gy)]); comp_ = [(gx, gy)]; vis = {(gx, gy)}
            while q:
                a, b = q.popleft()
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    n = (a + dx, b + dy)
                    if n not in vis and W_(*n) and not site[n[1]][n[0]]:
                        vis.add(n); q.append(n); comp_.append(n)
            area = len(comp_) * CELL * CELL
            if area <= 14.0:
                h = 1.0 if area < 2.5 else (1.6 if area < 6 else 2.4)
                for c in comp_: objcell[c] = h
for h, mt in ((1.0, M_CRATE), (1.6, M_CRATE), (2.4, M_METAL)):
    for (a, b, c, d) in greedy(lambda gx, gy, h=h: objcell.get((gx, gy)) == h, gx0, gx1, gy0, gy1):
        box(wx(a), 0, wz(b), wx(c), h, wz(d), mt)
        if not W_(a, b): box(wx(a), -1, wz(b), wx(c), 0, wz(d), M_FLOOR)
# paredes (fora do chão) e chão por material
for (a, b, c, d) in greedy(lambda gx, gy: not W_(gx, gy) and (gx, gy) not in objcell, gx0, gx1, gy0, gy1):
    edge = a == gx0 or b == gy0 or c == gx1 or d == gy1
    box(wx(a), 0, wz(b), wx(c), 9.0 if edge else 6.5, wz(d), M_WALL)
for mt in (M_FLOOR, M_SITE_A, M_SITE_B, M_ATK, M_DEF, M_MID):
    for (a, b, c, d) in greedy(lambda gx, gy, mt=mt: W_(gx, gy) and floor_mat(gx, gy) == mt, gx0, gx1, gy0, gy1):
        box(wx(a), -1, wz(b), wx(c), 0, wz(d), mt)
# objetos do minimapa -> caixas (altura pela área)
nobj = 0
for cid, (x0, y0, x1, y1) in bbox.items():
    a = (x1 - x0 + 1) * MPP; b = (y1 - y0 + 1) * MPP
    if a < 0.5 or b < 0.5: continue
    area = a * b
    h = 1.0 if area < 2.2 else (1.6 if area < 5 else 2.2)
    X0, Z0 = px2w(x0, y0); X1, Z1 = px2w(x1 + 1, y1 + 1)
    box(X0 + 0.05, 0, Z0 + 0.05, X1 - 0.05, h, Z1 - 0.05, M_CRATE if h < 2 else M_METAL)
    nobj += 1

# spawns: 5 por lado (5 contra 5), à volta do callout e um no meio; a olhar para o centro do mapa
import math
def spawn_pts(c, toward):
    yaw = math.atan2(-(toward[0] - c[0]), -(toward[1] - c[1]))
    out = []
    for i, (ox, oz) in enumerate([(-1.5, -2.5), (1.5, -2.5), (-1.5, 2.5), (1.5, 2.5), (0.0, 0.0)]):
        x, z = c[0] + ox, c[1] + oz
        gx, gy = int((x + cxm) / CELL), int((z + czm) / CELL)
        if not W_(gx, gy): x, z = c
        out.append([round(x, 2), 0, round(z, 2), round(yaw, 4)])
    return out
mid = cpos["Plaza"]
meta = {"name": "LUMEN", "bounds": [wx(gx0), wz(gy0), wx(gx1), wz(gy1)],
        "spawns": {"atk": spawn_pts(as_, mid), "def": spawn_pts(ds, mid)},
        "buy": buy, "sites": sites, "callouts": calls,
        # orbes de ult (como no Valorant): dois pontos neutros entre o meio e os acessos aos sítios
        "orbs": [[-6, 0, -20], [2, 0, 20]]}
out = {"version": 2, "meta": meta, "boxes": boxes}
sys.path.insert(0, here)
import lumen_extras
lumen_extras.apply(out)         # portas mecânicas (A no Olive, B no Bazaar) e A Heaven
dst = os.path.join(here, "..", "game", "data", "map_lumen.json")
json.dump(out, open(dst, "w"), separators=(",", ":"))
print(f"{len(boxes)} caixas ({nobj} objetos), {(gx1-gx0)*CELL:.0f} x {(gy1-gy0)*CELL:.0f} m -> {os.path.relpath(dst)}")
print("sites", sites, "\nbuy", buy)

# vista de cima
SC = 6
img = Image.new("RGB", ((gx1 - gx0) * 3, (gy1 - gy0) * 3), (24, 26, 30))
dr = ImageDraw.Draw(img)
cols = {M_FLOOR: (92, 96, 104), M_SITE_A: (130, 100, 96), M_SITE_B: (96, 108, 136), M_ATK: (130, 84, 84), M_DEF: (84, 112, 130),
        M_MID: (104, 104, 96), M_CRATE: (185, 140, 85), M_METAL: (120, 140, 160), M_WALL: (40, 42, 48)}
k = 3 / CELL
for b in sorted(boxes, key=lambda b: b[4]):
    if b[6] == M_WALL: continue
    dr.rectangle([(b[0] - wx(gx0)) * k, (b[2] - wz(gy0)) * k, (b[3] - wx(gx0)) * k - 1, (b[5] - wz(gy0)) * k - 1], fill=cols.get(b[6], (255, 0, 255)))
for n, x, z in calls: dr.text(((x - wx(gx0)) * k, (z - wz(gy0)) * k), n, fill=(255, 255, 0))
for t, pts in meta["spawns"].items():
    for p in pts: dr.ellipse([(p[0] - wx(gx0)) * k - 3, (p[2] - wz(gy0)) * k - 3, (p[0] - wx(gx0)) * k + 3, (p[2] - wz(gy0)) * k + 3], fill=(255, 80, 80) if t == "atk" else (80, 200, 255))
os.makedirs(os.path.join(here, "out"), exist_ok=True)
img.save(os.path.join(here, "out", "lumen.png"))
