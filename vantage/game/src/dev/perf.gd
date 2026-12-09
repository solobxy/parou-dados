extends Node3D
## Mede o custo de cada parte da cena (chamadas de desenho e triângulos) a partir de vários pontos do mapa:
## mapa sozinho, + sombras, + 8 personagens, + braços e arma na 1.ª pessoa. Para ver onde vale a pena cortar.
var lv: Level
var cam: Camera3D

func _info() -> String:
	return "draws=%d objs=%d tris=%dk" % [RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME),
		RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_OBJECTS_IN_FRAME),
		RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME) / 1000]

func _measure(tag: String) -> void:
	for i in 4: await RenderingServer.frame_post_draw
	var t0 := Time.get_ticks_usec()
	for i in 6: await RenderingServer.frame_post_draw
	var ms := (Time.get_ticks_usec() - t0) / 6000.0
	print("%-28s %s  frame=%.0f ms" % [tag, _info(), ms])

func _ready() -> void:
	var q := 1
	for a in OS.get_cmdline_user_args(): if a.begins_with("--q="): q = int(a.substr(4))
	lv = Level.new(); add_child(lv); lv.build(Data.map, q)
	var dv := DoorsView.new(); add_child(dv); dv.build(Data.map)
	cam = Camera3D.new(); cam.fov = 103; cam.keep_aspect = Camera3D.KEEP_WIDTH; cam.far = 220
	add_child(cam); cam.current = true
	var views := [[Vector3(44.8, 1.62, 12.5), Vector3(0, 1.4, 0), "spawn atk"], [Vector3(0, 1.62, 0), Vector3(-30, 1.4, -40), "mid -> A"],
		[Vector3(-26, 1.62, -44), Vector3(-37, 2, -52), "site A"], [Vector3(-31, 1.62, 40), Vector3(-25, 1.5, 17), "site B"]]
	print("qualidade ", q)
	for c in lv.get_children():
		if c is MeshInstance3D and c.mesh:
			var n := 0
			for si in c.mesh.get_surface_count():
				var arr: Array = c.mesh.surface_get_arrays(si)
				n += (arr[Mesh.ARRAY_INDEX].size() if arr[Mesh.ARRAY_INDEX] else arr[Mesh.ARRAY_VERTEX].size()) / 3
			var mat_name := ""
			if c.material_override is ShaderMaterial: mat_name = str((c.material_override as ShaderMaterial).get_shader_parameter("tex").resource_path.get_file()) if (c.material_override as ShaderMaterial).get_shader_parameter("tex") else "shader"
			elif c.material_override is StandardMaterial3D: mat_name = "std " + (c.material_override as StandardMaterial3D).albedo_color.to_html(false)
			print("  malha %-24s tris=%6d sombra=%s" % [mat_name, n, c.cast_shadow != GeometryInstance3D.SHADOW_CASTING_SETTING_OFF])
	for v in views:
		cam.position = v[0]; cam.look_at(v[1], Vector3.UP)
		await _measure("mapa " + v[2])
	cam.position = views[1][0]; cam.look_at(views[1][1], Vector3.UP)
	lv.sun.shadow_enabled = false
	await _measure("mid sem sombras")
	lv.sun.shadow_enabled = q >= 1
	# 8 personagens à frente
	var avs := []
	for i in 8:
		var av := Avatar.new({"b": "m" if i % 2 == 0 else "f"}, Color(0.2, 0.6, 0.9))
		add_child(av)
		av.position = Vector3(-8 - i * 2.5, 0, -10 - (i % 3) * 3)
		avs.append(av)
	await get_tree().create_timer(2.0).timeout
	await _measure("mid + 8 personagens")
	var arms := ViewArms.new({})
	cam.add_child(arms)
	await get_tree().create_timer(1.0).timeout
	await _measure("mid + 8 + braços")
	print("PERF FIM")
	get_tree().quit()
