extends Node3D
## Captura dos efeitos das skins: efeito de abate de cada coleção (normal e último da ronda) e as
## variantes da inspeção das facas, com o combo da aura. Grelha de 4×3 em /home/claude/shots/skinfx.png.
func _ready() -> void:
	var lv := Level.new(); add_child(lv); lv.build(Data.map, 1)
	var cam := Camera3D.new(); cam.fov = 70
	add_child(cam); cam.current = true
	var fx := Fx.new(); add_child(fx)
	var shots := []
	var at := Vector3(20, 0.0, 6)
	cam.position = at + Vector3(0, 1.5, 4.2); cam.look_at(at + Vector3(0, 1.0, 0), Vector3.UP)
	var cols := Data.collections.values().filter(func(c): return c.has("kfx"))
	var cases := []
	for i in mini(4, cols.size()): cases.append([cols[i], false])
	cases.append([cols[1], true]); cases.append([cols[cols.size() - 1], true])
	for cs in cases:
		var f: Dictionary = cs[0].finish
		fx.kill_burst(at, str(cs[0].kfx), Color(str(f.glow)), Color(str(f.get("glow2", f.glow))), cs[1])
		await get_tree().create_timer(0.3).timeout
		await RenderingServer.frame_post_draw
		shots.append(get_viewport().get_texture().get_image())
		await get_tree().create_timer(1.7).timeout
	# facas: variantes da inspeção e o combo
	cam.fov = 103; cam.keep_aspect = Camera3D.KEEP_WIDTH
	cam.position = Vector3(44.8, 1.62, 12.5); cam.look_at(Vector3(20, 1.5, 6), Vector3.UP)
	var arms := ViewArms.new(Data.agents[0].look)
	cam.add_child(arms)
	for sk in ["aurora:edge", "obsidian:edge"]:
		arms.skins = {"edge": sk}
		arms.key = "pulse"
		await get_tree().create_timer(0.4).timeout
		arms.key = "edge"
		await get_tree().create_timer(1.0).timeout
		for v in [1, 2]:
			arms.inspect(); arms._ivar = v
			await get_tree().create_timer(0.75).timeout
			await RenderingServer.frame_post_draw
			shots.append(get_viewport().get_texture().get_image())
			await get_tree().create_timer(2.2).timeout
		arms.inspect(); arms._ivar = 0
		for i in 2:
			await get_tree().create_timer(0.9).timeout
			arms.inspect()
		await get_tree().create_timer(0.45).timeout
		await RenderingServer.frame_post_draw
		shots.append(get_viewport().get_texture().get_image())
		await get_tree().create_timer(2.5).timeout
	var w: int = (shots[0] as Image).get_width() / 2; var h: int = (shots[0] as Image).get_height() / 2
	var out := Image.create(w * 4, h * 3, false, Image.FORMAT_RGBA8)
	for i in shots.size():
		var im: Image = shots[i]; im.convert(Image.FORMAT_RGBA8); im.resize(w, h)
		out.blit_rect(im, Rect2i(0, 0, w, h), Vector2i((i % 4) * w, (i / 4) * h))
	out.save_png("/home/claude/shots/skinfx.png")
	print("SKINFX FIM ", shots.size())
	get_tree().quit()
