extends SceneTree
# Contact sheet of kit pieces: TURF_FILTER (regex), TURF_OUT
var frames := 0
func _init():
	var rx := RegEx.new(); rx.compile(OS.get_environment("TURF_FILTER"))
	var names := []
	for f in DirAccess.open("res://assets/city").get_files():
		if f.ends_with(".gltf") and rx.search(f): names.append(f.get_basename())
	names.sort()
	var cols := int(ceil(sqrt(names.size() * 1.6)))
	var sp := float(OS.get_environment("TURF_SP")) if OS.get_environment("TURF_SP") != "" else 6.0
	for i in names.size():
		var n: Node3D = load("res://assets/city/%s.gltf" % names[i]).instantiate()
		root.add_child(n); n.position = Vector3((i % cols) * sp, 0, (i / cols) * sp * 1.1)
		var l := Label3D.new(); l.text = names[i].replace("_", " "); l.font_size = 64; l.pixel_size = 0.004 * sp / 6.0; l.position = n.position + Vector3(0, -0.3, sp * 0.35); l.rotation_degrees.x = -50; l.modulate = Color.YELLOW; l.outline_size = 8; root.add_child(l)
	var env := WorldEnvironment.new(); var e := Environment.new(); e.background_mode = Environment.BG_COLOR; e.background_color = Color(0.2,0.22,0.25); e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR; e.ambient_light_color = Color(0.7,0.7,0.75); env.environment = e; root.add_child(env)
	var sun := DirectionalLight3D.new(); sun.rotation_degrees = Vector3(-55, 35, 0); root.add_child(sun)
	var cam := Camera3D.new(); var rows := int(ceil(names.size() / float(cols)))
	var c := Vector3((cols - 1) * sp / 2.0, 0, (rows - 1) * sp * 1.1 / 2.0)
	cam.projection = Camera3D.PROJECTION_ORTHOGONAL; cam.size = max(cols * sp * 0.62, rows * sp * 1.1 * 1.05)
	root.add_child(cam); cam.look_at_from_position(c + Vector3(0, 60, 48), c)
func _process(_d):
	frames += 1
	if frames == 20: root.get_viewport().get_texture().get_image().save_png(OS.get_environment("TURF_OUT")); quit()
	return false
