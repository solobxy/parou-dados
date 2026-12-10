extends Node
## Grava os ícones das gun buddies (render dos próprios modelos, 256×256, fundo transparente) em
## assets/cosmetics/buddies/<id>.png, para a loja e a coleção não esperarem por um render 3D.
## Uso: xvfb-run -a godot --path . --rendering-method mobile -- --dev=buddyicons [--only=id,id]   (depois: godot --headless --path . --import)

func _ready() -> void:
	await get_tree().process_frame
	var dir := ProjectSettings.globalize_path("res://assets/cosmetics/buddies")
	DirAccess.make_dir_recursive_absolute(dir)
	var n := 0
	var only := []
	for a in OS.get_cmdline_user_args(): if a.begins_with("--only="): only = a.substr(7).split(",")
	for b in Cosmetics.buddies():
		var id := str(b.id)
		if not only.is_empty() and not only.has(id): continue
		var vp := SubViewport.new()
		vp.size = Vector2i(256, 256)
		vp.transparent_bg = true
		vp.own_world_3d = true
		vp.msaa_3d = Viewport.MSAA_4X
		vp.render_target_update_mode = SubViewport.UPDATE_ALWAYS
		add_child(vp)
		var root := Node3D.new()
		vp.add_child(root)
		root.add_child(GunBuddy.showcase(id))
		var cam := Camera3D.new()
		cam.fov = 22
		cam.position = Vector3(0.07, -0.022, 0.215)
		vp.add_child(cam)
		cam.look_at(Vector3(0, -0.04, 0))
		GunBuddy.lights(vp)
		for i in 4: await RenderingServer.frame_post_draw
		var img := vp.get_texture().get_image()
		img.save_png("%s/%s.png" % [dir, id])
		print("BUDDYICON ", id, " ", img.get_used_rect())
		vp.queue_free()
		n += 1
	print("BUDDYICONS OK %d" % n)
	get_tree().quit(0)
