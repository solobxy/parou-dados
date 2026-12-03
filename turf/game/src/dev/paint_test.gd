extends Node3D
func _ready() -> void:
	var cam := Camera3D.new(); add_child(cam); cam.current = true
	cam.look_at_from_position(Vector3(0, 3, 9), Vector3(0, 2, 0))
	var sun := DirectionalLight3D.new(); sun.rotation_degrees = Vector3(-40, 30, 0); add_child(sun)
	var e := WorldEnvironment.new(); var env := Environment.new(); env.background_mode = Environment.BG_COLOR; env.background_color = Color(0.4, 0.5, 0.6); env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR; env.ambient_light_color = Color(0.6, 0.6, 0.6); e.environment = env; add_child(e)
	var x := -4.0
	for c in [Kit.NATURAL, Color(0.2, 0.5, 0.9, 0.92), Color(0.9, 0.8, 0.3, 0.92)]:
		var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
		var mat: Material = null
		for mm in Kit.cpu_piece_tinted("Brick_Plain_3", c):
			var mesh: Mesh = mm[0]
			for s in mesh.get_surface_count():
				if mesh.surface_get_material(s).resource_name == "MI_RedBrick":
					st.append_from(mesh, s, Transform3D(Basis(), Vector3(x, 0, 0)) * mm[1])
					mat = mesh.surface_get_material(s)
		var mi := MeshInstance3D.new(); mi.mesh = st.commit(); mi.material_override = mat; add_child(mi)
		print("mat ", mat.get_class(), " cols ", mi.mesh.surface_get_arrays(0)[Mesh.ARRAY_COLOR][0])
		x += 3.0
	await get_tree().process_frame
	await get_tree().process_frame
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png("/tmp/paint_test.png")
	get_tree().quit()
