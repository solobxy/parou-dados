extends Node3D
## Karambit: 12 fotogramas do sacar e 16 da inspeção (vista do jogador), numa folha. Uso:
## xvfb-run -a godot --path . --rendering-method mobile --resolution 1280x720 -- --dev=karview --out=/pasta [--skin=synth:edge]
func _ready() -> void:
	var out := "user://shots"; var skin := "synth:edge"
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--out="): out = a.substr(6)
		if a.begins_with("--skin="): skin = a.substr(7)
	DirAccess.make_dir_recursive_absolute(out)
	var lv := Level.new(); add_child(lv); lv.build(Data.map, 1)
	var cam := Camera3D.new(); cam.fov = float(Settings.get_v("fov")); cam.keep_aspect = Camera3D.KEEP_WIDTH; cam.near = 0.02
	add_child(cam); cam.current = true
	cam.position = Vector3(44.8, 1.62, 12.5); cam.look_at(Vector3(20, 1.5, 6), Vector3.UP)
	var arms := ViewArms.new(Data.agent_by_key["static"].look)
	cam.add_child(arms)
	arms.skins = {"edge": skin}
	arms.key = "pulse"
	await get_tree().create_timer(0.8).timeout
	var shots := []
	arms.key = "edge"
	for i in 12:
		await get_tree().create_timer(0.08).timeout
		await RenderingServer.frame_post_draw
		shots.append(get_viewport().get_texture().get_image())
	await get_tree().create_timer(0.6).timeout
	arms.inspect()
	for i in 16:
		await get_tree().create_timer(0.16).timeout
		await RenderingServer.frame_post_draw
		shots.append(get_viewport().get_texture().get_image())
	var w := 320; var h := 180
	var sheet := Image.create(w * 7, h * 4, false, Image.FORMAT_RGB8)
	for i in shots.size():
		var im: Image = shots[i]
		im.convert(Image.FORMAT_RGB8)
		var c := im.get_region(Rect2i(im.get_width() / 3, im.get_height() / 3, im.get_width() * 2 / 3, im.get_height() * 2 / 3))
		c.resize(w, h)
		sheet.blit_rect(c, Rect2i(0, 0, w, h), Vector2i((i % 7) * w, (i / 7) * h))
	sheet.save_png(out + "/karambit.png")
	print("KARVIEW OK")
	get_tree().quit()
