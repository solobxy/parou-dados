extends Node3D
## Dev only: builds characters from CharKit looks and renders them from 3 angles to /tmp/chars/*.png (gshot.sh).

var cam: Camera3D

func _ready() -> void:
	var env := WorldEnvironment.new()
	var e := Environment.new()
	e.background_mode = Environment.BG_COLOR
	e.background_color = Color(0.36, 0.4, 0.46)
	e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	e.ambient_light_color = Color(0.6, 0.62, 0.66)
	e.ambient_light_energy = 0.8
	e.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	env.environment = e
	add_child(env)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-45, 35, 0)
	sun.light_energy = 1.3
	sun.shadow_enabled = true
	add_child(sun)
	var floor := MeshInstance3D.new()
	var pm := PlaneMesh.new(); pm.size = Vector2(20, 20)
	floor.mesh = pm
	var fm := StandardMaterial3D.new(); fm.albedo_color = Color(0.28, 0.28, 0.3)
	floor.material_override = fm
	add_child(floor)
	cam = Camera3D.new()
	cam.fov = 30
	add_child(cam)
	cam.current = true
	DirAccess.make_dir_recursive_absolute("/tmp/chars")
	var looks := [
		{"b": "m", "sk": 2, "hr": "buzz", "hc": "black", "bd": 1, "w": {"top": ["hoodie", "black"], "legs": ["cargo", "olive"], "feet": ["boots", "brown"], "neck": ["chain", "gold"]}},
		{"b": "f", "sk": 5, "hr": "long", "hc": "dye_pink", "bd": 0, "w": {"top": ["bomber", "camo"], "legs": ["jeans", "denim"], "feet": ["hightops", "white"], "face": ["shades", "black"]}},
		{"b": "m", "sk": 6, "hr": "parted", "hc": "black", "bd": 0, "w": {"top": ["puffer", "holo"], "legs": ["joggers", "charcoal"], "feet": ["sneakers", "white"], "head": ["cap", "red"]}},
		{"b": "f", "sk": 1, "hr": "buns", "hc": "blonde", "bd": 0, "w": {"top": ["tee", "stripes"], "legs": ["shorts", "beige"], "feet": ["sneakers", "pink"]}},
		{"b": "m", "sk": 4, "hr": "buzz", "hc": "brown", "bd": 0, "w": {"top": ["hoodie_up", "tiger"], "legs": ["jeans", "black"], "feet": ["hightops", "red"], "head": ["balaclava", "black"], "hands": ["gloves", "black"]}},
	]
	var anim_name := OS.get_environment("CT_ANIM") if OS.get_environment("CT_ANIM") != "" else "idle"
	var x := -2.4
	var avs := []
	for l in looks:
		var t0 := Time.get_ticks_usec()
		var mesh := CharKit.build(l)
		var dt := (Time.get_ticks_usec() - t0) / 1000.0
		var root := CharKit.instance_skeleton(l.b)
		add_child(root)
		root.position = Vector3(x, 0, 0)
		x += 1.2
		var skel: Skeleton3D = root.find_child("GeneralSkeleton", true, false)
		var mi := MeshInstance3D.new()
		mi.mesh = mesh
		mi.skin = CharKit.skin_of(l.b)
		skel.add_child(mi)
		mi.skeleton = mi.get_path_to(skel)
		var ap := AnimationPlayer.new()
		root.add_child(ap)
		ap.root_node = ap.get_path_to(root)
		ap.add_animation_library("", load("res://assets/anims/lib.res"))
		ap.play(anim_name)
		ap.seek(0.4, true)
		ap.pause()
		print("look built in %.1f ms, tris %d" % [dt, CharKit.tri_count(mesh)])
		avs.append(root)
	await get_tree().process_frame
	await get_tree().process_frame
	var views := {"front": Vector3(0, 1.0, 9.5), "side": Vector3(9.5, 1.0, 0.5), "back": Vector3(0, 1.0, -9.5), "close": Vector3(-1.2, 1.55, 2.6)}
	for vn in views:
		var p: Vector3 = views[vn]
		var target := Vector3(0, 0.95, 0) if vn != "close" else Vector3(-1.2, 1.45, 0)
		if vn == "close": cam.fov = 26
		cam.look_at_from_position(p, target)
		await get_tree().process_frame
		await get_tree().process_frame
		await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png("/tmp/chars/%s_%s.png" % [anim_name, vn])
	get_tree().quit()
