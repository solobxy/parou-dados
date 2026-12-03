extends Node3D
func _ready():
	for n in ["sawn_off", "knuckles"]:
		var i := Props.instance(n)
		add_child(i)
		for mi in i.find_children("*", "MeshInstance3D", true, false):
			var m: Mesh = (mi as MeshInstance3D).mesh
			var lo := [1e9, -1e9, 1e9, -1e9]; var hi := [1e9, -1e9, 1e9, -1e9]
			for s in m.get_surface_count():
				var vs: PackedVector3Array = m.surface_get_arrays(s)[Mesh.ARRAY_VERTEX]
				for v0 in vs:
					var v: Vector3 = (mi as MeshInstance3D).global_transform * v0
					var b = lo if v.x < 0 else hi
					b[0] = minf(b[0], v.y); b[1] = maxf(b[1], v.y); b[2] = minf(b[2], v.z); b[3] = maxf(b[3], v.z)
			print(n, " x<0 y:", snappedf(lo[0],0.001), "..", snappedf(lo[1],0.001), " z:", snappedf(lo[3]-lo[2],0.001), " | x>0 y:", snappedf(hi[0],0.001), "..", snappedf(hi[1],0.001), " z:", snappedf(hi[3]-hi[2],0.001))
	get_tree().quit()
