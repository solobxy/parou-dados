# Arma de origem feita no Meshy (image-to-3d): modelo alto -> leve + mapas cozidos, no frame da arma antiga.
# bpy-python -I tools/meshy_weapon_bake.py <hi.glb> <pasta_saida> <config.json>
# config: {"len": 1.048, "stock_y": -0.408, "bore_z": 0.002 | "top_z": -0.011, "tris": 16000,
#          "mag_poly": [[y,z],...] (vista lateral, metros, frame do jogo em Blender: boca em +Y, cima +Z) | null,
#          "mag_xmax": 0.06, "empties": {"muzzle": "tip", "grip_r": [0,y,z], "grip_l": [0,y,z], "eject": [x,y,"bore"]},
#          "res": [2048, 1024, 512],
#          "grips": {"r": [0,y,z], "l": [0,y,z], "mag": [0,y,z]}  (opcional: vão para data/grips.json; sem "r" fica o SPEC)}
# Meshy: boca em -X, cima +Z (imagem de lado com a boca à esquerda). Saída: low.glb (gun [+ mag] + vazios),
# albedo/normal/rough/metal PNG.
import bpy, bmesh, math, os, sys, json, mathutils
args = sys.argv[1:]
HI, OUT, CFG = args[0], args[1], json.load(open(args[2]))
os.makedirs(OUT, exist_ok=True)
RES_A, RES_N, RES_R = CFG.get("res", [2048, 1024, 512])
TARGET = int(CFG.get("tris", 16000)); BORE_Z = float(CFG.get("bore_z", 0.002))

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
bpy.ops.import_scene.gltf(filepath=HI)
hi = [o for o in bpy.data.objects if o.type == "MESH"][0]; hi.name = "hi"
hi.data.transform(hi.matrix_world); hi.parent = None; hi.matrix_world = mathutils.Matrix.Identity(4)
xs = [v.co.x for v in hi.data.vertices]
S = float(CFG["len"]) / (max(xs) - min(xs))
hi.data.transform(mathutils.Matrix.Scale(S, 4) @ mathutils.Matrix.Rotation(math.radians(-90), 4, "Z"))
vs = [v.co for v in hi.data.vertices]
YSHIFT = float(CFG["stock_y"]) - min(v.y for v in vs)
ytip = max(v.y for v in vs)
win = [v for v in vs if v.y > ytip - 0.012]
zc = (min(v.z for v in win) + max(v.z for v in win)) / 2
xc = (min(v.x for v in vs) + max(v.x for v in vs)) / 2
# "top_z": encosta o topo do modelo a essa altura (pistolas: a corrediça manda, não o centro da boca)
ZOFF = float(CFG["top_z"]) - max(v.z for v in vs) if "top_z" in CFG else BORE_Z - zc
hi.data.transform(mathutils.Matrix.Translation((-xc, YSHIFT, ZOFF)))
# "width_scale": engrossa (ou afina) a arma só na largura (x), para modelos que o Meshy fez finos de mais
if "width_scale" in CFG:
    hi.data.transform(mathutils.Matrix.Diagonal((float(CFG["width_scale"]), 1.0, 1.0, 1.0)))
if "top_z" in CFG:   # eixo do cano = centro em z da ponta da boca, já no sítio
    win = [v.co for v in hi.data.vertices if v.co.y > ytip + YSHIFT - 0.012]
    BORE_Z = (min(v.z for v in win) + max(v.z for v in win)) / 2
ytip += YSHIFT
mn = [min(v.co[i] for v in hi.data.vertices) for i in range(3)]; mx = [max(v.co[i] for v in hi.data.vertices) for i in range(3)]
# "paint": script Blender (caminho relativo ao config) que pinta o modelo alto já no frame do jogo, para modelos
# do Meshy SEM textura (materiais de acabamento feitos aqui: o bake tira cor/rugosidade/metálico deles)
if CFG.get("paint"):
    exec(open(os.path.join(os.path.dirname(os.path.abspath(args[2])), CFG["paint"])).read(), {"bpy": bpy, "hi": hi, "CFG": CFG, "np": __import__("numpy")})
print("HI", len(hi.data.polygons), "S %.4f" % S, [round(a, 3) for a in mn], [round(a, 3) for a in mx], flush=True)

low = hi.copy(); low.data = hi.data.copy(); low.name = "low"; sc.collection.objects.link(low)
low.data.materials.clear()
bpy.context.view_layer.objects.active = low
for o in bpy.data.objects: o.select_set(False)
low.select_set(True)
# soldar antes de reduzir: o glb do Meshy duplica vértices nas costuras de UV e a redução rasgava-as (ver vantage/AGENTS.md)
bmw = bmesh.new(); bmw.from_mesh(low.data); nv0 = len(bmw.verts)
bmesh.ops.remove_doubles(bmw, verts=bmw.verts, dist=float(CFG.get("weld", 0.00005)))
print("SOLDA", nv0, "->", len(bmw.verts), flush=True); bmw.to_mesh(low.data); bmw.free()
tris_hi = sum(len(p.vertices) - 2 for p in hi.data.polygons)
dm = low.modifiers.new("dec", "DECIMATE"); dm.decimate_type = "COLLAPSE"; dm.ratio = TARGET / tris_hi; dm.use_collapse_triangulate = True
bpy.ops.object.modifier_apply(modifier="dec")
print("LOW tris", len(low.data.polygons), flush=True)
if not low.data.uv_layers:   # Meshy sem textura: o glb não traz UVs -> desdobrar o modelo leve para cozer os mapas
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.004); bpy.ops.object.mode_set(mode="OBJECT")
    print("UV smart_project", flush=True)
try: bpy.ops.object.shade_auto_smooth(angle=math.radians(50))
except Exception as e:
    print("auto smooth indisponível:", e); bpy.ops.object.shade_smooth()

def tex_mat(name, img):
    m = bpy.data.materials.new(name); m.use_nodes = True
    t = m.node_tree.nodes.new("ShaderNodeTexImage"); t.image = img; m.node_tree.nodes.active = t
    return m
def new_img(name, n, nc=False):
    im = bpy.data.images.new(name, n, n, alpha=False)
    if nc: im.colorspace_settings.name = "Non-Color"
    return im
# cozedura: gaiola proporcional ao tamanho (numa pistola, 6 mm apanhava a superfície do lado e dava pintas claras)
CAGE = float(CFG.get("cage", max(0.0015, 0.006 * float(CFG["len"]) / 1.048)))
sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"
B = sc.render.bake; B.margin = 8; B.margin_type = "EXTEND"
def bake(kind, img, samples, **kw):
    sc.cycles.samples = samples
    low.data.materials.clear(); low.data.materials.append(tex_mat("b_" + img.name, img))
    for o in bpy.data.objects: o.select_set(False)
    hi.select_set(True); low.select_set(True); bpy.context.view_layer.objects.active = low
    bpy.ops.object.bake(type=kind, use_selected_to_active=True, cage_extrusion=CAGE, max_ray_distance=CAGE * 3.3, use_clear=True, **kw)
    img.filepath_raw = os.path.join(OUT, img.name + ".png"); img.file_format = "PNG"; img.save()
    print("BAKED", img.name, flush=True)
bake("DIFFUSE", new_img("albedo", RES_A), 4, pass_filter={"COLOR"})
bake("NORMAL", new_img("normal", RES_N, True), 4, normal_space="TANGENT")
bake("ROUGHNESS", new_img("rough", RES_R, True), 1)
hm = hi.data.materials[0]; nt = hm.node_tree
pr = [n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"][0]; out = [n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"][0]
em = nt.nodes.new("ShaderNodeEmission")
if pr.inputs["Metallic"].links: nt.links.new(pr.inputs["Metallic"].links[0].from_socket, em.inputs["Color"])
else:
    v = pr.inputs["Metallic"].default_value; em.inputs["Color"].default_value = (v, v, v, 1)
nt.links.new(em.outputs[0], out.inputs["Surface"])
bake("EMIT", new_img("metal", RES_R, True), 1)
nt.links.new(pr.outputs[0], out.inputs["Surface"]); nt.nodes.remove(em)

# peças à parte (carregador, corrediça, ferrolho/manivela, gatilho): faces do modelo leve dentro do polígono da
# vista lateral (y, z) e dentro da faixa em x. Cada peça vira um nó com a origem no seu pivô e, se tiver curso,
# um vazio "<peça>_end" no fim do curso (o jogo anima pelo nó; sem a peça, não anima e nada parte).
# "parts": {"mag": {"poly": [...], "xmax": 0.05}, "slide": {"poly": [...], "travel": [0, -0.025, 0]},
#           "bolt": {"poly": [...], "xabs_min": 0.012, "travel": [0, -0.035, 0]},
#           "trigger": {"poly": [...], "xmax": 0.008, "pivot": [0, y, z]}}   ("mag_poly"/"mag_xmax" antigos continuam)
PARTS = dict(CFG.get("parts") or {})
if CFG.get("mag_poly") and "mag" not in PARTS:
    PARTS["mag"] = {"poly": CFG["mag_poly"], "xmax": CFG.get("mag_xmax", 0.06)}
def inside(poly, y, z):
    c = False; n = len(poly)
    for i in range(n):
        y1, z1 = poly[i]; y2, z2 = poly[(i + 1) % n]
        if (z1 > z) != (z2 > z) and y < (y2 - y1) * (z - z1) / (z2 - z1) + y1: c = not c
    return c
low.name = "gun"; low.data.name = "gun"
ORDER = ["trigger", "cyl", "bolt", "slide", "mag"]
part_objs = {}
for pn in sorted(PARTS, key=lambda k: ORDER.index(k) if k in ORDER else 9):
    pc = PARTS[pn]; poly = pc["poly"]
    xmax = float(pc.get("xmax", 1.0)); xmin = float(pc.get("xmin", -1.0)); xab = float(pc.get("xabs_min", 0.0))
    bm = bmesh.new(); bm.from_mesh(low.data); nsel = 0
    for f in bm.faces:
        cc = f.calc_center_median()
        f.select = inside(poly, cc.y, cc.z) and xmin < cc.x < xmax and abs(cc.x) >= xab
        nsel += f.select
    if nsel and pc.get("plug", pn in ("bolt", "slide")):
        # tampa: cópia das faces que fica no corpo, 1,5 mm para dentro, para não se ver através da arma quando a
        # peça corre (sem isto, o ferrolho ao recuar deixa um buraco com o céu atrás)
        sel = [f for f in bm.faces if f.select]
        dup = bmesh.ops.duplicate(bm, geom=sel)
        nf = [g for g in dup["geom"] if isinstance(g, bmesh.types.BMFace)]
        nv = [g for g in dup["geom"] if isinstance(g, bmesh.types.BMVert)]
        bm.normal_update()
        for v in nv: v.co -= v.normal * float(pc.get("plug_in", 0.0015))
        for f in nf: f.select = False
        for f in sel: f.select = True
    bm.to_mesh(low.data); bm.free()
    if nsel == 0:
        print("PARTE vazia", pn, flush=True); continue
    before = set(bpy.data.objects)
    for o in bpy.data.objects: o.select_set(False)
    low.select_set(True); bpy.context.view_layer.objects.active = low
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.separate(type="SELECTED"); bpy.ops.object.mode_set(mode="OBJECT")
    new = [o for o in bpy.data.objects if o not in before]
    if not new: continue
    po = new[0]; po.name = pn; po.data.name = pn
    if pn != "mag":   # o carregador fica com a origem do modelo (a recarga já conta com isso)
        if "pivot" in pc: pv = mathutils.Vector(pc["pivot"])
        else:
            vv = [v.co for v in po.data.vertices]
            pv = mathutils.Vector([(min(v[i] for v in vv) + max(v[i] for v in vv)) / 2 for i in range(3)])
        po.data.transform(mathutils.Matrix.Translation(-pv)); po.location = pv
        if "travel" in pc:
            e = bpy.data.objects.new(pn + "_end", None); e.location = pv + mathutils.Vector(pc["travel"]); sc.collection.objects.link(e)
    part_objs[pn] = po
    print("PARTE", pn, len(po.data.polygons), flush=True)
gun = low
print("PARTES gun", len(gun.data.polygons), {k: len(o.data.polygons) for k, o in part_objs.items()}, flush=True)
for nm, loc in CFG["empties"].items():
    if loc == "tip": loc = [0, ytip, BORE_Z]
    loc = [BORE_Z if c == "bore" else c for c in loc]
    e = bpy.data.objects.new(nm, None); e.location = loc; sc.collection.objects.link(e)
# pegas/boca/carregador para data/grips.json (espaço Godot = x, z, -y): o tools/meshy_weapon_pack.py junta-os
gs = {}
gb = dict(CFG.get("grips", {}))
gb["muzzle"] = [0, ytip, BORE_Z]
for nm, b in gb.items():
    if b is None: continue
    b = [BORE_Z if c == "bore" else c for c in b]
    gs[nm] = [round(b[0], 4), round(b[2], 4), round(-b[1], 4)]
json.dump(gs, open(os.path.join(OUT, "spec.json"), "w"))
print("SPEC", gs, flush=True)
keep = ("gun",) + tuple(part_objs)
for o in list(bpy.data.objects):
    if o.type == "MESH" and o.name not in keep: bpy.data.objects.remove(o, do_unlink=True)
for o in bpy.data.objects:
    if o.type == "MESH":
        o.data.materials.clear(); m = bpy.data.materials.new("baked"); m.use_nodes = True; o.data.materials.append(m)
    o.select_set(True)
bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, "low.glb"), export_format="GLB", use_selection=False, export_yup=True, export_apply=True,
                          export_normals=True, export_tangents=True, export_texcoords=True, export_materials="EXPORT", export_image_format="NONE")
print("FEITO", flush=True)
