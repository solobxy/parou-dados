extends Node3D
## Cars driving the streets around the player: right-hand lanes, straight on or turning at crossings,
## braking for whatever is in front (you, your car, other cars, people). Client-side scenery like the
## pedestrians: each phone sees its own traffic. Recycled when they fall behind, so no new models load.

const MAX := 9
const RADIUS := 150.0
const LANE := 3.0
const MODELS := ["sedan", "hatchback", "suv", "sedan", "pickup", "van", "taxi", "hatchback", "muscle"]
var cars: Array = []
var _t := 0.0
var _roads: Array = []        # [a: Vector2, d: Vector2, L: float, crossings: Array[[t, road index, u]]]
var _meshes := {}             # slug|colour -> ArrayMesh (body + wheels, vertex coloured)
var _rng := RandomNumberGenerator.new()

class Driver:
	extends AnimatableBody3D
	var road := 0
	var s := 1.0              # +1 along a→b, -1 back
	var t := 0.0              # distance from a
	var speed := 0.0
	var cruise := 9.0
	var turn: Array = []      # [p0, p1, p2, length] while crossing on a curve
	var turn_k := 0.0
	var next_road := -1
	var next_s := 1.0
	var next_t := 0.0
	var wait := 0.0           # seconds stopped behind something
	var ignore_cars := 0.0
	var front := 2.3
	var ray := PhysicsRayQueryParameters3D.new()

func _init_roads() -> void:
	_rng.randomize()
	var data: Dictionary = Game.city.data
	for r in data.roads:
		var a := Vector2(r.a[0], r.a[1])
		var b := Vector2(r.b[0], r.b[1])
		_roads.append([a, (b - a).normalized(), a.distance_to(b), []])
	for i in data.roads.size():
		for j in data.roads.size():
			if i == j: continue
			var x = _cross(i, j)
			if x != null: _roads[i][3].append([x[0], j, x[1]])
		(_roads[i][3] as Array).sort_custom(func(p, q): return p[0] < q[0])

func _cross(i: int, j: int) -> Variant:
	var a: Vector2 = _roads[i][0]
	var d: Vector2 = _roads[i][1]
	var oa: Vector2 = _roads[j][0]
	var od: Vector2 = _roads[j][1]
	var den := d.x * od.y - d.y * od.x
	if absf(den) < 0.5: return null
	var w := oa - a
	var t := (w.x * od.y - w.y * od.x) / den
	var u := (w.x * d.y - w.y * d.x) / den
	if t < -1.0 or t > _roads[i][2] + 1.0 or u < -1.0 or u > _roads[j][2] + 1.0: return null
	return [t, u]

func _lane(road: int, s: float, t: float) -> Vector2:
	var d: Vector2 = _roads[road][1]
	var f := d * s
	return _roads[road][0] + d * t + Vector2(-f.y, f.x) * LANE

static var _head: StandardMaterial3D
static var _rear: StandardMaterial3D
func _light_mats() -> void:
	if _head: return
	_head = StandardMaterial3D.new()
	_head.albedo_color = Color(1.0, 0.97, 0.86)
	_head.emission_enabled = true
	_head.emission = Color(1.0, 0.95, 0.8)
	_rear = StandardMaterial3D.new()
	_rear.albedo_color = Color(0.9, 0.08, 0.06)
	_rear.emission_enabled = true
	_rear.emission = Color(1.0, 0.1, 0.05)
	set_night(0.0)

## Headlights and tail lights: dim by day, bright at night (n 0..1).
func set_night(n: float) -> void:
	_light_mats()
	_head.emission_energy_multiplier = lerpf(0.25, 2.6, n)
	_rear.emission_energy_multiplier = lerpf(0.3, 1.8, n)

## Body (vertex coloured, repainted) plus the head and tail lights as their own glowing surfaces.
func _mesh(slug: String, col: String) -> ArrayMesh:
	var key := slug + "|" + col
	if _meshes.has(key): return _meshes[key]
	_light_mats()
	var tp: Dictionary = StreetDress.car_template(slug)
	var c := Color.html(col)
	var cols := PackedColorArray()
	var tcol: PackedColorArray = tp.col
	var tmask: PackedByteArray = tp.mask
	var tl: PackedByteArray = tp.light
	cols.resize(tcol.size())
	for i in tcol.size(): cols[i] = c if tmask[i] == 1 else tcol[i]
	var ti: PackedInt32Array = tp.idx
	var am := ArrayMesh.new()
	var mats := [StreetDress.car_material(), _head, _rear]
	for kind in 3:
		# packed arrays inside an Array are copies (appending to parts[kind] changed nothing: the cars were invisible)
		var part := PackedInt32Array()
		for i in range(0, ti.size(), 3):
			var k: int = tl[ti[i]] if tl[ti[i]] <= 2 else 0
			if k == kind: part.append_array([ti[i], ti[i + 1], ti[i + 2]])
		if part.is_empty(): continue
		var arr := []
		arr.resize(Mesh.ARRAY_MAX)
		arr[Mesh.ARRAY_VERTEX] = tp.pos
		arr[Mesh.ARRAY_NORMAL] = tp.nor
		arr[Mesh.ARRAY_COLOR] = cols
		arr[Mesh.ARRAY_INDEX] = part
		am.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
		am.surface_set_material(am.get_surface_count() - 1, mats[kind])
	_meshes[key] = am
	return am

func _make_car() -> Driver:
	var c := Driver.new()
	c.collision_layer = 32
	c.collision_mask = 0
	c.sync_to_physics = false
	var mi := MeshInstance3D.new()
	mi.name = "Body"
	c.add_child(mi)
	var cs := CollisionShape3D.new()
	cs.name = "Shape"
	cs.shape = BoxShape3D.new()
	c.add_child(cs)
	Blob.under(c, Vector2(2.2, 4.6))
	c.ray.collision_mask = 1 | 4 | 8 | 16 | 32
	c.ray.exclude = [c.get_rid()]
	add_child(c)
	return c

## Gives a car a new model, colour and place on a road 60–140 m from the player.
func _place(c: Driver, pp: Vector2) -> bool:
	for _try in 12:
		var ri := _rng.randi() % _roads.size()
		var L: float = _roads[ri][2]
		var t := _rng.randf_range(12.0, L - 12.0)
		var s := 1.0 if _rng.randf() < 0.5 else -1.0
		var p := _lane(ri, s, t)
		var dist := p.distance_to(pp)
		if dist < 60.0 or dist > RADIUS - 10.0: continue
		var clear := true
		for x in _roads[ri][3]:
			if absf(float(x[0]) - t) < 12.0: clear = false
		for o in cars:
			if o != c and (o as Driver).global_position.distance_to(Vector3(p.x, 0, p.y)) < 14.0: clear = false
		if not clear: continue
		var slug: String = MODELS[_rng.randi() % MODELS.size()]
		var col: String = StreetDress.PAINT[_rng.randi() % StreetDress.PAINT.size()]
		var mi: MeshInstance3D = c.get_node("Body")
		mi.mesh = _mesh(slug, col)
		var ab: AABB = StreetDress.car_template(slug).aabb
		var bs: BoxShape3D = (c.get_node("Shape") as CollisionShape3D).shape
		bs.size = Vector3(ab.size.x * 0.9, ab.size.y * 0.7, ab.size.z * 0.95)
		(c.get_node("Shape") as CollisionShape3D).position = Vector3(ab.get_center().x, ab.size.y * 0.37, ab.get_center().z)
		c.front = ab.end.z
		c.road = ri
		c.s = s
		c.t = t
		c.turn = []
		c.next_road = -1
		c.cruise = _rng.randf_range(8.0, 11.5)      # ~30–40 km/h
		c.speed = c.cruise
		c.wait = 0.0
		_pose(c, p, _roads[ri][1] * s)
		return true
	return false

## Hidden cars keep no collider behind (an invisible car in the street).
func _active(c: Driver, on: bool) -> void:
	c.visible = on
	c.collision_layer = 32 if on else 0

func _pose(c: Driver, p: Vector2, f: Vector2) -> void:
	c.global_transform = Transform3D(Basis(Vector3.UP, atan2(f.x, f.y)), Vector3(p.x, -0.16, p.y))

func _process(d: float) -> void:
	var w = Game.world
	if w == null or w.player == null: return
	var pp3: Vector3 = w.player.global_position
	var pp := Vector2(pp3.x, pp3.z)
	if _roads.is_empty():
		if Game.city == null or Game.city.data.is_empty(): return
		_init_roads()
	_t -= d
	if _t <= 0.0:
		_t = 1.0
		visible = not w.indoors
		while cars.size() < MAX:
			var c := _make_car()
			cars.append(c)
			_active(c, _place(c, pp))
		var cam := get_viewport().get_camera_3d()
		for c in cars:
			var dr := c as Driver
			var dc := Vector2(dr.global_position.x, dr.global_position.z).distance_to(pp)
			var stuck := dr.wait > 8.0 and cam and not cam.is_position_in_frustum(dr.global_position)
			if dc > RADIUS + 20.0 or not dr.visible or stuck: _active(dr, _place(dr, pp))
	if not visible: return
	var space := get_world_3d().direct_space_state
	for c in cars:
		if (c as Driver).visible: _drive(c, d, space)

func _drive(c: Driver, d: float, space: PhysicsDirectSpaceState3D) -> void:
	# look ahead: brake for anything in the lane
	var fwd := c.global_transform.basis.z
	var look := 5.0 if not c.turn.is_empty() else 4.0 + c.speed * 0.9
	var from := c.global_position + fwd * (c.front + 0.2) + Vector3(0, 0.75, 0)
	c.ray.from = from
	c.ray.to = from + fwd * look
	c.ray.collision_mask = (1 | 4 | 8 | 16) if c.ignore_cars > 0.0 else (1 | 4 | 8 | 16 | 32)
	var hit := space.intersect_ray(c.ray)
	var target := c.cruise
	if not hit.is_empty():
		var dist: float = from.distance_to(hit.position)
		target = 0.0 if dist < 3.5 else c.cruise * clampf((dist - 3.5) / look, 0.0, 1.0)
	c.ignore_cars = maxf(c.ignore_cars - d, 0.0)
	c.speed = move_toward(c.speed, target, (9.0 if target < c.speed else 3.0) * d)
	if c.speed < 0.3:
		c.wait += d
		if c.wait > 4.0 and not hit.is_empty() and hit.collider is Driver:
			c.ignore_cars = 2.5        # two cars nose to nose on a crossing: one goes
			c.wait = 0.0
	else:
		c.wait = 0.0
	var step := c.speed * d
	if not c.turn.is_empty():
		_follow_turn(c, step)
		return
	c.t += c.s * step
	var L: float = _roads[c.road][2]
	# the next crossing ahead: decide where to go when we're 7 m before its centre
	for x in _roads[c.road][3]:
		var tc: float = x[0]
		var ahead := (tc - c.t) * c.s
		if ahead > 0.0 and ahead < 7.0:
			_choose_turn(c, tc, x[1], x[2])
			break
	if c.turn.is_empty():
		if c.t < 3.0 or c.t > L - 3.0:
			_active(c, false)        # map edge: recycled at the next check
			return
		_pose(c, _lane(c.road, c.s, c.t), _roads[c.road][1] * c.s)

func _choose_turn(c: Driver, tc: float, other: int, uc: float) -> void:
	var r := _rng.randf()
	if r < 0.55: return      # straight on
	var options := []
	for s2 in [1.0, -1.0]:
		var exit_t: float = uc + s2 * 7.0
		if exit_t > 20.0 and exit_t < float(_roads[other][2]) - 20.0: options.append(s2)
	if options.is_empty(): return
	var s2: float = options[_rng.randi() % options.size()]
	var p0 := _lane(c.road, c.s, tc - c.s * 7.0)
	var p2 := _lane(other, s2, uc + s2 * 7.0)
	var f0: Vector2 = _roads[c.road][1] * c.s
	var f2: Vector2 = _roads[other][1] * s2
	# corner: where the two lane lines meet
	var den := f0.x * f2.y - f0.y * f2.x
	if absf(den) < 0.1: return
	var w := p2 - p0
	var k := (w.x * f2.y - w.y * f2.x) / den
	var p1 := p0 + f0 * k
	var length := p0.distance_to(p1) + p1.distance_to(p2)
	c.turn = [p0, p1, p2, length * 0.85]
	c.turn_k = 0.0
	c.next_road = other
	c.next_s = s2
	c.next_t = uc + s2 * 7.0

func _follow_turn(c: Driver, step: float) -> void:
	c.turn_k = minf(c.turn_k + step / float(c.turn[3]), 1.0)
	var k := c.turn_k
	var p0: Vector2 = c.turn[0]
	var p1: Vector2 = c.turn[1]
	var p2: Vector2 = c.turn[2]
	var p := p0.lerp(p1, k).lerp(p1.lerp(p2, k), k)
	var tan := (p1 - p0).lerp(p2 - p1, k).normalized()
	_pose(c, p, tan)
	if k >= 1.0:
		c.road = c.next_road
		c.s = c.next_s
		c.t = c.next_t
		c.turn = []
