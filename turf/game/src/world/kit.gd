class_name Kit
extends RefCounted
## Loads Quaternius kit pieces once and keeps their meshes (with the transform inside the piece) and one
## shared material per material name, so the whole city uses ~25 materials.

static var _pieces := {}      # name -> Array of [Mesh, Transform3D]
static var _mats := {}        # material resource_name -> Material

static func piece(name: String) -> Array:
	if _pieces.has(name): return _pieces[name]
	var out := []
	var path := "res://assets/city/%s.gltf" % name
	if not ResourceLoader.exists(path):
		push_warning("kit piece missing: " + name)
		_pieces[name] = out
		return out
	var root: Node3D = load(path).instantiate()
	for mi in root.find_children("*", "MeshInstance3D", true, false):
		var m: MeshInstance3D = mi
		var xf := Transform3D.IDENTITY
		var n: Node = m
		while n != root and n is Node3D:
			xf = (n as Node3D).transform * xf
			n = n.get_parent()
		var mesh: Mesh = m.mesh
		for s in mesh.get_surface_count():
			var mat := mesh.surface_get_material(s)
			if mat: mesh.surface_set_material(s, shared_material(mat))
		out.append([mesh, xf])
	root.free()
	_pieces[name] = out
	return out

static var _cpu := {}         # name -> Array of [CachedMesh, Transform3D] (safe to read on worker threads)

## Same pieces with their surface data in plain memory, for merging on worker threads. Call on the main
## thread first (City.load_city does) so worker threads only read the cache.
static func cpu_piece(name: String) -> Array:
	if _cpu.has(name): return _cpu[name]
	var out := []
	for mm in piece(name):
		out.append([CachedMesh.from_mesh(mm[0]), mm[1]])
	_cpu[name] = out
	return out

static func shared_material(mat: Material) -> Material:
	var key := mat.resource_name
	if key == "": return mat
	if not _mats.has(key):
		# the back of facade pieces is the inside of rooms: same plaster as the interiors
		if key == "MI_InteriorWall" and ResourceLoader.exists("res://assets/mat/PaintedPlaster011_Color.jpg"):
			mat = Mats.get_mat("plaster")
		_mats[key] = mat
		if mat is StandardMaterial3D:
			var sm: StandardMaterial3D = mat
			if key.begins_with("MI_FakeInterior"):
				sm.emission_enabled = true
				sm.emission_texture = sm.albedo_texture
				sm.emission = Color(0.55, 0.5, 0.42)
	return _mats[key]

static func material(key: String) -> Material:
	return _mats.get(key)
