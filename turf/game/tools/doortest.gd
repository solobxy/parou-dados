extends SceneTree
var frames := 0
func _init():
	var items = [["DoorFrame_Wooden","Door_1"],["DoorFrame_Trim","Door_2"],["DoorFrame_Metal_Single","Door_3"],["Metal_FirstFloor_Window",""],["Trim_FirstFloor_Window_001",""],["Brick_Corner_Plain",""]]
	for i in items.size():
		var f: Node3D = load("res://assets/city/%s.gltf" % items[i][0]).instantiate(); root.add_child(f); f.position = Vector3(i * 3.0, 0, 0)
		if items[i][1] != "":
			var d: Node3D = load("res://assets/city/%s.gltf" % items[i][1]).instantiate(); root.add_child(d); d.position = Vector3(i * 3.0, 0, 0.6)
	var env := WorldEnvironment.new(); var e := Environment.new(); e.background_mode = Environment.BG_COLOR; e.background_color = Color(0.2,0.22,0.25); e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR; e.ambient_light_color = Color(0.8,0.8,0.8); env.environment = e; root.add_child(env)
	var cam := Camera3D.new(); root.add_child(cam); cam.look_at_from_position(Vector3(7.5, 1.6, 9), Vector3(7.5, 1.2, 0))
	var g := MeshInstance3D.new(); var pm := PlaneMesh.new(); pm.size = Vector2(40, 40); g.mesh = pm; root.add_child(g)
	for x in range(-2, 20): 
		var l := Label3D.new(); l.text = str(x); l.position = Vector3(x, 0.02, 0.9); l.rotation_degrees.x = -90; l.font_size = 40; l.modulate = Color.RED; root.add_child(l)
func _process(_d):
	frames += 1
	if frames == 20: root.get_viewport().get_texture().get_image().save_png("/tmp/doors.png"); quit()
	return false
