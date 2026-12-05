# Facas extra (desenho próprio): canivete borboleta (balisong) e karambit, em tamanho real, para o Blender (bpy).
# Mesma convenção das outras armas: lâmina para -Z, Y para cima, materiais = zonas da skin
# (body, accent, metal, grip, glow). Nós com nome para as animações:
#   borboleta: "safe" (cabo que fica na mão, pivô A) e "assy" (pivô A: lâmina + "bite" no pivô B com o outro cabo)
#   karambit: "ring_c" (centro do anel, onde a faca gira no dedo)
# Tudo é desenhado em coordenadas do jogo (x, y, z) e convertido para o Blender: (x, -z, y).
# Uso: python3 tools/knives_build.py art/weapons_raw   (depois: tools/weapons_smooth.py knife_butterfly knife_karambit)
import sys, os, math
import bpy, bmesh
from mathutils import Vector

OUT = sys.argv[-1]

def B(v): return Vector((v[0], -v[2], v[1]))

def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for z, c in [('body', (0.3, 0.32, 0.35)), ('accent', (0.7, 0.72, 0.75)), ('metal', (0.55, 0.57, 0.6)),
                 ('grip', (0.12, 0.12, 0.13)), ('glow', (0.6, 0.8, 1.0))]:
        m = bpy.data.materials.new(z); m.diffuse_color = (*c, 1)

def link(o):
    bpy.context.collection.objects.link(o); return o

def solid(name, pts, x0, x1, material, taper=None, bevel=0.0006):
    """Sólido a partir de um contorno (y, z) do jogo, entre x0 e x1; taper(i) afina a espessura (gume)."""
    bm = bmesh.new()
    xm = (x0 + x1) / 2; hw = (x1 - x0) / 2
    L = []; R = []
    for i, (y, z) in enumerate(pts):
        k = taper(i) if taper else 1.0
        L.append(bm.verts.new(B((xm - hw * k, y, z)))); R.append(bm.verts.new(B((xm + hw * k, y, z))))
    bm.faces.new(L[::-1]); bm.faces.new(R)
    for i in range(len(pts)):
        j = (i + 1) % len(pts); bm.faces.new((L[i], L[j], R[j], R[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = link(bpy.data.objects.new(name, me)); o.data.materials.append(bpy.data.materials[material])
    if bevel > 0:
        b = o.modifiers.new('bev', 'BEVEL'); b.width = bevel; b.segments = 2; b.limit_method = 'ANGLE'; b.angle_limit = math.radians(35)
    return o

def box(name, c, s, material, bevel=0.0005):
    bpy.ops.mesh.primitive_cube_add(size=1, location=B(c))
    o = bpy.context.active_object; o.name = name; o.scale = (s[0], s[2], s[1])
    bpy.ops.object.transform_apply(scale=True)
    o.data.materials.append(bpy.data.materials[material])
    if bevel > 0: b = o.modifiers.new('bev', 'BEVEL'); b.width = bevel; b.segments = 2
    return o

def pin(name, c, r, length, material):
    bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=r, depth=length, location=B(c), rotation=(0, math.pi / 2, 0))
    o = bpy.context.active_object; o.name = name; o.data.materials.append(bpy.data.materials[material]); return o

def empty(name, c):
    o = link(bpy.data.objects.new(name, None)); o.location = B(c); return o

def attach(child, parent):
    bpy.context.view_layer.update()
    mw = child.matrix_world.copy()
    child.parent = parent
    child.matrix_world = mw

def export(path, drop=()):
    bpy.context.view_layer.update()
    for o in list(bpy.data.objects):
        if o.type == 'MESH' and o.modifiers:
            bpy.context.view_layer.objects.active = o
            for m in list(o.modifiers): bpy.ops.object.modifier_apply(modifier=m.name)
    for o in drop: bpy.data.objects.remove(o, do_unlink=True)
    bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', export_yup=True)
    print('ok', path)

# ------------------------------------------------------------------ canivete borboleta
# Desenho próprio: lâmina de ponta recortada com rebaixo (fuller) dourado, gume com chanfro polido e dorso com dentes;
# cada cabo é um canal de duas placas, a de fora vazada em três janelas que deixam ver os separadores de ouro; pinos
# com cabeça hexagonal, fecho de gancho e um losango de ouro no centro. Zonas: body (placas), accent (ouro/gume),
# metal (lâmina), grip (reserva), glow (fendas de luz). A placa de dentro e a tampa do fundo levam ouro (accent).
def smooth(t): t = max(0.0, min(1.0, t)); return t * t * (3 - 2 * t)

def blade_mesh():
    ZT = -0.1185            # ponta
    Z0 = 0.013              # fim da espiga
    N = 44
    rows_v = [0.0, 0.06, 0.14, 0.22, 0.30, 0.38, 0.46, 0.82, 1.0]
    def spine(z):
        if z >= -0.066: return 0.0118
        u = min(1.0, (-0.066 - z) / (-0.066 - ZT))
        return 0.0118 - (0.0118 - 0.0026) * (u ** 1.7)
    def edge(z):
        if z >= -0.032: return -0.0118
        u = min(1.0, (-0.032 - z) / (-0.032 - ZT))
        return -0.0118 + (0.0144) * (u ** 2.3)
    bm = bmesh.new()
    mats = ['metal', 'accent']
    S = []   # S[i][j] = (vertex -x, vertex +x)
    zs = [Z0 + (ZT - Z0) * (i / N) ** 0.9 for i in range(N + 1)]
    for i, z in enumerate(zs):
        ys, ye = spine(z), edge(z)
        u_tip = smooth((-0.07 - z) / (0.0485))
        h = 0.0016 * (1.0 - 0.9 * u_tip ** 1.4)
        if i == N: h = 0.0
        sw = smooth((-0.066 - z) / 0.012)             # rebaixo do dorso (falso gume) perto da ponta
        gd = 0.0 if not (-0.088 < z < -0.006) else 0.45 * smooth((z + 0.088) / 0.014 * -1.0 + 1.0) * smooth((-0.006 - z) / 0.012)
        # fuller: some nas duas pontas
        gd = 0.5 * smooth((-0.006 - z) / 0.012) * smooth((z + 0.092) / 0.016)
        th = [h * (1 - 0.7 * sw), h * (1 - 0.45 * sw), h, h * (1 - gd), h * (1 - gd), h, h, h * 0.34, 0.0]
        th[1] = h * (1 - 0.7 * sw * 0.3) if sw > 0 else h
        row = []
        for j, v in enumerate(rows_v):
            y = ys + (ye - ys) * v
            if th[j] == 0.0:
                a = bm.verts.new(B((0.0, y, z))); row.append((a, a))
            else:
                row.append((bm.verts.new(B((-th[j], y, z))), bm.verts.new(B((th[j], y, z)))))
        S.append(row)
    def face(vs, mi):
        try:
            f = bm.faces.new(vs); f.material_index = mi
        except ValueError: pass
    for i in range(N):
        for j in range(len(rows_v) - 1):
            gold = (j == 7) or (2 <= j <= 3 and -0.092 < zs[i] < -0.004)
            mi = 1 if gold else 0
            a0, a1 = S[i][j], S[i][j + 1]; b0, b1 = S[i + 1][j], S[i + 1][j + 1]
            face([a0[1], a1[1], b1[1], b0[1]], mi)          # lado +x
            face([a0[0], b0[0], b1[0], a1[0]], mi)          # lado -x
        a, b = S[i][0], S[i + 1][0]
        face([a[0], a[1], b[1], b[0]], 0)                   # dorso
    cap = [S[0][j][0] for j in range(len(rows_v))] + [S[0][j][1] for j in range(len(rows_v) - 1, -1, -1)]
    cap = [v for k, v in enumerate(cap) if k == 0 or v != cap[k - 1]]
    face(cap, 0)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new('blade'); bm.to_mesh(me); bm.free()
    for m in mats: me.materials.append(bpy.data.materials[m])
    o = link(bpy.data.objects.new('blade', me))
    return o

def rounded_slot(cy, cz, w, l, n=10):
    """Janela em forma de pastilha (contorno y, z)."""
    pts = []; r = w / 2; zs0 = cz - (l / 2 - r); zs1 = cz + (l / 2 - r)
    for k in range(n + 1):
        a = math.pi * k / n
        pts.append((cy + r * math.cos(a), zs1 + r * math.sin(a)))
    for k in range(n + 1):
        a = math.pi + math.pi * k / n
        pts.append((cy + r * math.cos(a), zs0 + r * math.sin(a)))
    return pts

def handle_outline():
    pts = []; r = 0.0108; c = 0.0065
    for k in range(13):                      # base redonda à volta do pivô
        t = -math.pi / 2 + math.pi * k / 12
        pts.append((r * math.sin(t), c - r * math.cos(t)))
    pts += [(0.0111, 0.03), (0.0114, 0.09), (0.0112, 0.123), (0.0092, 0.1335), (-0.0092, 0.1335), (-0.0112, 0.123), (-0.0114, 0.09), (-0.0111, 0.03)]
    return pts

def hexhead(name, c, r, depth, material):
    bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=r, depth=depth, location=B(c), rotation=(0, math.pi / 2, 0))
    o = bpy.context.active_object; o.name = name; o.data.materials.append(bpy.data.materials[material])
    b = o.modifiers.new('bev', 'BEVEL'); b.width = 0.0002; b.segments = 1
    return o

def diamond(name, c, hy, hz, x0, x1, material):
    pts = [(c[1] + hy, c[2]), (c[1], c[2] + hz), (c[1] - hy, c[2]), (c[1], c[2] - hz)]
    return solid(name, pts, x0, x1, material, None, 0.0003)

reset()
root = empty('knife', (0, 0, 0))
PA = (0, 0.0055, 0.006); PB = (0, -0.0055, 0.006)
safe = empty('safe', PA); assy = empty('assy', PA); bite = empty('bite', PB)
attach(safe, root); attach(assy, root); attach(bite, assy)
attach(blade_mesh(), assy)
# dentes de ouro no dorso da lâmina (jimping)
for k in range(9):
    attach(box('jimp%d' % k, (0.0, 0.0121, -0.004 - k * 0.0042), (0.0022, 0.0012, 0.0016), 'accent', 0.0002), assy)
# pinos da espiga (ouro) entre as placas
attach(pin('tang_a', (0.0, 0.0055, 0.006), 0.0019, 0.0075, 'accent'), assy)
ol = handle_outline()
cutters = []
side_cfg = [('safe', safe, -1, 0.0055), ('bite', bite, 1, -0.0055)]
for nm, piv, sx, py in side_cfg:
    xo0, xo1 = (0.0062, 0.0097) if sx > 0 else (-0.0097, -0.0062)     # placa de fora
    xi0, xi1 = (0.0019, 0.0038) if sx > 0 else (-0.0038, -0.0019)     # placa de dentro
    xm = (xo0 + xo1) / 2
    outer = solid(nm + '_outer', ol, xo0, xo1, 'body', None, 0.0007)
    # janelas (pastilhas) na placa de fora
    for k, zc in enumerate((0.042, 0.075, 0.108)):
        cut = solid('cut%d' % k, rounded_slot(0.0, zc, 0.0082, 0.0235), xo0 - 0.002, xo1 + 0.002, 'body', None, 0.0)
        md = outer.modifiers.new('bool%d' % k, 'BOOLEAN'); md.operation = 'DIFFERENCE'; md.object = cut; md.solver = 'EXACT'
        cutters.append(cut)
    attach(outer, piv)
    attach(solid(nm + '_inner', ol, xi0, xi1, 'accent', None, 0.0004), piv)
    # separadores de ouro entre as placas (vêem-se pelas janelas) e barra de fecho no fundo
    for k, zc in enumerate((0.030, 0.058, 0.0915, 0.1235)):
        attach(pin(nm + '_sp%d' % k, ((xo0 + xi1) / 2, 0.0, zc), 0.0021, xo0 - xi1 + 0.0004, 'accent'), piv)
    # filetes de ouro ao longo das placas e losango ao centro do topo
    fa = (xo1 - 0.0004, xo1 + 0.0008) if sx > 0 else (xo0 - 0.0008, xo0 + 0.0004)
    for fn, sg in (('_filet_a', 1), ('_filet_b', -1)):
        attach(solid(nm + fn, [(sg * 0.0098, 0.024), (sg * 0.0098, 0.126), (sg * 0.0090, 0.1275), (sg * 0.0090, 0.022)], fa[0], fa[1], 'accent', None, 0.0002), piv)
    xe0, xe1 = (xo1 - 0.0004, xo1 + 0.0009) if sx > 0 else (xo0 - 0.0009, xo0 + 0.0004)
    attach(diamond(nm + '_dia', (0, 0.0, 0.0215), 0.0058, 0.0092, xe0, xe1, 'accent'), piv)
    attach(diamond(nm + '_dia2', (0, 0.0, 0.0215), 0.0034, 0.0056, xe0 - 0.0002 if sx < 0 else xe0, xe1 + 0.0003 if sx > 0 else xe1, 'body'), piv)
    # tampa de ouro no fundo do cabo (abraça as duas placas)
    attach(solid(nm + '_cap', [(-0.0103, 0.1262), (0.0103, 0.1262), (0.0094, 0.1338), (-0.0094, 0.1338)], min(xi0, xo0) - 0.0003, max(xo1, xi1) + 0.0003, 'accent', None, 0.0004), piv)
    # pino de pivô com cabeça hexagonal por fora e por dentro
    hx = xo1 + 0.0012 if sx > 0 else xo0 - 0.0012
    attach(pin(nm + '_pin', (xm, py, 0.006), 0.0021, 0.0156, 'accent'), piv)
    attach(hexhead(nm + '_hex', (hx, py, 0.006), 0.0036, 0.0016, 'accent'), piv)
    # fendas de luz entre as janelas
    for k, zc in enumerate((0.0585, 0.0915)):
        attach(box(nm + '_slit%d' % k, ((xo0 + xo1) / 2, 0.0, zc), (abs(xo1 - xo0) - 0.0006, 0.0022, 0.0016), 'glow', 0.0002), piv)
# fecho de gancho (ouro) no cabo que morde: pivô perto do fundo
attach(solid('latch', [(0.0042, 0.1018), (0.0058, 0.1062), (0.0058, 0.1366), (-0.0058, 0.1366), (-0.0058, 0.1068), (-0.0042, 0.1018), (-0.0028, 0.1048), (0.0, 0.1065), (0.0028, 0.1048)],
             0.0099, 0.0111, 'accent', None, 0.0003), bite)
attach(hexhead('latch_hex', (0.0121, 0.0, 0.1055), 0.0024, 0.0012, 'accent'), bite)
attach(empty('grip_r', (0, 0, 0.065)), root)
export(os.path.join(OUT, 'knife_butterfly.glb'), drop=cutters)

# ------------------------------------------------------------------ karambit
reset()
root = empty('knife', (0, 0, 0))
# cabo na vertical, anel em cima (indicador), lâmina em garra a sair por baixo e a curvar para a frente
hp = [(0.05, 0.0095), (0.052, -0.004), (0.03, -0.0105), (0.0, -0.0085), (-0.03, -0.011), (-0.052, -0.006),
      (-0.054, 0.004), (-0.03, 0.0115), (0.0, 0.0125), (0.03, 0.011)]
attach(solid('handle', hp, -0.0068, 0.0068, 'body', None, 0.0012), root)
for sx in (-1, 1):
    attach(solid('scale%d' % (sx + 1), [(0.044, 0.0075), (0.046, -0.003), (0.0, -0.007), (-0.046, -0.005), (-0.048, 0.003), (0.0, 0.0098)],
                 sx * 0.0068 - 0.0007, sx * 0.0068 + 0.0007, 'grip', None, 0.0004), root)
for k in range(3):
    attach(box('slot%d' % k, (0.0, 0.03 - k * 0.028, 0.001), (0.0152, 0.013, 0.0095), 'glow', 0.0003), root)
bpy.ops.mesh.primitive_torus_add(major_radius=0.0155, minor_radius=0.0046, major_segments=28, minor_segments=10,
                                 location=B((0, 0.07, 0.0)), rotation=(0, math.pi / 2, 0))
ring = bpy.context.active_object; ring.name = 'ring'; ring.data.materials.append(bpy.data.materials['accent']); attach(ring, root)
attach(empty('ring_c', (0, 0.07, 0.0)), root)
# garra: arco com centro à frente do cabo; largura vai a zero na ponta; gume na curva de dentro
C = (-0.052, -0.05); R = 0.052; PH = math.radians(84); N = 14
def wid(u): return 0.019 * (1 - u) ** 0.75 + 0.0006
outer = []; inner = []
for i in range(N + 1):
    u = i / N; a = PH * u; r = R + wid(u) / 2
    outer.append((C[1] - r * math.sin(a), C[0] + r * math.cos(a)))
for i in range(N, -1, -1):
    u = i / N; a = PH * u; r = R - wid(u) / 2
    inner.append((C[1] - r * math.sin(a), C[0] + r * math.cos(a)))
pts = outer + inner[1:]
attach(solid('blade', pts, -0.0021, 0.0021, 'metal', lambda i: 1.0 if i <= N else 0.25), root)
# fio claro ao longo do gume
fio_o = []; fio_i = []
for i in range(1, N):
    u = i / N; a = PH * u
    fio_o.append((C[1] - (R - wid(u) / 2 + 0.0026) * math.sin(a), C[0] + (R - wid(u) / 2 + 0.0026) * math.cos(a)))
    fio_i.append((C[1] - (R - wid(u) / 2 + 0.0003) * math.sin(a), C[0] + (R - wid(u) / 2 + 0.0003) * math.cos(a)))
attach(solid('bevel', fio_o + fio_i[::-1], -0.0009, 0.0009, 'accent', None, 0.0), root)
attach(empty('grip_r', (0, 0.0, 0.0)), root)
export(os.path.join(OUT, 'knife_karambit.glb'))
