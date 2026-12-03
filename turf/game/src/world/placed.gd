class_name Placed
extends Node3D
## Something a player placed inside a claimed unit: grow pot (with a living plant), grow lamp, crypto miner
## (with a live screen), safe, furniture.

var uid := ""
var data: Dictionary
var plant: Node3D
var screen: SubViewport
var screen_ui: Control
var _hum: AudioStreamPlayer3D
var _sway := randf() * TAU
static var _seen := {}       # placed ids already shown once (only new ones pop in)
static var _scale := {}      # pot id -> last plant scale, so growth animates instead of jumping

func setup(u: String, it: Dictionary) -> void:
	uid = u
	data = it
	add_to_group("interact")
	var model: String = Game.item(it.k).get("model", it.k)
	var body := Props.solid(model)
	body.set_meta("interact", self)
	add_child(body)
	Blob.for_prop(self, model)
	if not _seen.has(it.id):
		_seen[it.id] = true
		body.scale = Vector3(0.75, 0.75, 0.75)
		create_tween().tween_property(body, "scale", Vector3.ONE, UIW.dur(0.35)).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	if it.k == "pot": _setup_plant()
	elif Game.item(it.k).has("hash"): _setup_miner(model)
	elif it.k == "grow_lamp":
		var l := OmniLight3D.new()
		l.light_color = Color(0.95, 0.55, 1.0)
		l.light_energy = 1.4
		l.omni_range = 2.4
		l.position = Vector3(0, 1.7, 0)
		add_child(l)

func _setup_plant() -> void:
	var g = data.get("g")
	if g == null or typeof(g) != TYPE_DICTIONARY: return
	var ready: bool = g.get("ready", false)
	var prog: float = clampf(float(g.get("prog", 0.0)), 0.0, 1.0)
	plant = Props.instance("weed_plant_ready" if ready and Props.has("weed_plant_ready") else "weed_plant")
	var s := lerpf(0.12, 1.0, ease(prog, 0.6))
	var was: float = _scale.get(data.id, s)
	plant.scale = Vector3.ONE * was
	_scale[data.id] = s
	plant.position.y = 0.36   # soil level in the pot
	add_child(plant)
	if absf(was - s) > 0.001:
		create_tween().tween_property(plant, "scale", Vector3.ONE * s, UIW.dur(1.2)).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	set_process(true)
	if float(g.get("water", 0)) <= 0.0 and not ready:
		# thirsty plants droop a little and lose colour
		plant.rotation.z = 0.12

func _setup_miner(model: String) -> void:
	screen = SubViewport.new()
	screen.size = Vector2i(256, 160)
	screen.render_target_update_mode = SubViewport.UPDATE_WHEN_VISIBLE
	screen.transparent_bg = false
	add_child(screen)
	screen_ui = MinerScreen.new()
	screen_ui.size = Vector2(256, 160)
	screen_ui.set("item", data)
	screen.add_child(screen_ui)
	var quad := MeshInstance3D.new()
	var qm := QuadMesh.new()
	var spec: Array = MinerScreen.SCREEN.get(model, [Vector3(0, 0.6, 0.26), Vector2(0.24, 0.15)])
	qm.size = spec[1]
	quad.mesh = qm
	quad.position = spec[0]
	var m := StandardMaterial3D.new()
	m.albedo_texture = screen.get_texture()
	m.emission_enabled = true
	m.emission_texture = screen.get_texture()
	m.emission_energy_multiplier = 0.9
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	quad.material_override = m
	add_child(quad)
	_hum = AudioStreamPlayer3D.new()
	_hum.stream = Sfx.stream("miner_hum")
	_hum.volume_db = -14.0
	_hum.max_distance = 9.0
	_hum.autoplay = true
	add_child(_hum)
	_hum.finished.connect(_hum.play)

func _ready() -> void:
	set_process(plant != null)

## Plants sway gently (thirsty ones droop more and move less).
func _process(d: float) -> void:
	if plant == null: return
	_sway += d
	var g: Dictionary = data.g
	var droop := 0.12 if float(g.get("water", 1)) <= 0.0 and not g.get("ready", false) else 0.0
	plant.rotation.z = droop + sin(_sway * 1.3) * 0.025
	plant.rotation.x = sin(_sway * 0.9 + 1.1) * 0.02

func mine() -> bool: return Game.claim_owner_is_me(uid)

func prompt() -> Dictionary:
	var d: Dictionary = Game.item(data.k)
	var mine := mine()
	var opening := Game.claims.has(uid) and int(Game.claims[uid].get("open", 0)) > 0
	if data.k == "pot":
		var g = data.get("g")
		if g == null or typeof(g) != TYPE_DICTIONARY:
			return {"text": "Plant", "sub": "Empty pot", "actions": ["plant", "pickup"]} if mine else {"text": "Empty pot", "sub": ""}
		var nm: String = Game.item(g.seed).name.replace(" Seeds", "")
		if g.get("ready", false):
			return {"text": "Harvest", "sub": nm + " · ready", "actions": ["harvest"]} if (mine or opening) else {"text": nm, "sub": "Ready"}
		var pct := int(float(g.prog) * 100.0)
		var thirsty := float(g.get("water", 0)) <= 0.0
		var sub := "%s · %d%%%s" % [nm, pct, " · needs water" if thirsty else ""]
		if mine:
			var acts := ["water"]
			if not g.get("fert", false) and Game.inv_count("fertilizer") > 0: acts.append("fert")
			return {"text": "Water" if thirsty else "Water", "sub": sub, "actions": acts, "warn": thirsty}
		if Game.me.get("duty", false): return {"text": "Seize", "sub": sub, "actions": ["seize"]}
		return {"text": nm, "sub": sub}
	if data.k == "workbench":
		if mine: return {"text": "Craft", "sub": "Workbench", "actions": ["craft", "pickup"]}
		return {"text": "Pick up" if opening else d.name, "sub": d.name if opening else "", "actions": ["pickup"] if opening else []}
	if d.has("hash"):
		var btc := float(data.get("btc", 0.0))
		return {"text": "Collect", "sub": "%s · %.5f BTC (%s)" % [d.name, btc, Game.money(btc * Game.btc)], "actions": ["collect", "pickup"] if mine else (["collect"] if opening else [])}
	return {"text": "Pick up" if (mine or opening) else d.name, "sub": d.name if (mine or opening) else "", "actions": ["pickup"] if (mine or opening) else []}

func use(action := "") -> void:
	var p: Dictionary = prompt()
	var acts: Array = p.get("actions", [])
	if action == "" and acts.size() > 0: action = acts[0]
	if action == "": return
	var w = Game.world
	match action:
		"plant": w.hud.open_seed_picker(uid, data.id)
		"craft": Crafting.open(w.hud)
		"water":
			w.player.channel(1.4, "Watering", func():
				Net.act("water", {"u": uid, "id": data.id}, w.reply_toast))
			w.player.do_anim("water", "watering_can")
			Sfx.at("water_pour", global_position, -4.0)
		"fert":
			w.player.channel(1.0, "Feeding", func(): Net.act("fert", {"u": uid, "id": data.id}, w.reply_toast))
			w.player.do_anim("plant")
		"harvest":
			w.player.channel(2.0, "Harvesting", func():
				Net.act("harvest", {"u": uid, "id": data.id}, func(r):
					if r.ok:
						Sfx.ui("cloth2")
						w.hud.toast("+%d %s" % [r.n, Game.item(r.k).name], "good")
					else: w.reply_toast(r)))
			w.player.do_anim("harvest")
		"seize": w.player.channel(2.5, "Seizing evidence", func(): Net.act("seize", {"u": uid, "id": data.id}, w.reply_toast))
		"collect":
			w.player.channel(1.0, "Withdrawing BTC", func():
				Net.act("collect", {"u": uid, "id": data.id}, func(r):
					if r.ok:
						Sfx.cash()
						w.hud.toast("+%.5f BTC" % float(r.btc), "good")
					else: w.reply_toast(r)))
		"pickup":
			Net.act("pickup", {"u": uid, "id": data.id}, w.reply_toast)
