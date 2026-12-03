"""Street clutter for TURF, modelled in Blender (bpy), low poly, flat colours: game/assets/props/<name>.glb

  dumpster      skip with a slanted lid, handles and casters      ("body paint" gets a colour per copy)
  wheelie_bin   household bin with lid and two wheels               ("body paint")
  barrel        oil drum with rings                                 ("body paint")
  trash_bags    a heap of three black bin bags
  boxes         cardboard boxes, stacked and one tipped over
  tires         a stack of old tyres and one leaning on it
  pallet        a wooden pallet lying flat
Usage: python3 tools/street_props.py
"""
import math
import os
import random

import bpy  # noqa: I001  (bpy first: it sets up bmesh)
import bmesh

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "game", "assets", "props")
rnd = random.Random(7)


def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def mat(name, rgb, rough=0.7, metal=0.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*[c ** 2.2 for c in rgb], 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    return m


def obj_from_bm(bm, name, m):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    o.data.materials.append(m)
    return o


def box(name, size, at, m, rot_z=0.0, rot_x=0.0):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:            # size = half extents
        v.co.x *= size[0] * 2.0
        v.co.y *= size[1] * 2.0
        v.co.z *= size[2] * 2.0
    o = obj_from_bm(bm, name, m)
    o.location = at
    o.rotation_euler = (rot_x, 0, rot_z)
    return o


def cyl(name, r, h, at, m, seg=12, rot=(0, 0, 0)):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r, depth=h)
    o = obj_from_bm(bm, name, m)
    o.location = at
    o.rotation_euler = rot
    return o


def taper_box(name, bot, top, h, at, m):
    """Box narrower at the bottom (skips, bins)."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        up = v.co.z > 0
        s = top if up else bot     # half extents at the top / bottom
        v.co.x *= s[0] * 2.0
        v.co.y *= s[1] * 2.0
        v.co.z = h if up else 0.0
    o = obj_from_bm(bm, name, m)
    o.location = at
    return o


def blob(name, r, at, m, squash=0.8):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=r)
    for v in bm.verts:
        k = 1.0 + rnd.uniform(-0.13, 0.13)
        v.co *= k
        v.co.z *= squash
        if v.co.z < -r * 0.45 * squash:
            v.co.z = -r * 0.45 * squash          # sits flat on the ground
    o = obj_from_bm(bm, name, m)
    o.location = at
    return o


def torus(name, R, r, at, m, rot=(0, 0, 0)):
    bm = bmesh.new()
    seg, ring = 14, 6
    verts = []
    for i in range(seg):
        a = 2 * math.pi * i / seg
        row = []
        for j in range(ring):
            b = 2 * math.pi * j / ring
            x = (R + r * math.cos(b)) * math.cos(a)
            y = (R + r * math.cos(b)) * math.sin(a)
            z = r * math.sin(b) * 1.25
            row.append(bm.verts.new((x, y, z)))
        verts.append(row)
    for i in range(seg):
        for j in range(ring):
            a, b = verts[i][j], verts[(i + 1) % seg][j]
            c, d = verts[(i + 1) % seg][(j + 1) % ring], verts[i][(j + 1) % ring]
            bm.faces.new((a, b, c, d))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    o = obj_from_bm(bm, name, m)
    o.location = at
    o.rotation_euler = rot
    return o


def export(name):
    for o in bpy.context.scene.objects:
        o.select_set(True)
    bpy.context.view_layer.objects.active = bpy.context.scene.objects[0]
    bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    o.name = name
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    bpy.ops.object.shade_flat()
    path = os.path.join(OUT, name + ".glb")
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=False, export_apply=True)
    tris = sum(len(p.vertices) - 2 for p in o.data.polygons)
    print("prop", name, "tris", tris)


def dumpster():
    clear()
    paint = mat("body paint", (0.18, 0.36, 0.23), 0.55, 0.3)
    dark = mat("trim dark", (0.12, 0.12, 0.13), 0.6, 0.4)
    rubber = mat("rubber", (0.05, 0.05, 0.05), 0.9)
    taper_box("body", (0.82, 0.48), (0.95, 0.56), 1.08, (0, 0, 0.14), paint)
    box("rim", (0.97, 0.58, 0.04), (0, 0, 1.22), dark)
    # two lid halves, one propped open a little
    box("lid_a", (0.47, 0.6, 0.025), (-0.48, 0.0, 1.27), dark, rot_x=0.0)
    lid = box("lid_b", (0.47, 0.6, 0.025), (0.48, -0.08, 1.33), dark)
    lid.rotation_euler = (math.radians(14), 0, 0)
    for x in (-0.98, 0.98):
        box("bar", (0.03, 0.4, 0.03), (x, 0, 0.95), dark)
    for x in (-0.7, 0.7):
        for y in (-0.38, 0.38):
            cyl("wheel", 0.07, 0.05, (x, y, 0.07), rubber, 10, (math.pi / 2, 0, 0))
    export("dumpster")


def wheelie_bin():
    clear()
    paint = mat("body paint", (0.2, 0.35, 0.22), 0.6)
    dark = mat("trim dark", (0.1, 0.1, 0.1), 0.7)
    taper_box("body", (0.26, 0.3), (0.3, 0.36), 0.95, (0, 0, 0.03), paint)
    box("lid", (0.32, 0.39, 0.025), (0, -0.02, 1.0), paint)
    box("handle", (0.25, 0.025, 0.025), (0, 0.4, 0.93), dark)
    for x in (-0.24, 0.24):
        cyl("wheel", 0.1, 0.05, (x, 0.33, 0.1), dark, 10, (0, math.pi / 2, 0))
    export("wheelie_bin")


def barrel():
    clear()
    paint = mat("body paint", (0.15, 0.3, 0.55), 0.5, 0.5)
    ring = mat("trim dark", (0.2, 0.2, 0.22), 0.5, 0.6)
    cyl("drum", 0.29, 0.88, (0, 0, 0.44), paint, 14)
    for z in (0.3, 0.6):
        cyl("ring", 0.30, 0.035, (0, 0, z), ring, 14)
    cyl("top", 0.27, 0.02, (0, 0, 0.885), ring, 14)
    export("barrel")


def trash_bags():
    clear()
    bag = mat("bag", (0.05, 0.05, 0.06), 0.3)
    tie = mat("tie", (0.85, 0.75, 0.2), 0.6)
    for i, (x, y, r) in enumerate([(0, 0, 0.36), (0.5, 0.12, 0.31), (0.22, -0.4, 0.29)]):
        blob("bag%d" % i, r, (x, y, r * 0.45 * 0.8), bag)
        cyl("knot%d" % i, 0.05, 0.12, (x + 0.03, y, r * 1.3 * 0.8), tie, 6)
    export("trash_bags")


def boxes():
    clear()
    card = mat("cardboard", (0.66, 0.5, 0.33), 0.9)
    tape = mat("tape", (0.8, 0.72, 0.55), 0.6)
    for (sx, sy, sz, x, y, z, rz, rx) in [(0.3, 0.25, 0.22, 0, 0, 0.22, 0.1, 0), (0.22, 0.2, 0.17, 0.05, 0.02, 0.61, -0.3, 0),
                                         (0.26, 0.2, 0.2, 0.62, -0.1, 0.18, 0.5, 1.2)]:
        box("box", (sx, sy, sz), (x, y, z), card, rz, rx)
        box("tape", (sx * 1.01, 0.04, sz * 1.01), (x, y, z), tape, rz, rx)
    export("boxes")


def tires():
    clear()
    rub = mat("rubber", (0.06, 0.06, 0.065), 0.85)
    for i in range(3):
        torus("tire%d" % i, 0.27, 0.11, (0, 0, 0.14 + i * 0.27), rub, (0, 0, rnd.uniform(0, 1)))
    torus("lean", 0.27, 0.11, (0.55, 0.05, 0.38), rub, (math.radians(70), 0, math.radians(90)))
    export("tires")


def pallet():
    clear()
    wood = mat("wood", (0.62, 0.48, 0.3), 0.85)
    for y in (-0.5, 0.0, 0.5):
        box("runner", (0.6, 0.045, 0.05), (0, y, 0.05), wood)
    for i in range(7):
        box("slat", (0.05, 0.6, 0.012), (-0.52 + i * 0.173, 0, 0.112), wood)
    export("pallet")


if __name__ == "__main__":
    for f in (dumpster, wheelie_bin, barrel, trash_bags, boxes, tires, pallet):
        f()
