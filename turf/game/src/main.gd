extends Node3D
## Boot: city in the background, main menu, character creator, connecting, then the world.

const K = preload("res://src/ui/kit.gd")

var ui: Control
var cam: Camera3D
var _orbit := 0.0
var preview_vp: SubViewport
var preview_av: Avatar
var city_ready := false
var state := "menu"
var _name_edit: LineEdit
var _pass_edit: LineEdit
var _pass := ""
var login_mode := false
var _err: Label
var _status: Label

func _ready() -> void:
	Sfx.music("menu", 2.5)
	K.fonts()
	await _background()
	var cl := CanvasLayer.new()
	add_child(cl)
	ui = Control.new()
	ui.set_anchors_preset(Control.PRESET_FULL_RECT)
	ui.theme = K.theme()
	cl.add_child(ui)
	Net.msg.connect(_on_msg)
	Net.disconnected.connect(_on_disc)
	_menu()
	if Game.test_mode != "": Tests.run(self)

# --- background: the real city at dusk, slow camera ------------------------------------------------------
func _background() -> void:
	var we := WorldEnvironment.new()
	var env := Environment.new()
	var sky := Sky.new()
	var sm := SkyKit.make()
	SkyKit.apply(sm, 18.9)
	sky.sky_material = sm
	env.sky = sky
	env.background_mode = Environment.BG_SKY
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.tonemap_mode = Environment.TONE_MAPPER_AGX
	env.fog_enabled = true
	env.fog_density = 0.0018
	env.fog_light_color = Color(0.9, 0.62, 0.45)
	env.fog_sky_affect = 0.2
	env.glow_enabled = true
	env.glow_intensity = 0.5
	we.environment = env
	add_child(we)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-12, 235, 0)
	sun.light_color = Color(1.0, 0.7, 0.48)
	sun.light_energy = 1.3
	sun.shadow_enabled = int(Game.settings.quality) >= 2
	sun.directional_shadow_max_distance = 120
	add_child(sun)
	_menu_economy()
	cam = Camera3D.new()
	cam.fov = 58
	cam.far = 800
	add_child(cam)
	if not is_instance_valid(Game.city):
		var ld := Loading.begin("Port Calder", "Starting")
		Game.city = City.new()
		await Game.city.load_city_async(func(f, t): ld.step(f * 0.9, t))
		add_child(Game.city)
		Game.city.focus = Vector3(0, 0, 0)
		var orbit := Vector3(-8, 0, -5) + Vector3(46, 14, 0)
		Game.city.focus = orbit
		var total := maxi(1, Game.city.pending_near(orbit))
		var t0 := Time.get_ticks_msec()
		while Game.city.pending_near(orbit) > 0 and Time.get_ticks_msec() - t0 < 20000:
			ld.step(0.9 + 0.09 * (1.0 - float(Game.city.pending_near(orbit)) / total), "Lighting the city")
			await get_tree().process_frame
		ld.finish()
	else:
		add_child(Game.city)
	Kit.set_night(0.55)
	Game.city.focus = Vector3(0, 0, 0)

func _process(d: float) -> void:
	_orbit += d * 0.03
	var c := Vector3(-8, 0, -5)
	cam.position = c + Vector3(cos(_orbit) * 46.0, 14.0 + sin(_orbit * 0.7) * 3.0, sin(_orbit) * 46.0)
	cam.look_at(c + Vector3(0, 9, 0))
	if is_instance_valid(Game.city) and Game.city.is_inside_tree(): Game.city.focus = cam.position
	if preview_av: preview_av.rotation.y += d * 0.5

# --- screens ----------------------------------------------------------------------------------------------
func _clear() -> void:
	for c in ui.get_children(): c.queue_free()
	preview_av = null
	preview_vp = null

## Menus don't need a full-resolution, 60 fps city behind them: fewer pixels and frames (cooler phone, less battery).
## The world puts the player's own settings back when it starts.
func _menu_economy() -> void:
	if Game.test_mode != "": return
	get_viewport().scaling_3d_scale = minf(0.6, float(Game.settings.scale))
	Engine.max_fps = mini(30, int(Game.settings.fps)) if int(Game.settings.fps) > 0 else 30

func _menu() -> void:
	_clear()
	_menu_economy()
	state = "menu"
	var shade := TextureRect.new()
	shade.set_anchors_preset(Control.PRESET_FULL_RECT)
	var g := Gradient.new()
	g.set_color(0, Color(0.02, 0.025, 0.04, 0.88))
	g.set_color(1, Color(0.02, 0.025, 0.04, 0.0))
	var gt := GradientTexture2D.new()
	gt.gradient = g
	gt.fill_from = Vector2(0, 0)
	gt.fill_to = Vector2(0.75, 0)
	shade.texture = gt
	shade.mouse_filter = Control.MOUSE_FILTER_IGNORE
	ui.add_child(shade)
	var logo := K.title("TURF", 150)
	logo.position = Vector2(58, 10)
	ui.add_child(logo)
	var tag := K.tag("Port Calder · %d places to claim" % Game.city.data.units.size(), 22, K.ORANGE)
	tag.position = Vector2(70, 180)
	ui.add_child(tag)
	var v := K.vbox(2)
	v.position = Vector2(62, 250)
	ui.add_child(v)
	var items := [["Play", _play, 78], ["Character", _creator, 46], ["How to play", _howto, 46], ["Settings", _settings, 46], ["Credits", _credits, 46]]
	for it in items:
		var b := Button.new()
		b.flat = true
		b.text = it[0].to_upper()
		b.alignment = HORIZONTAL_ALIGNMENT_LEFT
		b.focus_mode = Control.FOCUS_NONE
		b.add_theme_font_override("font", K.f_title if it[2] > 60 else K.f_head)
		b.add_theme_font_size_override("font_size", it[2])
		b.add_theme_color_override("font_color", K.TXT)
		b.add_theme_color_override("font_hover_color", K.ORANGE)
		b.add_theme_color_override("font_pressed_color", K.ORANGE)
		b.pressed.connect(func():
			Sfx.click()
			it[1].call())
		UIW.press_anim(b)
		v.add_child(b)
	# entrance: logo slides in, menu items follow one by one
	if int(Game.settings.get("motion", 1)) == 1:
		logo.position.x = -40
		logo.modulate.a = 0.0
		var tw := create_tween().set_parallel().set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
		tw.tween_property(logo, "position:x", 58.0, 0.5)
		tw.tween_property(logo, "modulate:a", 1.0, 0.4)
	UIW.stagger(v, 0.06)
	_status = K.label("", 22, K.TXT2, K.f_bold)
	_status.position = Vector2(70, 600)
	ui.add_child(_status)
	Game.mark("title")
	if Game.crashed_last != "" and Game.graphics_lowered != "":
		# the last run closed unexpectedly: say what changed (once)
		_status.text = "The game closed unexpectedly last time. Graphics are now %s — change them in Settings." % Game.graphics_lowered
		_status.add_theme_color_override("font_color", K.ORANGE)
		_status.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		_status.custom_minimum_size.x = 640
		Game.graphics_lowered = ""
	if Game.name_ != "":
		var who := K.hbox(12)
		who.set_anchors_preset(Control.PRESET_TOP_RIGHT)
		who.position = Vector2(-420, 34)
		var p := PanelContainer.new()
		p.add_theme_stylebox_override("panel", K.panel_style(0.7, 3))
		var l := K.label(Game.name_.to_upper(), 26, K.TXT, K.f_head)
		p.add_child(l)
		who.add_child(K.icon_rect(K.icon("character"), 40, K.ORANGE))
		who.add_child(p)
		ui.add_child(who)
	var chips := K.hbox(30)
	chips.set_anchors_preset(Control.PRESET_BOTTOM_RIGHT)
	chips.position = Vector2(-560, -62)
	chips.add_child(K.tag("v" + str(ProjectSettings.get_setting("application/config/version")), 18, K.TXT2))
	chips.add_child(K.label("feito por dinissousa.pt", 18, K.TXT2, K.f_label))
	ui.add_child(chips)

func _settings() -> void:
	_clear()
	state = "sub"
	Holo.present(SettingsUI.build(func():
		Holo.dismiss()
		_menu()))

## Android back / Esc on the title screens. False on the title itself (the app then closes).
func go_back() -> bool:
	if state == "connecting": return true
	if state == "menu": return false
	if Holo.is_open(): Holo.dismiss()
	Sfx.back()
	_menu()
	return true

func _play() -> void:
	if Game.token == "":
		_creator()
		return
	_connect()

func _creator() -> void:
	_clear()
	state = "creator"
	var dim := ColorRect.new()
	dim.color = Color(0.02, 0.025, 0.04, 0.78)
	dim.set_anchors_preset(Control.PRESET_FULL_RECT)
	ui.add_child(dim)
	var t := K.title("Log in" if login_mode else "Character", 96)
	t.position = Vector2(60, 20)
	ui.add_child(t)
	# 3D preview
	var svc := SubViewportContainer.new()
	svc.stretch = true
	svc.position = Vector2(80, 150)
	svc.size = Vector2(420, 520)
	ui.add_child(svc)
	preview_vp = SubViewport.new()
	preview_vp.transparent_bg = true
	preview_vp.own_world_3d = true
	svc.add_child(preview_vp)
	var pw := Node3D.new()
	preview_vp.add_child(pw)
	var pc := Camera3D.new()
	pc.fov = 32
	pw.add_child(pc)
	pc.look_at_from_position(Vector3(0, 1.15, 4.2), Vector3(0, 0.95, 0))
	var pl := DirectionalLight3D.new()
	pl.rotation_degrees = Vector3(-30, 30, 0)
	pw.add_child(pl)
	var penv := WorldEnvironment.new()
	var e2 := Environment.new()
	e2.background_mode = Environment.BG_CLEAR_COLOR
	e2.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	e2.ambient_light_color = Color(0.7, 0.72, 0.8)
	penv.environment = e2
	pw.add_child(penv)
	preview_av = Avatar.new(Game.look, Color(0, 0, 0, 0), true, true)
	pw.add_child(preview_av)
	preview_av.play("idle")
	# the fields scroll (wide phones leave only 720 px of height); Back and Enter stay pinned to the bottom corners
	var sc := ScrollContainer.new()
	sc.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	sc.set_anchors_preset(Control.PRESET_FULL_RECT)
	sc.offset_left = 560
	sc.offset_top = 150
	sc.offset_right = -40
	sc.offset_bottom = -120
	ui.add_child(sc)
	var right := K.vbox(18)
	right.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	sc.add_child(right)
	var existing := Game.token != ""
	right.add_child(K.tag("Name" if not existing else "Your character", 22, K.TXT2))
	_name_edit = LineEdit.new()
	_name_edit.text = Game.name_
	_name_edit.placeholder_text = "3–16 letters or numbers"
	_name_edit.max_length = 16
	_name_edit.custom_minimum_size = Vector2(460, 64)
	_name_edit.editable = not existing
	right.add_child(_name_edit)
	if not existing:
		right.add_child(K.tag("Password" if not login_mode else "Password", 22, K.TXT2))
		_pass_edit = LineEdit.new()
		_pass_edit.secret = true
		_pass_edit.placeholder_text = "at least 4 characters — lets you log in on a new phone"
		_pass_edit.custom_minimum_size = Vector2(460, 64)
		right.add_child(_pass_edit)
	if not login_mode:
		var creator := K.vbox(10)
		right.add_child(creator)
		_look_picker(creator)
	var back := K.button("Back", "dark", _menu, 160)
	back.set_anchors_preset(Control.PRESET_BOTTOM_LEFT)
	back.grow_vertical = Control.GROW_DIRECTION_BEGIN
	back.offset_left = 60
	back.offset_bottom = -28
	ui.add_child(back)
	var acts := K.hbox(14)
	acts.alignment = BoxContainer.ALIGNMENT_END
	acts.set_anchors_preset(Control.PRESET_BOTTOM_RIGHT)
	acts.grow_horizontal = Control.GROW_DIRECTION_BEGIN
	acts.grow_vertical = Control.GROW_DIRECTION_BEGIN
	acts.offset_right = -48
	acts.offset_bottom = -28
	ui.add_child(acts)
	_err = K.label("", 22, K.BAD, K.f_bold)
	_err.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	acts.add_child(_err)
	var enter := K.button("Log in" if login_mode else "Enter the city", "primary", func():
		if not existing:
			var n := _name_edit.text.strip_edges()
			if n.length() < 3:
				_err.text = "Pick a name with at least 3 characters"
				Sfx.bad()
				return
			if _pass_edit.text.length() < 4:
				_err.text = "The password needs at least 4 characters"
				Sfx.bad()
				return
			Game.name_ = n
			_pass = _pass_edit.text
		Game.save_cfg()
		_connect(), 300)
	if not existing:
		acts.add_child(K.button("New character" if login_mode else "I have a character", "secondary", func():
			login_mode = not login_mode
			_creator(), 300))
	acts.add_child(enter)
	if existing: right.add_child(K.label("Change outfits at Threadline in the city.", 20, K.TXT2))

func _howto() -> void:
	_clear()
	state = "sub"
	var dim := ColorRect.new()
	dim.color = Color(0.02, 0.025, 0.04, 0.85)
	dim.set_anchors_preset(Control.PRESET_FULL_RECT)
	ui.add_child(dim)
	var t := K.title("How to play", 90)
	t.position = Vector2(60, 20)
	ui.add_child(t)
	var v := K.vbox(14)
	v.position = Vector2(70, 160)
	ui.add_child(v)
	for line in [
		["Claim", "Walk into any building and find a free door. Claim it — it locks for you while you're online. Leave for more than 15 minutes and it resets."],
		["Grow", "Buy pots and seeds at Green Thumb, place them at home, water them, harvest, bag the buds (zip baggies)."],
		["Sell", "Offer bags to people on the street. Some will call the cops. Wanted players can be arrested by police players."],
		["Mine", "ByteHaus sells crypto miners. They mine while you're online; sell the coins at the bank."],
		["Keep it", "Cash and items in your pockets drop when you go down. Bank your money and lock items at SafeKeep."],
		["Work", "Courier jobs at the City Job Center. From level 5, join the police — they can only act on people caught in the act."]]:
		var h := K.hbox(18)
		var l := K.head(line[0], 34, K.ORANGE)
		l.custom_minimum_size.x = 160
		h.add_child(l)
		var d := K.label(line[1], 22, K.TXT)
		d.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		d.custom_minimum_size.x = 1150
		h.add_child(d)
		v.add_child(h)
	_back_button()

func _credits() -> void:
	_clear()
	state = "sub"
	var dim := ColorRect.new()
	dim.color = Color(0.02, 0.025, 0.04, 0.88)
	dim.set_anchors_preset(Control.PRESET_FULL_RECT)
	ui.add_child(dim)
	var t := K.title("Credits", 90)
	t.position = Vector2(60, 20)
	ui.add_child(t)
	var txt := FileAccess.get_file_as_string("res://data/credits.txt")
	var sc := ScrollContainer.new()
	sc.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	sc.set_anchors_preset(Control.PRESET_FULL_RECT)
	sc.offset_left = 70
	sc.offset_top = 150
	sc.offset_right = -70
	sc.offset_bottom = -120
	ui.add_child(sc)
	var l := K.label(txt, 20, K.TXT)
	l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	sc.add_child(l)
	_back_button()

## Back, pinned to the bottom-left corner whatever the screen shape.
func _back_button() -> void:
	var back := K.button("Back", "dark", _menu, 160)
	back.set_anchors_preset(Control.PRESET_BOTTOM_LEFT)
	back.grow_vertical = Control.GROW_DIRECTION_BEGIN
	back.offset_left = 60
	back.offset_bottom = -28
	ui.add_child(back)

# --- connecting --------------------------------------------------------------------------------------------
func _connect() -> void:
	Game.mark("connecting")
	# a clean still of the city (no menu on top) for the loading screen
	var bg: Texture2D = null
	if DisplayServer.get_name() != "headless":
		ui.visible = false
		await RenderingServer.frame_post_draw
		bg = Loading.capture(get_viewport())
		ui.visible = true
	_clear()
	state = "connecting"
	_status = K.label("", 22, K.TXT2, K.f_bold)
	ui.add_child(_status)
	var ld := Loading.begin("Port Calder", "Connecting to the server", bg)
	ld.waiting(true)
	ld.step(0.04)
	Net.connect_server()
	await Net.connected
	if state != "connecting": return
	ld.step(0.14, "Signing in")
	Net.send({"t": "hello", "pv": Game.PROTO, "tok": Game.token, "name": Game.name_, "pass": _pass, "look": Game.look})

func _on_msg(m: Dictionary) -> void:
	if state != "connecting": return
	match m.t:
		"ok":
			Game.my_id = int(m.id)
			Game.token = m.tok
			Game.save_cfg()
			Game.btc = int(m.btc)
			Game.btc_hist = m.get("btch", [])
			Game.xp_table = m.xpTable
			Game.day = {"t0": m.day.t0, "len": m.day.len, "off": float(m.day.now) - Time.get_unix_time_from_system() * 1000.0}
			for c in m.claims: Game.claims[c.u] = c
			Game.set_gangs(m.get("gangs", []))
			Game.turf.clear()
			Game.set_turf(m.get("turf", []))
			Game.me["_spawn"] = m.pos
			Game.me["_players"] = m.players
			Game.me["_drops"] = m.get("drops", [])
			Game.me["name"] = Game.name_
			if Loading.inst: Loading.inst.step(0.3, "Loading your character")
			_go_world()
		"me":
			for k in m: if k != "t": Game.me[k] = m[k]
		"err":
			Loading.close_now()
			Net.close()
			if m.e in ["name", "taken", "pass", "login"]:
				Game.token = ""
				_creator()
				_err.text = m.m
			else:
				_menu()
				_status.text = m.m

func _on_disc(reason: String) -> void:
	if state == "connecting":
		Loading.close_now()
		_menu()
		_status.text = "Couldn't connect: " + reason + ". Check your internet and try again."

func _go_world() -> void:
	state = "world"
	remove_child(Game.city)
	var w: Node3D = load("res://src/world/world.gd").new()
	w.name = "World"
	get_tree().root.add_child(w)
	get_tree().current_scene = w
	Net.msg.disconnect(_on_msg)
	Net.disconnected.disconnect(_on_disc)
	queue_free()


## New character: body, skin tone, hair and hair colour (free choices; the rest is unlocked in game).
func _look_picker(box: VBoxContainer) -> void:
	for c in box.get_children(): c.queue_free()
	var l: Dictionary = Game.look
	var apply := func(k: String, v) -> void:
		Game.look[k] = v
		if k == "b":
			Game.look = CharKit.default_look(str(v)).merged({"sk": Game.look.get("sk", 3)}, true)
		preview_av.set_look(Game.look)
		Sfx.ui("cloth4", -6.0)
		_look_picker(box)
	var row := K.hbox(12)
	box.add_child(row)
	for b in [["m", "He"], ["f", "She"]]:
		row.add_child(K.button(b[1], "secondary" if l.get("b", "m") == b[0] else "dark", func(): apply.call("b", b[0]), 120))
	box.add_child(K.tag("Skin", 20, K.TXT2))
	var tones := K.hbox(10)
	box.add_child(tones)
	var ts := CharKit.skin_tones()
	for i in ts.size():
		tones.add_child(K.swatch(Color.html(ts[i]), int(l.get("sk", 3)) == i, func(): apply.call("sk", i), 50))
	box.add_child(K.tag("Hair", 20, K.TXT2))
	var hrow := HFlowContainer.new()
	hrow.add_theme_constant_override("h_separation", 10)
	hrow.add_theme_constant_override("v_separation", 10)
	hrow.custom_minimum_size.x = 620
	box.add_child(hrow)
	var hs := CharKit.hairs()
	for k in hs:
		if int(hs[k].get("price", 0)) != 0: continue
		var nm: String = hs[k].get("name", k)
		var b := K.button(nm, "secondary" if str(l.get("hr", "")) == k else "dark", func(): apply.call("hr", k))
		b.custom_minimum_size.y = 52
		b.add_theme_font_size_override("font_size", 20)
		hrow.add_child(b)
	if l.get("b", "m") == "m":
		hrow.add_child(K.button("Beard: " + ("on" if int(l.get("bd", 0)) == 1 else "off"), "dark", func(): apply.call("bd", 1 - int(l.get("bd", 0)))))
	box.add_child(K.tag("Hair colour", 20, K.TXT2))
	var crow := K.hbox(10)
	box.add_child(crow)
	var hc := CharKit.hair_colors()
	for k in hc:
		var d: Dictionary = hc[k]
		if int(d.get("price", 0)) != 0 or d.get("vip", false) or d.has("lvl"): continue
		crow.add_child(K.swatch(Color.html(d.c), str(l.get("hc", "")) == k, func(): apply.call("hc", k), 46))
