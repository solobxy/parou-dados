#!/usr/bin/env python3
"""Build the TURF character kit from Quaternius Universal Base Characters (CC0) with Blender (bpy).

Output per body (m, f): game/assets/chars2/<sex>.glb with one armature and these skinned meshes:
  body, eyes, brows, hair_<id>, beard (male only), w_<garment> (urban clothing made here from the body surface).
Every mesh: <= 4 weights per vertex, UV = texture/pattern UV (garments: metres), UV2.x = body zone / 32 (body only).
Also game/assets/chars2/kit.json: per garment which body zones it fully covers (hidden at runtime) and tris.

Usage: python3 tools/char_build.py [--only m|f] [--preview]
"""
import bpy, bmesh, json, math, os, sys
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = '/home/claude/dl/ubc/Universal Base Characters[Standard]/'
OUT = os.path.join(ROOT, 'game', 'assets', 'chars2')
BODY = {'m': SRC + 'Base Characters/Godot - UE/Superhero_Male_FullBody.gltf',
        'f': SRC + 'Base Characters/Godot - UE/Superhero_Female_FullBody.gltf'}
HAIR_DIR = SRC + 'Hairstyles/Rigged to Head Bone/glTF (Godot -Unreal)/'
# id: (file, source body the file was fitted to)
HAIRS = {'buzz': ('Hair_Buzzed', 'm'), 'parted': ('Hair_SimpleParted', 'm'), 'buzz_f': ('Hair_BuzzedFemale', 'f'),
         'long': ('Hair_Long', 'f'), 'buns': ('Hair_Buns', 'f')}
BEARD = ('Hair_Beard', 'm')

# body zones (UV2.x * 32)
Z = {n: i for i, n in enumerate(['head', 'neck', 'chest', 'belly', 'waist', 'hips', 'uarm_a', 'uarm_b', 'farm_a', 'farm_b',
                                  'hand', 'thigh_a', 'thigh_b', 'calf_a', 'calf_b', 'foot'])}
ZN = {v: k for k, v in Z.items()}


def log(*a):
    print('[char]', *a, flush=True)


# ---------------------------------------------------------------- loading

def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def import_gltf(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    return [o for o in bpy.data.objects if o not in before]


def load_body(sex):
    objs = import_gltf(BODY[sex])
    arm = next(o for o in objs if o.type == 'ARMATURE')
    meshes = [o for o in objs if o.type == 'MESH']
    for o in meshes:
        if not o.vertex_groups:  # stray icosphere
            bpy.data.objects.remove(o, do_unlink=True)
    meshes = [o for o in bpy.data.objects if o.type == 'MESH']
    body = max(meshes, key=lambda o: len(o.data.vertices))
    eyes = next(o for o in meshes if o.data.materials and 'Eye' in o.data.materials[0].name)
    brows = next(o for o in meshes if o is not body and o is not eyes)
    body.name, eyes.name, brows.name = 'body', 'eyes', 'brows'
    return arm, body, eyes, brows


def bone_seg(arm, name):
    b = arm.data.bones[name]
    mw = arm.matrix_world
    return mw @ b.head_local, mw @ b.tail_local


def world_verts(o):
    mw = o.matrix_world
    return [mw @ v.co for v in o.data.vertices]


def dominant_groups(o):
    names = [g.name for g in o.vertex_groups]
    out = []
    for v in o.data.vertices:
        best, bw = None, -1.0
        for g in v.groups:
            if g.weight > bw:
                best, bw = names[g.group], g.weight
        out.append(best)
    return out


def bone_t(p, a, b):
    d = b - a
    return (p - a).dot(d) / max(1e-9, d.length_squared)


def compute_zones(arm, body):
    wv = world_verts(body)
    dom = dominant_groups(body)
    segs = {}
    zones = []
    for i, (p, g) in enumerate(zip(wv, dom)):
        g = g or 'pelvis'
        side = g[-2:] if g[-2:] in ('_l', '_r') else ''
        def t_of(bone):
            if bone not in segs: segs[bone] = bone_seg(arm, bone)
            return bone_t(p, *segs[bone])
        if g == 'Head': z = 'head'
        elif g == 'neck_01': z = 'neck'
        elif g in ('spine_03',) or g.startswith('clavicle'): z = 'chest'
        elif g == 'spine_02': z = 'belly'
        elif g == 'spine_01': z = 'waist'
        elif g in ('pelvis', 'root'): z = 'hips'
        elif g.startswith('upperarm'): z = 'uarm_a' if t_of(g) < 0.5 else 'uarm_b'
        elif g.startswith('lowerarm'): z = 'farm_a' if t_of(g) < 0.5 else 'farm_b'
        elif g.startswith(('hand', 'index', 'middle', 'ring', 'pinky', 'thumb')): z = 'hand'
        elif g.startswith('thigh'): z = 'thigh_a' if t_of(g) < 0.5 else 'thigh_b'
        elif g.startswith('calf'): z = 'calf_a' if t_of(g) < 0.5 else 'calf_b'
        elif g.startswith(('foot', 'ball')): z = 'foot'
        else: z = 'hips'
        zones.append(Z[z])
    return zones


def write_zone_uv(body, zones):
    me = body.data
    while len(me.uv_layers) > 1:
        me.uv_layers.remove(me.uv_layers[-1])
    uv2 = me.uv_layers.new(name='zone')
    for loop in me.loops:
        uv2.data[loop.index].uv = (zones[loop.vertex_index] / 32.0 + 0.5 / 32.0, 0.5)


def strip_extra(o, keep_uv=1):
    me = o.data
    while len(me.uv_layers) > keep_uv:
        me.uv_layers.remove(me.uv_layers[-1])
    for a in list(me.color_attributes):
        me.color_attributes.remove(a)


def limit_weights(o, n=4):
    bpy.ops.object.select_all(action='DESELECT')
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.vertex_group_limit_total(limit=n)
    bpy.ops.object.vertex_group_normalize_all(lock_active=False)
    # drop empty groups is not needed: exporter skips them


# ---------------------------------------------------------------- hair

def head_box(arm, body):
    """Bounding box (world) of the vertices whose dominant bone is Head."""
    wv = world_verts(body)
    dom = dominant_groups(body)
    pts = [p for p, g in zip(wv, dom) if g == 'Head']
    mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return mn, mx


def import_hair(name, src_box, dst_box, arm):
    objs = import_gltf(HAIR_DIR + name + '.gltf')
    mesh = next(o for o in objs if o.type == 'MESH' and o.vertex_groups)
    # move vertices from the source head box to the target one (per axis), then bind to our armature
    smn, smx = src_box
    dmn, dmx = dst_box
    mw = mesh.matrix_world.copy()
    inv = mesh.matrix_world.inverted()
    for v in mesh.data.vertices:
        p = mw @ v.co
        q = Vector([dmn[i] + (p[i] - smn[i]) / max(1e-6, smx[i] - smn[i]) * (dmx[i] - dmn[i]) for i in range(3)])
        v.co = inv @ q
    # re-parent to the body armature keeping world transform
    mesh.parent = arm
    mesh.matrix_world = mw
    for m in mesh.modifiers:
        if m.type == 'ARMATURE': m.object = arm
    for o in objs:
        if o is not mesh: bpy.data.objects.remove(o, do_unlink=True)
    strip_extra(mesh)
    return mesh


# ---------------------------------------------------------------- garments

def bm_from(o):
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bm.transform(o.matrix_world)
    return bm


def new_bm():
    bm = bmesh.new()
    bm.verts.layers.deform.verify()
    bm.verts.layers.float.new('accent')
    return bm


def garment_from_body(body, zones, keep_zones, name):
    """Copy of the body faces whose vertices are all in keep_zones (world space bmesh, vertex groups kept)."""
    bm = bm_from(body)
    if not bm.verts.layers.float.get('accent'): bm.verts.layers.float.new('accent')
    bm.verts.ensure_lookup_table()
    keep = set(Z[z] for z in keep_zones)
    dead = [f for f in bm.faces if not all(zones[v.index] in keep for v in f.verts)]
    bmesh.ops.delete(bm, geom=dead, context='FACES')
    # glTF splits vertices along UV seams: weld them so seams are not open edges (no cracks, no false hems)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-5)
    return bm


def cut(bm, co, no, side=0):
    """Remove the part of the mesh on the +no side of the plane (only on one side of x=0 when side is +-1)."""
    geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
    if side == 0:
        bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-5, plane_co=co, plane_no=no, clear_outer=True)
        return
    bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-5, plane_co=co, plane_no=no)
    dead = [f for f in bm.faces if (f.calc_center_median() - co).dot(no) > 0 and f.calc_center_median().x * side > 0]
    bmesh.ops.delete(bm, geom=dead, context='FACES')
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')


def cut_bone(bm, arm, bone, t, keep_head_side=True):
    a, b = bone_seg(arm, bone)
    p = a + (b - a) * t
    d = (b - a).normalized()
    side = 1 if bone.endswith('_l') else (-1 if bone.endswith('_r') else 0)
    cut(bm, p, d if keep_head_side else -d, side)


def boundary_verts(bm):
    return set(v for e in bm.edges if e.is_boundary for v in e.verts)


def smooth(bm, iters, fac=0.5, lock=None):
    lock = lock or set()
    for _ in range(iters):
        verts = [v for v in bm.verts if v not in lock and not v.is_boundary]
        bmesh.ops.smooth_vert(bm, verts=verts, factor=fac, use_axis_x=True, use_axis_y=True, use_axis_z=True)


def push_out(bm, tree, dmin):
    """Make every vertex sit at least dmin outside the body surface."""
    for v in bm.verts:
        hit = tree.find_nearest(v.co)
        if hit[0] is None: continue
        p, n = hit[0], hit[1]
        s = (v.co - p).dot(n)
        if s < dmin:
            v.co += n * (dmin - s)


def inflate(bm, tree, d, smooth_iters=4, rounds=3):
    bm.normal_update()
    for v in bm.verts:
        v.co += v.normal * d
    for _ in range(rounds):
        smooth(bm, smooth_iters, 0.5)
        push_out(bm, tree, d * 0.8)
    bm.normal_update()


def accent_layer(bm):
    return bm.verts.layers.float.get('accent') or bm.verts.layers.float.new('accent')


def mark(bm, verts, val=1.0):
    if not bm.verts.layers.float.get('accent'):
        bm.verts.index_update()
        ids = [v.index for v in verts]
        bm.verts.layers.float.new('accent')
        bm.verts.ensure_lookup_table()
        verts = [bm.verts[i] for i in ids]
    al = bm.verts.layers.float.get('accent')
    for v in verts: v[al] = val


def add_rim(bm, depth, accent=False):
    """Fold the open edges inwards so sleeve/hem openings look solid from outside."""
    bm.normal_update()
    edges = [e for e in bm.edges if e.is_boundary]
    if not edges: return
    if accent: mark(bm, [v for e in edges for v in e.verts])
    ret = bmesh.ops.extrude_edge_only(bm, edges=edges)
    nv = [g for g in ret['geom'] if isinstance(g, bmesh.types.BMVert)]
    if accent: mark(bm, nv)
    for v in nv:
        # extruded verts start where their source was: move them against the averaged normal of linked faces
        n = Vector()
        for e in v.link_edges:
            o = e.other_vert(v)
            if o not in nv: n += o.normal
        if n.length > 0: v.co -= n.normalized() * depth


def dom_bone(bm, v, dl, inv):
    best, bw = None, -1.0
    for k, w in v[dl].items():
        if w > bw: best, bw = k, w
    return inv.get(best)


def drape(bm, arm, bones, loose, window=0.18, bins=24):
    """Round and loosen limb tubes: each vertex moves out towards the largest radius found nearby along the bone."""
    dl = bm.verts.layers.deform.active
    inv = {i: n for n, i in ctx_groups.items()}
    for bone in bones:
        a, b = bone_seg(arm, bone)
        ax = b - a
        L2 = ax.length_squared
        vs = []
        for v in bm.verts:
            if dom_bone(bm, v, dl, inv) != bone: continue
            t = (v.co - a).dot(ax) / L2
            foot = a + ax * t
            rv = v.co - foot
            vs.append((v, t, foot, rv))
        if not vs: continue
        rb = [0.0] * bins
        for v, t, foot, rv in vs:
            i = max(0, min(bins - 1, int(t * bins)))
            rb[i] = max(rb[i], rv.length)
        w = max(1, int(window * bins))
        env = [max(rb[max(0, i - w):i + w + 1]) for i in range(bins)]
        for v, t, foot, rv in vs:
            if v.is_boundary: pass
            i = max(0, min(bins - 1, int(t * bins)))
            r = rv.length
            if r < 1e-5: continue
            nr = r + (env[i] - r) * loose
            v.co = foot + rv * (nr / r)


def hem_band(bm, z_cut, drop, flare=0.01, accent=True):
    """Extrude the bottom opening straight down into a band (bridges the crotch like a real hem)."""
    edges = [e for e in bm.edges if e.is_boundary and all(v.co.z < z_cut + 0.015 for v in e.verts)]
    if not edges: return
    top = list(set(v for e in edges for v in e.verts))
    ret = bmesh.ops.extrude_edge_only(bm, edges=edges)
    nv = [g for g in ret['geom'] if isinstance(g, bmesh.types.BMVert)]
    cx = sum(v.co.x for v in nv) / len(nv)
    cy = sum(v.co.y for v in nv) / len(nv)
    for v in nv:
        d = Vector((v.co.x - cx, v.co.y - cy, 0))
        if d.length > 0: d.normalize()
        v.co += d * flare + Vector((0, 0, -drop))
    if accent: mark(bm, nv + top)


def stretch_down(bm, z_from, amount):
    """Lower the hem: vertices below z_from move down (flare)."""
    for v in bm.verts:
        if v.co.z < z_from:
            v.co.z -= amount * min(1.0, (z_from - v.co.z) / 0.08)


def finish(bm, body, arm, name, coll):
    me = bpy.data.meshes.new(name)
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    coll.objects.link(o)
    # vertex groups by name like the body (deform layer indices follow body groups)
    for g in body.vertex_groups:
        o.vertex_groups.new(name=g.name)
    o.parent = arm
    o.matrix_parent_inverse = arm.matrix_world.inverted()
    mod = o.modifiers.new('Armature', 'ARMATURE')
    mod.object = arm
    # flat normals off, keep it smooth
    for p in me.polygons: p.use_smooth = True
    return o


def uv_metres(o):
    bpy.ops.object.select_all(action='DESELECT')
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    me = o.data
    while me.uv_layers: me.uv_layers.remove(me.uv_layers[0])
    me.uv_layers.new(name='UVMap')
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(55), island_margin=0.02, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode='OBJECT')
    a3 = sum(p.area for p in me.polygons)
    uv = me.uv_layers[0].data
    a2 = 0.0
    for p in me.polygons:
        pts = [uv[i].uv for i in p.loop_indices]
        for k in range(1, len(pts) - 1):
            a2 += abs((pts[k] - pts[0]).cross(pts[k + 1] - pts[0])) * 0.5
    s = math.sqrt(a3 / max(1e-9, a2))
    for l in uv: l.uv = l.uv * s


def detail_uv(o, ctx):
    """UV2 = (zone of the body under it / 32, accent). Zones let other items hide parts of this one at runtime
    (boots tuck trouser legs in); accent parts (cuffs, hems, soles, brims) get the second paint colour."""
    me = o.data
    acc = me.attributes.get('accent')
    uv2 = me.uv_layers.new(name='detail')
    body, zones, tree = ctx['body'], ctx['zones'], ctx['tree']
    mw = o.matrix_world
    vz = []
    for v in me.vertices:
        hit = tree.find_nearest(mw @ v.co)
        z = zones[body.data.polygons[hit[2]].vertices[0]] if hit[2] is not None else Z['hips']
        vz.append(z)
    for loop in me.loops:
        a = acc.data[loop.vertex_index].value if acc else 0.0
        # glTF export flips V (v -> 1 - v): store 1 - accent so the game reads accent
        uv2.data[loop.index].uv = (vz[loop.vertex_index] / 32.0 + 0.5 / 32.0, 1.0 - a)
    if acc: me.attributes.remove(acc)


def decimate(o, ratio):
    bpy.ops.object.select_all(action='DESELECT')
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    m = o.modifiers.new('dec', 'DECIMATE')
    m.ratio = ratio
    m.use_collapse_triangulate = True
    # the armature modifier must stay last and unapplied
    bpy.ops.object.modifier_move_to_index(modifier='dec', index=0)
    bpy.ops.object.modifier_apply(modifier='dec')


def zone_cover(body, zones, g_obj, tree_g, reach=0.07):
    """Zones whose every body vertex is under the garment: a ray out along the vertex normal hits it."""
    mw = body.matrix_world
    rot = mw.to_3x3().inverted().transposed()
    count, hit = {}, {}
    for v, z in zip(body.data.vertices, zones):
        count[z] = count.get(z, 0) + 1
        p = mw @ v.co
        n = (rot @ v.normal).normalized()
        r = tree_g.ray_cast(p + n * 0.0005, n, reach)
        if r[0] is not None:
            hit[z] = hit.get(z, 0) + 1
    return sorted(ZN[z] for z in count if hit.get(z, 0) == count[z])


def tris(o):
    return sum(len(p.vertices) - 2 for p in o.data.polygons)


# ---------------------------------------------------------------- garment recipes

SIDES = ('_l', '_r')


def g_top(ctx, name, sleeve, d, smooth_i=4, hem=0.03, collar=False, rim=0.006, loose=0.35):
    arm, body, zones, tree = ctx['arm'], ctx['body'], ctx['zones'], ctx['tree']
    keep = (['neck'] if collar else []) + ['chest', 'belly', 'waist', 'hips', 'thigh_a', 'uarm_a', 'uarm_b', 'farm_a', 'farm_b']
    bm = garment_from_body(body, zones, keep, name)
    for s in SIDES:
        if sleeve == 'none': cut_bone(bm, arm, 'upperarm' + s, 0.08)
        elif sleeve == 'short': cut_bone(bm, arm, 'upperarm' + s, 0.5)
        elif sleeve == 'long': cut_bone(bm, arm, 'lowerarm' + s, 0.9)
    if collar:
        na, nb = bone_seg(arm, 'neck_01')
        cut(bm, na + (nb - na) * 0.5, Vector((0, 0, 1)))
    pa, pb = bone_seg(arm, 'pelvis')
    zc = max(pa.z - 0.005 - hem * 0.3, ctx['crotch'] + 0.09)
    cut(bm, Vector((0, 0, zc)), Vector((0, 0, -1)))
    inflate(bm, tree, d, smooth_i)
    if sleeve != 'none':
        drape(bm, arm, ['upperarm_l', 'upperarm_r', 'lowerarm_l', 'lowerarm_r'], loose)
    bm.normal_update()
    trees = ctx.get('legs_trees', [])
    def push_legs():
        for lt in trees:
            for v in bm.verts:
                if v.co.z > pa.z + 0.16: continue
                hit = lt.find_nearest(v.co, 0.1)
                if hit[0] is None: continue
                sd = (v.co - hit[0]).dot(hit[1])
                n = Vector((hit[1].x, hit[1].y, 0))
                if sd < 0.007 and n.length > 0.3: v.co += n.normalized() * (0.007 - sd)
    if trees:
        for _ in range(3):
            push_legs()
            smooth(bm, 1, 0.3)
        push_legs()
    push_out(bm, tree, d * 0.8)
    add_rim(bm, rim, accent=True)
    return bm


def g_legs(ctx, name, length, d, smooth_i=4, rim=0.006, loose=0.5):
    arm, body, zones, tree = ctx['arm'], ctx['body'], ctx['zones'], ctx['tree']
    keep = ['waist', 'hips', 'thigh_a', 'thigh_b', 'calf_a', 'calf_b']
    bm = garment_from_body(body, zones, keep, name)
    for s in SIDES:
        if length == 'shorts': cut_bone(bm, arm, 'thigh' + s, 0.72)
        elif length == 'long': cut_bone(bm, arm, 'calf' + s, 0.86)
    pa, pb = bone_seg(arm, 'pelvis')
    cut(bm, Vector((0, 0, pa.z + 0.07)), Vector((0, 0, 1)))
    inflate(bm, tree, d, smooth_i)
    drape(bm, arm, ['thigh_l', 'thigh_r', 'calf_l', 'calf_r'], loose)
    smooth(bm, 2, 0.4)
    push_out(bm, tree, d * 0.8)
    # snug waistband: above the crotch the trousers come back to ~8 mm off the body
    c0 = ctx['crotch'] + 0.03
    for v in bm.verts:
        if v.co.z <= c0: continue
        w = min(1.0, (v.co.z - c0) / 0.09)
        hit = tree.find_nearest(v.co)
        if hit[0] is None: continue
        sd = (v.co - hit[0]).dot(hit[1])
        v.co = v.co + hit[1] * ((0.008 - sd) * w)
    add_rim(bm, rim, accent=True)
    return bm


def g_feet(ctx, name, top_t, d, sole=0.012):
    """Shoe: convex hull of each foot (and the ankle/calf up to top_t), inflated; keeps the original weights."""
    arm, body, zones, tree = ctx['arm'], ctx['body'], ctx['zones'], ctx['tree']
    bm = garment_from_body(body, zones, ['calf_a', 'calf_b', 'foot'], name)
    for s in SIDES:
        cut_bone(bm, arm, 'calf' + s, top_t, keep_head_side=False)
    out = new_bm()
    dl_src = bm.verts.layers.deform.active
    dl = out.verts.layers.deform.verify()
    for side in (1, -1):
        pts = [v for v in bm.verts if v.co.x * side > 0]
        tmp = new_bm()
        tdl = tmp.verts.layers.deform.verify()
        for v in pts:
            nv = tmp.verts.new(v.co)
            for k, w in v[dl_src].items(): nv[tdl][k] = w
        bmesh.ops.convex_hull(tmp, input=tmp.verts[:])
        # drop interior points the hull did not use
        bmesh.ops.delete(tmp, geom=[v for v in tmp.verts if not v.link_faces], context='VERTS')
        bmesh.ops.subdivide_edges(tmp, edges=[e for e in tmp.edges if e.calc_length() > 0.04], cuts=1, use_grid_fill=True)
        bmesh.ops.triangulate(tmp, faces=tmp.faces[:])
        tmp.normal_update()
        bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces[:])
        tmp.normal_update()
        # open top: remove faces near the cut plane facing up
        a, b = bone_seg(arm, 'calf' + ('_l' if side > 0 else '_r'))
        ptop = a + (b - a) * top_t
        dead = [f for f in tmp.faces if f.normal.z > 0.6 and f.calc_center_median().z > ptop.z - 0.02]
        bmesh.ops.delete(tmp, geom=dead, context='FACES')
        lt = ctx.get('legs_tree')
        for v in tmp.verts:
            if v.co.z > 0.03:
                hit = tree.find_nearest(v.co)
                if hit[0] is not None:
                    v.co = v.co.lerp(hit[0] + hit[1] * d, 0.45)
            v.co += v.normal * d
            if lt and v.co.z > 0.08:
                hit = lt.find_nearest(v.co, 0.08)
                if hit[0] is not None:
                    sd = (v.co - hit[0]).dot(hit[1])
                    if sd < 0.004: v.co += hit[1] * (0.004 - sd)
            if v.co.z < 0.035:
                v.co.z -= sole * (1.0 - max(0.0, v.co.z) / 0.035)
        mark(tmp, [v for v in tmp.verts if v.co.z < 0.004])
        me = bpy.data.meshes.new('tmp')
        tmp.to_mesh(me); tmp.free()
        out.from_mesh(me)
        bpy.data.meshes.remove(me)
    bm.free()
    add_rim(out, 0.005)
    return out


def g_gloves(ctx, name):
    arm, body, zones, tree = ctx['arm'], ctx['body'], ctx['zones'], ctx['tree']
    bm = garment_from_body(body, zones, ['farm_b', 'hand'], name)
    for s in SIDES:
        cut_bone(bm, arm, 'lowerarm' + s, 0.86, keep_head_side=False)
    inflate(bm, tree, 0.0035, 1, 2)
    add_rim(bm, 0.003)
    return bm


def head_ref(arm, body):
    mn, mx = head_box(arm, body)
    return mn, mx, (mn + mx) * 0.5


def dome(bm, c, r, z_cut, seg=20, rings=10, tilt=0.0):
    """Ellipsoid cap above z_cut (+ tilt*y), returns (verts, bottom ring)."""
    rows = []
    top = c.z + r.z
    for j in range(rings + 1):
        phi = (math.pi / 2) * j / rings  # 0 = top
        row = []
        for i in range(seg):
            th = 2 * math.pi * i / seg
            x = math.sin(phi) * math.sin(th) * r.x
            y = -math.sin(phi) * math.cos(th) * r.y
            z = math.cos(phi) * r.z
            row.append(Vector((c.x + x, c.y + y, c.z + z)))
        rows.append(row)
    # extend the lowest ring downwards to the (tilted) cut height
    last = rows[-1]
    rows.append([Vector((p.x, p.y, z_cut + tilt * (p.y - c.y))) for p in last])
    tip = bm.verts.new((c.x, c.y, top))
    vrows = [[bm.verts.new(p) for p in row] for row in rows[1:]]
    for i in range(seg):
        bm.faces.new((tip, vrows[0][(i + 1) % seg], vrows[0][i]))
    for j in range(len(vrows) - 1):
        a, b = vrows[j], vrows[j + 1]
        for i in range(seg):
            bm.faces.new((a[i], a[(i + 1) % seg], b[(i + 1) % seg], b[i]))
    return [tip] + [v for row in vrows for v in row], vrows[-1]


def head_fit(ctx):
    arm, body = ctx['arm'], ctx['body']
    mn, mx, c = head_ref(arm, body)
    # the head box includes the nose and ears; the skull centre sits a bit back
    cc = Vector((0.0, c.y + (mx.y - mn.y) * 0.06, mn.z + (mx.z - mn.z) * 0.58))
    r = Vector(((mx.x - mn.x) * 0.5, (mx.y - mn.y) * 0.5, mx.z - cc.z))
    return mn, mx, cc, r


def g_beanie(ctx, name):
    mn, mx, cc, r = head_fit(ctx)
    bm = new_bm()
    rr = Vector((r.x * 1.07, r.y * 1.09, r.z * 1.12))
    zc = mn.z + (mx.z - mn.z) * 0.6
    verts, ring = dome(bm, cc, rr, zc, tilt=-0.15)
    # folded band: an outer ring 5 cm tall around the bottom
    band = []
    for v in ring:
        o = cc + (v.co - cc) * 1.0
        d = Vector((v.co.x - cc.x, v.co.y - cc.y, 0)).normalized()
        band.append((bm.verts.new(v.co + d * 0.008), bm.verts.new(v.co + d * 0.008 + Vector((0, 0, 0.045)))))
    n = len(ring)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((ring[i], ring[j], band[j][0], band[i][0]))
        bm.faces.new((band[i][0], band[j][0], band[j][1], band[i][1]))
    verts += [v for p in band for v in p]
    mark(bm, [v for p in band for v in p])
    push_out(bm, ctx['tree'], 0.012)
    rigid(bm, verts, 'Head')
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm


def g_cap(ctx, name):
    mn, mx, cc, r = head_fit(ctx)
    bm = new_bm()
    rr = Vector((r.x * 1.06, r.y * 1.07, r.z * 1.04))
    zc = mn.z + (mx.z - mn.z) * 0.66
    verts, ring = dome(bm, cc, rr, zc, tilt=-0.35)
    push_out(bm, ctx['tree'], 0.01)
    # brim: from the front half of the bottom ring, outwards and slightly down
    front = [v for v in ring if v.co.y < cc.y - rr.y * 0.15]
    front.sort(key=lambda v: v.co.x)
    outer = []
    for v in front:
        d = Vector((v.co.x - cc.x, v.co.y - cc.y, 0))
        d.normalize()
        k = max(0.0, -d.y)
        outer.append(bm.verts.new(v.co + Vector((d.x * 0.02, d.y * 0.02 - 0.075 * k ** 0.7, -0.012 * k))))
    under = [bm.verts.new(v.co + Vector((0, 0, -0.006))) for v in front]
    under_o = [bm.verts.new(v.co + Vector((0, 0, -0.006))) for v in outer]
    for i in range(len(front) - 1):
        bm.faces.new((front[i], front[i + 1], outer[i + 1], outer[i]))
        bm.faces.new((under_o[i], under_o[i + 1], under[i + 1], under[i]))
        bm.faces.new((outer[i], outer[i + 1], under_o[i + 1], under_o[i]))
    verts += outer + under + under_o
    mark(bm, outer + under + under_o + front)
    rigid(bm, verts, 'Head')
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm


def g_balaclava(ctx, name):
    arm, body, zones, tree = ctx['arm'], ctx['body'], ctx['zones'], ctx['tree']
    mn, mx, c = head_ref(arm, body)
    bm = garment_from_body(body, zones, ['head', 'neck'], name)
    na, nb = bone_seg(arm, 'neck_01')
    cut(bm, Vector((0, 0, na.z - 0.01)), Vector((0, 0, -1)))
    # eye slot: remove front faces in a band at eye height
    ez = mn.z + (mx.z - mn.z) * 0.56
    dead = [f for f in bm.faces if f.calc_center_median().y < c.y - 0.03 and abs(f.calc_center_median().z - ez) < 0.022
            and abs(f.calc_center_median().x) < (mx.x - mn.x) * 0.36]
    bmesh.ops.delete(bm, geom=dead, context='FACES')
    inflate(bm, tree, 0.006, 4)
    add_rim(bm, 0.004)
    return bm


def g_bandana(ctx, name):
    arm, body, zones, tree = ctx['arm'], ctx['body'], ctx['zones'], ctx['tree']
    mn, mx, c = head_ref(arm, body)
    bm = garment_from_body(body, zones, ['head', 'neck'], name)
    nose = mn.z + (mx.z - mn.z) * 0.47
    cut(bm, Vector((0, 0, nose)), Vector((0, 0, 1)))
    na, nb = bone_seg(arm, 'neck_01')
    cut(bm, Vector((0, 0, na.z + 0.02)), Vector((0, 0, -1)))
    inflate(bm, tree, 0.012, 8)
    # front drops into a point
    for v in bm.verts:
        if v.co.y < c.y - 0.02:
            k = max(0.0, 1.0 - abs(v.co.x) / ((mx.x - mn.x) * 0.5))
            v.co.z -= 0.035 * k * k
    add_rim(bm, 0.004)
    return bm


def rigid(bm, verts, bone):
    dl = bm.verts.layers.deform.verify()
    gi = ctx_groups[bone]
    for v in verts:
        dv = v[dl]
        dv.clear()
        dv[gi] = 1.0


def g_shades(ctx, name):
    arm, body = ctx['arm'], ctx['body']
    mn, mx, c = head_ref(arm, body)
    bm = new_bm()
    ez = mn.z + (mx.z - mn.z) * 0.565
    front = mn.y - 0.006
    hw = (mx.x - mn.x) * 0.5
    verts = []
    def box(x0, x1, z0, z1, y0, y1):
        vs = [bm.verts.new((x, y, z)) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
        idx = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
        for f in idx: bm.faces.new([vs[i] for i in f])
        verts.extend(vs)
    # two lenses slightly wrapped, bridge, two arms back to the ears
    for sx in (-1, 1):
        x0, x1 = sorted((sx * 0.012, sx * hw * 0.78))
        box(x0, x1, ez - 0.018, ez + 0.014, front - 0.004, front + 0.002)
        ax = sx * hw * 0.8
        box(min(ax, ax + sx * 0.004), max(ax, ax + sx * 0.004), ez + 0.004, ez + 0.012, front, c.y + 0.02)
    box(-0.013, 0.013, ez + 0.004, ez + 0.01, front - 0.003, front + 0.001)
    rigid(bm, verts, 'Head')
    return bm


def g_chain(ctx, name):
    arm, body, tree = ctx['arm'], ctx['body'], ctx['tree']
    na, nb = bone_seg(arm, 'neck_01')
    bm = new_bm()
    verts = []
    n = 28
    # ring around the base of the neck, dipping onto the chest at the front (-Y)
    pts = []
    for i in range(n):
        a = 2 * math.pi * i / n
        x = math.sin(a) * 0.07
        y = na.y - math.cos(a) * 0.065
        z = na.z - 0.005 - 0.035 * max(0.0, math.cos(a)) ** 2
        p = Vector((x, y, z))
        hit = tree.find_nearest(p)
        if hit[0] is not None:
            p = hit[0] + hit[1] * 0.008
        pts.append(p)
    r = 0.0055
    rings = []
    for i, p in enumerate(pts):
        t = (pts[(i + 1) % n] - pts[i - 1]).normalized()
        u = t.cross(Vector((0, 0, 1)))
        if u.length < 1e-4: u = Vector((1, 0, 0))
        u.normalize()
        w = t.cross(u).normalized()
        ring = [bm.verts.new(p + (u * math.cos(k * math.pi / 2) + w * math.sin(k * math.pi / 2)) * r) for k in range(4)]
        rings.append(ring)
        verts.extend(ring)
    for i in range(n):
        a, b = rings[i], rings[(i + 1) % n]
        for k in range(4):
            bm.faces.new((a[k], a[(k + 1) % 4], b[(k + 1) % 4], b[k]))
    rigid(bm, verts, 'neck_01')
    return bm


def hood(ctx, name):
    """Hood up: a loose dome over the head, open at the face, reaching down to the neck."""
    arm = ctx['arm']
    mn, mx, cc, r = head_fit(ctx)
    bm = new_bm()
    rr = Vector((r.x * 1.17, r.y * 1.15, r.z * 1.1))
    na, nb = bone_seg(arm, 'neck_01')
    verts, ring = dome(bm, cc + Vector((0, 0.012, 0)), rr, na.z + 0.01, seg=20, rings=9)
    # open the face: drop faces whose centre is in front of the head centre and below the brow
    brow = mn.z + (mx.z - mn.z) * 0.78
    dead = [f for f in bm.faces if f.calc_center_median().y < cc.y - rr.y * 0.2 and f.calc_center_median().z < brow]
    bmesh.ops.delete(bm, geom=dead, context='FACES')
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    push_out(bm, ctx['tree'], 0.02)
    dl = bm.verts.layers.deform.verify()
    hi, ni = ctx_groups['Head'], ctx_groups['neck_01']
    for v in bm.verts:
        t = max(0.0, min(1.0, (v.co.z - na.z) / max(1e-4, (mn.z + (mx.z - mn.z) * 0.4) - na.z)))
        dv = v[dl]
        dv.clear()
        dv[hi] = t
        if t < 1.0: dv[ni] = 1.0 - t
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    add_rim(bm, 0.01, accent=True)
    return bm


ctx_groups = {}

GARMENTS = {
    # legs first: tops and boots are pushed outside the loosest trousers
    'jeans':      lambda c: g_legs(c, 'jeans', 'long', 0.009, 10, loose=0.45),
    'joggers':    lambda c: g_legs(c, 'joggers', 'long', 0.013, 12, loose=0.5),
    'cargo':      lambda c: g_legs(c, 'cargo', 'long', 0.02, 14, loose=0.75),
    'shorts':     lambda c: g_legs(c, 'shorts', 'shorts', 0.016, 12, loose=0.7),
    # feet
    'sneakers':   lambda c: g_feet(c, 'sneakers', 0.9, 0.008),
    'hightops':   lambda c: g_feet(c, 'hightops', 0.76, 0.009),
    'boots':      lambda c: g_feet(c, 'boots', 0.45, 0.01, 0.018),
    # top
    'tee':        lambda c: g_top(c, 'tee', 'short', 0.01, 10, hem=0.02, loose=0.6),
    'longsleeve': lambda c: g_top(c, 'longsleeve', 'long', 0.01, 10, hem=0.02, loose=0.4),
    'muscle':     lambda c: g_top(c, 'muscle', 'none', 0.01, 10, hem=0.02),
    'hoodie':     lambda c: g_top(c, 'hoodie', 'long', 0.02, 14, hem=0.045, collar=True, loose=0.6),
    'hoodie_up':  lambda c: g_top(c, 'hoodie_up', 'long', 0.02, 14, hem=0.045, collar=True, loose=0.6),
    'bomber':     lambda c: g_top(c, 'bomber', 'long', 0.022, 14, hem=0.01, collar=True, loose=0.6),
    'puffer':     lambda c: g_top(c, 'puffer', 'long', 0.036, 16, hem=0.03, collar=True, loose=0.8),
    'vest':       lambda c: g_top(c, 'vest', 'none', 0.028, 14, hem=0.03, collar=True),
    # hands
    'gloves':     lambda c: g_gloves(c, 'gloves'),
    # head
    'beanie':     lambda c: g_beanie(c, 'beanie'),
    'cap':        lambda c: g_cap(c, 'cap'),
    'balaclava':  lambda c: g_balaclava(c, 'balaclava'),
    # face
    'shades':     lambda c: g_shades(c, 'shades'),
    'bandana':    lambda c: g_bandana(c, 'bandana'),
    # neck
    'chain':      lambda c: g_chain(c, 'chain'),
}
LEGS = ('jeans', 'joggers', 'cargo', 'shorts')
OUTER_LEGS = 'cargo'


def build(sex, only=None):
    clear()
    arm, body, eyes, brows = load_body(sex)
    coll = bpy.context.scene.collection
    zones = compute_zones(arm, body)
    hist = {}
    for z in zones: hist[ZN[z]] = hist.get(ZN[z], 0) + 1
    log(sex, 'zones', hist)
    global ctx_groups
    ctx_groups = {g.name: g.index for g in body.vertex_groups}
    bmb = bm_from(body)
    tree = BVHTree.FromBMesh(bmb)
    bmb.free()
    # crotch: lowest body point on the mid line below the pelvis
    pa, pb = bone_seg(arm, 'pelvis')
    mid = [p.z for p in world_verts(body) if abs(p.x) < 0.012 and 0.5 < p.z < pa.z + 0.05]
    crotch = min(mid)
    log(sex, 'crotch', round(crotch, 3), 'pelvis', round(pa.z, 3))
    ctx = {'arm': arm, 'body': body, 'zones': zones, 'tree': tree, 'crotch': crotch}
    kit = {'garments': {}, 'hairs': [], 'tris': {}}
    legs_bm = []
    for gname, fn in GARMENTS.items():
        if only and gname not in only: continue
        bm = fn(ctx)
        if gname == 'hoodie_up':
            hb = hood(ctx, 'hood')
            me = bpy.data.meshes.new('tmp')
            hb.to_mesh(me); hb.free()
            bm.from_mesh(me)
            bpy.data.meshes.remove(me)
        if gname in LEGS:
            ctx.setdefault('legs_trees', []).append(BVHTree.FromBMesh(bm))
            if gname == OUTER_LEGS:
                ctx['legs_tree'] = ctx['legs_trees'][-1]
        o = finish(bm, body, arm, 'w_' + gname, coll)
        uv_metres(o)
        detail_uv(o, ctx)
        if tris(o) > 1500: decimate(o, 0.6)
        limit_weights(o)
        bmg = bm_from(o)
        tg = BVHTree.FromBMesh(bmg)
        bmg.free()
        cover = zone_cover(body, zones, o, tg)
        kit['garments'][gname] = {'hide': cover, 'tris': tris(o)}
        log(sex, gname, 'tris', tris(o), 'hides', cover)
    # hair, fitted to this head
    dst = head_box(arm, body)
    boxes = {sex: dst}
    for hid, (fname, src_sex) in list(HAIRS.items()) + [('beard', BEARD)]:
        if src_sex not in boxes:
            # load the other body only to measure its head
            other = import_gltf(BODY[src_sex])
            oa = next(o for o in other if o.type == 'ARMATURE')
            ob = max((o for o in other if o.type == 'MESH'), key=lambda o: len(o.data.vertices))
            boxes[src_sex] = head_box(oa, ob)
            for o in other: bpy.data.objects.remove(o, do_unlink=True)
        h = import_hair(fname, boxes[src_sex], dst, arm)
        h.name = 'hair_' + hid if hid != 'beard' else 'beard'
        limit_weights(h)
        kit['hairs'].append(hid)
        kit['tris'][h.name] = tris(h)
    write_zone_uv(body, zones)
    strip_extra(eyes)
    strip_extra(brows)
    for o in (body, eyes, brows):
        limit_weights(o)
        kit['tris'][o.name] = tris(o)
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, sex + '.glb')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', export_animations=False, export_skins=True,
                              export_morph=False, export_image_format='NONE', export_materials='PLACEHOLDER',
                              export_texcoords=True, export_normals=True, export_tangents=False,
                              export_vertex_color='NONE', export_all_influences=False, export_yup=True)
    log('wrote', path, os.path.getsize(path) // 1024, 'KB')
    return kit


if __name__ == '__main__':
    args = sys.argv[1:]
    sexes = ['m', 'f']
    only = None
    if '--only' in args: sexes = [args[args.index('--only') + 1]]
    if '--g' in args: only = args[args.index('--g') + 1].split(',')
    kits = {}
    kp = os.path.join(OUT, 'kit.json')
    if os.path.exists(kp):
        kits = json.load(open(kp))
    for s in sexes:
        kits[s] = build(s, only)
    json.dump(kits, open(kp, 'w'), indent=1, sort_keys=True)
    log('kit.json ok')
