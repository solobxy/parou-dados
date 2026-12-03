#!/usr/bin/env python3
"""TURF custom props modelled in Blender (bpy): grow equipment, cannabis plant, crypto miners, safe,
melee weapons, shop fittings, casino tables... Exported to game/assets/props/<name>.glb.

Conventions: metres, Blender Z up, front faces -Y (becomes +Z in Godot), origin at bottom centre.
Colours are vertex colours on one shared "VC" material; glass, chrome and lights get their own materials.
Usage: python3 tools/model_assets.py [names...]
"""
import os, sys, math, random
import bpy, bmesh, mathutils
from mathutils import Vector, Matrix

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'game', 'assets', 'props')
R = random.Random(7)
PARTS = []

def srgb(h):
    h = h.lstrip('#')
    if len(h) == 3: h = ''.join(ch * 2 for ch in h)
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple((x / 12.92) if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c) + (1.0,)

def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    PARTS.clear()
    _mats.clear()

_mats = {}
def special(kind):
    """glass / chrome / emissive materials (not vertex coloured)."""
    if kind in _mats: return _mats[kind]
    m = bpy.data.materials.new(kind); m.use_nodes = True
    b = [n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'][0]
    if kind == 'glass':
        b.inputs['Base Color'].default_value = (0.75, 0.85, 0.9, 1); b.inputs['Roughness'].default_value = 0.05
        b.inputs['Alpha'].default_value = 0.28; m.blend_method = 'BLEND' if hasattr(m, 'blend_method') else None
        try: m.surface_render_method = 'BLENDED'
        except Exception: pass
    elif kind == 'chrome':
        b.inputs['Base Color'].default_value = (0.8, 0.8, 0.82, 1); b.inputs['Metallic'].default_value = 1.0; b.inputs['Roughness'].default_value = 0.18
    elif kind == 'steel':
        b.inputs['Base Color'].default_value = (0.35, 0.36, 0.38, 1); b.inputs['Metallic'].default_value = 0.9; b.inputs['Roughness'].default_value = 0.38
    elif kind.startswith('glow'):
        col = {'glow_purple': (0.75, 0.25, 1.0), 'glow_white': (1.0, 0.95, 0.85), 'glow_green': (0.2, 1.0, 0.4), 'glow_red': (1, 0.15, 0.1), 'glow_blue': (0.25, 0.6, 1.0), 'glow_amber': (1, 0.6, 0.15)}[kind]
        b.inputs['Base Color'].default_value = col + (1,)
        b.inputs['Emission Color'].default_value = col + (1,); b.inputs['Emission Strength'].default_value = 4.0
    _mats[kind] = m
    return m

def finish_part(ob, color=None, mat=None, smooth=False, bevel=0.0):
    if bevel > 0:
        mod = ob.modifiers.new('bev', 'BEVEL'); mod.width = bevel; mod.segments = 2; mod.limit_method = 'ANGLE'
        bpy.context.view_layer.objects.active = ob; bpy.ops.object.modifier_apply(modifier=mod.name)
    me = ob.data
    if mat:
        me.materials.append(special(mat))
    else:
        a = me.color_attributes.new(name='Col', type='FLOAT_COLOR', domain='CORNER')
        c = srgb(color) if isinstance(color, str) else (color or (0.5, 0.5, 0.5, 1))
        for i in range(len(a.data)): a.data[i].color = c
    for p in me.polygons: p.use_smooth = smooth
    PARTS.append(ob)
    return ob

def box(size, loc, color=None, mat=None, bevel=0.004, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    ob = bpy.context.active_object; ob.scale = size
    bpy.ops.object.transform_apply(scale=True, rotation=True, location=False)
    return finish_part(ob, color, mat, bevel=bevel)

def cyl(r, h, loc, color=None, mat=None, verts=20, rot=(0, 0, 0), r2=None, smooth=True, bevel=0.0):
    if r2 is None:
        bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=h, vertices=verts, location=loc, rotation=rot)
    else:
        bpy.ops.mesh.primitive_cone_add(radius1=r, radius2=r2, depth=h, vertices=verts, location=loc, rotation=rot)
    ob = bpy.context.active_object
    bpy.ops.object.transform_apply(rotation=True)
    return finish_part(ob, color, mat, smooth=smooth, bevel=bevel)

def rod(p0, p1, r, color=None, mat=None, verts=6):
    """Thin cylinder from p0 to p1."""
    p0, p1 = Vector(p0), Vector(p1)
    L = max((p1 - p0).length, 1e-4)
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=1.0, vertices=verts, location=(0, 0, 0))
    ob = bpy.context.active_object
    for v in ob.data.vertices: v.co.z *= L
    q = (p1 - p0).normalized().to_track_quat('Z', 'Y')
    ob.matrix_world = Matrix.Translation((p0 + p1) / 2) @ q.to_matrix().to_4x4()
    return finish_part(ob, color, mat, smooth=True)

def sphere(r, loc, color=None, mat=None, scale=(1, 1, 1), seg=12):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=loc, segments=seg, ring_count=max(6, seg // 2))
    ob = bpy.context.active_object; ob.scale = scale; bpy.ops.object.transform_apply(scale=True)
    return finish_part(ob, color, mat, smooth=True)

def lathe(profile, color=None, mat=None, verts=24, loc=(0, 0, 0)):
    """profile: [(radius, z), ...] revolved around Z."""
    bm = bmesh.new()
    rings = []
    for (r, z) in profile:
        ring = [bm.verts.new((r * math.cos(2 * math.pi * k / verts), r * math.sin(2 * math.pi * k / verts), z)) for k in range(verts)]
        rings.append(ring)
    for a, b in zip(rings, rings[1:]):
        for k in range(verts):
            bm.faces.new((a[k], a[(k + 1) % verts], b[(k + 1) % verts], b[k]))
    bm.faces.new(list(reversed(rings[0]))); bm.faces.new(rings[-1])
    me = bpy.data.meshes.new('lathe'); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new('lathe', me); bpy.context.scene.collection.objects.link(ob)
    ob.location = loc
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.select_all(action='DESELECT'); ob.select_set(True)
    bpy.ops.object.transform_apply(location=True)
    return finish_part(ob, color, mat, smooth=True)

def poly_prism(pts2d, thickness, color=None, mat=None, plane='XZ', offset=0.0):
    """Extrude a 2D outline (list of (u,v)) into a flat prism. plane XZ: u->x, v->z, extruded along y."""
    bm = bmesh.new()
    def P(u, v, w):
        return (u, w, v) if plane == 'XZ' else (u, v, w)
    f = [bm.verts.new(P(u, v, offset - thickness / 2)) for u, v in pts2d]
    b = [bm.verts.new(P(u, v, offset + thickness / 2)) for u, v in pts2d]
    bm.faces.new(f); bm.faces.new(list(reversed(b)))
    n = len(pts2d)
    if thickness >= 0.003:
        for k in range(n):
            bm.faces.new((f[k], b[k], b[(k + 1) % n], f[(k + 1) % n]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new('prism'); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new('prism', me); bpy.context.scene.collection.objects.link(ob)
    return finish_part(ob, color, mat)

def save(name):
    objs = [o for o in PARTS if o.name in bpy.data.objects]
    # one material for every vertex-coloured part
    vc = bpy.data.materials.new('VC'); vc.use_nodes = True
    nt = vc.node_tree; bsdf = [n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'][0]
    vcol = nt.nodes.new('ShaderNodeVertexColor'); vcol.layer_name = 'Col'
    nt.links.new(vcol.outputs['Color'], bsdf.inputs['Base Color']); bsdf.inputs['Roughness'].default_value = 0.6
    for o in objs:
        if len(o.data.materials) == 0: o.data.materials.append(vc)
        if 'Col' not in o.data.color_attributes:
            a = o.data.color_attributes.new(name='Col', type='FLOAT_COLOR', domain='CORNER')
            for i in range(len(a.data)): a.data[i].color = (1, 1, 1, 1)
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    bb = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
    mn = Vector((min(v.x for v in bb), min(v.y for v in bb), min(v.z for v in bb)))
    mx = Vector((max(v.x for v in bb), max(v.y for v in bb), max(v.z for v in bb)))
    os.makedirs(OUT, exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, name + '.glb'), export_format='GLB', export_yup=True, export_apply=True)
    print('%-18s %.2f x %.2f x %.2f  tris %d' % (name, mx.x - mn.x, mx.y - mn.y, mx.z - mn.z, sum(len(p.vertices) - 2 for p in ob.data.polygons)))

# ---------------------------------------------------------------------------------------------- models
def leaf(base, direction, length, width, color, tilt=0.6):
    """One cannabis leaf: 7 serrated leaflets fanned around the tip of a petiole."""
    up = Vector((0, 0, 1))
    d = Vector(direction).normalized()
    side = d.cross(up).normalized() if abs(d.dot(up)) < 0.95 else Vector((1, 0, 0))
    pet_end = Vector(base) + d * length * 0.35 + up * length * 0.05
    # petiole
    rod(Vector(base), pet_end, 0.004, '#5c7a2e')
    spans = [0, -0.45, 0.45, -0.85, 0.85, -1.2, 1.2]
    sizes = [1.0, 0.85, 0.85, 0.62, 0.62, 0.38, 0.38]
    for a, s in zip(spans, sizes):
        L = length * 0.65 * s; W = width * s
        # leaflet outline (serrated lanceolate) in its own plane
        pts = []
        n = 7
        for k in range(n + 1):
            t = k / n
            w = W * math.sin(math.pi * t) ** 0.9 * (1.0 - 0.35 * t)
            pts.append((w * (1.0 if k % 2 == 0 else 0.82), L * t))
        outline = [(-x, y) for x, y in reversed(pts)] + [(x, y) for x, y in pts[1:]]
        ob = poly_prism(outline, 0.002, color, plane='XY')
        rot_dir = Matrix.Rotation(a, 3, up) @ d
        rot_dir = (rot_dir + up * tilt * (1 - abs(a) / 1.5)).normalized()
        q = rot_dir.to_track_quat('Y', 'Z')
        ob.matrix_world = Matrix.Translation(pet_end) @ q.to_matrix().to_4x4()

def weed_plant(ready=False):
    reset()
    g1, g2, g3 = '#3f7a2a', '#4f8f33', '#2f6322'
    h = 0.85
    cyl(0.011, h, (0, 0, h / 2), '#6b8a3a', verts=8, r2=0.006)
    nodes = 7
    for k in range(nodes):
        z = 0.08 + (h - 0.12) * k / (nodes - 1)
        size = 0.34 * (1.0 - 0.55 * k / nodes)
        for side in (0, 1):
            ang = k * 1.57 + side * math.pi + R.uniform(-0.2, 0.2)
            d = (math.cos(ang), math.sin(ang), 0.15)
            leaf((0, 0, z), d, size, 0.032 * (1.0 - 0.3 * k / nodes), R.choice([g1, g2, g3]), tilt=0.35 + 0.1 * k / nodes)
            # side branch with small leaves
            if k < nodes - 2:
                bx, by = math.cos(ang) * 0.09, math.sin(ang) * 0.09
                leaf((bx, by, z + 0.06), (math.cos(ang + 0.6), math.sin(ang + 0.6), 0.6), size * 0.55, 0.02, g2, tilt=0.7)
                if ready:
                    for j in range(3):
                        sphere(0.022, (bx * 1.2 + R.uniform(-0.01, 0.01), by * 1.2 + R.uniform(-0.01, 0.01), z + 0.1 + j * 0.025), '#7c9a48', scale=(1, 1, 1.5), seg=8)
                        sphere(0.008, (bx * 1.25, by * 1.25 + 0.012, z + 0.11 + j * 0.025), '#d9883a', seg=6)
    # top cola
    leaf((0, 0, h - 0.02), (0.1, 0, 1), 0.16, 0.018, g2, tilt=0.9)
    if ready:
        for j in range(6):
            sphere(0.03, (R.uniform(-0.01, 0.01), R.uniform(-0.01, 0.01), h - 0.05 + j * 0.03), '#86a454', scale=(1, 1, 1.4), seg=8)
            sphere(0.01, (0.025, 0, h - 0.04 + j * 0.03), '#e08f3c', seg=6)
            sphere(0.009, (-0.02, 0.015, h - 0.03 + j * 0.03), '#f0e6d0', seg=6)
    save('weed_plant_ready' if ready else 'weed_plant')

def grow_pot():
    reset()
    lathe([(0.17, 0.0), (0.2, 0.30), (0.205, 0.36), (0.19, 0.36), (0.185, 0.33)], '#2b2c2e', verts=28)
    cyl(0.182, 0.02, (0, 0, 0.325), '#3d2a1c', verts=28)        # soil
    for k in range(10):
        a = R.uniform(0, 6.28); r = R.uniform(0.02, 0.16)
        sphere(0.012, (math.cos(a) * r, math.sin(a) * r, 0.338), '#2e2016', seg=6, scale=(1, 1, 0.5))
    box((0.04, 0.012, 0.05), (0.2, 0, 0.33), '#1f2022', bevel=0.003)  # handle tabs
    box((0.04, 0.012, 0.05), (-0.2, 0, 0.33), '#1f2022', bevel=0.003)
    save('grow_pot')

def grow_lamp():
    reset()
    cyl(0.18, 0.03, (0, 0, 0.015), '#202124', verts=24, bevel=0.005)
    cyl(0.018, 1.75, (0, 0, 0.89), None, 'steel', verts=12)
    box((0.04, 0.5, 0.04), (0, 0, 1.76), '#202124')
    box((0.62, 0.36, 0.05), (0, 0, 1.72), '#1b1c1f', bevel=0.006)
    for i in range(6):
        for j in range(4):
            box((0.05, 0.04, 0.008), (-0.25 + i * 0.1, -0.12 + j * 0.08, 1.693), None, 'glow_purple', bevel=0)
    for x in (-0.3, 0.3):
        cyl(0.004, 0.12, (x, 0, 1.8), '#111111', verts=6)
    save('grow_lamp')

def fan(cx, cz, y, r, frame='#1e1f22'):
    box((r * 2.1, 0.02, r * 2.1), (cx, y, cz), frame, bevel=0.004)
    cyl(r * 0.95, 0.025, (cx, y - 0.003, cz), '#0c0c0d', verts=24, rot=(math.pi / 2, 0, 0))
    cyl(r * 0.28, 0.03, (cx, y - 0.012, cz), '#2a2b2e', verts=12, rot=(math.pi / 2, 0, 0))
    for k in range(7):
        a = k * 2 * math.pi / 7
        box((r * 0.6, 0.006, r * 0.22), (cx + math.cos(a) * r * 0.55, y - 0.014, cz + math.sin(a) * r * 0.55), '#3a3c40', bevel=0, rot=(0, -a + 0.4, 0))

def miner(tier):
    reset()
    if tier == 1:
        w, h, d = 0.36, 0.42, 0.4
        box((w, d, h), (0, 0, h / 2), '#9aa0a8', bevel=0.008)
        box((w * 0.92, 0.01, h * 0.45), (0, -d / 2 - 0.003, h * 0.33), '#15161a', bevel=0.003)   # screen bezel at y .33 (Godot)
        fan(0, h * 0.78 + 0.0, -d / 2 - 0.006, 0.07)
        for x in (-0.12, 0.12):
            box((0.05, 0.01, 0.02), (x, -d / 2 - 0.005, h * 0.06), None, 'glow_green', bevel=0)
        for z in range(6):
            box((w + 0.004, 0.25, 0.006), (0, 0.02, 0.06 + z * 0.06), '#7d838b', bevel=0)
    elif tier == 2:
        w, h, d = 0.52, 0.72, 0.5
        box((w, d, h), (0, 0, h / 2), '#2d3036', bevel=0.01)
        box((w * 0.9, 0.012, 0.2), (0, -d / 2 - 0.004, 0.55), '#0d0e10', bevel=0.003)
        fan(-0.12, 0.25, -d / 2 - 0.008, 0.1); fan(0.12, 0.25, -d / 2 - 0.008, 0.1)
        box((w + 0.01, 0.06, 0.03), (0, -d / 2 + 0.02, h - 0.02), '#ff8a1e', bevel=0.003)
        for k in range(8): box((0.012, 0.01, 0.012), (-0.2 + k * 0.057, -d / 2 - 0.006, 0.42), None, 'glow_blue' if k % 3 else 'glow_green', bevel=0)
        cyl(0.012, 0.35, (0.2, 0.15, h + 0.17), '#111', verts=8, rot=(0.4, 0, 0))
    else:
        w, h, d = 0.7, 2.0, 0.62
        box((w, d, h), (0, 0, h / 2), '#18191c', bevel=0.012)
        box((w * 0.92, 0.01, h * 0.9), (0, -d / 2 - 0.002, h / 2), None, 'glass', bevel=0)
        for k in range(9):
            z = 0.15 + k * 0.13
            if 1.2 < z < 1.45: continue
            box((w * 0.84, d * 0.85, 0.1), (0, 0.02, z), '#2a2d33', bevel=0.004)
            for j in range(10): box((0.01, 0.01, 0.01), (-0.26 + j * 0.03, -d * 0.43, z + 0.02), None, R.choice(['glow_green', 'glow_blue', 'glow_amber']), bevel=0)
        box((w * 0.6, 0.012, 0.24), (0, -d / 2 - 0.006, 1.32), '#0c0d0f', bevel=0.004)
        for x in (-0.25, 0.25):
            cyl(0.03, 0.04, (x, -0.2, 0.02), '#0a0a0a', verts=10, rot=(0, math.pi / 2, 0))
            cyl(0.03, 0.04, (x, 0.2, 0.02), '#0a0a0a', verts=10, rot=(0, math.pi / 2, 0))
    save('miner_%d' % tier)

def safe_small():
    reset()
    box((0.56, 0.56, 0.66), (0, 0, 0.33), '#3b4148', bevel=0.02)
    box((0.48, 0.02, 0.56), (0, -0.285, 0.33), '#454c54', bevel=0.012)
    cyl(0.06, 0.03, (-0.07, -0.305, 0.4), None, 'chrome', verts=24, rot=(math.pi / 2, 0, 0))
    for k in range(12):
        a = k * math.pi / 6
        box((0.004, 0.006, 0.014), (-0.07 + math.cos(a) * 0.05, -0.322, 0.4 + math.sin(a) * 0.05), '#111', bevel=0)
    cyl(0.012, 0.06, (0.13, -0.32, 0.36), None, 'chrome', verts=10, rot=(math.pi / 2, 0, 0))
    for a in range(3):
        ang = a * 2.094
        box((0.012, 0.012, 0.09), (0.13 + math.cos(ang) * 0.045, -0.345, 0.36 + math.sin(ang) * 0.045), None, 'chrome', bevel=0.002, rot=(0, -ang + math.pi / 2, 0))
    for x in (-0.24, 0.24):
        box((0.04, 0.03, 0.04), (x, -0.25, 0.015), '#222', bevel=0.004); box((0.04, 0.03, 0.04), (x, 0.25, 0.015), '#222', bevel=0.004)
    save('safe_small')

def bat():
    reset()
    lathe([(0.012, 0), (0.016, 0.01), (0.013, 0.02), (0.012, 0.25), (0.016, 0.42), (0.027, 0.62), (0.033, 0.78), (0.032, 0.83), (0.02, 0.845)], '#c9a46b', verts=16)
    lathe([(0.0135, 0.02), (0.0135, 0.24)], '#1a1a1a', verts=16)
    save('bat')

def crowbar():
    reset()
    cyl(0.011, 0.62, (0, 0, 0.36), '#7a1414', verts=6, smooth=False)
    # hook
    for k in range(6):
        a = k * math.pi / 7
        cyl(0.011, 0.035, (math.sin(a) * 0.05, 0, 0.67 + (1 - math.cos(a)) * 0.0 + math.sin(a) * 0.0 + k * 0.006), '#7a1414', verts=6, rot=(0, a, 0), smooth=False)
    box((0.03, 0.024, 0.008), (0.065, 0, 0.67), '#555', bevel=0.002, rot=(0, 1.2, 0))
    box((0.022, 0.024, 0.006), (0, 0, 0.045), '#555', bevel=0.002, rot=(0, 0.3, 0))
    save('crowbar')

def machete():
    reset()
    blade = [(0, 0.14), (0.035, 0.14), (0.05, 0.4), (0.045, 0.56), (0.0, 0.62), (-0.012, 0.55), (-0.012, 0.14)]
    poly_prism(blade, 0.004, None, 'chrome')
    box((0.034, 0.03, 0.14), (0.01, 0, 0.07), '#151515', bevel=0.006)
    box((0.06, 0.034, 0.012), (0.012, 0, 0.142), '#2b2b2b', bevel=0.003)
    save('machete')

def baton():
    reset()
    lathe([(0.014, 0), (0.016, 0.01), (0.016, 0.2), (0.0135, 0.21), (0.0135, 0.56), (0.01, 0.6)], '#121315', verts=16)
    cyl(0.009, 0.1, (0.05, 0, 0.17), '#121315', verts=10, rot=(0, math.pi / 2, 0))
    save('baton')

def watering_can():
    reset()
    lathe([(0.09, 0), (0.1, 0.02), (0.1, 0.2), (0.085, 0.24), (0.04, 0.26), (0.0, 0.26)], '#3c8f5a', verts=22)
    cyl(0.012, 0.3, (0.17, 0, 0.16), '#3c8f5a', verts=10, rot=(0, 1.0, 0))
    cyl(0.03, 0.035, (0.3, 0, 0.26), '#2f7449', verts=12, rot=(0, 1.0, 0), r2=0.012)
    box((0.02, 0.02, 0.2), (-0.06, 0, 0.26), '#2f7449', bevel=0.006, rot=(0, 0.9, 0))
    save('watering_can')

def loot_bag():
    reset()
    sphere(0.22, (0, 0, 0.17), '#1f2a24', scale=(1.6, 0.85, 0.75), seg=16)
    box((0.5, 0.012, 0.015), (0, -0.19, 0.27), '#0f1412', bevel=0.003)
    for x in (-0.12, 0.12):
        cyl(0.012, 0.22, (x, 0, 0.36), '#0f1412', verts=8, rot=(math.pi / 2, 0, 0))
    save('loot_bag')

def phone():
    reset()
    box((0.072, 0.009, 0.15), (0, 0, 0.075), '#141518', bevel=0.006)
    box((0.066, 0.002, 0.138), (0, -0.0046, 0.075), None, 'glow_blue', bevel=0)
    save('phone')

def baggie():
    reset()
    box((0.07, 0.01, 0.09), (0, 0, 0.045), None, 'glass', bevel=0.004)
    sphere(0.02, (0, 0, 0.03), '#5f8f3a', scale=(1.2, 0.5, 1), seg=8)
    box((0.07, 0.012, 0.006), (0, 0, 0.085), '#c03030', bevel=0)
    save('baggie')

def cash_stack():
    reset()
    for k in range(6):
        box((0.156, 0.066, 0.006), (R.uniform(-0.003, 0.003), R.uniform(-0.003, 0.003), 0.003 + k * 0.0062), '#7ea66a', bevel=0.0005)
    box((0.03, 0.068, 0.04), (0, 0, 0.02), '#d8c07a', bevel=0.001)
    save('cash_stack')

# --- shop fittings -----------------------------------------------------------------------------------
def counter(name='counter', w=3.0, top='#2b2420', body='#5a4636', glass=False):
    reset()
    box((w, 0.62, 1.0), (0, 0, 0.5), body, bevel=0.01)
    box((w + 0.06, 0.7, 0.05), (0, 0, 1.025), top, bevel=0.008)
    box((w, 0.02, 0.1), (0, -0.315, 0.06), '#1a1a1a', bevel=0)
    if glass:
        box((w, 0.012, 0.6), (0, 0.0, 1.35), None, 'glass', bevel=0)
        for x in (-w / 2 + 0.03, w / 2 - 0.03, 0):
            box((0.03, 0.03, 0.62), (x, 0, 1.34), None, 'chrome', bevel=0.002)
    else:
        box((0.36, 0.3, 0.12), (w * 0.3, 0.05, 1.11), '#222', bevel=0.01)       # register
        box((0.3, 0.02, 0.18), (w * 0.3, 0.12, 1.24), '#101114', bevel=0.004, rot=(0.25, 0, 0))
    save(name)

def mailboxes():
    reset()
    box((1.4, 0.3, 1.2), (0, 0, 1.0), '#8a8f96', bevel=0.006)
    for i in range(6):
        for j in range(4):
            box((0.2, 0.01, 0.24), (-0.55 + i * 0.22, -0.155, 0.55 + j * 0.28), '#a7adb4', bevel=0.003)
            box((0.03, 0.008, 0.012), (-0.55 + i * 0.22 + 0.06, -0.162, 0.6 + j * 0.28), '#333', bevel=0)
    save('mailboxes')

def atm():
    reset()
    box((0.8, 0.7, 1.6), (0, 0, 0.8), '#2c3036', bevel=0.02)
    box((0.66, 0.06, 0.5), (0, -0.37, 1.25), '#1b1e22', bevel=0.01)
    box((0.44, 0.01, 0.3), (0, -0.403, 1.28), None, 'glow_blue', bevel=0)
    box((0.5, 0.3, 0.06), (0, -0.4, 0.92), '#22262b', bevel=0.01, rot=(0.3, 0, 0))
    for i in range(3):
        for j in range(4): box((0.05, 0.02, 0.035), (-0.08 + i * 0.07, -0.47 + j * 0.03, 0.95 + j * 0.008), '#c8ccd2', bevel=0.003, rot=(0.3, 0, 0))
    box((0.22, 0.02, 0.02), (0.18, -0.36, 0.78), '#111', bevel=0)
    box((0.8, 0.72, 0.1), (0, 0, 1.65), '#e5484d', bevel=0.01)
    save('atm')

def locker_bank(name='locker'):
    reset()
    for i in range(3):
        x = -0.4 + i * 0.4
        box((0.39, 0.5, 1.9), (x, 0, 0.95), '#5f6f7a', bevel=0.006)
        for z in (1.55, 1.6, 1.65):
            box((0.25, 0.01, 0.012), (x, -0.255, z), '#2b3338', bevel=0)
        box((0.02, 0.02, 0.12), (x + 0.14, -0.26, 1.0), None, 'chrome', bevel=0.003)
        box((0.06, 0.012, 0.04), (x, -0.258, 1.8), '#e9e5da', bevel=0.002)
    save(name)

def clothes_rack():
    reset()
    for x in (-0.6, 0.6):
        cyl(0.015, 1.5, (x, 0, 0.75), None, 'chrome', verts=10)
        box((0.04, 0.5, 0.03), (x, 0, 0.02), None, 'chrome', bevel=0.004)
    cyl(0.013, 1.24, (0, 0, 1.48), None, 'chrome', verts=10, rot=(0, math.pi / 2, 0))
    cols = ['#22324a', '#7a2c2c', '#e2ddd0', '#2c5a3c', '#1b1b1b', '#9a7b4f', '#4a4a6a', '#c46a2a', '#e2ddd0', '#305a7a']
    for k in range(10):
        x = -0.54 + k * 0.12
        box((0.05, 0.44, 0.7), (x, 0, 1.08), cols[k], bevel=0.012)
        cyl(0.004, 0.06, (x, 0, 1.45), None, 'chrome', verts=6)
    save('clothes_rack')

def display_case():
    reset()
    box((1.2, 0.55, 0.85), (0, 0, 0.425), '#2a2421', bevel=0.01)
    box((1.16, 0.5, 0.3), (0, 0, 1.0), None, 'glass', bevel=0)
    box((1.2, 0.55, 0.02), (0, 0, 1.16), None, 'chrome', bevel=0)
    for k in range(4):
        box((0.12, 0.12, 0.04), (-0.4 + k * 0.27, 0, 0.88), R.choice(['#d8b44a', '#c9ccd2', '#7a7a7a']), bevel=0.005)
    save('display_case')

def display_table():
    reset()
    box((1.4, 0.9, 0.06), (0, 0, 0.78), '#e8e4da', bevel=0.01)
    for x in (-0.6, 0.6):
        for y in (-0.35, 0.35): box((0.05, 0.05, 0.75), (x, y, 0.375), '#1c1c1c', bevel=0.004)
    for k in range(5):
        box((0.18, 0.1, 0.06), (-0.5 + k * 0.25, R.uniform(-0.2, 0.2), 0.84), R.choice(['#111214', '#30343a', '#e5e5e5']), bevel=0.008)
    save('display_table')

def fridge_shop():
    reset()
    box((1.2, 0.7, 2.0), (0, 0, 1.0), '#d9dde2', bevel=0.012)
    box((1.1, 0.02, 1.7), (0, -0.355, 1.02), None, 'glass', bevel=0)
    box((0.02, 0.02, 1.7), (0, -0.37, 1.02), None, 'chrome', bevel=0)
    for z in range(4):
        box((1.08, 0.55, 0.015), (0, 0.0, 0.35 + z * 0.4), '#9aa0a6', bevel=0)
        for k in range(9):
            cyl(0.03, 0.2, (-0.48 + k * 0.12, -0.12, 0.46 + z * 0.4), R.choice(['#c0392b', '#2471a3', '#f1c40f', '#27ae60', '#e67e22']), verts=10)
    box((1.2, 0.72, 0.18), (0, 0, 1.92), '#e5484d', bevel=0.008)
    save('fridge_shop')

def tool_wall():
    reset()
    box((2.0, 0.04, 1.4), (0, 0, 1.2), '#a98b63', bevel=0.004)
    for i in range(18):
        for j in range(12): box((0.006, 0.01, 0.006), (-0.92 + i * 0.108, -0.024, 0.58 + j * 0.108), '#3a2e20', bevel=0)
    for k in range(7):
        x = -0.8 + k * 0.27
        box((0.03, 0.03, 0.32), (x, -0.06, 1.25), R.choice(['#c0392b', '#1f1f1f', '#2471a3']), bevel=0.006)
        box((0.12, 0.03, 0.04), (x, -0.06, 1.42), None, 'steel', bevel=0.004)
    save('tool_wall')

def roulette_table():
    reset()
    box((2.4, 1.2, 0.08), (0, 0, 0.84), '#3b2416', bevel=0.02)
    box((2.3, 1.1, 0.02), (0, 0, 0.885), '#0f5132', bevel=0)
    for x in (-1.0, 1.0):
        for y in (-0.45, 0.45): box((0.08, 0.08, 0.8), (x, y, 0.4), '#2a1a10', bevel=0.01)
    # betting grid
    for i in range(12):
        for j in range(3):
            col = '#b3242a' if (i + j) % 2 == 0 else '#16181c'
            box((0.1, 0.12, 0.004), (-0.3 + i * 0.105, -0.18 + j * 0.13, 0.897), col, bevel=0)
    # wheel
    lathe([(0.32, 0.0), (0.34, 0.06), (0.3, 0.08), (0.24, 0.07), (0.05, 0.1), (0.0, 0.14)], '#4a2c18', verts=37, loc=(-0.8, 0, 0.89))
    for k in range(37):
        a = k * 2 * math.pi / 37
        box((0.04, 0.03, 0.004), (-0.8 + math.cos(a) * 0.27, math.sin(a) * 0.27, 0.966), '#0f7a3a' if k == 0 else ('#b3242a' if k % 2 else '#16181c'), bevel=0, rot=(0, 0, a))
    cyl(0.03, 0.08, (-0.8, 0, 1.03), None, 'chrome', verts=10)
    sphere(0.012, (-0.8 + 0.25, 0.08, 0.98), '#f4f4f4', seg=8)
    save('roulette_table')

def blackjack_table():
    reset()
    # half-round felt table
    pts = [(math.cos(a) * 1.1, -math.sin(a) * 0.75) for a in [i * math.pi / 20 for i in range(21)]]
    poly_prism([(x, y) for x, y in pts], 0.08, '#3b2416', plane='XY')
    PARTS[-1].location = (0, 0.2, 0.84)
    poly_prism([(x * 0.96, y * 0.94) for x, y in pts], 0.02, '#0f5132', plane='XY')
    PARTS[-1].location = (0, 0.2, 0.89)
    for x in (-0.8, 0, 0.8): box((0.08, 0.08, 0.8), (x, 0.0, 0.4), '#2a1a10', bevel=0.01)
    for k in range(5):
        a = math.pi * (0.15 + k * 0.175)
        box((0.14, 0.2, 0.004), (math.cos(a) * 0.72, 0.2 - math.sin(a) * 0.5, 0.902), '#e8e4da', bevel=0, rot=(0, 0, -a + math.pi / 2))
    box((0.3, 0.12, 0.1), (0.5, 0.12, 0.95), '#1a1a1a', bevel=0.01)   # card shoe
    for k in range(4):
        cyl(0.02, 0.012 * (k + 2), (-0.4 + k * 0.05, 0.1, 0.9 + 0.006 * (k + 2)), R.choice(['#c0392b', '#2c3e50', '#16a085', '#f1c40f']), verts=12)
    save('blackjack_table')

def bar_counter():
    counter('bar_counter', 4.0, '#3a2416', '#2b1a10')
    # (shelves behind are part of the room walls)

def bank_counter():
    counter('bank_counter', 4.0, '#e3ded2', '#3a3f45', glass=True)

def hospital_bed():
    reset()
    box((0.95, 2.05, 0.12), (0, 0, 0.62), '#d8dde2', bevel=0.01)
    box((0.9, 1.95, 0.14), (0, 0, 0.74), '#eef2f5', bevel=0.04)
    box((0.9, 0.04, 0.5), (0, 1.02, 0.85), '#9aa3ab', bevel=0.01)
    box((0.6, 0.4, 0.1), (0, 0.75, 0.86), '#ffffff', bevel=0.04)
    for x in (-0.42, 0.42):
        for y in (-0.9, 0.9):
            cyl(0.02, 0.55, (x, y, 0.33), None, 'chrome', verts=8)
            sphere(0.04, (x, y, 0.04), '#222', seg=8)
    save('hospital_bed')

def diner_booth():
    reset()
    box((1.3, 0.75, 0.05), (0, 0, 0.76), '#c9302c', bevel=0.012)
    box((0.1, 0.1, 0.74), (0, 0, 0.37), None, 'chrome', bevel=0.004)
    for y in (-0.7, 0.7):
        box((1.3, 0.5, 0.45), (0, y, 0.225), '#1f2a44', bevel=0.03)
        box((1.3, 0.15, 0.6), (0, y + (0.2 if y > 0 else -0.2), 0.75), '#1f2a44', bevel=0.04)
    save('diner_booth')

def bar_table():
    reset()
    cyl(0.32, 0.04, (0, 0, 1.06), '#2b1a10', verts=24)
    cyl(0.04, 1.04, (0, 0, 0.52), None, 'chrome', verts=10)
    cyl(0.25, 0.03, (0, 0, 0.015), None, 'chrome', verts=20)
    for k in range(2):
        a = k * math.pi
        cyl(0.17, 0.05, (math.cos(a) * 0.55, math.sin(a) * 0.55, 0.76), '#2a2a2a', verts=16)
        cyl(0.025, 0.74, (math.cos(a) * 0.55, math.sin(a) * 0.55, 0.37), None, 'chrome', verts=8)
    save('bar_table')

def desk():
    reset()
    box((1.6, 0.75, 0.05), (0, 0, 0.75), '#6b5440', bevel=0.008)
    box((0.45, 0.7, 0.72), (0.55, 0, 0.36), '#5a4636', bevel=0.006)
    box((0.05, 0.7, 0.72), (-0.76, 0, 0.36), '#5a4636', bevel=0.004)
    box((0.55, 0.04, 0.34), (0, 0.18, 1.0), '#121316', bevel=0.006)
    box((0.5, 0.01, 0.29), (0, 0.157, 1.0), None, 'glow_blue', bevel=0)
    box((0.08, 0.08, 0.2), (0, 0.22, 0.86), '#121316', bevel=0.004)
    box((0.45, 0.15, 0.02), (0, -0.1, 0.785), '#2a2b2e', bevel=0.003)
    save('desk')

def pallet_rack():
    reset()
    for x in (-1.2, 1.2):
        for y in (-0.45, 0.45): box((0.08, 0.08, 3.2), (x, y, 1.6), '#2e5c9e', bevel=0.004)
    for z in (0.15, 1.15, 2.15):
        for y in (-0.45, 0.45): box((2.5, 0.06, 0.1), (0, y, z), '#e86a1c', bevel=0.004)
        for k in range(2):
            box((1.1, 1.0, 0.12), (-0.6 + k * 1.2, 0, z + 0.11), '#b08a5a', bevel=0.006)
            box((1.0, 0.9, R.uniform(0.4, 0.8)), (-0.6 + k * 1.2, 0, z + 0.45), R.choice(['#a07c52', '#8a6a44', '#2c2c2c']), bevel=0.01)
    save('pallet_rack')

def crates():
    reset()
    for (x, y, z, s) in [(0, 0, 0, 0.9), (0.95, 0.1, 0, 0.8), (0.4, 0, 0.9, 0.7)]:
        box((s, s, s), (x, y, z + s / 2), '#a07c52', bevel=0.015)
        for k in range(3): box((s + 0.01, s + 0.01, 0.05), (x, y, z + 0.1 + k * (s - 0.2) / 2), '#7a5c3a', bevel=0.004)
    save('crates')

def workbench():
    reset()
    box((2.0, 0.8, 0.08), (0, 0, 0.9), '#8a6a44', bevel=0.01)
    for x in (-0.9, 0.9):
        for y in (-0.33, 0.33): box((0.07, 0.07, 0.86), (x, y, 0.43), '#2b2b2b', bevel=0.005)
    box((1.9, 0.7, 0.04), (0, 0, 0.25), '#6b5236', bevel=0.005)
    box((0.3, 0.2, 0.18), (-0.6, 0, 1.03), '#c0392b', bevel=0.01)
    box((0.5, 0.06, 0.05), (0.4, 0.1, 0.97), None, 'steel', bevel=0.004)
    save('workbench')

def car_podium():
    reset()
    cyl(2.6, 0.18, (0, 0, 0.09), '#d9d9d9', verts=48)
    cyl(2.65, 0.04, (0, 0, 0.18), None, 'glow_white', verts=48)
    save('car_podium')

def elevator():
    reset()
    box((1.8, 0.25, 2.6), (0, 0.05, 1.3), '#8f969e', bevel=0.01)
    for x in (-0.42, 0.42): box((0.82, 0.04, 2.15), (x, -0.1, 1.08), None, 'chrome', bevel=0.004)
    box((1.7, 0.06, 0.12), (0, -0.09, 2.3), '#3a3f45', bevel=0.004)
    box((0.12, 0.03, 0.06), (0, -0.13, 2.3), None, 'glow_amber', bevel=0)
    box((0.12, 0.04, 0.26), (1.05, -0.06, 1.25), '#c8ccd2', bevel=0.006)
    for z in (1.18, 1.32): cyl(0.025, 0.02, (1.05, -0.085, z), None, 'glow_white', verts=12, rot=(math.pi / 2, 0, 0))
    save('elevator')


# --- melee weapons (handle along +Z from the origin: the grip) ------------------------------------------
def hammer():
    reset()
    lathe([(0.012, 0), (0.015, 0.01), (0.014, 0.12), (0.012, 0.3), (0.013, 0.33)], '#8a5a32', verts=12)
    box((0.11, 0.03, 0.034), (0.012, 0, 0.33), None, 'steel', bevel=0.004)
    cyl(0.019, 0.03, (0.07, 0, 0.33), None, 'steel', verts=12, rot=(0, math.pi / 2, 0))
    for dy in (-0.008, 0.008):
        box((0.06, 0.008, 0.016), (-0.065, dy, 0.345), None, 'steel', bevel=0.002, rot=(0, 0.5, 0))
    save('hammer')

def pipe():
    reset()
    cyl(0.017, 0.5, (0, 0, 0.25), None, 'steel', verts=12)
    cyl(0.024, 0.05, (0, 0, 0.5), '#5b5f63', verts=12)
    cyl(0.022, 0.04, (0, 0, 0.015), '#5b5f63', verts=12)
    lathe([(0.0175, 0.04), (0.0175, 0.18)], '#2b2b2b', verts=12)
    save('pipe')

def golf_club():
    reset()
    lathe([(0.011, 0), (0.012, 0.01), (0.011, 0.24), (0.007, 0.27)], '#151515', verts=12)
    cyl(0.0055, 0.66, (0, 0, 0.59), None, 'chrome', verts=8)
    box((0.1, 0.022, 0.05), (0.035, 0, 0.93), None, 'chrome', bevel=0.006, rot=(0, 0.25, 0))
    save('golf_club')

def fire_axe():
    reset()
    lathe([(0.014, 0), (0.017, 0.01), (0.016, 0.6), (0.015, 0.74)], '#b5261e', verts=12)
    lathe([(0.0172, 0.02), (0.0172, 0.2)], '#1c1c1c', verts=12)
    blade = [(0.0, 0.62), (0.07, 0.6), (0.13, 0.56), (0.15, 0.66), (0.14, 0.76), (0.07, 0.72), (0.0, 0.73)]
    poly_prism(blade, 0.012, None, 'steel')
    poly_prism([(0.1, 0.565), (0.15, 0.66), (0.14, 0.765), (0.125, 0.75), (0.135, 0.66), (0.09, 0.58)], 0.013, None, 'chrome')
    box((0.04, 0.03, 0.12), (0.0, 0, 0.675), '#b5261e', bevel=0.004)
    poly_prism([(-0.01, 0.64), (-0.09, 0.675), (-0.01, 0.71)], 0.016, None, 'steel')
    save('fire_axe')

def katana():
    reset()
    box((0.03, 0.022, 0.25), (0, 0, 0.125), '#1b1b22', bevel=0.006)
    for k in range(7):
        box((0.032, 0.024, 0.012), (0, 0, 0.02 + k * 0.034), '#3a2f6b', bevel=0.003, rot=(0, 0.6 if k % 2 else -0.6, 0))
    cyl(0.045, 0.012, (0, 0, 0.258), '#c6a24a', verts=16)
    pts = [(-0.012, 0.264), (0.017, 0.264)]
    for k in range(1, 11):
        z = 0.264 + k * 0.07
        bend = 0.00003 * (k * 7) ** 1.6
        pts.append((0.017 - k * 0.0005 + bend, z))
    pts.append((0.0 + 0.00003 * 70 ** 1.6, 0.264 + 0.74))
    for k in range(10, 0, -1):
        z = 0.264 + k * 0.07
        bend = 0.00003 * (k * 7) ** 1.6
        pts.append((-0.012 + bend, z))
    poly_prism(pts, 0.006, None, 'chrome')
    save('katana')

def switchblade():
    reset()
    box((0.024, 0.014, 0.11), (0, 0, 0.055), '#141414', bevel=0.005)
    box((0.026, 0.016, 0.012), (0, 0, 0.105), None, 'chrome', bevel=0.002)
    cyl(0.004, 0.02, (0.008, -0.008, 0.08), None, 'chrome', verts=8, rot=(math.pi / 2, 0, 0))
    poly_prism([(-0.009, 0.11), (0.011, 0.11), (0.009, 0.18), (0.0, 0.215), (-0.009, 0.19)], 0.003, None, 'chrome')
    save('switchblade')

def sledgehammer():
    reset()
    lathe([(0.016, 0), (0.019, 0.01), (0.018, 0.7), (0.017, 0.78)], '#9b6b3e', verts=12)
    lathe([(0.0195, 0.02), (0.0195, 0.22)], '#232323', verts=12)
    box((0.21, 0.075, 0.075), (0, 0, 0.8), None, 'steel', bevel=0.01)
    save('sledgehammer')

def knuckles():
    reset()
    for k in range(4):
        x = -0.036 + k * 0.024
        bpy.ops.mesh.primitive_torus_add(major_radius=0.011, minor_radius=0.0045, location=(x, 0, 0.03), rotation=(math.pi / 2, 0, 0), major_segments=12, minor_segments=6)
        finish_part(bpy.context.active_object, '#c9a24a', smooth=True)
    box((0.1, 0.012, 0.014), (0, 0, 0.012), '#c9a24a', bevel=0.004)
    save('knuckles')

# --- crafting, food and small things ------------------------------------------------------------------
def scrap_metal():
    reset()
    box((0.12, 0.08, 0.008), (0, 0, 0.006), '#6f6a62', bevel=0.002, rot=(0.1, 0.05, 0.4))
    box((0.1, 0.06, 0.006), (0.01, 0.01, 0.016), '#8a4b2b', bevel=0.002, rot=(-0.15, 0.1, -0.5))
    cyl(0.01, 0.11, (-0.02, -0.01, 0.026), None, 'steel', verts=8, rot=(0, math.pi / 2, 0.7))
    for k in range(3):
        cyl(0.006, 0.02, (0.03 - k * 0.025, 0.025, 0.03), '#9a9a9a', verts=6)
    save('scrap_metal')

def spring_kit():
    reset()
    box((0.09, 0.06, 0.03), (0, 0, 0.015), '#2d3a2e', bevel=0.004)
    for k in range(3):
        bpy.ops.mesh.primitive_torus_add(major_radius=0.008, minor_radius=0.0018, location=(-0.025 + k * 0.025, 0, 0.033), major_segments=10, minor_segments=4)
        finish_part(bpy.context.active_object, None, 'chrome', smooth=True)
    save('spring_kit')

def gunpowder():
    reset()
    lathe([(0.035, 0), (0.035, 0.08), (0.02, 0.09), (0.012, 0.1), (0.0, 0.1)], '#1b1b1d', verts=16)
    lathe([(0.0355, 0.025), (0.0355, 0.06)], '#d36b1d', verts=16)
    save('gunpowder')

def charcoal():
    reset()
    box((0.1, 0.05, 0.13), (0, 0, 0.065), '#8a6a43', bevel=0.01)
    box((0.1, 0.051, 0.03), (0, 0, 0.08), '#1b1b1b', bevel=0.002)
    save('charcoal')

def blueprint():
    reset()
    cyl(0.018, 0.22, (0, 0, 0.018), '#2f5d9a', verts=12, rot=(0, math.pi / 2, 0))
    cyl(0.0185, 0.012, (0.05, 0, 0.018), '#e8e8e0', verts=12, rot=(0, math.pi / 2, 0))
    save('blueprint')

def ammo_box(name, col):
    reset()
    box((0.08, 0.05, 0.045), (0, 0, 0.0225), col, bevel=0.003)
    box((0.06, 0.051, 0.018), (0, 0, 0.028), '#e7e1d2', bevel=0.001)
    save(name)

def zip_gun():
    reset()
    cyl(0.012, 0.19, (0.04, 0, 0.085), None, 'steel', verts=10, rot=(0, math.pi / 2, 0))
    cyl(0.016, 0.03, (-0.06, 0, 0.085), '#3b3b3b', verts=10, rot=(0, math.pi / 2, 0))
    box((0.032, 0.026, 0.085), (-0.07, 0, 0.042), '#5a3c22', bevel=0.004, rot=(0, -0.25, 0))
    for z in (0.02, 0.045, 0.07):
        box((0.035, 0.028, 0.008), (-0.07 + (0.06 - z) * 0.25, 0, z), '#202020', bevel=0.001, rot=(0, -0.25, 0))
    box((0.006, 0.006, 0.02), (-0.035, 0, 0.062), None, 'steel', bevel=0.001)
    for x in (0.0, 0.08):
        cyl(0.0135, 0.012, (x, 0, 0.085), '#202020', verts=10, rot=(0, math.pi / 2, 0))
    save('zip_gun')

def coffee():
    reset()
    lathe([(0.026, 0), (0.035, 0.1), (0.036, 0.105), (0.0, 0.105)], '#f2efe8', verts=18)
    lathe([(0.0315, 0.035), (0.0345, 0.075)], '#7a4e2d', verts=18)
    lathe([(0.037, 0.103), (0.035, 0.115), (0.0, 0.118)], '#2a2a2a', verts=18)
    save('coffee')

def soda():
    reset()
    lathe([(0.026, 0), (0.032, 0.012), (0.032, 0.105), (0.027, 0.118), (0.0, 0.118)], '#c3201c', verts=18)
    lathe([(0.0322, 0.04), (0.0322, 0.075)], '#f4f4f4', verts=18)
    cyl(0.026, 0.004, (0, 0, 0.118), None, 'chrome', verts=18)
    save('soda')

def chips():
    reset()
    box((0.13, 0.045, 0.17), (0, 0, 0.085), '#e3b021', bevel=0.018)
    box((0.135, 0.02, 0.015), (0, 0, 0.17), '#c7381d', bevel=0.002)
    box((0.135, 0.02, 0.015), (0, 0, 0.004), '#c7381d', bevel=0.002)
    box((0.08, 0.047, 0.05), (0, 0, 0.09), '#c7381d', bevel=0.004)
    save('chips')

def bandage():
    reset()
    cyl(0.035, 0.05, (0, 0, 0.025), '#f1ede4', verts=16)
    cyl(0.012, 0.052, (0, 0, 0.025), '#d8d0c0', verts=10)
    box((0.04, 0.003, 0.05), (0.03, -0.035, 0.025), '#f1ede4', bevel=0, rot=(0, 0, 0.4))
    save('bandage')

def package():
    reset()
    box((0.3, 0.22, 0.16), (0, 0, 0.08), '#a87a4a', bevel=0.004)
    box((0.06, 0.225, 0.162), (0, 0, 0.08), '#cfb48a', bevel=0.001)
    box((0.07, 0.003, 0.05), (0.09, -0.111, 0.1), '#f4f4f4', bevel=0)
    save('package')

def lockpick():
    reset()
    box((0.016, 0.006, 0.06), (0, 0, 0.03), '#1f1f1f', bevel=0.002)
    rod((0, 0, 0.06), (0, 0, 0.14), 0.0016, None, 'chrome')
    rod((0, 0, 0.14), (0.008, 0, 0.148), 0.0016, None, 'chrome')
    box((0.012, 0.005, 0.05), (0.03, 0, 0.025), '#1f1f1f', bevel=0.002, rot=(0, 0.2, 0))
    rod((0.035, 0, 0.05), (0.05, 0, 0.11), 0.0015, None, 'chrome')
    save('lockpick')

def bud():
    reset()
    for k in range(5):
        a = k * 1.3
        sphere(0.016, (math.cos(a) * 0.012, math.sin(a) * 0.012, 0.016 + k * 0.006), '#4f7d2c', seg=8)
    for k in range(6):
        a = k * 1.05
        sphere(0.004, (math.cos(a) * 0.02, math.sin(a) * 0.02, 0.025), '#d08a3a', seg=6)
    save('bud')

def watch():
    reset()
    bpy.ops.mesh.primitive_torus_add(major_radius=0.028, minor_radius=0.006, location=(0, 0, 0.03), rotation=(math.pi / 2, 0, 0), major_segments=18, minor_segments=6)
    finish_part(bpy.context.active_object, '#2b2b2b', smooth=True)
    cyl(0.017, 0.01, (0, -0.03, 0.03), '#d4af37', verts=18, rot=(math.pi / 2, 0, 0))
    cyl(0.014, 0.002, (0, -0.0355, 0.03), '#f6f2e6', verts=18, rot=(math.pi / 2, 0, 0))
    save('watch')

def necklace():
    reset()
    for k in range(16):
        a = k / 16 * 2 * math.pi
        sphere(0.004, (math.cos(a) * 0.045, math.sin(a) * 0.03, 0.004), '#d4af37', seg=6)
    sphere(0.01, (0, -0.04, 0.008), None, 'glass', seg=8)
    save('necklace')

def laptop():
    reset()
    box((0.32, 0.22, 0.016), (0, 0, 0.008), '#2a2d33', bevel=0.004)
    box((0.32, 0.012, 0.21), (0, 0.105, 0.11), '#2a2d33', bevel=0.004, rot=(-0.25, 0, 0))
    box((0.29, 0.004, 0.18), (0, 0.098, 0.112), None, 'glow_blue', bevel=0, rot=(-0.25, 0, 0))
    box((0.28, 0.13, 0.002), (0, -0.02, 0.017), '#15171b', bevel=0)
    save('laptop')

def debug_bounds():
    for o in PARTS:
        bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
        m = max(max(abs(v.x), abs(v.y), v.z) for v in bb)
        if m > 0.9: print('BIG', o.name, m, o.matrix_world.translation)

ALL = {
    'weed_plant': lambda: weed_plant(False), 'weed_plant_ready': lambda: weed_plant(True), 'grow_pot': grow_pot, 'grow_lamp': grow_lamp,
    'miner_1': lambda: miner(1), 'miner_2': lambda: miner(2), 'miner_3': lambda: miner(3), 'safe_small': safe_small,
    'bat': bat, 'crowbar': crowbar, 'machete': machete, 'baton': baton, 'watering_can': watering_can, 'loot_bag': loot_bag,
    'phone': phone, 'baggie': baggie, 'cash_stack': cash_stack, 'counter': counter, 'mailboxes': mailboxes, 'atm': atm,
    'locker': locker_bank, 'clothes_rack': clothes_rack, 'display_case': display_case, 'display_table': display_table,
    'fridge_shop': fridge_shop, 'tool_wall': tool_wall, 'roulette_table': roulette_table, 'blackjack_table': blackjack_table,
    'bar_counter': bar_counter, 'bank_counter': bank_counter, 'hospital_bed': hospital_bed, 'diner_booth': diner_booth,
    'bar_table': bar_table, 'desk': desk, 'pallet_rack': pallet_rack, 'crates': crates, 'workbench': workbench,
    'car_podium': car_podium, 'elevator': elevator,
    'hammer': hammer, 'pipe': pipe, 'golf_club': golf_club, 'fire_axe': fire_axe, 'katana': katana, 'switchblade': switchblade,
    'sledgehammer': sledgehammer, 'knuckles': knuckles, 'scrap_metal': scrap_metal, 'spring_kit': spring_kit,
    'gunpowder': gunpowder, 'charcoal': charcoal, 'blueprint': blueprint, 'zip_gun': zip_gun,
    'ammo_box': lambda: ammo_box('ammo_box', '#3d4a33'), 'ammo_box_357': lambda: ammo_box('ammo_box_357', '#5a2d2a'),
    'shells': lambda: ammo_box('shells', '#8a1f1a'), 'coffee': coffee, 'soda': soda, 'chips': chips, 'bandage': bandage,
    'package': package, 'lockpick': lockpick, 'bud': bud, 'watch': watch, 'necklace': necklace, 'laptop': laptop,
}

if __name__ == '__main__':
    names = sys.argv[1:] or list(ALL)
    for n in names:
        try: ALL[n]()
        except Exception as e:
            import traceback; traceback.print_exc(); print('FAILED', n)
