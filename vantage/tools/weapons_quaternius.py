#!/usr/bin/env python3
"""TURF - troca os modelos das armas pelos do "Ultimate Gun Pack" de Quaternius (CC0, opengameart.org) sem mexer
nas poses das mãos: cada modelo novo é encaixado (escala uniforme + translação) de forma a que o punho e a boca do
cano fiquem onde estavam no modelo antigo. Assim o IK dos braços (que usa posições fixas por arma) continua certo.

- Zonas das skins: os materiais do pacote passam a body/accent/metal/grip/glow (o maior → body, etc.)
- Pontos: muzzle (do modelo novo), grip_r, eject e scope (do antigo), grip_l (no guarda-mão do modelo novo)
- Escreve game/assets/weapons/<key>.glb e game/data/grips.json (mão esquerda por arma, espaço do Godot)

Uso: python3 tools/weapons_quaternius.py <pasta FBX do pacote>
"""
import bpy, bmesh, json, math, os, sys
from mathutils import Vector, Matrix

FBX = sys.argv[-1] if len(sys.argv) > 1 and os.path.isdir(sys.argv[-1]) else "/home/claude/dl/qguns/x/Ultimate Gun Pack - July 2019/FBX"
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "art", "weapons_raw")   # originais; o jogo usa a versão suavizada (tools/weapons_smooth.py)
GRIPS = os.path.join(HERE, "..", "game", "data", "grips.json")

# arma -> modelo do pacote (escolhidos pela silhueta parecida com a arma equivalente do Valorant)
MAP = {
    "pulse": "Pistol_1", "snub": "Shotgun_SawedOff", "buzz": "Pistol_5", "needle": "Pistol_6", "jackal": "Pistol_3",
    "verdict": "Revolver_2", "wasp": "SubmachineGun_4", "hornet": "SubmachineGun_2", "bruiser": "Shotgun_1",
    "gavel": "Shotgun_ShortStock", "mastiff": "AssaultRifle_1", "sentry": "AssaultRifle_5", "phase": "AssaultRifle2_1",
    "vanguard": "AssaultRifle_2", "halberd": "AssaultRifle_3", "kestrel": "SniperRifle_3", "outrider": "SniperRifle_4",
    "longbow": "SniperRifle_2", "anvil": "SubmachineGun_5", "titan": "AssaultRifle_4",
}
# Vandal = espingarda tipo AK (coronha de madeira); Phantom = tipo M4 com silenciador (ambas armas reais, CC0)
SILENCER = {"phase": ("Silencer_long", 0.19)}   # (modelo, comprimento final em m)
# punho (fração do comprimento a partir de trás) quando a heurística não serve (coronhas altas das snipers)
GRIP_AT = {"kestrel": 0.30, "outrider": 0.31, "longbow": 0.29}
BULLPUP = set()   # (as bullpup do pacote não servem para as metralhadoras: a coronha passava pela cara)
PISTOLS = {"pulse", "buzz", "needle", "jackal", "verdict", "snub"}
GRIP_NAMES = ("Black", "Black2", "MainDark", "DarkWood")
ZONES = ["body", "accent", "metal", "grip", "glow"]
ZCOL = {"body": (0.3, 0.32, 0.35, 1), "accent": (0.68, 0.7, 0.73, 1), "metal": (0.42, 0.44, 0.47, 1),
        "grip": (0.14, 0.15, 0.16, 1), "glow": (0.6, 0.7, 0.8, 1)}


def world_verts(o):
    return [o.matrix_world @ v.co for v in o.data.vertices]


def bounds(vs):
    mn = Vector((min(v.x for v in vs), min(v.y for v in vs), min(v.z for v in vs)))
    mx = Vector((max(v.x for v in vs), max(v.y for v in vs), max(v.z for v in vs)))
    return mn, mx


def old_points(key):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=os.path.join(OUT, key + ".glb"))
    pts = {}
    for o in bpy.context.scene.objects:
        if o.type == 'EMPTY': pts[o.name] = o.matrix_world.translation.copy()
    return pts


def load_new(name):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=os.path.join(FBX, name + ".fbx"))
    objs = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    for o in bpy.context.scene.objects: o.select_set(o in objs)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1: bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    for x in list(bpy.context.scene.objects):
        if x != o: bpy.data.objects.remove(x, do_unlink=True)
    return o


def orient(o):
    """Cano para +Y, cima +Z. O eixo comprido é o cano; a ponta mais baixa (só o cano) é a da frente."""
    vs = world_verts(o)
    mn, mx = bounds(vs)
    d = mx - mn
    if d.x >= d.y:   # comprido em X: rodar para Y
        o.data.transform(Matrix.Rotation(math.radians(90), 4, 'Z'))
    vs = [v.copy() for v in (v.co for v in o.data.vertices)]
    mn, mx = bounds(vs)
    L = mx.y - mn.y
    def end_height(lo, hi):
        sel = [v.z for v in vs if lo <= v.y <= hi]
        return (max(sel) - min(sel)) if sel else 99.0
    front = end_height(mx.y - 0.12 * L, mx.y)
    back = end_height(mn.y, mn.y + 0.12 * L)
    if front > back:   # a ponta fina está em -Y: virar
        o.data.transform(Matrix.Rotation(math.radians(180), 4, 'Z'))
    # cima: o punho fica por baixo do cano (a metade de baixo tem a maior parte do volume atrás)
    return o


def profile(vs, n=80):
    mn, mx = bounds(vs)
    L = mx.y - mn.y
    sl = []
    for i in range(n):
        a = mn.y + L * i / n; b = mn.y + L * (i + 1) / n
        zs = [v.z for v in vs if a <= v.y < b]
        sl.append((a + (b - a) / 2, min(zs) if zs else None, max(zs) if zs else None))
    return sl, mn, mx, L


def new_points(key, o):
    vs = [v.co.copy() for v in o.data.vertices]
    sl, mn, mx, L = profile(vs)
    H = mx.z - mn.z
    # boca do cano: média dos vértices do último 2 %
    tip = [v for v in vs if v.y > mx.y - 0.02 * L]
    muzzle = Vector((0, mx.y, sum(v.z for v in tip) / len(tip)))
    # linha de baixo da caixa da culatra: mediana dos fundos da metade da frente
    fronts = sorted(z for (y, z, _) in sl if z is not None and y > mn.y + 0.5 * L)
    recv = fronts[len(fronts) // 2] if fronts else mn.z + 0.5 * H
    if key in GRIP_AT:
        gy = mn.y + GRIP_AT[key] * L
        gz_bot = min((z for (y, z, _) in sl if z is not None and abs(y - gy) < 0.04 * L), default=mn.z)
    else:
        # punho: a primeira saliência funda vista de trás para a frente (a coronha não desce tanto)
        thr = mn.z + 0.30 * H
        run = []
        for (y, z, _) in sl:
            if z is None: continue
            if z < thr: run.append((y, z))
            elif run: break
        if not run: run = [(mn.y + 0.35 * L, mn.z)]
        gy = sum(y for y, _ in run) / len(run)
        gz_bot = min(z for _, z in run)
    top_at = max((zt for (y, _, zt) in sl if zt is not None and abs(y - gy) < 0.05 * L), default=recv)
    gz = gz_bot + 0.62 * (min(recv, top_at) - gz_bot)
    return muzzle, Vector((0, gy, gz)), sl, mn, mx, L


def zone_of(o):
    """material do pacote -> zona da skin, pela área"""
    area = {}
    for p in o.data.polygons:
        m = o.material_slots[p.material_index].material.name if o.material_slots else "?"
        area[m] = area.get(m, 0.0) + p.area
    names = sorted(area, key=lambda k: -area[k])
    zmap = {}
    plain = [n for n in names if n != "Glass" and not n.startswith(GRIP_NAMES)]
    grip = [n for n in names if n.startswith(GRIP_NAMES)]
    # se o material escuro é a maior parte da arma, é o corpo (senão a skin quase não aparecia)
    if grip and (not plain or area[grip[0]] > 1.1 * area[plain[0]]):
        plain.insert(0, grip.pop(0))
    for i, n in enumerate(plain):
        zmap[n] = "body" if i == 0 else ("accent" if i == 1 or n.startswith(("Light", "MainLight", "Wood", "Green", "Grey")) else "metal")
    for n in grip: zmap[n] = "grip"
    if "Glass" in area: zmap["Glass"] = "glow"
    return zmap


def rezone(o, zmap):
    mats = {}
    for z in ZONES:
        m = bpy.data.materials.new(z)
        m.use_nodes = True
        b = m.node_tree.nodes.get("Principled BSDF")
        if b: b.inputs["Base Color"].default_value = ZCOL[z]
        mats[z] = m
    old = [s.material.name if s.material else "?" for s in o.material_slots]
    idx = [p.material_index for p in o.data.polygons]      # guardar antes: clear() repõe os índices a 0
    o.data.materials.clear()
    for z in ZONES: o.data.materials.append(mats[z])
    for p, i in zip(o.data.polygons, idx):
        p.material_index = ZONES.index(zmap.get(old[i], "body"))


def add_silencer(gun, name, muzzle, length):
    """Silenciador do pacote encaixado na boca do cano com o comprimento pedido, na zona metal. Devolve a nova boca."""
    bpy.ops.import_scene.fbx(filepath=os.path.join(FBX, "Accessories", name + ".fbx"))
    objs = [o for o in bpy.context.scene.objects if o.type == 'MESH' and o != gun]
    for o in bpy.context.scene.objects: o.select_set(o in objs)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1: bpy.ops.object.join()
    sil = bpy.context.view_layer.objects.active
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    vs = [v.co for v in sil.data.vertices]
    mn, mx = bounds(vs); d = mx - mn
    ax = max(range(3), key=lambda i: d[i])
    if ax == 0: sil.data.transform(Matrix.Rotation(math.radians(90), 4, 'Z'))
    elif ax == 2: sil.data.transform(Matrix.Rotation(math.radians(-90), 4, 'X'))
    vs = [v.co for v in sil.data.vertices]
    mn, mx = bounds(vs)
    c = (mn + mx) / 2
    s = length / max(1e-4, mx.y - mn.y)
    # trás do silenciador encostado à boca do cano (um pouco por dentro), centrado no eixo do cano
    sil.data.transform(Matrix.Translation(Vector((muzzle.x, muzzle.y - 0.01, muzzle.z))) @ Matrix.Scale(s, 4) @ Matrix.Translation(Vector((-c.x, -mn.y, -c.z))))
    front = max(v.co.y for v in sil.data.vertices)
    sil.data.materials.clear()
    for m in gun.data.materials: sil.data.materials.append(m)
    for p in sil.data.polygons:
        p.material_index = ZONES.index("metal"); p.use_smooth = False
    bpy.ops.object.select_all(action='DESELECT')
    gun.select_set(True); sil.select_set(True)
    bpy.context.view_layer.objects.active = gun
    bpy.ops.object.join()
    print("  silenciador", name, "comprimento %.3f" % (front - muzzle.y))
    return Vector((0, front, muzzle.z))


def build(key, name, grips):
    old = old_points(key)
    o = load_new(name)
    orient(o)
    muz, gr, sl, mn, mx, L = new_points(key, o)
    og, om = old["grip_r"], old["muzzle"]
    s = (om.y - og.y) / max(1e-4, (muz.y - gr.y))
    # encaixe: punho no punho antigo, cano na direção antiga, centrado em X
    cx = (mn.x + mx.x) / 2
    M = Matrix.Translation(Vector((0, og.y, og.z))) @ Matrix.Scale(s, 4) @ Matrix.Translation(Vector((-cx, -gr.y, -gr.z)))
    o.data.transform(M)
    zmap = zone_of(o)
    rezone(o, zmap)
    o.name = "gun"; o.data.name = "gun"
    # sombreamento liso por face (estilo do pacote) e normais certas depois da escala
    for p in o.data.polygons: p.use_smooth = False
    vs = [v.co.copy() for v in o.data.vertices]
    nmn, nmx = bounds(vs)
    new_muzzle = Vector((0, nmx.y, (M @ muz).z))
    if key in SILENCER:
        new_muzzle = add_silencer(o, SILENCER[key][0], new_muzzle, SILENCER[key][1])
        vs = [v.co.copy() for v in o.data.vertices]
    # mão esquerda: no fundo do guarda-mão à altura (Y) da antiga, se for arma comprida
    gl = old.get("grip_l", og)
    if key not in PISTOLS and key in MAP:
        # fundo do guarda-mão à mesma altura do cano; ignora carregadores e punhos verticais que descem mais
        if key in BULLPUP:
            # punho vertical: vértices da metade da frente bem abaixo do cano -> mão no topo dele
            fg = [v for v in vs if v.y > og.y + 0.12 and v.z < og.z - 0.01]
            if fg:
                fy = sum(v.y for v in fg) / len(fg)
                top = max(v.z for v in fg if abs(v.y - fy) < 0.03) if any(abs(v.y - fy) < 0.03 for v in fg) else og.z
                gl = Vector((0, fy, top - 0.02))
            else:
                ys = [v.z for v in vs if abs(v.y - gl.y) < 0.02]
                if ys: gl = Vector((0, gl.y, min(ys) + 0.014))
        else:
            ys = [v.z for v in vs if abs(v.y - gl.y) < 0.02 and v.z > gl.z - 0.035]
            if ys:
                gl = Vector((0, gl.y, min(ys) + 0.014))
    grips[key] = {"l": [round(gl.x, 4), round(gl.z, 4), round(-gl.y, 4)], "scale": round(s, 4), "model": name}
    pts = {"muzzle": new_muzzle, "grip_r": og, "grip_l": gl}
    for k in ("eject", "scope"):
        if k in old: pts[k] = old[k]
    for k, p in pts.items():
        e = bpy.data.objects.new(k, None)
        e.location = p
        bpy.context.scene.collection.objects.link(e)
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, key + ".glb"), export_format='GLB', use_selection=True,
                              export_apply=True, export_yup=True, export_materials='EXPORT')
    tris = sum(len(p.vertices) - 2 for p in o.data.polygons)
    print("ARMA %-9s <- %-18s escala %.3f  tris %d  zonas %s  muzzle y %.3f (antes %.3f)  mão esq z %.3f (antes %.3f)" % (
        key, name, s, tris, zmap, new_muzzle.y, om.y, gl.z, old.get("grip_l", og).z))


if __name__ == "__main__":
    grips = {}
    only = [a for a in sys.argv[1:] if a in MAP]
    for k, n in MAP.items():
        if only and k not in only: continue
        build(k, n, grips)
    prev = json.load(open(GRIPS)) if os.path.exists(GRIPS) else {}
    prev.update(grips)
    json.dump(prev, open(GRIPS, "w"), indent=1, sort_keys=True)
    print("grips ->", os.path.relpath(GRIPS))
