extends SceneTree
var frames := 0
func _init():
	var names := []
	for f in DirAccess.open("res://assets/props").get_files():
		if f.ends_with(".glb"): names.append(f.get_basename())
	names.sort()
	if OS.get_environment("N") != "": names = names.slice(0, int(OS.get_environment("N")))
	if OS.get_environment("ONLY") != "": names = [OS.get_environment("ONLY")]
	var cols := 9
	await process_frame
	for i in names.size():
		for k in 3: await process_frame
		var n: Node3D = load("res://assets/props/%s.glb" % names[i]).instantiate()
		var vc := StandardMaterial3D.new(); vc.vertex_color_use_as_albedo = true
		for mi in n.find_children("*", "MeshInstance3D", true, false):
			if mi.mesh.surface_get_format(0) & Mesh.ARRAY_FORMAT_COLOR: mi.material_override = vc
		root.add_child(n); n.position = Vector3((i % cols) * 2.6, 0, (i / cols) * 3.0)
		var ab := AABB(); var first := true
		for mi in n.find_children("*", "MeshInstance3D", true, false):
			var a: AABB = mi.transform * mi.get_aabb(); ab = a if first else ab.merge(a); first = false
		var l := Label3D.new(); l.text = "%s\n%.1fx%.1fx%.1f" % [names[i], ab.size.x, ab.size.y, ab.size.z]; l.font_size = 40; l.pixel_size = 0.006; l.position = n.position + Vector3(0, -0.05, 1.1); l.rotation_degrees.x = -40; l.modulate = Color.YELLOW; root.add_child(l)
	var env := WorldEnvironment.new(); var e := Environment.new(); e.background_mode = Environment.BG_COLOR; e.background_color = Color(0.3,0.32,0.36); e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR; e.ambient_light_color = Color(0.8,0.8,0.8); env.environment = e; root.add_child(env)
	var sun := DirectionalLight3D.new(); sun.rotation_degrees = Vector3(-50, 30, 0); root.add_child(sun)
	var cam := Camera3D.new(); root.add_child(cam)
	var rows := int(ceil(names.size() / float(cols)))
	var c := Vector3((cols - 1) * 1.3, 0, (rows - 1) * 1.5)
	cam.projection = Camera3D.PROJECTION_ORTHOGONAL; cam.size = rows * 3.4
	cam.look_at_from_position(c + Vector3(0, 14, 14), c)
func _process(_d):
	frames += 1
	if frames == 140: root.get_viewport().get_texture().get_image().save_png("/tmp/props.png"); quit()
	return false
