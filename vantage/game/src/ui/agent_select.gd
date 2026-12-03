class_name AgentSelect
extends Control
## Escolha de agente antes da partida (como no Valorant): tempo, escolhas da equipa à esquerda,
## agente em grande ao centro (3D), papel, história e habilidades à direita, grelha em baixo e LOCK IN.

var view: MatchView
var chosen := ""
var stage: SubViewportContainer
var vp: SubViewport
var av: Avatar
var timer_l: Label
var _built := false

func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_STOP

func _process(_d: float) -> void:
	if not visible or view == null or timer_l == null: return
	var left := (view.phase_end - view.server_tick_now()) / view.T
	timer_l.text = str(maxi(0, int(ceil(left))))

func refresh() -> void:
	if view == null: return
	var mine: Dictionary = view.roster.get(view.me, {})
	if chosen == "": chosen = str(mine.get("agent", "")) if mine.get("agent") else Data.agents[0].key
	var locked := bool(mine.get("locked", false))
	for c in get_children():
		if c != stage: c.queue_free()
	var vs := get_viewport_rect().size
	var bg := ColorRect.new()
	bg.color = UI.INK
	bg.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(bg)
	move_child(bg, 0)
	_stage(vs)
	var ag: Dictionary = Data.agent_by_key[chosen]
	# topo
	var cap := UI.caps("Choose your agent", 14, UI.TEXT2)
	cap.position = Vector2(0, 16); cap.size = Vector2(vs.x, 20); cap.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	add_child(cap)
	timer_l = UI.label("20", "display", 44, UI.TEXT, HORIZONTAL_ALIGNMENT_CENTER)
	timer_l.position = Vector2(vs.x / 2.0 - 60, 34); timer_l.size = Vector2(120, 56)
	add_child(timer_l)
	var mapl := UI.caps(str(Data.map.meta.name) + "  ·  " + ("ATTACK" if view.side() == "atk" else "DEFEND"), 15, UI.ENEMY if view.side() == "atk" else UI.ALLY)
	mapl.position = Vector2(0, 92); mapl.size = Vector2(vs.x, 20); mapl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	add_child(mapl)
	# equipa (esquerda)
	var y := 120.0
	for pid in view.roster:
		var r: Dictionary = view.roster[pid]
		if int(r.get("team", -1)) != view.team: continue
		var ra: Dictionary = Data.agent_by_key.get(str(r.get("agent", "")), {})
		var row := TeamRow.new()
		row.position = Vector2(28, y); row.size = Vector2(250, 58)
		row.name_ = str(r.get("name", "?")); row.agent = ra; row.locked = bool(r.get("locked", false)); row.me = int(pid) == view.me
		add_child(row)
		y += 66
	# detalhes (direita)
	var rx := vs.x - 380.0
	var role := UI.caps(str(ag.role), 14, Color(ag.color))
	role.position = Vector2(rx, 128)
	add_child(role)
	var nm := UI.label(str(ag.name), "display", 76, Color(ag.color))
	nm.position = Vector2(rx - 4, 140)
	add_child(nm)
	var bio := UI.label(str(ag.bio), "medium", 16, UI.TEXT2)
	bio.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	bio.position = Vector2(rx, 238); bio.size = Vector2(340, 80)
	add_child(bio)
	var ay := 318.0
	for slot in ["c", "q", "e", "x"]:
		var ab: Dictionary = ag.abilities[slot]
		var ic := TextureRect.new()
		ic.texture = UI.icon("ab_" + str(ab.key))
		ic.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		ic.modulate = Color(ag.color)
		ic.position = Vector2(rx, ay + 2); ic.size = Vector2(30, 30)
		add_child(ic)
		var tag: String = {"c": "C", "q": "Q", "e": "E  ·  SIGNATURE", "x": "X  ·  ULTIMATE"}[slot]
		var an := UI.label(str(ab.name).to_upper() + "   ", "cond", 16, UI.TEXT)
		an.position = Vector2(rx + 42, ay - 2)
		add_child(an)
		var kt := UI.caps(tag, 15, UI.TEXT3)
		kt.position = Vector2(rx + 42 + an.get_minimum_size().x, ay + 3)
		add_child(kt)
		var ad := UI.label(str(ab.desc), "medium", 14, UI.TEXT3)
		ad.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		ad.position = Vector2(rx + 42, ay + 18); ad.size = Vector2(320, 30)
		add_child(ad)
		ay += 58
	# grelha
	var n := Data.agents.size()
	var tw := 92.0
	var gx := (vs.x - n * (tw + 8)) / 2.0
	for i in n:
		var a: Dictionary = Data.agents[i]
		var taken := false
		for pid in view.roster:
			var r: Dictionary = view.roster[pid]
			if int(pid) != view.me and int(r.get("team", -1)) == view.team and r.get("agent") == a.key and r.get("locked", false): taken = true
		var tile := Tile.new()
		tile.position = Vector2(gx + i * (tw + 8), vs.y - 196); tile.size = Vector2(tw, 92)
		tile.agent = a; tile.sel = a.key == chosen; tile.taken = taken
		tile.pressed.connect(func():
			if locked or taken: return
			chosen = a.key
			Sfx.play("select", -6.0)
			Net.send_json({"t": "agent", "key": chosen})
			refresh())
		add_child(tile)
	var lock := Button.new()
	lock.text = "LOCKED IN" if locked else "LOCK IN"
	lock.disabled = locked
	lock.position = Vector2(vs.x / 2.0 - 140, vs.y - 86); lock.size = Vector2(280, 58)
	lock.add_theme_font_override("font", UI.font("display"))
	lock.add_theme_font_size_override("font_size", 28)
	lock.add_theme_color_override("font_color", UI.INK)
	lock.add_theme_color_override("font_disabled_color", UI.TEXT2)
	lock.add_theme_stylebox_override("normal", UI.box(UI.ALLY))
	lock.add_theme_stylebox_override("hover", UI.box(UI.ALLY.lightened(0.1)))
	lock.add_theme_stylebox_override("pressed", UI.box(UI.ALLY.darkened(0.15)))
	lock.add_theme_stylebox_override("disabled", UI.box(Color(1, 1, 1, 0.08), UI.LINE, 1))
	lock.add_theme_stylebox_override("focus", StyleBoxEmpty.new())
	lock.pressed.connect(func():
		Net.send_json({"t": "agent", "key": chosen, "lock": true})
		Sfx.play("confirm", -4.0))
	add_child(lock)
	_show_agent(ag)

func _stage(vs: Vector2) -> void:
	if stage != null: return
	stage = SubViewportContainer.new()
	stage.stretch = true
	stage.position = Vector2(vs.x / 2.0 - 260, 100); stage.size = Vector2(520, vs.y - 300)
	stage.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(stage)
	vp = SubViewport.new()
	vp.own_world_3d = true
	vp.transparent_bg = true
	vp.msaa_3d = Viewport.MSAA_2X
	stage.add_child(vp)
	var cam := Camera3D.new()
	cam.position = Vector3(0, 1.1, 3.1)
	cam.rotation_degrees = Vector3(-4, 0, 0)
	cam.fov = 38
	vp.add_child(cam)
	var key := DirectionalLight3D.new(); key.rotation_degrees = Vector3(-30, 35, 0); key.light_energy = 1.3; vp.add_child(key)
	var rim := DirectionalLight3D.new(); rim.rotation_degrees = Vector3(-15, 200, 0); rim.light_energy = 1.6; rim.light_color = Color(0.5, 0.9, 1.0); vp.add_child(rim)
	var env := WorldEnvironment.new()
	var e := Environment.new()
	e.background_mode = Environment.BG_CLEAR_COLOR
	e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	e.ambient_light_color = Color(0.45, 0.5, 0.62); e.ambient_light_energy = 0.6
	e.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	env.environment = e
	vp.add_child(env)

func _show_agent(ag: Dictionary) -> void:
	if av != null and av.get_meta("key", "") == ag.key: return
	if av: av.queue_free()
	av = Avatar.new(ag.look, Color(0, 0, 0, 0), false, true)
	av.set_meta("key", ag.key)
	vp.add_child(av)
	av.rotation_degrees = Vector3(0, 12, 0)
	av.play("idle")
	var head_y := 1.606 if av.sex == "m" else 1.556
	av.scale = Vector3.ONE * (RemotePlayer.HEAD_Y / (head_y * CharKit.SCALE))

class TeamRow extends Control:
	var name_ := ""
	var agent := {}
	var locked := false
	var me := false
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_IGNORE
	func _draw() -> void:
		var c: Color = Color(agent.get("color", "#3a3f48")) if not agent.is_empty() else Color(0.25, 0.27, 0.3)
		draw_colored_polygon(UI.chamfer_points(Rect2(Vector2.ZERO, size), 10, [true, false, true, false]), Color(1, 1, 1, 0.06 if not me else 0.12))
		draw_rect(Rect2(0, 0, 4, size.y), c if locked else Color(c, 0.4))
		draw_string(UI.font("bold"), Vector2(16, 26), name_, HORIZONTAL_ALIGNMENT_LEFT, size.x - 20, 17, UI.TEXT)
		var sub: String = str(agent.get("name", "SELECTING…")) + ("" if locked else "  ·  picking")
		draw_string(UI.font("cond"), Vector2(16, 46), sub.to_upper(), HORIZONTAL_ALIGNMENT_LEFT, size.x - 20, 13, c if locked else UI.TEXT3)

class Tile extends Control:
	signal pressed
	var agent := {}
	var sel := false
	var taken := false
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_STOP
	func _gui_input(e: InputEvent) -> void:
		if UI.tap_up(e): pressed.emit()
	func _draw() -> void:
		var c := Color(agent.color)
		var r := Rect2(Vector2.ZERO, size)
		draw_colored_polygon(UI.chamfer_points(r, 10, [true, false, true, false]), Color(c, 0.22 if not taken else 0.06))
		if sel: draw_polyline(UI.chamfer_points(r, 10, [true, false, true, false]) + PackedVector2Array([Vector2(10, 0)]), UI.TEXT, 2.0)
		var ic := UI.icon(UI.role_icon(str(agent.role)))
		if ic: draw_texture_rect(ic, Rect2(Vector2(size.x - 26, 6), Vector2(20, 20)), false, Color(1, 1, 1, 0.6))
		var fd := UI.font("display")
		var fs := UI.fit_size(fd, str(agent.name), size.x - 10, int(clampf(size.y * 0.28, 14, 24)))
		draw_string(fd, Vector2(0, size.y - 12), str(agent.name), HORIZONTAL_ALIGNMENT_CENTER, size.x, fs, Color(UI.TEXT, 0.4 if taken else 1.0))
