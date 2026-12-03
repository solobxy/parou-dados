class_name Car
extends VehicleBody3D
## Drivable car (Rgsdev CC0 models): Godot vehicle physics, first-person driver seat, engine sound,
## headlights at night. Remote cars are the same node in "puppet" mode (no physics, interpolated).

static var _meta := {}
var k := ""                       # catalogue key (sedan, police...)
var slug := ""
var driver_local := false
var puppet := false
var max_speed := 40.0
var steer_in := 0.0
var throttle_in := 0.0
var brake_in := false
var seat: Node3D
var engine: AudioStreamPlayer3D
var lights: Array[SpotLight3D] = []
var _to := Transform3D()
var _t := 1.0
var owner_id := 0
var speed_kmh := 0.0
var _last_pos := Vector3.ZERO

static func meta() -> Dictionary:
	if _meta.is_empty(): _meta = JSON.parse_string(FileAccess.get_file_as_string("res://data/cars_meta.json"))
	return _meta

func setup(key: String, as_puppet := false) -> void:
	k = key
	var c: Dictionary = Game.cars.get(k, Game.cars.sedan)
	slug = str(c.get("model", "Sedan")).to_lower().replace(" ", "_")
	max_speed = float(c.get("speed", 40)) / 3.6 * 2.6
	puppet = as_puppet
	mass = 1250.0
	center_of_mass_mode = RigidBody3D.CENTER_OF_MASS_MODE_CUSTOM
	center_of_mass = Vector3(0, 0.45, 0)
	collision_layer = 1 | 32
	collision_mask = 1 | 32
	var body := Props.instance("car_" + slug)
	add_child(body)
	_paint(body, c.get("police", false))
	var ab := Props.aabb("car_" + slug)
	Blob.under(self, Vector2(ab.size.x * 1.2, ab.size.z * 1.08), Vector3(0, -0.1, ab.get_center().z))
	var cs := CollisionShape3D.new()
	var bs := BoxShape3D.new()
	bs.size = Vector3(ab.size.x * 0.82, ab.size.y * 0.62, ab.size.z * 0.96)
	cs.shape = bs
	cs.position = Vector3(0, ab.size.y * 0.55, 0)
	add_child(cs)
	var md: Dictionary = meta().get(slug, meta().sedan)
	for w in md.wheels:
		var vw := VehicleWheel3D.new()
		vw.position = Vector3(w[0], w[1], w[2])
		vw.use_as_traction = not bool(w[3])
		vw.use_as_steering = bool(w[3])
		vw.wheel_radius = float(md.radius)
		vw.suspension_travel = 0.18
		vw.suspension_stiffness = 42.0
		vw.wheel_friction_slip = 2.6
		vw.damping_compression = 0.9
		vw.damping_relaxation = 1.1
		vw.wheel_roll_influence = 0.12
		var wm := Props.instance("wheel_" + slug)
		if w[0] < 0: wm.rotation.y = PI
		vw.add_child(wm)
		add_child(vw)
	seat = Node3D.new()
	seat.position = Vector3(md.wheels[0][0] * 0.42 if md.wheels[0][0] > 0 else -absf(md.wheels[0][0]) * 0.42, 1.18, 0.05)
	seat.position.x = absf(md.wheels[0][0]) * 0.42     # driver sits on the left (+x is left when facing +z)
	add_child(seat)
	engine = AudioStreamPlayer3D.new()
	engine.stream = Sfx.stream("Car_Engine_Loop")
	engine.volume_db = -10.0
	engine.max_distance = 50.0
	add_child(engine)
	engine.finished.connect(engine.play)
	for x in [-0.6, 0.6]:
		var sl := SpotLight3D.new()
		sl.position = Vector3(x, 0.7, ab.end.z - 0.1)
		sl.rotation_degrees = Vector3(-6, 180, 0)
		sl.spot_range = 22.0
		sl.spot_angle = 30.0
		sl.light_energy = 0.0
		sl.light_color = Color(1, 0.95, 0.85)
		add_child(sl)
		lights.append(sl)
	if puppet:
		freeze = true
		freeze_mode = RigidBody3D.FREEZE_MODE_KINEMATIC

func _paint(body: Node3D, police: bool) -> void:
	var hue := randf()
	for mi in body.find_children("*", "MeshInstance3D", true, false):
		var m: Mesh = (mi as MeshInstance3D).mesh
		for si in m.get_surface_count():
			var mat := m.surface_get_material(si)
			if not mat is StandardMaterial3D: continue
			var sm: StandardMaterial3D = (mat as StandardMaterial3D).duplicate()
			var n := mat.resource_name.to_lower()
			if n.begins_with("body"):
				sm.metallic = 0.55
				sm.roughness = 0.28
				sm.clearcoat_enabled = true
				if n == "body grey" and not police: sm.albedo_color = Color.from_hsv(hue, 0.55, 0.55)
			elif n.contains("window"):
				sm.albedo_color = Color(0.06, 0.08, 0.1)
				sm.metallic = 0.6
				sm.roughness = 0.05
			elif n.contains("headlight"):
				sm.emission_enabled = true
				sm.emission = Color(1, 0.95, 0.8)
				sm.emission_energy_multiplier = 1.5
			elif n.contains("rear"):
				sm.emission_enabled = true
				sm.emission = Color(1, 0.1, 0.05)
				sm.emission_energy_multiplier = 1.2
			(mi as MeshInstance3D).set_surface_override_material(si, sm)

var driver_av: Avatar
func set_driver(skin) -> void:
	if skin is String and skin == "":
		if driver_av: driver_av.queue_free()
		driver_av = null
		return
	if driver_av == null:
		driver_av = Avatar.new(skin)
		add_child(driver_av)
		driver_av.position = driver_offset() + Vector3(0, 0.05, -0.05)
		driver_av.play("drive")
	driver_av.set_skin(skin)

func start_engine() -> void:
	if not engine.playing:
		Sfx.at("Car_Engine_Start_Up", global_position, -4.0)
		engine.play()

func stop_engine() -> void:
	engine.stop()

func _physics_process(d: float) -> void:
	if puppet:
		speed_kmh = global_position.distance_to(_last_pos) / maxf(d, 0.001) * 3.6
		_last_pos = global_position
		_t = minf(1.0, _t + d * 10.0)
		global_transform = global_transform.interpolate_with(_to, minf(1.0, d * 12.0))
		for w in get_children():
			if w is VehicleWheel3D and w.get_child_count() > 0: (w.get_child(0) as Node3D).rotate_x(speed_kmh / 3.6 * d / 0.36)
		return
	speed_kmh = linear_velocity.length() * 3.6
	if driver_local:
		var fwd_speed := linear_velocity.dot(global_basis.z)
		steering = move_toward(steering, steer_in * clampf(0.55 - absf(fwd_speed) / 90.0, 0.18, 0.55), d * 2.5)
		if brake_in:
			engine_force = 0.0
			brake = 30.0
		elif throttle_in < -0.1 and fwd_speed > 1.0:
			engine_force = 0.0
			brake = 18.0 * -throttle_in
		else:
			brake = 0.0
			var limit := max_speed if throttle_in >= 0 else max_speed * 0.3
			engine_force = throttle_in * 3600.0 if absf(fwd_speed) < limit else 0.0
	else:
		engine_force = 0.0
		brake = 6.0
	if engine.playing:
		engine.pitch_scale = 0.7 + clampf(speed_kmh / 120.0, 0.0, 1.3)

func set_night(n: float) -> void:
	for l in lights: l.light_energy = 3.0 * n if engine.playing else 0.0

## Where the driver's feet are, in car space.
func driver_offset() -> Vector3:
	return seat.position - Vector3(0, 1.05, 0)

func net_state() -> Dictionary:
	var q := global_basis.get_rotation_quaternion()
	return {"k": k, "q": [snappedf(q.x, 0.001), snappedf(q.y, 0.001), snappedf(q.z, 0.001), snappedf(q.w, 0.001)], "v": snappedf(speed_kmh, 0.1), "c": 0}

## Puppet update from a snapshot (driver position + rotation).
func puppet_to(pos: Vector3, q: Array) -> void:
	var b := Basis(Quaternion(q[0], q[1], q[2], q[3]))
	_to = Transform3D(b, pos - b * driver_offset())
	if global_position.distance_to(_to.origin) > 15.0: global_transform = _to
