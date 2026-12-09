extends Node3D
## Perfil de cada arma no espaço da pega (o mesmo de SPEC): para cada fatia de 1 cm ao longo do cano,
## o ponto mais baixo/alto e a largura. Serve para escolher onde a mão esquerda agarra o guarda-mão.
## Uso: godot --headless --path . -- --dev=gunprofile --keys=longbow,outrider
func _ready():
	var cam := Camera3D.new(); add_child(cam)
	var va := ViewArms.new(Data.agent_by_key["kairo"].look); cam.add_child(va); va.set_process(false)
	var keys := []
	for a in OS.get_cmdline_user_args(): if a.begins_with("--keys="): keys = a.substr(7).split(",")
	for k in keys:
		va.key = k; va._set_item(); va._swap = 0.0
		await get_tree().process_frame
		var s := va.spec(k)
		var inv := (va.item.global_transform).affine_inverse()
		var pts := PackedVector3Array()
		for mi in va.item.find_children("*", "MeshInstance3D", true, false):
			var m := mi as MeshInstance3D
			if m.mesh == null: continue
			var xf := inv * m.global_transform
			for v in m.mesh.get_faces(): pts.append(xf * v)
		var zmin := 1e9; var zmax := -1e9
		for p in pts: zmin = minf(zmin, p.z); zmax = maxf(zmax, p.z)
		print("PROFILE %s z %.3f..%.3f  L=%s R=%s" % [k, zmin, zmax, s.l[0] if s.has("l") else "-", s.r[0]])
		var step := 0.01
		var z := zmin
		while z < zmax:
			var lo := 1e9; var hi := -1e9; var xl := 1e9; var xh := -1e9
			for p in pts:
				if p.z >= z and p.z < z + step:
					lo = minf(lo, p.y); hi = maxf(hi, p.y); xl = minf(xl, p.x); xh = maxf(xh, p.x)
			if lo < 1e8: print("  z %6.3f  y %6.3f..%6.3f  w %.3f" % [z + step * 0.5, lo, hi, xh - xl])
			z += step
	get_tree().quit()
