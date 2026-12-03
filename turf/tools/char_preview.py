#!/usr/bin/env python3
"""Render front / side / back previews of a built character kit (tools/char_build.py) with chosen meshes.

Usage: python3 tools/char_preview.py <sex> <out.png> mesh1,mesh2,...   (body, eyes, brows always shown)
       optional: --pose <bone>=<x>,<y>,<z> ... (degrees, pose-space rotation) to check deformation
"""
import bpy, math, os, sys, colorsys, zlib
from mathutils import Vector, Euler

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
args = sys.argv[1:]
sex, out, show = args[0], args[1], set(args[2].split(',')) if len(args) > 2 and args[2] else set()
poses = []
if '--pose' in args:
    for a in args[args.index('--pose') + 1:]:
        if '=' not in a: break
        b, v = a.split('=')
        poses.append((b, [math.radians(float(x)) for x in v.split(',')]))

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=os.path.join(ROOT, 'game', 'assets', 'chars2', sex + '.glb'))
show |= {'body', 'eyes', 'brows'}
PAL = [(0.15, 0.35, 0.75), (0.85, 0.3, 0.2), (0.2, 0.65, 0.35), (0.9, 0.75, 0.2), (0.55, 0.25, 0.7), (0.1, 0.1, 0.1), (0.9, 0.9, 0.9)]
order = [n for n in args[2].split(',')] if len(args) > 2 else []
for i, o in enumerate(o for o in bpy.data.objects if o.type == 'MESH'):
    if o.name not in show:
        o.hide_render = True
        continue
    m = bpy.data.materials.new(o.name)
    if o.name == 'body': c = (0.85, 0.6, 0.45)
    elif o.name == 'eyes': c = (0.95, 0.95, 0.95)
    elif o.name.startswith(('hair', 'brows', 'beard')): c = (0.2, 0.13, 0.08)
    else:
        c = PAL[order.index(o.name) % len(PAL)] if o.name in order else (0.5, 0.5, 0.5)
    m.diffuse_color = (*c, 1)
    o.data.materials.clear()
    o.data.materials.append(m)
arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
for b, r in poses:
    pb = arm.pose.bones.get(b)
    if pb:
        pb.rotation_mode = 'XYZ'
        pb.rotation_euler = Euler(r, 'XYZ')
bpy.context.view_layer.update()

sc = bpy.context.scene
sc.render.engine = 'BLENDER_WORKBENCH'
sc.display.shading.light = 'STUDIO'
sc.display.shading.color_type = 'MATERIAL'
sc.display.shading.show_cavity = True
sc.render.resolution_x, sc.render.resolution_y = 520, 900
sc.render.film_transparent = False
sc.world = bpy.data.worlds.new('w')
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
sc.collection.objects.link(cam)
sc.camera = cam
cam.data.type = 'ORTHO'
zoom = '--head' in args
cam.data.ortho_scale = 0.55 if zoom else 2.15
target = Vector((0, 0, 1.62 if zoom else 0.93))
imgs = []
for k, ang in enumerate((0, 90, 180, 35)):
    a = math.radians(ang)
    # model front faces -Y
    cam.location = target + Vector((math.sin(a) * 6, -math.cos(a) * 6, 0))
    cam.rotation_euler = (math.radians(90), 0, a)
    p = out.replace('.png', '_%d.png' % k)
    sc.render.filepath = p
    bpy.ops.render.render(write_still=True)
    imgs.append(p)
from PIL import Image
ims = [Image.open(p) for p in imgs]
W = sum(i.width for i in ims)
sheet = Image.new('RGB', (W, ims[0].height), 'white')
x = 0
for i in ims:
    sheet.paste(i, (x, 0)); x += i.width
sheet.save(out)
for p in imgs: os.remove(p)
print('preview', out)
