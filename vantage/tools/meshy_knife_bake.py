# Butterfly (Meshy): modelo alto -> leve + mapas cozidos.  python3 -I tools/meshy_knife_bake.py <hi.glb> <pasta_saida> [triângulos]
# Eixos: Meshy(Blender) -> x'=y, y'=-x, z'=z ; ponta em +y (Godot -Z), espessura em x, largura da lâmina em z.
import bpy, math, os, sys, mathutils
args = sys.argv[1:]
HI, OUT = args[0], args[1]; TARGET = int(args[2]) if len(args) > 2 else 12000
os.makedirs(OUT, exist_ok=True)
LEN, TIP_Y, TIP_Z = 0.2523, 0.1185, 0.0026
RES_A, RES_N, RES_R = 2048, 1024, 512
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
bpy.ops.import_scene.gltf(filepath=HI)
hi = [o for o in bpy.data.objects if o.type == "MESH"][0]; hi.name = "hi"
hi.data.transform(hi.matrix_world); hi.parent = None; hi.matrix_world = mathutils.Matrix.Identity(4)
hi.data.transform(mathutils.Matrix(((0, 1, 0, 0), (-1, 0, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1))))
vs = [v.co for v in hi.data.vertices]
ymin = min(v.y for v in vs); ymax = max(v.y for v in vs)
S = LEN / (ymax - ymin)
tipw = [v for v in vs if v.y > ymax - 0.03 * (ymax - ymin)]
tz = (min(v.z for v in tipw) + max(v.z for v in tipw)) / 2
hi.data.transform(mathutils.Matrix.Translation((0, TIP_Y, TIP_Z)) @ mathutils.Matrix.Scale(S, 4) @ mathutils.Matrix.Translation((0, -ymax, -tz)))
print("S", S, "tris hi", sum(len(p.vertices) - 2 for p in hi.data.polygons))
low = hi.copy(); low.data = hi.data.copy(); low.name = "low"; sc.collection.objects.link(low)
low.data.materials.clear()
import bmesh
bm = bmesh.new(); bm.from_mesh(low.data)
bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-6)   # soldar as costuras da UV antes de reduzir: malha fechada
print("bordas depois de soldar", sum(1 for e in bm.edges if e.is_boundary), flush=True)
bm.to_mesh(low.data); bm.free()
bpy.context.view_layer.objects.active = low
for o in bpy.data.objects: o.select_set(False)
low.select_set(True)
tris_hi = sum(len(p.vertices) - 2 for p in hi.data.polygons)
dm = low.modifiers.new("dec", "DECIMATE"); dm.decimate_type = "COLLAPSE"; dm.ratio = TARGET / tris_hi; dm.use_collapse_triangulate = True
bpy.ops.object.modifier_apply(modifier="dec")
print("LOW tris", len(low.data.polygons), flush=True)
bm = bmesh.new(); bm.from_mesh(low.data)
print("bordas do leve", sum(1 for e in bm.edges if e.is_boundary), "nao-manifold", sum(1 for e in bm.edges if not e.is_manifold), flush=True); bm.free()
try: bpy.ops.object.shade_auto_smooth(angle=math.radians(50))
except Exception: bpy.ops.object.shade_smooth()
def tex_mat(name, img):
    m = bpy.data.materials.new(name); m.use_nodes = True
    t = m.node_tree.nodes.new("ShaderNodeTexImage"); t.image = img; m.node_tree.nodes.active = t
    return m
def new_img(name, n, nc=False):
    im = bpy.data.images.new(name, n, n, alpha=False)
    if nc: im.colorspace_settings.name = "Non-Color"
    return im
sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"
sc.render.bake.margin = 6; sc.render.bake.margin_type = "EXTEND"
def bake(kind, img, samples, **kw):
    sc.cycles.samples = samples
    low.data.materials.clear(); low.data.materials.append(tex_mat("b_" + img.name, img))
    for o in bpy.data.objects: o.select_set(False)
    hi.select_set(True); low.select_set(True); bpy.context.view_layer.objects.active = low
    bpy.ops.object.bake(type=kind, use_selected_to_active=True, cage_extrusion=0.0012, max_ray_distance=0.004, use_clear=True, **kw)
    img.filepath_raw = os.path.join(OUT, img.name + ".png"); img.file_format = "PNG"; img.save()
    print("BAKED", img.name, flush=True)
bake("DIFFUSE", new_img("albedo", RES_A), 4, pass_filter={"COLOR"})
bake("NORMAL", new_img("normal", RES_N, True), 4, normal_space="TANGENT")
bake("ROUGHNESS", new_img("rough", RES_R, True), 1)
nt = hi.data.materials[0].node_tree
pr = [n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"][0]; out = [n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"][0]
em = nt.nodes.new("ShaderNodeEmission")
if pr.inputs["Metallic"].links: nt.links.new(pr.inputs["Metallic"].links[0].from_socket, em.inputs["Color"])
else:
    v = pr.inputs["Metallic"].default_value; em.inputs["Color"].default_value = (v, v, v, 1)
nt.links.new(em.outputs[0], out.inputs["Surface"])
bake("EMIT", new_img("metal", RES_R, True), 1)
bpy.data.objects.remove(hi, do_unlink=True)
low.data.materials.clear()
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "low.blend"))
print("FEITO", flush=True)
