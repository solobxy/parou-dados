extends Node3D
## Capturas da Vandal «Azulejo»: lado direito, lado esquerdo, 3/4 por cima, a meio de montar (sacar) e com a faixa
## de luz da inspeção; e a Vandal normal ao lado para comparar o tamanho. Uso: --dev=azulejo
## Grava /home/claude/shots/azulejo.png
func _ready() -> void:
	var env := WorldEnvironment.new(); var e := Environment.new()
	e.background_mode = Environment.BG_COLOR; e.background_color = Color(0.16, 0.17, 0.2)
	e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR; e.ambient_light_color = Color(0.6, 0.62, 0.68); e.ambient_light_energy = 0.55
	e.tonemap_mode = Environment.TONE_MAPPER_FILMIC; e.glow_enabled = true; e.glow_intensity = 0.4
	e.reflected_light_source = Environment.REFLECTION_SOURCE_BG
	env.environment = e; add_child(env)
	var k := DirectionalLight3D.new(); k.rotation_degrees = Vector3(-35, 30, 0); k.light_energy = 1.3; add_child(k)
	var r := DirectionalLight3D.new(); r.rotation_degrees = Vector3(-10, 200, 0); r.light_energy = 0.8; r.light_color = Color(0.75, 0.85, 1.0); add_child(r)
	var sk := "azulejo:vanguard"
	var wk := "vanguard"
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--skin="): sk = a.substr(7)
		if a.begins_with("--weapon="): wk = a.substr(9)
	if "--close" in OS.get_cmdline_user_args():
		# de perto, como na mão (lado esquerdo, de trás e um pouco de cima), com fundo de mapa claro
		e.background_color = Color(0.55, 0.6, 0.68); e.ambient_light_energy = 0.8
		var g1 := WeaponModels.make(wk, sk); add_child(g1)
		var bv := 1.0
		for a in OS.get_cmdline_user_args(): if a.begins_with("--build="): bv = float(a.substr(8))
		for mi in g1.find_children("*", "MeshInstance3D", true, false): (mi as GeometryInstance3D).set_instance_shader_parameter("build", bv)
		var c1 := Camera3D.new(); c1.fov = 50.0; add_child(c1); c1.current = true
		c1.position = Vector3(-0.42, 0.16, 0.34); c1.look_at(Vector3(0, -0.04, -0.08))
		var vw := 0
		for a in OS.get_cmdline_user_args(): if a.begins_with("--view="): vw = int(a.substr(7))
		if vw == 1: c1.position = Vector3(1.15, -0.06, -0.12); c1.look_at(Vector3(0, -0.09, -0.12))     # lado direito inteiro
		elif vw == 2: c1.position = Vector3(-1.15, -0.06, -0.12); c1.look_at(Vector3(0, -0.09, -0.12))  # lado esquerdo inteiro
		elif vw == 3: c1.position = Vector3(-0.62, 0.42, 0.52); c1.look_at(Vector3(0, -0.07, -0.14))
		elif vw == 4: c1.position = Vector3(0.32, -0.02, 0.24); c1.look_at(Vector3(0, -0.05, 0.25))        # coronha de perto
		elif vw == 5: c1.position = Vector3(-0.25, 0.04, -0.12); c1.look_at(Vector3(0, -0.01, -0.12))      # recetor e guarda-mão de perto     # 3/4 por cima, de trás
		await get_tree().create_timer(2.0).timeout
		await RenderingServer.frame_post_draw
		var tag := "" if sk.begins_with("azulejo") and wk == "vanguard" else "_" + wk + ("_" + sk.replace(":", "-") if sk != "" else "")
		get_viewport().get_texture().get_image().save_png("/home/claude/shots/azulejo_close%s%s.png" % [("" if vw == 0 else str(vw)), tag])
		print("SHOT"); get_tree().quit(); return
	var shots := [
		[Vector3(0, 90, 0), 1.0, -9.0],      # lado direito
		[Vector3(0, -90, 0), 1.0, -9.0],     # lado esquerdo
		[Vector3(-28, 125, 12), 1.0, -9.0],  # 3/4 por cima
		[Vector3(0, 90, 0), 0.45, -9.0],     # a montar
		[Vector3(0, 90, 0), 1.0, 0.05],      # faixa de luz
		[Vector3(0, 90, 0), 1.0, -9.0],      # Vandal normal (tamanho)
	]
	for i in shots.size():
		var s: Array = shots[i]
		var g := WeaponModels.make("vanguard", "" if i == 5 else sk)
		g.rotation_degrees = s[0]
		g.position = Vector3((i % 2) * 1.14 - 0.57, 1.15 - (i / 2) * 0.56, 0)
		g.scale = Vector3.ONE
		add_child(g)
		for mi in g.find_children("*", "MeshInstance3D", true, false):
			(mi as GeometryInstance3D).set_instance_shader_parameter("build", s[1])
			(mi as GeometryInstance3D).set_instance_shader_parameter("sweep", s[2])
	var cam := Camera3D.new(); cam.projection = Camera3D.PROJECTION_ORTHOGONAL; cam.size = 1.9; cam.position = Vector3(0, 0.55, 3); add_child(cam); cam.current = true
	await get_tree().create_timer(2.0).timeout
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png("/home/claude/shots/azulejo.png")
	print("SHOT")
	get_tree().quit()
