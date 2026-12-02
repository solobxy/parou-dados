class_name Interiors
extends Node3D
## Builds building interiors around the player on demand: entrance doors, floors/ceilings, walls with door
## gaps, furniture, unit doors, elevators, stairs, shop counters and the things players placed.

var city: City
var active := {}           # building id -> Node3D (building root, building-local transform)
var levels := {}           # "bid:i" -> Node3D
var _t := 0.0
var _mats := {}
var player: Node3D
static var no_ceiling := false   # tests: plan views from above

const NEAR := 26.0
const FAR := 40.0

func setup(c: City) -> void:
	city = c
	Kit.piece("Floor_4x4")
	Kit.piece("Brick_Plain_3")
	Game.claims_changed.connect(_on_claim)

func _process(d: float) -> void:
	_t -= d
	if _t > 0 or player == null: return
	_t = 0.2
	var p := player.global_position
	for b in city.data.buildings:
		var dist := _dist_to(b, p)
		if dist < NEAR and not active.has(b.id): _activate(b)
		elif dist > FAR and active.has(b.id): _deactivate(b.id)
	for bid in active.keys():
		_update_levels(city.buildings[bid], p)

func _dist_to(b: Dictionary, p: Vector3) -> float:
	var l: Vector3 = city.building_xform(b).affine_inverse() * p
	var dx := maxf(0.0, absf(l.x) - b.w / 2.0)
	var dz := maxf(0.0, absf(l.z) - b.d / 2.0)
	return Vector2(dx, dz).length()

## Which level index of building b the point is on (or -1 if outside the footprint).
func level_at(b: Dictionary, p: Vector3) -> int:
	var l: Vector3 = city.building_xform(b).affine_inverse() * p
	if absf(l.x) > b.w / 2.0 or absf(l.z) > b.d / 2.0: return -1
	var best := -1
	for i in b.levels.size():
		if p.y >= float(b.levels[i].y) - 0.6: best = i
	return best

func _activate(b: Dictionary) -> void:
	var root := Node3D.new()
	root.name = b.id
	root.transform = city.building_xform(b)
	add_child(root)
	active[b.id] = root
	for d in b.doors:
		var door := Door.new()
		root.add_child(door)
		door.setup(d.id, "", d.kind)
		door.position = Vector3(float(d.p[0]) - 0.55, 0.0, float(d.p[1]) - 0.08)

func _deactivate(bid: String) -> void:
	for k in levels.keys():
		if k.begins_with(bid + ":"):
			levels.erase(k)
	active[bid].queue_free()
	active.erase(bid)

func _update_levels(b: Dictionary, p: Vector3) -> void:
	var cur := level_at(b, p)
	var want := {}
	if cur < 0:
		want[0] = true                       # outside: ground level only (lobby, front doors)
	else:
		want[cur] = true
		if b.kind == "town": want[0] = true; want[1] = true
		if cur > 0 and b.kind != "town": pass
	if b.kind == "town" or b.kind == "ware" or b.kind == "shop": want[0] = true
	for i in b.levels.size():
		var key := "%s:%d" % [b.id, i]
		if want.has(i) and not levels.has(key):
			levels[key] = _build_level(b, i)
		elif not want.has(i) and levels.has(key):
			levels[key].queue_free()
			levels.erase(key)

# --- level geometry ---------------------------------------------------------------------------------
func mat(kind: String) -> Material:
	if _mats.has(kind): return _mats[kind]
	var m: Material = Mats.get_mat(kind)
	match kind:
		"concrete": m = city.tex_mat("T_Concrete", 3.0)
		"bars": m = city.tex_mat("T_MetalConcrete", 1.0, 0.4)
	if m == null:
		var sm := StandardMaterial3D.new()
		sm.albedo_color = Color(0.82, 0.8, 0.76)
		m = sm
	_mats[kind] = m
	return m

func _box(parent: Node3D, center: Vector3, size: Vector3, m: Material, solid := true) -> void:
	var mi := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = size
	mi.mesh = bm
	mi.material_override = m
	mi.position = center
	parent.add_child(mi)
	if solid:
		var sb := StaticBody3D.new()
		var cs := CollisionShape3D.new()
		var bs := BoxShape3D.new()
		bs.size = size
		cs.shape = bs
		sb.add_child(cs)
		sb.position = center
		parent.add_child(sb)

func _build_level(b: Dictionary, i: int) -> Node3D:
	var lv: Dictionary = b.levels[i]
	var root: Node3D = active[b.id]
	var n := Node3D.new()
	n.name = "L%d" % i
	n.position.y = float(lv.y)
	root.add_child(n)
	# floors and ceilings
	for f in lv.floors:
		var r: Array = f.r
		var c := Vector3((r[0] + r[2]) / 2.0, 0, (r[1] + r[3]) / 2.0)
		if f.get("sub", false):        # inlay (bathroom tiles) sitting on the main floor
			_box(n, c + Vector3(0, 0.026 + float(f.get("o", 0.0)), 0), Vector3(absf(r[2] - r[0]), 0.008, absf(r[3] - r[1])), mat(f.mat), false)
			continue
		var sz := Vector3(absf(r[2] - r[0]), 0.1, absf(r[3] - r[1]))
		_box(n, c + Vector3(0, -0.03, 0), sz, mat(f.mat), i > 0)
		if not no_ceiling: _box(n, c + Vector3(0, float(lv.get("ch", 2.92)), 0), sz, mat("ceiling"), true)
	# walls with door gaps
	var wall_mat: String = b.get("extra", {}).get("wall", ["plaster", "plaster_warm", "plaster_grey"][abs(hash(b.id)) % 3])
	for w in lv.walls:
		_wall(n, w, wall_mat)
	# furniture
	for pr in lv.props:
		var body := Props.solid(pr.m)
		body.position = Vector3(pr.p[0], pr.p[1], pr.p[2])
		body.rotation.y = deg_to_rad(float(pr.r))
		n.add_child(body)
		_prop_use(body, pr.m)
	# doors to units
	for d in lv.doors:
		var door := Door.new()
		n.add_child(door)
		door.setup(d.id, d.get("u", ""), d.kind)
		# wall runs along x (rot 0) or z (rot 90/270); the gap is centred on p
		var rot := float(d.r)
		door.rotation.y = deg_to_rad(rot)
		door.position = Vector3(d.p[0], 0, d.p[1]) + Basis(Vector3.UP, deg_to_rad(rot)) * Vector3(-0.5, 0, 0)
	# special spots
	for s in lv.spots:
		_spot(n, b, i, s)
	_lights(n, b, i, lv)
	# placed items of the units on this level
	for uid in b.units:
		var u: Dictionary = city.units[uid]
		if int(u.level) == i or (b.kind == "town"):
			_build_placed(n, uid, b, i)
	return n

## Ceiling lamps (model + light) in every unit and corridor, and a reflection probe for the level.
func _lights(n: Node3D, b: Dictionary, i: int, lv: Dictionary) -> void:
	var spots := []
	for uid in b.units:
		var u: Dictionary = city.units[uid]
		if int(u.level) != i and b.kind != "town": continue
		var r: Array = u.rect
		spots.append([Vector3((r[0] + r[2]) / 2.0, 0, (r[1] + r[3]) / 2.0), maxf(absf(r[2] - r[0]), absf(r[3] - r[1])), u.type == "penthouse"])
	if spots.is_empty() or b.kind == "apt":
		spots.append([Vector3(0, 0, -b.d / 2.0 + 1.6), b.w * 0.6, false])     # corridor / lobby / shop floor
	var casino: bool = b.get("extra", {}).get("shop", "") == "casino"
	if b.kind == "shop" or b.kind == "ware":
		if b.kind == "ware": spots.clear()
		spots.append([Vector3(-b.w / 4.0, 0, 0), b.w * 0.5, casino])
		spots.append([Vector3(b.w / 4.0, 0, 0), b.w * 0.5, casino])
	var top := float(lv.get("ch", 2.92)) - 0.02
	var k := 0
	for sp in spots:
		var p: Vector3 = sp[0]
		var fancy: bool = sp[2]
		var lamp := Props.instance("chandelier" if fancy else "ceiling_light")
		lamp.position = p + Vector3(0, top - (0.9 if fancy else 0.35), 0)
		n.add_child(lamp)
		var l := OmniLight3D.new()
		l.omni_range = clampf(float(sp[1]) * 0.9, 5.0, 14.0)
		l.omni_attenuation = 0.8
		l.light_energy = 1.5
		l.light_color = Color(1.0, 0.86, 0.68)
		l.position = p + Vector3(0, top - 0.45, 0)
		if top > 4.0: l.omni_range *= 1.25
		l.shadow_enabled = false     # omni shadows are too costly on phones
		l.light_specular = 0.6
		n.add_child(l)
		k += 1
	if OS.get_environment("TURF_LITE") != "": return
	var probe := ReflectionProbe.new()
	probe.size = Vector3(b.w, 3.0, b.d)
	probe.position = Vector3(0, 1.5, 0)
	probe.interior = true
	probe.update_mode = ReflectionProbe.UPDATE_ONCE
	probe.ambient_mode = ReflectionProbe.AMBIENT_COLOR
	probe.ambient_color = Color(0.32, 0.3, 0.27)
	probe.ambient_color_energy = 1.0
	probe.box_projection = true
	n.add_child(probe)

func _wall(n: Node3D, w: Dictionary, wall_mat := "plaster") -> void:
	var a := Vector2(w.a[0], w.a[1])
	var bb := Vector2(w.b[0], w.b[1])
	var horiz := absf(a.y - bb.y) < 0.01
	var h: float = w.h - 0.05
	var t: float = w.t
	var lo := minf(a.x, bb.x) if horiz else minf(a.y, bb.y)
	var hi := maxf(a.x, bb.x) if horiz else maxf(a.y, bb.y)
	var fixed := a.y if horiz else a.x
	var gaps: Array = w.doors.duplicate()
	gaps.sort()
	var segs := []
	var s := lo
	for g in gaps:
		segs.append([s, float(g) - 0.55])
		segs.append_array([])
		s = float(g) + 0.55
	segs.append([s, hi])
	var m := mat(wall_mat if w.mat == "plaster" else w.mat)
	for sg in segs:
		var L: float = sg[1] - sg[0]
		if L < 0.05: continue
		var mid: float = (sg[0] + sg[1]) / 2.0
		var c := Vector3(mid, h / 2.0, fixed) if horiz else Vector3(fixed, h / 2.0, mid)
		var size := Vector3(L, h, t) if horiz else Vector3(t, h, L)
		_box(n, c, size, m)
	for g in gaps:   # lintel
		var lh: float = h - 2.2
		var c := Vector3(float(g), 2.2 + lh / 2.0, fixed) if horiz else Vector3(fixed, 2.2 + lh / 2.0, float(g))
		var size := Vector3(1.1, lh, t) if horiz else Vector3(t, lh, 1.1)
		_box(n, c, size, m)

## Casino games, ATMs and lockers can be used directly.
func _prop_use(body: Node, m: String) -> void:
	var hud = Game.world.hud if Game.world else null
	if hud == null: return
	match m:
		"slot_machine": Usable.attach(body, "Play slots", "From $5 a spin", func(): Casino.open_slots(hud), "slot-machine")
		"roulette_table": Usable.attach(body, "Roulette", "European wheel", func(): Casino.open_roulette(hud), "rolling-dices")
		"blackjack_table": Usable.attach(body, "Blackjack", "Pays 3:2", func(): Casino.open_blackjack(hud), "poker-hand")
		"atm": Usable.attach(body, "ATM", "Deposit and withdraw", func(): hud.open_panel("bank"), "bank")
		"locker": Usable.attach(body, "Locker", "Store items safely", func(): hud.open_panel("locker"), "padlock")

func _spot(n: Node3D, b: Dictionary, i: int, s: Dictionary) -> void:
	var pos := Vector3(s.p[0], 0, s.p[1])
	match s.t:
		"elevator":
			var e := Elevator.new()
			n.add_child(e)
			e.setup(b, i)
			e.position = pos
			e.rotation.y = deg_to_rad(float(s.get("r", 0)))
		"stairs":
			_stairs(n, pos, Vector2(s.dir[0], s.dir[1]), float(s.len))
		"clerk", "stash", "bank", "duty", "jobs":
			var k := Counter.new()
			n.add_child(k)
			k.setup(b, s.t)
			k.position = pos
			k.rotation.y = deg_to_rad(float(s.get("r", 0)))

func _stairs(n: Node3D, pos: Vector3, dir: Vector2, length: float) -> void:
	var steps := 16
	var rise := 3.0 / steps
	var run := length / steps
	var d3 := Vector3(dir.x, 0, dir.y)
	var m := mat("wood")
	for k in steps:
		var c := pos + d3 * (run * (k + 0.5)) + Vector3(0, rise * (k + 0.5) - rise * 0.5, 0)
		var mi := MeshInstance3D.new()
		var bm := BoxMesh.new()
		bm.size = Vector3(1.6 if absf(dir.x) < 0.5 else run, rise * (k + 1), run if absf(dir.x) < 0.5 else 1.6)
		mi.mesh = bm
		mi.material_override = m
		mi.position = Vector3(c.x, rise * (k + 1) / 2.0, c.z)
		n.add_child(mi)
	# one ramp collider for smooth walking
	var sb := StaticBody3D.new()
	var cs := CollisionShape3D.new()
	var bs := BoxShape3D.new()
	var hyp := sqrt(length * length + 9.0)
	bs.size = Vector3(1.6, 0.1, hyp) if absf(dir.x) < 0.5 else Vector3(hyp, 0.1, 1.6)
	cs.shape = bs
	sb.add_child(cs)
	sb.position = pos + d3 * (length / 2.0) + Vector3(0, 1.5, 0)
	var ang := atan2(3.0, length)
	if absf(dir.x) < 0.5: sb.rotation.x = ang * (1.0 if dir.y < 0 else -1.0)
	else: sb.rotation.z = ang * (-1.0 if dir.x < 0 else 1.0)
	n.add_child(sb)

# --- placed items --------------------------------------------------------------------------------------
func _build_placed(n: Node3D, uid: String, b: Dictionary, i: int) -> void:
	var old := n.get_node_or_null("placed_" + uid)
	if old: old.free()
	if not Game.claims.has(uid): return
	var holder := Node3D.new()
	holder.name = "placed_" + uid
	n.add_child(holder)
	for it in Game.claims[uid].get("pl", []):
		if b.kind == "town" and absf(float(it.y) - float(b.levels[i].y)) > 1.5 and int(city.units[uid].level) != i: continue
		if b.kind == "town" and i == 0 and float(it.y) > 1.5: continue
		if b.kind == "town" and i == 1 and float(it.y) < 1.5: continue
		var p := Placed.new()
		holder.add_child(p)
		p.setup(uid, it)
		p.position = Vector3(it.x, float(it.y) - float(b.levels[i].y), it.z)
		p.rotation.y = float(it.r)

func _on_claim(uid: String) -> void:
	var u: Dictionary = city.units.get(uid, {})
	if u.is_empty(): return
	var key := "%s:%d" % [u.b, int(u.level)]
	var b: Dictionary = city.buildings[u.b]
	for k in levels:
		if k.begins_with(u.b + ":"):
			_build_placed(levels[k], uid, b, int(k.split(":")[1]))
