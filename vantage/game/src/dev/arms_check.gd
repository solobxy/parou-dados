extends Node3D
## (VANTAGE) correr: godot --headless --path . -- --dev=arms_check
## Anatomy check for the first-person arms: every item x every motion phase. Fails (exit 1) when a wrist or
## forearm would go past its range (the rig had to clamp) or a hand doesn't reach its grip.
## Run: godot --headless --path . res://src/dev/arms_check.tscn
## --keys=a,b só essas armas; --dump=arma[:fase] imprime ombro, cotovelo, pulso e pega de cada braço

var ITEMS: Array = []
var _posed := {}

func _ready() -> void:
	for w in Data.weapons: ITEMS.append(w.key)
	# formas da faca (borboleta, karambit): a faca com a skin de uma coleção que a muda
	var seen := {}
	for c in Data.collections.values():
		var f := str(c.get("knife", ""))
		if f != "" and not seen.has(f): seen[f] = true; ITEMS.append("edge@" + str(c.key) + ":edge")
		var kd := str(c.get("kdraw", ""))
		if f == "" and kd != "" and not seen.has("kd_" + kd): seen["kd_" + kd] = true; ITEMS.append("edge@" + str(c.key) + ":edge")
	# --keys=vanguard,phase: só estas (afinação rápida; o teste a sério corre tudo)
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--keys="):
			var ks := a.substr(7).split(",")
			ITEMS = ITEMS.filter(func(x): return ks.has(str(x).split("@")[0]) or ks.has(str(x)))
	var cam := Camera3D.new()
	add_child(cam)
	var va := ViewArms.new(Data.agent_by_key["kairo"].look)
	cam.add_child(va)
	va.set_process(false)
	# poses dos ossos já com o IK (só existem dentro deste sinal)
	va.av.skel.skeleton_updated.connect(func():
		for i in va.av.skel.get_bone_count(): _posed[i] = va.av.skel.get_bone_global_pose(i))
	var to_m: float = va.av.model.scale.x          # skeleton units -> metres (rig at real size)
	# --dump=vanguard (ou vanguard:ads100): ombro, cotovelo, pulso e pega de cada braço no espaço da vista (m)
	var dump := ""
	for a in OS.get_cmdline_user_args(): if a.begins_with("--dump="): dump = a.substr(7)
	var bad := 0
	var worst := {"wrist": 0.0, "twist": 0.0, "reach": 0.0}
	var fw := {"back": 0.0, "over": 0.0, "side": 0.0, "fit": 1.0, "pen": 0, "pen_items": []}
	var per := {}
	for item_id in ITEMS:
		var k: String = str(item_id).split("@")[0]
		va.skins = {"edge": str(item_id).split("@")[1]} if str(item_id).contains("@") else {}
		va.key = k
		va._set_item()
		va._swap = 0.0
		# ombros desta arma (VM_POSE[2]), como em jogo (a _process leva-os lá; aqui não corre)
		var vp: Array = ViewArms.POSE_OVERRIDE.get(va.shown, ViewArms.VM_POSE.get(va.shown, []))
		va._sh_off = vp[2] if vp.size() >= 3 else Vector3.ZERO
		var phases := [["idle", func(): pass], ["walk", func(): va.hv = 3.4; va._bob = 1.3],
			["sprint", func(): va.hv = 6.0; va.sprinting = true], ["crouch", func(): va.crouching = true],
			["kick", func(): va._kick = 1.0], ["reach", func(): va._reach = 0.5], ["eat", func(): va._eat = 0.5],
			["work", func(): va.work = true], ["look", func(): va._lag = Vector2(0.08, -0.08)]]
		for u in [0.05, 0.15, 0.25, 0.35, 0.45, 0.6, 0.8, 0.95]:
			phases.append(["swing%d" % int(u * 100), func(): va._swing = u; va._swing_len = 0.5])
		var cat: String = "melee" if k == "edge" else "gun"
		phases.append(["reload30", func(): va._reload = 0.3; va._reload_len = 2.5])
		phases.append(["reload60", func(): va._reload = 0.6; va._reload_len = 2.5])
		for iv in 3:
			for iu in [0.25, 0.4, 0.55, 0.7, 0.85]:
				phases.append(["inspect%d_v%d" % [int(iu * 100), iv], func(): va._inspect = iu; va._ivar = iv])
		if k == "edge":
			# sacar a faca (entrada pela direita, mão esquerda a chegar; assinaturas toss/twirl/rise das skins)
			for du in [0.05, 0.2, 0.35, 0.5, 0.7, 0.9]:
				phases.append(["draw%d" % int(du * 100), func(): va._draw_k = du])
		elif bool(Data.weapon_by_key.get(k, {}).get("ads", {}).get("scope", false)) or va.sight(k) != null:
			# a apontar: a meio da subida e apontado, lunetas e miras de ferro (desde 10/12 os braços acompanham a arma
			# apontada, ViewArms._ads_arms; --ads ficou só por compatibilidade)
			for au in [0.5, 1.0]:
				phases.append(["ads%d" % int(au * 100), func(): va.ads = true; va.ads_k = au])
		if cat != "gun": phases = phases.filter(func(p): return p[0] != "kick")
		if cat != "food": phases = phases.filter(func(p): return p[0] != "eat")
		if cat != "melee": phases = phases.filter(func(p): return not str(p[0]).begins_with("swing"))
		for ph in phases:
			va.hv = 0.0; va.sprinting = false; va.crouching = false; va._kick = 0.0; va._reach = -1.0; va._eat = -1.0
			va.work = false; va._swing = -1.0; va._lag = Vector2.ZERO; va._bob = 0.0; va._reload = -1.0; va._inspect = -1.0; va._ivar = 0
			va._draw_k = -1.0; va.ads = false; va.ads_k = 0.0
			(ph[1] as Callable).call()
			va._knife_anim(0.0)
			va._place_item()
			va.av.skel.advance(0.0)
			await get_tree().process_frame
			var r := va.rig
			if dump != "" and (dump == str(item_id) or dump == str(item_id) + ":" + str(ph[0])) and (dump.contains(":") or str(ph[0]).begins_with("ads") or ph[0] == "idle"):
				_dump(va, str(item_id) + " " + str(ph[0]))
			var gripping: bool = k != "" and va.item != null
			var sp: Dictionary = va.spec(k) if gripping else {}
			for i in 2:
				var needs_grip: bool = gripping and (i == 0 or sp.has("l"))
				var err: float = float(r.reach_err[i]) * va.av.model.scale.x   # a apontar os braços crescem com a arma (_ads_arms)
				worst.wrist = maxf(worst.wrist, r.wrist_deg[i]); worst.twist = maxf(worst.twist, r.twist_deg[i])
				if needs_grip: worst.reach = maxf(worst.reach, err)
				var arm: ArmRig.Arm = r.arms[i]
				var fr := r.finger_report(va.av.skel, arm)
				fw.back = maxf(fw.back, fr.back); fw.over = maxf(fw.over, fr.over); fw.side = maxf(fw.side, fr.side)
				if arm.wrap and arm.grip_r > 0.0 and arm.pose != "":
					fw.fit = minf(fw.fit, arm.fit_min)
					if ph[0] == "idle" and OS.get_cmdline_user_args().has("--fitlog"): print("FIT %-10s %s %s" % [item_id, "R" if i == 0 else "L", arm.fit_log])
					if arm.fit_fail > 0 and ph[0] == "idle":
						fw.pen += arm.fit_fail
						fw.pen_items.append("%s %s" % [item_id, "R" if i == 0 else "L"])
				var why := ""
				if fr.back > 1.0 or fr.over > 1.0 or fr.side > 2.0: why = "finger bent past its range (back %.1f°, over %.1f°, sideways %.1f°)" % [fr.back, fr.over, fr.side]
				elif r.clamped[i]: why = "joint past its range (wrist %.0f°, roll %.0f°)" % [r.wrist_deg[i], r.twist_deg[i]]
				elif needs_grip and err > 0.02 and ph[0] != "sprint" and not (i == 1 and str(ph[0]).begins_with("reload")): why = "hand %.1f cm off the grip" % (err * 100.0)
				if why != "":
					bad += 1
					var kk: String = str(item_id) if k != "" else "fists"
					per[kk] = per.get(kk, 0) + 1
					if per[kk] <= 2: print("ARMS BAD %-14s %-8s %s hand: %s" % [kk, ph[0], "right" if i == 0 else "left", why])
	print("ARMS worst wrist %.0f° (max %d), roll %.0f° (max %d), grip error %.1f cm" % [worst.wrist, ArmRig.WRIST_MAX, worst.twist, ArmRig.TWIST_MAX, worst.reach * 100.0])
	print("FINGERS worst bent back %.1f°, past limit %.1f°, sideways %.1f°; hand opened to %.0f%% at most; fingers inside a grip: %d %s" % [fw.back, fw.over, fw.side, fw.fit * 100.0, fw.pen, fw.pen_items])
	if not per.is_empty(): print("ARMS per item ", per)
	print("ARMS ", "OK" if bad == 0 else "FAIL %d" % bad)
	get_tree().quit(0 if bad == 0 else 1)

## (--dump) geometria de cada braço no espaço da vista (ViewArms, à escala real antes do SHRINK): ombro, cotovelo,
## pulso, pega, eixo da pega e direção dos dedos, com o pulso e o rolo do antebraço medidos pelo rig
func _dump(va: ViewArms, tag: String) -> void:
	var sk := va.av.skel
	var from_sk: Transform3D = (sk.global_transform.affine_inverse() * va.global_transform).affine_inverse()
	var r := va.rig
	var f := func(v: Vector3) -> String: return "(%.2f %.2f %.2f)" % [v.x, v.y, v.z]
	print("DUMP %-18s arms x%.2f at %s" % [tag, va.av.model.scale.x / va._av_scale, f.call(va.av.model.position)])
	for i in 2:
		var a: ArmRig.Arm = r.arms[i]
		var S := from_sk * (_posed.get(a.upper, sk.get_bone_global_pose(a.upper)) as Transform3D).origin
		var E := from_sk * (_posed.get(a.lower, sk.get_bone_global_pose(a.lower)) as Transform3D).origin
		var W := from_sk * (_posed.get(a.hand, sk.get_bone_global_pose(a.hand)) as Transform3D).origin
		var G := from_sk * a.grip
		var ax := (from_sk.basis * a.grip_axis).normalized()
		var fd := (from_sk.basis * a.target.basis.x).normalized()
		print("DUMP %-18s %s S%s E%s W%s grip%s axis%s fingers%s wrist %.0f roll %.0f%s" % [tag, "R" if i == 0 else "L", f.call(S), f.call(E), f.call(W), f.call(G), f.call(ax), f.call(fd), r.wrist_deg[i], r.twist_deg[i], " CLAMP" if r.clamped[i] else ""])
