#!/usr/bin/env python3
"""Convert third-party CC0 models (FBX/OBJ/GLB/BLEND) into normalized GLBs for TURF with Blender (bpy).

Each output: metres, +Y up (glTF), origin at bottom centre, front facing +Z, scaled to a target height.
Usage: python3 tools/props_convert.py   (reads the PROPS table below)
"""
import os, sys, math
import bpy, mathutils

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'game', 'assets', 'props')
Q = '/home/claude/dl/cc0/q1'
HI = Q + '/lowpoly-house-interior-pack/ultimate_house_interior_pack_-_june_2020/Ultimate House Interior Pack - June 2020/FBX/'
FP = Q + '/furniture-low-poly/Furniture Pack by @Quaternius/Furniture Pack by @Quaternius/FBX/'
M = '/home/claude/dl/m/'
ARC = M + 'mini-arcade/ format/'
FOOD = Q + '/low-poly-food-pack/ultimate_food_pack_by_quaternius/Ultimate Food Pack - Oct 2019/FBX/'
GUN = Q + '/low-poly-guns-pack/ultimate_gun_pack_by_quaternius/Ultimate Gun Pack - July 2019/FBX/'

# name: (source, target height m, extra yaw deg)
PROPS = {
    'sofa': (HI + 'Couch_Large2.fbx', 0.85, 0),
    'armchair': (HI + 'Couch_Small1.fbx', 0.85, 0),
    'coffee_table': (FP + 'CoffeeTable.fbx', 0.45, 0),
    'dining_table': (FP + 'Table.fbx', 0.76, 0),
    'chair': (HI + 'Chair_1.fbx', 0.95, 0),
    'kitchen_counter': (HI + 'Kitchen_3Drawers.fbx', 0.92, 0),
    'kitchen_sink': (HI + 'Kitchen_Sink.fbx', 0.92, 0),
    'oven': (HI + 'Kitchen_Oven.fbx', 0.92, 0),
    'fridge': (HI + 'Kitchen_Fridge.fbx', 1.85, 0),
    'bed': (HI + 'Bed_King.fbx', 0.62, 0),
    'bed_single': (HI + 'Bed_Single.fbx', 0.62, 0),
    'closet': (FP + 'Closet.fbx', 2.0, 0),
    'nightstand': (HI + 'NightStand_1.fbx', 0.52, 0),
    'plant': (HI + 'Houseplant_3.fbx', 1.05, 0),
    'plant_small': (HI + 'Houseplant_1.fbx', 0.6, 0),
    'lamp': (HI + 'Light_Floor1.fbx', 1.7, 0),
    'bookshelf': (HI + 'Bookshelf.fbx', 2.0, 0),
    'shelf': (HI + 'Shelf_Large.fbx', 2.0, 0),
    'tv_cabinet': (HI + 'Drawer_5.fbx', 0.55, 0),
    'toilet': (HI + 'Bathroom_Toilet.fbx', 0.8, 0),
    'bathtub': (HI + 'Bathroom_Bathtub.fbx', 0.6, 0),
    'washer': (HI + 'Bathroom_WashingMachine.fbx', 0.9, 0),
    'trash_can': (HI + 'Trashcan_Large.fbx', 0.9, 0),
    'ceiling_light': (HI + 'Light_Ceiling1.fbx', 0.35, 0),
    'chandelier': (HI + 'Light_Chandelier.fbx', 0.9, 0),
    'rug': (HI + 'Carpet_1.fbx', 0.02, 0),
    'mirror': (HI + 'Bathroom_Mirror1.fbx', 1.0, 0),
    'stool': (HI + 'Stool.fbx', 0.7, 0),
    'slot_machine': (ARC + 'gambling-machine.glb', 1.75, 0),
    'vending': (ARC + 'vending-machine.glb', 1.95, 0),
    'cash_register': (ARC + 'cash-register.glb', 0.35, 0),
    'claw_machine': (ARC + 'claw-machine.glb', 1.9, 0),
    'knife': (M + 'a-basic-knife/basic_knife_glb/basic_knife.glb', -0.3, 0),
    'pistol': (GUN + 'Pistol_1.fbx', -0.2, 0),
    'revolver': (GUN + 'Revolver_1.fbx', -0.27, 0),
    'smg': (GUN + 'SubmachineGun_1.fbx', -0.42, 0),
    'sawn_off': (GUN + 'Shotgun_SawedOff.fbx', -0.5, 0),
    'burger': (FOOD + 'Burger.fbx', 0.09, 0),
}

def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def load(src):
    ext = src.lower().rsplit('.', 1)[1]
    if ext == 'fbx': bpy.ops.import_scene.fbx(filepath=src)
    elif ext in ('glb', 'gltf'): bpy.ops.import_scene.gltf(filepath=src)
    elif ext == 'obj': bpy.ops.wm.obj_import(filepath=src)
    elif ext == 'blend':
        with bpy.data.libraries.load(src) as (a, b): b.objects = a.objects
        for o in b.objects:
            if o and o.type == 'MESH': bpy.context.scene.collection.objects.link(o)
    meshes = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    for o in list(bpy.context.scene.objects):
        if o.type not in ('MESH', 'EMPTY'): bpy.data.objects.remove(o)
    return meshes

def normalize(meshes, height, yaw):
    bpy.ops.object.select_all(action='DESELECT')
    for o in meshes: o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    # bake parents/transforms into the meshes, then join
    bpy.ops.object.parent_clear(type='CLEAR_KEEP_TRANSFORM')
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    if len(meshes) > 1: bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    for o in list(bpy.context.scene.objects):
        if o is not ob: bpy.data.objects.remove(o)
    if yaw: ob.rotation_euler = (0, 0, math.radians(yaw)); bpy.ops.object.transform_apply(rotation=True)
    bb = [ob.matrix_world @ mathutils.Vector(c) for c in ob.bound_box]
    mn = mathutils.Vector((min(v.x for v in bb), min(v.y for v in bb), min(v.z for v in bb)))
    mx = mathutils.Vector((max(v.x for v in bb), max(v.y for v in bb), max(v.z for v in bb)))
    size = mx - mn
    s = 1.0
    if height:
        s = height / max(size.z, 1e-4)
        if 0 < height < 0.05: s = 2.0 / max(size.x, size.y)   # flat things (rugs): scale by width
    if height and height < 0: s = -height / max(size.x, size.y, size.z)
    for v in ob.data.vertices:
        v.co = (v.co - mathutils.Vector(((mn.x + mx.x) / 2, (mn.y + mx.y) / 2, mn.z))) * s
    ob.location = (0, 0, 0)
    ob.data.update()
    # negative scales in the sources flip faces: make normals point outwards again
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode='OBJECT')
    for poly in ob.data.polygons: poly.use_smooth = False
    # FBX sources come in with alpha 0 (transparency field): force opaque
    for mat in ob.data.materials:
        if not mat: continue
        mat.diffuse_color[3] = 1.0
        try: mat.blend_method = 'OPAQUE'
        except Exception: pass
        if mat.use_nodes:
            for nd in mat.node_tree.nodes:
                if nd.type == 'BSDF_PRINCIPLED':
                    nd.inputs['Alpha'].default_value = 1.0
                    for l in list(nd.inputs['Alpha'].links): mat.node_tree.links.remove(l)
                    if nd.inputs.get('Roughness') and not nd.inputs['Roughness'].links: nd.inputs['Roughness'].default_value = 0.65
    return ob, size * s

def bake_vertex_colors(ob):
    """Flat-coloured models: put each material's colour in a vertex colour and keep one material
    (one draw call per prop, one shader on the phone). Textured models are left alone."""
    mats = [m for m in ob.data.materials if m]
    for m in mats:
        if m.use_nodes and any(n.type == 'TEX_IMAGE' for n in m.node_tree.nodes): return False
    cols = []
    for m in ob.data.materials:
        c = (0.6, 0.6, 0.6, 1.0)
        if m:
            c = tuple(m.diffuse_color)
            if m.use_nodes:
                for nd in m.node_tree.nodes:
                    if nd.type == 'BSDF_PRINCIPLED': c = tuple(nd.inputs['Base Color'].default_value)
        cols.append((c[0], c[1], c[2], 1.0))
    me = ob.data
    attr = me.color_attributes.new(name='Col', type='FLOAT_COLOR', domain='CORNER')
    for poly in me.polygons:
        col = cols[poly.material_index] if poly.material_index < len(cols) else (0.6, 0.6, 0.6, 1.0)
        for li in poly.loop_indices: attr.data[li].color = col
    me.materials.clear()
    vc = bpy.data.materials.new('VC')
    vc.use_nodes = True
    nt = vc.node_tree
    bsdf = [n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'][0]
    vcol = nt.nodes.new('ShaderNodeVertexColor'); vcol.layer_name = 'Col'
    nt.links.new(vcol.outputs['Color'], bsdf.inputs['Base Color'])
    bsdf.inputs['Roughness'].default_value = 0.7
    me.materials.append(vc)
    return True

def export(name):
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, name + '.glb')
    bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', export_yup=True, export_apply=True, export_animations=False)
    return path

LAMP = M + 'lamp-post-bench-trashcan/LampPostBenchTrashCan/GLTF/LampPostTrachCanBench.gltf'
# name: (source, object names to keep (prefix match), target height)
MULTI = {
    'street_lamp': (LAMP, ['LampPost_1', 'LampPostLight'], 5.6),
    'street_lamp_double': (LAMP, ['LampPost_2', 'LampPostLight'], 5.6),
    'bench': (LAMP, ['Bench'], 0.85),
    'street_bin': (LAMP, ['TrashCan', 'TrashCanLid'], 1.0),
    'control_box': (LAMP, ['ControlBox_1', 'ControlBoxDoor_1', 'ControlBoxSwitch_1', 'ControlBoxCircuit_1'], 1.3),
}

def extract(name, src, keep, h):
    reset()
    load(src)
    obs = [o for o in bpy.context.scene.objects if o.type == 'MESH' and any(o.name == k or o.name.startswith(k + '.') for k in keep)]
    for o in list(bpy.context.scene.objects):
        if o not in obs: bpy.data.objects.remove(o)
    if not obs: print('NO OBJ', name); return
    ob, sz = normalize(obs, h, 0)
    export(name)
    print('%-16s %.2f x %.2f x %.2f m' % (name, sz.x, sz.y, sz.z))

if __name__ == '__main__':
    if sys.argv[1:2] == ['vehicles']:
        pass
    elif sys.argv[1:2] == ['multi']:
        for n, (src, keep, h) in MULTI.items(): extract(n, src, keep, h)
        sys.exit(0)
    only = set(sys.argv[1:])
    for name, (src, h, yaw) in ({} if sys.argv[1:2] == ['vehicles'] else PROPS).items():
        if only and name not in only: continue
        if not os.path.exists(src): print('MISSING', name, src); continue
        reset()
        ms = load(src)
        if not ms: print('NO MESH', name); continue
        ob, sz = normalize(ms, h, yaw)
        bake_vertex_colors(ob)
        export(name)
        print('%-16s %.2f x %.2f x %.2f m  tris %d' % (name, sz.x, sz.y, sz.z, sum(len(p.vertices) - 2 for p in ob.data.polygons)))

# ---- vehicles: body + one wheel, plus wheel positions -------------------------------------------------
VEH = '/home/claude/dl/m/free-low-poly-vehicles-pack/free_low_poly_vehicles_pack_by_rgsdev/Free Low Poly Vehicles Pack by Rgsdev/'
CARS = {'Hatchback': 0.82, 'Sedan': 0.88, 'Pickup': 0.9, 'SUV': 0.88, 'Muscle': 0.88, 'Sports': 0.86, 'Roadster': 0.86, 'Limousine': 0.88, 'Police Sedan': 0.88, 'Taxi': 0.88, 'Van': 0.9}

def vehicles():
    import json
    meta = {}
    for name, sc in CARS.items():
        src = VEH + name + '/' + name + '.fbx'
        if not os.path.exists(src): print('MISSING', name); continue
        reset(); bpy.ops.import_scene.fbx(filepath=src)
        body = None; wheels = []
        for o in bpy.context.scene.objects:
            if o.type != 'MESH': continue
            if 'wheel' in o.name.lower(): wheels.append(o)
            else: body = o
        def opaque(ob):
            for mat in ob.data.materials:
                if not mat: continue
                mat.diffuse_color[3] = 1.0
                if mat.use_nodes:
                    for nd in mat.node_tree.nodes:
                        if nd.type == 'BSDF_PRINCIPLED':
                            nd.inputs['Alpha'].default_value = 1.0
                            for l in list(nd.inputs['Alpha'].links): mat.node_tree.links.remove(l)
        wpos = []
        for w in wheels:
            bb = [w.matrix_world @ mathutils.Vector(c) for c in w.bound_box]
            c = mathutils.Vector([sum(v[i] for v in bb) / 8 for i in range(3)])
            wpos.append([round(c.x * sc, 3), round(c.z * sc, 3), round(-c.y * sc, 3), 'front' in w.name.lower()])  # godot x, y, z
            rad = (max(v.z for v in bb) - min(v.z for v in bb)) / 2 * sc
        # body: origin at ground under centre, scaled
        for ob in [body] + wheels:
            bpy.ops.object.select_all(action='DESELECT'); ob.select_set(True); bpy.context.view_layer.objects.active = ob
            bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
            opaque(ob)
        for v in body.data.vertices: v.co = v.co * sc
        body.data.update()
        for o in list(bpy.context.scene.objects):
            if o is not body: bpy.data.objects.remove(o)
        slug = name.lower().replace(' ', '_')
        bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, 'car_%s.glb' % slug), export_format='GLB', export_yup=True)
        # one wheel centred at the origin
        reset(); bpy.ops.import_scene.fbx(filepath=src)
        w = [o for o in bpy.context.scene.objects if o.type == 'MESH' and 'wheel front left' in o.name.lower()][0]
        for o in list(bpy.context.scene.objects):
            if o is not w: bpy.data.objects.remove(o)
        bpy.ops.object.select_all(action='DESELECT'); w.select_set(True); bpy.context.view_layer.objects.active = w
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        bb = [mathutils.Vector(c) for c in w.bound_box]
        c = mathutils.Vector([sum(v[i] for v in bb) / 8 for i in range(3)])
        for v in w.data.vertices: v.co = (v.co - c) * sc
        w.data.update(); opaque(w)
        bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, 'wheel_%s.glb' % slug), export_format='GLB', export_yup=True)
        meta[slug] = {'wheels': wpos, 'radius': round(rad, 3)}
        print('car', slug, wpos[0], round(rad, 3))
    json.dump(meta, open(os.path.join(ROOT, 'game', 'data', 'cars_meta.json'), 'w'), indent=1)

if __name__ == '__main__' and sys.argv[1:2] == ['vehicles']:
    vehicles()
