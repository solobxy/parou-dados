extends SceneTree
var m
var ap: AnimationPlayer
var f := 0
func _init():
	m = load("res://assets/chars/character.fbx").instantiate()
	root.add_child(m)
	ap = AnimationPlayer.new(); m.add_child(ap)
	var sk0: Skeleton3D = m.find_child("GeneralSkeleton", true, false)
	var lib: AnimationLibrary = load("res://src/player/avatar.gd")._fix_hips(load("res://assets/anims/lib.res"), sk0)
	ap.add_animation_library("", lib)
	ap.play("idle")
	var sk: Skeleton3D = m.find_child("GeneralSkeleton", true, false)
	var hi := sk.find_bone("Hips")
	var an: Animation = lib.get_animation("idle")
	for t in an.get_track_count():
		if str(an.track_get_path(t)).ends_with(":Hips") and an.track_get_type(t) == Animation.TYPE_POSITION_3D:
			print("track hips pos ", an.position_track_interpolate(t, 0.0))
	print("rest local ", sk.get_bone_rest(hi).origin, " parent ", sk.get_bone_parent(hi), " ", sk.get_bone_name(sk.get_bone_parent(hi)) if sk.get_bone_parent(hi) >= 0 else "")
	print("rest global ", sk.get_bone_global_rest(hi).origin, " motion_scale ", sk.motion_scale)
	var n: Node = sk; var acc := Transform3D.IDENTITY
	while n != m: acc = (n as Node3D).transform * acc; n = n.get_parent()
	print("skel->model ", acc)
func _process(_d):
	f += 1
	if f == 10:
		var sk: Skeleton3D = m.find_child("GeneralSkeleton", true, false)
		print("posed hips local ", sk.get_bone_pose_position(sk.find_bone("Hips")))
		for b in ["Head", "Hips", "LeftFoot"]: print(b, " global ", (sk.get_bone_global_pose(sk.find_bone(b))).origin, " rest ", sk.get_bone_global_rest(sk.find_bone(b)).origin)
		quit()
	return false
