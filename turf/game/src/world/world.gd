extends Node3D
## The game world: environment and day/night, city, interiors, the local player, other players, NPCs,
## loot bags and everything the server tells us.

var city: City
var interiors: Interiors
var player: Player
var hud
var env: Environment
var sun: DirectionalLight3D
var moon: DirectionalLight3D
var remotes := {}            # id -> RemotePlayer
var names := {}              # id -> name
var door_state := {}
var drops := {}              # id -> Node3D
var npcs: Node3D
var vehicles: Node3D
var traffic: Node3D
var my_car: Node3D
var _amb: AudioStreamPlayer
var _sky_t := 0.0
var sky_mat: ShaderMaterial

func _ready() -> void:
	Game.world = self
	_env()
	city = Game.city
	if city.get_parent() == null: add_child(city)
	interiors = Interiors.new()
	add_child(interiors)
	interiors.setup(city)
	player = Player.new()
	add_child(player)
	interiors.player = player
	var sp: Array = Game.me.get("_spawn", city.data.spawn)
	player.teleport(Vector3(sp[0], sp[1] if sp.size() > 2 else 0.2, sp[2] if sp.size() > 2 else sp[1]), 0.0)
	npcs = Node3D.new()
	npcs.set_script(load("res://src/world/npcs.gd"))
	npcs.name = "NPCs"
	add_child(npcs)
	vehicles = Node3D.new()
	vehicles.name = "Vehicles"
	add_child(vehicles)
	traffic = Node3D.new()
	traffic.set_script(load("res://src/world/traffic.gd"))
	traffic.name = "Traffic"
	add_child(traffic)
	hud = load("res://src/ui/hud.gd").new()
	add_child(hud)
	Net.msg.connect(_on_msg)
	Net.disconnected.connect(_on_disc)
	_amb = AudioStreamPlayer.new()
	_amb.stream = Sfx.stream("amb_city")
	_amb.volume_db = -16.0
	add_child(_amb)
	_amb.play()
	_amb.finished.connect(_amb.play)
	apply_quality()
	for p in Game.me.get("_players", []): _add_remote(int(p.id), p.name, p.look)
	for dr in Game.me.get("_drops", []): _add_drop(dr.id, dr.p)

func _env() -> void:
	var we := WorldEnvironment.new()
	env = Environment.new()
	var sky := Sky.new()
	sky_mat = SkyKit.make()
	sky.sky_material = sky_mat
	sky.process_mode = Sky.PROCESS_MODE_INCREMENTAL
	sky.radiance_size = Sky.RADIANCE_SIZE_128
	env.sky = sky
	env.background_mode = Environment.BG_SKY
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.ambient_light_energy = 0.8
	env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	env.tonemap_mode = Environment.TONE_MAPPER_AGX
	env.tonemap_exposure = 1.0
	env.fog_enabled = true
	env.fog_light_color = Color(0.62, 0.68, 0.76)
	env.fog_density = 0.0016
	env.fog_sky_affect = 0.25
	env.glow_enabled = true
	env.glow_intensity = 0.4
	env.glow_bloom = 0.05
	env.glow_hdr_threshold = 1.2
	we.environment = env
	add_child(we)
	sun = DirectionalLight3D.new()
	sun.shadow_enabled = true
	sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS
	sun.directional_shadow_max_distance = 70.0
	sun.light_angular_distance = 0.6
	add_child(sun)
	moon = DirectionalLight3D.new()
	moon.light_color = Color(0.55, 0.65, 0.95)
	moon.light_energy = 0.0
	moon.shadow_enabled = false
	add_child(moon)

func _process(d: float) -> void:
	city.focus = player.global_position
	_sky_t -= d
	if _sky_t <= 0:
		_sky_t = 0.5
		_daylight()

func _daylight() -> void:
	var h: float = Game.hour()
	# sun path: rises at 6, sets at 20
	var f := clampf((h - 6.0) / 14.0, 0.0, 1.0)
	var elev := sin(f * PI) * 62.0
	sun.rotation_degrees = Vector3(-maxf(elev, -10.0), 210.0 - f * 160.0, 0)
	var day := clampf(elev / 18.0, 0.0, 1.0)
	sun.light_energy = lerpf(0.0, 1.6, day)
	sun.light_color = Color(1.0, 0.72, 0.5).lerp(Color(1.0, 0.97, 0.92), clampf(elev / 35.0, 0.0, 1.0))
	sun.visible = day > 0.01
	moon.light_energy = lerpf(0.12, 0.0, day)
	moon.rotation_degrees = Vector3(-50, 40, 0)
	env.ambient_light_energy = lerpf(0.25, 1.0, day)
	SkyKit.apply(sky_mat, h)
	var night_f := clampf(1.0 - day * 1.4, 0.0, 1.0)
	city.update_lamps(player.global_position, night_f)
	for c in vehicles.get_children(): if c is Car: c.set_night(night_f)
	env.fog_light_color = Color(0.12, 0.14, 0.2).lerp(Color(0.62, 0.68, 0.76), day)
	var fi: Material = Kit.material("MI_FakeInterior")
	for k in ["MI_FakeInterior", "MI_FakeInterior_1", "MI_FakeInterior_2", "MI_FakeInterior_3"]:
		var m: StandardMaterial3D = Kit.material(k) as StandardMaterial3D
		if m: m.emission_energy_multiplier = lerpf(1.6, 0.15, day)

## Graphics presets: 0 low, 1 medium, 2 high.
func apply_quality() -> void:
	var q := int(Game.settings.get("quality", 1))
	var vp := get_viewport()
	if Game.test_mode == "": vp.scaling_3d_scale = [0.67, 0.85, 1.0][q]
	vp.msaa_3d = [Viewport.MSAA_DISABLED, Viewport.MSAA_DISABLED, Viewport.MSAA_2X][q]
	sun.shadow_enabled = q > 0
	sun.directional_shadow_max_distance = [0.0, 45.0, 80.0][q]
	sun.directional_shadow_mode = DirectionalLight3D.SHADOW_ORTHOGONAL if q == 1 else DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS
	env.glow_enabled = q > 0
	City.near_override = [140.0, 185.0, 230.0][q] if Game.test_mode == "" else City.near_override
	player.cam.far = [320.0, 500.0, 700.0][q]

# --- server messages ------------------------------------------------------------------------------------
func _on_msg(m: Dictionary) -> void:
	match m.t:
		"me":
			var skin_before: String = Game.me.get("look", {}).get("skin", "")
			for k in m: if k != "t": Game.me[k] = m[k]
			if Game.me.get("look", {}).get("skin", "") != skin_before: player.set_skin(Game.me.look.skin)
			Game.me_changed.emit()
		"s":
			for row in m.p:
				var id := int(row[0])
				if id == Game.my_id: continue
				if not remotes.has(id): _add_remote(id, names.get(id, "?"), {})
				remotes[id].snap(row)
		"join":
			names[int(m.id)] = m.name
			_add_remote(int(m.id), m.name, m.look)
			hud.feed("%s arrived in town" % m.name)
		"left":
			var id := int(m.left if m.has("left") else m.id)
			if remotes.has(id):
				hud.feed("%s left" % remotes[id].pname)
				remotes[id].queue_free()
				remotes.erase(id)
		"look":
			if remotes.has(int(m.id)): remotes[int(m.id)].set_look(m.look)
		"door":
			door_state[m.d] = m.o == 1
			if int(m.get("by", 0)) != Game.my_id:
				for dn in get_tree().get_nodes_in_group("doors"):
					if dn.id == m.d: dn.set_open(m.o == 1)
		"cl":
			_set_claim(m)
		"claims":
			var seen := {}
			for c in m.c:
				seen[c.u] = true
				_set_claim(c, true)
			for u in Game.claims.keys():
				if not seen.has(u):
					Game.claims.erase(u)
					Game.claims_changed.emit(u)
		"btc":
			Game.btc = int(m.p)
			Game.btc_hist.append(Game.btc)
			if Game.btc_hist.size() > 90: Game.btc_hist.pop_front()
		"toast": hud.toast(m.m, m.get("k", "info"))
		"feed": hud.feed(m.m)
		"alert":
			hud.alert(m)
		"xp": hud.xp_popup(int(m.n), m.get("why", ""))
		"lvl":
			Sfx.ui("jingles_SAX03", -4.0)
			hud.banner("LEVEL %d" % int(m.lvl), "New jobs and items may be unlocked")
		"ach":
			Sfx.ui("jingles_SAX00", -4.0)
			hud.banner(m.name.to_upper(), m.desc, "trophy")
		"chat": hud.chat_line(m.n, m.m)
		"hurt":
			hud.hurt(int(m.dmg))
			Sfx.ui("dropLeather", -2.0, 0.8)
		"down":
			hud.show_down(m.get("by"))
		"died":
			if remotes.has(int(m.id)): remotes[int(m.id)].av.play("death")
		"pos":
			player.teleport(Vector3(m.p[0], m.p[1], m.p[2]), player.yaw)
		"drop":
			if m.get("gone", 0): _remove_drop(m.id)
			else: _add_drop(m.id, m.p)
		"jailed":
			hud.show_jail(int(m.secs), int(m.fine), int(m.seized), m.by)
		"released":
			hud.toast("You're free to go", "good")
		"err":
			hud.toast(m.m, "bad")

func _set_claim(c: Dictionary, quiet := false) -> void:
	var u: String = c.u
	var before = Game.claims.get(u)
	if c.get("n") == null:
		if Game.claims.has(u):
			Game.claims.erase(u)
			Game.claims_changed.emit(u)
		return
	var changed: bool = before == null or JSON.stringify(before) != JSON.stringify(c)
	Game.claims[u] = c
	if changed: Game.claims_changed.emit(u)

func _on_disc(reason: String) -> void:
	hud.show_disconnected(reason)

func _add_remote(id: int, n: String, look: Dictionary) -> void:
	if id == Game.my_id or remotes.has(id): return
	names[id] = n
	var r := RemotePlayer.new()
	add_child(r)
	r.setup(id, n, look if look else {})
	remotes[id] = r

func _add_drop(id: String, p: Array) -> void:
	if drops.has(id): return
	var n := Props.solid("loot_bag")
	n.position = Vector3(p[0], p[1], p[2])
	add_child(n)
	Usable.attach(n, "Search bag", "Dropped belongings", func():
		Net.act("loot", {"id": id}, func(r):
			if r.ok:
				Sfx.cash()
				hud.toast("Looted %s and items" % Game.money(r.cash), "good")
			else: reply_toast(r)))
	drops[id] = n

func _remove_drop(id: String) -> void:
	if drops.has(id):
		drops[id].queue_free()
		drops.erase(id)

var puppets := {}    # remote id -> Car
func remote_vehicle(r, v) -> void:
	var id: int = r.id
	if v == null or typeof(v) != TYPE_DICTIONARY:
		if puppets.has(id):
			puppets[id].queue_free()
			puppets.erase(id)
			r.av.visible = true
		return
	if not puppets.has(id) or puppets[id].k != v.k:
		if puppets.has(id): puppets[id].queue_free()
		var c := Car.new()
		vehicles.add_child(c)
		c.setup(v.k, true)
		c.start_engine()
		c.set_driver(r.av.skin)
		puppets[id] = c
	r.av.visible = false
	puppets[id].puppet_to(r._to, v.q)

# --- helpers ----------------------------------------------------------------------------------------
func reply_toast(r: Dictionary) -> void:
	if r.get("ok", false): return
	hud.toast(r.get("e", "Something went wrong"), "bad")

## The unit the player stands in and owns ("" if none).
func my_unit_here() -> String:
	var p := player.global_position
	for u in Game.claims:
		if Game.claim_owner_is_me(u) and unit_contains(u, p): return u
	return ""

func unit_here() -> String:
	var p := player.global_position
	var b = city.building_at(p)
	if b == null: return ""
	for uid in b.units:
		if unit_contains(uid, p): return uid
	return ""

func unit_contains(uid: String, p: Vector3) -> bool:
	if uid == "" or not city.units.has(uid): return false
	var u: Dictionary = city.units[uid]
	var b: Dictionary = city.buildings[u.b]
	var l: Vector3 = city.building_xform(b).affine_inverse() * p
	var r: Array = u.rect
	var ly: float = float(b.levels[int(u.level)].y)
	var top := ly + (6.0 if b.kind == "town" else 3.0)
	if b.kind == "ware": top = ly + 6.0
	return l.x >= minf(r[0], r[2]) - 0.1 and l.x <= maxf(r[0], r[2]) + 0.1 and l.z >= minf(r[1], r[3]) - 0.1 and l.z <= maxf(r[1], r[3]) + 0.1 and p.y >= ly - 0.5 and p.y < top

func fx_muzzle(av: Avatar) -> void:
	var l := OmniLight3D.new()
	l.light_color = Color(1, 0.75, 0.4)
	l.light_energy = 3.0
	l.omni_range = 4.0
	player.cam.add_child(l)
	l.position = Vector3(0.15, -0.1, -0.6)
	get_tree().create_timer(0.05).timeout.connect(l.queue_free)

func fx_impact(p: Vector3, n: Vector3, flesh: bool) -> void:
	var part := CPUParticles3D.new()
	part.one_shot = true
	part.emitting = true
	part.amount = 10
	part.lifetime = 0.4
	part.explosiveness = 1.0
	part.direction = n
	part.spread = 35.0
	part.initial_velocity_min = 1.5
	part.initial_velocity_max = 3.5
	part.scale_amount_min = 0.02
	part.scale_amount_max = 0.05
	var sm := SphereMesh.new()
	sm.radius = 0.5
	sm.height = 1.0
	part.mesh = sm
	var m := StandardMaterial3D.new()
	m.albedo_color = Color(0.55, 0.05, 0.05) if flesh else Color(0.6, 0.58, 0.55)
	part.material_override = m
	add_child(part)
	part.global_position = p
	get_tree().create_timer(1.0).timeout.connect(part.queue_free)

func spawn_my_car(k: String) -> void:
	if my_car and is_instance_valid(my_car):
		if player.in_vehicle == my_car: player.exit_car()
		my_car.queue_free()
	# nearest road, right-hand lane, facing along the road
	var p := player.global_position
	var best := 1e9
	var pos := Vector3.ZERO
	var dir := Vector3.FORWARD
	for r in city.data.roads:
		var a := Vector3(r.a[0], 0, r.a[1])
		var b := Vector3(r.b[0], 0, r.b[1])
		var ab := b - a
		var t := clampf((p - a).dot(ab) / ab.length_squared(), 0.02, 0.98)
		var q := a + ab * t
		var dd := q.distance_to(Vector3(p.x, 0, p.z))
		if dd < best:
			best = dd
			dir = ab.normalized()
			if (p - q).dot(dir.cross(Vector3.UP)) < 0: dir = -dir
			pos = q + dir.cross(Vector3.UP) * 3.0
	var c := Car.new()
	vehicles.add_child(c)
	c.setup(k)
	c.global_position = pos + Vector3(0, 0.4, 0)
	c.look_at(c.global_position - dir, Vector3.UP)
	c.rotate_y(PI)
	my_car = c
	Usable.attach(c, "Drive", Game.cars.get(k, {}).get("name", "Car"), func(): player.enter_car(c), "city-car")
	hud.toast("Your %s is parked on the street nearby" % Game.cars.get(k, {}).get("name", "car"), "good")
