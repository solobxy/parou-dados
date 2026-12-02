extends SceneTree
var f := 0
var avs := []
const ROTS := [Vector3(90,0,0), Vector3(-90,0,0), Vector3(0,0,90), Vector3(0,0,-90), Vector3(0,90,90), Vector3(180,0,0)]
func _init():
	var env := WorldEnvironment.new(); var e := Environment.new(); e.background_mode = Environment.BG_COLOR; e.background_color = Color(0.35,0.4,0.45); e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR; e.ambient_light_color = Color(0.8,0.8,0.8); env.environment = e; root.add_child(env)
	var sun := DirectionalLight3D.new(); sun.rotation_degrees = Vector3(-40, 30, 0); root.add_child(sun)
	var cam := Camera3D.new(); root.add_child(cam); cam.look_at_from_position(Vector3(4.5, 1.3, 6.0), Vector3(4.5, 1.1, 0))
	var lib: AnimationLibrary
	for i in ROTS.size():
		var m: Node3D = load("res://assets/chars/character.fbx").instantiate(); root.add_child(m)
		var sk: Skeleton3D = m.find_child("GeneralSkeleton", true, false)
		if lib == null: lib = load("res://src/player/avatar.gd")._fix_hips(load("res://assets/anims/lib.res"), sk)
		m.scale = Vector3.ONE * 0.5855; m.position = Vector3(i * 1.8, 0, 0)
		var ap := AnimationPlayer.new(); m.add_child(ap); ap.add_animation_library("", lib); ap.play(OS.get_environment("ANIM") if OS.get_environment("ANIM") != "" else "pistol_idle")
		var ba := BoneAttachment3D.new(); ba.bone_name = "RightHand"; sk.add_child(ba)
		var bat: Node3D = load("res://assets/props/%s.glb" % (OS.get_environment("ITEM") if OS.get_environment("ITEM") != "" else "bat")).instantiate(); ba.add_child(bat)
		bat.rotation_degrees = ROTS[i]; bat.scale = Vector3.ONE / 0.5855; bat.position = Vector3(0, 0.06, 0.02) / 0.5855
		var l := Label3D.new(); l.text = str(ROTS[i]); l.position = Vector3(i * 1.8, 2.1, 0); l.font_size = 48; l.pixel_size = 0.004; root.add_child(l)
func _process(_d):
	f += 1
	if f == 30: root.get_viewport().get_texture().get_image().save_png("/tmp/held.png"); quit()
	return false
