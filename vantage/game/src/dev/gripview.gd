extends Node3D
## Vista de lado (de fora da mão direita) e de baixo, grande, da mão na pega, com o ponto de pega marcado a vermelho.
func _ready():
	var out := "/tmp"; var k := "vanguard"
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--out="): out = a.substr(6)
		if a.begins_with("--key="): k = a.substr(6)
	var env := WorldEnvironment.new(); env.environment = Environment.new()
	env.environment.background_mode = Environment.BG_COLOR; env.environment.background_color = Color(0.75, 0.78, 0.82)
	env.environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR; env.environment.ambient_light_color = Color(1, 1, 1); env.environment.ambient_light_energy = 1.2
	add_child(env)
	var cam := Camera3D.new(); add_child(cam); cam.current = true
	var va := ViewArms.new(Data.agent_by_key["kovac"].look); cam.add_child(va)
	va.key = k
	await get_tree().create_timer(1.5).timeout
	if va.av.sleeve: va.av.sleeve.visible = false
	var s := va.spec(k)
	var gp: Vector3 = va.global_transform * (va._holder() * (s.r[0] as Vector3))
	var dot := MeshInstance3D.new(); var sm := SphereMesh.new(); sm.radius = 0.002; sm.height = 0.004; dot.mesh = sm
	var mat := StandardMaterial3D.new(); mat.albedo_color = Color.RED; mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED; mat.no_depth_test = true
	dot.material_override = mat; add_child(dot); dot.global_position = gp
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--mark="):
			var f := Array(a.substr(7).split(",")).map(func(x): return float(x))
			var d2 := MeshInstance3D.new(); d2.mesh = sm
			var m2 := StandardMaterial3D.new(); m2.albedo_color = Color(0, 0.5, 1); m2.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED; m2.no_depth_test = true
			d2.material_override = m2; add_child(d2)
			d2.global_position = va.global_transform * (va._holder() * Vector3(f[0], f[1], f[2]))
	var c2 := Camera3D.new(); c2.fov = 30; c2.near = 0.001; add_child(c2)
	var hb := va.global_transform.basis
	var shots := []
	for off in [hb.x * 1.0, -hb.y * 1.0, hb.x * 0.6 - hb.z * 0.8]:
		c2.global_position = gp + off.normalized() * 0.2
		c2.look_at(gp, hb.y if absf(off.normalized().dot(hb.y)) < 0.9 else -hb.z)
		c2.current = true
		await get_tree().process_frame; await RenderingServer.frame_post_draw
		shots.append(get_viewport().get_texture().get_image())
	var im := Image.create(1800, 600, false, Image.FORMAT_RGB8)
	for i in shots.size():
		var t: Image = shots[i]; t.resize(600, 600); im.blit_rect(t, Rect2i(0, 0, 600, 600), Vector2i(i * 600, 0))
	im.save_png("%s/grip_%s.png" % [out, k])
	print("GRIPVIEW OK")
	get_tree().quit()
