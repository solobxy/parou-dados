# Agente: liga a malha leve do Meshy ao esqueleto do jogo (pesos copiados do corpo-base) e junta as luvas do jogo.
# python3 -I tools/agent_rig.py <pasta_bake> <m|f> <saida.glb>   (generaliza nyx_rig.py)
import bpy, bmesh, math, os, sys
import numpy as np
from PIL import Image
OUT = sys.argv[1]; SEX = sys.argv[2]; GLB = sys.argv[3]
KIT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "game", "assets", "chars", SEX + ".glb")
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=KIT)
arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
body = bpy.data.objects["body"]; gl = bpy.data.objects["w_gloves"]
for o in list(bpy.data.objects):
    if o.type == "MESH" and o not in (body, gl): bpy.data.objects.remove(o, do_unlink=True)
bpy.ops.wm.append(filepath=os.path.join(OUT, "low.blend", "Object", "low"), directory=os.path.join(OUT, "low.blend", "Object"), filename="low")
low = bpy.data.objects["low"]
# bloco escuro e liso do atlas = cor das luvas (UV constante)
a = np.asarray(Image.open(os.path.join(OUT, "albedo.png")).convert("L").resize((128, 128), Image.BILINEAR)).astype(np.float32)
k = 6; best = (1e9, 0, 0)
for y in range(0, 128 - k, 3):
    for x in range(0, 128 - k, 3):
        b = a[y:y + k, x:x + k]; sc_ = b.mean() + b.std() * 3
        if sc_ < best[0]: best = (sc_, x + k / 2, y + k / 2)
DARK = (best[1] / 128.0, 1.0 - best[2] / 128.0); print("UV luvas", DARK)
# pesos: da superfície do corpo-base mais próxima
for vg in body.vertex_groups:
    if vg.name not in low.vertex_groups: low.vertex_groups.new(name=vg.name)
for o in bpy.data.objects: o.select_set(False)
body.select_set(True); low.select_set(True); bpy.context.view_layer.objects.active = low
from mathutils.bvhtree import BVHTree
from mathutils import Vector
from mathutils.geometry import barycentric_transform, intersect_point_tri
dg = bpy.context.evaluated_depsgraph_get()
bt = BVHTree.FromObject(body, dg)
bm_ = body.data; bm_.calc_loop_triangles()
vgn = {vg.index: vg.name for vg in body.vertex_groups}
# pesos de cada triângulo do corpo -> interpolação baricêntrica no ponto mais próximo
def wts(v):
    return {vgn[g.group]: g.weight for g in bm_.vertices[v].groups}
tri_v = {}
for lt in bm_.loop_triangles: tri_v[lt.polygon_index, tuple(lt.vertices)] = 1
tris = [tuple(lt.vertices) for lt in bm_.loop_triangles]
# o BVH devolve o índice da face (polígono); escolher o triângulo dessa face que contém/está mais perto do ponto
poly_tris = {}
for lt in bm_.loop_triangles: poly_tris.setdefault(lt.polygon_index, []).append(tuple(lt.vertices))
vb = [v.co.copy() for v in bm_.vertices]
for v in low.data.vertices:
    loc, nor, fi, dist = bt.find_nearest(v.co)
    best = None
    for t in poly_tris[fi]:
        p0, p1, p2 = vb[t[0]], vb[t[1]], vb[t[2]]
        cp = mathutils_closest = None
        from mathutils.geometry import closest_point_on_tri
        c = closest_point_on_tri(loc, p0, p1, p2)
        d = (c - loc).length
        if best is None or d < best[0]: best = (d, t)
    t = best[1]; p0, p1, p2 = vb[t[0]], vb[t[1]], vb[t[2]]
    # coordenadas baricêntricas de loc
    v0, v1, v2 = p1 - p0, p2 - p0, loc - p0
    d00, d01, d11 = v0.dot(v0), v0.dot(v1), v1.dot(v1); d20, d21 = v2.dot(v0), v2.dot(v1)
    den = d00 * d11 - d01 * d01
    if abs(den) < 1e-12: w1 = w2 = 0.0
    else: w1 = (d11 * d20 - d01 * d21) / den; w2 = (d00 * d21 - d01 * d20) / den
    w0 = 1.0 - w1 - w2
    bw = [max(0.0, w0), max(0.0, w1), max(0.0, w2)]
    sm = sum(bw) or 1.0
    acc = {}
    for wk, vi in zip(bw, t):
        for g, w in wts(vi).items(): acc[g] = acc.get(g, 0.0) + w * wk / sm
    top = sorted(acc.items(), key=lambda kv: -kv[1])[:4]
    tot = sum(w for _, w in top) or 1.0
    for g, w in top: low.vertex_groups[g].add([v.index], w / tot, "REPLACE")
# braços: o corpo-base tem mangas coladas ao tronco/ombro; com a malha do Meshy (mangas largas ou casacos) ficavam atrás ao mexer o braço
# (tubo oco no pulso). Os vértices da zona do braço passam a ter pesos de "envelope" ao longo do eixo do braço: ombro (corpo-base) ->
# braço -> antebraço, em vez de copiar a superfície mais próxima. As luvas do jogo mantêm os pesos delas.
def _ss(x): x = max(0.0, min(1.0, x)); return x * x * (3 - 2 * x)
ARM_Z = (1.12, 1.82)
for v in low.data.vertices:
    ax = abs(v.co.x); side = "l" if v.co.x > 0 else "r"
    if ax < 0.20 or not (ARM_Z[0] <= v.co.z <= ARM_Z[1]) or abs(v.co.y) > 0.45: continue
    f = _ss((ax - 0.20) / 0.10)                       # 0 no ombro (pesos do corpo-base), 1 no braço
    s = _ss((ax - 0.40) / 0.14)                       # 0 braço, 1 antebraço
    new = {"upperarm_" + side: 1.0 - s, "lowerarm_" + side: s}
    old = {low.vertex_groups[g.group].name: g.weight for g in v.groups}
    keys = set(old) | set(new)
    mix = {k: (1 - f) * old.get(k, 0.0) + f * new.get(k, 0.0) for k in keys}
    top = sorted(mix.items(), key=lambda kv: -kv[1])[:4]
    tot = sum(w for _, w in top) or 1.0
    for g in list(v.groups): low.vertex_groups[g.group].remove([v.index])
    for k, w in top:
        if w > 1e-4: low.vertex_groups[k].add([v.index], w / tot, "REPLACE")
# suavizar os pesos copiados (casacos e peças soltas esticavam menos): 2 passagens, depois máx. 4 ossos por vértice e normalizar
for o in bpy.data.objects: o.select_set(False)
low.select_set(True); bpy.context.view_layer.objects.active = low
bpy.ops.object.mode_set(mode="WEIGHT_PAINT")
bpy.ops.object.vertex_group_smooth(group_select_mode="ALL", factor=0.5, repeat=2)
bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=4)
bpy.ops.object.vertex_group_normalize_all(group_select_mode="ALL", lock_active=False)
bpy.ops.object.mode_set(mode="OBJECT")
# luvas do jogo: uma só UV, cor escura
while len(gl.data.uv_layers) > 1: gl.data.uv_layers.remove(gl.data.uv_layers[-1])
gl.data.uv_layers[0].name = "UVMap"
for d in gl.data.uv_layers[0].data: d.uv = DARK
while len(low.data.uv_layers) > 1: low.data.uv_layers.remove(low.data.uv_layers[-1])
low.data.uv_layers[0].name = "UVMap"
for o in (low, gl): o.data.materials.clear()
m = bpy.data.materials.new("baked"); m.use_nodes = True
for o in (low, gl): o.data.materials.append(m)
for o in bpy.data.objects: o.select_set(False)
low.select_set(True); gl.select_set(True); bpy.context.view_layer.objects.active = low
bpy.ops.object.join()
low.name = "body"; low.data.name = "body"
for md in list(low.modifiers): low.modifiers.remove(md)
low.parent = arm
am = low.modifiers.new("Armature", "ARMATURE"); am.object = arm
bpy.data.objects.remove(body, do_unlink=True)
bpy.ops.object.shade_smooth_by_angle(angle=math.radians(60))
# peso zero em algum vértice? (ficaria no chão): diagnóstico
nz = 0
for v in low.data.vertices:
    if sum(g.weight for g in v.groups) < 0.01: nz += 1
print("vértices sem peso", nz, "de", len(low.data.vertices), "tris", len(low.data.polygons))
for o in bpy.data.objects: o.select_set(True)
bpy.ops.export_scene.gltf(filepath=GLB, export_format="GLB", use_selection=False, export_yup=True, export_apply=False, export_skins=True,
                          export_normals=True, export_tangents=True, export_texcoords=True, export_materials="EXPORT", export_image_format="NONE",
                          export_animations=False)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "rig.blend"))
print("FEITO", GLB)
