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

def export(path):
    bpy.context.view_layer.update()
    for o in bpy.data.objects:
        if o.type == 'MESH' and o.modifiers:
            bpy.context.view_layer.objects.active = o
            for m in list(o.modifiers): bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', export_yup=True)
    print('ok', path)

# ------------------------------------------------------------------ canivete borboleta
reset()
root = empty('knife', (0, 0, 0))
PA = (0, 0.0055, 0.006); PB = (0, -0.0055, 0.006)
safe = empty('safe', PA); assy = empty('assy', PA); bite = empty('bite', PB)
attach(safe, root); attach(assy, root); attach(bite, assy)
# lâmina com ponta recortada, gume em baixo, mais fina no gume
blade_pts = [(0.0115, 0.013), (0.0118, -0.07), (0.0088, -0.096), (0.0035, -0.116), (-0.002, -0.109), (-0.0095, -0.084),
             (-0.0118, -0.036), (-0.0115, 0.013)]
attach(solid('blade', blade_pts, -0.0016, 0.0016, 'metal', lambda i: 0.22 if i in (3, 4, 5, 6) else 1.0), assy)
attach(solid('bevel', [(-0.0117, -0.036), (-0.0094, -0.084), (-0.0019, -0.1085), (-0.0033, -0.1035), (-0.0081, -0.081), (-0.0099, -0.036)],
             -0.0011, 0.0011, 'accent', None, 0.0), assy)
hp = [(0.011, 0.0), (0.011, 0.128), (0.0085, 0.134), (-0.0085, 0.134), (-0.011, 0.128), (-0.011, 0.0)]
for nm, piv, x0, x1, py in [('safe', safe, -0.0095, -0.0017, 0.0055), ('bite', bite, 0.0017, 0.0095, -0.0055)]:
    attach(solid(nm + '_shell', hp, x0, x1, 'body', None, 0.0009), piv)
    for k in range(3):
        attach(box(nm + '_win%d' % k, ((x0 + x1) / 2, 0.0, 0.039 + k * 0.032), (abs(x1 - x0) + 0.0006, 0.012, 0.02), 'glow', 0.0003), piv)
    attach(pin(nm + '_pin', ((x0 + x1) / 2, py, 0.006), 0.0022, abs(x1 - x0) + 0.0012, 'accent'), piv)
    attach(pin(nm + '_pin2', ((x0 + x1) / 2, 0.0, 0.124), 0.0018, abs(x1 - x0) + 0.0008, 'accent'), piv)
attach(box('latch', (0.0056, 0.0, 0.1365), (0.0034, 0.016, 0.009), 'accent', 0.0004), bite)
attach(empty('grip_r', (0, 0, 0.065)), root)
export(os.path.join(OUT, 'knife_butterfly.glb'))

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
