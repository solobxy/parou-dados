extends Node3D
## Ajusta cada mão a cada arma contra as malhas reais (a da mão, deformada pelos ossos, e a da arma), como um
## animador a encostar os dedos: 1) afasta a palma da arma até não entrar nela; 2) dobra a base de cada dedo até
## a 1.ª falange tocar na arma; 3) dobra o meio (e a ponta, que acompanha ≈ 0,7) até o resto do dedo tocar.
## Nunca passa da pose feita à mão (ArmRig.POSES) nem dos limites da junta. Grava data/hand_fit.json.
## Uso: godot --headless --path . res://src/dev/handfit.tscn -- [--keys=vanguard,pulse] [--write]
const CC := preload("res://src/dev/clipcheck.gd")
const CHAINS := ["Thumb", "Index", "Middle", "Ring", "Little"]
var DY := [0.0, 0.004, 0.008, 0.012, 0.016, 0.02, 0.025, 0.03, 0.036, 0.044, 0.052]
const DX := [0.0]
var DZ := [0.0, -0.008, 0.008, -0.016, 0.016]
const STEPS := [0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0]
const TOL := 2
const MIN_TOUCH := 40   # pontos da mão a encostar (<4 mm) para a mão não ficar a flutuar

var va: ViewArms
var k := ""
var tm: TriangleMesh
var aabb: AABB

func _on_upd() -> void:
	var skl := va.av.skel
	for i in skl.get_bone_count(): CC.POSED[i] = skl.global_transform * skl.get_bone_global_pose(i)

## vértices dentro da arma, por osso dominante (nome do osso -> n), para cada mão
func _measure(over: Dictionary, hands: Array) -> Dictionary:
	ViewArms.FIT_OVERRIDE[k] = over
	for i in 3:
		va._place_item()
		va.av.skel.advance(0.0)
		await get_tree().process_frame
	var out := {}
	for h in hands:
		var cnt := {}
		for e in CC.hand_points(va.av, h == "R"):
			var p: Vector3 = e[0]
			if aabb.has_point(p) and CC.inside(tm, p): cnt[e[2]] = int(cnt.get(e[2], 0)) + 1
		out[h] = cnt
	return out

## (vértices a atravessar, vértices a encostar) de cada mão
func _contact(over: Dictionary, hands: Array) -> Dictionary:
	ViewArms.FIT_OVERRIDE[k] = over
	for i in 3:
		va._place_item()
		va.av.skel.advance(0.0)
		await get_tree().process_frame
	var out := {}
	for h in hands:
		var deep := 0; var touch := 0
		for e in CC.hand_points(va.av, h == "R"):
			var p: Vector3 = e[0]
			if not aabb.has_point(p): continue
			var c := CC.klass(tm, p)
			if c == 1: deep += 1
			elif c == 0: touch += 1
		out[h] = [deep, touch]
	return out

static func _pose_arrays(pname: String) -> Dictionary:
	var f := {}
	var bp: Dictionary = ArmRig.POSES[pname]
	for c in bp:
		var a: Array = bp[c]
		f[c] = [a[0], a[1], a[2] if a.size() > 2 else a[1]]
	return f

static func _sum(cnt: Dictionary, names: Array) -> int:
	var n := 0
	for b in names: n += int(cnt.get(b, 0))
	return n

## 2) e 3) dobrar junta a junta até tocar
func _fingers(hands: Array, gsel: Dictionary, dsel: Dictionary, bones: Dictionary, pose: Dictionary) -> Dictionary:
	var amts := {}
	for h in hands:
		amts[h] = {}
		for c in CHAINS: amts[h][c] = [0.0, 0.0, 0.0]
	for j in 2:
		var counts := []
		for st in STEPS:
			var ov := {}
			for h in hands:
				var f := {}
				for c in CHAINS:
					var a: Array = (amts[h][c] as Array).duplicate()
					if j == 0: a = [st, 0.0, 0.0]
					else: a = [a[0], st, st * (0.8 if c == "Thumb" else 0.7)]
					f[c] = a
				ov[h] = {"g": gsel[h], "d": dsel[h], "f": f}
			counts.append(await _measure(ov, hands))
		for h in hands:
			var bp: Dictionary = ArmRig.POSES.get(pose[h], ArmRig.POSES["grip"])
			for c in CHAINS:
				var names: Array = (bones[h].get(c, []) as Array).slice(j)
				var cap := float(bp[c][mini(j, (bp[c] as Array).size() - 1)])
				var n0 := _sum(counts[0][h], names)
				var best := 0.0
				for si in STEPS.size():
					if float(STEPS[si]) > cap + 0.001: break
					if _sum(counts[si][h], names) > n0 + TOL: break
					best = STEPS[si]
				if j == 0: amts[h][c] = [best, 0.0, 0.0]
				else: amts[h][c] = [amts[h][c][0], best, best * (0.8 if c == "Thumb" else 0.7)]
	return amts

func _ready() -> void:
	var keys := []
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--keys="): keys = a.substr(7).split(",")
		# --wide: procura mais longe (guarda-mãos altos, como o da Longbow, onde o mínimo fica no limite)
		if a == "--wide": DY += [0.06, 0.07, 0.08]; DZ += [-0.024, 0.024, -0.032, 0.032]
	# --maxdy=X: corta a procura para cima (a mão não pode subir tanto que deixe de chegar na inspeção)
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--maxdy="):
			var m := float(a.substr(8))
			DY = DY.filter(func(v): return v <= m + 0.0001)
	if keys.is_empty():
		for w in Data.weapons: keys.append(w.key)
	var cam := Camera3D.new(); add_child(cam)
	va = ViewArms.new(Data.agent_by_key["kairo"].look)
	cam.add_child(va)
	va.set_process(false)
	va.av.skel.skeleton_updated.connect(_on_upd)
	var sk := va.av.skel
	CC.DEEP = 0.003 * sk.global_transform.basis.get_scale().x
	var result: Dictionary = ViewArms.hand_fit().duplicate(true)
	result.erase("_")
	var before_all := 0; var after_all := 0
	for key in keys:
		k = key
		va.key = k
		va._set_item()
		va._swap = 0.0
		va.hv = 0.0; va._reload = -1.0; va._inspect = -1.0; va._swing = -1.0; va._draw_k = -1.0
		# ombros desta arma (VM_POSE[2]), como em jogo: a orientação da mão na pega depende deles
		var vp: Array = ViewArms.POSE_OVERRIDE.get(k, ViewArms.VM_POSE.get(k, []))
		va._sh_off = vp[2] if vp.size() >= 3 else Vector3.ZERO
		ViewArms.FIT_OVERRIDE.clear()
		tm = TriangleMesh.new(); aabb = AABB()
		await _measure({}, [])
		if va.item == null: continue
		tm = CC.gun_tri(va.item)
		var fc := tm.get_faces()
		aabb = AABB(fc[0], Vector3.ZERO)
		for v in fc: aabb = aabb.expand(v)
		aabb = aabb.grow(0.002)
		var hands := ["R"]
		if va.spec(k).has("l"): hands.append("L")
		# ossos de cada dedo, por ordem (base -> ponta), e a pose feita à mão de cada mão
		var bones := {}; var pose := {}
		for h in hands:
			var arm: ArmRig.Arm = va.rig.arms[0 if h == "R" else 1]
			pose[h] = arm.pose
			bones[h] = {}
			for e in arm.fingers + arm.thumbs:
				if not bones[h].has(e[5]): bones[h][e[5]] = []
				bones[h][e[5]].append(sk.get_bone_name(e[0]))
		var palm := {"R": "RightHand", "L": "LeftHand"}
		var base: Dictionary = await _measure({}, hands)
		# 0) onde pôr a mão direita: no meio do punho, medido na malha (dev/gripfind.gd -> data/grip_find.json)
		var gsel := {}
		var gfind: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://data/grip_find.json")) if FileAccess.file_exists("res://data/grip_find.json") else {}
		for h in hands:
			gsel[h] = [0.0, 0.0, 0.0]
			if h == "R" and gfind.has(k): gsel[h] = gfind[k]
		# 1) palma: o menor afastamento com o mínimo de vértices da palma dentro
		var dsel := {}
		var pc := {}
		for dz in DZ:
			for dx in DX:
				for dy in DY:
					var ov := {}
					var open := {}
					for c in CHAINS: open[c] = [0.0, 0.0, 0.0]
					for h in hands: ov[h] = {"g": gsel[h], "d": [dx, dy, dz], "f": open}
					var m: Dictionary = await _measure(ov, hands)
					for h in hands:
						# palma e metacarpos, com a mão aberta
						var n := 0
						for b in m[h]:
							if b == palm[h] or str(b).contains("HandMeta"): n += int(m[h][b])
						var sc := n * 10.0 + (absf(dx) + absf(dy) + absf(dz)) * 100.0
						if OS.get_cmdline_user_args().has("--debug") and h == "R" and dx == 0.0: print("  palm %s d=[%s,%s,%s] n=%d" % [h, dx, dy, dz, n])
						if not pc.has(h) or sc < pc[h]: pc[h] = sc; dsel[h] = [dx, dy, dz]
		# 2) e 3) dobrar os dedos; depois confirmar que a mão TOCA na arma (palma longe demais = mão a flutuar):
		# se os dedos ficarem sem contacto, aproxima a palma (dy menor) e volta a dobrar
		var amts: Dictionary = await _fingers(hands, gsel, dsel, bones, pose)
		for h in hands:
			for tries in 6:
				var ent := {}
				for hh in hands: ent[hh] = {"g": gsel[hh], "d": dsel[hh], "f": amts[hh]}
				var ct: Dictionary = await _contact(ent, [h])
				if tries == 0: print("  TOUCH %s %s %d (dentro %d) d=%s" % [k, h, ct[h][1], ct[h][0], dsel[h]])
				if int(ct[h][1]) >= MIN_TOUCH or float(dsel[h][1]) <= 0.0: break
				print("  %s %s: só %d pontos a tocar com d=%s, aproximar a palma" % [k, h, ct[h][1], dsel[h]])
				var i := DY.find(dsel[h][1])
				dsel[h] = [dsel[h][0], DY[maxi(0, i - 2)], dsel[h][2]]
				amts = await _fingers(hands, gsel, dsel, bones, pose)
		# 4) dedo no gatilho (mão direita): o gancho mais perto do desenhado sem entrar na arma
		var trig := 1.0
		var ovt := {}
		for h in hands: ovt[h] = {"g": gsel[h], "d": dsel[h], "f": amts[h].duplicate(true)}
		var tbest := 1 << 30
		for m in [1.0, 0.85, 1.15, 0.7, 1.3, 0.55, 0.4]:
			ovt["R"]["f"]["Trigger"] = m
			var r: Dictionary = await _measure(ovt, ["R"])
			var n := _sum(r["R"], bones["R"].get("Index", []))
			if n < tbest: tbest = n; trig = m
		var line := "FIT %-9s" % k
		var entry := {}
		for h in hands:
			var f: Dictionary = amts[h].duplicate(true)
			if h == "R": f["Trigger"] = trig
			entry[h] = {"g": gsel[h], "d": dsel[h], "f": f}
		var fin: Dictionary = await _measure(entry, hands)
		for h in hands:
			var b0 := 0; var b1 := 0
			for b in base[h]: b0 += int(base[h][b])
			for b in fin[h]: b1 += int(fin[h][b])
			before_all += b0; after_all += b1
			var short := {}
			for c in CHAINS: short[c] = "%.1f/%.1f" % [amts[h][c][0], amts[h][c][1]]
			line += "  %s %d -> %d g=%s d=%s %s" % [h, b0, b1, gsel[h], dsel[h], short]
			if b1 > 0: line += " left:%s" % [fin[h]]
		result[k] = entry
		print(line)
	ViewArms.FIT_OVERRIDE.clear()
	print("FIT hand vertices inside guns: before %d, after %d" % [before_all, after_all])
	if OS.get_cmdline_user_args().has("--write"):
		var fo := FileAccess.open("res://data/hand_fit.json", FileAccess.WRITE)
		fo.store_string(JSON.stringify(result, "\t", true))
		fo.close()
		print("FIT wrote data/hand_fit.json")
	get_tree().quit()
