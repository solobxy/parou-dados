extends SceneTree
func _init():
	var out = {}
	var d = DirAccess.open("res://assets/city")
	for f in d.get_files():
		if not f.ends_with(".gltf"): continue
		var n = load("res://assets/city/" + f).instantiate()
		var ab := AABB(); var first := true; var mats := []
		for m in n.find_children("*", "MeshInstance3D", true, false):
			var a = (m as MeshInstance3D).global_transform * (m as MeshInstance3D).get_aabb() if m.is_inside_tree() else _xf(m) * m.get_aabb()
			ab = a if first else ab.merge(a); first = false
			for i in m.mesh.get_surface_count(): mats.append(str(m.mesh.surface_get_material(i).resource_name if m.mesh.surface_get_material(i) else "?"))
		out[f.get_basename()] = {"p":[snapped(ab.position.x,0.01),snapped(ab.position.y,0.01),snapped(ab.position.z,0.01)],"s":[snapped(ab.size.x,0.01),snapped(ab.size.y,0.01),snapped(ab.size.z,0.01)],"m":mats}
		n.free()
	var fa = FileAccess.open("res://tools/city_pieces.json", FileAccess.WRITE); fa.store_string(JSON.stringify(out, "", true)); fa.close()
	quit()
func _xf(n: Node3D) -> Transform3D:
	var t := n.transform; var p = n.get_parent()
	while p is Node3D: t = p.transform * t; p = p.get_parent()
	return t
