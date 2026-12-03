extends Node3D
## Pedestrians walking the sidewalks around the player. Each one can be offered a bag (street deal).
## Client-side only; the server decides the deal.

const MAX := 14
const RADIUS := 70.0
const LOOKS := 16       # distinct pedestrian looks (each is one cached mesh)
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
	var hp := 30
	var down := 0.0          # knocked out: lies there, can be searched once
	var flee := 0.0          # running away from the player
	var flee_from := Vector3.ZERO
	var searched := false
	var picked := false
	func setup(skin, loop: Array, start: int, id: String) -> void:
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
		# the prompt follows what you can do with them: sell, pick a pocket, search them when they're down
		Usable.attach(body, "Talk", "", _use).prompt_cb = prompt
	func _process(d: float) -> void:
		if down > 0:
			down -= d
			if down <= 0:
				av.one_shot("get_up", "sprint")
				flee = 6.0
				hp = 30
			return
		if flee > 0:
			flee -= d
			var away := global_position - flee_from
			away.y = 0
			if away.length() < 0.1: away = Vector3.FORWARD
			away = away.normalized()
			position += away * 4.6 * d
			rotation.y = lerp_angle(rotation.y, atan2(away.x, away.z), d * 8.0)
			if flee <= 0: av.play("walk")
			return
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
	## Crouched, close, behind them: their wallet is in reach.
	func can_pick() -> bool:
		var pl: Player = Game.world.player
		if pl == null or not pl.crouch or down > 0 or flee > 0 or picked: return false
		var to := pl.global_position - global_position
		to.y = 0
		if to.length() > 2.2: return false
		var fwd := global_transform.basis.z
		fwd.y = 0
		return to.normalized().dot(fwd.normalized()) < -0.25
	func prompt() -> Dictionary:
		if down > 0: return {"text": "Search pockets" if not searched else "Out cold", "sub": "Mugging is a crime" if not searched else "Nothing left", "warn": true}
		if can_pick(): return {"text": "Pickpocket", "sub": "Stay behind them · they might notice", "warn": true}
		var bag := best_bag()
		if mood == "bought": return {"text": "Customer", "sub": "Already bought"}
		if bag == "": return {"text": "Pedestrian", "sub": "Crouch behind them to pick a pocket"}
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
		if can_pick():
			var pl: Player = Game.world.player
			pl.channel(1.3, "Lifting the wallet", func():
				if global_position.distance_to(pl.global_position) > 2.8:
					Game.world.hud.toast("They walked off", "info")
					return
				picked = true
				Net.act("pickpocket", {"npc": nid}, func(r):
					if not r.ok:
						Game.world.reply_toast(r)
						return
					if r.get("caught", false):
						Game.world.hud.toast("They noticed you!", "bad")
						flee_from = pl.global_position
						flee = 6.0
						av.play("sprint")
						return
					Sfx.cash()
					var parts := [Game.money(int(r.cash))]
					for k in r.get("got", {}): parts.append(Game.item(k).name)
					Game.world.hud.toast("Lifted " + ", ".join(parts), "good")), "kneel_fix")
			return
		if down > 0:
			if searched: return
			searched = true
			Game.world.player.do_anim("kneel_fix")
			Net.act("mug", {"npc": nid}, func(r):
				if r.ok:
					Sfx.cash()
					Game.world.hud.toast("Took %s" % Game.money(int(r.got)), "good")
				else: Game.world.reply_toast(r))
			return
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
		hurt(from, 0)
	## Hit by the player: staggers, runs away, goes down when hurt enough (then can be searched once).
	func hurt(from: Vector3, dmg: int) -> void:
		if down > 0: return
		hp -= dmg
		face(from)
		flee_from = from
		Sfx.at("dropLeather", global_position + Vector3(0, 1.3, 0), 0.0, randf_range(0.65, 0.85))
		if hp <= 0:
			down = 9.0
			stop = 0.0
			flee = 0.0
			searched = false
			av.play("death", 1.0, 0.1)
			return
		stop = 0.0
		flee = 0.0
		av.one_shot("knockback" if dmg > 0 else "hit", "sprint")
		get_tree().create_timer(0.7).timeout.connect(func():
			if down <= 0: flee = 7.0)

func _process(d: float) -> void:
	_t -= d
	if _t > 0: return
	_t = 1.0
	var pl: Player = Game.world.player
	if pl == null: return
	var pp := pl.global_position
	# people who fell behind are moved to a new sidewalk near the player (no new models → no hitches)
	var inside: bool = Game.world.indoors
	for p in people:
		if p.global_position.distance_to(pp) > RADIUS + 15: _spawn_near(pp, p)
		# indoors only the street right outside shows through doors and windows: don't draw the rest
		p.visible = not inside or p.global_position.distance_to(pp) < 20.0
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
		reuse.down = 0.0
		reuse.flee = 0.0
		reuse.hp = 30
		reuse.searched = false
		reuse.picked = false
		reuse.nid = "n%d_%d" % [Time.get_ticks_msec() % 100000, _serial]
		reuse.position = Vector3(pos.x, 0, pos.y)
		reuse.av.play("walk")
		return
	var ped := Ped.new()
	add_child(ped)
	ped.setup(("npcFemale_%d" if randf() < 0.45 else "npcMale_%d") % (randi() % (LOOKS / 2)), loop, start, "n%d_%d" % [Time.get_ticks_msec() % 100000, _serial])
	ped.position = Vector3(pos.x, 0, pos.y)
	people.append(ped)
