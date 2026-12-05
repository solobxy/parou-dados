# Butterfly (Meshy): separa lâmina / cabo seguro / cabo que abre, tapa os cortes e exporta com pivôs.
# python3 -I tools/meshy_knife_split.py <pasta_bake>   (lê low.blend, escreve low.glb)
import bpy, bmesh, math, os, sys, mathutils
OUT = sys.argv[1]
CUT = -0.0084                      # y de Blender (= -z do Godot): corte entre lâmina e cabos
PA = (0.0, -0.0145, 0.01015)       # pivô A (parafuso de cima): lâmina + cabo que abre
PB = (0.0, -0.0145, -0.0010)       # pivô B (parafuso de baixo): cabo que abre
bpy.ops.wm.open_mainfile(filepath=os.path.join(OUT, "low.blend"))
sc = bpy.context.scene
low = bpy.data.objects["low"]
import numpy as np
from PIL import Image
_a = np.asarray(Image.open(os.path.join(OUT, "albedo.png")).convert("L").resize((128, 128), Image.BILINEAR)).astype(np.float32)
_k = 6; _best = (1e9, 0, 0)       # bloco escuro e liso: cor das tampas (cortes que só se veem a abrir a faca)
for _y in range(0, 128 - _k, 3):
    for _x in range(0, 128 - _k, 3):
        _b = _a[_y:_y + _k, _x:_x + _k]; _sc = _b.mean() + _b.std() * 3
        if _sc < _best[0]: _best = (_sc, _x + _k / 2, _y + _k / 2)
DARK_UV = (_best[1] / 128.0, 1.0 - _best[2] / 128.0)
print("UV escuro", DARK_UV)
bm = bmesh.new(); bm.from_mesh(low.data)
bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-6)   # o glTF parte os vértices nas costuras da UV: soldar
nb0 = sum(1 for e in bm.edges if e.is_boundary)
bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, CUT, 0), plane_no=(0, 1, 0))
hand = [f for f in bm.faces if f.calc_center_median().y < CUT]
g = set(hand)
for f in hand: g.update(f.edges); g.update(f.verts)
bmesh.ops.bisect_plane(bm, geom=list(g), plane_co=(0, 0, 0), plane_no=(1, 0, 0))
def part(f):
    c = f.calc_center_median()
    if c.y > CUT: return 0          # lâmina
    return 1 if c.x < 0 else 2      # 1 = seguro (perto), 2 = cabo que abre (longe)
bm.faces.ensure_lookup_table()
for f in bm.faces: f.hide = False
ids = [part(f) for f in bm.faces]
bm.to_mesh(low.data); bm.free()
print("arestas abertas antes", nb0)
names = {0: "blade", 1: "safe_m", 2: "bite_m"}
objs = {}
for pid in (0, 1, 2):
    bm = bmesh.new(); bm.from_mesh(low.data); bm.faces.ensure_lookup_table()
    dele = [f for f, i in zip(bm.faces, ids) if i != pid]
    bmesh.ops.delete(bm, geom=dele, context="FACES")
    for v in [v for v in bm.verts if not v.link_faces]: bm.verts.remove(v)
    me = bpy.data.meshes.new(names[pid]); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(names[pid], me); sc.collection.objects.link(o); objs[pid] = o
bpy.data.objects.remove(low, do_unlink=True)
# tampar os cortes: UV de cada tampa = ponto único (cor lisa do vizinho)
for pid, o in objs.items():
    bm = bmesh.new(); bm.from_mesh(o.data); uvl = bm.loops.layers.uv.active
    old = set(f.index for f in bm.faces)
    be = [e for e in bm.edges if e.is_boundary]
    print(names[pid], "faces", len(bm.faces), "arestas de corte", len(be))
    res = bmesh.ops.triangle_fill(bm, edges=be, use_beauty=True)
    new = [f for f in res["geom"] if isinstance(f, bmesh.types.BMFace)]
    for f in new:
        f.smooth = False
        for l in f.loops: l[uvl].uv = DARK_UV
    bmesh.ops.dissolve_degenerate(bm, dist=1e-7, edges=bm.edges[:])
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.normal_update()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    print("  tampas", len(new))
    bm.to_mesh(o.data); bm.free()
    o.data.validate(verbose=True, clean_customdata=False)
    m = bpy.data.materials.new("baked"); m.use_nodes = True; o.data.materials.append(m)
def empty(name, loc, parent=None):
    e = bpy.data.objects.new(name, None); e.location = loc; sc.collection.objects.link(e)
    if parent: e.parent = parent; e.matrix_parent_inverse = parent.matrix_world.inverted()
    return e
root = empty("knife", (0, 0, 0))
safe = empty("safe", PA, root); assy = empty("assy", PA, root); bite = empty("bite", PB, assy)
bpy.context.view_layer.update()
for pid, par in ((0, assy), (1, safe), (2, bite)):
    o = objs[pid]; o.parent = par; o.matrix_parent_inverse = par.matrix_world.inverted()
empty("grip_r", (0, -0.07, 0.0), root)
for o in objs.values():
    for q in bpy.data.objects: q.select_set(False)
    o.select_set(True); bpy.context.view_layer.objects.active = o
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(50))
for o in bpy.data.objects: o.select_set(True)
bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, "low.glb"), export_format="GLB", use_selection=False, export_yup=True, export_apply=True,
                          export_normals=True, export_tangents=True, export_texcoords=True, export_materials="EXPORT", export_image_format="NONE")
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "split.blend"))
print("FEITO")
