class_name SettingsUI
extends RefCounted
## Full settings screen (main menu and in-game phone): graphics, audio, controls, gameplay, account.
## Every change applies immediately and is saved; graphics edits switch the preset to "Custom".

const K = preload("res://src/ui/kit.gd")
const TABS := [["graphics", "Graphics", "tv"], ["audio", "Audio", "speaker"], ["controls", "Controls", "gamepad"],
	["gameplay", "Gameplay", "gears"], ["account", "Account", "person"]]

## Opens over `parent` (a full-rect Control). on_close runs after it closes.
static func open(parent: Control, on_close := Callable(), tab := "graphics") -> Control:
	var s := build(Callable(), tab)
	var close := func():
		Sfx.back()
		var tw := s.create_tween()
		tw.tween_property(s, "modulate:a", 0.0, UIW.dur(0.14))
		tw.tween_callback(func():
			s.queue_free()
			if on_close.is_valid(): on_close.call())
	s.set_meta("close", close)
	parent.add_child(s)
	return s

## The settings panel itself (for the holo screen). on_back runs when Back is pressed.
static func build(on_back: Callable, tab := "graphics") -> Control:
	var s := Control.new()
	s.set_anchors_preset(Control.PRESET_FULL_RECT)
	s.mouse_filter = Control.MOUSE_FILTER_STOP
	s.theme = K.theme()
	var dim := ColorRect.new()
	dim.color = Color(0.03, 0.035, 0.05, 0.4)
	dim.set_anchors_preset(Control.PRESET_FULL_RECT)
	s.add_child(dim)
	var big := K.title("Settings", 96)
	big.add_theme_color_override("font_color", Color(1, 1, 1, 0.92))
	big.position = Vector2(60, 26)
	s.add_child(big)
	# tabs (left)
	var tabs := K.vbox(10)
	tabs.position = Vector2(60, 180)
	tabs.custom_minimum_size.x = 260
	s.add_child(tabs)
	# page (right)
	var scroll := ScrollContainer.new()
	scroll.set_anchors_preset(Control.PRESET_FULL_RECT)
	scroll.offset_left = 360
	scroll.offset_top = 170
	scroll.offset_right = -60
	scroll.offset_bottom = -84
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	s.add_child(scroll)
	var page := K.vbox(12)
	page.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	scroll.add_child(page)
	var back := Button.new()
	back.flat = true
	back.focus_mode = Control.FOCUS_NONE
	back.set_anchors_preset(Control.PRESET_BOTTOM_RIGHT)
	back.position = Vector2(-230, -70)
	back.custom_minimum_size = Vector2(180, 52)
	back.add_child(K.keychip("Esc", "Back"))
	s.add_child(back)
	back.pressed.connect(func():
		if s.has_meta("close"): (s.get_meta("close") as Callable).call()
		elif on_back.is_valid():
			Sfx.back()
			on_back.call())
	var show := func(t: String): pass
	show = func(t: String):
		for c in page.get_children(): c.queue_free()
		for i in tabs.get_child_count():
			_tab_style(tabs.get_child(i), TABS[i][0] == t)
		match t:
			"graphics": _graphics(page, func(): show.call("graphics"))
			"audio": _audio(page)
			"controls": _controls(page)
			"gameplay": _gameplay(page)
			"account": _account(page, s)
		scroll.scroll_vertical = 0
		UIW.stagger.call_deferred(page, 0.025, 16)
	for tdef in TABS:
		var b := _tab_button(tdef[1], tdef[2])
		b.pressed.connect(func():
			Sfx.click()
			show.call(tdef[0]))
		tabs.add_child(b)
	s.ready.connect(func():
		show.call(tab)
		var tw := s.create_tween().set_parallel().set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
		if int(Game.settings.get("motion", 1)) == 1:
			big.position.x = 20
			tw.tween_property(big, "position:x", 60.0, 0.32)
		UIW.stagger(tabs, 0.04, 6), CONNECT_ONE_SHOT)
	Sfx.ui("ui_open_002", -8.0)
	return s

static func _tab_button(text: String, ic: String) -> Button:
	var b := Button.new()
	b.focus_mode = Control.FOCUS_NONE
	b.custom_minimum_size = Vector2(260, 64)
	b.alignment = HORIZONTAL_ALIGNMENT_LEFT
	b.text = text.to_upper()
	b.add_theme_font_override("font", K.f_head)
	b.add_theme_font_size_override("font_size", 28)
	var icr := K.icon_rect(K.icon(ic), 30, K.TXT)
	icr.position = Vector2(18, 17)
	b.add_child(icr)
	b.set_meta("icon", icr)
	UIW.press_anim(b)
	return b

static func _tab_style(b: Button, on: bool) -> void:
	for st in ["normal", "hover", "pressed"]:
		var s := StyleBoxFlat.new()
		s.bg_color = Color(K.ORANGE, 0.95) if on else Color(K.SURF2, 0.8)
		s.skew = Vector2(0.14, 0)
		s.set_corner_radius_all(2)
		s.content_margin_left = 66
		b.add_theme_stylebox_override(st, s)
	var fc := Color("1b1206") if on else K.TXT
	for k in ["font_color", "font_hover_color", "font_pressed_color"]: b.add_theme_color_override(k, fc)
	(b.get_meta("icon") as TextureRect).modulate = fc

## One settings row: name and help on the left, the control on the right.
static func _row(page: Control, name: String, help: String, ctl: Control) -> void:
	var p := PanelContainer.new()
	var st := StyleBoxFlat.new()
	st.bg_color = Color(K.SURF, 0.7)
	st.set_corner_radius_all(4)
	st.content_margin_left = 22
	st.content_margin_right = 22
	st.content_margin_top = 12
	st.content_margin_bottom = 12
	p.add_theme_stylebox_override("panel", st)
	var h := K.hbox(20)
	p.add_child(h)
	var v := K.vbox(2)
	v.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	v.add_child(K.head(name, 28))
	if help != "":
		var l := K.label(help, 19, K.TXT2)
		l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		l.custom_minimum_size.x = 380
		v.add_child(l)
	h.add_child(v)
	ctl.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	h.add_child(ctl)
	page.add_child(p)

static func _section(page: Control, t: String) -> void:
	var l := K.head(t, 24, K.ORANGE)
	page.add_child(l)

static func _onoff(key: String, extra := Callable()) -> Control:
	return UIW.seg(["Off", "On"], 1 if Game.settings.get(key, false) else 0, func(i):
		Game.set_opt(key, i == 1)
		if extra.is_valid(): extra.call(i == 1), 120)

static func _slider(key: String, a: float, b: float, st: float, fmt: Callable) -> Control:
	var sl := UIW.TSlider.new(560).setup(a, b, st, float(Game.settings.get(key, a)), fmt)
	sl.changed.connect(func(v): Game.set_opt(key, v))
	return sl

static func _pct(v: float) -> String:
	return "%d%%" % int(round(v * 100.0))

# --- pages ----------------------------------------------------------------------------------------
static func _graphics(page: Control, refresh: Callable) -> void:
	var q := int(Game.settings.quality)
	var preset := UIW.seg(["Low", "Medium", "High", "Ultra", "Custom"], q, func(i):
		if i < 4:
			Game.set_preset(i)
			refresh.call(), 128)
	_row(page, "Quality preset", "Low for older phones, Ultra for the newest. Changing anything below switches to Custom.", preset)
	_section(page, "Image")
	_row(page, "Resolution", "Lower renders fewer pixels: big FPS gain, softer image.", _slider("scale", 0.4, 1.0, 0.05, _pct))
	_row(page, "Anti-aliasing", "Smooths jagged edges. MSAA is sharper, FXAA is cheaper.",
		UIW.seg(["Off", "FXAA", "MSAA 2x", "MSAA 4x"], int(Game.settings.aa), func(i): Game.set_opt("aa", i), 128))
	_row(page, "View distance", "How far the detailed city reaches.", _slider("view", 120.0, 260.0, 10.0, func(v): return "%d m" % int(v)))
	_row(page, "Frame rate limit", "Lower saves battery and heat.", UIW.seg(["30", "60", "90", "Max"], [30, 60, 90, 0].find(int(Game.settings.fps)), func(i): Game.set_opt("fps", [30, 60, 90, 0][i]), 110))
	_section(page, "Light")
	_row(page, "Sun shadows", "Shadows of buildings, people, cars and objects outdoors.",
		UIW.seg(["Off", "Low", "High"], int(Game.settings.shadows), func(i): Game.set_opt("shadows", i), 120))
	_row(page, "Lamp shadows indoors", "Ceiling lamps near you cast real shadows from furniture and people.",
		UIW.seg(["Off", "1 lamp", "2 lamps"], int(Game.settings.ishadows), func(i): Game.set_opt("ishadows", i), 128))
	_row(page, "Contact shadows", "Soft shading under furniture, people and cars and in room corners. Very cheap.", _onoff("ao"))
	_row(page, "Full ambient occlusion", "Screen-space AO and indirect light (SSAO + SSIL). Newer phones only. Needs a restart.",
		_onoff("ssao", func(on): Game.set_full_ao(on)))
	_row(page, "Bloom", "Glow around lamps, neon and windows at night.", _onoff("glow"))
	_row(page, "Reflections", "Reflections on floors and glass indoors.", _onoff("reflections"))
	_section(page, "Info")
	_row(page, "Show FPS", "Frame counter under your money.", _onoff("show_fps"))

static func _audio(page: Control) -> void:
	_row(page, "Master volume", "", _slider("master", 0.0, 1.0, 0.05, _pct))
	_row(page, "Music", "Menu, casino and radio.", _slider("music", 0.0, 1.0, 0.05, _pct))
	_row(page, "Effects", "Footsteps, doors, weapons, cars, interface.", _slider("sfx", 0.0, 1.0, 0.05, _pct))
	_row(page, "Ambience", "City noise, traffic far away, rain.", _slider("amb", 0.0, 1.0, 0.05, _pct))

static func _controls(page: Control) -> void:
	_row(page, "Look sensitivity", "How fast the camera turns when you drag.", _slider("sens", 0.3, 2.5, 0.05, func(v): return "%.2fx" % v))
	_row(page, "Invert vertical look", "Drag up to look down.", _onoff("invert"))
	_row(page, "Button size", "Size of the on-screen buttons.", _slider("btn_size", 0.7, 1.4, 0.05, _pct))
	_row(page, "Button opacity", "", _slider("btn_alpha", 0.3, 1.0, 0.05, _pct))
	_row(page, "Vibration", "Short buzz on hits, finished actions and buttons.", _onoff("vibrate"))

static func _gameplay(page: Control) -> void:
	_row(page, "Field of view", "Wider shows more around you.", _slider("fov", 60.0, 100.0, 1.0, func(v): return "%d°" % int(v)))
	_row(page, "Head bob", "Camera sways while walking.", _onoff("bob"))
	_row(page, "Player names", "Names above other players.", _onoff("names"))
	_row(page, "Chat messages", "Local chat in the feed.", _onoff("chat"))
	_row(page, "Tips", "Next step and a guiding beam while you learn the city.", _onoff("tips"))
	_row(page, "Clock", "", UIW.seg(["24h", "12h"], 0 if Game.settings.clock24 else 1, func(i): Game.set_opt("clock24", i == 0), 110))
	_row(page, "Speed", "Speedometer units while driving.", UIW.seg(["km/h", "mph"], 0 if Game.settings.kmh else 1, func(i): Game.set_opt("kmh", i == 0), 110))
	_row(page, "Interface animations", "Reduced keeps fades short and removes movement.", UIW.seg(["Full", "Reduced"], 0 if int(Game.settings.motion) == 1 else 1, func(i): Game.set_opt("motion", 1 if i == 0 else 0), 140))

static func _account(page: Control, s: Control) -> void:
	var nm: String = Game.me.get("name", Game.name_)
	_row(page, "Character", "Signed in as %s. Your name and password log you in on any phone." % (nm if nm != "" else "—"), Control.new())
	var out := K.button("Log out", "danger", func():
		Game.token = ""
		Game.me = {}
		Game.save_cfg()
		Net.close()
		if Game.world: Game.world.detach_city()
		Holo.dismiss()
		(Engine.get_main_loop() as SceneTree).change_scene_to_file("res://src/main.tscn"), 200)
	_row(page, "Log out", "Back to the title screen. Your places stay claimed for 15 minutes.", out)
	var cr := K.label(FileAccess.get_file_as_string("res://data/credits.txt"), 18, K.TXT2)
	cr.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	cr.custom_minimum_size.x = 1000
	_row(page, "Credits", "", Control.new())
	page.add_child(cr)
	page.add_child(K.label("TURF %s · feito por dinissousa.pt" % ProjectSettings.get_setting("application/config/version"), 20, K.TXT2))
