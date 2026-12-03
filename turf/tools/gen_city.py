#!/usr/bin/env python3
"""TURF city generator: the single source of truth for the map.

Writes
  game/data/city.json        runtime data for the client (buildings, interiors, doors, units, POIs, roads, NPC paths)
  game/data/city_pieces.json kit pieces to bake into static meshes (tools/bake_city.gd); not shipped
  server/city.json           what the server needs (units with prices and door positions, POIs)

Coordinates: metres, Godot axes (x east, y up, z south). Building local frame: front faces +z.
Kit modules (Quaternius Downtown City MegaKit): walls 2 m wide (some 4 m), 3 m per floor, exterior face +z.
"""
import json, math, os, random

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEED = 20261202
rng = random.Random(SEED)

# --- grid -------------------------------------------------------------------------------------------
NBX, NBZ = 7, 6          # blocks
ROAD = 12.0              # asphalt width
SW = 3.0                 # sidewalk width
STREET = ROAD + 2 * SW   # corridor between lots
BX, BZ = 56.0, 44.0      # lot area of a block (inside the sidewalks)
PX, PZ = BX + STREET, BZ + STREET
W_TOTAL = NBX * PX + STREET
D_TOTAL = NBZ * PZ + STREET
OX, OZ = -W_TOTAL / 2, -D_TOTAL / 2   # world origin at city centre
FLOOR_H = 3.0

def block_rect(c, r):
    x0 = OX + STREET + c * PX
    z0 = OZ + STREET + r * PZ
    return x0, z0, x0 + BX, z0 + BZ

# District map (col,row) -> kind
def district(c, r):
    if c == NBX - 1: return "industrial"
    if 2 <= c <= 4 and 2 <= r <= 3: return "downtown"
    if r == 0 or r == NBZ - 1 or c == 0: return "residential"
    return "midtown"

# --- piece emission ---------------------------------------------------------------------------------
pieces = []          # [name, x, y, z, rotY_deg]

def rot_xz(x, z, deg):
    a = math.radians(deg)
    return x * math.cos(a) + z * math.sin(a), -x * math.sin(a) + z * math.cos(a)

class B:
    """A building with a transform. Local front = +z."""
    def __init__(self, bid, kind, cx, cz, w, d, rot, floors, style, name=""):
        self.id, self.kind, self.cx, self.cz, self.w, self.d, self.rot = bid, kind, cx, cz, w, d, rot
        self.floors, self.style, self.name = floors, style, name
        self.levels = []      # interior levels
        self.doors = []       # exterior doors (local)
        self.units = []
        self.colliders = []   # local boxes [cx,cy,cz,sx,sy,sz]
        self.extra = {}

    def world(self, x, z):
        wx, wz = rot_xz(x, z, self.rot)
        return round(self.cx + wx, 3), round(self.cz + wz, 3)

    def put(self, name, x, y, z, r=0):
        wx, wz = self.world(x, z)
        pieces.append([name, wx, round(y, 3), wz, (self.rot + r) % 360])

    def box(self, cx, cy, cz, sx, sy, sz):
        self.colliders.append([round(v, 3) for v in (cx, cy, cz, sx, sy, sz)])

# Wall module sets per style: (plain, window, window4 (4 m) or None, ground plain, ground shop window, door frame, cornice)
STYLES = {
    "brick_red":  dict(plain="Brick_Plain_3", win=["Brick_Window_Trim", "Brick_Window_Trim_Single"], win4=["Brick_Inset_Window", "Brick_Window_CurvedDouble"],
                       gplain="Brick_BottomTrim", gshop="Metal_FirstFloor_Window", door="DoorFrame_Wooden", cornice="Cornice_Brick_Center", col="Brick_CornerColumn"),
    "brick_pale": dict(plain="Brick_TopTrim", win=["Brick_Window_Square_Single", "Brick_Window_Trim_Single"], win4=["Brick_RedWhite_DoubleWindow", "Brick_Inset_Window_Curved", "Brick_Inset_Window_Curved_Small"],
                       gplain="Brick_HalfTrim", gshop="Trim_FirstFloor_Window_001", door="DoorFrame_Trim", cornice="Cornice_Trim_Center", col="Brick_CornerColumn"),
    "trim":       dict(plain="Trim_Plain_3", win=["Trim_Window"], win4=None,
                       gplain="Trim_FirstFloor_Wall", gshop="Trim_FirstFloor_Window_001", door="DoorFrame_Trim", cornice="Cornice_Trim_Center", col=None),
    "metal":      dict(plain="Metal_Plain_3", win=["Metal_Window_Half", "Metal_FullWindow"], win4=["Metal_Window"],
                       gplain="Metal_FirstFloor_Wall", gshop="Metal_FirstFloor_Window", door="DoorFrame_Metal_Single", cornice="Cornice_Metal_Center", col=None),
}

DOOR_W = 1.1   # clear opening of the kit door frames
DOOR_H = 2.3

def facade(b, ground_mode, door_slots, shop_ratio=0.0, windows=True):
    """Exterior shell. door_slots: list of (edge, module_index) that get a door frame on the ground floor.
    edge: 'f','b','l','r'. Returns nothing; records pieces and exterior colliders."""
    st = STYLES[b.style]
    w, d, F = b.w, b.d, b.floors
    H = F * FLOOR_H
    edges = {
        "f": dict(n=int(w // 2), pos=lambda i: (-w / 2 + 1 + 2 * i, d / 2), r=0),
        "b": dict(n=int(w // 2), pos=lambda i: (w / 2 - 1 - 2 * i, -d / 2), r=180),
        "r": dict(n=int(d // 2), pos=lambda i: (w / 2, d / 2 - 1 - 2 * i), r=90),
        "l": dict(n=int(d // 2), pos=lambda i: (-w / 2, -d / 2 + 1 + 2 * i), r=270),
    }
    pattern_seed = rng.random()
    for ek, e in edges.items():
        n = e["n"]
        doors_here = {i for (k, i) in door_slots if k == ek}
        for f in range(F):
            y = f * FLOOR_H
            i = 0
            while i < n:
                x, z = e["pos"](i)
                corner = (i == 0 or i == n - 1)
                if f == 0:
                    if i in doors_here:
                        b.put(st["door"], x, y, z, e["r"])
                    elif ground_mode == "shop" and ek == "f" and not corner and rng.random() < shop_ratio:
                        b.put(st["gshop"], x, y, z, e["r"])
                    elif ground_mode == "ware":
                        b.put("Metal_Plain_3", x, y, z, e["r"])
                    else:
                        b.put(st["gplain"], x, y, z, e["r"])
                    i += 1
                    continue
                use4 = windows and st["win4"] and not corner and i + 1 < n - 1 and ((i + int(pattern_seed * 7)) % 3 == 0)
                if use4:
                    # 4 m piece centred between module i and i+1
                    x2, z2 = e["pos"](i + 1)
                    b.put(st["win4"][int(pattern_seed * 10) % len(st["win4"])], (x + x2) / 2, y, (z + z2) / 2, e["r"])
                    i += 2
                    continue
                if windows and not corner and (ek in "fb" or i % 2 == 1):
                    b.put(st["win"][(f + int(pattern_seed * 5)) % len(st["win"])], x, y, z, e["r"])
                else:
                    b.put(st["plain"], x, y, z, e["r"])
                i += 1
        # cornice
        for i in range(n):
            x, z = e["pos"](i)
            b.put(st["cornice"], x, H, z, e["r"])
        # exterior collider for this edge (with door gaps on the ground floor)
        horiz = ek in "fb"
        length = w if horiz else d
        sign = 1 if ek in "fr" else -1
        gaps = sorted(e["pos"](i)[0 if horiz else 1] for i in doors_here)
        segs, start = [], -length / 2
        for gc in gaps:
            segs.append((start, gc - DOOR_W / 2))
            start = gc + DOOR_W / 2
        segs.append((start, length / 2))
        for a0, a1 in segs:
            if a1 - a0 < 0.05: continue
            m = (a0 + a1) / 2
            if horiz: b.box(m, H / 2, sign * (d / 2 - 0.1), a1 - a0, H, 0.3)
            else:     b.box(sign * (w / 2 - 0.1), H / 2, m, 0.3, H, a1 - a0)
        for gc in gaps:  # above the door
            hh = H - DOOR_H
            if horiz: b.box(gc, DOOR_H + hh / 2, sign * (d / 2 - 0.1), DOOR_W, hh, 0.3)
            else:     b.box(sign * (w / 2 - 0.1), DOOR_H + hh / 2, gc, 0.3, hh, DOOR_W)
    # corner columns
    if st["col"]:
        for (cx, cz, r) in ((w / 2, d / 2, 0), (-w / 2, d / 2, 270), (w / 2, -d / 2, 90), (-w / 2, -d / 2, 180)):
            for f in range(F):
                part = "_Bottom" if f == 0 else ("_Top" if f == F - 1 else "_Center")
                b.put(st["col"] + part, cx, f * FLOOR_H, cz, r)
            b.put(st["col"] + "_CapShort", cx, (F - 1) * FLOOR_H, cz, r)
    # flat roof
    for ix in range(int(w // 4) + (1 if w % 4 else 0)):
        for iz in range(int(d // 4) + (1 if d % 4 else 0)):
            b.put("Roof_4x4", -w / 2 + 2 + 4 * ix, H + 0.2, -d / 2 + 2 + 4 * iz, 0)
    b.box(0, H + 0.1, 0, w, 0.2, d)   # roof slab
    # rooftop clutter
    for k in range(max(1, int(w * d / 120))):
        b.put("Prop_ACUnit", rng.uniform(-w / 2 + 2, w / 2 - 2), H, rng.uniform(-d / 2 + 2, d / 2 - 2), rng.choice([0, 90, 180, 270]))

# --- interiors --------------------------------------------------------------------------------------
def wall(level, x1, z1, x2, z2, doors=(), h=FLOOR_H, mat="plaster", t=0.12):
    """Interior wall segment (axis aligned) with door gaps given as positions along the wall."""
    level["walls"].append(dict(a=[round(x1, 3), round(z1, 3)], b=[round(x2, 3), round(z2, 3)], h=h, t=t, mat=mat,
                               doors=[round(v, 3) for v in doors]))

def new_level(b, y, name):
    lv = dict(y=round(y, 3), name=name, walls=[], floors=[], props=[], doors=[], spots=[])
    b.levels.append(lv)
    return lv

def floor_rect(lv, x1, z1, x2, z2, mat):
    lv["floors"].append(dict(r=[round(x1, 3), round(z1, 3), round(x2, 3), round(z2, 3)], mat=mat))

def prop(lv, m, x, z, r=0, y=0.0, unit=None):
    p = dict(m=m, p=[round(x, 3), round(y, 3), round(z, 3)], r=r)
    if unit: p["u"] = unit
    lv["props"].append(p)

def door(lv, did, x, z, r, kind="wood", unit=None):
    dd = dict(id=did, p=[round(x, 3), round(z, 3)], r=r, kind=kind)
    if unit: dd["u"] = unit
    lv["doors"].append(dd)
    return dd

unit_list = []
def add_unit(b, lv, utype, x1, z1, x2, z2, door_xz, door_r, label):
    uid = "u%03d" % (len(unit_list) + 1)
    area = abs(x2 - x1) * abs(z2 - z1)
    if utype == "townhouse": area *= 2
    base = {"studio": 25, "apartment": 35, "loft": 60, "penthouse": 180, "townhouse": 90, "warehouse": 220}[utype]
    price = int(round((base + area * {"studio": 0.25, "apartment": 0.3, "loft": 0.35, "penthouse": 0.5, "townhouse": 0.3, "warehouse": 0.2}[utype]) / 5.0) * 5)
    did = "d_" + uid
    door(lv, did, door_xz[0], door_xz[1], door_r, kind="unit", unit=uid)
    wx, wz = b.world(door_xz[0], door_xz[1])
    u = dict(id=uid, b=b.id, type=utype, level=len(b.levels) - 1, rect=[round(v, 2) for v in (x1, z1, x2, z2)], area=round(area),
             price=price, door=did, label=label, wpos=[wx, round(lv["y"], 2), wz])
    b.units.append(u)
    unit_list.append(u)
    return u

# --- unit interiors -----------------------------------------------------------------------------------
# A separate RNG so furnishing never shifts the city layout (unit ids and prices stay stable).
frng = random.Random(SEED + 77)

# Interior styles, one per building: floor, wall paint and the kind of furniture people keep.
ISTYLES = {
    "modern":  dict(floor="wood_light", wall="plaster_grey", rug=True,  seats=["sofa", "armchair"], corner="plant_small", nook="desk"),
    "classic": dict(floor="wood_dark",  wall="plaster_warm", rug=True,  seats=["sofa", "armchair", "armchair"], corner="plant", nook="library"),
    "simple":  dict(floor="wood",       wall="plaster",      rug=False, seats=["sofa"], corner="plant", nook="dining"),
    "student": dict(floor="wood",       wall="plaster_warm", rug=False, seats=["armchair"], corner="plant_small", nook="desk"),
}

class Room:
    """Local frame of one unit: u across (0..W), v from the entrance wall (0) to the windows (D).
    Mirrored so the entrance is always on the right half; props and walls are emitted in building space."""
    def __init__(self, lv, uid, x1, z1, x2, z2, front_z, door_xz):
        self.lv, self.uid = lv, uid
        self.xa, self.xb = min(x1, x2), max(x1, x2)
        self.za, self.zb = min(z1, z2), max(z1, z2)
        self.W, self.D = self.xb - self.xa, self.zb - self.za
        self.fz = 1 if front_z > (self.za + self.zb) / 2 else -1
        self.mir = False
        du, dv = self.local(*door_xz)
        self.mir = du < self.W / 2
        self.du, self.dv = self.local(*door_xz)
        self.side_door = self.dv > 0.4      # door in a side wall (ground floor studios, penthouse halves)

    def local(self, x, z):
        u = (self.xb - x) if self.mir else (x - self.xa)
        v = (z - self.za) if self.fz > 0 else (self.zb - z)
        return u, v

    def world(self, u, v):
        x = (self.xb - u) if self.mir else (self.xa + u)
        z = (self.za + v) if self.fz > 0 else (self.zb - v)
        return x, z

    def rot(self, facing):
        """F faces the windows, D the entrance wall, R towards +u, L towards -u."""
        s = -1 if self.mir else 1
        dx, dz = {"F": (0, self.fz), "D": (0, -self.fz), "R": (s, 0), "L": (-s, 0)}[facing]
        return int(round(math.degrees(math.atan2(dx, dz)))) % 360

    FRONT = {"closet": -90}    # models whose front is not +z (closet doors face +x)

    def put(self, m, u, v, facing="F", y=0.0):
        x, z = self.world(u, v)
        prop(self.lv, m, x, z, (self.rot(facing) + self.FRONT.get(m, 0)) % 360, y=y, unit=self.uid)

    def wall(self, u1, v1, u2, v2, doors_along=()):
        x1, z1 = self.world(u1, v1)
        x2, z2 = self.world(u2, v2)
        horiz = abs(v1 - v2) < 1e-6
        gaps = []
        for g in doors_along:   # gap centre given along the wall in local coords
            gx, gz = self.world(g, v1) if horiz else self.world(u1, g)
            gaps.append(gx if horiz else gz)
        wall(self.lv, x1, z1, x2, z2, doors=gaps)

    def floor(self, u1, v1, u2, v2, mat, lift=0.0):
        """Floor inlay on top of the level floor (own floor for a studio, bathroom tiles)."""
        x1, z1 = self.world(u1, v1)
        x2, z2 = self.world(u2, v2)
        self.lv["floors"].append(dict(r=[round(min(x1, x2), 3), round(min(z1, z2), 3), round(max(x1, x2), 3), round(max(z1, z2), 3)],
                                      mat=mat, sub=True, o=lift))

    def kitchen(self, u_from, u_to, v=0.42):
        """Appliances in a row along the entrance wall, facing into the room."""
        row = ["fridge", "oven", "kitchen_sink", "kitchen_counter", "kitchen_counter"]
        width = {"fridge": 0.76, "oven": 0.6, "kitchen_sink": 0.56, "kitchen_counter": 0.6}
        u = u_to
        for m in row:
            if u - width[m] < u_from: break
            self.put(m, u - width[m] / 2, v + (0.06 if m == "fridge" else 0.0), "F")
            u -= width[m]

    def bathroom(self, uw=2.4, vd=2.6):
        """Bathroom in the entrance-wall corner on the left: tub, toilet, washer, tiled floor."""
        self.wall(0, vd, uw, vd)
        self.wall(uw, 0, uw, vd, doors_along=[vd - 1.0])
        self.floor(0.06, 0.06, uw - 0.06, vd - 0.06, "tile", 0.004)
        self.put("bathtub", 0.52, vd / 2, "F")
        self.put("toilet", uw - 0.75, vd - 0.42, "D")
        self.put("washer", uw - 0.62, 0.46, "F")

def furnish(lv, uid, x1, z1, x2, z2, front_z, kind, door_xz, style):
    """Furniture and inner walls for one unit. Units in one building share a style; the layout depends
    on the unit's size (studio, apartment, loft) and is mirrored to keep the entrance clear."""
    st = ISTYLES[style]
    r = Room(lv, uid, x1, z1, x2, z2, front_z, door_xz)
    W, D = r.W, r.D
    big = kind in ("loft", "penthouse")
    if kind == "studio":
        r.floor(0.1, 0.06, W - 0.1, D - 0.02, st["floor"])     # ground floor studios sit on the lobby marble
        r.bathroom(uw=2.3)
        if r.side_door: r.kitchen(2.5, W - 1.35)
        else: r.kitchen(max(2.5, r.du + 0.85), W - 0.1)
        # sleeping corner by the window, sitting corner opposite
        double = W >= 6.5 and style != "student"
        r.put("bed" if double else "bed_single", 1.13 if double else 1.02, D - 1.35, "R")
        r.put("nightstand", 0.42, D - 0.36, "F")
        r.put("lamp", W - 0.3, D - 0.3)
        if W >= 6.5:
            r.put("tv_stand", W - 0.3, D - 2.2, "L")
            r.put("sofa", W - 2.6, D - 2.2, "R")
            if st["rug"]: r.put("rug", W - 1.6, D - 2.2, "F")
        else:
            r.put(st["seats"][-1], W - 0.7, D - 1.2, "L")
        if W >= 6.5: r.put("dining_table", W / 2 + 0.4, 4.4, "F")
        else: r.put("desk", W - 0.5, 4.8, "L")
        if W >= 6.5:
            r.put("chair", W / 2 + 0.4 - 0.95, 4.4, "R")
            r.put("chair", W / 2 + 0.4 + 0.95, 4.4, "L")
        r.put("closet", 0.36, 4.2, "R")
        r.put(st["corner"], 0.4, 3.2)
        return
    # apartments, lofts and penthouse halves: bath + kitchen by the entrance, bedroom on the window side
    r.bathroom()
    if r.side_door:
        r.kitchen(2.6, W - 1.4)
    else:
        r.kitchen(min(W - 1.4, r.du + 0.85), W - 0.1)
    Wb = min(max(W * 0.45, 3.4), 4.6)
    Db = 4.2
    r.wall(0, D - Db, Wb, D - Db, doors_along=[Wb - 0.75])
    r.wall(Wb, D - Db, Wb, D)
    bed_v = D - Db / 2 - 0.1
    r.put("bed" if style != "student" else "bed_single", 1.13, bed_v, "R")
    r.put("nightstand", 0.42, bed_v + 1.18, "F")
    r.put("closet", Wb - 0.3, D - 0.75, "L")
    r.put("lamp", 0.3, D - Db + 0.35)
    if big: r.put("rug", 2.6, bed_v, "R")
    # living room on the window side, right of the bedroom
    lw = W - Wb
    sofa_u = Wb + 0.6
    r.put("tv_stand", W - 0.36, D - 2.2, "L")
    r.put("sofa", sofa_u, D - 2.2, "R")
    r.put("coffee_table", sofa_u + 1.35, D - 2.2, "F")
    if st["rug"]: r.put("rug", sofa_u + 1.35, D - 2.2, "F")
    extra = [s for s in st["seats"] if s != "sofa"]
    if extra and lw >= 4.4: r.put(extra[0], sofa_u + 1.35, D - 0.75, "D")
    if len(extra) > 1 and lw >= 4.4: r.put(extra[1], sofa_u + 1.35, D - 3.7, "F")
    r.put("lamp", W - 0.3, D - 0.3)
    r.put(st["corner"], W - 0.4, D - 3.8)
    # dining by the kitchen
    dt_u = Wb + lw / 2
    r.put("dining_table", dt_u, 4.0, "F")
    for cu, f in ((dt_u - 0.95, "R"), (dt_u + 0.95, "L")):
        r.put("chair", cu, 4.0, f)
    # the nook between bathroom and bedroom
    nook_v = (2.6 + D - Db) / 2
    nook = "library" if big and st["nook"] == "desk" else st["nook"]
    if nook == "desk":
        r.put("desk", 0.5, nook_v, "R")
        r.put("chair", 1.2, nook_v, "L")
        r.put("shelf" if big else "plant_small", 0.25, nook_v + 1.6 if big else nook_v - 1.3, "R")
    elif nook == "library":
        r.put("bookshelf", 0.29, nook_v, "R")
        r.put("armchair", 1.05, nook_v + 1.25, "R")
        r.put("lamp", 0.3, nook_v - 0.85)
    else:
        r.put("plant", 0.4, nook_v)
        r.put("trash_can", 2.1, 2.95)
    if big:
        r.put("plant", Wb + 0.4, D - 0.4)
        r.put("bookshelf", W - 0.29, 4.0 if lw < 5.5 else 5.4, "L")
        if kind == "penthouse" and lw >= 5.5:
            # a second sitting area by the windows
            r.put("armchair", W - 1.2, D - 4.6, "D")
            r.put("armchair", W - 2.6, D - 4.6, "D")
            r.put("plant_small", W - 1.9, D - 3.9)
            r.put("rug", W - 1.9, 5.6, "R")

def apartment_building(b, per_floor, penthouse):
    w, d, F = b.w, b.d, b.floors
    core_d = 3.0                      # corridor depth along the back
    cz = -d / 2 + 0.2 + core_d        # corridor front wall z
    # ground floor: lobby
    lv = new_level(b, 0.0, "Lobby")
    floor_rect(lv, -w / 2 + 0.2, -d / 2 + 0.2, w / 2 - 0.2, d / 2 - 0.2, "marble")
    floor_kind = rng.choice(["wood", "wood_dark", "wood_light"])   # kept: draws from the layout RNG
    style = frng.choice(list(ISTYLES))
    floor_kind = ISTYLES[style]["floor"]
    b.extra["wall"] = ISTYLES[style]["wall"]
    b.extra["style"] = style
    door_front = 0.0 if (w // 2) % 2 == 0 else -1.0
    b.doors.append(dict(id="d_%s_main" % b.id, p=[door_front, d / 2 - 0.1], r=0, kind="main"))
    # lobby side walls, with the doors of the two ground-floor studios
    wall(lv, -2.0, d / 2 - 0.2, -2.0, cz, doors=[cz + 1.2] if w >= 16 else [])
    wall(lv, 2.0, d / 2 - 0.2, 2.0, cz, doors=[cz + 1.2] if w >= 16 else [])
    prop(lv, "mailboxes", -1.6, cz + 1.5, 90)
    prop(lv, "plant", 1.5, d / 2 - 0.8, 0)
    prop(lv, "bench", 1.5, cz + 2.5, 270)
    lv["spots"].append(dict(t="elevator", p=[0.0, -d / 2 + 1.4], r=0))
    # ground units on both sides of the lobby
    if w >= 16:
        for side in (-1, 1):
            xa, xb = (-w / 2 + 0.2, -2.0) if side < 0 else (2.0, w / 2 - 0.2)
            dx = -2.0 if side < 0 else 2.0
            u = add_unit(b, lv, "studio", xa, cz, xb, d / 2 - 0.2, (dx, cz + 1.2), 90 if side < 0 else 270, "Ground %s" % ("A" if side < 0 else "B"))
            furnish(lv, u["id"], xa, cz, xb, d / 2 - 0.2, d / 2, "studio", (dx, cz + 1.2), style)
    wall(lv, -w / 2, cz, w / 2, cz, doors=[0.0])
    # upper floors
    top = F - 1
    for f in range(1, F):
        y = f * FLOOR_H
        is_ph = penthouse and f == top
        lv = new_level(b, y, "Floor %d" % f if not is_ph else "Penthouse")
        floor_rect(lv, -w / 2 + 0.2, -d / 2 + 0.2, w / 2 - 0.2, d / 2 - 0.2, floor_kind if not is_ph else "marble")
        lv["spots"].append(dict(t="elevator", p=[0.0, -d / 2 + 1.4], r=0))
        if is_ph:
            dx = 0.0
            wall(lv, -w / 2, cz, w / 2, cz, doors=[dx])
            u = add_unit(b, lv, "penthouse", -w / 2 + 0.2, cz, w / 2 - 0.2, d / 2 - 0.2, (dx, cz), 0, "Penthouse")
            furnish(lv, u["id"], -w / 2 + 0.2, cz, -0.2, d / 2 - 0.2, d / 2, "penthouse", (dx, cz), "classic" if style != "modern" else style)
            furnish(lv, u["id"], 0.2, cz, w / 2 - 0.2, d / 2 - 0.2, d / 2, "loft", (0.0, cz + 2.3), "classic" if style != "modern" else style)
            wall(lv, 0.0, cz + 1.1, 0.0, d / 2 - 0.2, doors=[cz + 2.3])   # open by the entrance
            continue
        n = per_floor
        uw = (w - 0.4) / n
        doors_x = []
        for k in range(n):
            xa = -w / 2 + 0.2 + k * uw
            xb = xa + uw
            dx = round((xa + xb) / 2 + (0.8 if k < n / 2 else -0.8), 2)
            doors_x.append(dx)
            utype = "apartment" if uw * (d - core_d) >= 50 else "studio"
            if uw >= 9 and f >= F - 2: utype = "loft"
            u = add_unit(b, lv, utype, xa, cz, xb, d / 2 - 0.2, (dx, cz), 0, "%d%s" % (f, "ABCD"[k]))
            furnish(lv, u["id"], xa, cz, xb, d / 2 - 0.2, d / 2, utype, (dx, cz), style)
            if k > 0:
                wall(lv, xa, cz, xa, d / 2 - 0.2, t=0.2)
        wall(lv, -w / 2, cz, w / 2, cz, doors=doors_x)
        prop(lv, "plant", w / 2 - 0.8, -d / 2 + 0.9, 0)
    b.extra["elevator"] = True

def townhouse(b):
    w, d = b.w, b.d
    lv = new_level(b, 0.0, "Ground floor")
    rng.choice(["wood", "wood_light", "wood_dark"])          # kept: draws from the layout RNG
    style = frng.choice(list(ISTYLES))
    st = ISTYLES[style]
    b.extra["wall"], b.extra["style"] = st["wall"], style
    floor_rect(lv, -w / 2 + 0.2, -d / 2 + 0.2, w / 2 - 0.2, d / 2 - 0.2, st["floor"])
    dx = round(-w / 2 + 1 + 2 * 1, 2)   # second module from the left
    u = add_unit(b, lv, "townhouse", -w / 2 + 0.2, -d / 2 + 0.2, w / 2 - 0.2, d / 2 - 0.2, (dx, d / 2 - 0.1), 0, "House")
    u["exterior"] = True
    uid = u["id"]
    P = lambda l, m, x, z, r=0: prop(l, m, x, z, r, unit=uid)
    # ground floor: living room at the front, kitchen and dining at the back, stairs on the right
    P(lv, "sofa", -0.5, d / 2 - 2.2, 180)
    P(lv, "coffee_table", -0.5, d / 2 - 3.5, 0)
    P(lv, "tv_stand", -0.5, d / 2 - 4.9, 0)
    if st["rug"]: P(lv, "rug", -0.5, d / 2 - 3.5, 90)
    for k, seat in enumerate(s_ for s_ in st["seats"] if s_ != "sofa"):
        P(lv, seat, -w / 2 + 1.0, d / 2 - 3.5 + k * 1.3 - (0.65 if len(st["seats"]) > 2 else 0), 90)
    P(lv, st["corner"], -w / 2 + 0.6, d / 2 - 0.6)
    P(lv, "lamp", 0.9, d / 2 - 0.5)
    if style == "classic": P(lv, "bookshelf", -w / 2 + 0.29, d / 2 - 5.4, 90)
    for k, m in enumerate(["fridge", "kitchen_counter", "oven", "kitchen_sink", "kitchen_counter"]):
        P(lv, m, -w / 2 + 0.55, -d / 2 + 0.8 + k * 0.62 + (0.08 if k else 0), 90)
    P(lv, "dining_table", -0.6, -d / 2 + 2.4, 0)
    P(lv, "chair", -1.55, -d / 2 + 2.4, 90)
    P(lv, "chair", 0.35, -d / 2 + 2.4, 270)
    P(lv, "trash_can", -w / 2 + 0.5, -d / 2 + 4.2, 90)
    wall(lv, -w / 2, -0.5, w / 2 - 2.0, -0.5, doors=[-w / 2 + 2.6])
    lv["spots"].append(dict(t="stairs", p=[w / 2 - 1.0, d / 2 - 2.0], to=1, dir=[0, -1], len=5.4))
    # upstairs: bathroom at the back, bedroom at the front, a study or kids' room in between
    lv2 = new_level(b, FLOOR_H, "Upstairs")
    floor_rect(lv2, -w / 2 + 0.2, -d / 2 + 0.2, w / 2 - 2.2, d / 2 - 0.2, "carpet_beige")
    floor_rect(lv2, w / 2 - 2.2, -d / 2 + 0.2, w / 2 - 0.2, d / 2 - 7.8, "carpet_beige")
    wall(lv2, w / 2 - 2.2, d / 2 - 0.2, w / 2 - 2.2, d / 2 - 7.8)   # stair well guard
    r = Room(lv2, uid, -w / 2 + 0.2, -d / 2 + 0.2, w / 2 - 2.2, d / 2 - 0.2, d / 2, (w / 2 - 1.2, -d / 2 + 1.2))
    W, D = r.W, r.D
    r.bathroom()
    r.wall(0, D - 4.4, W, D - 4.4, doors_along=[W - 0.8])
    r.put("bed" if style != "student" else "bed_single", 1.13, D - 2.2, "R")
    r.put("nightstand", 0.42, D - 0.9, "F")
    r.put("closet", W - 0.36, D - 2.4, "L")
    r.put("lamp", 0.3, D - 4.0)
    if st["rug"]: r.put("rug", 2.8, D - 2.2, "R")
    mid = (2.6 + D - 4.4) / 2
    if style in ("modern", "student"):
        r.put("desk", 0.5, mid, "R")
        r.put("chair", 1.2, mid, "L")
        r.put("shelf", W - 0.29, mid, "L")
    elif style == "classic":
        r.put("bookshelf", 0.29, mid, "R")
        r.put("armchair", 1.1, mid + 1.1, "R")
        r.put("plant", W - 0.4, mid + 1.2)
    else:
        r.put("bed_single", 1.02, mid, "R")          # kids' room
        r.put("plant_small", W - 0.4, mid)
    b.levels[0]["unit_all"] = uid
    b.levels[1]["unit_all"] = uid

def warehouse(b):
    w, d = b.w, b.d
    lv = new_level(b, 0.0, "Warehouse")
    floor_rect(lv, -w / 2 + 0.2, -d / 2 + 0.2, w / 2 - 0.2, d / 2 - 0.2, "concrete")
    dx = round(-w / 2 + 3.0, 2)
    u = add_unit(b, lv, "warehouse", -w / 2 + 0.2, -d / 2 + 0.2, w / 2 - 0.2, d / 2 - 0.2, (dx, d / 2 - 0.1), 0, "Warehouse")
    u["exterior"] = True
    uid = u["id"]
    P = lambda m, x, z, r=0, y=0.0: prop(lv, m, x, z, r, y=y, unit=uid)
    kind = frng.choice(["storage", "workshop", "depot"])
    b.extra["style"] = kind
    # small office in the back-left corner
    ox, oz = -w / 2 + 5.0, -d / 2 + 4.0
    wall(lv, ox, -d / 2, ox, oz, doors=[oz - 1.0])
    wall(lv, -w / 2, oz, ox, oz)
    P("desk", -w / 2 + 2.4, -d / 2 + 1.2, 0)
    P("chair", -w / 2 + 2.4, -d / 2 + 2.0, 180)
    P("shelf", -w / 2 + 0.4, -d / 2 + 2.2, 90)
    P("trash_can", ox - 0.5, -d / 2 + 0.6)
    x0 = ox + 1.5
    if kind == "storage":
        for k in range(int((w / 2 - 1 - x0) // 3.2) + 1):
            P("pallet_rack", x0 + 1.5 + k * 3.2, -d / 2 + 1.0, 0)
        for k in range(3):
            P("pallet_rack", -w / 2 + 3 + k * 3.4, 1.0, 0)
        P("crates", w / 2 - 2.5, d / 2 - 3.0, 0)
        P("crates", w / 2 - 2.0, -0.5, 90)
    elif kind == "workshop":
        P("tool_wall", x0 + 2.0, -d / 2 + 0.3, 0)
        P("tool_wall", x0 + 4.4, -d / 2 + 0.3, 0)
        P("workbench", x0 + 2.0, -d / 2 + 1.4, 0)
        P("workbench", x0 + 4.4, -d / 2 + 1.4, 0)
        P("workbench", w / 2 - 1.0, 0.0, 270)
        P("crates", w / 2 - 2.5, d / 2 - 3.0, 0)
        P("stool", x0 + 3.2, -d / 2 + 2.4, 0)
    else:
        for k in range(int((w / 2 - 1 - x0) // 3.2) + 1):
            P("pallet_rack", x0 + 1.5 + k * 3.2, -d / 2 + 1.0, 0)
        for k in range(4):
            P("crates", -w / 2 + 2.0 + (k % 2) * 2.2, 1.5 + (k // 2) * 2.2, k * 90)
        P("workbench", w / 2 - 1.0, 0.0, 270)
    lv["ch"] = round(FLOOR_H * b.floors - 0.08, 2)      # tall hall: ceiling at the roof
    b.levels[0]["unit_all"] = uid

SHOPS = {
    "casino":    dict(name="The Velvet Ace", props=[("slot_machine", 9), ("roulette_table", 2), ("blackjack_table", 2), ("bar_counter", 1)]),
    "bank":      dict(name="Calder Savings Bank", props=[("bank_counter", 1), ("atm", 2)]),
    "police":    dict(name="CPD Precinct 4", props=[("desk", 3), ("locker", 4)]),
    "lockup":    dict(name="SafeKeep Lockers", props=[("locker", 10)]),
    "hospital":  dict(name="St. Agnes Clinic", props=[("hospital_bed", 4), ("desk", 1)]),
    "clothing":  dict(name="Threadline", props=[("clothes_rack", 6), ("mirror", 2), ("shop_counter", 1)]),
    "food":      dict(name="Lucky's Diner", props=[("diner_counter", 1), ("diner_booth", 4)]),
    "market":    dict(name="24/7 Mart", props=[("shelf", 6), ("fridge_shop", 2), ("shop_counter", 1)]),
    "hardware":  dict(name="Iron & Edge Hardware", props=[("shelf", 4), ("tool_wall", 2), ("shop_counter", 1)]),
    "electronics": dict(name="ByteHaus Electronics", props=[("shelf", 3), ("display_table", 3), ("shop_counter", 1)]),
    "growshop":  dict(name="Green Thumb Supply", props=[("shelf", 4), ("plant_display", 3), ("shop_counter", 1)]),
    "pawn":      dict(name="Lucky Pawn", props=[("shelf", 3), ("display_case", 3), ("shop_counter", 1)]),
    "cars":      dict(name="Calder Motors", props=[("car_display", 3), ("desk", 2)]),
    "jobs":      dict(name="City Job Center", props=[("desk", 4), ("bench", 2)]),
    "bar":       dict(name="The Rusty Nail", props=[("bar_counter", 1), ("bar_table", 4)]),
}

def shop(b, skind):
    w, d = b.w, b.d
    lv = new_level(b, 0.0, SHOPS[skind]["name"])
    floor_rect(lv, -w / 2 + 0.2, -d / 2 + 0.2, w / 2 - 0.2, d / 2 - 0.2, {"casino": "carpet", "bank": "marble", "food": "checker", "bar": "wood_dark", "clothing": "wood_light", "police": "tile", "hospital": "tile"}.get(skind, "tile"))
    b.doors.append(dict(id="d_%s_main" % b.id, p=[0.0 if int(w // 2) % 2 else 1.0, d / 2 - 0.1], r=0, kind="shop"))
    lv["safe"] = skind not in ("police",)
    lv["shop"] = skind
    # props laid out in rows
    items = []
    for m, k in SHOPS[skind]["props"]:
        items += [m] * k
    cols = max(1, int((w - 4) // 4))
    for i, m in enumerate(items):
        if m in ("shop_counter", "bank_counter", "bar_counter", "diner_counter"):
            prop(lv, m, 0.0, -d / 2 + 2.2, 0)
            lv["spots"].append(dict(t="clerk", p=[0.0, -d / 2 + 1.2], r=0))
            continue
        cx = -w / 2 + 2.5 + (i % cols) * ((w - 5) / max(1, cols - 1) if cols > 1 else 0)
        cz = d / 2 - 3.0 - (i // cols) * 3.2
        if cz < -d / 2 + 4: cz = -d / 2 + 4
        prop(lv, m, round(cx, 2), round(cz, 2), 0)
    if skind == "lockup":
        lv["spots"].append(dict(t="stash", p=[0.0, -d / 2 + 1.5], r=0))
    if skind == "bank":
        lv["spots"].append(dict(t="bank", p=[0.0, -d / 2 + 1.5], r=0))
    if skind == "police":
        lv["spots"].append(dict(t="duty", p=[0.0, -d / 2 + 1.5], r=0))
        lv["spots"].append(dict(t="jail", p=[w / 2 - 2.5, -d / 2 + 2.5], r=0))
        wall(lv, w / 2 - 5, -d / 2, w / 2 - 5, -d / 2 + 5, mat="bars")
        wall(lv, w / 2 - 5, -d / 2 + 5, w / 2, -d / 2 + 5, mat="bars")
    if skind == "hospital":
        lv["spots"].append(dict(t="respawn", p=[0.0, 0.0], r=0))
    if skind == "jobs":
        lv["spots"].append(dict(t="jobs", p=[0.0, -d / 2 + 1.5], r=0))
    b.extra["shop"] = skind
    b.name = SHOPS[skind]["name"]

# --- city layout ------------------------------------------------------------------------------------
buildings = []
def mk(kind, cx, cz, w, d, rot, floors, style):
    b = B("b%03d" % (len(buildings) + 1), kind, cx, cz, w, d, rot, floors, style)
    buildings.append(b)
    return b

LANDMARKS = {  # block -> list of (side, slot, shopkind)
    (3, 2): [("n", 0, "casino")],
    (2, 2): [("n", 0, "bank"), ("s", 1, "clothing")],
    (4, 2): [("n", 1, "police"), ("s", 0, "electronics")],
    (2, 3): [("n", 1, "food"), ("s", 0, "hospital")],
    (3, 3): [("n", 0, "market"), ("n", 1, "jobs"), ("s", 0, "lockup")],
    (4, 3): [("n", 0, "growshop"), ("s", 1, "bar")],
    (1, 2): [("n", 0, "hardware")],
    (1, 3): [("s", 1, "pawn")],
    (5, 3): [("n", 0, "cars")],
    (5, 1): [("s", 0, "lockup")],
    (1, 1): [("s", 1, "market")],
}

def lots_for_block(c, r):
    x0, z0, x1, z1 = block_rect(c, r)
    kind = district(c, r)
    land = LANDMARKS.get((c, r), [])
    def landmark(side, slot):
        for s, k, sk in land:
            if s == side and k == slot: return sk
        return None
    out = []
    for side in ("n", "s"):
        rot = 180 if side == "n" else 0     # front faces the street on that side
        zf = z0 if side == "n" else z1       # street edge
        if kind == "industrial":
            for slot in range(2):
                w, d = 24.0, 18.0
                cx = x0 + 14 + slot * 28
                cz = zf + (d / 2 + 1.0) * (1 if side == "n" else -1)
                sk = landmark(side, slot)
                if sk: out.append(("shop", cx, cz, 20.0, 16.0, rot, 2, "metal", sk))
                else: out.append(("ware", cx, cz, w, d, rot, 2, "metal", None))
            continue
        if kind == "residential" and not any(s == side for s, _, _ in land):
            # townhouse row: 6 houses of 8 m
            for slot in range(6):
                w, d = 8.0, 12.0
                cx = x0 + 4.5 + slot * 9.4
                cz = zf + (d / 2 + 1.5) * (1 if side == "n" else -1)
                out.append(("town", cx, cz, w, d, rot, 2, rng.choice(["brick_red", "brick_pale", "brick_red"]), None))
            continue
        for slot in range(2):
            sk = landmark(side, slot)
            if sk == "casino":
                out.append(("shop", x0 + 28, zf + 12 * (1 if side == "n" else -1), 40.0, 20.0, rot, 3, "brick_pale", sk))
                break
            w = rng.choice([16.0, 18.0, 20.0, 24.0]) if kind == "downtown" else rng.choice([16.0, 18.0, 20.0])
            d = 16.0 if kind == "downtown" else 14.0
            cx = x0 + 14 + slot * 28
            cz = zf + (d / 2 + 1.0) * (1 if side == "n" else -1)
            if sk:
                out.append(("shop", cx, cz, 16.0, 14.0, rot, 2 if kind != "downtown" else 3, rng.choice(["brick_red", "trim", "metal", "brick_pale"]), sk))
            else:
                floors = rng.randint(6, 8) if kind == "downtown" else rng.randint(3, 5)
                style = rng.choice(["brick_red", "brick_pale", "metal"] if kind == "downtown" else ["brick_red", "brick_pale", "trim"])
                out.append(("apt", cx, cz, w, d, rot, floors, style, None))
    return out

for r in range(NBZ):
    for c in range(NBX):
        for (kind, cx, cz, w, d, rot, floors, style, sk) in lots_for_block(c, r):
            b = mk(kind, round(cx, 2), round(cz, 2), w, d, rot, floors, style)
            if kind == "apt":
                per = 3 if w >= 24 else 2
                apartment_building(b, per, penthouse=floors >= 6)
                facade(b, "shop", [("f", int(w // 2) // 2)], shop_ratio=0.0)
            elif kind == "town":
                townhouse(b)
                facade(b, "plain", [("f", 2)])
            elif kind == "ware":
                warehouse(b)
                facade(b, "ware", [("f", 1)], windows=False)
                b.put("Prop_Bollard", -w / 2 + 6, 0, d / 2 + 0.6)
            else:
                shop(b, sk)
                nm = int(w // 2)
                facade(b, "shop", [("f", nm // 2)], shop_ratio=0.85)

# --- roads, sidewalks, street props -----------------------------------------------------------------
roads = []
for i in range(NBX + 1):   # north-south roads (x = const)
    x = OX + SW + ROAD / 2 + i * PX
    roads.append(dict(a=[round(x, 2), round(OZ, 2)], b=[round(x, 2), round(OZ + D_TOTAL, 2)], w=ROAD))
for j in range(NBZ + 1):   # east-west roads
    z = OZ + SW + ROAD / 2 + j * PZ
    roads.append(dict(a=[round(OX, 2), round(z, 2)], b=[round(OX + W_TOTAL, 2), round(z, 2)], w=ROAD))

# sidewalk rings (rect around each block's lot area) and NPC loops
blocks = []
for r in range(NBZ):
    for c in range(NBX):
        x0, z0, x1, z1 = block_rect(c, r)
        blocks.append(dict(c=c, r=r, rect=[round(x0, 2), round(z0, 2), round(x1, 2), round(z1, 2)], district=district(c, r)))

# road markings: centre double yellow on every road between intersections, crosswalks at intersections
xs = [OX + SW + ROAD / 2 + i * PX for i in range(NBX + 1)]
zs = [OZ + SW + ROAD / 2 + j * PZ for j in range(NBZ + 1)]
for x in xs:
    for j in range(NBZ):
        za, zb = zs[j] + ROAD / 2 + 4.5, zs[j + 1] - ROAD / 2 - 4.5
        n = int((zb - za) // 6)
        for k in range(n):
            pieces.append(["Decal_DoubleYellow_Straight", round(x, 2), 0.0, round(za + 3 + k * 6, 2), 90])
for z in zs:
    for i in range(NBX):
        xa, xb = xs[i] + ROAD / 2 + 4.5, xs[i + 1] - ROAD / 2 - 4.5
        n = int((xb - xa) // 6)
        for k in range(n):
            pieces.append(["Decal_DoubleYellow_Straight", round(xa + 3 + k * 6, 2), 0.0, round(z, 2), 0])
for x in xs:
    for z in zs:
        for dx, dz, r in ((0, -ROAD / 2 - 2.3, 90), (0, ROAD / 2 + 2.3, 90), (-ROAD / 2 - 2.3, 0, 0), (ROAD / 2 + 2.3, 0, 0)):
            pieces.append(["Decal_Crosswalk_Wide", round(x + dx, 2), 0.0, round(z + dz, 2), r])

# street props along sidewalks (pieces, baked)
for bl in blocks:
    x0, z0, x1, z1 = bl["rect"]
    for k in range(int((x1 - x0) // 14)):
        x = x0 + 7 + k * 14
        for z, rr in ((z0 - SW + 0.6, 0), (z1 + SW - 0.6, 180)):
            if rng.random() < 0.5: pieces.append(["Sidewalk_Planter", round(x, 2), 0.0, round(z, 2), rr])
            else: pieces.append(["Prop_Bollard", round(x, 2), 0.0, round(z, 2), rr])
    for k in range(int((x1 - x0) // 20)):
        pieces.append(["Prop_ManholeCover", round(x0 + 10 + k * 20, 2), 0.0, round(z0 - SW - ROAD / 2 + 2, 2), 0])

# street furniture (not kit pieces): lamps along the kerb, benches and bins
street = []
for bl in blocks:
    x0, z0, x1, z1 = bl["rect"]
    o = SW - 0.45   # just inside the kerb
    for k in range(int((x1 - x0) // 22) + 1):
        x = x0 + 4 + k * 22
        if x > x1 - 2: break
        street.append(["street_lamp", round(x, 2), round(z0 - o, 2), 180])
        street.append(["street_lamp", round(x + 11, 2), round(z1 + o, 2), 0])
    for k in range(int((z1 - z0) // 22) + 1):
        z = z0 + 6 + k * 22
        if z > z1 - 2: break
        street.append(["street_lamp", round(x0 - o, 2), round(z, 2), 90])
        street.append(["street_lamp", round(x1 + o, 2), round(z + 11, 2), 270])
    street.append(["street_bin", round(x0 - 1.0, 2), round(z0 - 1.0, 2), 45])
    street.append(["street_bin", round(x1 + 1.0, 2), round(z1 + 1.0, 2), 225])
    if bl["district"] in ("downtown", "midtown"):
        street.append(["bench", round((x0 + x1) / 2 + 3, 2), round(z1 + 1.2, 2), 180])
        street.append(["bench", round((x0 + x1) / 2 - 9, 2), round(z0 - 1.2, 2), 0])

# --- POIs, spawns, NPC dealer spots -----------------------------------------------------------------
pois = []
for b in buildings:
    if b.kind == "shop":
        fx, fz = b.world(0, b.d / 2 + 1.5)
        pois.append(dict(t=b.extra["shop"], b=b.id, name=b.name, p=[fx, fz]))
spawn = None
for p in pois:
    if p["t"] == "hospital": spawn = p["p"]
# alley dealer spots: block centres (courtyards) of non-downtown blocks
dealers = []
for bl in blocks:
    if bl["district"] in ("industrial", "midtown"):
        x0, z0, x1, z1 = bl["rect"]
        dealers.append([round((x0 + x1) / 2, 2), round((z0 + z1) / 2, 2)])

# --- output -----------------------------------------------------------------------------------------
def bjson(b):
    return dict(id=b.id, kind=b.kind, name=b.name, x=b.cx, z=b.cz, w=b.w, d=b.d, rot=b.rot, floors=b.floors, style=b.style,
                levels=b.levels, doors=b.doors, units=[u["id"] for u in b.units], col=b.colliders, extra=b.extra)

city = dict(seed=SEED, size=[round(W_TOTAL, 2), round(D_TOTAL, 2)], origin=[OX, OZ], street=dict(road=ROAD, sw=SW, pitch=[PX, PZ]),
            roads=roads, blocks=blocks, furniture=street, buildings=[bjson(b) for b in buildings], units=unit_list, pois=pois, spawn=spawn, dealers=dealers)
os.makedirs(os.path.join(ROOT, "game", "data"), exist_ok=True)
os.makedirs(os.path.join(ROOT, "server"), exist_ok=True)
json.dump(city, open(os.path.join(ROOT, "game", "data", "city.json"), "w"), separators=(",", ":"))
json.dump(dict(pieces=pieces), open(os.path.join(ROOT, "game", "data", "city_pieces.json"), "w"), separators=(",", ":"))
srv = dict(seed=SEED, units=unit_list, pois=pois, spawn=spawn, dealers=dealers,
           buildings={b.id: dict(kind=b.kind, x=b.cx, z=b.cz, w=b.w, d=b.d, rot=b.rot, shop=b.extra.get("shop")) for b in buildings})
json.dump(srv, open(os.path.join(ROOT, "server", "city.json"), "w"), separators=(",", ":"))
import server_extra; server_extra.run()

from collections import Counter
print("city %.0f x %.0f m, buildings %d, pieces %d, units %d" % (W_TOTAL, D_TOTAL, len(buildings), len(pieces), len(unit_list)))
print(Counter(u["type"] for u in unit_list))
print(Counter(b.kind for b in buildings))
print("price range", min(u["price"] for u in unit_list), max(u["price"] for u in unit_list))
print(sorted(Counter((u["type"], u["price"]) for u in unit_list).items())[:40])
