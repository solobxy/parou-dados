class_name FPArmsModel
extends Node3D
## Braços da 1.ª pessoa: modelo próprio com mãos de 5 dedos e 3 falanges ("fps arms" de para, CC0,
## preparado por tools/fp_arms_build.py), em tamanho real, com o tom de pele e as luvas do agente.
## Agentes com modelo do Meshy: a manga e o antebraço são os do próprio modelo (presos a estes ossos, esticados ao
## comprimento destes braços) e destas só ficam as mãos; sem modelo, as mangas pintadas de antes.
## Tem o que a ViewArms usa de um Avatar: skel, mesh, model.

const SHOULDERS := Vector3(0.0, -0.375, 0.062)
## tamanho dos braços em relação às armas: os modelos das armas estão ~1,6x o tamanho real, por isso os braços também
## (senão a mão esquerda não chega ao guarda-mão de uma espingarda e os braços ficam finos ao lado da arma)
static var ARM_SCALE := 1.6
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
	model.scale = Vector3.ONE * ARM_SCALE
	model.position = SHOULDERS * ARM_SCALE - model.basis * (skel.transform * mid)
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
	sleeve.skin = _sleeve_skin(mdl, sex, kskin, smesh)
	sleeve.skeleton = sleeve.get_path_to(skel)
	var sm := (cm.mat as ShaderMaterial).duplicate() as ShaderMaterial
	sm.shader = load("res://assets/chars/char_baked_2s.gdshader")
	sleeve.material_override = sm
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
const SLEEVE_CUT := 0.022    # m antes do pulso do kit: a ponta da manga do modelo dobra para dentro da luva e saía em lascas
static func _handish(n: String) -> bool:
	for h in HANDISH: if n.contains(h): return true
	return false

## binds do kit levados para estes ossos: o mesmo ponto no espaço do osso, com o osso esticado ao comprimento daqui
func _sleeve_skin(mdl: String, sex: String, kskin: Skin, smesh: Mesh) -> Skin:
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
				# antebraço: a ponta da manga (cortada SLEEVE_CUT antes do pulso do kit) vai exatamente até ao pulso (mais à frente, as mangas largas tapavam a mão),
				# sem vazio entre a manga e a luva
				if n.ends_with("LowerArm"): r = cf.length() * 1.0 / maxf(ck.length() - SLEEVE_CUT, 0.05)
				# antebraço: mangas largas (casacos) estreitam até CUFF_R no punho, senão tapavam a mão toda
				var q := 1.0
				if n.ends_with("LowerArm"): q = clampf(CUFF_R / maxf(_cuff_radius(smesh, kskin, i, ck), 0.001), 0.6, 1.0)
				var st := Basis(Vector3(q, 0, 0) + a * (r - q) * a.x, Vector3(0, q, 0) + a * (r - q) * a.y, Vector3(0, 0, q) + a * (r - q) * a.z)
				rs = Basis(Quaternion(a, cf.normalized())) * st
		out.add_named_bind(n, Transform3D(rs, Vector3.ZERO) * B)
	return out

## raio típico da manga no último terço do antebraço (no espaço do osso do kit), para estreitar as mangas largas
const CUFF_R := 0.047
func _cuff_radius(smesh: Mesh, kskin: Skin, bind: int, ck: Vector3) -> float:
	var B := kskin.get_bind_pose(bind)
	var ax := ck.normalized(); var L := ck.length()
	var rs := PackedFloat32Array()
	for si in smesh.get_surface_count():
		var a: Array = smesh.surface_get_arrays(si)
		var V: PackedVector3Array = a[Mesh.ARRAY_VERTEX]
		var Bo: PackedInt32Array = a[Mesh.ARRAY_BONES]; var W: PackedFloat32Array = a[Mesh.ARRAY_WEIGHTS]
		var per := Bo.size() / maxi(V.size(), 1)
		for v in V.size():
			var w := 0.0
			for j in per: if Bo[v * per + j] == bind: w += W[v * per + j]
			if w < 0.6: continue
			var p := B * V[v]
			var t := p.dot(ax) / L
			if t < 0.6 or t > 1.0: continue
			rs.append((p - ax * p.dot(ax)).length())
	if rs.is_empty(): return CUFF_R
	rs.sort()
	return rs[int(rs.size() * 0.75)]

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
	var tip := minf(float(wx.get("RightHand", 9.0)), float(wx.get("LeftHand", 9.0))) - SLEEVE_CUT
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
			keep[v] = 1 if wa >= 0.8 and wh < 0.15 and absf(verts[v].x) < tip else 0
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
		ni = _main_pieces(ni, verts)
		if ni.is_empty(): continue
		a[Mesh.ARRAY_INDEX] = ni
		a[Mesh.ARRAY_WEIGHTS] = wts
		out.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a, [], {}, Mesh.ARRAY_FLAG_USE_8_BONE_WEIGHTS if per == 8 else 0)
	_sleeves[k] = out if out.get_surface_count() > 0 else null
	return _sleeves[k]

## só as peças grandes (o braço de cada lado): ilhas pequenas da malha do modelo (fitas, lascas do punho) ficavam a
## flutuar à volta da mão. Os vértices partidos nas costuras da UV juntam-se pela posição.
static func _main_pieces(idx: PackedInt32Array, verts: PackedVector3Array) -> PackedInt32Array:
	var key := {}
	var par := PackedInt32Array(); par.resize(verts.size())
	for v in verts.size(): par[v] = v
	var find := func(x: int) -> int:
		while par[x] != x:
			par[x] = par[par[x]]
			x = par[x]
		return x
	for v in verts.size():
		var k := Vector3i(roundi(verts[v].x * 5000.0), roundi(verts[v].y * 5000.0), roundi(verts[v].z * 5000.0))
		if key.has(k): par[find.call(v)] = find.call(int(key[k]))
		else: key[k] = v
	for t in range(0, idx.size(), 3):
		var r0: int = find.call(idx[t])
		par[find.call(idx[t + 1])] = r0
		par[find.call(idx[t + 2])] = r0
	var count := {}
	for t in range(0, idx.size(), 3):
		var r: int = find.call(idx[t])
		count[r] = int(count.get(r, 0)) + 1
	var big := 0
	for r in count: big = maxi(big, int(count[r]))
	var out := PackedInt32Array()
	for t in range(0, idx.size(), 3):
		if int(count[find.call(idx[t])]) >= big * 0.25:
			out.append(idx[t]); out.append(idx[t + 1]); out.append(idx[t + 2])
	return out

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
