class_name Props
extends RefCounted
## Furniture and item models (res://assets/props/*.glb, normalized: metres, bottom-centre origin, front +Z).

static var _scenes := {}
static var _aabbs := {}

# prop name used in city.json -> model file (when it differs)
const ALIAS := {
	"tv_stand": "tv_cabinet", "lamp_industrial": "grow_lamp",
	"shop_counter": "counter", "bank_counter": "bank_counter", "bar_counter": "bar_counter", "diner_counter": "counter",
	"plant_display": "plant", "fridge_shop": "fridge_shop", "display_table": "display_table", "display_case": "display_case",
	"car_display": "car_podium", "tool_wall": "tool_wall", "clothes_rack": "clothes_rack", "hospital_bed": "hospital_bed",
	"diner_booth": "diner_booth", "bar_table": "bar_table",
}
# hand-held placement for items (position, rotation in degrees, scale) relative to the right hand
const HELD := {
	"knife": [Vector3(0.0, 0.06, 0.02), Vector3(0, 90, 90), 0.03],
	"bat": [Vector3(0.0, 0.05, 0.02), Vector3(90, 0, 0), 1.0],
	"crowbar": [Vector3(0.0, 0.05, 0.02), Vector3(90, 0, 0), 1.0],
	"machete": [Vector3(0.0, 0.05, 0.02), Vector3(90, 0, 0), 1.0],
	"baton": [Vector3(0.0, 0.05, 0.02), Vector3(90, 0, 0), 1.0],
	"pistol": [Vector3(0.0, 0.07, 0.04), Vector3(0, 180, 0), 1.0],
	"revolver": [Vector3(0.0, 0.07, 0.04), Vector3(0, 180, 0), 1.0],
	"smg": [Vector3(0.0, 0.07, 0.04), Vector3(0, 180, 0), 1.0],
	"police_pistol": [Vector3(0.0, 0.07, 0.04), Vector3(0, 180, 0), 1.0],
	"phone": [Vector3(0.0, 0.08, 0.03), Vector3(0, 180, 0), 1.0],
	"watering_can": [Vector3(0.0, 0.0, 0.05), Vector3(0, 90, 0), 1.0],
	"lockpick": [Vector3(0.0, 0.06, 0.02), Vector3(90, 0, 0), 1.0],
	"package": [Vector3(0.0, 0.05, 0.12), Vector3(0, 0, 0), 1.0],
}

static func path_for(name: String) -> String:
	var n: String = ALIAS.get(name, name)
	return "res://assets/props/%s.glb" % n

static func has(name: String) -> bool:
	return ResourceLoader.exists(path_for(name))

static func scene(name: String) -> PackedScene:
	var p := path_for(name)
	if _scenes.has(p): return _scenes[p]
	var s: PackedScene = load(p) if ResourceLoader.exists(p) else null
	_scenes[p] = s
	return s

## A model instance (no collision). Missing models give an empty node and a warning once.
static func instance(name: String) -> Node3D:
	var s := scene(name)
	if s == null:
		if not _scenes.has("!" + name):
			_scenes["!" + name] = true
			push_warning("prop model missing: " + name)
		var n := Node3D.new()
		n.name = name
		return n
	var inst: Node3D = s.instantiate()
	inst.name = name
	for mi in inst.find_children("*", "MeshInstance3D", true, false):
		var m: Mesh = (mi as MeshInstance3D).mesh
		if m == null: continue
		for si in m.get_surface_count():
			var sm := m.surface_get_material(si)
			if m.surface_get_format(si) & Mesh.ARRAY_FORMAT_COLOR and (sm == null or sm.resource_name == "VC" or m.get_surface_count() == 1):
				(mi as MeshInstance3D).set_surface_override_material(si, vc_material(name.begins_with("weed")))
	return inst

static var _vc: StandardMaterial3D
static var _vc2: StandardMaterial3D
## One shared material for all vertex-coloured props (two-sided variant for leaves).
static func vc_material(two_sided := false) -> StandardMaterial3D:
	if _vc == null:
		_vc = StandardMaterial3D.new()
		_vc.vertex_color_use_as_albedo = true
		_vc.roughness = 0.7
		_vc2 = _vc.duplicate()
		_vc2.cull_mode = BaseMaterial3D.CULL_DISABLED
		_vc2.roughness = 0.55
	return _vc2 if two_sided else _vc

static func aabb(name: String) -> AABB:
	if _aabbs.has(name): return _aabbs[name]
	var n := instance(name)
	var ab := AABB()
	var first := true
	for mi in n.find_children("*", "MeshInstance3D", true, false):
		var a: AABB = (mi as MeshInstance3D).transform * (mi as MeshInstance3D).get_aabb()
		ab = a if first else ab.merge(a)
		first = false
	n.free()
	_aabbs[name] = ab
	return ab

## Model plus a box collider from its bounds, in a StaticBody3D.
static func solid(name: String, layer := 1) -> StaticBody3D:
	var body := StaticBody3D.new()
	body.collision_layer = layer
	body.add_child(instance(name))
	var ab := aabb(name)
	if ab.size.length() > 0.05 and ab.size.y > 0.08:
		var cs := CollisionShape3D.new()
		var bs := BoxShape3D.new()
		bs.size = ab.size
		cs.shape = bs
		cs.position = ab.get_center()
		body.add_child(cs)
	return body

static func held(k: String) -> Node3D:
	var model: String = Game.item(k).get("model", k)
	if not has(model) and not has("held_" + k): return null
	var n := instance("held_" + k if has("held_" + k) else model)
	var h: Array = HELD.get(k, [Vector3.ZERO, Vector3.ZERO, 1.0])
	n.position = h[0]
	n.rotation_degrees = h[1]
	n.scale = Vector3.ONE * float(h[2])
	return n
