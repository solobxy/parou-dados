extends Node3D
## Tira de fotogramas da Vandal «Azulejo» na mão (1.ª pessoa, no mapa): sacar (azulejos a montar), parada com os
## azulejos a flutuar, inspeção (faixa de luz), recarga (carregador sai, parte-se, o novo monta-se) e disparo.
## Uso: xvfb-run godot --path game -- --dev=azu_fp   → /home/claude/shots/azu_fp.png
func _ready() -> void:
	var lv := Level.new(); add_child(lv); lv.build(Data.map, 1)
	var cam := Camera3D.new(); cam.fov = 103; cam.keep_aspect = Camera3D.KEEP_WIDTH
	add_child(cam); cam.current = true
	cam.position = Vector3(44.8, 1.62, 12.5); cam.look_at(Vector3(20, 1.5, 6), Vector3.UP)
	var arms := ViewArms.new(Data.agents[0].look)
	cam.add_child(arms)
	var sk := "azulejo:vanguard"
	for a in OS.get_cmdline_user_args(): if a.begins_with("--skin="): sk = a.substr(7)
	arms.skins = {"vanguard": sk}
	arms.key = "pulse"
	await get_tree().create_timer(0.6).timeout
	Engine.time_scale = 0.25
	var shots := []
	var grab := func(wait: float) -> void:
		await get_tree().create_timer(wait * 0.25).timeout
		await RenderingServer.frame_post_draw
		shots.append(get_viewport().get_texture().get_image())
	arms.key = "vanguard"
	var only_rl := "--rl" in OS.get_cmdline_user_args()
	if only_rl:
		await get_tree().create_timer(1.6 * 0.25).timeout
		arms.reload(2.5)
		Engine.time_scale = 0.0   # fotogramas em pontos certos da recarga (a 1 FPS o tempo real não serve)
		arms._build = 1.0
		for v in [0.1, 0.25, 0.36, 0.45, 0.5, 0.58, 0.66, 0.85]:
			arms._reload = v
			await get_tree().process_frame
			await get_tree().process_frame
			await RenderingServer.frame_post_draw
			shots.append(get_viewport().get_texture().get_image())
		(shots[2] as Image).save_png("/home/claude/shots/azu_rl_full2.png"); (shots[4] as Image).save_png("/home/claude/shots/azu_rl_full4.png")
		var ww: int = (shots[0] as Image).get_width() / 2; var hh: int = (shots[0] as Image).get_height() / 2
		var o2 := Image.create(ww * 4, hh * 2, false, Image.FORMAT_RGBA8)
		for i in shots.size():
			var im2: Image = shots[i]; im2.convert(Image.FORMAT_RGBA8)
			im2 = im2.get_region(Rect2i(int(im2.get_width() * 0.45), int(im2.get_height() * 0.3), int(im2.get_width() * 0.55), int(im2.get_height() * 0.7))); im2.resize(ww, hh)
			o2.blit_rect(im2, Rect2i(0, 0, ww, hh), Vector2i((i % 4) * ww, (i / 4) * hh))
		o2.save_png("/home/claude/shots/azu_rl.png"); print("AZU FIM"); get_tree().quit(); return
	for w in [0.3, 0.2, 0.2, 0.6]: await grab.call(w)          # sacar
	arms.inspect()
	for w in [0.6, 0.5, 0.5, 0.5]: await grab.call(w)          # inspeção
	await get_tree().create_timer(1.4 * 0.25).timeout
	arms.reload(2.5)
	for w in [0.5, 0.45, 0.25, 0.3, 0.3, 0.4]: await grab.call(w)   # recarga
	await get_tree().create_timer(0.8 * 0.25).timeout
	arms.recoil(1.0)
	await grab.call(0.02)
	var w0: int = (shots[0] as Image).get_width() / 2; var h0: int = (shots[0] as Image).get_height() / 2
	var out := Image.create(w0 * 4, h0 * 5, false, Image.FORMAT_RGBA8)
	for i in shots.size():
		var im: Image = shots[i]; im.convert(Image.FORMAT_RGBA8)
		var c := im.get_region(Rect2i(int(im.get_width() * 0.42), int(im.get_height() * 0.4), int(im.get_width() * 0.58), int(im.get_height() * 0.6)))
		c.resize(w0, h0)
		out.blit_rect(c, Rect2i(0, 0, w0, h0), Vector2i((i % 4) * w0, (i / 4) * h0))
	out.save_png("/home/claude/shots/azu_fp.png")
	print("AZU FIM %d" % shots.size())
	get_tree().quit()
