extends Node3D
## Procura valores do VIEWMODEL que põem a arma onde ela fica num FPS de referência: mede no ecrã onde caem a boca da arma,
## a mão do punho, a mão de apoio e a coronha, e compara com os alvos (frações do ecrã, 0..1).
## Uso: godot --path game --resolution 1280x720 -- --dev=vmfit [--key=vanguard]
const TARGET := {"muzzle": Vector2(0.55, 0.50), "grip": Vector2(0.60, 0.80), "rear": Vector2(0.98, 0.98)}

func _ready() -> void:
	var key := "vanguard"
	for a in OS.get_cmdline_user_args(): if a.begins_with("--key="): key = a.substr(6)
	var cam := Camera3D.new(); cam.fov = float(Settings.get_v("fov")); cam.keep_aspect = Camera3D.KEEP_WIDTH; cam.near = 0.02
	add_child(cam); cam.current = true
	var va := ViewArms.new(Data.agent_by_key["static"].look)
	cam.add_child(va)
	va.key = key
	await get_tree().create_timer(1.2).timeout
	var vp := get_viewport().get_visible_rect().size
	var best := [1e9, {}]
	var rng := RandomNumberGenerator.new(); rng.seed = 7
	var cur := {"vm_fov": 90.0, "vm_scale": 0.8, "vm_x": 1.5, "vm_y": 1.0, "vm_z": 0.5, "vm_rx": 2.5, "vm_ry": 0.0, "vm_rz": 0.0}
	var span := {"vm_fov": 20.0, "vm_scale": 0.3, "vm_x": 8.0, "vm_y": 8.0, "vm_z": 6.0, "vm_rx": 15.0, "vm_ry": 20.0, "vm_rz": 15.0}
	var lim := {"vm_fov": [40.0, 90.0], "vm_scale": [0.4, 1.4], "vm_x": [-20.0, 20.0], "vm_y": [-20.0, 20.0], "vm_z": [-20.0, 20.0], "vm_rx": [-45.0, 45.0], "vm_ry": [-45.0, 45.0], "vm_rz": [-45.0, 45.0]}
	for it in 700:
		var cand := cur.duplicate()
		if it > 0:
			var sc := 1.0 - float(it) / 800.0
			for k in cand: cand[k] = clampf(float(cur[k]) + rng.randf_range(-1, 1) * float(span[k]) * sc, lim[k][0], lim[k][1])
		for k in cand: Settings._v[k] = cand[k]
		va._process(0.0)
		await get_tree().process_frame
		var s := va.spec(va.shown)
		var h := va._holder()
		var pts := {"muzzle": s.get("muzzle", Vector3(0, 0, -0.5)), "grip": s.r[0], "rear": Vector3(0, 0, va._item_rear)}
		var err := 0.0
		var out := {}
		for n in pts:
			var w: Vector3 = va.global_transform * (h * (pts[n] as Vector3))
			if cam.is_position_behind(w): err += 100.0; continue
			var p := cam.unproject_position(w) / vp
			out[n] = p
			err += (p - TARGET[n]).length_squared() * (2.0 if n == "grip" else 1.0)
		# cotovelos fora do ecrã (como nos FPS: só se veem antebraços e mãos); dentro, os braços cortados viam-se
		var sk: Skeleton3D = va.av.skel
		for b in ["RightLowerArm", "LeftLowerArm"]:
			var e := sk.global_transform * sk.get_bone_global_pose(sk.find_bone(b)).origin
			if cam.is_position_behind(e): continue
			var q := cam.unproject_position(e) / vp
			var inside := minf(minf(q.x, 1.0 - q.x), minf(q.y, 1.0 - q.y))
			if inside > -0.05: err += (inside + 0.05) * 3.0
			out[b] = q
		if err < best[0]:
			best = [err, cand.duplicate()]
			cur = cand
			print("VMFIT %4d err %.4f %s %s" % [it, err, str(cand), str(out)])
	print("VMFIT BEST ", best)
	get_tree().quit()
