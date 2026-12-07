extends Node3D
## Mira de ferro ao apontar (ADS): mede o ponto da mira traseira de cada arma no próprio modelo e tira capturas em ADS.
## Medir:   godot --headless --path game -- --dev=ads_sight --measure        (imprime SIGHT <key> x y z)
## Captura: xvfb-run -a godot --path game --resolution 1600x720 -- --dev=ads_sight --out=/pasta [--keys=wasp,hornet]
## Mira traseira = topo da caixa da culatra: o ponto mais alto da arma entre 40 % do comprimento a contar da boca e
## 12 % a contar da coronha (deixa de fora o ponto de mira da frente e a coronha), no plano do meio da arma.
const KEYS := ["wasp", "hornet", "mastiff", "sentry", "phase", "vanguard", "anvil", "titan"]

static func measure(key: String) -> Vector3:
	var gun := WeaponModels.make(key)
	var pts := PackedVector3Array()
	var stack: Array = [[gun, Transform3D()]]
	while not stack.is_empty():
		var it: Array = stack.pop_back()
		var nd: Node = it[0]
		var xf: Transform3D = it[1]
		for ch in nd.get_children():
			if ch is Node3D:
				var cx: Transform3D = xf * (ch as Node3D).transform
				if ch is MeshInstance3D and (ch as MeshInstance3D).mesh:
					var me: Mesh = (ch as MeshInstance3D).mesh
					for si in me.get_surface_count():
						for v in (me.surface_get_arrays(si)[Mesh.ARRAY_VERTEX] as PackedVector3Array): pts.append(cx * v)
				stack.append([ch, cx])
	gun.free()
	var lo := Vector3(INF, INF, INF); var hi := -lo
	for v in pts:
		lo = lo.min(v); hi = hi.max(v)
	var L := hi.z - lo.z
	var cx := (lo.x + hi.x) * 0.5
	var halfw := (hi.x - lo.x) * 0.3
	var top := -INF
	for v in pts:
		if v.z >= lo.z + 0.40 * L and v.z <= hi.z - 0.12 * L and absf(v.x - cx) <= halfw: top = maxf(top, v.y)
	var zs := 0.0; var n := 0
	for v in pts:
		if v.z >= lo.z + 0.40 * L and v.z <= hi.z - 0.12 * L and absf(v.x - cx) <= halfw and v.y >= top - 0.004:
			zs += v.z; n += 1
	return Vector3(cx, top, zs / maxf(1, n))

func _ready() -> void:
	var out := ""; var keys: Array = KEYS
	var meas := false
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--out="): out = a.substr(6)
		if a.begins_with("--keys="): keys = Array(a.substr(7).split(","))
		if a == "--measure": meas = true
	if meas:
		for k in keys:
			var s := measure(k)
			print("SIGHT %s %.4f %.4f %.4f" % [k, s.x, s.y, s.z])
		get_tree().quit()
		return
	DirAccess.make_dir_recursive_absolute(out)
	var lv := Level.new(); add_child(lv); lv.build(Data.map, 1)
	var cam := Camera3D.new(); cam.fov = float(Settings.get_v("fov")); cam.keep_aspect = Camera3D.KEEP_WIDTH
	add_child(cam); cam.current = true
	cam.position = Vector3(44.8, 1.62, 12.5); cam.look_at(Vector3(20, 1.5, 6), Vector3.UP)
	var arms := ViewArms.new(Data.agents[0].look)
	cam.add_child(arms)
	var save := func(nm: String) -> void:
		await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png("%s/%s.png" % [out, nm])
	for k in keys:
		arms.ads = false
		cam.fov = float(Settings.get_v("fov"))
		arms.key = k
		await get_tree().create_timer(1.0).timeout
		await save.call(k + "_hip")
		var w: Dictionary = Data.weapon_by_key[k]
		cam.fov = rad_to_deg(2.0 * atan(tan(deg_to_rad(float(Settings.get_v("fov"))) / 2.0) / float(w.ads.zoom)))
		arms.ads = true
		await get_tree().create_timer(0.6).timeout
		await save.call(k + "_ads")
		# onde a mira medida ficou no ecrã (deve ser o centro)
		var sp: Vector3 = arms.pivot.global_transform * (arms.item.transform * (arms.sight(k) as Vector3))
		var px := cam.unproject_position(sp)
		var vs := get_viewport().get_visible_rect().size
		print("ADSPX %s %.1f %.1f (centro %.1f %.1f) desvio %.1f px, prof %.3f m" % [k, px.x, px.y, vs.x / 2, vs.y / 2, px.distance_to(vs / 2), cam.to_local(sp).z])
	print("ADS_SIGHT FIM")
	get_tree().quit()
