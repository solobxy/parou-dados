extends Node3D
## Mede se a mão atravessa a arma: pega na malha real da mão (vértices deformados pelos ossos, calculados aqui
## como a placa gráfica faz) e na malha real da arma, e conta os vértices da mão que ficam DENTRO da arma.
## Dentro = raios a partir do vértice cruzam a superfície da arma um número ímpar de vezes (5 de 7 direções).
## Conta só o que entra mais de 3 mm (à escala da mão): encostar e apertar a pega é normal, atravessar não.
## Uso: godot --headless --path . -- --dev=clipcheck [--keys=vanguard,pulse] [--agent=kairo] [--detail]
## 7 direções; dentro só se 5 concordarem (as malhas do Meshy têm cascas internas e buracos que enganam 1 raio)
const DIRS := [Vector3(0.577, 0.577, 0.577), Vector3(-0.707, 0.1, 0.7), Vector3(0.2, -0.95, -0.24), Vector3(0.9, -0.3, 0.3), Vector3(-0.3, 0.2, -0.93), Vector3(0.1, 0.99, 0.05), Vector3(-0.8, -0.5, 0.33)]

static func gun_tri(item: Node3D) -> TriangleMesh:
	var faces := PackedVector3Array()
	for mi in item.find_children("*", "MeshInstance3D", true, false):
		var m := mi as MeshInstance3D
		if m.mesh == null or not m.is_visible_in_tree(): continue
		var xf := m.global_transform
		for v in m.mesh.get_faces(): faces.append(xf * v)
	var tm := TriangleMesh.new()
	tm.create_from_faces(faces)
	return tm

## -1 fora, 0 a encostar (dentro menos de DEEP), 1 a atravessar
static func klass(tm: TriangleMesh, p: Vector3) -> int:
	var votes := 0
	var dmin := 1e9
	for d in DIRS:
		var n := 0
		var o := p
		var first := -1.0
		for i in 40:
			var r: Dictionary = tm.intersect_ray(o, d)
			if r.is_empty(): break
			if first < 0.0: first = ((r.position as Vector3) - p).length()
			n += 1
			o = (r.position as Vector3) + d * 0.0005
		if first >= 0.0: dmin = minf(dmin, first)
		if n % 2 == 1: votes += 1
	if votes >= 5: return 1 if dmin > DEEP else 0
	# fora: encosta se a superfície estiver a menos de ~4 mm (à escala da mão)
	return 0 if dmin <= DEEP * 1.3 else -1

static func inside(tm: TriangleMesh, p: Vector3) -> bool:
	return depth(tm, p) > 0.0

## profundidade aproximada dentro da arma (0 = fora): a menor distância à superfície entre os 7 raios
## (os toques de raspão, pele encostada, ficam abaixo de DEEP e não contam como atravessar)
static var DEEP := 0.0
static func depth(tm: TriangleMesh, p: Vector3) -> float:
	var votes := 0
	var dmin := 1e9
	for d in DIRS:
		var n := 0
		var o := p
		var first := -1.0
		for i in 40:
			var r: Dictionary = tm.intersect_ray(o, d)
			if r.is_empty(): break
			if first < 0.0: first = ((r.position as Vector3) - p).length()
			n += 1
			o = (r.position as Vector3) + d * 0.0005
		if n % 2 == 1:
			votes += 1
			dmin = minf(dmin, first)
	if votes < 5: return 0.0
	return dmin if dmin > DEEP else 0.0

## vértices da mão (só os da mão e dedos) no mundo, cada um com o nome do grupo: Index/Middle/Ring/Little/Thumb/Palm
static var POSED := {}   # osso -> pose global já com o IK (lida no sinal skeleton_updated)
static func hand_points(fp: FPArmsModel, right: bool) -> Array:
	var out := []
	var mi := fp.mesh
	var sk := fp.skel
	var skin := mi.skin
	var bone_of := []
	for i in skin.get_bind_count():
		var n := str(skin.get_bind_name(i))
		bone_of.append(sk.find_bone(n) if n != "" else skin.get_bind_bone(i))
	var mats := []
	for i in skin.get_bind_count():
		var b: int = bone_of[i]
		var gp: Transform3D = POSED.get(b, sk.global_transform * sk.get_bone_global_pose(b)) if b >= 0 else Transform3D()
		mats.append(gp * skin.get_bind_pose(i) if b >= 0 else Transform3D())
	var side := "Right" if right else "Left"
	for s in mi.mesh.get_surface_count():
		var arr := mi.mesh.surface_get_arrays(s)
		var V: PackedVector3Array = arr[Mesh.ARRAY_VERTEX]
		var B = arr[Mesh.ARRAY_BONES]
		var W = arr[Mesh.ARRAY_WEIGHTS]
		if B == null or W == null: continue
		var k: int = B.size() / V.size()
		for vi in V.size():
			var p := Vector3.ZERO
			var best := -1.0; var bb := -1
			for j in k:
				var w: float = W[vi * k + j]
				if w <= 0.0: continue
				var bi: int = B[vi * k + j]
				p += (mats[bi] as Transform3D) * V[vi] * w
				if w > best: best = w; bb = bi
			if bb < 0 or bone_of[bb] < 0: continue
			var bn := sk.get_bone_name(bone_of[bb])
			if not bn.begins_with(side): continue
			var grp := ""
			for g in ["Thumb", "Index", "Middle", "Ring", "Little"]:
				if bn.contains(g): grp = g
			if grp == "":
				if bn == side + "Hand": grp = "Palm"
				else: continue
			out.append([p, grp, bn])
	return out

func _ready() -> void:
	var keys := []; var agent := "kairo"; var detail := OS.get_cmdline_user_args().has("--detail")
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--keys="): keys = a.substr(7).split(",")
		if a.begins_with("--agent="): agent = a.substr(8)
	if keys.is_empty():
		for w in Data.weapons: keys.append(w.key)
	var cam := Camera3D.new(); add_child(cam)
	var va := ViewArms.new(Data.agent_by_key[agent].look)
	cam.add_child(va)
	va.set_process(false)
	var skl := va.av.skel
	skl.skeleton_updated.connect(func():
		for i in skl.get_bone_count(): POSED[i] = skl.global_transform * skl.get_bone_global_pose(i))
	DEEP = 0.003 * va.av.skel.global_transform.basis.get_scale().x
	var total := 0
	var worst := {}
	for k in keys:
		va.key = k
		va._set_item()
		va._swap = 0.0
		# ombros desta arma (VM_POSE[2]), como em jogo (a _process leva-os lá; aqui não corre)
		var vp: Array = ViewArms.POSE_OVERRIDE.get(va.shown, ViewArms.VM_POSE.get(va.shown, []))
		va._sh_off = vp[2] if vp.size() >= 3 else Vector3.ZERO
		va.hv = 0.0; va._reload = -1.0; va._inspect = -1.0; va._swing = -1.0; va._draw_k = -1.0
		va._place_item()
		va.av.skel.advance(0.0)
		await get_tree().process_frame
		va._place_item()
		await get_tree().process_frame
		await get_tree().process_frame
		if va.item == null: continue
		var tm := gun_tri(va.item)
		var s := va.spec(k)
		if detail:
			var pts0 := hand_points(va.av, true)
			var c := Vector3.ZERO
			for e in pts0: c += e[0]
			c /= maxf(1.0, pts0.size())
			var hb: Transform3D = POSED.get(va.av.skel.find_bone("RightHand"), Transform3D())
			var gp: Vector3 = va.global_transform * (va._holder() * (s.r[0] as Vector3))
			var fc := tm.get_faces()
			var aabb := AABB(fc[0], Vector3.ZERO)
			for v in fc: aabb = aabb.expand(v)
			print("  hand verts centre ", c, " hand bone ", hb.origin, " grip ", gp, " gun aabb ", aabb, " centre inside ", inside(tm, aabb.get_center()), " grip inside ", inside(tm, gp))
		var line := "CLIP %-9s" % k
		var n_item := 0
		for right in [true, false]:
			if not right and not s.has("l"): continue
			var pts := hand_points(va.av, right)
			var cnt := {}
			var n := 0
			for e in pts:
				if inside(tm, e[0]):
					cnt[e[1]] = int(cnt.get(e[1], 0)) + 1; n += 1
			line += "  %s %3d/%d %s" % ["R" if right else "L", n, pts.size(), cnt if detail or n > 0 else ""]
			n_item += n
		total += n_item
		worst[k] = n_item
		print(line)
	print("CLIP total hand vertices inside guns: %d" % total)
	print("CLIP OK" if total == 0 else "CLIP FAIL")
	get_tree().quit()
