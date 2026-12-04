extends Node3D
## Capturas do efeito de abate da coleção «Azulejo» (cacos e anel de azulejos no chão). Uso: --dev=azu_kill
func _ready() -> void:
	var lv := Level.new(); add_child(lv); lv.build(Data.map, 1)
	var fx := Fx.new(); add_child(fx)
	var cam := Camera3D.new(); cam.fov = 75; add_child(cam); cam.current = true
	var feet := Vector3(38.0, 0.0, 11.0)
	var gy := 0.0
	var hit := get_world_3d().direct_space_state.intersect_ray(PhysicsRayQueryParameters3D.create(feet + Vector3(0, 5, 0), feet + Vector3(0, -5, 0)))
	if hit: gy = hit.position.y
	feet.y = gy
	cam.position = feet + Vector3(-3.2, 1.9, 2.4); cam.look_at(feet + Vector3(0, 0.7, 0))
	await get_tree().create_timer(0.5).timeout
	var c: Dictionary = Data.collections["azulejo"]; var f: Dictionary = c.finish
	Engine.time_scale = 0.15
	fx.kill_burst(feet, "kfx_ceramic", Color(f.glow), Color(f.glow2), true)
	var shots := []
	for w in [0.12, 0.25, 0.45, 0.9]:
		await get_tree().create_timer(w * 0.15).timeout
		await RenderingServer.frame_post_draw
		shots.append(get_viewport().get_texture().get_image())
	var w0: int = (shots[0] as Image).get_width() / 2; var h0: int = (shots[0] as Image).get_height() / 2
	var out := Image.create(w0 * 2, h0 * 2, false, Image.FORMAT_RGBA8)
	for i in shots.size():
		var im: Image = shots[i]; im.convert(Image.FORMAT_RGBA8); im.resize(w0, h0)
		out.blit_rect(im, Rect2i(0, 0, w0, h0), Vector2i((i % 2) * w0, (i / 2) * h0))
	out.save_png("/home/claude/shots/azu_kill.png")
	print("KILL FIM")
	get_tree().quit()
