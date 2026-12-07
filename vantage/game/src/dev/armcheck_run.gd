extends Node3D
## In-place run/crouch shots. --dev=armcheck_run [--out=dir]
var out := "/workspace/turf-agents/arm_diag/frames"
func _ready() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--out="): out = a.substr(6)
	var env := WorldEnvironment.new(); var e := Environment.new()
	e.background_mode = Environment.BG_COLOR; e.background_color = Color(0.30, 0.32, 0.36)
	e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR; e.ambient_light_color = Color(0.62, 0.64, 0.7); e.ambient_light_energy = 0.8
	env.environment = e; add_child(env)
	var sun := DirectionalLight3D.new(); sun.rotation_degrees = Vector3(-40, 25, 0); sun.light_energy = 1.3; add_child(sun)
	var rim := DirectionalLight3D.new(); rim.rotation_degrees = Vector3(-15, 200, 0); rim.light_energy = 0.7; add_child(rim)
	var cam := Camera3D.new(); cam.fov = 34; add_child(cam); cam.current = true
	cam.global_position = Vector3(0.25, 1.15, -2.4); cam.look_at(Vector3(0, 0.95, 0))
	for ag in Data.agents:
		var rp := RemotePlayer.new(); add_child(rp)
		rp.setup(1, 0, true, ag.look, str(ag.name), {})
		rp.set_weapon("")
		await get_tree().create_timer(0.3).timeout
		if rp.av: rp.av.play("jog", 1.0)
		for i in 16: await get_tree().process_frame
		await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png(out + "/%s_run.png" % ag.key)
		print("RUN ", ag.key)
		if rp.av: rp.av.play("crouch", 1.0)
		for i in 16: await get_tree().process_frame
		await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png(out + "/%s_crouch.png" % ag.key)
		print("CROUCH ", ag.key)
		rp.queue_free(); await get_tree().process_frame
	print("ARMCHECK_RUN FIM")
	get_tree().quit()
