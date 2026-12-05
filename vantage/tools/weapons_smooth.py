#!/usr/bin/env python3
"""Suaviza os modelos das armas como nos jogos a sério (passo final, depois dos geradores).

Lê os originais em art/weapons_raw/<arma>.glb (o que os geradores produzem: weapons_quaternius.py,
weapons_build.py, knives_build.py, skin_azulejo_build.py) e escreve em game/assets/weapons/:
  - <arma>.glb: modelo leve com arestas chanfradas (2 segmentos) e normais endurecidas, sombreado suave;
  - <arma>_n.png: mapa de normais «cozido» a partir de uma versão alta (chanfros largos e redondos, 4 segmentos), que
    dá arestas redondas sem pesar no telemóvel. O shader das skins aplica-o pelas UV.
Arestas até 50° (cilindros de 8 lados, chanfros do original) ficam com sombreado suave; as mais vivas levam chanfro.
Mantém nomes, hierarquia, pontos (mãos, boca do cano) e zonas de material. Pode correr-se de novo sem acumular.
Uso: python3 -I tools/weapons_smooth.py [arma ...]   (sem argumentos: todas)
"""
import os, sys, math, glob, bpy, bmesh

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "..", "art", "weapons_raw")
OUT = os.path.join(HERE, "..", "game", "assets", "weapons")
RES = {"vanguard_azulejo": 1024, "knife_butterfly": 1024}     # resolução do mapa de normais (512 por defeito)
SEGS = {"vanguard_azulejo": 0}      # segmentos do chanfro do modelo leve (2 por defeito; 0 = só o mapa): os ornamentos já são densos

def smooth_one(key):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=os.path.join(RAW, key + ".glb"))
    sc = bpy.context.scene
    lows = [o for o in sc.objects if o.type == "MESH"]
    pairs = []
    for o in lows:
        if o.data.users > 1: o.data = o.data.copy()
        me = o.data
        bm = bmesh.new(); bm.from_mesh(me)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
        bm.to_mesh(me); bm.free()
        # versão alta: chanfros largos e redondos (só para cozer o mapa de normais)
        h = o.copy(); h.data = o.data.copy(); h.name = o.name + "_hi"
        sc.collection.objects.link(h)
        h.parent = None; h.matrix_world = o.matrix_world.copy()
        for p in h.data.polygons: p.use_smooth = True
        b = h.modifiers.new("bev", "BEVEL"); b.width = 0.0035; b.segments = 4; b.limit_method = "ANGLE"
        b.angle_limit = math.radians(50); b.use_clamp_overlap = True; b.harden_normals = True
        # versão leve: chanfro fino com normais endurecidas (as faces planas ficam planas, as arestas brilham)
        for p in me.polygons: p.use_smooth = True
        if SEGS.get(key, 2) > 0:
            lb = o.modifiers.new("bev", "BEVEL"); lb.width = 0.0012; lb.segments = SEGS.get(key, 2); lb.limit_method = "ANGLE"
            lb.angle_limit = math.radians(50); lb.use_clamp_overlap = True; lb.harden_normals = True
        else:   # sem chanfro na geometria (modelos já densos): arestas vivas marcadas, o mapa de normais arredonda
            bpy.context.view_layer.objects.active = o
            bpy.ops.object.select_all(action="DESELECT"); o.select_set(True)
            bpy.ops.object.shade_smooth_by_angle(angle=math.radians(50), keep_sharp_edges=True)
        pairs.append((o, h))
    for o in lows + [h for _, h in pairs]:
        bpy.context.view_layer.objects.active = o
        for m in list(o.modifiers): bpy.ops.object.modifier_apply(modifier=m.name)
    # UV de todas as peças leves juntas (num só mapa)
    bpy.ops.object.select_all(action="DESELECT")
    for o in lows:
        if not o.data.uv_layers: o.data.uv_layers.new(name="UV")
        o.select_set(True)
    bpy.context.view_layer.objects.active = lows[0]
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.012, area_weight=0.0, correct_aspect=True)
    bpy.ops.object.mode_set(mode="OBJECT")
    # imagem do mapa de normais, ativa em todos os materiais
    n = RES.get(key, 512)
    img = bpy.data.images.new(key + "_n", n, n, alpha=False)
    img.colorspace_settings.name = "Non-Color"
    img.generated_color = (0.5, 0.5, 1.0, 1.0)
    added = []
    for o in lows:
        for m in o.data.materials:
            if m is None or m in [a[0] for a in added]: continue
            m.use_nodes = True
            t = m.node_tree.nodes.new("ShaderNodeTexImage"); t.image = img
            m.node_tree.nodes.active = t; added.append((m, t))
    # pormenor extra só para o mapa (ex.: a corda torcida das molduras da Azulejo): <arma>_hi.glb ao lado do original
    extra = []
    hp = os.path.join(RAW, key + "_hi.glb")
    if os.path.exists(hp):
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=hp)
        extra = [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
    sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = 1
    sc.render.bake.margin = 4
    for i, (o, h) in enumerate(pairs):
        bpy.ops.object.select_all(action="DESELECT")
        h.select_set(True)
        for e in extra: e.select_set(True)
        o.select_set(True); bpy.context.view_layer.objects.active = o
        bpy.ops.object.bake(type="NORMAL", use_selected_to_active=True, cage_extrusion=0.003, max_ray_distance=0.012,
                            use_clear=(i == 0), normal_space="TANGENT")
    img.filepath_raw = os.path.join(OUT, key + "_n.png"); img.file_format = "PNG"; img.save()
    # limpar e exportar só o modelo leve (com UV e tangentes)
    for m, t in added: m.node_tree.nodes.remove(t)
    for _, h in pairs: bpy.data.objects.remove(h, do_unlink=True)
    for e in extra: bpy.data.objects.remove(e, do_unlink=True)
    tris = sum(len(p.vertices) - 2 for o in lows for p in o.data.polygons)
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, key + ".glb"), export_format="GLB", use_selection=False,
                              export_yup=True, export_apply=True, export_normals=True, export_tangents=True,
                              export_texcoords=True, export_materials="EXPORT", export_image_format="NONE")
    print(f"{key}: {tris} triângulos, mapa {n}px")

keys = sys.argv[1:] or sorted(os.path.splitext(os.path.basename(p))[0] for p in glob.glob(os.path.join(RAW, "*.glb")) if not p.endswith("_hi.glb"))
for k in keys: smooth_one(k)
