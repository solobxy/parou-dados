extends Node3D
## Dev only: renders the first-person arms with each item to /tmp/vm/*.png (run with gshot.sh).

var cam: Camera3D
var va: ViewArms

func _ready() -> void:
	var env := WorldEnvironment.new()
	var e := Environment.new()
	e.background_mode = Environment.BG_COLOR
	e.background_color = Color(0.42, 0.5, 0.58)
	e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	e.ambient_light_color = Color(0.55, 0.58, 0.62)
	e.ambient_light_energy = 0.9
	e.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	env.environment = e
	add_child(env)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-50, 30, 0)
	sun.light_energy = 1.2
	add_child(sun)
	var floor := MeshInstance3D.new()
	var pm := PlaneMesh.new(); pm.size = Vector2(20, 20)
	floor.mesh = pm
	var fm := StandardMaterial3D.new(); fm.albedo_color = Color(0.3, 0.3, 0.32)
	floor.material_override = fm
	add_child(floor)
	var wall := MeshInstance3D.new()
	var bm := BoxMesh.new(); bm.size = Vector3(20, 4, 0.2)
	wall.mesh = bm; wall.position = Vector3(0, 2, -4)
	var wm := StandardMaterial3D.new(); wm.albedo_color = Color(0.62, 0.55, 0.48)
	wall.material_override = wm
	add_child(wall)
	cam = Camera3D.new()
	cam.position = Vector3(0, 1.62, 0)
	cam.fov = 75
	cam.near = 0.05
	add_child(cam)
	cam.current = true
	va = ViewArms.new(OS.get_environment("VM_SKIN") if OS.get_environment("VM_SKIN") != "" else "humanMaleA")
	cam.add_child(va)
	DirAccess.make_dir_recursive_absolute("/tmp/vm")
	var keys := OS.get_environment("VM_KEYS").split(",", false)
	if keys.is_empty(): keys = PackedStringArray(["", "bat", "knife", "crowbar", "machete", "pistol", "smg", "phone", "watering_can"])
	var side := Camera3D.new()
	add_child(side)
	side.position = Vector3(0.42, 1.56, -0.02)
	side.look_at_from_position(side.position, Vector3(0.02, 1.5, -0.14))
	side.fov = 38
	side.near = 0.02
	for k0 in keys:
		var k := "" if k0 == "fists" else k0
		va.key = k
		await _wait(0.6)
		await _shot(k if k != "" else "fists")
		if OS.get_environment("VM_SIDE") != "":
			var focus := va.pivot.global_position if k != "" else va.global_transform * Vector3(0.19, -0.27, -0.33)
			side.look_at_from_position(focus + Vector3(0.32, 0.05, 0.12), focus)
			side.current = true
			await _wait(0.1)
			await _shot((k if k != "" else "fists") + "_side")
			cam.current = true
		if OS.get_environment("VM_ANIM") != "":
			va.set_process(false)
			for u in [0.12, 0.3, 0.5]:
				va._swing = u
				if k == "pistol" or k == "smg": va._kick = 1.0 - u
				va._place_item()
				va.av.skel.advance(0.0)
				await _wait(0.15)
				await _shot("%s_atk%d" % [k if k != "" else "fists", int(u * 100)])
			va._swing = -1.0
			va._kick = 0.0
			va.set_process(true)
	get_tree().quit()

func _wait(s: float) -> void:
	var t0 := Time.get_ticks_msec()
	while Time.get_ticks_msec() - t0 < s * 1000.0: await get_tree().process_frame

func _shot(n: String) -> void:
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png("/tmp/vm/%s.png" % n)
	print("VM shot ", n)
