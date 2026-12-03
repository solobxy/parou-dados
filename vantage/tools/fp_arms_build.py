# Braços da 1.ª pessoa a partir de "fps arms (rigged only)" de para (opengameart.org/content/fps-arms-rigged-only, CC0):
# braços com mãos de 5 dedos e 3 falanges. Este script (Blender, módulo bpy) só prepara o modelo para o jogo:
#  - hierarquia simples (ombro > braço > antebraço > mão > dedos), sem os controlos de IK do autor
#  - nomes dos ossos como os do resto das personagens (RightUpperArm, RightIndexProximal, ...)
#  - tamanho real (antebraço + braço = 0,58 m, como o rig em que as poses das armas foram afinadas)
#  - máscaras nas cores dos vértices para o shader: r = mão (luva), g = distância do pulso ao ombro (manga),
#    b = pontas dos dedos (2.ª e 3.ª falanges: luvas sem dedos)
# Uso: python3 tools/fp_arms_build.py "<FPS ARMS RIG 1.blend>" game/assets/chars/fp_arms.glb
import sys, math
import bpy, mathutils

SRC, OUT = sys.argv[-2], sys.argv[-1]
bpy.ops.wm.open_mainfile(filepath=SRC)
arm = bpy.data.objects['caucasian_male_1']
body = bpy.data.objects['caucasian_male_1:Body']
for o in list(bpy.data.objects):
    if o not in (arm, body): bpy.data.objects.remove(o, do_unlink=True)
for pb in arm.pose.bones:
    for c in list(pb.constraints): pb.constraints.remove(c)
    pb.matrix_basis = mathutils.Matrix.Identity(4)

NAMES = {'clavicle': 'Shoulder', 'deltoid': 'Deltoid', 'upper_arm': 'UpperArm', 'forearm': 'LowerArm', 'hand': 'Hand',
         'palm_index': 'HandMetaIndex', 'palm_middle': 'HandMetaMiddle', 'palm_ring': 'HandMetaRing', 'palm_pinky': 'HandMetaLittle',
         'thumb.01': 'ThumbMetacarpal', 'thumb.02': 'ThumbProximal', 'thumb.03': 'ThumbDistal'}
for f, g in [('index', 'Index'), ('middle', 'Middle'), ('ring', 'Ring'), ('pinky', 'Little')]:
    for i, seg in [('01', 'Proximal'), ('02', 'Intermediate'), ('03', 'Distal')]:
        NAMES['f_%s.%s' % (f, i)] = g + seg

# a mão passa a ser filha do antebraço (no original pendia do controlo de IK); controlos fora
bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode='EDIT')
eb = arm.data.edit_bones
for s in ('R', 'L'):
    eb['hand.' + s].parent = eb['forearm.' + s]
    eb.remove(eb['hand.%s.control' % s])
bpy.ops.object.mode_set(mode='OBJECT')
for b in arm.data.bones:
    base, s = b.name.rsplit('.', 1) if b.name.count('.') else (b.name, '')
    if b.name.startswith('thumb.') or b.name.startswith('f_'):
        base, s = b.name[:-2], b.name[-1]
    side = 'Right' if s == 'R' else 'Left'
    new = side + NAMES[base]
    vg = body.vertex_groups.get(b.name)
    b.name = new
    if vg is not None and vg.name != new: vg.name = new

# tamanho real e eixos limpos (o exportador de glTF converte Z-cima para Y-cima)
def blen(n):
    bb = arm.data.bones[n]; return (bb.tail_local - bb.head_local).length
k = 0.581 / (blen('RightUpperArm') + blen('RightLowerArm'))
arm.matrix_world = mathutils.Matrix.Diagonal((k, k, k, 1.0)) @ arm.matrix_world
for o in (arm, body):
    bpy.ops.object.select_all(action='DESELECT')
    o.select_set(True); bpy.context.view_layer.objects.active = o
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

# máscaras
bones = arm.data.bones
def seg(n): b = bones[n]; return b.head_local.copy(), b.tail_local.copy()
mesh = body.data
gname = {g.index: g.name for g in body.vertex_groups}
col = mesh.color_attributes.new(name='Col', type='FLOAT_COLOR', domain='POINT')
for v in mesh.vertices:
    w = {gname[g.group]: g.weight for g in v.groups if g.weight > 0.0}
    tot = sum(w.values()) or 1.0
    side = 'Right' if v.co.x > 0 else 'Left'
    hand = sum(x for n, x in w.items() if any(t in n for t in ('Hand', 'Index', 'Middle', 'Ring', 'Little', 'Thumb'))) / tot
    e0, e1 = seg(side + 'LowerArm')        # cotovelo -> pulso
    s0, s1 = seg(side + 'UpperArm')        # ombro -> cotovelo
    def frac(a, b):
        d = b - a; return max(0.0, min(1.0, (v.co - a).dot(d) / d.length_squared))
    t_fore = 0.5 * (1.0 - frac(e0, e1))
    t_up = 0.5 + 0.5 * (1.0 - frac(s0, s1))
    wf = w.get(side + 'LowerArm', 0.0)
    wu = sum(x for n, x in w.items() if n.endswith(('UpperArm', 'Deltoid', 'Shoulder')))
    t = (wf * t_fore + wu * t_up) / (wf + wu) if wf + wu > 1e-6 else 0.0
    t *= (1.0 - hand)
    tips = sum(x for n, x in w.items() if n.endswith(('Intermediate', 'Distal'))) / tot
    col.data[v.index].color = (hand, t, tips, 1.0)

# material simples com a textura (o jogo usa um shader próprio; isto só leva a imagem e os UV no ficheiro)
img = next(i for i in bpy.data.images if i.size[0] > 0)
mat = bpy.data.materials.new('fp_arms')
mat.use_nodes = True
nt = mat.node_tree
bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
tex = nt.nodes.new('ShaderNodeTexImage'); tex.image = img
nt.links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
body.data.materials.clear(); body.data.materials.append(mat)

bpy.ops.object.select_all(action='SELECT')
bpy.ops.export_scene.gltf(filepath=OUT, export_format='GLB', use_selection=True, export_animations=False,
                          export_skins=True, export_yup=True, export_vertex_color='ACTIVE', export_all_vertex_colors=False)
print('fp arms ok', OUT, 'scale', round(k, 4), 'verts', len(mesh.vertices))
