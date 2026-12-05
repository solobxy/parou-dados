# Karambit (Meshy): modelo alto -> leve + mapas cozidos + glb com pivôs (knife, grip_r, ring_c).
# python3 -I tools/meshy_karambit_bake.py <hi.glb> <pasta_saida> [triângulos]
# Eixos: Meshy(Blender): comprimento em z (anel em cima), curva em x (ponta em -x), espessura em y.
# Jogo: x' = y, y'(Blender) = -x, z' = z  ->  anel em +y do jogo, lâmina a curvar para -z (frente).
import bpy, bmesh, math, os, sys, mathutils
args = sys.argv[1:]
HI, OUT = args[0], args[1]; TARGET = int(args[2]) if len(args) > 2 else 18000
os.makedirs(OUT, exist_ok=True)
LEN = 0.192                       # do topo do anel à ponta (m): igual à karambit atual
RES_A, RES_N, RES_R = 2048, 1024, 512
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
bpy.ops.import_scene.gltf(filepath=HI)
hi = [o for o in bpy.data.objects if o.type == "MESH"][0]; hi.name = "hi"
hi.data.transform(hi.matrix_world); hi.parent = None; hi.matrix_world = mathutils.Matrix.Identity(4)
hi.data.transform(mathutils.Matrix(((0, 1, 0, 0), (-1, 0, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1))))
vs = [v.co.copy() for v in hi.data.vertices]
zmin = min(v.z for v in vs); zmax = max(v.z for v in vs)
S = LEN / (zmax - zmin)
# anel: vértices do topo; o centro do furo = centro da caixa do anel
ring = [v for v in vs if v.z > zmin + 0.80 * (zmax - zmin)]
rcx = (min(v.x for v in ring) + max(v.x for v in ring)) / 2; rcy = (min(v.y for v in ring) + max(v.y for v in ring)) / 2
rcz = (min(v.z for v in ring) + max(v.z for v in ring)) / 2
# cabo: centro do corte entre 0,35 e 0,62 do comprimento (zona do punho)
gz0 = zmin + 0.40 * (zmax - zmin); gz1 = zmin + 0.62 * (zmax - zmin)
gr = [v for v in vs if gz0 < v.z < gz1]
gcy = (min(v.y for v in gr) + max(v.y for v in gr)) / 2        # eixo 'curva' (jogo z, com sinal trocado)
gcz = (gz0 + gz1) / 2
gcx = (min(v.x for v in gr) + max(v.x for v in gr)) / 2
print("anel", rcx, rcy, rcz, "punho", gcx, gcy, gcz, "S", S, flush=True)
# centrar no punho (x espessura, y curva, z altura) e escalar
hi.data.transform(mathutils.Matrix.Scale(S, 4) @ mathutils.Matrix.Translation((-gcx, -gcy, -gcz)))
RING_C = (0.0, (rcy - gcy) * S, (rcz - gcz) * S)               # Blender
print("ring_c Blender", RING_C, flush=True)
low = hi.copy(); low.data = hi.data.copy(); low.name = "low"; sc.collection.objects.link(low)
low.data.materials.clear()
bm = bmesh.new(); bm.from_mesh(low.data)
bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-7 * 1.0)   # soldar as costuras da UV antes de reduzir
print("bordas depois de soldar", sum(1 for e in bm.edges if e.is_boundary), flush=True)
bm.to_mesh(low.data); bm.free()
bpy.context.view_layer.objects.active = low
for o in bpy.data.objects: o.select_set(False)
low.select_set(True)
tris_hi = sum(len(p.vertices) - 2 for p in hi.data.polygons)
dm = low.modifiers.new("dec", "DECIMATE"); dm.decimate_type = "COLLAPSE"; dm.ratio = TARGET / tris_hi; dm.use_collapse_triangulate = True
bpy.ops.object.modifier_apply(modifier="dec")
print("hi tris", tris_hi, "LOW tris", len(low.data.polygons), flush=True)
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
# glb: nó 'knife' com a malha 'blade', grip_r na origem e ring_c no centro do anel
low.data.materials.clear(); m = bpy.data.materials.new("baked"); m.use_nodes = True; low.data.materials.append(m)
low.name = "blade"
def empty(name, loc, parent=None):
    e = bpy.data.objects.new(name, None); e.location = loc; sc.collection.objects.link(e)
    if parent: e.parent = parent
    return e
root = empty("knife", (0, 0, 0)); low.parent = root
empty("grip_r", (0, 0, 0), root); empty("ring_c", RING_C, root)
bpy.context.view_layer.update()
for o in bpy.data.objects: o.select_set(True)
bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, "low.glb"), export_format="GLB", use_selection=False, export_yup=True, export_apply=True,
                          export_normals=True, export_tangents=True, export_texcoords=True, export_materials="EXPORT", export_image_format="NONE")
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "low.blend"))
print("FEITO", flush=True)
