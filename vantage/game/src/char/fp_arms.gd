class_name FPArmsModel
extends Node3D
## Braços da 1.ª pessoa: modelo próprio com mãos de 5 dedos e 3 falanges ("fps arms" de para, CC0,
## preparado por tools/fp_arms_build.py), em tamanho real, com o tom de pele e as luvas do agente.
## Agentes com modelo do Meshy: a manga e o antebraço são os do próprio modelo (presos a estes ossos, esticados ao
## comprimento destes braços) e destas só ficam as mãos; sem modelo, as mangas pintadas de antes.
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
	_agent_sleeves(look)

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


## Manga e antebraço do modelo do Meshy do agente, no esqueleto destes braços. Os pesos do modelo apontam para os ossos do kit
## pelo nome (são os mesmos nomes): cada osso do braço leva o bind do kit, rodado e esticado ao comprimento do osso daqui.
## As mãos ficam as de 5 dedos (as luvas do kit, de perto, não têm dedos que agarrem): tiram-se da malha do modelo e,
## na malha destes braços, fica só a mão.
var sleeve: MeshInstance3D
func _agent_sleeves(look_in) -> void:
	var look := CharKit.normalize(look_in)
	var mdl := str(look.get("mdl", ""))
	var cm := CharKit.agent_model(mdl)
	if cm.is_empty(): return
	var sex := str(look.get("b", "m"))
	if sex != "m" and sex != "f": sex = "m"
	var kskin := CharKit.agent_skin(mdl, sex)
	var smesh := _sleeve_mesh(mdl, sex)
	if smesh == null: return
	sleeve = MeshInstance3D.new()
	sleeve.name = "sleeve"
	skel.add_child(sleeve)
	sleeve.mesh = smesh
	sleeve.skin = _sleeve_skin(mdl, sex, kskin)
	sleeve.skeleton = sleeve.get_path_to(skel)
	sleeve.material_override = cm.mat
	sleeve.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mesh.mesh = _hands_only(mesh.mesh, mesh.skin)
	mat.set_shader_parameter("sleeve_a", Color(0, 0, 0, 0))
	# sem luvas: a mão com a pele do antebraço do modelo (a cor do visual antigo não batia com o modelo)
	var hands: Array = (look.get("w", {}) as Dictionary).get("hands", [])
	var wc := CharKit.arm_wrist(mdl)
	# (a textura da mão é clara e o shader multiplica: medido no render da Sola, a pele igual ao antebraço fica com
	# tom 9° mais vermelho, 0,7 da saturação e 1,3 do brilho (em sRGB; a textura da mão puxa para o amarelo) da cor tirada da textura do modelo)
	if hands.size() < 2 and wc.a > 0.0:
		mat.set_shader_parameter("skin_tone", Color.from_hsv(fposmod(wc.h - 9.0 / 360.0, 1.0), wc.s * 0.7, minf(1.0, wc.v * 1.3)))
	mat.set_shader_parameter("glove_all", 1.0)

const HANDISH := ["Hand", "Thumb", "Index", "Middle", "Ring", "Little"]
static func _handish(n: String) -> bool:
	for h in HANDISH: if n.contains(h): return true
	return false

## binds do kit levados para estes ossos: o mesmo ponto no espaço do osso, com o osso esticado ao comprimento daqui
func _sleeve_skin(mdl: String, sex: String, kskin: Skin) -> Skin:
	var kid := {"RightUpperArm": "RightLowerArm", "RightLowerArm": "RightHand", "LeftUpperArm": "LeftLowerArm", "LeftLowerArm": "LeftHand"}
	var bi := {}
	for i in kskin.get_bind_count(): bi[str(kskin.get_bind_name(i))] = i
	var out := Skin.new()
	for i in kskin.get_bind_count():
		var n := str(kskin.get_bind_name(i))
		var b := skel.find_bone(n)
		if b < 0: out.add_named_bind("neutral_bone", Transform3D()); continue
		var B := kskin.get_bind_pose(i)
		var rs := Basis()
		if kid.has(n) and bi.has(kid[n]):
			var ck: Vector3 = B * (kskin.get_bind_pose(bi[kid[n]]).affine_inverse() * Vector3.ZERO)
			var c := skel.find_bone(kid[n])
			var cf: Vector3 = skel.get_bone_global_rest(b).affine_inverse() * skel.get_bone_global_rest(c).origin
			if ck.length() > 0.01 and cf.length() > 0.01:
				var a := ck.normalized()
				var r := cf.length() / ck.length()
				var st := Basis(Vector3(1, 0, 0) + a * (r - 1.0) * a.x, Vector3(0, 1, 0) + a * (r - 1.0) * a.y, Vector3(0, 0, 1) + a * (r - 1.0) * a.z)
				rs = Basis(Quaternion(a, cf.normalized())) * st
		out.add_named_bind(n, Transform3D(rs, Vector3.ZERO) * B)
	return out

## triângulos do braço do modelo (sem as luvas do kit), com os pesos só nos ossos do braço
static var _sleeves := {}
static func _sleeve_mesh(mdl: String, sex: String) -> ArrayMesh:
	var k := mdl + "/" + sex
	if _sleeves.has(k): return _sleeves[k]
	var src: Mesh = CharKit.agent_model(mdl).mesh
	var skin := CharKit.skin_of(sex)
	var ch := CharKit.arm_chain(sex)
	var arm := PackedByteArray(); arm.resize(skin.get_bind_count())
	var hand := PackedByteArray(); hand.resize(skin.get_bind_count())
	for i in skin.get_bind_count():
		var nm := str(skin.get_bind_name(i))
		arm[i] = 1 if ch["r"].has(nm) or ch["l"].has(nm) else 0
		hand[i] = 1 if arm[i] == 1 and _handish(nm) else 0
	# pulsos no espaço da malha (x): a ponta da manga (o último centímetro) sai, ficava em lascas à frente da mão
	var wx := {}
	for i in skin.get_bind_count():
		var nm := str(skin.get_bind_name(i))
		if nm == "RightHand" or nm == "LeftHand": wx[nm] = absf((skin.get_bind_pose(i).affine_inverse() * Vector3.ZERO).x)
	var tip := minf(float(wx.get("RightHand", 9.0)), float(wx.get("LeftHand", 9.0))) - 0.022
	var out := ArrayMesh.new()
	for si in src.get_surface_count():
		var a: Array = src.surface_get_arrays(si)
		var verts: PackedVector3Array = a[Mesh.ARRAY_VERTEX]
		var bones: PackedInt32Array = a[Mesh.ARRAY_BONES]
		var wts: PackedFloat32Array = (a[Mesh.ARRAY_WEIGHTS] as PackedFloat32Array).duplicate()
		var nv: int = (a[Mesh.ARRAY_VERTEX] as PackedVector3Array).size()
		var per := bones.size() / maxi(nv, 1)
		var keep := PackedByteArray(); keep.resize(nv)
		for v in nv:
			var wa := 0.0; var wh := 0.0
			for j in per:
				var b := bones[v * per + j]
				if b < 0 or b >= arm.size(): continue
				if arm[b] == 1: wa += wts[v * per + j]
				if hand[b] == 1: wh += wts[v * per + j]
			# o punho que tinha um pouco de peso na mão do kit ficava solto (lascas perto da mão): só antebraço puro
			keep[v] = 1 if wa >= 0.5 and wh < 0.15 and absf(verts[v].x) < tip else 0
			# só os ossos do braço contam (o resto, do ombro e das costas, sai e o resto renormaliza)
			if keep[v] == 1:
				for j in per:
					var b := bones[v * per + j]
					if b < 0 or b >= arm.size() or arm[b] == 0 or hand[b] == 1: wts[v * per + j] = 0.0
					else: wts[v * per + j] /= maxf(wa - wh, 0.001)
		var idx: PackedInt32Array = a[Mesh.ARRAY_INDEX]
		var ni := PackedInt32Array()
		for t in range(0, idx.size(), 3):
			if keep[idx[t]] == 1 and keep[idx[t + 1]] == 1 and keep[idx[t + 2]] == 1:
				ni.append(idx[t]); ni.append(idx[t + 1]); ni.append(idx[t + 2])
		if ni.is_empty(): continue
		a[Mesh.ARRAY_INDEX] = ni
		a[Mesh.ARRAY_WEIGHTS] = wts
		out.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a, [], {}, Mesh.ARRAY_FLAG_USE_8_BONE_WEIGHTS if per == 8 else 0)
	_sleeves[k] = out if out.get_surface_count() > 0 else null
	return _sleeves[k]

## destes braços só a mão (pulso para a frente): o antebraço e a manga passam a ser os do modelo do agente
static var _hands: Mesh
static func _hands_only(src: Mesh, skin: Skin) -> Mesh:
	if _hands != null: return _hands
	var hand := PackedByteArray(); hand.resize(skin.get_bind_count())
	for i in skin.get_bind_count(): hand[i] = 1 if _handish(str(skin.get_bind_name(i))) else 0
	var out := ArrayMesh.new()
	for si in src.get_surface_count():
		var a: Array = src.surface_get_arrays(si)
		var bones: PackedInt32Array = a[Mesh.ARRAY_BONES]
		var wts: PackedFloat32Array = a[Mesh.ARRAY_WEIGHTS]
		var nv: int = (a[Mesh.ARRAY_VERTEX] as PackedVector3Array).size()
		var per := bones.size() / maxi(nv, 1)
		var keep := PackedByteArray(); keep.resize(nv)
		for v in nv:
			var w := 0.0
			for j in per:
				var b := bones[v * per + j]
				if b >= 0 and b < hand.size() and hand[b] == 1: w += wts[v * per + j]
			keep[v] = 1 if w >= 0.5 else 0
		var idx: PackedInt32Array = a[Mesh.ARRAY_INDEX]
		var ni := PackedInt32Array()
		for t in range(0, idx.size(), 3):
			if keep[idx[t]] == 1 or keep[idx[t + 1]] == 1 or keep[idx[t + 2]] == 1:
				ni.append(idx[t]); ni.append(idx[t + 1]); ni.append(idx[t + 2])
		a[Mesh.ARRAY_INDEX] = ni
		out.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a, [], {}, Mesh.ARRAY_FLAG_USE_8_BONE_WEIGHTS if per == 8 else 0)
	_hands = out
	return out
