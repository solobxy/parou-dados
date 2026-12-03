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

## Facade materials painted per building (see City._assign_paint and assets/city_facade.gdshader).
const PAINTABLE := ["MI_RedBrick", "MI_RedBrick_Pale", "MI_Trim_MetalConcrete"]
const NATURAL := Color(1, 1, 1, 0)
static var _tinted := {}

## A piece whose paintable surfaces carry the building paint in their vertex colours. The other arrays are
## shared with the plain copy (packed arrays are copy-on-write), only the colour arrays are new.
static func cpu_piece_tinted(name: String, paint: Color) -> Array:
	var key := name + "#" + paint.to_html()
	if _tinted.has(key): return _tinted[key]
	var out := []
	for mm in cpu_piece(name):
		var src: CachedMesh = mm[0]
		var c := CachedMesh.new()
		c._aabb = src._aabb
		for s in src._arrays.size():
			var arr: Array = src._arrays[s]
			var m: Material = src._mats[s]
			if m and m.resource_name in PAINTABLE:
				arr = arr.duplicate(false)
				var n: int = (arr[Mesh.ARRAY_VERTEX] as PackedVector3Array).size()
				var col := PackedColorArray()
				col.resize(n)
				col.fill(paint)
				arr[Mesh.ARRAY_COLOR] = col
			c._arrays.append(arr)
			c._formats.append(src._formats[s] | Mesh.ARRAY_FORMAT_COLOR)
			c._prims.append(src._prims[s])
			c._mats.append(m)
		out.append([c, mm[1]])
	_tinted[key] = out
	return out

static func shared_material(mat: Material) -> Material:
	var key := mat.resource_name
	if key == "": return mat
	if not _mats.has(key):
		# the back of facade pieces is the inside of rooms: same plaster as the interiors
		if key == "MI_InteriorWall" and ResourceLoader.exists("res://assets/mat/PaintedPlaster011_Color.jpg"):
			mat = Mats.get_mat("plaster")
		if key in PAINTABLE and mat is StandardMaterial3D:
			var src: StandardMaterial3D = mat
			var sm2 := ShaderMaterial.new()
			sm2.shader = load("res://assets/city_facade.gdshader")
			sm2.resource_name = key
			sm2.set_shader_parameter("albedo_tex", src.albedo_texture)
			sm2.set_shader_parameter("normal_tex", src.normal_texture)
			sm2.set_shader_parameter("orm_tex", src.roughness_texture if src.roughness_texture else src.ao_texture)
			mat = sm2
		# rooms with depth behind the windows instead of a flat card (see assets/city_rooms.gdshader)
		if key.begins_with("MI_FakeInterior"):
			var rm := ShaderMaterial.new()
			rm.shader = load("res://assets/city_rooms.gdshader")
			rm.resource_name = key
			mat = rm
		elif key == "MI_Glass" and mat is StandardMaterial3D:
			var g: StandardMaterial3D = (mat as StandardMaterial3D).duplicate()
			g.albedo_color = Color(0.04, 0.05, 0.06, 0.3)
			g.roughness = 0.05
			g.metallic_specular = 0.9
			mat = g
		_mats[key] = mat
	return _mats[key]

## Night level (0 day .. 1 night) for the rooms behind the city windows.
static func set_night(n: float) -> void:
	for k in ["MI_FakeInterior", "MI_FakeInterior_1", "MI_FakeInterior_2", "MI_FakeInterior_3"]:
		var m := _mats.get(k) as ShaderMaterial
		if m: m.set_shader_parameter("night", n)

static func material(key: String) -> Material:
	return _mats.get(key)
