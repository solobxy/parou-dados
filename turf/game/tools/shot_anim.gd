extends SceneTree
var frames := 0
var chars := []
func _init():
	var lib = load("res://assets/anims/lib.res")
	var env := WorldEnvironment.new(); var e := Environment.new(); e.background_mode = Environment.BG_COLOR; e.background_color = Color(0.25,0.28,0.32); e.ambient_light_color = Color(0.6,0.6,0.65); e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR; env.environment = e; root.add_child(env)
	var sun := DirectionalLight3D.new(); sun.rotation_degrees = Vector3(-50, 30, 0); sun.shadow_enabled = true; root.add_child(sun)
	var cam := Camera3D.new(); cam.position = Vector3(0, 1.4, 5.5); cam.look_at_from_position(cam.position, Vector3(0, 0.9, 0)); root.add_child(cam)
	var anims = ["idle","walk","sprint","pistol_aim","plant","drive"]
	var skins = ["humanMaleA","humanFemaleA","criminalMaleA","skaterFemaleA","survivorMaleB","skaterMaleA"]
	for i in anims.size():
		var c = load("res://assets/chars/character.fbx").instantiate()
		root.add_child(c)
		c.position = Vector3((i - 2.5) * 1.3, 0, 0)
		var mi: MeshInstance3D = c.find_child("characterMedium", true, false)
		var m := StandardMaterial3D.new(); m.albedo_texture = load("res://assets/chars/%s.png" % skins[i]); mi.material_override = m
		var ap := AnimationPlayer.new(); c.add_child(ap); ap.add_animation_library("", lib)
		ap.play(anims[i]); ap.seek(0.4, true)
		chars.append(c)
	print("AABB ", (chars[0].find_child("characterMedium", true, false) as MeshInstance3D).get_aabb())
func _process(_d):
	frames += 1
	if frames == 30:
		root.get_viewport().get_texture().get_image().save_png("/tmp/anim_test.png"); print("SHOT"); quit()
	return false
