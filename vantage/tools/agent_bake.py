# Agente (Meshy image-to-3d, T-pose) -> modelo leve + mapas cozidos. Generaliza nyx_bake.py para os dois corpos do kit.
# python3 -I tools/agent_bake.py <hi.glb> <pasta_saida> <m|f> [triângulos]
# Escala do esqueleto do jogo (m: 1,82 m / f: 1,78 m, pés em z=-0,035). As mãos (m |x|>0,68, f |x|>0,612) saem: usam-se as luvas do jogo.
import bpy, bmesh, math, os, sys, mathutils
args = sys.argv[1:]
HI, OUT, SEX = args[0], args[1], args[2]; TARGET = int(args[3]) if len(args) > 3 else 15000
os.makedirs(OUT, exist_ok=True)
H, FOOT, WRIST = {"m": (1.82, -0.035, 0.68), "f": (1.78, -0.035, 0.612)}[SEX]
RES_A, RES_N, RES_R = 2048, 1024, 512  # albedo cozido a 2048, o pack reduz para 1024 (orçamento Android)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
bpy.ops.import_scene.gltf(filepath=HI)
hi = [o for o in bpy.data.objects if o.type == "MESH"][0]; hi.name = "hi"
hi.data.transform(hi.matrix_world); hi.parent = None; hi.matrix_world = mathutils.Matrix.Identity(4)
vs = [v.co for v in hi.data.vertices]
zmin = min(v.z for v in vs); zmax = max(v.z for v in vs)
S = H / (zmax - zmin)
hi.data.transform(mathutils.Matrix.Translation((0, 0, FOOT)) @ mathutils.Matrix.Scale(S, 4) @ mathutils.Matrix.Translation((0, 0, -zmin)))
print("S", S, "tris", sum(len(p.vertices) - 2 for p in hi.data.polygons), flush=True)
low = hi.copy(); low.data = hi.data.copy(); low.name = "low"; sc.collection.objects.link(low)
low.data.materials.clear()
bm = bmesh.new(); bm.from_mesh(low.data)
bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-6)
bm.faces.ensure_lookup_table()
dele = [f for f in bm.faces if abs(f.calc_center_median().x) > WRIST]
bmesh.ops.delete(bm, geom=dele, context="FACES")
for v in [v for v in bm.verts if not v.link_faces]: bm.verts.remove(v)
# pedaços soltos (restos das mãos): ficar só com a maior ilha
bm.faces.ensure_lookup_table()
seen = set(); islands = []
for f in bm.faces:
    if f in seen: continue
    st = [f]; seen.add(f); isl = []
    while st:
        c = st.pop(); isl.append(c)
        for e in c.edges:
            for n in e.link_faces:
                if n not in seen: seen.add(n); st.append(n)
    islands.append(isl)
islands.sort(key=len, reverse=True)
print("ilhas", len(islands), [len(i) for i in islands[:4]], flush=True)
bmesh.ops.delete(bm, geom=[f for i in islands[1:] for f in i], context="FACES")
for v in [v for v in bm.verts if not v.link_faces]: bm.verts.remove(v)
bm.to_mesh(low.data); bm.free()
bpy.context.view_layer.objects.active = low
for o in bpy.data.objects: o.select_set(False)
low.select_set(True)
tris_hi = sum(len(p.vertices) - 2 for p in low.data.polygons)
dm = low.modifiers.new("dec", "DECIMATE"); dm.decimate_type = "COLLAPSE"; dm.ratio = TARGET / tris_hi; dm.use_collapse_triangulate = True
bpy.ops.object.modifier_apply(modifier="dec")
bm = bmesh.new(); bm.from_mesh(low.data)
print("LOW tris", len(low.data.polygons), "bordas", sum(1 for e in bm.edges if e.is_boundary), flush=True); bm.free()
def tex_mat(name, img):
    m = bpy.data.materials.new(name); m.use_nodes = True
    t = m.node_tree.nodes.new("ShaderNodeTexImage"); t.image = img; m.node_tree.nodes.active = t
    return m
def new_img(name, n, nc=False):
    im = bpy.data.images.new(name, n, n, alpha=False)
    if nc: im.colorspace_settings.name = "Non-Color"
    return im
sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"
sc.render.bake.margin = 8; sc.render.bake.margin_type = "EXTEND"
def bake(kind, img, samples, **kw):
    sc.cycles.samples = samples
    low.data.materials.clear(); low.data.materials.append(tex_mat("b_" + img.name, img))
    for o in bpy.data.objects: o.select_set(False)
    hi.select_set(True); low.select_set(True); bpy.context.view_layer.objects.active = low
    bpy.ops.object.bake(type=kind, use_selected_to_active=True, cage_extrusion=0.012, max_ray_distance=0.04, use_clear=True, **kw)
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
