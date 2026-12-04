#!/usr/bin/env python3
"""VANTAGE - modela as armas no Blender (bpy) e exporta GLB para game/assets/weapons/<key>.glb.

Cada arma é UMA malha com 5 materiais (zonas que as skins pintam): body, accent, metal, grip, glow.
O carregador é um objeto à parte ("mag") para a animação de recarregar.
Pontos (empties): muzzle (boca do cano), grip_r (mão direita), grip_l (mão esquerda), eject (cartuchos).
Eixos no Blender: +Y = frente (cano), +Z = cima. No Godot fica -Z frente, +Y cima.
Medidas em metros, proporções de armas reais um pouco estilizadas (silhuetas fáceis de ler, como no Valorant).
"""
import bpy, bmesh, math, os, sys
from mathutils import Vector, Matrix, Euler

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "art", "weapons_raw")   # depois: tools/weapons_smooth.py
os.makedirs(OUT, exist_ok=True)
ZONES = ["body", "accent", "metal", "grip", "glow"]
COLS = {"body": (0.09, 0.1, 0.12, 1), "accent": (0.55, 0.57, 0.6, 1), "metal": (0.32, 0.33, 0.35, 1),
        "grip": (0.05, 0.05, 0.055, 1), "glow": (0.2, 0.9, 0.85, 1)}

def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = {}
    for z in ZONES:
        m = bpy.data.materials.new(z)
        m.use_nodes = True
        bsdf = m.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Base Color"].default_value = COLS[z]
            bsdf.inputs["Roughness"].default_value = 0.45
            bsdf.inputs["Metallic"].default_value = 0.6 if z in ("metal",) else 0.1
        mats[z] = m
    return mats

class Gun:
    def __init__(self, key):
        self.key = key
        self.mats = reset()
        self.parts = []      # objetos da malha principal
        self.mag = []        # objetos do carregador
        self.points = {}

    def _obj(self, name, me, mat, mag, bevel, segs=2):
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        ob.data.materials.append(self.mats[mat])
        if bevel > 0:
            m = ob.modifiers.new("bev", "BEVEL")
            m.width = bevel; m.segments = segs; m.limit_method = "ANGLE"; m.angle_limit = math.radians(40)
            m.harden_normals = True
        (self.mag if mag else self.parts).append(ob)
        return ob

    def box(self, size, loc, mat="body", rot=(0, 0, 0), bevel=0.003, mag=False, taper=None):
        """caixa; taper=(fx, fz) encolhe a face da frente (+Y) em X e Z"""
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        for v in bm.verts:
            v.co.x *= size[0]; v.co.y *= size[1]; v.co.z *= size[2]
            if taper and v.co.y > 0:
                v.co.x *= taper[0]; v.co.z *= taper[1]
        me = bpy.data.meshes.new("m"); bm.to_mesh(me); bm.free()
        ob = self._obj("p", me, mat, mag, bevel)
        ob.rotation_euler = Euler([math.radians(a) for a in rot]); ob.location = loc
        return ob

    def cyl(self, r, length, loc, mat="metal", axis="Y", verts=18, bevel=0.002, mag=False, r2=None, rot=None):
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=verts, radius1=r, radius2=r2 if r2 is not None else r, depth=length)
        me = bpy.data.meshes.new("c"); bm.to_mesh(me); bm.free()
        for p in me.polygons: p.use_smooth = True
        ob = self._obj("c", me, mat, mag, bevel)
        if axis == "Y": ob.rotation_euler = (math.radians(-90), 0, 0)
        elif axis == "X": ob.rotation_euler = (0, math.radians(90), 0)
        if rot: ob.rotation_euler = Euler([math.radians(a) for a in rot])
        ob.location = loc
        return ob

    def prism(self, pts, width, loc=(0, 0, 0), mat="body", bevel=0.003, mag=False):
        """perfil lateral (lista de (y, z)) extrudido em X com 'width' (bom para punhos, coronhas, guarda-matos)"""
        bm = bmesh.new()
        hw = width / 2
        a = [bm.verts.new((-hw, y, z)) for y, z in pts]
        b = [bm.verts.new((hw, y, z)) for y, z in pts]
        bm.faces.new(a[::-1]); bm.faces.new(b)
        n = len(pts)
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((a[i], a[j], b[j], b[i]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        me = bpy.data.meshes.new("pr"); bm.to_mesh(me); bm.free()
        ob = self._obj("pr", me, mat, mag, bevel)
        ob.location = loc
        return ob

    def point(self, name, loc):
        self.points[name] = loc

    def export(self):
        bpy.context.view_layer.update()
        def join(objs, name):
            for o in objs:
                bpy.context.view_layer.objects.active = o
                for m in list(o.modifiers): bpy.ops.object.modifier_apply(modifier=m.name)
            bpy.ops.object.select_all(action="DESELECT")
            for o in objs: o.select_set(True)
            bpy.context.view_layer.objects.active = objs[0]
            if len(objs) > 1: bpy.ops.object.join()
            ob = bpy.context.view_layer.objects.active
            ob.name = name; ob.data.name = name
            bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
            # garantir as 5 zonas sempre na mesma ordem (o Godot pinta por nome do material)
            return ob
        body = join(self.parts, "gun")
        if self.mag: join(self.mag, "mag")
        for n, loc in self.points.items():
            e = bpy.data.objects.new(n, None); e.location = loc
            bpy.context.scene.collection.objects.link(e)
        bpy.ops.object.select_all(action="SELECT")
        path = os.path.join(OUT, self.key + ".glb")
        bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=False, export_apply=True,
                                  export_yup=True, export_materials="EXPORT", export_normals=True)
        tris = sum(len(p.vertices) - 2 for o in bpy.data.objects if o.type == "MESH" for p in o.data.polygons)
        print(f"{self.key}: {tris} triângulos -> {os.path.relpath(path)}")

# ------------------------------------------------------------------ pistolas
def pistol_frame(g, slide_len=0.2, slide_h=0.034, w=0.03, grip_ang=14, front=0.0):
    sl = slide_len
    g.box((w, sl, slide_h), (0, front + sl / 2 - 0.05, 0.0), "body", bevel=0.004)
    # serrilhas e janela de ejeção
    for i in range(6): g.box((w + 0.002, 0.004, slide_h * 0.7), (0, front - 0.035 + i * 0.008, 0.001), "accent", bevel=0.0008)
    g.box((w * 0.7, 0.04, 0.004), (0, front + 0.05, slide_h / 2), "metal", bevel=0.001)
    # armação + guarda-mato
    g.box((w * 0.95, sl * 0.78, 0.022), (0, front + sl * 0.39 - 0.05, -slide_h / 2 - 0.011), "grip", bevel=0.003)
    g.prism([(0.02, -0.03), (0.075, -0.03), (0.08, -0.055), (0.07, -0.06), (0.03, -0.06), (0.025, -0.05)], w * 0.6, (0, front - 0.02, 0), "grip", bevel=0.002)
    # punho
    a = math.radians(grip_ang)
    pts = [(-0.035, -0.02), (0.012, -0.02), (0.012 - 0.11 * math.tan(a), -0.13), (-0.04 - 0.11 * math.tan(a), -0.135), (-0.05, -0.04)]
    g.prism(pts, w * 1.12, (0, front, 0), "grip", bevel=0.004)
    g.prism([(p[0] + 0.004, p[1]) for p in pts[:4]], w * 1.18, (0, front - 0.0, 0.0), "accent", bevel=0.0) if False else None
    return a

def build_pulse():
    g = Gun("pulse")
    a = pistol_frame(g, 0.19)
    g.box((0.012, 0.05, 0.006), (0, 0.06, 0.02), "glow", bevel=0.001)          # faixa de energia no topo
    g.cyl(0.006, 0.02, (0, 0.145, 0.002), "metal")
    g.box((0.02, 0.012, 0.09), (0, -0.005 - 0.06 * math.tan(a), -0.075), "accent", rot=(-math.degrees(a), 0, 0), bevel=0.002, mag=True)
    g.point("muzzle", (0, 0.157, 0.002)); g.point("grip_r", (0, -0.015, -0.07)); g.point("grip_l", (-0.01, -0.005, -0.08)); g.point("eject", (0.016, 0.04, 0.015))
    g.export()

def build_needle():
    g = Gun("needle")
    a = pistol_frame(g, 0.2)
    g.cyl(0.016, 0.13, (0, 0.215, 0.0), "metal", verts=20)                       # supressor integrado
    for i in range(3): g.cyl(0.0172, 0.006, (0, 0.17 + i * 0.03, 0.0), "accent", verts=20)
    g.box((0.006, 0.12, 0.004), (0, 0.06, 0.019), "glow", bevel=0.0008)
    g.box((0.02, 0.012, 0.1), (0, -0.005 - 0.065 * math.tan(a), -0.08), "accent", rot=(-math.degrees(a), 0, 0), bevel=0.002, mag=True)
    g.point("muzzle", (0, 0.282, 0.0)); g.point("grip_r", (0, -0.015, -0.07)); g.point("grip_l", (-0.01, -0.005, -0.08)); g.point("eject", (0.016, 0.04, 0.015))
    g.export()

def build_verdict():
    g = Gun("verdict")
    w = 0.034
    g.box((w, 0.08, 0.05), (0, 0.0, -0.005), "body", bevel=0.005)               # armação
    g.cyl(0.024, 0.05, (0, 0.03, -0.004), "metal", verts=6, bevel=0.004)          # tambor
    for i in range(6):
        ang = i * math.pi / 3
        g.cyl(0.005, 0.052, (math.cos(ang) * 0.015, 0.03, -0.004 + math.sin(ang) * 0.015), "grip", verts=8, bevel=0)
    g.box((0.022, 0.2, 0.026), (0, 0.15, 0.01), "body", bevel=0.004)             # cano pesado
    g.box((0.012, 0.18, 0.006), (0, 0.15, 0.026), "accent", bevel=0.001)          # nervura
    g.box((0.006, 0.17, 0.003), (0, 0.15, 0.0295), "glow", bevel=0.0005)
    g.box((0.016, 0.03, 0.01), (0, 0.245, -0.008), "metal", bevel=0.002)
    g.prism([(0.0, -0.03), (0.05, -0.03), (0.055, -0.05), (0.045, -0.058), (0.005, -0.058)], 0.016, (0, -0.005, 0), "grip", bevel=0.002)
    g.prism([(-0.045, -0.02), (0.0, -0.025), (-0.03, -0.14), (-0.085, -0.135), (-0.07, -0.03)], 0.038, (0, 0, 0), "grip", bevel=0.006)
    g.box((0.04, 0.03, 0.06), (0, -0.045, 0.02), "metal", rot=(30, 0, 0), bevel=0.003)   # cão
    g.point("muzzle", (0, 0.252, 0.01)); g.point("grip_r", (0, -0.035, -0.075)); g.point("grip_l", (-0.01, -0.02, -0.085)); g.point("eject", (0.02, 0.03, 0.01))
    g.export()

# ------------------------------------------------------------------ armas principais
def receiver(g, length, h, w, y0):
    g.box((w, length, h), (0, y0 + length / 2, 0), "body", bevel=0.005)

def build_hornet():
    g = Gun("hornet")
    receiver(g, 0.26, 0.06, 0.044, -0.12)
    g.box((0.046, 0.2, 0.012), (0, 0.0, 0.036), "metal", bevel=0.002)            # calha
    g.box((0.03, 0.06, 0.036), (0, 0.02, 0.058), "body", bevel=0.004)            # mira holográfica
    g.box((0.026, 0.004, 0.026), (0, 0.035, 0.062), "glow", bevel=0.0)
    g.cyl(0.022, 0.16, (0, 0.21, 0.006), "metal", verts=20)                       # supressor
    for i in range(4): g.box((0.047, 0.012, 0.03), (0, 0.15 - i * 0.02, -0.016), "accent", bevel=0.002)
    g.box((0.036, 0.11, 0.035), (0, 0.08, -0.04), "grip", bevel=0.004)           # punho da frente
    g.prism([(-0.06, -0.03), (-0.02, -0.03), (-0.045, -0.13), (-0.085, -0.125)], 0.04, (0, 0, 0), "grip", bevel=0.005)
    g.box((0.026, 0.035, 0.15), (0, 0.035, -0.095), "accent", rot=(-8, 0, 0), bevel=0.003, mag=True)
    # coronha articulada
    g.box((0.012, 0.2, 0.012), (0.017, -0.22, 0.01), "metal", bevel=0.002); g.box((0.012, 0.2, 0.012), (-0.017, -0.22, 0.01), "metal", bevel=0.002)
    g.box((0.046, 0.016, 0.07), (0, -0.33, -0.01), "grip", bevel=0.004)
    g.box((0.004, 0.18, 0.004), (0.023, 0.0, 0.02), "glow", bevel=0.0)
    g.point("muzzle", (0, 0.29, 0.006)); g.point("grip_r", (0, -0.06, -0.075)); g.point("grip_l", (0, 0.08, -0.05)); g.point("eject", (0.025, 0.0, 0.02))
    g.export()

def build_bruiser():
    g = Gun("bruiser")
    receiver(g, 0.2, 0.064, 0.046, -0.12)
    g.cyl(0.016, 0.5, (0, 0.32, 0.016), "metal", verts=20)                        # cano
    g.cyl(0.015, 0.4, (0, 0.27, -0.018), "body", verts=18)                        # tubo
    g.cyl(0.026, 0.15, (0, 0.2, -0.018), "grip", verts=12, bevel=0.004)           # bomba
    for i in range(5): g.cyl(0.0275, 0.008, (0, 0.14 + i * 0.03, -0.018), "accent", verts=12, bevel=0.0)
    g.box((0.02, 0.4, 0.006), (0, 0.32, 0.034), "accent", bevel=0.001)
    g.box((0.006, 0.36, 0.003), (0, 0.32, 0.038), "glow", bevel=0.0)
    g.prism([(-0.12, 0.02), (-0.08, -0.03), (-0.1, -0.13), (-0.14, -0.12), (-0.14, -0.02)], 0.044, (0, 0, 0), "grip", bevel=0.005)
    g.prism([(-0.14, 0.02), (-0.42, -0.03), (-0.43, -0.14), (-0.38, -0.15), (-0.14, -0.08)], 0.042, (0, 0, 0), "body", bevel=0.006)
    g.box((0.044, 0.02, 0.12), (0, -0.43, -0.085), "grip", bevel=0.004)
    g.box((0.03, 0.06, 0.03), (0, -0.04, -0.04), "accent", bevel=0.003, mag=True)
    g.point("muzzle", (0, 0.57, 0.016)); g.point("grip_r", (0, -0.1, -0.08)); g.point("grip_l", (0, 0.2, -0.035)); g.point("eject", (0.025, -0.02, 0.01))
    g.export()

def build_vanguard():
    g = Gun("vanguard")
    # recetor anguloso
    g.prism([(-0.16, 0.035), (0.14, 0.035), (0.17, 0.0), (0.14, -0.035), (-0.12, -0.04), (-0.16, -0.01)], 0.048, (0, 0, 0), "body", bevel=0.005)
    g.box((0.034, 0.24, 0.012), (0, -0.02, 0.043), "metal", bevel=0.002)
    g.prism([(0.14, 0.03), (0.34, 0.025), (0.36, 0.0), (0.34, -0.03), (0.14, -0.035)], 0.052, (0, 0, 0), "accent", bevel=0.006)   # guarda-mão
    for i in range(3): g.box((0.054, 0.035, 0.008), (0, 0.19 + i * 0.05, 0.0), "grip", bevel=0.002)
    g.cyl(0.011, 0.24, (0, 0.46, 0.008), "metal", verts=16)
    g.cyl(0.017, 0.07, (0, 0.6, 0.008), "body", verts=8, bevel=0.003)             # travão de boca
    g.box((0.01, 0.025, 0.04), (0, 0.35, 0.04), "metal", bevel=0.002)             # mira da frente
    g.box((0.026, 0.03, 0.022), (0, -0.1, 0.055), "metal", bevel=0.003)           # mira de trás
    g.box((0.006, 0.26, 0.004), (0.0255, 0.05, 0.01), "glow", bevel=0.0)
    g.box((0.006, 0.26, 0.004), (-0.0255, 0.05, 0.01), "glow", bevel=0.0)
    g.prism([(-0.1, -0.035), (-0.06, -0.035), (-0.085, -0.14), (-0.125, -0.135)], 0.04, (0, 0, 0), "grip", bevel=0.005)
    g.prism([(-0.16, 0.03), (-0.44, 0.0), (-0.45, -0.1), (-0.4, -0.11), (-0.3, -0.04), (-0.16, -0.03)], 0.042, (0, 0, 0), "body", bevel=0.006)
    g.box((0.044, 0.025, 0.12), (0, -0.445, -0.045), "grip", bevel=0.004)
    # carregador curvo
    for i in range(5):
        g.box((0.03, 0.05, 0.035), (0, 0.04 + i * 0.008, -0.055 - i * 0.03), "grip", rot=(-10 - i * 6, 0, 0), bevel=0.003, mag=True)
    g.point("muzzle", (0, 0.64, 0.008)); g.point("grip_r", (0, -0.1, -0.08)); g.point("grip_l", (0, 0.25, -0.03)); g.point("eject", (0.027, 0.02, 0.02))
    g.export()

def build_phase():
    g = Gun("phase")
    receiver(g, 0.3, 0.06, 0.046, -0.15)
    g.box((0.04, 0.3, 0.014), (0, 0.0, 0.037), "metal", bevel=0.002)             # calha
    g.box((0.052, 0.24, 0.052), (0, 0.27, 0.004), "accent", bevel=0.006)          # guarda-mão
    for i in range(5): g.box((0.054, 0.02, 0.012), (0, 0.18 + i * 0.045, 0.0), "grip", bevel=0.002)
    g.cyl(0.024, 0.2, (0, 0.49, 0.004), "body", verts=20, bevel=0.003)            # supressor grande
    for i in range(2): g.cyl(0.0255, 0.008, (0, 0.43 + i * 0.11, 0.004), "glow", verts=20, bevel=0.0)
    g.box((0.03, 0.07, 0.034), (0, 0.0, 0.06), "body", bevel=0.004)               # mira
    g.box((0.026, 0.004, 0.026), (0, 0.02, 0.064), "glow", bevel=0.0)
    g.prism([(-0.11, -0.03), (-0.07, -0.03), (-0.095, -0.135), (-0.135, -0.13)], 0.04, (0, 0, 0), "grip", bevel=0.005)
    g.box((0.02, 0.2, 0.024), (0, -0.25, 0.01), "metal", bevel=0.003)             # tubo da coronha
    g.prism([(-0.3, 0.035), (-0.43, 0.03), (-0.44, -0.09), (-0.4, -0.1), (-0.3, -0.03)], 0.046, (0, 0, 0), "body", bevel=0.006)
    g.box((0.03, 0.045, 0.14), (0, 0.06, -0.09), "grip", rot=(-6, 0, 0), bevel=0.003, mag=True)
    g.point("muzzle", (0, 0.59, 0.004)); g.point("grip_r", (0, -0.11, -0.075)); g.point("grip_l", (0, 0.26, -0.03)); g.point("eject", (0.027, 0.02, 0.02))
    g.export()

def sniper(g, length, scope_r, scope_len, heavy):
    receiver(g, 0.32, 0.06, 0.05, -0.2)
    g.box((0.056, 0.3, 0.06), (0, 0.24, -0.005), "accent", bevel=0.007)
    g.cyl(0.013 if not heavy else 0.016, length, (0, 0.38 + length / 2, 0.012), "metal", verts=18)
    if heavy:
        g.box((0.05, 0.08, 0.034), (0, 0.38 + length + 0.04, 0.012), "body", bevel=0.005)  # travão grande
        for i in range(3): g.box((0.052, 0.008, 0.036), (0, 0.38 + length + 0.015 + i * 0.022, 0.012), "glow", bevel=0.0)
    g.cyl(scope_r, scope_len, (0, 0.02, 0.085), "body", verts=24, bevel=0.003)                 # mira
    g.cyl(scope_r * 1.25, 0.05, (0, 0.02 + scope_len / 2, 0.085), "body", verts=24, bevel=0.003)
    g.cyl(scope_r * 1.15, 0.04, (0, 0.02 - scope_len / 2, 0.085), "body", verts=24, bevel=0.003)
    g.cyl(scope_r * 0.9, 0.004, (0, 0.02 + scope_len / 2 + 0.026, 0.085), "glow", verts=24, bevel=0.0)
    g.box((0.02, 0.03, 0.04), (0, -0.02, 0.05), "metal", bevel=0.002); g.box((0.02, 0.03, 0.04), (0, 0.08, 0.05), "metal", bevel=0.002)
    g.cyl(0.008, 0.04, (0.04, -0.05, 0.02), "metal", axis="X", verts=10)                       # ferrolho
    g.cyl(0.012, 0.012, (0.062, -0.05, 0.02), "accent", axis="X", verts=12)
    g.prism([(-0.15, -0.03), (-0.11, -0.03), (-0.14, -0.14), (-0.18, -0.13)], 0.042, (0, 0, 0), "grip", bevel=0.005)
    g.prism([(-0.2, 0.035), (-0.56, 0.02), (-0.57, -0.12), (-0.5, -0.13), (-0.36, -0.05), (-0.2, -0.035)], 0.05, (0, 0, 0), "body", bevel=0.007)
    g.box((0.04, 0.12, 0.016), (0, -0.44, 0.04), "grip", bevel=0.004)                         # apoio da cara
    g.box((0.052, 0.02, 0.14), (0, -0.57, -0.05), "grip", bevel=0.005)
    g.box((0.032, 0.06, 0.07), (0, -0.02, -0.065), "grip", bevel=0.003, mag=True)
    if heavy:
        for s in (-1, 1): g.box((0.008, 0.16, 0.008), (s * 0.02, 0.44, -0.06), "metal", rot=(30, 0, 0), bevel=0.001)
    g.point("muzzle", (0, 0.38 + length + (0.08 if heavy else 0.0), 0.012)); g.point("grip_r", (0, -0.15, -0.08)); g.point("grip_l", (0, 0.24, -0.04)); g.point("eject", (0.03, -0.03, 0.02)); g.point("scope", (0, -0.2, 0.085))

def build_kestrel():
    g = Gun("kestrel"); sniper(g, 0.36, 0.019, 0.2, False); g.export()

def build_longbow():
    g = Gun("longbow"); sniper(g, 0.5, 0.025, 0.26, True); g.export()

def build_edge():
    g = Gun("edge")
    # lâmina tanto com fio e contra-fio
    g.prism([(0.0, 0.012), (0.16, 0.012), (0.2, 0.0), (0.17, -0.012), (0.0, -0.016)], 0.005, (0, 0, 0), "metal", bevel=0.0012)
    g.prism([(0.02, 0.009), (0.15, 0.009), (0.17, 0.004), (0.02, 0.004)], 0.0058, (0, 0, 0), "glow", bevel=0.0)
    g.box((0.04, 0.012, 0.05), (0, -0.005, -0.002), "accent", bevel=0.003)        # guarda
    g.cyl(0.014, 0.11, (0, -0.065, -0.002), "grip", verts=10, bevel=0.003)
    for i in range(4): g.cyl(0.0148, 0.006, (0, -0.03 - i * 0.022, -0.002), "accent", verts=10, bevel=0.0)
    g.cyl(0.016, 0.014, (0, -0.125, -0.002), "body", verts=10, bevel=0.003)
    g.point("muzzle", (0, 0.2, 0.0)); g.point("grip_r", (0, -0.065, -0.002)); g.point("grip_l", (0, -0.065, -0.002))
    g.export()

def build_snub():
    g = Gun("snub")
    w = 0.036
    g.box((w, 0.07, 0.05), (0, 0.0, -0.005), "body", bevel=0.005)
    g.cyl(0.013, 0.1, (0.008, 0.08, 0.008), "metal", verts=14); g.cyl(0.013, 0.1, (-0.008, 0.08, 0.008), "metal", verts=14)   # dois canos curtos
    g.box((0.04, 0.03, 0.022), (0, 0.12, -0.012), "accent", bevel=0.003)
    g.box((0.006, 0.08, 0.003), (0, 0.06, 0.025), "glow", bevel=0.0)
    g.prism([(0.0, -0.03), (0.045, -0.03), (0.05, -0.05), (0.04, -0.058), (0.005, -0.058)], 0.016, (0, -0.005, 0), "grip", bevel=0.002)
    g.prism([(-0.04, -0.02), (0.0, -0.025), (-0.025, -0.13), (-0.075, -0.125), (-0.065, -0.03)], 0.04, (0, 0, 0), "grip", bevel=0.006)
    g.box((0.03, 0.02, 0.02), (0, -0.02, -0.03), "accent", bevel=0.002, mag=True)
    g.point("muzzle", (0, 0.13, 0.008)); g.point("grip_r", (0, -0.035, -0.075)); g.point("grip_l", (-0.01, -0.02, -0.085))
    g.export()

def build_buzz():
    g = Gun("buzz")
    a = pistol_frame(g, 0.17)
    g.box((0.034, 0.04, 0.03), (0, 0.13, 0.0), "accent", bevel=0.003)            # compensador
    for i in range(3): g.box((0.035, 0.004, 0.012), (0, 0.118 + i * 0.01, 0.012), "glow", bevel=0.0)
    g.box((0.022, 0.014, 0.16), (0, -0.01 - 0.09 * math.tan(a), -0.1), "accent", rot=(-math.degrees(a), 0, 0), bevel=0.002, mag=True)   # carregador longo
    g.point("muzzle", (0, 0.15, 0.0)); g.point("grip_r", (0, -0.015, -0.07)); g.point("grip_l", (-0.01, -0.005, -0.08)); g.point("eject", (0.016, 0.03, 0.015))
    g.export()

def build_jackal():
    g = Gun("jackal")
    a = pistol_frame(g, 0.21, slide_h=0.04, w=0.034)
    g.box((0.036, 0.05, 0.018), (0, 0.13, -0.025), "metal", bevel=0.003)
    g.box((0.008, 0.16, 0.004), (0, 0.04, 0.022), "glow", bevel=0.0)
    g.cyl(0.015, 0.05, (0, 0.175, 0.002), "accent", verts=8, bevel=0.002)
    g.box((0.022, 0.012, 0.09), (0, -0.005 - 0.06 * math.tan(a), -0.075), "accent", rot=(-math.degrees(a), 0, 0), bevel=0.002, mag=True)
    g.point("muzzle", (0, 0.2, 0.002)); g.point("grip_r", (0, -0.015, -0.07)); g.point("grip_l", (-0.01, -0.005, -0.08)); g.point("eject", (0.017, 0.04, 0.015))
    g.export()

def build_wasp():
    g = Gun("wasp")
    receiver(g, 0.22, 0.056, 0.042, -0.1)
    g.box((0.044, 0.18, 0.01), (0, 0.0, 0.033), "metal", bevel=0.002)
    g.cyl(0.012, 0.1, (0, 0.17, 0.008), "metal", verts=14)
    g.box((0.046, 0.06, 0.04), (0, 0.11, 0.0), "accent", bevel=0.004)
    g.box((0.022, 0.03, 0.03), (0, 0.0, 0.05), "metal", bevel=0.003)
    g.prism([(-0.05, -0.028), (-0.012, -0.028), (-0.035, -0.125), (-0.075, -0.12)], 0.038, (0, 0, 0), "grip", bevel=0.005)
    g.box((0.024, 0.03, 0.12), (0, 0.04, -0.085), "accent", rot=(-4, 0, 0), bevel=0.003, mag=True)
    g.prism([(-0.1, 0.02), (-0.28, 0.0), (-0.28, -0.07), (-0.24, -0.075), (-0.24, -0.02), (-0.1, -0.01)], 0.03, (0, 0, 0), "body", bevel=0.004)  # coronha aberta
    g.box((0.004, 0.16, 0.004), (0.022, 0.0, 0.015), "glow", bevel=0.0)
    g.point("muzzle", (0, 0.22, 0.008)); g.point("grip_r", (0, -0.045, -0.07)); g.point("grip_l", (0, 0.11, -0.03)); g.point("eject", (0.024, 0.0, 0.02))
    g.export()

def build_gavel():
    g = Gun("gavel")
    receiver(g, 0.3, 0.075, 0.05, -0.15)
    g.cyl(0.02, 0.32, (0, 0.3, 0.018), "metal", verts=18)
    g.box((0.054, 0.2, 0.05), (0, 0.22, -0.006), "accent", bevel=0.006)
    for i in range(4): g.box((0.056, 0.012, 0.03), (0, 0.15 + i * 0.04, -0.006), "grip", bevel=0.002)
    g.box((0.044, 0.05, 0.12), (0, 0.05, -0.09), "grip", rot=(-6, 0, 0), bevel=0.004, mag=True)      # carregador em caixa
    g.prism([(-0.1, -0.035), (-0.06, -0.035), (-0.085, -0.14), (-0.125, -0.135)], 0.044, (0, 0, 0), "grip", bevel=0.005)
    g.prism([(-0.15, 0.035), (-0.42, 0.01), (-0.43, -0.1), (-0.38, -0.11), (-0.28, -0.04), (-0.15, -0.035)], 0.046, (0, 0, 0), "body", bevel=0.006)
    g.box((0.006, 0.24, 0.004), (0.027, 0.05, 0.02), "glow", bevel=0.0)
    g.point("muzzle", (0, 0.46, 0.018)); g.point("grip_r", (0, -0.1, -0.08)); g.point("grip_l", (0, 0.22, -0.03)); g.point("eject", (0.028, 0.0, 0.02))
    g.export()

def build_mastiff():
    g = Gun("mastiff")
    g.prism([(-0.15, 0.04), (0.12, 0.04), (0.15, 0.0), (0.12, -0.04), (-0.12, -0.045), (-0.15, -0.01)], 0.05, (0, 0, 0), "body", bevel=0.006)
    g.box((0.036, 0.22, 0.012), (0, -0.02, 0.046), "metal", bevel=0.002)
    g.box((0.056, 0.2, 0.06), (0, 0.23, -0.002), "accent", bevel=0.007)
    g.cyl(0.013, 0.16, (0, 0.4, 0.01), "metal", verts=16)
    g.cyl(0.02, 0.05, (0, 0.49, 0.01), "body", verts=6, bevel=0.003)
    g.box((0.03, 0.05, 0.03), (0, 0.0, 0.065), "body", bevel=0.004); g.box((0.024, 0.004, 0.024), (0, 0.02, 0.067), "glow", bevel=0.0)
    g.prism([(-0.1, -0.04), (-0.06, -0.04), (-0.085, -0.145), (-0.125, -0.14)], 0.042, (0, 0, 0), "grip", bevel=0.005)
    g.prism([(-0.15, 0.035), (-0.4, 0.02), (-0.41, -0.1), (-0.36, -0.11), (-0.15, -0.04)], 0.048, (0, 0, 0), "body", bevel=0.006)
    g.box((0.032, 0.05, 0.13), (0, 0.04, -0.1), "grip", rot=(-8, 0, 0), bevel=0.003, mag=True)
    g.point("muzzle", (0, 0.52, 0.01)); g.point("grip_r", (0, -0.1, -0.085)); g.point("grip_l", (0, 0.24, -0.035)); g.point("eject", (0.028, 0.02, 0.02))
    g.export()

def build_sentry():
    g = Gun("sentry")
    receiver(g, 0.32, 0.058, 0.046, -0.16)
    g.box((0.05, 0.28, 0.05), (0, 0.29, 0.0), "accent", bevel=0.006)
    g.cyl(0.012, 0.3, (0, 0.55, 0.008), "metal", verts=16)
    g.cyl(0.018, 0.05, (0, 0.71, 0.008), "body", verts=8, bevel=0.003)
    g.cyl(0.017, 0.12, (0, 0.0, 0.07), "body", verts=20, bevel=0.003); g.cyl(0.015, 0.004, (0, 0.062, 0.07), "glow", verts=20, bevel=0.0)  # mira 1,5x
    g.box((0.018, 0.02, 0.03), (0, -0.03, 0.045), "metal", bevel=0.002); g.box((0.018, 0.02, 0.03), (0, 0.04, 0.045), "metal", bevel=0.002)
    g.prism([(-0.12, -0.03), (-0.08, -0.03), (-0.105, -0.135), (-0.145, -0.13)], 0.04, (0, 0, 0), "grip", bevel=0.005)
    g.prism([(-0.16, 0.035), (-0.46, 0.02), (-0.47, -0.11), (-0.42, -0.12), (-0.3, -0.05), (-0.16, -0.035)], 0.046, (0, 0, 0), "body", bevel=0.006)
    g.box((0.028, 0.05, 0.1), (0, 0.04, -0.075), "grip", rot=(-4, 0, 0), bevel=0.003, mag=True)
    g.point("muzzle", (0, 0.74, 0.008)); g.point("grip_r", (0, -0.12, -0.075)); g.point("grip_l", (0, 0.27, -0.03)); g.point("eject", (0.026, 0.0, 0.02)); g.point("scope", (0, -0.06, 0.07))
    g.export()

def build_halberd():
    g = Gun("halberd")
    g.prism([(-0.16, 0.036), (0.14, 0.036), (0.17, 0.0), (0.14, -0.036), (-0.12, -0.04), (-0.16, -0.01)], 0.05, (0, 0, 0), "body", bevel=0.006)
    g.box((0.056, 0.24, 0.056), (0, 0.27, 0.0), "accent", bevel=0.007)
    for i in range(3): g.box((0.058, 0.03, 0.008), (0, 0.2 + i * 0.06, 0.016), "grip", bevel=0.002)
    g.cyl(0.013, 0.22, (0, 0.5, 0.008), "metal", verts=16)
    g.box((0.04, 0.06, 0.03), (0, 0.62, 0.008), "body", bevel=0.004)
    g.cyl(0.02, 0.14, (0, 0.0, 0.075), "body", verts=20, bevel=0.003); g.cyl(0.024, 0.03, (0, 0.075, 0.075), "body", verts=20, bevel=0.003)   # mira 2x
    g.cyl(0.02, 0.004, (0, 0.092, 0.075), "glow", verts=20, bevel=0.0)
    g.box((0.006, 0.24, 0.004), (0.0265, 0.04, 0.012), "glow", bevel=0.0)
    g.prism([(-0.1, -0.035), (-0.06, -0.035), (-0.085, -0.14), (-0.125, -0.135)], 0.04, (0, 0, 0), "grip", bevel=0.005)
    g.prism([(-0.16, 0.03), (-0.44, 0.005), (-0.45, -0.1), (-0.4, -0.11), (-0.3, -0.04), (-0.16, -0.03)], 0.044, (0, 0, 0), "body", bevel=0.006)
    g.box((0.03, 0.045, 0.11), (0, 0.05, -0.08), "grip", rot=(-8, 0, 0), bevel=0.003, mag=True)
    g.point("muzzle", (0, 0.65, 0.008)); g.point("grip_r", (0, -0.1, -0.08)); g.point("grip_l", (0, 0.26, -0.035)); g.point("eject", (0.028, 0.02, 0.02)); g.point("scope", (0, -0.12, 0.075))
    g.export()

def build_outrider():
    g = Gun("outrider")
    sniper(g, 0.4, 0.021, 0.2, False)
    g.cyl(0.012, 0.4, (0, 0.58, -0.016), "metal", verts=16)                     # segundo cano (por baixo)
    g.box((0.034, 0.03, 0.05), (0, 0.78, -0.002), "accent", bevel=0.003)
    g.export()

def build_anvil():
    g = Gun("anvil")
    receiver(g, 0.36, 0.08, 0.06, -0.18)
    g.cyl(0.016, 0.42, (0, 0.38, 0.012), "metal", verts=16)
    g.cyl(0.03, 0.26, (0, 0.3, 0.012), "accent", verts=10, bevel=0.004)          # manga de arrefecimento
    for i in range(6): g.cyl(0.032, 0.008, (0, 0.2 + i * 0.04, 0.012), "glow", verts=10, bevel=0.0)
    g.box((0.07, 0.09, 0.09), (0.0, 0.0, -0.08), "body", bevel=0.006, mag=True)   # caixa de munição
    g.box((0.03, 0.06, 0.03), (0, -0.02, 0.06), "metal", bevel=0.003)
    g.prism([(-0.12, -0.04), (-0.08, -0.04), (-0.105, -0.15), (-0.145, -0.145)], 0.044, (0, 0, 0), "grip", bevel=0.005)
    g.prism([(-0.18, 0.04), (-0.46, 0.02), (-0.47, -0.1), (-0.42, -0.11), (-0.18, -0.045)], 0.054, (0, 0, 0), "body", bevel=0.006)
    g.box((0.04, 0.12, 0.03), (0, 0.18, -0.05), "grip", bevel=0.004)
    g.point("muzzle", (0, 0.6, 0.012)); g.point("grip_r", (0, -0.12, -0.085)); g.point("grip_l", (0, 0.18, -0.06)); g.point("eject", (0.032, 0.02, 0.02))
    g.export()

def build_titan():
    g = Gun("titan")
    receiver(g, 0.4, 0.09, 0.066, -0.2)
    g.cyl(0.018, 0.46, (0, 0.42, 0.014), "metal", verts=16)
    g.cyl(0.036, 0.3, (0, 0.33, 0.014), "body", verts=12, bevel=0.004)
    for i in range(8): g.box((0.075, 0.012, 0.012), (0, 0.2 + i * 0.035, 0.05), "accent", bevel=0.001)
    g.cyl(0.075, 0.07, (0.0, 0.02, -0.1), "accent", axis="X", verts=24, bevel=0.005, mag=True)   # tambor
    g.cyl(0.07, 0.072, (0.0, 0.02, -0.1), "glow", axis="X", verts=24, bevel=0.0, mag=True)
    g.box((0.034, 0.07, 0.035), (0, -0.02, 0.07), "metal", bevel=0.003)
    g.prism([(-0.13, -0.045), (-0.09, -0.045), (-0.115, -0.155), (-0.155, -0.15)], 0.046, (0, 0, 0), "grip", bevel=0.005)
    g.prism([(-0.2, 0.045), (-0.5, 0.02), (-0.51, -0.11), (-0.46, -0.12), (-0.2, -0.05)], 0.058, (0, 0, 0), "body", bevel=0.006)
    for sx in (-1, 1): g.box((0.008, 0.18, 0.008), (sx * 0.024, 0.56, -0.07), "metal", rot=(28, 0, 0), bevel=0.001)
    g.box((0.044, 0.1, 0.034), (0, 0.2, -0.055), "grip", bevel=0.004)
    g.point("muzzle", (0, 0.65, 0.014)); g.point("grip_r", (0, -0.13, -0.09)); g.point("grip_l", (0, 0.2, -0.07)); g.point("eject", (0.034, 0.02, 0.02))
    g.export()

BUILD = {"snub": build_snub, "buzz": build_buzz, "jackal": build_jackal, "wasp": build_wasp, "gavel": build_gavel, "mastiff": build_mastiff,
         "sentry": build_sentry, "halberd": build_halberd, "outrider": build_outrider, "anvil": build_anvil, "titan": build_titan, "pulse": build_pulse, "needle": build_needle, "verdict": build_verdict, "hornet": build_hornet, "bruiser": build_bruiser,
         "vanguard": build_vanguard, "phase": build_phase, "kestrel": build_kestrel, "longbow": build_longbow, "edge": build_edge}
if __name__ == "__main__":   # importável (skins com modelo próprio reutilizam a classe Gun)
    only = sys.argv[1:] or list(BUILD)
    for k in only: BUILD[k]()
