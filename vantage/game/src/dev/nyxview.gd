extends Node3D
## Nyx em 3.ª pessoa: corpo inteiro (frente e costas) e, para cada arma, vista de perto das mãos/braços (folha de contacto).
## --dev=nyxview [--skins=midas]  ->  /home/claude/shots/nyx_body.png, nyx_hands.png
func _ready() -> void:
	var env := WorldEnvironment.new(); var e := Environment.new()
	e.background_mode = Environment.BG_COLOR; e.background_color = Color(0.30, 0.32, 0.36)
	e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR; e.ambient_light_color = Color(0.62, 0.64, 0.7); e.ambient_light_energy = 0.8
	env.environment = e; add_child(env)
	var sun := DirectionalLight3D.new(); sun.rotation_degrees = Vector3(-40, 25, 0); sun.light_energy = 1.3; add_child(sun)
	var rim := DirectionalLight3D.new(); rim.rotation_degrees = Vector3(-15, 200, 0); rim.light_energy = 0.7; add_child(rim)
	var ag: Dictionary = {}
	for a in Data.agents: if a.key == "nyx": ag = a
	var rp := RemotePlayer.new(); add_child(rp)
	rp.setup(1, 0, true, ag.look, "NYX", {})
	var cam := Camera3D.new(); cam.fov = 40; add_child(cam); cam.current = true
	var keys: Array = []
	for w in Data.weapons: keys.append(str(w.key))
	rp.set_weapon("")
	await get_tree().create_timer(1.0).timeout
	var tick := func(): rp.apply(Vector3.ZERO, 0.0, 0.0, 0.0, 3, -1, 0.016)
	# corpo inteiro: frente, 3/4 e costas
	var shots: Array = []
	for v in [Vector3(0.3, 1.25, -2.0), Vector3(-1.0, 1.4, -1.5), Vector3(1.5, 1.1, 2.0)]:
		cam.global_position = v; cam.look_at(Vector3(0, 1.05, 0))
		for i in 6: tick.call(); await get_tree().process_frame
		await RenderingServer.frame_post_draw
		var im := get_viewport().get_texture().get_image(); im.convert(Image.FORMAT_RGBA8); shots.append(im)
	var W: int = shots[0].get_width(); var H: int = shots[0].get_height()
	var out := Image.create(W * 3, H, false, Image.FORMAT_RGBA8)
	for i in shots.size(): out.blit_rect(shots[i], Rect2i(0, 0, W, H), Vector2i(W * i, 0))
	out.resize(1800, int(1800.0 * H / (W * 3)))
	out.save_png("/home/claude/shots/nyx_body.png")
	# mãos em cada arma
	var tiles: Array = []
	cam.fov = 32
	for k in keys:
		rp.set_weapon(k)
		cam.global_position = Vector3(-0.75, 1.5, -1.25); cam.look_at(Vector3(-0.05, 1.22, -0.2))
		for i in 8: tick.call(); await get_tree().process_frame
		await RenderingServer.frame_post_draw
		var im := get_viewport().get_texture().get_image(); im.convert(Image.FORMAT_RGBA8)
		im.resize(480, int(480.0 * im.get_height() / im.get_width())); tiles.append(im)
	var cols := 4; var rows := int(ceil(tiles.size() / float(cols)))
	var tw: int = tiles[0].get_width(); var th: int = tiles[0].get_height()
	var sheet := Image.create(tw * cols, th * rows, false, Image.FORMAT_RGBA8)
	for i in tiles.size(): sheet.blit_rect(tiles[i], Rect2i(0, 0, tw, th), Vector2i((i % cols) * tw, (i / cols) * th))
	sheet.save_png("/home/claude/shots/nyx_hands.png")
	print("NYX FIM", keys)
	get_tree().quit()
