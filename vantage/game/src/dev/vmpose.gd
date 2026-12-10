extends Node3D
## Procura a pose de uma arma (ViewArms.VM_POSE: deslocamento e rotação dentro dos braços) que a põe no sítio do ecrã da
## referência, com os valores do VIEWMODEL do jogador como estão. Regras: cotovelos fora do ecrã, as duas mãos nos punhos
## (erro < 0,5 cm), nenhum limite de pulso/antebraço cortado. Imprime a melhor pose para copiar para VM_POSE.
## Uso: xvfb-run -a godot --path game --rendering-method mobile --resolution 1280x720 -- --dev=vmpose --key=vanguard --dev-timeout=580
## --clip: também penaliza vértices da mão dentro da arma (como dev/clipcheck.gd) e o «cotovelo à frente do pulso» /
## «pulso à frente do punho» (na vida real o pulso fica atrás do punho e o cotovelo atrás do pulso).
## --start: começa da pose atual da VM_POSE (afina à volta dela, mantém o estilo); --wclip=peso (omissão 0,0006).
const CC := preload("res://src/dev/clipcheck.gd")
const TARGETS := {
	# faca do Valorant Mobile: lâmina na diagonal, ponta a meio do ecrã, cabo a sair pelo canto inferior direito
	"knife": {"muzzle": Vector2(0.60, 0.74), "r": Vector2(1.0, 1.0)},
	"rifle": {"muzzle": Vector2(0.60, 0.62), "l": Vector2(0.645, 0.73), "mid": Vector2(0.84, 0.66), "rear": Vector2(1.0, 0.92), "el": Vector2(0.56, 1.35), "r": Vector2(0.96, 1.06)},
	"sidearm": {"muzzle": Vector2(0.64, 0.58), "r": Vector2(0.78, 0.84), "l": Vector2(0.74, 0.88), "mid": Vector2(0.86, 0.68)},
	"smg": {"muzzle": Vector2(0.60, 0.52), "r": Vector2(0.67, 0.85), "l": Vector2(0.64, 0.73)},
}

func _ready() -> void:
	var key := "vanguard"
	var seed := 11
	var iters := 900
	var maxroll := 40.0     # --maxroll=5: arma quase sem rolo (o Dinis não quer armas de lado na mão)
	for a0 in OS.get_cmdline_user_args(): if a0.begins_with("--maxroll="): maxroll = float(a0.substr(10))
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--key="): key = a.substr(6)
		if a.begins_with("--seed="): seed = int(a.substr(7))
	var cls := str(Data.weapon_by_key[key].cls)
	var tg: Dictionary = TARGETS["sidearm"] if cls == "sidearm" else (TARGETS["knife"] if cls == "melee" else TARGETS["rifle"])
	if OS.get_cmdline_user_args().has("--smg") and cls == "smg": tg = TARGETS["smg"]   # SMG compacta (Stinger): mãos juntas, como no Valorant   # o resto pega-se como uma espingarda
	var cam := Camera3D.new(); cam.fov = float(Settings.get_v("fov")); cam.keep_aspect = Camera3D.KEEP_WIDTH; cam.near = 0.02
	add_child(cam); cam.current = true
	var va := ViewArms.new(Data.agent_by_key["static"].look)
	cam.add_child(va)
	var pkey := key
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--skin="): va.skins = {key: a.substr(7)}
		if a.begins_with("--pkey="): pkey = a.substr(7)
	va.key = key
	await get_tree().create_timer(1.2).timeout
	var vp := get_viewport().get_visible_rect().size
	# traseira da arma (fim da coronha), no espaço do modelo
	var bb := AABB()
	var first := true
	for mi in va.item.find_children("*", "MeshInstance3D", true, false):
		var m := mi as MeshInstance3D
		var x := va.item.global_transform.affine_inverse() * m.global_transform
		var a := x * m.get_aabb()
		bb = a if first else bb.merge(a)
		first = false
	var rear := Vector3(0, bb.position.y + bb.size.y * 0.6, bb.end.z)
	print("VMPOSE rear ", rear, " aabb ", bb, " pivotS ", va.pivot.transform.basis.get_scale(), " itemS ", va.item.transform.basis.get_scale(), " modelS ", va.av.model.scale, " vaS ", va.transform.basis.get_scale())
	if OS.get_cmdline_user_args().has("--probe"): get_tree().quit(); return
	var to_m: float = va.av.model.scale.x * va.scale.x / 0.4
	var bp := {}   # poses dos ossos já com o IK (só existem dentro deste sinal)
	var skl: Skeleton3D = va.av.skel
	skl.skeleton_updated.connect(func():
		for i in skl.get_bone_count(): bp[skl.get_bone_name(i)] = skl.global_transform * skl.get_bone_global_pose(i).origin)
	var rng := RandomNumberGenerator.new(); rng.seed = seed
	var tight := OS.get_cmdline_user_args().has("--tight")
	var shp := not OS.get_cmdline_user_args().has("--nosh") and not tight
	var lsh := Vector3.ZERO
	var clip_on := OS.get_cmdline_user_args().has("--clip")
	var wclip := 0.0006
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--lz="): lsh = Vector3(0, 0, float(a.substr(5)))
		if a.begins_with("--iters="): iters = int(a.substr(8))
		if a.begins_with("--wclip="): wclip = float(a.substr(8))
	var cur := [Vector3.ZERO, Vector3(rng.randf_range(-15, 15), rng.randf_range(-15, 15), rng.randf_range(-10, 10)) if seed != 11 else Vector3.ZERO, Vector3.ZERO]
	var vp0: Array = ViewArms.VM_POSE.get(pkey, [])
	if OS.get_cmdline_user_args().has("--start") and vp0.size() >= 2:
		cur = [vp0[0], vp0[1], vp0[2] if vp0.size() >= 3 else Vector3.ZERO]
		if vp0.size() >= 4: lsh = vp0[3]
	# malha da arma no espaço do próprio modelo (feita uma vez): os vértices da mão vão para lá em cada pose
	var tm: TriangleMesh = null
	if clip_on:
		skl.skeleton_updated.connect(func():
			for i in skl.get_bone_count(): CC.POSED[i] = skl.global_transform * skl.get_bone_global_pose(i))
		var faces := PackedVector3Array()
		var inv0 := va.item.global_transform.affine_inverse()
		for mi in va.item.find_children("*", "MeshInstance3D", true, false):
			var m := mi as MeshInstance3D
			if m.mesh == null or not m.is_visible_in_tree(): continue
			var xf := inv0 * m.global_transform
			for v in m.mesh.get_faces(): faces.append(xf * v)
		tm = TriangleMesh.new()
		tm.create_from_faces(faces)
		CC.DEEP = 0.003 * skl.global_transform.basis.get_scale().x / va.item.global_transform.basis.get_scale().x
	# vértices da mão dentro da arma (step > 1: amostra, para a procura ser rápida)
	var clip_n := func(step: int) -> Array:
		var inv := va.item.global_transform.affine_inverse()
		var res := [0, 0]
		for side in 2:
			if side == 1 and not va.spec(va.shown).has("l"): continue
			var pts: Array = CC.hand_points(va.av, side == 0)
			for i in range(0, pts.size(), step):
				if CC.depth(tm, inv * (pts[i][0] as Vector3)) > 0.0: res[side] += step
		return res
	var best := [1e9, cur, {}]
	for it in iters:
		var cand := [cur[0], cur[1], cur[2]]
		if it > 0:
			var sc := maxf(0.15, 1.0 - float(it) / float(iters))
			cand[0] = (cur[0] as Vector3) + Vector3(rng.randf_range(-1, 1), rng.randf_range(-1, 1), rng.randf_range(-1, 1)) * 0.05 * sc
			cand[1] = (cur[1] as Vector3) + Vector3(rng.randf_range(-1, 1), rng.randf_range(-1, 1), rng.randf_range(-1, 1)) * 18.0 * sc
			cand[0] = (cand[0] as Vector3).clamp(Vector3(-0.15, -0.15, -0.35), Vector3(0.15, 0.15, 0.15))
			cand[1] = (cand[1] as Vector3).clamp(Vector3(-40, -40, -maxroll), Vector3(40, 40, maxroll))
			if tight:
				cand[0] = (cand[0] as Vector3).clamp(Vector3(-0.06, -0.06, -0.08), Vector3(0.06, 0.06, 0.06))
				cand[1] = (cand[1] as Vector3).clamp(Vector3(-8, -8, -8), Vector3(8, 8, 8))
			if shp:
				cand[2] = (cur[2] as Vector3) + Vector3(0, rng.randf_range(-1, 1) * 0.5, rng.randf_range(-1, 1)) * 0.04 * sc
				cand[2] = (cand[2] as Vector3).clamp(Vector3(0, -0.15, -0.35), Vector3(0, 0.1, 0.1))
		ViewArms.POSE_OVERRIDE = {pkey: cand + [lsh]}
		ViewArms._spec_cache.clear()
		va._sh_off = cand[2]
		for f in 4:
			va._process(1.0 / 60.0)
			await get_tree().process_frame
		var s := va.spec(va.shown)
		var h := va._holder()
		var err := 0.0
		var out := {}
		var pts := {"muzzle": s.get("muzzle", Vector3(0, bb.get_center().y, bb.position.z)), "r": s.r[0], "rear": rear}
		if s.has("l"): pts["l"] = s.l[0]
		pts["mid"] = Vector3(0, bb.end.y - 0.03, (s.r[0] as Vector3).z)   # cima da caixa da culatra, por cima da mão direita
		for n in pts:
			if not tg.has(n): continue
			var w: Vector3 = va.global_transform * (h * (pts[n] as Vector3))
			var lz := cam.to_local(w).z
			if lz > -0.03:
				if n != "rear": err += 1.0 + (lz + 0.03) * 30.0
				continue
			var p := cam.unproject_position(w) / vp
			out[n] = p
			err += (p - tg[n]).length_squared() * (2.0 if n == "r" else 2.0 if (n == "l" and cls != "sidearm") else (0.3 if n == "rear" else 1.0))
		err += (cand[1] as Vector3).length_squared() * 1e-5
		var sk: Skeleton3D = va.av.skel
		var offb := ["RightLowerArm", "LeftLowerArm", "RightUpperArm", "LeftUpperArm"]
		if cls != "sidearm": offb += ["RightMiddleProximal", "RightHand", "RightMiddleDistal", "RightIndexDistal", "RightThumbDistal", "RightLittleDistal"]   # mão direita fora do ecrã, como no Valorant
		for b in offb:
			if not bp.has(b): continue
			var e: Vector3 = bp[b]
			if cam.is_position_behind(e): continue
			var q := cam.unproject_position(e) / vp
			var ek := {"RightLowerArm": "er", "LeftLowerArm": "el"}.get(b, "")
			if ek != "" and tg.has(ek): err += (q - tg[ek]).length_squared() * 0.15
			var inside := minf(minf(q.x, 1.0 - q.x), minf(q.y, 1.0 - q.y))
			if inside > -0.03: err += (inside + 0.03) * 4.0
		# cotovelo atrás do pulso e pulso atrás do punho (eixo z da câmara: mais atrás = maior), por braço
		if clip_on:
			var gz := [cam.to_local(va.global_transform * (h * (s.r[0] as Vector3))).z]
			if s.has("l"): gz.append(cam.to_local(va.global_transform * (h * (s.l[0] as Vector3))).z)
			var bz := 0.0
			for i in gz.size():
				var sd := "Right" if i == 0 else "Left"
				if not bp.has(sd + "LowerArm") or not bp.has(sd + "Hand"): continue
				var ez: float = cam.to_local(bp[sd + "LowerArm"]).z
				var wz: float = cam.to_local(bp[sd + "Hand"]).z
				var wgt := 1.0 if i == 0 else 0.5
				bz += (maxf(0.0, wz - ez + 0.01) + maxf(0.0, float(gz[i]) - wz)) * wgt
			out["behind"] = snappedf(bz * 100.0, 0.1)
			err += bz * 2.0
		for b in ["RightHand", "LeftHand", "RightMiddleDistal", "RightMiddleProximal"]:
			if not bp.has(b): out[b] = "none"; continue
			var e2: Vector3 = bp[b]
			out[b] = [cam.unproject_position(e2) / vp, snappedf(cam.to_local(e2).z, 0.001)]
		var r: ArmRig = va.rig
		for i in (2 if s.has("l") else 1):
			var re := float(r.reach_err[i]) * va.av.model.scale.x
			if re > 0.005: err += (re - 0.005) * 60.0
			if r.clamped[i]: err += 0.05
			# pulso direito e antebraço pouco torcidos: pega natural (a mão à volta do punho, não por cima)
			err += maxf(0.0, absf(float(r.wrist_deg[i])) - 25.0) * 0.004 + maxf(0.0, absf(float(r.twist_deg[i])) - 45.0) * 0.002
		out["reach"] = [snappedf(float(r.reach_err[0]) * va.av.model.scale.x * 100.0, 0.01), snappedf(float(r.reach_err[1]) * va.av.model.scale.x * 100.0, 0.01)]
		out["clamped"] = [r.clamped[0], r.clamped[1]]
		out["wrist"] = [snappedf(r.wrist_deg[0], 1), snappedf(r.wrist_deg[1], 1)]; out["twist"] = [snappedf(r.twist_deg[0], 1), snappedf(r.twist_deg[1], 1)]
		if clip_on and err < best[0]:
			# só para as poses que já ganham sem isto (a contagem é lenta): amostra de 1 em 3 vértices
			var cn: Array = clip_n.call(3)
			out["clip"] = cn
			err += float(cn[0] + cn[1]) * wclip
			# a recarga inclina a arma: o antebraço direito não pode passar dos limites aí (arms_check reload30/60)
			var bad := 0
			for u in [0.3, 0.6]:
				va._reload = u; va._reload_len = 2.5
				va._place_item()
				va.av.skel.advance(0.0)
				await get_tree().process_frame
				if va.rig.clamped[0]: bad += 1
			va._reload = -1.0
			out["reload_bad"] = bad
			err += bad * 0.3
		if err < best[0]:
			best = [err, cand, out]
			cur = cand
			print("VMPOSE %4d err %.4f pos %s rot %s sh %s %s" % [it, err, str((cand[0] as Vector3).snapped(Vector3.ONE * 0.001)), str((cand[1] as Vector3).snapped(Vector3.ONE * 0.1)), str((cand[2] as Vector3).snapped(Vector3.ONE * 0.001)), str(out)])
	if clip_on:
		# contagem final com todos os vértices, na melhor pose
		ViewArms.POSE_OVERRIDE = {pkey: best[1] + [lsh]}
		ViewArms._spec_cache.clear()
		va._sh_off = best[1][2]
		for f in 4:
			va._process(1.0 / 60.0)
			await get_tree().process_frame
		print("VMPOSE CLIP full ", clip_n.call(1))
	print("VMPOSE BEST \"%s\": [Vector3%s, Vector3%s, Vector3%s, Vector3%s]" % [pkey, str((best[1][0] as Vector3).snapped(Vector3.ONE * 0.001)), str((best[1][1] as Vector3).snapped(Vector3.ONE * 0.1)), str((best[1][2] as Vector3).snapped(Vector3.ONE * 0.001)), str(lsh)])
	get_tree().quit()
