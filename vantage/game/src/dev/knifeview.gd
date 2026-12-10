extends Node3D
## Facas na mão (vista do jogador): parada, a meio da inspeção e quase no fim, para cada forma.
func _ready() -> void:
	var lv := Level.new(); add_child(lv); lv.build(Data.map, 1)
	var cam := Camera3D.new(); cam.fov = 103; cam.keep_aspect = Camera3D.KEEP_WIDTH
	add_child(cam); cam.current = true
	cam.position = Vector3(44.8, 1.62, 12.5); cam.look_at(Vector3(20, 1.5, 6), Vector3.UP)
	var arms := ViewArms.new(Data.agents[0].look)
	cam.add_child(arms)
	var shots := []
	for sk in ["", "midas:edge", "synth:edge"]:
		arms.skins = {"edge": sk}
		arms.key = "pulse"
		await get_tree().create_timer(0.6).timeout
		arms.key = "edge"
		for tt in [0.25, 1.3]:
			await get_tree().create_timer(tt).timeout
			await RenderingServer.frame_post_draw
			shots.append(get_viewport().get_texture().get_image())
			shots[-1].save_png("/tmp/kv_%d.png" % (shots.size() - 1))   # imagem inteira (onde a mão esquerda aparece)
		arms.inspect()
		for tt in [0.7, 0.55]:
			await get_tree().create_timer(tt).timeout
			await RenderingServer.frame_post_draw
			shots.append(get_viewport().get_texture().get_image())
	var w: int = (shots[0] as Image).get_width() / 2; var h: int = (shots[0] as Image).get_height() / 2
	var out := Image.create(w * 4, h * 3, false, Image.FORMAT_RGBA8)
	for i in shots.size():
		var im: Image = shots[i]; im.convert(Image.FORMAT_RGBA8)
		var c := im.get_region(Rect2i(im.get_width() / 2, im.get_height() / 2, im.get_width() / 2, im.get_height() / 2))
		out.blit_rect(c, Rect2i(0, 0, w, h), Vector2i((i % 4) * w, (i / 4) * h))
	out.save_png("/home/claude/shots/knifeview.png")
	print("KV FIM")
	get_tree().quit()
