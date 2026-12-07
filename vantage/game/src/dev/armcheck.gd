extends Node3D
## Diagnostic arm poses for Meshy agents. --dev=armcheck [--agents=kovac] [--out=dir]
## Writes <out>/<key>_{idle,run,crouch,gun,armsF,armsB}.png
var out := "/workspace/turf-agents/arm_diag/frames"
var only: Array = []
func _ready() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--out="): out = a.substr(6)
		elif a.begins_with("--agents="): only = Array(a.substr(9).split(","))
	DirAccess.make_dir_recursive_absolute(out)
	var env := WorldEnvironment.new(); var e := Environment.new()
	e.background_mode = Environment.BG_COLOR; e.background_color = Color(0.30, 0.32, 0.36)
	e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR; e.ambient_light_color = Color(0.62, 0.64, 0.7); e.ambient_light_energy = 0.8
	env.environment = e; add_child(env)
	var sun := DirectionalLight3D.new(); sun.rotation_degrees = Vector3(-40, 25, 0); sun.light_energy = 1.3; add_child(sun)
	var rim := DirectionalLight3D.new(); rim.rotation_degrees = Vector3(-15, 200, 0); rim.light_energy = 0.7; add_child(rim)
	var cam := Camera3D.new(); cam.fov = 34; add_child(cam); cam.current = true
	var gun := "pulse"
	var found := false
	for w in Data.weapons:
		if w != null and str(w.key) == "pulse": found = true
	if not found: gun = str(Data.weapons[1].key)
	var ags: Array = []
	for a in Data.agents:
		if only.is_empty() or only.has(a.key): ags.append(a)
	for ag in ags:
		print("ARMCHECK ", ag.key)
		var rp := RemotePlayer.new(); add_child(rp)
		rp.setup(1, 0, true, ag.look, str(ag.name), {})
		await get_tree().create_timer(0.4).timeout
		# idle, no gun
		rp.set_weapon("")
		cam.fov = 34; cam.global_position = Vector3(0.25, 1.15, -2.4); cam.look_at(Vector3(0, 0.95, 0))
		for i in 12:
			rp.apply(Vector3.ZERO, 0.0, 0.0, 0.0, 3, -1, 0.016); await get_tree().process_frame
		await _shot(out + "/%s_idle.png" % ag.key)
		# run (jog)
		cam.global_position = Vector3(0.25, 1.15, -2.4); cam.look_at(Vector3(0, 0.95, 0))
		var p := Vector3.ZERO
		for i in 24:
			p += Vector3(0, 0, -0.11)
			rp.apply(p, 0.0, 0.0, 0.0, 3, -1, 0.016); await get_tree().process_frame
		await _shot(out + "/%s_run.png" % ag.key)
		# crouch at last pos
		for i in 16:
			rp.apply(p, 0.0, 0.0, 1.0, 3, -1, 0.016); await get_tree().process_frame
		await _shot(out + "/%s_crouch.png" % ag.key)
		# reset to origin, gun hold (idle + weapon)
		rp.set_weapon(gun)
		for i in 16:
			rp.apply(Vector3.ZERO, 0.0, 0.0, 0.0, 3, -1, 0.016); await get_tree().process_frame
		cam.global_position = Vector3(0.25, 1.15, -2.4); cam.look_at(Vector3(0, 0.95, 0))
		await _shot(out + "/%s_gun.png" % ag.key)
		# arm close-up front (gun hold)
		cam.fov = 28; cam.global_position = Vector3(0.15, 1.38, -1.15); cam.look_at(Vector3(0.0, 1.32, 0.05))
		for i in 4: await get_tree().process_frame
		await _shot(out + "/%s_gunArmsF.png" % ag.key)
		# arm close-up back
		cam.global_position = Vector3(-0.1, 1.38, 1.2); cam.look_at(Vector3(0.0, 1.32, 0.05))
		for i in 4: await get_tree().process_frame
		await _shot(out + "/%s_gunArmsB.png" % ag.key)
		# idle arm close-ups (no gun) — shows the glove join without the gun pose
		rp.set_weapon("")
		for i in 12:
			rp.apply(Vector3.ZERO, 0.0, 0.0, 0.0, 3, -1, 0.016); await get_tree().process_frame
		cam.fov = 28; cam.global_position = Vector3(0.0, 1.38, -1.15); cam.look_at(Vector3(0.0, 1.32, 0.0))
		await _shot(out + "/%s_idleArmsF.png" % ag.key)
		cam.global_position = Vector3(0.0, 1.38, 1.2); cam.look_at(Vector3(0.0, 1.32, 0.0))
		await _shot(out + "/%s_idleArmsB.png" % ag.key)
		rp.queue_free(); await get_tree().process_frame
	print("ARMCHECK FIM ", ags.size())
	get_tree().quit()

func _shot(path: String) -> void:
	await RenderingServer.frame_post_draw
	var im := get_viewport().get_texture().get_image()
	im.convert(Image.FORMAT_RGBA8)
	im.save_png(path)
	print("WROTE ", path)
