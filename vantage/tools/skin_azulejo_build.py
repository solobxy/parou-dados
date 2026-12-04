#!/usr/bin/env python3
"""Vandal da coleção «Azulejo» (desenho original): modelo próprio da skin, game/assets/weapons/vanguard_azulejo.glb (via art/weapons_raw e tools/weapons_smooth.py).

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
SRC = os.path.join(HERE, "..", "art", "weapons_raw", "vanguard.glb")
OUT = os.path.join(HERE, "..", "art", "weapons_raw", "vanguard_azulejo.glb")   # depois: tools/weapons_smooth.py vanguard_azulejo
ZONES = ["body", "accent", "metal", "grip", "glow", "tile", "trim"]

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
        md = ob.modifiers.new("bev", "BEVEL"); md.width = bev; md.segments = 1; md.limit_method = "ANGLE"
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
        md = ob.modifiers.new("bev", "BEVEL"); md.width = bev; md.segments = 1; md.limit_method = "ANGLE"
    return add(ob, mat)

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
        md = ob.modifiers.new("bev", "BEVEL"); md.width = bev; md.segments = 1; md.limit_method = "ANGLE"; md.angle_limit = math.radians(50)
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


# cumeeira de telhas sobre a tampa (cobalto e branco alternados)
y0, y1 = -0.11, 0.1
n = 7
for i in range(n):
    y = y0 + (i + 0.5) * (y1 - y0) / n
    top = top_z(y)
    hw = side_x(y, top - 0.004) or 0.012
    cyl(min(0.0095, hw * 0.75), (y1 - y0) / n * 0.96, (0, y, top - 0.0055), "accent" if i % 2 == 0 else "body", verts=16, r2=min(0.008, hw * 0.62))
# ---------------------------------------------------------------- relevo (molduras, recortes, roseta, cordas)
# Perfil medido por raios (mm, coordenadas do Blender): coronha de lado em x≈12,5, topo de -26 (y=-0,38) a -6 (y=-0,14) e
# fundo de -142 a -60; recetor em x≈15,2 entre z -48 e -10; guarda-mão em x≈16,2 entre z -38 e 2.
hi_parts = []          # só para cozer o mapa de normais (corda torcida sobre as molduras)
def frame_path(pts, closed=True, step=0.005):
    """reamostra um caminho (y, z) a passo fixo"""
    out = []; P = pts + ([pts[0]] if closed else [])
    for i in range(len(P) - 1):
        (y0, z0), (y1, z1) = P[i], P[i + 1]
        n = max(1, int(math.hypot(y1 - y0, z1 - z0) / step))
        out += [(y0 + (y1 - y0) * t / n, z0 + (z1 - z0) * t / n) for t in range(n)]
    if not closed: out.append(P[-1])
    return out
def rounded_poly(pts, r=0.006, k=5):
    """arredonda os cantos de um polígono (y, z)"""
    out = []
    for i in range(len(pts)):
        p0, p1, p2 = Vector(pts[i - 1]), Vector(pts[i]), Vector(pts[(i + 1) % len(pts)])
        a = (p0 - p1); b = (p2 - p1); la, lb = a.length, b.length
        rr = min(r, la / 2.2, lb / 2.2); a.normalize(); b.normalize()
        s0 = p1 + a * rr; s1 = p1 + b * rr
        for t in range(k + 1):
            u = t / k; q = (1 - u) ** 2 * s0 + 2 * (1 - u) * u * p1 + u ** 2 * s1
            out.append((q.x, q.y))
    return out
def surf_x(y, z, fallback):
    """x da superfície lateral (lado +) nesse ponto, medido por raio; se não acertar perto, usa o valor dado"""
    x = side_x(y, z)
    return x if (x is not None and abs(x - fallback) < 0.008) else fallback
def strip(path, xs, sx, w, h, mat, closed=True):
    """moldura em relevo: faixa de secção retangular (largura w, altura h) colada à superfície lateral (medida)"""
    bm2 = bmesh.new(); rows = []
    n = len(path)
    for i, (y, z) in enumerate(path):
        xl = surf_x(y, z, xs)
        a = path[(i - 1) % n] if closed or i > 0 else path[i]; c = path[(i + 1) % n] if closed or i < n - 1 else path[i]
        ty, tz = c[0] - a[0], c[1] - a[1]; L = math.hypot(ty, tz) or 1; by, bz = -tz / L * w / 2, ty / L * w / 2
        x0 = sx * (xl - 0.0004); x1 = sx * (xl + h)
        rows.append([bm2.verts.new((x0, y + by, z + bz)), bm2.verts.new((x1, y + by, z + bz)),
                     bm2.verts.new((x1, y - by, z - bz)), bm2.verts.new((x0, y - by, z - bz))])
    for i in range(n if closed else n - 1):
        r0, r1 = rows[i], rows[(i + 1) % n]
        for k in range(3):
            f = (r0[k], r1[k], r1[k + 1], r0[k + 1])
            bm2.faces.new(f if sx > 0 else f[::-1])
    bmesh.ops.recalc_face_normals(bm2, faces=bm2.faces)
    m = bpy.data.meshes.new("s"); bm2.to_mesh(m); bm2.free()
    ob = bpy.data.objects.new("s", m); bpy.context.scene.collection.objects.link(ob)
    return add(ob, mat)
def rope_strands(path, xs, sx, r=0.0012, hr=0.0014, lift=0.001, pitch=0.008, closed=True, target=None):
    """corda de 3 fios torcidos ao longo do caminho, sobre a superfície (x = xs)"""
    n = len(path); s_acc = 0.0; strands = [[], [], []]
    for i, (y, z) in enumerate(path):
        if i: s_acc += math.hypot(y - path[i - 1][0], z - path[i - 1][1])
        a = path[(i - 1) % n] if closed or i > 0 else path[i]; c = path[(i + 1) % n] if closed or i < n - 1 else path[i]
        ty, tz = c[0] - a[0], c[1] - a[1]; L = math.hypot(ty, tz) or 1; by, bz = -tz / L, ty / L
        xl = surf_x(y, z, xs)
        for k in range(3):
            th = s_acc / pitch * 2 * math.pi + k * 2 * math.pi / 3
            ox = sx * (xl + lift + hr * math.cos(th)); oy = y + by * hr * math.sin(th); oz = z + bz * hr * math.sin(th)
            strands[k].append((ox, oy, oz))
    obs = []
    for st in strands:
        if closed: st = st + [st[0]]
        t = tube(st, r, "trim", res=1)
        parts.remove(t); obs.append(t)
    (target if target is not None else hi_parts).extend(obs)
    return obs
def side_frame(poly, xs, mat, w=0.0046, h=0.0022, rope=True):
    path = frame_path(rounded_poly(poly), step=0.005)
    for sx in (-1, 1):
        o = strip(path, xs, sx, w, h, mat)
        if rope:
            hp = frame_path(rounded_poly(poly), step=0.0012)
            for t in rope_strands(hp, xs, sx, lift=0.001 + h * 0.35): t.data.materials.clear(); t.data.materials.append(mats[mat])

# molduras: recetor (cobalto sobre azulejo branco), guarda-mão (branco sobre o banho cobalto), coronha (cobalto)
side_frame([(-0.098, -0.012), (0.122, -0.012), (0.122, -0.045), (-0.098, -0.045)], 0.0152, "accent")
side_frame([(0.168, 0.0), (0.372, 0.0), (0.372, -0.036), (0.168, -0.036)], 0.0162, "trim")
# guarda-mão de cima (por cima do cano de gás): moldura branca também
side_frame([(0.2, 0.034), (0.37, 0.034), (0.37, 0.012), (0.2, 0.012)], 0.0115, "trim", w=0.0036, h=0.0018)
def stock_top(y): return -0.026 + (y + 0.38) * (0.020 / 0.24)
def stock_bot(y): return -0.142 + (y + 0.38) * (0.082 / 0.24)
st_poly = [(-0.366, stock_top(-0.366) - 0.009), (-0.158, stock_top(-0.158) - 0.008), (-0.158, stock_bot(-0.158) + 0.009), (-0.366, stock_bot(-0.366) + 0.011)]
side_frame(st_poly, 0.0125, "accent")
# recortes em arco que atravessam a coronha (paredes interiores com luz cobalto), com moldura em relevo à volta
def arch(yc, zb, zt, w, k=10):
    pts = [(yc + w / 2, zb), (yc + w / 2, zt - w / 2)]
    for i in range(1, k):
        a = math.pi * i / k; pts.append((yc + math.cos(a) * w / 2, zt - w / 2 + math.sin(a) * w / 2))
    pts += [(yc - w / 2, zt - w / 2), (yc - w / 2, zb)]
    return pts
windows = []
for yc in (-0.327, -0.262):
    zb, zt = stock_bot(yc) + 0.02, stock_top(yc) - 0.02
    windows.append(arch(yc, zb, zt, 0.026))
for wpts in windows:
    cut = prism_yz(wpts, 0.0, 0.06, "glow", bev=0.0); parts.remove(cut)
    md = gun.modifiers.new("cut", "BOOLEAN"); md.operation = "DIFFERENCE"; md.solver = "EXACT"; md.object = cut
    md.material_mode = "TRANSFER"
    bpy.context.view_layer.objects.active = gun; bpy.ops.object.modifier_apply(modifier=md.name)
    bpy.data.objects.remove(cut, do_unlink=True)
    for sx in (-1, 1):
        ring = [(y, z) for y, z in rounded_poly([(p[0] + (0.003 if p[0] > sum(q[0] for q in wpts) / len(wpts) else -0.003), p[1] + (0.003 if p[1] > sum(q[1] for q in wpts) / len(wpts) else -0.003)) for p in wpts], r=0.002, k=2)]
    side_frame(ring, 0.0125, "accent", w=0.0028, h=0.0014)
BVH = BVHTree.FromObject(gun, bpy.context.evaluated_depsgraph_get())
# roseta esculpida em relevo na frente da coronha (os dois lados): 8 pétalas brancas, 8 cobalto por dentro, miolo aceso
def petal_obj(cx, sx, yc, zc, ang, d, L, W, H, mat):
    bm2 = bmesh.new(); bmesh.ops.create_uvsphere(bm2, u_segments=10, v_segments=6, radius=1.0)
    for v in bm2.verts:
        v.co = Vector((v.co.z * H, v.co.x * L, v.co.y * W))
    m = bpy.data.meshes.new("pt"); bm2.to_mesh(m); bm2.free()
    for p in m.polygons: p.use_smooth = True
    ob = bpy.data.objects.new("pt", m); bpy.context.scene.collection.objects.link(ob)
    ob.rotation_euler = (ang, 0, 0)
    ob.location = (sx * cx, yc + math.cos(ang) * d, zc + math.sin(ang) * d)
    return add(ob, mat)
ry, rz = -0.19, (stock_top(-0.19) + stock_bot(-0.19)) / 2
rx = surf_x(ry, rz, 0.0125)
for sx in (-1, 1):
    for k in range(8):
        a = k * math.pi / 4
        petal_obj(rx + 0.0002, sx, ry, rz, a, 0.0085, 0.0075, 0.0034, 0.0026, "trim")
        petal_obj(rx + 0.0008, sx, ry, rz, a + math.pi / 8, 0.0062, 0.0042, 0.0019, 0.0024, "accent")
    cyl(0.0042, 0.0062, (sx * rx, ry, rz), "glow", axis="X", verts=18, bev=0.0)
    ringp = [(ry + 0.0175 * math.cos(t / 40 * 2 * math.pi), rz + 0.0175 * math.sin(t / 40 * 2 * math.pi)) for t in range(40)]
    o = strip(frame_path(ringp, step=0.003), rx, sx, 0.0026, 0.0014, "accent")
# cordas enroladas no guarda-mão (à frente e atrás da mão esquerda) e na boca do cano: 3 fios torcidos a sério
def wrap_loop(y, r_out=0.0018, n=36, zc=None):
    if zc is None: zc = sum(z_range(y)) / 2
    pts = []
    for i in range(n):
        a = i / n * 2 * math.pi
        d = Vector((0, 0, 0)); o = Vector((math.cos(a) * 0.2, y, zc + math.sin(a) * 0.2))
        h = BVH.ray_cast(o, (Vector((0, y, zc)) - o).normalized())
        if h[0] is None: continue
        q = h[0] + (o - Vector((0, y, zc))).normalized() * r_out
        pts.append((q.x, q.y, q.z))
    return pts
def rope3(loop3, r=0.0011, hr=0.0012, pitch=0.008, mat="trim"):
    n = len(loop3); s_acc = 0.0; strands = [[], [], []]
    for i in range(n):
        p = Vector(loop3[i]); c = Vector(loop3[(i + 1) % n]); a = Vector(loop3[i - 1])
        if i: s_acc += (p - a).length
        T = (c - a).normalized(); N = Vector((p.x, 0, p.z - sum(q[2] for q in loop3) / n)).normalized(); B = T.cross(N)
        for k in range(3):
            th = s_acc / pitch * 2 * math.pi + k * 2 * math.pi / 3
            q = p + (N * math.cos(th) + B * math.sin(th)) * hr
            strands[k].append((q.x, q.y, q.z))
    for st in strands: tube(st + [st[0]], r, mat, res=0)
for wy in (0.18, 0.352):
    rope3(wrap_loop(wy, zc=-0.016))
# corda à volta da boca em jarra
rope3(wrap_loop(0.553, r_out=0.0016, n=28, zc=sum(z_range(0.5)) / 2), r=0.0011, hr=0.0012, pitch=0.007)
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
# Regras (Riot, «The Craft and Fantasy of VALORANT Weapon Skins» e entrevista da Glitchpop): a silhueta tem de ser
# a da arma base na 1.ª e na 3.ª pessoa e ocupar o mesmo espaço no ecrã; cada peça acrescentada tem uma função;
# poucos traços marcantes espalhados pela arma; um degradê simples da frente para trás. Por isso não há enfeites
# soltos (a voluta, o ferro forjado e as pétalas saíram na v19): a frente leva o «banho» de vidrado cobalto (no
# shader) e as peças novas têm função: o selo do oleiro na coronha (a marca de quem fez, como nas costas dos
# azulejos) e o indicador de munição aceso no carregador.
# indicador de munição: um filete de luz ao longo da frente do carregador, nos dois lados (vai com o carregador)
MB = BVHTree.FromObject(mag, bpy.context.evaluated_depsgraph_get())
def mag_front(z):
    h = MB.ray_cast(Vector((0, 0.5, z)), Vector((0, -1, 0)))
    return h[0].y if h[0] is not None else None
def mag_side(y, z):
    h = MB.ray_cast(Vector((0.2, y, z)), Vector((-1, 0, 0)))
    return h[0].x if h[0] is not None else None
mag_parts = []
for sx in (-1, 1):
    pts = []
    for k in range(18):
        z = -0.075 - k * 0.009
        fy = mag_front(z)
        if fy is None: continue
        x = mag_side(fy - 0.009, z)
        if x is None: continue
        pts.append((sx * (abs(x) + 0.0006), fy - 0.009, z))
    if len(pts) > 3:
        t = tube(pts, 0.0013, "glow", res=1); parts.remove(t); mag_parts.append(t)
# ---------------------------------------------------------------- aplicar e exportar (o chanfro geral e o mapa de normais
# vêm depois, em tools/weapons_smooth.py, igual às outras armas)
for o in parts + mag_parts:
    bpy.context.view_layer.objects.active = o
    for m in list(o.modifiers): bpy.ops.object.modifier_apply(modifier=m.name)
if mag_parts:
    bpy.ops.object.select_all(action="DESELECT")
    for o in [mag] + mag_parts: o.select_set(True)
    bpy.context.view_layer.objects.active = mag
    bpy.ops.object.join()
    mag = bpy.context.view_layer.objects.active; mag.name = "mag"; mag.data.name = "mag"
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
# a corda torcida das molduras vai para um ficheiro à parte: só serve para cozer o mapa de normais
OUT_HI = OUT.replace(".glb", "_hi.glb")
bpy.ops.object.select_all(action="DESELECT")
for o in hi_parts: o.select_set(True)
bpy.context.view_layer.objects.active = hi_parts[0]
bpy.ops.object.join()
hi = bpy.context.view_layer.objects.active; hi.name = "hi"
bpy.ops.export_scene.gltf(filepath=OUT_HI, export_format="GLB", use_selection=True, export_apply=True, export_yup=True,
                          export_materials="NONE", export_normals=True)
bpy.data.objects.remove(hi, do_unlink=True)
bpy.ops.object.select_all(action="SELECT")
bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", use_selection=False, export_apply=True, export_yup=True,
                          export_materials="EXPORT", export_normals=True)
tris = sum(len(p.vertices) - 2 for o in bpy.data.objects if o.type == "MESH" for p in o.data.polygons)
print(f"vanguard_azulejo: {tris} triângulos, carregador {len(mag.data.polygons)} faces -> {os.path.relpath(OUT)}")
