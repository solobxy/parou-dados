class_name FPArmsModel
extends Node3D
## Braços da 1.ª pessoa: modelo próprio com mãos de 5 dedos e 3 falanges ("fps arms" de para, CC0,
## preparado por tools/fp_arms_build.py), em tamanho real, com o tom de pele, as luvas e as mangas do agente.
## Tem o que a ViewArms usa de um Avatar: skel, mesh, model.

const SHOULDERS := Vector3(0.0, -0.375, 0.062)
const SHOULDER_X := 0.193   # meio dos ombros no espaço da vista (onde as poses foram afinadas)
const SLEEVES := {"longsleeve": 0.07, "hoodie": 0.065, "hoodie_up": 0.065, "bomber": 0.075, "puffer": 0.08, "tee": 0.62}

var model: Node3D
var skel: Skeleton3D
var mesh: MeshInstance3D
var mat: ShaderMaterial

func _init(look = {}) -> void:
	model = (load("res://assets/chars/fp_arms.glb") as PackedScene).instantiate()
	add_child(model)
	skel = model.find_children("*", "Skeleton3D", true, false)[0]
	mesh = model.find_children("*", "MeshInstance3D", true, false)[0]
	var src := mesh.get_active_material(0) as BaseMaterial3D
	mat = ShaderMaterial.new()
	mat.shader = load("res://assets/chars/fp_arms.gdshader")
	if src: mat.set_shader_parameter("tex", src.albedo_texture)
	mesh.material_override = mat
	mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var r := skel.find_bone("RightUpperArm"); var l := skel.find_bone("LeftUpperArm")
	# ombros um pouco mais juntos (0,193 m do meio), como no rig em que as poses foram afinadas: sem isto o
	# antebraço passa dos 90° de rotação em algumas poses (teste de anatomia)
	for u in [r, l]:
		var g := skel.get_bone_global_rest(u)
		var want := g.origin * Vector3(SHOULDER_X / absf(g.origin.x), 1.0, 1.0)
		var par := skel.get_bone_global_rest(skel.get_bone_parent(u))
		var rest := skel.get_bone_rest(u)
		rest.origin = par.affine_inverse() * want
		skel.set_bone_rest(u, rest)
		skel.set_bone_pose_position(u, rest.origin)
	var mid := (skel.get_bone_global_rest(r).origin + skel.get_bone_global_rest(l).origin) * 0.5
	model.position = SHOULDERS - skel.transform * mid
	set_look(look)

## pele, luvas e mangas a partir do visual do agente (o mesmo dicionário das personagens)
func set_look(look_in) -> void:
	var look := CharKit.normalize(look_in)
	var tones := CharKit.skin_tones()
	mat.set_shader_parameter("skin_tone", Color(str(tones[clampi(int(look.get("sk", 3)), 0, tones.size() - 1)])))
	var w: Dictionary = look.get("w", {})
	var hands: Array = w.get("hands", [])
	if hands.size() >= 2:
		var p := CharKit.paint_values(str(hands[1]))
		mat.set_shader_parameter("glove_a", Color(p.a, 1.0))
		mat.set_shader_parameter("glove_b", Color(p.b, 1.0))
		mat.set_shader_parameter("fingerless", 1.0 if str(hands[0]).contains("fingerless") else 0.0)
	else:
		mat.set_shader_parameter("glove_a", Color(0, 0, 0, 0))
	var top: Array = w.get("top", [])
	var kind := str(top[0]) if top.size() >= 1 else ""
	if SLEEVES.has(kind):
		var p := CharKit.paint_values(str(top[1]) if top.size() >= 2 else "black")
		mat.set_shader_parameter("sleeve_a", Color(p.a, 1.0))
		mat.set_shader_parameter("sleeve_b", Color(p.a.darkened(0.25), 1.0))
		mat.set_shader_parameter("sleeve_from", float(SLEEVES[kind]))
	else:
		mat.set_shader_parameter("sleeve_a", Color(0, 0, 0, 0))
