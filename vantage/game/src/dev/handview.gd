extends Node3D
## Mãos de perto em cada arma (a prova que o arms_check não dá: dedos partidos, a atravessar a arma, pulsos abertos).
## Para cada arma: a vista do jogador e, para cada mão, 3 câmaras à volta do ponto onde ela agarra (lado de fora, de cima,
## de baixo). Uma folha por arma.
## Uso: xvfb-run -a godot --path game --rendering-method mobile --resolution 1200x900 -- --dev=handview --out=/pasta
##      [--agent=kovac] [--keys=vanguard,pulse]
func _ready() -> void:
	var out := "user://shots"; var agent := "kovac"; var keys := []
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--out="): out = a.substr(6)
		if a.begins_with("--agent="): agent = a.substr(8)
		if a.begins_with("--keys="): keys = a.substr(7).split(",")
	if keys.is_empty():
		for w in Data.weapons: keys.append(w.key)
	DirAccess.make_dir_recursive_absolute(out)
	var env := WorldEnvironment.new(); env.environment = Environment.new()
	env.environment.background_mode = Environment.BG_COLOR; env.environment.background_color = Color(0.55, 0.6, 0.66)
	env.environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR; env.environment.ambient_light_color = Color(0.8, 0.8, 0.82)
	add_child(env)
	var sun := DirectionalLight3D.new(); sun.rotation_degrees = Vector3(-50, 20, 0); add_child(sun)
	var cam := Camera3D.new(); cam.fov = float(Settings.get_v("fov")); cam.keep_aspect = Camera3D.KEEP_WIDTH; cam.near = 0.02
	add_child(cam); cam.current = true
	var va := ViewArms.new(Data.agent_by_key[agent].look)
	cam.add_child(va)
	var c2 := Camera3D.new(); c2.fov = 40; c2.near = 0.002; add_child(c2)
	for k in keys:
		va.key = k
		await get_tree().create_timer(1.3).timeout
		if OS.get_cmdline_user_args().has("--sleeveonly"):
			va.av.mesh.visible = false
			if va.item: va.item.visible = false
		var shots: Array[Image] = []
		await RenderingServer.frame_post_draw
		shots.append(get_viewport().get_texture().get_image())
		var s := va.spec(va.shown)
		var cb := cam.global_transform.basis
		for side in ["r", "l"]:
			if not s.has(side): continue
			var gp := va.global_transform * (va._holder() * (s[side][0] as Vector3))
			var d := 0.085 * FPArmsModel.ARM_SCALE   # m no mundo (os braços estão encolhidos para perto do olho)
			for off in [Vector3(1.0 if side == "r" else -1.0, 0.25, 0.35), Vector3(0.1, 1.0, 0.25), Vector3(0.2, -1.0, 0.3)]:
				c2.global_position = gp + cb * (off.normalized() * d)
				c2.look_at(gp, cb.z if absf(off.y) > 0.9 else cb.y)
				c2.current = true
				await get_tree().process_frame
				await RenderingServer.frame_post_draw
				shots.append(get_viewport().get_texture().get_image())
		cam.current = true
		# folha: a vista do jogador grande + até 6 planos pequenos
		var W := 1200; var H := 900
		var sheet := Image.create(W, H + 600, false, Image.FORMAT_RGB8)
		var big := shots[0]; big.resize(W, H)
		sheet.blit_rect(big, Rect2i(0, 0, W, H), Vector2i(0, 0))
		for i in range(1, shots.size()):
			var im := shots[i]; im.resize(400, 300)
			sheet.blit_rect(im, Rect2i(0, 0, 400, 300), Vector2i(((i - 1) % 3) * 400, H + ((i - 1) / 3) * 300))
		sheet.save_png("%s/hands_%s_%s.png" % [out, agent, k])
	print("HANDVIEW OK")
	get_tree().quit()
