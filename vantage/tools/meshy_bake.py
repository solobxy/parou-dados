# Azulejo (Caravela): modelo do Meshy (500k triângulos) -> modelo leve para o jogo + mapas cozidos.
# python3 -I tools/meshy_bake.py <hi.glb> <pasta_saida> [triângulos]
# Saída: low.glb (gun + mag + vazios), albedo/normal/rough/metal PNG (com .hi do Meshy como fonte).
import bpy, bmesh, math, os, sys, mathutils
from mathutils.bvhtree import BVHTree

HI, OUT = sys.argv[-3] if len(sys.argv) > 3 else sys.argv[1], None
args = [a for a in sys.argv[1:]]
HI = args[0]; OUT = args[1]; TARGET = int(args[2]) if len(args) > 2 else 25000
os.makedirs(OUT, exist_ok=True)
RES_A, RES_N, RES_R = 2048, 2048, 1024
S = 1.048 / 1.9027          # comprimento do modelo base (1,048 m) / comprimento do Meshy
YSHIFT = 0.116              # coronha em y=-0,408 e boca em y=+0,640 (frame da vanguard)
BORE_Z = 0.002              # eixo do cano (como a vanguard)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
bpy.ops.import_scene.gltf(filepath=HI)
hi = [o for o in bpy.data.objects if o.type == "MESH"][0]; hi.name = "hi"
hi.data.transform(hi.matrix_world); hi.parent = None; hi.matrix_world = mathutils.Matrix.Identity(4)
# Meshy: boca em -X, cima +Z  ->  nosso: boca em +Y, cima +Z
M = mathutils.Matrix.Translation((0, YSHIFT, 0)) @ mathutils.Matrix.Scale(S, 4) @ mathutils.Matrix.Rotation(math.radians(-90), 4, "Z")
hi.data.transform(M)
# eixo do cano: centro em z da ponta da boca
vs = [v.co for v in hi.data.vertices]
ytip = max(v.y for v in vs)
win = [v for v in vs if v.y > ytip - 0.012]
zc = (min(v.z for v in win) + max(v.z for v in win)) / 2
ZSHIFT = BORE_Z - zc
hi.data.transform(mathutils.Matrix.Translation((0, 0, ZSHIFT)))
mn = [min(v.co[i] for v in hi.data.vertices) for i in range(3)]; mx = [max(v.co[i] for v in hi.data.vertices) for i in range(3)]
print("HI", len(hi.data.polygons), [round(a, 3) for a in mn], [round(a, 3) for a in mx], "ytip", round(ytip, 3), "ZSHIFT", round(ZSHIFT, 4))

# ---- modelo leve
low = hi.copy(); low.data = hi.data.copy(); low.name = "low"; sc.collection.objects.link(low)
low.data.materials.clear()
bpy.context.view_layer.objects.active = low
for o in bpy.data.objects: o.select_set(False)
low.select_set(True)
tris_hi = sum(len(p.vertices) - 2 for p in hi.data.polygons)
dm = low.modifiers.new("dec", "DECIMATE"); dm.decimate_type = "COLLAPSE"; dm.ratio = TARGET / tris_hi; dm.use_collapse_triangulate = True
bpy.ops.object.modifier_apply(modifier="dec")
print("LOW tris", len(low.data.polygons))
try: bpy.ops.object.shade_auto_smooth(angle=math.radians(50))
except Exception as e:
    print("auto smooth indisponível:", e); bpy.ops.object.shade_smooth()

# ---- UV: o Meshy já traz um atlas limpo (458 ilhas grandes); a redução (collapse) conserva-o por interpolação
uv = low.data.uv_layers.active.data
bad = 0
for p in low.data.polygons:
    pts = [uv[l].uv for l in p.loop_indices]
    area = sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1] for i in range(len(pts)))
    if area <= 0: bad += 1
print("UV faces invertidas:", bad, "de", len(low.data.polygons), flush=True)

# ---- materiais de cozedura
def tex_mat(name, img):
    m = bpy.data.materials.new(name); m.use_nodes = True
    t = m.node_tree.nodes.new("ShaderNodeTexImage"); t.image = img; m.node_tree.nodes.active = t
    return m
def new_img(name, n, nc=False):
    im = bpy.data.images.new(name, n, n, alpha=False)
    if nc: im.colorspace_settings.name = "Non-Color"
    return im

cores = max(1, os.cpu_count() or 1)
sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"
B = sc.render.bake
B.margin = 8; B.margin_type = "EXTEND"
def bake(kind, img, samples, **kw):
    sc.cycles.samples = samples
    low.data.materials.clear(); low.data.materials.append(tex_mat("b_" + img.name, img))
    for o in bpy.data.objects: o.select_set(False)
    hi.select_set(True); low.select_set(True); bpy.context.view_layer.objects.active = low
    bpy.ops.object.bake(type=kind, use_selected_to_active=True, cage_extrusion=0.008, max_ray_distance=0.02, use_clear=True, **kw)
    img.filepath_raw = os.path.join(OUT, img.name + ".png"); img.file_format = "PNG"; img.save()
    print("BAKED", img.name, flush=True)

alb = new_img("albedo", RES_A)
bake("DIFFUSE", alb, 4, pass_filter={"COLOR"})
nrm = new_img("normal", RES_N, True)
bake("NORMAL", nrm, 4, normal_space="TANGENT")
rough = new_img("rough", RES_R, True)
bake("ROUGHNESS", rough, 1)
# metálico: não há tipo próprio -> emissão
hm = hi.data.materials[0]; nt = hm.node_tree
pr = [n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"][0]; out = [n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"][0]
em = nt.nodes.new("ShaderNodeEmission")
if pr.inputs["Metallic"].links: nt.links.new(pr.inputs["Metallic"].links[0].from_socket, em.inputs["Color"])
else:
    v = pr.inputs["Metallic"].default_value; em.inputs["Color"].default_value = (v, v, v, 1)
nt.links.new(em.outputs[0], out.inputs["Surface"])
metal = new_img("metal", RES_R, True)
bake("EMIT", metal, 1)
nt.links.new(pr.outputs[0], out.inputs["Surface"]); nt.nodes.remove(em)

# ---- separar o carregador (polígono na vista lateral do render de alinhamento)
POLY = [(788,170),(768,215),(748,260),(722,305),(685,345),(650,358),(638,368),(735,482),(765,470),(800,435),(835,390),(868,335),(890,285),(903,230),(898,185),(898,170)]
def to_px(co):
    X = -(co.y - YSHIFT) / S; Z = (co.z - ZSHIFT) / S
    return 800 + X * 762, 250 - (Z - 0.001) * 762
def inside(pt):
    x, y = pt; c = False; n = len(POLY)
    for i in range(n):
        x1, y1 = POLY[i]; x2, y2 = POLY[(i + 1) % n]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1: c = not c
    return c
bm = bmesh.new(); bm.from_mesh(low.data)
for f in bm.faces: f.select = inside(to_px(f.calc_center_median())) and abs(f.calc_center_median().x) < 0.06
bm.to_mesh(low.data); bm.free()
bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.separate(type="SELECTED"); bpy.ops.object.mode_set(mode="OBJECT")
parts = [o for o in bpy.data.objects if o.name.startswith("low")]
parts.sort(key=lambda o: len(o.data.polygons))
mag, gun = parts[0], parts[-1]
mag.name = "mag"; gun.name = "gun"; mag.data.name = "mag"; gun.data.name = "gun"
print("PARTES gun", len(gun.data.polygons), "mag", len(mag.data.polygons))

# ---- vazios (espaço Blender; Godot = x, z, -y)
for nm, loc in (("muzzle", (0, ytip, BORE_Z)), ("grip_r", (0, -0.115, -0.10)), ("grip_l", (0, 0.27, -0.03)), ("eject", (0.042, 0.0, BORE_Z))):
    e = bpy.data.objects.new(nm, None); e.location = loc; sc.collection.objects.link(e)
# material neutro (o jogo substitui por um shader)
for o in (gun, mag):
    o.data.materials.clear(); m = bpy.data.materials.new("baked"); m.use_nodes = True; o.data.materials.append(m)
for o in list(bpy.data.objects):
    if o.type == "MESH" and o.name not in ("gun", "mag"): bpy.data.objects.remove(o, do_unlink=True)
for o in bpy.data.objects: o.select_set(True)
bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, "low.glb"), export_format="GLB", use_selection=False, export_yup=True, export_apply=True,
                          export_normals=True, export_tangents=True, export_texcoords=True, export_materials="EXPORT", export_image_format="NONE")
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "low.blend"))
print("FEITO", flush=True)
