extends Node3D
## Afinação da arma na mão: captura a vista do jogador com várias armas e FOVs da arma (--vfov=60,66,72)
## e uma rotação extra opcional da pistola (--prot=x,y,z), para escolher pela imagem.
func _ready() -> void:
	var lv := Level.new(); add_child(lv); lv.build(Data.map, 1)
	var cam := Camera3D.new(); cam.fov = 103; cam.keep_aspect = Camera3D.KEEP_WIDTH
	add_child(cam); cam.current = true
	cam.position = Vector3(44.8, 1.62, 12.5); cam.look_at(Vector3(20, 1.5, 6), Vector3.UP)
	var look := {"head": "m1", "top": "vest", "legs": "cargo"}
	var arms := ViewArms.new(Data.agents[0].look)
	cam.add_child(arms)
	var cross := ColorRect.new(); cross.color = Color(0, 1, 0.8); cross.size = Vector2(6, 6)
	var ui := CanvasLayer.new(); add_child(ui); ui.add_child(cross)
	var vf := [66.0]
	var keys := ["pulse", "vanguard"]
	var poses := []
	var col := ""
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--vfov="): vf = Array(a.substr(7).split(",")).map(func(x): return float(x))
		if a.begins_with("--keys="): keys = Array(a.substr(7).split(","))
		if a.begins_with("--col="): col = a.substr(6)
		if a.begins_with("--ppos="): poses = Array(a.substr(7).split(";"))
	if not poses.is_empty():
		var i := 0
		for ps in poses:
			var c := Array(ps.split(",")).map(func(x): return float(x))
			var sp: Dictionary = arms.spec(keys[0]).duplicate(true)
			sp.pos = Vector3(c[0], c[1], c[2])
			if c.size() >= 7: sp.scale = c[6]
			if c.size() >= 6: sp.rot = Vector3(c[3], c[4], c[5])
			ViewArms.SPEC_OVERRIDE = sp
			ViewArms.vm_vfov = vf[0]
			arms.key = keys[0]; arms.shown = ""
			cross.position = get_viewport().get_visible_rect().size / 2.0 - Vector2(3, 3)
			await get_tree().create_timer(1.3).timeout
			await RenderingServer.frame_post_draw
			var img := get_viewport().get_texture().get_image()
			img.resize(img.get_width() / 2, img.get_height() / 2)
			img.save_png("/home/claude/shots/vmp_%d.png" % i)
			i += 1
		print("VM FIM")
		get_tree().quit()
		return
	for k in keys:
		for v in vf:
			ViewArms.vm_vfov = v
			if col != "": arms.skins = {k: "%s:%s" % [col, k]}
			arms.key = k
			cross.position = get_viewport().get_visible_rect().size / 2.0 - Vector2(3, 3)
			await get_tree().create_timer(1.3).timeout
			await RenderingServer.frame_post_draw
			var img := get_viewport().get_texture().get_image()
			img.resize(img.get_width() / 2, img.get_height() / 2)
			img.save_png("/home/claude/shots/vm_%s_%d.png" % [k, int(v)])
	print("VM FIM")
	get_tree().quit()
