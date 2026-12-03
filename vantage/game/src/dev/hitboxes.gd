extends Node3D
## As hitboxes do servidor (config.json) por cima das personagens, de frente e de lado, de pé, agachado e a correr,
## para confirmar que a cabeça, o corpo e as pernas que se acertam são as que se veem.
func _ready() -> void:
	var env := WorldEnvironment.new(); var e := Environment.new()
	e.background_mode = Environment.BG_COLOR; e.background_color = Color(0.3, 0.32, 0.36)
	e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR; e.ambient_light_color = Color(0.7, 0.7, 0.75); e.ambient_light_energy = 0.8
	env.environment = e; add_child(env)
	var sun := DirectionalLight3D.new(); sun.rotation_degrees = Vector3(-40, 30, 0); add_child(sun)
	var H: Dictionary = Data.cfg.hitbox
	var M: Dictionary = Data.cfg.move
	var cases := [["kovac", 0.0, 0.0], ["hemlock", 1.0, 0.0], ["kairo", 0.0, 5.5], ["sola", 0.0, 0.0]]
	for i in cases.size():
		var ag: Dictionary = Data.agent_by_key[cases[i][0]]
		var rp := RemotePlayer.new()
		add_child(rp)
		rp.setup(10 + i, 1, false, ag.look, ag.name, {})
		rp.position = Vector3((i - 1.5) * 1.6, 0, 0)
		var duck: float = cases[i][1]
		var fl := 1 | 2
		for k in 40: rp.apply(rp.position + Vector3(0, 0, -cases[i][2] * 0.016 * k), 0.0, 0.0, duck, fl, 1, 0.016)
		var sc := 1.0 + (float(M.crouchH) / float(M.standH) - 1.0) * duck
		for z in ["head", "body", "legs"]:
			var h: Array = H[z]
			var mi := MeshInstance3D.new()
			var bm := BoxMesh.new(); bm.size = Vector3(h[2] * 2.0, (h[1] - h[0]) * sc, h[2] * 2.0)
			mi.mesh = bm
			var m := StandardMaterial3D.new(); m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
			m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED; m.no_depth_test = true
			m.albedo_color = {"head": Color(1, 0.2, 0.2, 0.28), "body": Color(1, 0.85, 0.2, 0.22), "legs": Color(0.2, 0.6, 1, 0.22)}[z]
			mi.material_override = m
			add_child(mi)
			mi.global_position = Vector3(rp.global_position.x, (h[0] + h[1]) * 0.5 * sc, rp.global_position.z)
	var cam := Camera3D.new(); add_child(cam); cam.current = true
	cam.projection = Camera3D.PROJECTION_ORTHOGONAL; cam.size = 2.4
	var shots := []
	for v in [Vector3(0, 1.0, 6), Vector3(6, 1.0, 0.01)]:
		cam.position = v; cam.look_at(Vector3(0, 1.0, 0), Vector3.UP)
		if v.x > 0: cam.size = 2.4
		await get_tree().create_timer(0.8).timeout
		await RenderingServer.frame_post_draw
		shots.append(get_viewport().get_texture().get_image())
	var w: int = (shots[0] as Image).get_width(); var hh: int = (shots[0] as Image).get_height()
	var out := Image.create(w, hh * 2, false, Image.FORMAT_RGBA8)
	for i in 2:
		(shots[i] as Image).convert(Image.FORMAT_RGBA8)
		out.blit_rect(shots[i], Rect2i(0, 0, w, hh), Vector2i(0, hh * i))
	out.save_png("/home/claude/shots/hitboxes.png")
	print("HB FIM")
	get_tree().quit()
