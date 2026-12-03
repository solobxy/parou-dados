extends Node3D
## dev: search pivot tilts that keep a held item's grip anatomical
func _ready():
	var cam := Camera3D.new(); add_child(cam)
	var va := ViewArms.new("humanMaleA"); cam.add_child(va)
	va.set_process(false)
	for k in OS.get_environment("KEYS").split(","):
		va.key = k; va._set_item()
		var sp: Dictionary = va.spec(k)
		var base: Vector3 = sp.rot
		var res := []
		for dx in [-15, 0, 15]:
			for dy in [-20, 0, 20]:
				for dz in [-20, 0, 20, 40]:
					var rot := base + Vector3(dx, dy, dz)
					va.pivot.transform = Transform3D(Basis.from_euler(rot * PI / 180.0), sp.pos)
					va._fit_reach(); va.av.skel.advance(0.0)
					await get_tree().process_frame
					var r := va.rig
					var worst := 0.0
					for i in 2: worst = maxf(worst, maxf(r.twist_deg[i] / 90.0, r.wrist_deg[i] / 72.0))
					res.append([worst, rot, r.twist_deg.duplicate(), r.wrist_deg.duplicate()])
		res.sort_custom(func(a, b): return a[0] < b[0])
		print(k, " base ", base)
		for i in 4: print("   ", res[i])
	get_tree().quit()
