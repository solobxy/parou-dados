extends Node
## Dev only: renders outfit thumbnails to res://assets/ui/outfit_<skin>.png and a test of the menu figure.
func _ready() -> void:
	DisplayServer.window_set_size(Vector2i(400, 480))
	var cp := CharPreview.new("humanMaleA", "", Vector2(400, 480))
	add_child(cp)
	cp.set_process(false)
	cp.vp.size = Vector2i(400, 480)
	cp.vp.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	var cam: Camera3D = cp.vp.get_camera_3d()
	for skin in Game.outfits.keys():
		cp.set_look(skin, "")
		cp.pivot.rotation.y = 0.4
		cam.fov = 27.0
		cam.transform = Transform3D(Basis.looking_at(Vector3(0, 1.18, 0) - Vector3(0, 1.3, 4.3), Vector3.UP), Vector3(0, 1.3, 4.3))
		for i in 8: await get_tree().process_frame
		await RenderingServer.frame_post_draw
		var img := cp.vp.get_texture().get_image()
		img.save_png("res://assets/ui/outfit_%s.png" % skin)
		print("THUMB ", skin)
	# the figure holding a bat (menu check)
	cam.fov = 30.0
	cam.transform = Transform3D(Basis.looking_at(Vector3(0, 0.93, 0) - Vector3(0, 1.0, 4.1), Vector3.UP), Vector3(0, 1.0, 4.1))
	cp.set_look("humanMaleA", "bat")
	for i in 8: await get_tree().process_frame
	await RenderingServer.frame_post_draw
	cp.vp.get_texture().get_image().save_png("/tmp/cp_bat.png")
	print("THUMB done")
	get_tree().quit()
