extends Node
func _ready() -> void:
	var lib: AnimationLibrary = load("res://assets/anims/lib.res")
	var a := lib.get_animation("pistol_aim")
	var out := []
	for i in a.get_track_count(): out.append(str(a.track_get_path(i)))
	print("TRACKS ", out)
	var av := Avatar.new(Data.agent_by_key["kairo"].look, Color(0,0,0,0), true, true)
	add_child(av)
	print("ROOT ", av.anim.root_node, " model ", av.model.name, " skel path ", av.model.get_path_to(av.skel))
	var sk := av.skel
	var b := []
	for i in sk.get_bone_count(): b.append(sk.get_bone_name(i))
	print("BONES ", b)
	get_tree().quit()
