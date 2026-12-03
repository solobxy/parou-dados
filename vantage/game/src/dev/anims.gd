extends Node
func _ready() -> void:
	var lib: AnimationLibrary = load("res://assets/anims/lib.res")
	var names := lib.get_animation_list()
	var out := []
	for n in names: out.append("%s(%.2f)" % [n, lib.get_animation(n).length])
	print("ANIMS ", ", ".join(out))
	var m = CharKit.instance_skeleton("m")
	var sk: Skeleton3D = m.find_child("GeneralSkeleton", true, false)
	add_child(m)
	await get_tree().process_frame
	var head := sk.find_bone("Head")
	print("HEAD m ", sk.get_bone_global_pose(head).origin, " scale ", m.scale)
	var f = CharKit.instance_skeleton("f")
	add_child(f)
	var sk2: Skeleton3D = f.find_child("GeneralSkeleton", true, false)
	await get_tree().process_frame
	print("HEAD f ", sk2.get_bone_global_pose(sk2.find_bone("Head")).origin, " scale ", f.scale)
	get_tree().quit()
