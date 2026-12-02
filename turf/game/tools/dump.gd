extends SceneTree
func _init():
	for p in ["res://assets/chars/character.fbx","res://assets/anims/ual1.glb","res://assets/anims/ual2.glb"]:
		var s = load(p)
		if s == null: print("FAIL ", p); continue
		var n = s.instantiate()
		_walk(n, "")
	quit()
func _walk(n, ind):
	var extra = ""
	if n is Skeleton3D:
		var b = []
		for i in n.get_bone_count(): b.append(n.get_bone_name(i))
		extra = str(b)
	if n is AnimationPlayer: extra = str(n.get_animation_list().size())
	print(ind, n.name, " <", n.get_class(), "> ", extra)
	for c in n.get_children(): _walk(c, ind + "  ")
