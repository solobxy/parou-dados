extends Node3D
## Vista de lado (lado direito, ortográfica) de cada arma sozinha, para marcar o punho à mão numa grelha.
## Escreve PNG + JSON (centro e unidades por pixel) para o tools/gunside_grid.py desenhar a grelha.
func _ready():
	var out := "/tmp/gunside"
	var keys := []
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--out="): out = a.substr(6)
		if a.begins_with("--keys="): keys = a.substr(7).split(",")
	if keys.is_empty():
		for w in Data.weapons: if str(w.cls) != "melee": keys.append(w.key)
	DirAccess.make_dir_recursive_absolute(out)
	var env := WorldEnvironment.new(); env.environment = Environment.new()
	env.environment.background_mode = Environment.BG_COLOR; env.environment.background_color = Color(0.92, 0.93, 0.95)
	env.environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR; env.environment.ambient_light_color = Color(1, 1, 1); env.environment.ambient_light_energy = 0.9
	add_child(env)
	var sun := DirectionalLight3D.new(); sun.rotation_degrees = Vector3(-30, 60, 0); add_child(sun)
	var cam := Camera3D.new(); cam.projection = Camera3D.PROJECTION_ORTHOGONAL; cam.keep_aspect = Camera3D.KEEP_HEIGHT
	add_child(cam); cam.current = true
	var va := ViewArms.new({})
	var meta := {}
	for k in keys:
		var n := WeaponModels.make(k, "")
		add_child(n)
		var aabb := AABB(); var first := true
		for mi in n.find_children("*", "MeshInstance3D", true, false):
			var m := mi as MeshInstance3D
			if m.mesh == null: continue
			var bb := (n.global_transform.affine_inverse() * m.global_transform) * m.mesh.get_aabb()
			aabb = bb if first else aabb.merge(bb); first = false
		var c := aabb.get_center()
		var vs := get_viewport().get_visible_rect().size
		cam.size = maxf(aabb.size.y * 1.15, aabb.size.z * 1.1 * vs.y / vs.x)
		cam.position = Vector3(1.0, c.y, c.z)
		cam.look_at(Vector3(0, c.y, c.z), Vector3.UP)
		await get_tree().process_frame; await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png("%s/%s.png" % [out, k])
		var s := va.spec(k)
		meta[k] = {"cy": c.y, "cz": c.z, "upp": cam.size / vs.y, "W": vs.x, "H": vs.y,
			"r": [s.r[0].x, s.r[0].y, s.r[0].z], "l": ([s.l[0].x, s.l[0].y, s.l[0].z] if s.has("l") else null)}
		n.queue_free()
	var f := FileAccess.open(out + "/meta.json", FileAccess.WRITE); f.store_string(JSON.stringify(meta)); f.close()
	print("GUNSIDE OK")
	get_tree().quit()
