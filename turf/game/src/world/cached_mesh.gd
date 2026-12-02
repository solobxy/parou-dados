class_name CachedMesh
extends Mesh
## A Mesh whose surface arrays live in plain memory. SurfaceTool.append_from() reads surfaces through the
## Mesh API; with a normal ArrayMesh every read goes to the RenderingServer, which from a worker thread
## waits for the render thread (seconds per city chunk). Reading from this copy is instant on any thread.

var _arrays: Array = []       # per surface: Array (Mesh.ARRAY_MAX)
var _formats: Array = []
var _prims: Array = []
var _mats: Array = []
var _aabb := AABB()

static func from_mesh(m: Mesh) -> CachedMesh:
	var c := CachedMesh.new()
	for s in m.get_surface_count():
		var arr := m.surface_get_arrays(s)
		var fmt := 0
		for i in [Mesh.ARRAY_VERTEX, Mesh.ARRAY_NORMAL, Mesh.ARRAY_TANGENT, Mesh.ARRAY_COLOR, Mesh.ARRAY_TEX_UV,
				Mesh.ARRAY_TEX_UV2, Mesh.ARRAY_BONES, Mesh.ARRAY_WEIGHTS, Mesh.ARRAY_INDEX]:
			if arr[i] != null and arr[i].size() > 0: fmt |= 1 << i     # ARRAY_FORMAT_* bit = 1 << array index
		c._arrays.append(arr)
		c._formats.append(fmt)
		c._prims.append((m as ArrayMesh).surface_get_primitive_type(s) if m is ArrayMesh else Mesh.PRIMITIVE_TRIANGLES)
		c._mats.append(m.surface_get_material(s))
	c._aabb = m.get_aabb()
	return c

func _get_surface_count() -> int: return _arrays.size()
func _surface_get_array_len(i: int) -> int:
	var v = _arrays[i][Mesh.ARRAY_VERTEX]
	return v.size() if v else 0
func _surface_get_array_index_len(i: int) -> int:
	var x = _arrays[i][Mesh.ARRAY_INDEX]
	return x.size() if x else 0
func _surface_get_arrays(i: int) -> Array: return _arrays[i]
func _surface_get_blend_shape_arrays(_i: int) -> Array[Array]: return []
func _surface_get_lods(_i: int) -> Dictionary: return {}
func _surface_get_format(i: int) -> int: return _formats[i]
func _surface_get_primitive_type(i: int) -> int: return _prims[i]
func _surface_set_material(i: int, m: Material) -> void: _mats[i] = m
func _surface_get_material(i: int) -> Material: return _mats[i]
func _get_blend_shape_count() -> int: return 0
func _get_blend_shape_name(_i: int) -> StringName: return &""
func _set_blend_shape_name(_i: int, _n: StringName) -> void: pass
func _get_aabb() -> AABB: return _aabb
