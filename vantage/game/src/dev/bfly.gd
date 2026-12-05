extends Node3D
## Tira de fotogramas do canivete borboleta na mão: ao sacar e durante a inspeção (para ver a animação).
## Uso: xvfb-run godot --path game -- --dev=bfly   → /home/claude/shots/bfly.png
func _ready() -> void:
	var lv := Level.new(); add_child(lv); lv.build(Data.map, 1)
	var cam := Camera3D.new(); cam.fov = 103; cam.keep_aspect = Camera3D.KEEP_WIDTH
	add_child(cam); cam.current = true
	cam.position = Vector3(44.8, 1.62, 12.5); cam.look_at(Vector3(20, 1.5, 6), Vector3.UP)
	var arms := ViewArms.new(Data.agents[0].look)
	cam.add_child(arms)
	var sk := "aurora:edge"
	for a in OS.get_cmdline_user_args(): if a.begins_with("--skin="): sk = a.substr(7)
	arms.skins = {"edge": sk}
	arms.key = "pulse"
	await get_tree().create_timer(0.8).timeout
	var shots := []
	arms.key = "edge"
	Engine.time_scale = 0.25   # mais devagar para apanhar fotogramas iguais em software
	for i in 6:
		await get_tree().create_timer(0.2 * 0.25).timeout
		await RenderingServer.frame_post_draw
		shots.append(get_viewport().get_texture().get_image())
	await get_tree().create_timer(0.8 * 0.25).timeout
	arms.inspect()
	for i in 10:
		await get_tree().create_timer(0.28 * 0.25).timeout
		await RenderingServer.frame_post_draw
		shots.append(get_viewport().get_texture().get_image())
	var w: int = (shots[0] as Image).get_width() / 2; var h: int = (shots[0] as Image).get_height() / 2
	var out := Image.create(w * 4, h * 4, false, Image.FORMAT_RGBA8)
	for i in shots.size():
		var im: Image = shots[i]; im.convert(Image.FORMAT_RGBA8)
		var c := im.get_region(Rect2i(im.get_width() / 2, im.get_height() / 2, im.get_width() / 2, im.get_height() / 2))
		out.blit_rect(c, Rect2i(0, 0, w, h), Vector2i((i % 4) * w, (i / 4) * h))
	out.save_png("/home/claude/shots/bfly.png")
	for q in [5, 8, 12]:
		(shots[q] as Image).save_png("/home/claude/shots/bfly_f%d.png" % q)
	print("BFLY FIM")
	get_tree().quit()
