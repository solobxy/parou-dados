extends Node3D
## Ambient traffic near the player. Cars keep to the right-hand lane of the road grid, take smooth
## curves at junctions, slow down and stop for people and cars ahead. Client-side only.

const MAX_BY_QUALITY := [3, 6, 9]
const RADIUS := 130.0
const LANE := 3.0
const R := 7.0                      # turn radius (distance from junction where the curve starts)
const Y := -0.15                    # road surface
const KINDS := ["sedan", "hatchback", "suv", "pickup", "sedan", "muscle", "taxi", "van"]
const SKINS := ["humanMaleA", "humanFemaleA", "survivorMaleB", "survivorFemaleA", "skaterMaleA"]
var xs: Array = []
var zs: Array = []
var cars: Array = []
var _t := 0.0

class Bot:
	var car: Car
	var from: Vector2i
	var to: Vector2i
	var nxt: Vector2i
	var s := 0.0                    # distance along the current segment
	var turning := false
	var u := 0.0
	var p0: Vector3
	var c: Vector3
	var p2: Vector3
	var turn_len := 1.0
	var speed := 9.0
	var cur := 0.0
	var stuck := 0.0
	var pos: Vector3
	var fwd: Vector3

func _ready() -> void:
	for r in Game.city.data.roads:
		if absf(float(r.a[0]) - float(r.b[0])) < 0.1: xs.append(float(r.a[0]))
		else: zs.append(float(r.a[1]))
	xs.sort()
	zs.sort()

func _j(v: Vector2i) -> Vector3:
	return Vector3(xs[v.x], Y, zs[v.y])

func _neighbours(v: Vector2i) -> Array:
	var out := []
	for dv in [Vector2i(1, 0), Vector2i(-1, 0), Vector2i(0, 1), Vector2i(0, -1)]:
		var n: Vector2i = v + dv
		if n.x >= 0 and n.y >= 0 and n.x < xs.size() and n.y < zs.size(): out.append(n)
	return out

func _process(d: float) -> void:
	var pl: Player = Game.world.player
	if pl == null or xs.size() < 2 or zs.size() < 2: return
	_t -= d
	if _t <= 0:
		_t = 1.2
		var cap: int = MAX_BY_QUALITY[clampi(int(Game.settings.get("quality", 1)), 0, 2)]
		for b in cars.duplicate():
			if b.car.global_position.distance_to(pl.global_position) > RADIUS + 30 or cars.size() > cap:
				b.car.queue_free()
				cars.erase(b)
		if cars.size() < cap: _spawn(pl.global_position)
	for b in cars: _drive(b, d)

func _spawn(p: Vector3) -> void:
	for tries in 10:
		var a := Vector2i(randi() % xs.size(), randi() % zs.size())
		var nb := _neighbours(a)
		var bb: Vector2i = nb[randi() % nb.size()]
		var seg := _j(a).distance_to(_j(bb))
		var s := randf_range(R, seg - R)
		var dir := (_j(bb) - _j(a)).normalized()
		var at := _j(a) + dir * s + dir.cross(Vector3.UP) * LANE
		var dist := at.distance_to(p)
		if dist > RADIUS or dist < 40.0: continue
		var clear := true
		for o in cars:
			if o.pos.distance_to(at) < 14.0: clear = false
		if not clear: continue
		var bot := Bot.new()
		bot.car = Car.new()
		Game.world.vehicles.add_child(bot.car)
		bot.car.setup(KINDS[randi() % KINDS.size()], true)
		bot.car.set_driver(SKINS[randi() % SKINS.size()])
		bot.car.engine.volume_db = -18.0
		bot.car.engine.max_distance = 35.0
		bot.car.engine.play()
		bot.from = a
		bot.to = bb
		bot.s = s
		bot.speed = randf_range(8.0, 11.5)
		bot.cur = bot.speed
		cars.append(bot)
		_drive(bot, 0.0)
		bot.car.global_transform = bot.car._to
		bot.car._last_pos = bot.car.global_position
		return

func _start_turn(b: Bot) -> void:
	var opts := _neighbours(b.to)
	if opts.size() > 1: opts.erase(b.from)
	b.nxt = opts[randi() % opts.size()]
	var j := _j(b.to)
	var d1 := (j - _j(b.from)).normalized()
	var d2 := (_j(b.nxt) - j).normalized()
	var r1 := d1.cross(Vector3.UP)
	var r2 := d2.cross(Vector3.UP)
	b.p0 = j - d1 * R + r1 * LANE
	b.p2 = j + d2 * R + r2 * LANE
	var straight := d1.dot(d2) > 0.9
	b.c = (b.p0 + b.p2) * 0.5 if straight else (j + r1 * LANE + r2 * LANE if d1.dot(d2) > -0.9 else j)
	b.turn_len = maxf(2.0, (b.p0.distance_to(b.c) + b.c.distance_to(b.p2)) * 0.85)
	b.turning = true
	b.u = 0.0

func _drive(b: Bot, d: float) -> void:
	# obstacle check along the current heading (people, players, other cars)
	if d > 0.0 and b.fwd != Vector3.ZERO:
		var want := b.speed * (0.6 if b.turning else 1.0)
		var eye := b.pos + Vector3(0, 0.9, 0)
		var q := PhysicsRayQueryParameters3D.create(eye + b.fwd * 2.7, eye + b.fwd * (6.0 + b.cur * 0.9), 4 | 8 | 16 | (32 if b.stuck < 5.0 else 0))
		q.exclude = [b.car.get_rid()]
		if not get_world_3d().direct_space_state.intersect_ray(q).is_empty(): want = 0.0
		b.stuck = b.stuck + d if want == 0.0 else maxf(0.0, b.stuck - d * 2.0)
		if b.stuck > 7.0: b.stuck = 0.0
		b.cur = move_toward(b.cur, want, d * (10.0 if want < b.cur else 3.5))
	var step := b.cur * d
	if not b.turning:
		var seg := _j(b.from).distance_to(_j(b.to))
		b.s += step
		if b.s >= seg - R:
			_start_turn(b)
	else:
		b.u += step / b.turn_len
		if b.u >= 1.0:
			b.from = b.to
			b.to = b.nxt
			b.s = R + (b.u - 1.0) * b.turn_len
			b.turning = false
	if b.turning:
		var u := b.u
		b.pos = b.p0.lerp(b.c, u).lerp(b.c.lerp(b.p2, u), u)
		var tg := (b.c - b.p0) * (1.0 - u) + (b.p2 - b.c) * u
		if tg.length() > 0.01: b.fwd = tg.normalized()
	else:
		var a := _j(b.from)
		b.fwd = (_j(b.to) - a).normalized()
		b.pos = a + b.fwd * b.s + b.fwd.cross(Vector3.UP) * LANE
	b.car._to = Transform3D(Basis.looking_at(-b.fwd, Vector3.UP), b.pos)

func clear() -> void:
	for b in cars: b.car.queue_free()
	cars.clear()
