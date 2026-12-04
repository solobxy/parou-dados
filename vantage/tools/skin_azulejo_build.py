#!/usr/bin/env python3
"""Vandal da coleção «Azulejo» (desenho original): modelo próprio da skin, game/assets/weapons/vanguard_azulejo.glb.

Parte do modelo da Vandal do jogo (game/assets/weapons/vanguard.glb), por isso tem exatamente o mesmo tamanho e os
mesmos pontos (mãos, boca do cano, cartuchos). Muda:
  - zonas: faces laterais do recetor, coronha, guarda-mão e carregador passam a azulejo ("tile"); a tampa e as
    arestas a cobalto; o punho a azul-escuro; o resto a vidrado branco;
  - o carregador passa a objeto à parte ("mag"), para a recarga o tirar e montar o novo;
  - peças novas: cumeeira de telhas no topo, filetes de luz cobalto, selo na coronha, anéis no cano, boca em jarra
    com luz, ponta da mira cobalto; arestas arredondadas (chanfro) como peças de cerâmica.
Uso: python3 -I tools/skin_azulejo_build.py
"""
import os, math, bpy, bmesh
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "game", "assets", "weapons", "vanguard.glb")
OUT = os.path.join(HERE, "..", "game", "assets", "weapons", "vanguard_azulejo.glb")
ZONES = ["body", "accent", "metal", "grip", "glow", "tile"]

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=SRC)
gun = next(o for o in bpy.data.objects if o.type == "MESH")
gun.name = "gun"
mats = {m.name: m for m in bpy.data.materials}
for z in ZONES:
    if z not in mats:
        m = bpy.data.materials.new(z); m.use_nodes = True; mats[z] = m
me = gun.data
for z in ZONES:
    if z not in [m.name for m in me.materials]: me.materials.append(mats[z])
MI = {m.name: i for i, m in enumerate(me.materials)}

# ---------------------------------------------------------------- zonas por região (faces do modelo original)
bm = bmesh.new(); bm.from_mesh(me)
bm.faces.ensure_lookup_table()
mw = gun.matrix_world
def fz(f): return me.materials[f.material_index].name
mag_faces = []
for f in bm.faces:
    c = mw @ f.calc_center_median(); n = (mw.to_3x3() @ f.normal).normalized(); z = fz(f)
    side = abs(n.x) > 0.8
    if z == "grip" and c.z < -0.05 and c.y > -0.02:          # carregador
        mag_faces.append(f)
        f.material_index = MI["tile"] if side else MI["body"]
    elif z == "grip" and c.y < -0.385:                         # chapa da coronha
        f.material_index = MI["grip"]
    elif z == "grip":                                          # guarda-mão de cima e restos escuros -> vidrado
        f.material_index = MI["body"]
    elif z == "accent" and c.z < -0.035 and -0.17 < c.y < -0.02:   # punho
        f.material_index = MI["grip"]
    elif z == "accent":                                        # coronha e guarda-mão de baixo
        f.material_index = MI["tile"] if side else MI["accent"]
    elif z == "body" and c.z < -0.045 and -0.09 < c.y < 0.02:  # guarda-mato
        f.material_index = MI["accent"]
    elif z == "body" and c.y < 0.13:                           # recetor
        f.material_index = MI["tile"] if side else MI["body"]
    elif z == "metal" and c.y < 0.13:                          # tampa do recetor
        f.material_index = MI["accent"]
    elif z == "body" and c.y > 0.3:                            # cano e mira da frente: aço azul-escuro
        f.material_index = MI["metal"]
# o carregador sai para um objeto próprio
for f in bm.faces: f.select = False
for f in mag_faces: f.select = True
bm.to_mesh(me); bm.free()
bpy.context.view_layer.objects.active = gun
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.separate(type="SELECTED")
bpy.ops.object.mode_set(mode="OBJECT")
mag = next(o for o in bpy.data.objects if o.type == "MESH" and o != gun)
mag.name = "mag"; mag.data.name = "mag"

# ---------------------------------------------------------------- perfil do modelo (para encaixar as peças novas)
# raios contra a malha: onde está a superfície de lado (x) e de cima a baixo (z) numa dada posição ao longo da arma
from mathutils.bvhtree import BVHTree
dg = bpy.context.evaluated_depsgraph_get()
BVH = BVHTree.FromObject(gun, dg)
def side_x(y, z):
    h = BVH.ray_cast(Vector((0.2, y, z)), Vector((-1, 0, 0)))
    return h[0].x if h[0] is not None else None
def z_range(y, x=0.0):
    zs = [z / 1000 for z in range(-300, 100, 2) if side_x(y, z / 1000) is not None]
    return (min(zs), max(zs)) if zs else (0.0, 0.0)
def top_z(y):
    h = BVH.ray_cast(Vector((0, y, 0.3)), Vector((0, 0, -1)))
    return h[0].z if h[0] is not None else 0.0
parts = []
def add(ob, mat):
    ob.data.materials.clear(); ob.data.materials.append(mats[mat]); parts.append(ob); return ob
def box(size, loc, mat, rot=(0, 0, 0), bev=0.0015, segs=2):
    b = bmesh.new(); bmesh.ops.create_cube(b, size=1.0)
    for v in b.verts: v.co.x *= size[0]; v.co.y *= size[1]; v.co.z *= size[2]
    m = bpy.data.meshes.new("b"); b.to_mesh(m); b.free()
    ob = bpy.data.objects.new("b", m); bpy.context.scene.collection.objects.link(ob)
    ob.location = loc; ob.rotation_euler = [math.radians(a) for a in rot]
    if bev > 0:
        md = ob.modifiers.new("bev", "BEVEL"); md.width = bev; md.segments = segs; md.limit_method = "ANGLE"
    return add(ob, mat)
def cyl(r, length, loc, mat, axis="Y", verts=20, r2=None, bev=0.001):
    b = bmesh.new()
    bmesh.ops.create_cone(b, cap_ends=True, cap_tris=False, segments=verts, radius1=r, radius2=r if r2 is None else r2, depth=length)
    m = bpy.data.meshes.new("c"); b.to_mesh(m); b.free()
    for p in m.polygons: p.use_smooth = True
    ob = bpy.data.objects.new("c", m); bpy.context.scene.collection.objects.link(ob)
    ob.rotation_euler = (math.radians(-90), 0, 0) if axis == "Y" else (0, math.radians(90), 0)
    ob.location = loc
    if bev > 0:
        md = ob.modifiers.new("bev", "BEVEL"); md.width = bev; md.segments = 2; md.limit_method = "ANGLE"
    return add(ob, mat)

# cumeeira de telhas sobre a tampa (cobalto e branco alternados)
y0, y1 = -0.11, 0.1
n = 7
for i in range(n):
    y = y0 + (i + 0.5) * (y1 - y0) / n
    top = top_z(y)
    hw = side_x(y, top - 0.004) or 0.012
    cyl(min(0.0105, hw * 0.8), (y1 - y0) / n * 0.96, (0, y, top - 0.003), "accent" if i % 2 == 0 else "body", verts=16, r2=min(0.0088, hw * 0.65))
# filetes de luz cobalto ao longo do fundo do recetor e do guarda-mão (os dois lados), colados à superfície
for (ya, yb) in ((-0.115, 0.11), (0.14, 0.295)):
    ym = (ya + yb) / 2
    zb = max(z_range(ya + 0.01)[0], z_range(yb - 0.01)[0]) + 0.006
    xs = [side_x(y / 1000, zb) for y in range(int(ya * 1000), int(yb * 1000), 10)]
    xs = sorted(x for x in xs if x is not None); xm = xs[len(xs) // 2]
    for sx in (-1, 1):
        box((0.0016, yb - ya, 0.0022), (sx * (xm + 0.0005), ym, zb), "glow", bev=0.0)
# selo cobalto na coronha (os dois lados), com luz no centro: no meio da altura da coronha
sy = -0.29
zr = z_range(sy); sz = (zr[0] + zr[1]) / 2
xs = side_x(sy, sz)
for sx in (-1, 1):
    cyl(0.02, 0.003, (sx * (xs + 0.0012), sy, sz), "accent", axis="X", verts=24)
    cyl(0.014, 0.0035, (sx * (xs + 0.0016), sy, sz), "body", axis="X", verts=24)
    cyl(0.0062, 0.004, (sx * (xs + 0.002), sy, sz), "glow", axis="X", verts=16, bev=0.0)
# cano: anéis cobalto e boca em jarra (vidrado) com lábio cobalto e luz por dentro
bz = (lambda a: (a[0] + a[1]) / 2)(z_range(0.5))
br = side_x(0.5, bz) or 0.008
for y in (0.4, 0.465):
    cyl(br + 0.0025, 0.007, (0, y, bz), "accent", verts=20)
cyl(br + 0.0055, 0.04, (0, 0.565, bz), "body", verts=22, r2=br + 0.003)
cyl(br + 0.003, 0.012, (0, 0.591, bz), "body", verts=22, r2=br + 0.0055)
cyl(br + 0.006, 0.005, (0, 0.598, bz), "accent", verts=22)
cyl(br + 0.002, 0.003, (0, 0.6, bz), "glow", verts=18, bev=0.0)
# ponta da mira da frente a cobalto
ftop = top_z(0.598)
box((0.008, 0.012, 0.006), (0, 0.598, ftop - 0.002), "accent", bev=0.001)

# ---------------------------------------------------------------- peças que saem do contorno (como as skins de topo)
# A silhueta da Vandal continua a ler-se (carregador, cano, coronha), mas com ornamentos de cerâmica e ferro forjado.
def prism_yz(pts, x0, width, mat, bev=0.0012, segs=2):
    """perfil (y, z) extrudido em X, centrado em x0"""
    b = bmesh.new(); hw = width / 2
    a = [b.verts.new((x0 - hw, y, z)) for y, z in pts]; c = [b.verts.new((x0 + hw, y, z)) for y, z in pts]
    b.faces.new(a[::-1]); b.faces.new(c)
    for i in range(len(pts)):
        j = (i + 1) % len(pts); b.faces.new((a[i], a[j], c[j], c[i]))
    bmesh.ops.recalc_face_normals(b, faces=b.faces)
    bmesh.ops.triangulate(b, faces=[f for f in b.faces if len(f.verts) > 4])
    m = bpy.data.meshes.new("p"); b.to_mesh(m); b.free()
    ob = bpy.data.objects.new("p", m); bpy.context.scene.collection.objects.link(ob)
    if bev > 0:
        md = ob.modifiers.new("bev", "BEVEL"); md.width = bev; md.segments = segs; md.limit_method = "ANGLE"; md.angle_limit = math.radians(50)
    return add(ob, mat)
def tube(points, r, mat, res=3):
    cu = bpy.data.curves.new("t", "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = r; cu.bevel_resolution = res; cu.use_fill_caps = True
    sp = cu.splines.new("POLY"); sp.points.add(len(points) - 1)
    for i, q in enumerate(points): sp.points[i].co = (q[0], q[1], q[2], 1)
    ob = bpy.data.objects.new("t", cu); bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob; ob.select_set(True)
    bpy.ops.object.convert(target="MESH"); ob = bpy.context.view_layer.objects.active; ob.select_set(False)
    for pl in ob.data.polygons: pl.use_smooth = True
    return add(ob, mat)
def ribbon(path, w0, w1):
    """faixa com largura a afinar ao longo de um caminho (y, z): devolve o contorno"""
    out, inn = [], []
    for i, (y, z) in enumerate(path):
        a = path[max(0, i - 1)]; b2 = path[min(len(path) - 1, i + 1)]
        ty, tz = b2[0] - a[0], b2[1] - a[1]; L = math.hypot(ty, tz) or 1
        ny, nz = -tz / L, ty / L; w = (w0 + (w1 - w0) * i / (len(path) - 1)) / 2
        out.append((y + ny * w, z + nz * w)); inn.append((y - ny * w, z - nz * w))
    return out + inn[::-1]
def scroll(c, r0, t0, t1, k, n=40, sgn=1):
    """espiral (voluta) no plano YZ à volta de c"""
    pts = []
    for i in range(n + 1):
        t = t0 + (t1 - t0) * i / n; r = r0 * math.exp(-k * (t - t0))
        pts.append((c[0] + r * math.cos(sgn * t), c[1] + r * math.sin(sgn * t)))
    return pts

# 1) voluta barroca grande no topo de trás do recetor: sobe da tampa e enrola para trás sobre a coronha
#    (cerâmica com filete cobalto e ponto de luz no olho da voluta); fica atrás da mira, não tapa a vista
yt = -0.105; zt = top_z(yt)
path = [(yt + 0.05, zt - 0.008), (yt + 0.032, zt + 0.0), (yt + 0.014, zt + 0.013), (yt - 0.004, zt + 0.026)] + \
       scroll((yt - 0.032, zt + 0.028), 0.027, 0.0, 4.6, 0.25, n=48)
prism_yz(ribbon(path, 0.028, 0.009), 0.0, 0.018, "body", bev=0.0025)
for sx in (-1, 1):
    prism_yz(ribbon(path[2:], 0.009, 0.003), sx * 0.0085, 0.0025, "accent", bev=0.0007)
eye = (yt - 0.03 + 0.024 * math.exp(-0.27 * 4.6) * math.cos(4.6), zt + 0.026 + 0.024 * math.exp(-0.27 * 4.6) * math.sin(4.6))
cyl(0.0055, 0.021, (0, (yt - 0.032), zt + 0.028), "glow", axis="X", verts=16, bev=0.0)
# 2) cartela barroca em cada lado da coronha (contorno recortado a cobalto, que sai da coronha em cima e em
#    baixo), placa branca e o selo com luz por cima
cart = []
for i in range(48):
    t = i / 48 * 2 * math.pi; rr = 1 + 0.07 * math.cos(6 * t)
    cart.append((sy + 0.052 * rr * math.cos(t), sz + 0.036 * rr * math.sin(t)))
inner = [(sy + 0.038 * math.cos(i / 40 * 2 * math.pi), sz + 0.024 * math.sin(i / 40 * 2 * math.pi)) for i in range(40)]
for sx in (-1, 1):
    prism_yz(cart, sx * (xs + 0.0016), 0.0032, "accent", bev=0.0009)
    prism_yz(inner, sx * (xs + 0.0028), 0.0016, "body", bev=0.0006)
# 3) voluta no calcanhar da coronha (enrola para a frente por baixo)
yb = -0.39; zb = z_range(yb)[0]
heel = [(yb - 0.012, zb + 0.016), (yb - 0.004, zb - 0.002)] + scroll((yb + 0.022, zb - 0.01), 0.025, math.pi, math.pi + 4.2, 0.26, n=36, sgn=1)
prism_yz(ribbon(heel, 0.022, 0.007), 0.0, 0.022, "body", bev=0.002)
for sx in (-1, 1):
    prism_yz(ribbon(heel[1:], 0.005, 0.0018), sx * 0.0105, 0.0025, "accent", bev=0.0007)
# 4) ferro forjado: arame torcido em hélice à volta do cano e duas volutas em S por baixo do guarda-mão (à frente
#    da mão esquerda)
hel = []
for i in range(161):
    u = i / 160; y = 0.37 + 0.16 * u; a = u * 2 * math.pi * 6
    hel.append(((br + 0.0035) * math.cos(a), y, bz + (br + 0.0035) * math.sin(a)))
tube(hel, 0.0011, "metal", res=1)
gz = z_range(0.32)[0]
for sx in (-1, 1):
    x = sx * 0.011
    # suporte em S: sai da frente do guarda-mão, desce, enrola e sobe até ao cano
    s1 = [(0.3, gz + 0.006), (0.315, gz - 0.01), (0.332, gz - 0.022)] + scroll((0.354, gz - 0.022), 0.022, math.pi, math.pi + 4.6, 0.25, n=40, sgn=-1)
    tube([(x, y, z) for y, z in s1], 0.0032, "metal", res=2)
    s2 = [(0.36, bz - br - 0.002), (0.372, bz - br - 0.012)] + scroll((0.385, bz - br - 0.016), 0.012, math.pi * 0.9, math.pi * 0.9 + 4.0, 0.3, n=28, sgn=1)
    tube([(x, y, z) for y, z in s2], 0.002, "metal", res=2)
    for (yy, zz) in ((0.354, gz - 0.022), (0.385, bz - br - 0.016)):
        cyl(0.0035, 0.004, (x + sx * 0.0012, yy, zz), "accent", axis="X", verts=12, bev=0.0)   # rebites cobalto
# 5) boca em tulipa: seis pétalas de cerâmica abertas à volta da jarra, com a ponta cobalto
for k in range(6):
    a = k * math.pi / 3 + math.pi / 6
    pet = [(0.0, 0.0), (0.016, 0.006), (0.034, 0.014), (0.048, 0.017), (0.054, 0.012), (0.046, 0.005), (0.026, 0.001)]
    ob = prism_yz([(y, z) for y, z in pet], 0.0, 0.004, "body", bev=0.0008)
    tip = prism_yz([(0.04, 0.0155), (0.048, 0.0175), (0.054, 0.0123), (0.047, 0.0105)], 0.0, 0.0044, "accent", bev=0.0005)
    for o in (ob, tip):
        o.location = (0, 0.556, bz)
        o.rotation_euler = (0, a, 0)
        o.location.x += math.cos(a) * 0.0 
        # pétala nasce na superfície da jarra e abre para fora
        o.delta_location = (math.sin(a) * (br + 0.004), 0, math.cos(a) * (br + 0.004))

# ---------------------------------------------------------------- arestas redondas de cerâmica e exportar
for o in (gun, mag):
    md = o.modifiers.new("bev", "BEVEL"); md.width = 0.0016; md.segments = 2; md.limit_method = "ANGLE"
    md.angle_limit = math.radians(35); md.harden_normals = False
    for p in o.data.polygons: p.use_smooth = False
for o in [gun, mag] + parts:
    bpy.context.view_layer.objects.active = o
    for m in list(o.modifiers): bpy.ops.object.modifier_apply(modifier=m.name)
bpy.ops.object.select_all(action="DESELECT")
for o in [gun] + parts: o.select_set(True)
bpy.context.view_layer.objects.active = gun
bpy.ops.object.join()
gun = bpy.context.view_layer.objects.active; gun.name = "gun"; gun.data.name = "gun"
# zonas na mesma ordem nos dois objetos (o Godot pinta pelo nome do material)
for o in (gun, mag):
    names = [m.name for m in o.data.materials]
    for z in ZONES:
        if z not in names: o.data.materials.append(mats[z])
bpy.ops.object.select_all(action="SELECT")
bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", use_selection=False, export_apply=True, export_yup=True,
                          export_materials="EXPORT", export_normals=True)
tris = sum(len(p.vertices) - 2 for o in bpy.data.objects if o.type == "MESH" for p in o.data.polygons)
print(f"vanguard_azulejo: {tris} triângulos, carregador {len(mag.data.polygons)} faces -> {os.path.relpath(OUT)}")
