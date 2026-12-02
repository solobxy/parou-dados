extends Node3D
## Pedestrians walking the sidewalks around the player. Each one can be offered a bag (street deal).
## Client-side only; the server decides the deal.

const MAX := 14
const RADIUS := 70.0
const SKINS := ["humanMaleA", "humanFemaleA", "skaterMaleA", "skaterFemaleA", "survivorMaleB", "survivorFemaleA", "criminalMaleA"]
var people: Array = []
var _t := 0.0
var _serial := 0

class Ped:
	extends Node3D
	var av: Avatar
	var path: Array = []      # corners of the sidewalk loop
	var seg := 0
	var speed := 1.3
	var nid := ""
	var stop := 0.0
	var mood := ""
	var body: StaticBody3D
	func setup(skin: String, loop: Array, start: int, id: String) -> void:
		nid = id
		av = Avatar.new(skin)
		add_child(av)
		Blob.under(self, Vector2(0.95, 0.95))
		av.play("walk")
		path = loop
		seg = start
		speed = randf_range(1.1, 1.5)
		position = Vector3(path[seg].x, 0, path[seg].y)
		body = StaticBody3D.new()
		body.collision_layer = 8
		body.set_meta("npc", self)
		var cs := CollisionShape3D.new()
		var cap := CapsuleShape3D.new()
		cap.radius = 0.3
		cap.height = 1.8
		cs.shape = cap
		cs.position.y = 0.9
		body.add_child(cs)
		add_child(body)
		Usable.attach(body, "Talk", "", _use)
	func _process(d: float) -> void:
		if stop > 0:
			stop -= d
			if stop <= 0: av.play("walk")
			return
		var tgt: Vector2 = path[(seg + 1) % path.size()]
		var p2 := Vector2(position.x, position.z)
		var to := tgt - p2
		if to.length() < 0.3:
			seg = (seg + 1) % path.size()
			return
		var step := to.normalized() * speed * d
		position += Vector3(step.x, 0, step.y)
		rotation.y = lerp_angle(rotation.y, atan2(to.x, to.y), d * 6.0)
	func prompt() -> Dictionary:
		var bag := best_bag()
		if mood == "bought": return {"text": "Customer", "sub": "Already bought"}
		if bag == "": return {"text": "Pedestrian", "sub": "Get something to sell first"}
		return {"text": "Offer " + Game.item(bag).name, "sub": "They might bite — or call the cops", "warn": true}
	func best_bag() -> String:
		var best := ""
		var price := 0
		for k in Game.me.get("inv", {}):
			var it: Dictionary = Game.item(k)
			if it.has("street") and int(it.street[1]) > price:
				best = k
				price = int(it.street[1])
		return best
	func _use() -> void:
		var bag := best_bag()
		if bag == "" or mood == "bought": return
		stop = 6.0
		face(Game.world.player.global_position)
		av.play("talk")
		Net.act("deal", {"npc": nid, "k": bag}, func(r):
			if r.ok:
				mood = "bought"
				Sfx.cash()
				Game.world.hud.toast("Sold %d × %s for %s" % [int(r.n), Game.item(bag).name, Game.money(int(r.n) * int(r.each))], "good")
				av.one_shot("yes", "idle")
				if r.get("snitched", false):
					stop = 9.0
					get_tree().create_timer(1.6).timeout.connect(func(): av.play("phone"))
			else:
				Game.world.reply_toast(r)
				av.one_shot("no", "idle"))
	func face(p: Vector3) -> void:
		var to := p - global_position
		rotation.y = atan2(to.x, to.z)
	func shoved(from: Vector3) -> void:
		stop = 2.5
		face(from)
		av.one_shot("knockback", "idle")

func _process(d: float) -> void:
	_t -= d
	if _t > 0: return
	_t = 1.0
	var pl: Player = Game.world.player
	if pl == null: return
	var pp := pl.global_position
	# people who fell behind are moved to a new sidewalk near the player (no new models → no hitches)
	for p in people:
		if p.global_position.distance_to(pp) > RADIUS + 15: _spawn_near(pp, p)
	var tries := 0
	while people.size() < MAX and tries < 6:
		tries += 1
		_spawn_near(pp)

func _spawn_near(pp: Vector3, reuse: Ped = null) -> void:
	var city: City = Game.city
	var cand := []
	for bl in city.data.blocks:
		var r: Array = bl.rect
		var c := Vector2((r[0] + r[2]) / 2.0, (r[1] + r[3]) / 2.0)
		if c.distance_to(Vector2(pp.x, pp.z)) < RADIUS: cand.append(bl)
	if cand.is_empty(): return
	var bl: Dictionary = cand[randi() % cand.size()]
	var r: Array = bl.rect
	var o := 1.4
	var loop := [Vector2(r[0] - o, r[1] - o), Vector2(r[2] + o, r[1] - o), Vector2(r[2] + o, r[3] + o), Vector2(r[0] - o, r[3] + o)]
	if randf() < 0.5: loop.reverse()
	var start := randi() % 4
	var a: Vector2 = loop[start]
	var b2: Vector2 = loop[(start + 1) % 4]
	var t := randf()
	var pos := a.lerp(b2, t)
	if pos.distance_to(Vector2(pp.x, pp.z)) < 12.0: return     # don't pop in right next to the player
	_serial += 1
	if reuse:
		reuse.path = loop
		reuse.seg = start
		reuse.mood = ""
		reuse.stop = 0.0
		reuse.nid = "n%d_%d" % [Time.get_ticks_msec() % 100000, _serial]
		reuse.position = Vector3(pos.x, 0, pos.y)
		reuse.av.play("walk")
		return
	var ped := Ped.new()
	add_child(ped)
	ped.setup(SKINS[randi() % SKINS.size()], loop, start, "n%d_%d" % [Time.get_ticks_msec() % 100000, _serial])
	ped.position = Vector3(pos.x, 0, pos.y)
	people.append(ped)
