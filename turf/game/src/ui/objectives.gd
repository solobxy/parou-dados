class_name Objectives
extends Node
## First hours in Port Calder: one clear next step at a time, with a beam in the world and an arrow on screen.
## Steps tick off from what the server already tells us (achievements, pockets, bank, wardrobe).

const K = preload("res://src/ui/kit.gd")

const STEPS := [
	{"id": "claim", "t": "Get a place of your own", "s": "Follow the beam to a free door nearby and claim it."},
	{"id": "grow", "t": "Buy a pot and seeds", "s": "Green Thumb Supply sells what you need to start growing."},
	{"id": "plant", "t": "Plant, water, harvest", "s": "Place the pot at home, plant, water, come back when it's ripe."},
	{"id": "deal", "t": "Sell on the street", "s": "Bag the buds at home, then offer a bag to a pedestrian."},
	{"id": "bank", "t": "Keep your money safe", "s": "Cash drops when you go down. Deposit it at the bank."},
	{"id": "style", "t": "Get a new look", "s": "Threadline: hoodies, caps, chains, camo and more."},
	{"id": "crew", "t": "Start or join a crew", "s": "Phone → Crew. A crew can take blocks and share a bank."},
	{"id": "turf", "t": "Take a block", "s": "Stand on a block with your crew until it's yours."},
]

var hud
var box: PanelContainer
var title_l: Label
var sub_l: Label
var dist_l: Label
var arrow: TextureRect
var beam: Node3D
var cur := ""
var target = null        # Vector3 or null
var _t := 0.0
var _tap := -10000
var claim_unit := {}      # the place the beam points at

func setup(h) -> void:
	hud = h
	box = PanelContainer.new()
	box.add_theme_stylebox_override("panel", K.panel_style(0.72, 6))
	box.position = Vector2(28, 132)
	box.custom_minimum_size = Vector2(430, 0)
	box.mouse_filter = Control.MOUSE_FILTER_STOP
	h.root.add_child(box)
	var row := K.hbox(12)
	box.add_child(row)
	arrow = TextureRect.new()
	arrow.texture = K.icon("plain-arrow")
	arrow.custom_minimum_size = Vector2(40, 40)
	arrow.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	arrow.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	arrow.pivot_offset = Vector2(20, 20)
	arrow.modulate = K.ORANGE
	row.add_child(arrow)
	var col := K.vbox(2)
	col.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	row.add_child(col)
	var top := K.hbox(10)
	col.add_child(top)
	title_l = K.label("", 22, K.TXT, K.f_head)
	top.add_child(title_l)
	dist_l = K.tag("", 18, K.ORANGE)
	top.add_child(dist_l)
	sub_l = K.label("", 18, K.TXT2)
	sub_l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	sub_l.custom_minimum_size.x = 360
	col.add_child(sub_l)
	box.gui_input.connect(func(e):
		if e is InputEventMouseButton and e.pressed and e.button_index == MOUSE_BUTTON_LEFT:
			# a stray tap shouldn't lose a new player their guide: tap twice to hide (back from Settings)
			var t := Time.get_ticks_msec()
			if t - _tap > 3000:
				_tap = t
				hud.toast("Tap again to hide the tips", "info")
				return
			Game.settings.tips = 0
			Game.save_cfg()
			hud.toast("Tips hidden. Turn them back on in Settings.", "ok"))
	beam = _make_beam()

func _make_beam() -> Node3D:
	var n := Node3D.new()
	var mi := MeshInstance3D.new()
	var cm := CylinderMesh.new()
	cm.top_radius = 0.18
	cm.bottom_radius = 0.18
	cm.height = 40.0
	cm.radial_segments = 8
	cm.rings = 1
	mi.mesh = cm
	mi.position.y = 20.0
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.albedo_color = Color(K.ORANGE.r, K.ORANGE.g, K.ORANGE.b, 0.38)
	m.cull_mode = BaseMaterial3D.CULL_DISABLED
	mi.material_override = m
	n.add_child(mi)
	var ring := MeshInstance3D.new()
	var tm := TorusMesh.new()
	tm.inner_radius = 0.55
	tm.outer_radius = 0.75
	ring.mesh = tm
	ring.position.y = 0.06
	ring.material_override = m
	ring.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	n.add_child(ring)
	n.visible = false
	return n

func _ach(k: String) -> bool:
	return k in Game.me.get("ach", [])

func _owns_place() -> String:
	for uid in Game.claims:
		if Game.claim_owner_is_me(uid): return uid
	return ""

func _done(id: String) -> bool:
	match id:
		"claim": return _ach("first_claim") or _owns_place() != ""
		"grow": return _ach("first_harvest") or Game.inv_count("pot") > 0 or Game.inv_count("seed_og") > 0 or not _my_pot().is_empty()
		"plant": return _ach("first_harvest")
		"deal": return _ach("first_deal")
		"bank": return int(Game.me.get("bank", 0)) > 0
		"style": return not (Game.me.get("wd", {}) as Dictionary).is_empty()
		"crew": return _ach("crew") or Game.my_gang() != ""
		"turf": return _ach("turf")
	return true

func _shop(kind: String):
	var best = null
	var bd := INF
	var pp: Vector3 = Game.world.player.global_position
	for b in Game.city.data.buildings:
		if str(b.get("extra", {}).get("shop", "")) != kind: continue
		var p := Vector3(float(b.x), 0, float(b.z))
		var d := p.distance_to(pp)
		if d < bd:
			bd = d
			best = p
	return best

func _target(id: String):
	var pp: Vector3 = Game.world.player.global_position
	match id:
		"claim":
			# the nearest free place you can afford, preferring doors at street level (no stairs to find)
			var best = null
			var bd := INF
			claim_unit = {}
			for u in Game.city.data.units:
				if Game.claims.has(u.id) or not u.has("wpos") or int(u.get("price", 0)) > maxi(400, int(Game.me.get("cash", 0))): continue
				var p := Vector3(u.wpos[0], u.wpos[1], u.wpos[2])
				var d := Vector2(p.x - pp.x, p.z - pp.z).length() + (25.0 if p.y > 1.0 else 0.0)
				if d < bd:
					bd = d
					best = p
					claim_unit = u
			return best
		"grow": return _shop("growshop")
		"plant":
			var uid := _owns_place()
			if uid != "" and Game.city.units.has(uid) and Game.city.units[uid].has("wpos"):
				var w: Array = Game.city.units[uid].wpos
				return Vector3(w[0], 0, w[2])
			return null
		"bank": return _shop("bank")
		"style": return _shop("clothing")
	return null

## My first pot and its plant: {"u": unit id, "g": growth or null} or {} when none is placed.
func _my_pot() -> Dictionary:
	for uid in Game.claims:
		if not Game.claim_owner_is_me(uid): continue
		for it in (Game.claims[uid] as Dictionary).get("pl", []):
			if it.get("k", "") == "pot":
				var g = it.get("g")
				return {"u": uid, "g": g if g is Dictionary else null}
	return {}

func _home():
	var uid := _owns_place()
	if uid != "" and Game.city.units.has(uid) and Game.city.units[uid].has("wpos"):
		var w: Array = Game.city.units[uid].wpos
		return Vector3(w[0], 0, w[2])
	return null

func _bags() -> int:
	var n := 0
	for k in Game.me.get("inv", {}):
		if Game.item(k).has("street"): n += int(Game.me.inv[k])
	return n

func _buds() -> int:
	var n := 0
	for k in Game.me.get("inv", {}):
		if Game.item(k).has("bag"): n += int(Game.me.inv[k])
	return n

## What to do right now: [id, title, line, target]. Live state (pockets, the plant, level) picks the line,
## so the card always says the very next thing to do.
func _compose() -> Array:
	# the police are after you: that comes first
	var pol = Game.me.get("pol")
	if pol is Dictionary and int(pol.get("lost", 0)) == 0 and int(Game.me.get("jail", 0)) <= 0:
		var lv := int(pol.get("lvl", 1))
		var how := "Break their line of sight for a few seconds, or get inside a building and wait them out."
		if lv >= 2: how += " Running in the open gets you tased."
		if lv >= 3: how += " They shoot now."
		return ["police", "Lose the police", how, null]
	var job = Game.me.get("job")
	if job is Dictionary and job.has("to"):
		return ["job", "Deliver the package", "Follow the beam to %s. It's delivered when you get there." % str(job.get("label", "the address")).split(" · ")[0], Vector3(job.to[0], 0, job.to[1])]
	for st in STEPS:
		var id: String = st.id
		if _done(id): continue
		var t: String = st.t
		var line: String = st.s
		var tg = _target(id)
		match id:
			"claim":
				var pp: Vector3 = Game.world.player.global_position
				if not claim_unit.is_empty():
					line = "A free %s for %s: follow the beam and claim the door." % [str(claim_unit.type), Game.money(int(claim_unit.price))]
					var fl := roundi(float(claim_unit.wpos[1]) / 3.0)
					if fl > 0: line += " It's on floor %d: take the stairs." % fl
				if tg != null and Vector2((tg as Vector3).x - pp.x, (tg as Vector3).z - pp.z).length() < 7.0 and absf((tg as Vector3).y - pp.y) < 2.0:
					line = "Look at the door and tap CLAIM. It's yours while you play."
			"grow":
				line = "Green Thumb Supply: a pot ($30), OG Kush seeds ($35) and zip baggies ($2) to sell later."
			"plant":
				var pot := _my_pot()
				var g = pot.get("g")
				if pot.is_empty():
					line = "At home, tap the pot in your bar and press Place." if Game.inv_count("pot") > 0 else "Buy a pot at Green Thumb Supply."
					if Game.inv_count("pot") == 0: tg = _shop("growshop")
				elif g == null:
					line = "Look at the pot and tap PLANT." if Game.inv_count("seed_og") + Game.inv_count("seed_haze") + Game.inv_count("seed_ghost") > 0 else "You need seeds: Green Thumb Supply."
				elif g.get("ready", false):
					t = "Harvest time"
					line = "It's ripe! Look at the pot and tap HARVEST."
				elif float(g.get("water", 1.0)) <= 0.05:
					t = "Your plant is dry"
					line = "It stopped growing. Go home, look at it and tap WATER."
				else:
					t = "Growing · %d%%" % int(float(g.get("prog", 0.0)) * 100.0)
					line = "Water it when it dries. Meanwhile: courier jobs pay $40–90 at the City Job Center."
					tg = _shop("jobs")
			"deal":
				if _bags() > 0:
					line = "Look at a pedestrian and offer a bag. Fewer cops around at night."
					tg = null
				elif _buds() > 0 and Game.inv_count("baggies") == 0:
					line = "You need zip baggies ($2) from Green Thumb Supply."
					tg = _shop("growshop")
				elif _buds() > 0:
					line = "Go home and tap the buds in your bar to bag them."
					tg = _home()
			"bank":
				line = "You have %s on you and lose it if you go down. Deposit it at the bank." % Game.money(int(Game.me.get("cash", 0)))
			"crew":
				if Game.level() < 5 and Game.my_gang() == "":
					var c := _contract()
					if not c.is_empty():
						return ["crew", "Reach level 5 · %s" % c[0], "Crews unlock at level 5 (you're %d). Today: %s" % [Game.level(), c[1]], c[2]]
					t = "Reach level 5"
					line = "You're level %d. Deliver packages, grow and sell for XP, then start or join a crew." % Game.level()
					tg = _shop("jobs")
		return [id, t, line, tg]
	# tutorial done: today's contracts keep a next goal on the card
	var c2 := _contract()
	if not c2.is_empty(): return ["contract", "Contract · " + c2[0], c2[1], c2[2]]
	return ["", "", "", null]

const CONTRACT_AT := {"deliveries": "jobs", "banked": "bank", "bets": "casino"}
## The next unfinished contract: [progress, line, target] or [].
func _contract() -> Array:
	for x in Game.me.get("daily", {}).get("list", []):
		if x.get("done", false): continue
		var n := int(x.n)
		var have := mini(int(x.get("have", 0)), n)
		var prog := ("%d/%d" % [have, n]) if str(x.k) != "banked" else ("%s/%s" % [Game.money(have), Game.money(n)])
		var tg = null
		if CONTRACT_AT.has(str(x.k)): tg = _shop(CONTRACT_AT[str(x.k)])
		elif str(x.k) in ["harvests", "crafted"]: tg = _home()
		return [prog, "%s for %s. Phone → Today." % [str(x.t), Game.money(int(x.pay))], tg]
	return []

func _process(d: float) -> void:
	if hud == null or Game.world == null or Game.world.player == null: return
	var on := int(Game.settings.get("tips", 1)) == 1
	_t -= d
	if _t <= 0.0:
		_t = 1.0
		cur = ""
		target = null
		if on:
			var c := _compose()
			cur = c[0]
			title_l.text = c[1]
			sub_l.text = c[2]
			target = c[3]
		if beam.get_parent() == null and Game.world: Game.world.add_child(beam)
	box.visible = on and cur != "" and hud.sheet == null
	var ppos: Vector3 = Game.world.player.global_position
	beam.visible = box.visible and target != null and Vector2((target as Vector3).x - ppos.x, (target as Vector3).z - ppos.z).length() > 7.0
	if target != null and box.visible:
		var pp: Vector3 = Game.world.player.global_position
		var to: Vector3 = target - pp
		beam.global_position = target
		dist_l.text = "%d m" % int(Vector2(to.x, to.z).length())
		# arrow: direction relative to where the camera looks (up = straight ahead)
		var cam := get_viewport().get_camera_3d()
		if cam:
			var fwd := -cam.global_basis.z
			var a := atan2(to.x, to.z) - atan2(fwd.x, fwd.z)
			arrow.rotation = PI - a     # the icon points down
		arrow.visible = true
	else:
		dist_l.text = ""
		arrow.visible = false
