extends Node3D
## Mãos nas armas de perto: para cada arma, vista do jogador (recortada), de lado (direita), de baixo/esquerda e
## de frente. Grava /home/claude/shots/hands_<arma>.png (4 vistas lado a lado). --keys=pulse,vanguard
func _ready() -> void:
	var env := WorldEnvironment.new(); var e := Environment.new()
	e.background_mode = Environment.BG_COLOR; e.background_color = Color(0.32, 0.34, 0.37)
	e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR; e.ambient_light_color = Color(0.6, 0.62, 0.68); e.ambient_light_energy = 0.7
	env.environment = e; add_child(env)
	var sun := DirectionalLight3D.new(); sun.rotation_degrees = Vector3(-40, 30, 0); add_child(sun)
	var cam := Camera3D.new(); cam.fov = 103; cam.keep_aspect = Camera3D.KEEP_WIDTH; cam.near = 0.005
	add_child(cam); cam.current = true
	var arms := ViewArms.new(Data.agents[0].look)
	cam.add_child(arms)
	var side := Camera3D.new(); side.near = 0.002; side.fov = 40; add_child(side)
	var keys := ["pulse", "vanguard", "edge"]
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--keys="): keys = Array(a.substr(7).split(","))
	for k in keys:
		arms.key = k
		await get_tree().create_timer(1.2).timeout
		arms.set_process(false)          # parado para as 4 vistas serem da mesma pose
		var shots := []
		var sp: Dictionary = arms.spec(k)
		var hold: Transform3D = arms.global_transform * arms._holder()
		var rh: Vector3 = hold * (sp.r[0] as Vector3)
		var lh: Vector3 = hold * ((sp.l[0] as Vector3) if sp.has("l") else (sp.r[0] as Vector3))
		var views := [null, [rh, Vector3(0.1, 0.02, 0.0)], [lh, Vector3(-0.1, 0.01, 0.0)], [lh, Vector3(0.02, -0.07, -0.06)]]
		for v in views:
			if v == null:
				cam.current = true
			else:
				var c: Vector3 = v[0]
				side.global_position = c + (v[1] as Vector3)
				v = v[1]
				side.look_at(c, Vector3.UP if absf((v as Vector3).normalized().y) < 0.8 else Vector3.FORWARD)
				side.current = true
			await get_tree().process_frame
			await RenderingServer.frame_post_draw
			var img := get_viewport().get_texture().get_image()
			if v == null:
				var sz := img.get_size()
				img = img.get_region(Rect2i(int(sz.x * 0.45), int(sz.y * 0.35), int(sz.x * 0.55), int(sz.y * 0.65)))
			img.resize(640, 480)
			shots.append(img)
		var out := Image.create(640 * 4, 480, false, Image.FORMAT_RGBA8)
		for i in shots.size():
			(shots[i] as Image).convert(Image.FORMAT_RGBA8)
			out.blit_rect(shots[i], Rect2i(0, 0, 640, 480), Vector2i(640 * i, 0))
		out.save_png("/home/claude/shots/hands_%s.png" % k)
		arms.set_process(true)
	print("HANDS FIM")
	get_tree().quit()
