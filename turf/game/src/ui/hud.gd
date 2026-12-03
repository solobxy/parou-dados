extends CanvasLayer
## In-game HUD: status (cash, bank, level, clock, crypto), interaction prompt, hotbar, touch controls,
## toasts and feed, and the panels (shops, bank, locker, casino, police, jobs, phone...).

const K = preload("res://src/ui/kit.gd")

var root: Control
var touch: Control
var cash_l: Label
var bank_l: Label
var lvl_l: Label
var xp_bar: ProgressBar
var clock_l: Label
var btc_l: Label
var status_chip: Label
var pol_l: Label                # city police: on the way, spotted, out of sight...
var cuff_box: Control           # "getting cuffed" bar in the middle of the screen
var cuff_bar: ProgressBar
var _cuff_shown := -2.0
var turf_l: Label
var turf_bar: ProgressBar
var _turf_t := 0.0
var prompt_box: Control
var prompt_title: Label
var prompt_sub: Label
var prompt_btns: HBoxContainer
var cross: Control
var hotbar: HBoxContainer
var toasts: VBoxContainer
var feed_box: VBoxContainer
var hp_bar: ProgressBar
var fade_rect: ColorRect
var hit_mark: Control
var sheet: Control            # currently open panel
var objectives: Objectives
var _last_prompt := ""
var joy: Control
var joy_knob: Control
var joy_id := -1
var joy_origin := Vector2.ZERO
var look_id := -1
var look_last := Vector2.ZERO
var btn_use: Button
var place_bar: Control
var mouse_captured := false
var top: Control              # above the holo screen: toasts, banners, XP
var ring: UIW.Ring
var ring_l: Label
var xp_pct: Label
var fps_l: Label
var _cash_prev := -1.0
var _bank_prev := -1.0
var _xp_tw: Tween
var _hp_tw: Tween

func _ready() -> void:
	layer = 10
	root = Control.new()
	root.set_anchors_preset(Control.PRESET_FULL_RECT)
	root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.theme = K.theme()
	add_child(root)
	var tl := CanvasLayer.new()
	tl.layer = 30
	add_child(tl)
	top = Control.new()
	top.set_anchors_preset(Control.PRESET_FULL_RECT)
	top.mouse_filter = Control.MOUSE_FILTER_IGNORE
	top.theme = K.theme()
	tl.add_child(top)
	_build_status()
	_build_prompt()
	_build_hotbar()
	_build_touch()
	_build_misc()
	Game.me_changed.connect(_refresh)
	_refresh()
	objectives = Objectives.new()
	add_child(objectives)
	objectives.setup(self)

# --- status bar -------------------------------------------------------------------------------------
func _build_status() -> void:
	var tl := K.vbox(4)
	tl.position = Vector2(28, 20)
	tl.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(tl)
	var row := K.hbox(14)
	tl.add_child(row)
	cash_l = K.label("$0", 40, K.MONEY, K.f_title)
	row.add_child(cash_l)
	bank_l = K.tag("Bank $0", 20, K.TXT2)
	bank_l.size_flags_vertical = Control.SIZE_SHRINK_END
	row.add_child(bank_l)
	var lv := K.hbox(10)
	tl.add_child(lv)
	lvl_l = K.label("LV 1", 22, K.ORANGE, K.f_head)
	lv.add_child(lvl_l)
	xp_bar = _bar(K.ORANGE, Vector2(190, 8))
	xp_bar.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	lv.add_child(xp_bar)
	xp_pct = K.tag("0%", 18, K.TXT2)
	lv.add_child(xp_pct)
	hp_bar = _bar(K.GOOD, Vector2(250, 8))
	tl.add_child(hp_bar)
	fps_l = K.tag("", 18, K.TXT2)
	fps_l.visible = false
	tl.add_child(fps_l)
	var tr := K.vbox(2)
	tr.set_anchors_preset(Control.PRESET_TOP_RIGHT)
	tr.position = Vector2(-300, 18)
	tr.custom_minimum_size.x = 270
	tr.alignment = BoxContainer.ALIGNMENT_END
	tr.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(tr)
	clock_l = K.label("08:00", 34, K.TXT, K.f_title)
	clock_l.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	tr.add_child(clock_l)
	btc_l = K.tag("BTC $3,000", 20, K.WARN)
	btc_l.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	tr.add_child(btc_l)
	status_chip = K.label("", 22, K.BAD, K.f_head)
	status_chip.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	tr.add_child(status_chip)
	pol_l = K.label("", 21, K.POLICE, K.f_head)
	pol_l.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	pol_l.visible = false
	tr.add_child(pol_l)
	turf_l = K.label("", 20, K.TXT2, K.f_head)
	turf_l.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	tr.add_child(turf_l)
	turf_bar = _bar(K.ORANGE, Vector2(270, 6))
	turf_bar.max_value = 100.0
	turf_bar.visible = false
	tr.add_child(turf_bar)
	# readable over bright walls and sky: soft dark outline on the status text
	for l in [cash_l, bank_l, lvl_l, xp_pct, clock_l, btc_l, status_chip, pol_l, turf_l]:
		l.add_theme_constant_override("outline_size", 7)
		l.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.5))
	var chat := K.button("Chat", "dark", open_chat)
	chat.set_anchors_preset(Control.PRESET_TOP_RIGHT)
	chat.position = Vector2(-610, 22)
	chat.custom_minimum_size = Vector2(120, 56)
	root.add_child(chat)
	var menu := K.button("Phone", "secondary", open_phone)
	menu.set_anchors_preset(Control.PRESET_TOP_RIGHT)
	menu.position = Vector2(-470, 22)
	menu.custom_minimum_size = Vector2(150, 56)
	root.add_child(menu)

func _bar(col: Color, sz: Vector2) -> ProgressBar:
	var b := ProgressBar.new()
	b.custom_minimum_size = sz
	b.show_percentage = false
	b.max_value = 1.0
	var bg := StyleBoxFlat.new()
	bg.bg_color = Color(1, 1, 1, 0.14)
	bg.set_corner_radius_all(2)
	var fg := StyleBoxFlat.new()
	fg.bg_color = col
	fg.set_corner_radius_all(2)
	b.add_theme_stylebox_override("background", bg)
	b.add_theme_stylebox_override("fill", fg)
	b.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return b

func _refresh() -> void:
	var me := Game.me
	var cash := float(me.get("cash", 0))
	var bank := float(me.get("bank", 0))
	if _cash_prev < 0: cash_l.text = Game.money(cash)
	elif cash != _cash_prev:
		UIW.roll(cash_l, _cash_prev, cash, func(v): return Game.money(int(v)))
		_money_delta(cash - _cash_prev)
	if _bank_prev < 0 or bank == _bank_prev: bank_l.text = "Bank " + Game.money(bank)
	else: UIW.roll(bank_l, _bank_prev, bank, func(v): return "Bank " + Game.money(int(v)))
	_cash_prev = cash
	_bank_prev = bank
	lvl_l.text = "LV %d" % int(me.get("lvl", 1))
	var xp := Game.xp_progress()
	if _xp_tw: _xp_tw.kill()
	_xp_tw = create_tween().set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	_xp_tw.tween_property(xp_bar, "value", xp if xp >= xp_bar.value else xp, UIW.dur(0.5))
	xp_pct.text = "%d%%" % int(xp * 100.0)
	if _hp_tw: _hp_tw.kill()
	_hp_tw = create_tween()
	_hp_tw.tween_property(hp_bar, "value", float(me.get("hp", 100)) / 100.0, UIW.dur(0.3))
	var w = me.get("wanted")
	if w is Dictionary:
		status_chip.text = "WANTED · %s" % w.why
		status_chip.add_theme_color_override("font_color", K.BAD)
	elif me.get("duty", false):
		status_chip.text = "ON DUTY"
		status_chip.add_theme_color_override("font_color", K.POLICE)
	else:
		status_chip.text = ""
	_fill_hotbar()
	if sheet and sheet.has_meta("refresh"): (sheet.get_meta("refresh") as Callable).call()

## Floating "+$120" / "-$40" next to the cash.
func _money_delta(dv: float) -> void:
	var l := K.label(("+" if dv > 0 else "-") + Game.money(absf(dv)), 28, K.MONEY if dv > 0 else K.BAD, K.f_title)
	l.position = cash_l.get_global_rect().position + Vector2(cash_l.size.x + 16, 0)
	l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(l)
	var tw := create_tween().set_parallel()
	tw.tween_property(l, "position:y", l.position.y - 34.0, UIW.dur(1.2)).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	tw.tween_property(l, "modulate:a", 0.0, UIW.dur(0.5)).set_delay(UIW.dur(0.8))
	tw.chain().tween_callback(l.queue_free)
	cash_l.pivot_offset = Vector2(0, cash_l.size.y / 2.0)
	var t2 := create_tween()
	t2.tween_property(cash_l, "scale", Vector2(1.12, 1.12), UIW.dur(0.08))
	t2.tween_property(cash_l, "scale", Vector2.ONE, UIW.dur(0.25)).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)

## Applies controls/HUD settings: touch button size and opacity, FPS counter.
func apply_settings() -> void:
	var sc := float(Game.settings.get("btn_size", 1.0))
	var al := float(Game.settings.get("btn_alpha", 0.85))
	for pad in [touch_buttons(), [drive_pad] if drive_pad else []]:
		for p in pad:
			if p == null: continue
			p.modulate.a = al
			for b in p.get_children():
				if b is Control:
					b.pivot_offset = b.size / 2.0
					b.scale = Vector2(sc, sc)
					b.set_meta("_s", Vector2(sc, sc))
	if joy: joy.scale = Vector2(sc, sc)
	fps_l.visible = bool(Game.settings.get("show_fps", false))

var _fps_t := 0.0
var _prompt_t := 0.0
func _process(d: float) -> void:
	var h := Game.hour()
	var mins := int(fmod(h, 1.0) * 60.0)
	if Game.settings.get("clock24", true): clock_l.text = "%02d:%02d" % [int(h), mins]
	else: clock_l.text = "%d:%02d %s" % [(int(h) + 11) % 12 + 1, mins, "AM" if int(h) < 12 else "PM"]
	if speed_l and Game.world.player.in_vehicle:
		var v: float = Game.world.player.in_vehicle.speed_kmh
		speed_l.text = "%d %s" % [int(v if Game.settings.kmh else v * 0.621), "KM/H" if Game.settings.kmh else "MPH"]
	if fps_l.visible:
		_fps_t -= d
		if _fps_t <= 0:
			_fps_t = 0.5
			var vr := get_viewport().get_viewport_rid()
			RenderingServer.viewport_set_measure_render_time(vr, true)
			var gpu := RenderingServer.viewport_get_measured_render_time_gpu(vr)
			var cpu := Performance.get_monitor(Performance.TIME_PROCESS) * 1000.0 + Performance.get_monitor(Performance.TIME_PHYSICS_PROCESS) * 1000.0
			fps_l.text = "%d FPS · GPU %.0f ms · CPU %.0f ms · %d draws · %.1fM tris · %s %d%%" % [Engine.get_frames_per_second(), gpu, cpu,
				int(Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME)), Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME) / 1e6,
				["LOW", "MED", "HIGH", "ULTRA", "CUSTOM"][clampi(int(Game.settings.quality), 0, 4)], int(float(Game.settings.scale) * 100.0)]
	btc_l.text = "BTC " + Game.money(Game.btc)
	_prompt_t -= d
	if _prompt_t <= 0.0:
		_prompt_t = 0.1
		_update_prompt()
	_turf_t -= d
	if _turf_t <= 0.0:
		_turf_t = 0.25
		_update_turf()
	_keys_move()

# --- interaction prompt -----------------------------------------------------------------------------
func _build_prompt() -> void:
	cross = Control.new()
	cross.set_anchors_preset(Control.PRESET_CENTER)
	cross.mouse_filter = Control.MOUSE_FILTER_IGNORE
	cross.draw.connect(func():
		cross.draw_circle(Vector2.ZERO, 3.0, Color(1, 1, 1, 0.9))
		cross.draw_arc(Vector2.ZERO, 5.0, 0, TAU, 20, Color(0, 0, 0, 0.35), 1.5))
	root.add_child(cross)
	hit_mark = Control.new()
	hit_mark.set_anchors_preset(Control.PRESET_CENTER)
	hit_mark.mouse_filter = Control.MOUSE_FILTER_IGNORE
	hit_mark.modulate.a = 0.0
	hit_mark.draw.connect(func():
		for a in [45, 135, 225, 315]:
			var v := Vector2.from_angle(deg_to_rad(a))
			hit_mark.draw_line(v * 9, v * 18, Color(1, 1, 1), 3.0))
	root.add_child(hit_mark)
	prompt_box = PanelContainer.new()
	prompt_box.add_theme_stylebox_override("panel", K.panel_style(0.78, 4))
	prompt_box.set_anchors_preset(Control.PRESET_CENTER)
	prompt_box.position = Vector2(-220, 60)
	prompt_box.custom_minimum_size = Vector2(440, 0)
	prompt_box.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(prompt_box)
	var v := K.vbox(4)
	prompt_box.add_child(v)
	prompt_title = K.head("", 30)
	prompt_title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	v.add_child(prompt_title)
	prompt_sub = K.label("", 19, K.TXT2)
	prompt_sub.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	prompt_sub.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	v.add_child(prompt_sub)
	prompt_btns = K.hbox(10)
	prompt_btns.alignment = BoxContainer.ALIGNMENT_CENTER
	v.add_child(prompt_btns)
	prompt_box.visible = false
	ring = UIW.Ring.new(132, 9)
	ring.set_anchors_preset(Control.PRESET_CENTER)
	ring.position = Vector2(-66, -66)
	ring.visible = false
	root.add_child(ring)
	ring_l = K.head("", 26)
	ring_l.set_anchors_preset(Control.PRESET_CENTER)
	ring_l.position = Vector2(-200, 76)
	ring_l.custom_minimum_size.x = 400
	ring_l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	ring_l.add_theme_constant_override("outline_size", 8)
	ring_l.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.6))
	ring_l.visible = false
	root.add_child(ring_l)

func _update_prompt() -> void:
	var pl: Player = Game.world.player
	var t = pl.target
	if t == null or sheet != null:
		if prompt_box.visible: prompt_box.visible = false
		_last_prompt = ""
		if btn_use: btn_use.disabled = true
		return
	var p: Dictionary = t.prompt()
	var key := str(t.get_instance_id()) + JSON.stringify(p)
	if btn_use: btn_use.disabled = false
	if key == _last_prompt: return
	_last_prompt = key
	if not prompt_box.visible or prompt_title.text != str(p.get("text", "")).to_upper():
		prompt_box.modulate.a = 0.0
		create_tween().tween_property(prompt_box, "modulate:a", 1.0, UIW.dur(0.14))
	prompt_box.visible = true
	prompt_title.text = str(p.get("text", "")).to_upper()
	prompt_title.add_theme_color_override("font_color", K.WARN if p.get("warn", false) else (K.BAD if p.get("locked", false) else K.TXT))
	prompt_sub.text = p.get("sub", "")
	prompt_sub.visible = prompt_sub.text != ""
	for c in prompt_btns.get_children(): c.queue_free()
	var acts: Array = p.get("actions", [])
	if acts.size() > 1:
		for a in acts:
			prompt_btns.add_child(K.button(_act_name(a), "primary" if a == acts[0] else "secondary", func(): pl.use_target(a), 120))
	if p.has("alt"):
		prompt_btns.add_child(K.button(p.alt, "primary", func(): pl.use_target(p.alt), 150))
	prompt_btns.visible = prompt_btns.get_child_count() > 0
	prompt_box.mouse_filter = Control.MOUSE_FILTER_STOP if prompt_btns.visible else Control.MOUSE_FILTER_IGNORE
	prompt_box.reset_size()
	# anchored at the screen centre: offsets are relative to that point (setting .position would be absolute)
	var pw := prompt_box.size.x
	prompt_box.offset_left = -pw / 2.0
	prompt_box.offset_right = pw / 2.0
	if btn_use: btn_use.text = str(p.get("text", "Use")).split(" ")[0].to_upper()

func _act_name(a: String) -> String:
	return {"plant": "Plant", "pickup": "Pick up", "water": "Water", "fert": "Feed", "harvest": "Harvest", "collect": "Collect", "seize": "Seize", "craft": "Craft", "invite": "Invite to crew"}.get(a, a.capitalize())

## Progress circle around the crosshair for timed actions (lockpicking, harvesting, watering...).
func set_progress(f: float, what := "") -> void:
	var on := f >= 0.0
	if on and not ring.visible:
		ring.pivot_offset = ring.size / 2.0
		ring.scale = Vector2(0.7, 0.7)
		ring.modulate.a = 0.0
		var tw := create_tween().set_parallel()
		tw.tween_property(ring, "scale", Vector2.ONE, UIW.dur(0.18)).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
		tw.tween_property(ring, "modulate:a", 1.0, UIW.dur(0.12))
	ring.visible = on
	ring_l.visible = on and what != ""
	if what != "": ring_l.text = what.to_upper()
	ring.value = clampf(f, 0, 1)
	cross.visible = not on

func hitmarker() -> void:
	hit_mark.queue_redraw()
	hit_mark.modulate.a = 1.0
	create_tween().tween_property(hit_mark, "modulate:a", 0.0, 0.25)
	Sfx.ui("ui_tick_002", -6.0)

# --- hotbar -----------------------------------------------------------------------------------------
func _build_hotbar() -> void:
	var cc := CenterContainer.new()
	cc.set_anchors_preset(Control.PRESET_BOTTOM_WIDE)
	cc.offset_top = -100
	cc.offset_bottom = -16
	cc.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(cc)
	hotbar = K.hbox(8)
	cc.add_child(hotbar)

const HOT_CATS := ["melee", "gun", "tool", "drug", "food", "seed", "furniture"]
func _fill_hotbar() -> void:
	for c in hotbar.get_children(): c.queue_free()
	var inv: Dictionary = Game.me.get("inv", {})
	var keys := inv.keys()
	keys.sort_custom(func(a, b): return HOT_CATS.find(Game.item(a).cat) < HOT_CATS.find(Game.item(b).cat))
	var n := 0
	for k in keys:
		var it: Dictionary = Game.item(k)
		if not it.cat in HOT_CATS or k == "phone": continue
		if n >= 7: break
		n += 1
		hotbar.add_child(_slot(k, int(inv[k])))

func _slot(k: String, n: int) -> Control:
	var it: Dictionary = Game.item(k)
	var pl: Player = Game.world.player
	var b := Button.new()
	b.custom_minimum_size = Vector2(78, 78)
	b.focus_mode = Control.FOCUS_NONE
	var sel := pl.held == k or pl.placing == k
	for st in ["normal", "hover", "pressed"]:
		var s := StyleBoxFlat.new()
		s.bg_color = Color(K.INK, 0.75) if not sel else Color(K.ORANGE, 0.9)
		s.set_corner_radius_all(4)
		s.border_width_bottom = 4
		s.border_color = K.CAT_COL.get(it.cat, K.LINE)
		b.add_theme_stylebox_override(st, s)
	var ic := K.icon_rect(K.item_icon(k), 44, K.TXT if not sel else K.INK)
	ic.set_anchors_and_offsets_preset(Control.PRESET_CENTER)
	ic.position = Vector2(-22, -26)
	b.add_child(ic)
	if n > 1:
		var c := K.label(str(n), 18, K.TXT if not sel else K.INK, K.f_label)
		c.position = Vector2(54, 50)
		b.add_child(c)
	b.pressed.connect(func(): _slot_use(k))
	UIW.press_anim(b)
	if sel:
		b.ready.connect(func():
			b.pivot_offset = b.size / 2.0
			b.scale = Vector2(1.12, 1.12)
			b.create_tween().tween_property(b, "scale", Vector2.ONE, UIW.dur(0.25)).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT))
	return b

func _slot_use(k: String) -> void:
	var it: Dictionary = Game.item(k)
	var pl: Player = Game.world.player
	Sfx.click()
	match it.cat:
		"furniture":
			if pl.placing == k: pl.end_place()
			else: pl.start_place(k)
			_show_place_bar(pl.placing != "")
		"food":
			pl.channel(1.2, "Eating", func():
				Net.act("eat", {"k": k}, func(r):
					if r.ok: toast("+%d health" % int(it.heal), "good")
					else: Game.world.reply_toast(r)))
			pl.do_anim("eat", k)
		"drug":
			if it.has("bag"):
				pl.channel(1.8, "Bagging", func():
					Net.act("bag", {"k": k, "n": 50}, func(r):
						if r.ok:
							Sfx.ui("cloth3", -6.0)
							toast("Bagged %d" % int(r.n), "good")
						else: Game.world.reply_toast(r)))
			else: pl.equip(k)
		_:
			pl.equip(k)
	_fill_hotbar()

func _show_place_bar(on: bool) -> void:
	if place_bar: place_bar.queue_free()
	place_bar = null
	if not on: return
	place_bar = K.hbox(12)
	place_bar.set_anchors_preset(Control.PRESET_CENTER_BOTTOM)
	place_bar.position = Vector2(-260, -190)
	place_bar.add_child(K.button("Rotate", "secondary", func(): Game.world.player.ghost_rot += PI / 4.0, 150))
	place_bar.add_child(K.button("Place", "primary", func():
		Game.world.player.confirm_place()
		_show_place_bar(false), 150))
	place_bar.add_child(K.button("Cancel", "dark", func():
		Game.world.player.end_place()
		_show_place_bar(false), 150))
	root.add_child(place_bar)

# --- touch controls -----------------------------------------------------------------------------------
func _build_touch() -> void:
	touch = Control.new()
	touch.set_anchors_preset(Control.PRESET_FULL_RECT)
	touch.mouse_filter = Control.MOUSE_FILTER_PASS
	root.add_child(touch)
	root.move_child(touch, 0)
	touch.gui_input.connect(_touch_input)
	joy = Control.new()
	joy.size = Vector2(220, 220)
	joy.visible = false
	joy.mouse_filter = Control.MOUSE_FILTER_IGNORE
	joy.draw.connect(func():
		joy.draw_circle(Vector2(110, 110), 105, Color(0, 0, 0, 0.22))
		joy.draw_arc(Vector2(110, 110), 105, 0, TAU, 48, Color(1, 1, 1, 0.35), 3.0, true))
	touch.add_child(joy)
	joy_knob = Control.new()
	joy_knob.size = Vector2(90, 90)
	joy_knob.mouse_filter = Control.MOUSE_FILTER_IGNORE
	joy_knob.draw.connect(func(): joy_knob.draw_circle(Vector2(45, 45), 42, Color(1, 1, 1, 0.55)))
	joy.add_child(joy_knob)
	var pad := Control.new()
	pad.set_anchors_preset(Control.PRESET_BOTTOM_RIGHT)
	pad.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(pad)
	btn_use = _round_btn("USE", K.ORANGE, Vector2(-230, -250), 112, func(): Game.world.player.use_target())
	pad.add_child(btn_use)
	_pad_btns = [pad]
	pad.add_child(_round_btn("HIT", K.BAD, Vector2(-360, -170), 96, func(): Game.world.player.attack()))
	pad.add_child(_round_btn("JUMP", K.SURF2, Vector2(-160, -130), 96, func(): Game.world.player.want_jump = true))
	var sp := _round_btn("RUN", K.SURF2, Vector2(-330, -300), 80, Callable())
	sp.toggle_mode = true
	sp.toggled.connect(func(on): Game.world.player.sprint = on)
	pad.add_child(sp)
	var cr := _round_btn("DUCK", K.SURF2, Vector2(-110, -270), 80, Callable())
	cr.toggle_mode = true
	cr.toggled.connect(func(on): Game.world.player.crouch = on)
	pad.add_child(cr)

var drive_pad: Control
var speed_l: Label
func set_driving(on: bool) -> void:
	if drive_pad: drive_pad.queue_free()
	drive_pad = null
	hotbar.get_parent().visible = not on
	for c in touch_buttons(): c.visible = not on
	if not on: return
	drive_pad = Control.new()
	drive_pad.set_anchors_preset(Control.PRESET_BOTTOM_RIGHT)
	drive_pad.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(drive_pad)
	var br := _round_btn("BRAKE", K.BAD, Vector2(-250, -230), 130, func(): Game.world.player.in_vehicle.brake_in = true)
	br.button_up.connect(func(): if Game.world.player.in_vehicle: Game.world.player.in_vehicle.brake_in = false)
	drive_pad.add_child(br)
	drive_pad.add_child(_round_btn("EXIT", K.SURF2, Vector2(-120, -330), 90, func(): Game.world.player.exit_car()))
	var horn := _round_btn("HORN", K.SURF2, Vector2(-400, -150), 80, func(): Sfx.at("Car_Horn", Game.world.player.global_position, 0.0, 1.0, 60.0))
	drive_pad.add_child(horn)
	speed_l = K.label("0", 64, K.TXT, K.f_title)
	speed_l.set_anchors_preset(Control.PRESET_CENTER_BOTTOM)
	speed_l.position = Vector2(-150, -150)
	speed_l.custom_minimum_size.x = 300
	speed_l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	root.add_child(speed_l)
	speed_l.tree_exiting.connect(func(): speed_l = null)
	drive_pad.tree_exiting.connect(func(): if speed_l: speed_l.queue_free())
	apply_settings()

var _pad_btns: Array = []
func touch_buttons() -> Array:
	return _pad_btns

func _round_btn(text: String, col: Color, pos: Vector2, sz: int, cb: Callable) -> Button:
	var b := Button.new()
	b.text = text
	b.position = pos
	b.size = Vector2(sz, sz)
	b.custom_minimum_size = Vector2(sz, sz)
	b.focus_mode = Control.FOCUS_NONE
	for st in ["normal", "hover", "pressed", "disabled"]:
		var s := StyleBoxFlat.new()
		s.bg_color = Color(col, 0.78 if st != "pressed" else 1.0)
		if st == "disabled": s.bg_color = Color(col, 0.3)
		s.set_corner_radius_all(sz / 2)
		s.border_color = Color(1, 1, 1, 0.35)
		s.set_border_width_all(2)
		b.add_theme_stylebox_override(st, s)
	var tp := StyleBoxFlat.new()
	tp.bg_color = Color(K.ORANGE, 0.95)
	tp.set_corner_radius_all(sz / 2)
	b.add_theme_stylebox_override("hover_pressed", tp)
	b.add_theme_font_override("font", K.f_head)
	b.add_theme_font_size_override("font_size", 22 if sz > 90 else 18)
	b.add_theme_color_override("font_color", K.TXT)
	if cb.is_valid(): b.button_down.connect(cb)
	b.button_down.connect(func(): Game.buzz(18))
	UIW.press_anim(b)
	return b

func _touch_input(e: InputEvent) -> void:
	var pl: Player = Game.world.player
	var half := root.size.x * 0.45
	if e is InputEventScreenTouch:
		if e.pressed:
			if e.position.x < half and joy_id == -1:
				joy_id = e.index
				joy_origin = e.position
				joy.position = e.position - Vector2(110, 110)
				joy_knob.position = Vector2(65, 65)
				joy.visible = true
			elif e.position.x >= half and look_id == -1:
				look_id = e.index
				look_last = e.position
		else:
			if e.index == joy_id:
				joy_id = -1
				joy.visible = false
				pl.move_in = Vector2.ZERO
			if e.index == look_id: look_id = -1
	elif e is InputEventScreenDrag:
		if e.index == joy_id:
			var v: Vector2 = (e.position - joy_origin).limit_length(100.0)
			joy_knob.position = Vector2(65, 65) + v
			pl.move_in = v / 100.0
			pl.sprint = pl.sprint or v.length() > 98.0 and v.y < -80.0
		elif e.index == look_id:
			var dl: Vector2 = e.position - look_last
			look_last = e.position
			pl.look_in += dl * 0.0042 * float(Game.settings.sens) * Vector2(1, -1 if Game.settings.invert else 1)

# keyboard and mouse (desktop testing)
func _unhandled_input(e: InputEvent) -> void:
	var pl: Player = Game.world.player
	if e is InputEventMouseButton and e.pressed and sheet == null and not OS.has_feature("mobile"):
		if not mouse_captured and e.button_index == MOUSE_BUTTON_LEFT:
			Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
			mouse_captured = true
		elif e.button_index == MOUSE_BUTTON_LEFT:
			if pl.placing != "": pl.confirm_place(); _show_place_bar(false)
			else: pl.attack()
	if e is InputEventMouseMotion and mouse_captured:
		pl.look_in += e.relative * 0.0025 * float(Game.settings.sens) * Vector2(1, -1 if Game.settings.invert else 1)
	if e is InputEventKey and e.pressed and not e.echo:
		match e.keycode:
			KEY_E: pl.use_target()
			KEY_F: if pl.in_vehicle: pl.exit_car()
			KEY_SPACE: pl.want_jump = true
			KEY_C: pl.crouch = not pl.crouch
			KEY_R: pl.ghost_rot += PI / 4.0
			KEY_TAB, KEY_M: open_phone()
			KEY_ENTER, KEY_T: if sheet == null: open_chat()
			KEY_ESCAPE:
				if not go_back():
					Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
					mouse_captured = false
			KEY_1, KEY_2, KEY_3, KEY_4, KEY_5, KEY_6, KEY_7:
				var i: int = e.keycode - KEY_1
				if i < hotbar.get_child_count(): hotbar.get_child(i).pressed.emit()

func _keys_move() -> void:
	if OS.has_feature("mobile") or joy_id != -1 or sheet: return
	var pl: Player = Game.world.player
	var v := Vector2(float(Input.is_key_pressed(KEY_D)) - float(Input.is_key_pressed(KEY_A)), float(Input.is_key_pressed(KEY_S)) - float(Input.is_key_pressed(KEY_W)))
	if pl.in_vehicle: pl.in_vehicle.brake_in = Input.is_key_pressed(KEY_SPACE)
	if v != Vector2.ZERO or pl.move_in != Vector2.ZERO and joy_id == -1: pl.move_in = v
	pl.sprint = Input.is_key_pressed(KEY_SHIFT)

# --- toasts, feed, banners ------------------------------------------------------------------------------
func _build_misc() -> void:
	toasts = K.vbox(8)
	toasts.set_anchors_preset(Control.PRESET_CENTER_TOP)
	toasts.position = Vector2(-260, 96)      # below the top bar (chat/phone buttons)
	toasts.custom_minimum_size.x = 520
	toasts.mouse_filter = Control.MOUSE_FILTER_IGNORE
	top.add_child(toasts)
	feed_box = K.vbox(2)
	feed_box.position = Vector2(30, 200)
	feed_box.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(feed_box)
	fade_rect = ColorRect.new()
	fade_rect.color = Color(0, 0, 0, 0)
	fade_rect.set_anchors_preset(Control.PRESET_FULL_RECT)
	fade_rect.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(fade_rect)

func toast(text: String, kind := "info") -> void:
	var col := {"good": K.GOOD, "bad": K.BAD, "info": K.BLUE, "wanted": K.BAD, "ok": K.GOOD}.get(kind, K.BLUE)
	var p := PanelContainer.new()
	var s := K.panel_style(0.86, 3)
	s.border_width_left = 6
	s.border_color = col
	s.content_margin_top = 10
	s.content_margin_bottom = 10
	p.add_theme_stylebox_override("panel", s)
	var l := K.label(text, 22, K.TXT, K.f_bold)
	l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	p.add_child(l)
	p.mouse_filter = Control.MOUSE_FILTER_IGNORE
	toasts.add_child(p)
	if toasts.get_child_count() > 3: toasts.get_child(0).queue_free()
	if kind == "bad": Sfx.bad()
	p.modulate.a = 0.0
	p.scale = Vector2(0.92, 0.92)
	p.resized.connect(func(): p.pivot_offset = p.size / 2.0)
	var tw := create_tween()
	tw.tween_property(p, "modulate:a", 1.0, UIW.dur(0.15))
	tw.parallel().tween_property(p, "scale", Vector2.ONE, UIW.dur(0.25)).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	tw.tween_interval(2.6)
	tw.tween_property(p, "modulate:a", 0.0, 0.3)
	tw.tween_callback(p.queue_free)

func feed(text: String) -> void:
	# under the objective card when it's showing (they overlapped)
	var ob = objectives.box if objectives else null
	feed_box.position.y = (ob.position.y + ob.size.y + 14.0) if ob and ob.visible else 200.0
	var l := K.label("•  " + text, 20, Color(K.WARN, 0.95), K.f_bold)
	l.add_theme_constant_override("outline_size", 6)
	l.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.6))
	feed_box.add_child(l)
	if feed_box.get_child_count() > 4: feed_box.get_child(0).queue_free()
	var tw := create_tween()
	tw.tween_interval(7.0)
	tw.tween_property(l, "modulate:a", 0.0, 0.6)
	tw.tween_callback(l.queue_free)

## Which block you're standing in, who holds it, and any fight over it.
func _update_turf() -> void:
	var pl: Player = Game.world.player
	var b := Game.block_at(pl.global_position)
	var t: Dictionary = Game.turf.get(b.get("id", ""), {})
	var owner := str(t.get("g", "")) if t.get("g") != null else ""
	if b.is_empty() or (owner == "" and Game.my_gang() == "" and t.get("cap") == null):
		turf_l.text = ""
		turf_bar.visible = false
		return
	var cap := str(t.get("cap", "")) if t.get("cap") != null else ""
	var who := "UNCLAIMED BLOCK" if owner == "" else "%s TURF" % Game.crew_tag(owner)
	if owner != "" and owner == Game.my_gang(): who = "YOUR TURF"
	turf_l.add_theme_color_override("font_color", K.TXT2 if owner == "" else Game.crew_col(owner))
	turf_bar.visible = false
	if t.get("war", false):
		turf_l.text = who + " · CONTESTED"
		turf_l.add_theme_color_override("font_color", K.BAD)
	elif cap != "":
		var mine := cap == Game.my_gang()
		turf_l.text = who + (" · TAKING IT" if mine else " · UNDER ATTACK")
		turf_bar.visible = true
		turf_bar.value = float(t.get("c", 0)) if owner == "" or float(t.get("p", 0)) <= 0.0 else 100.0 - float(t.get("p", 0))
		var sb := turf_bar.get_theme_stylebox("fill") as StyleBoxFlat
		if sb: sb.bg_color = Game.crew_col(cap)
	else:
		turf_l.text = who

## A crew invites you: banner with Join.
func crew_invite(g: Dictionary, from: String) -> void:
	Sfx.ui("jingles_SAX03", -10.0)
	var p := PanelContainer.new()
	p.add_theme_stylebox_override("panel", K.panel_style(0.92, 6))
	p.set_anchors_preset(Control.PRESET_CENTER_TOP)
	p.position = Vector2(-330, 120)
	p.custom_minimum_size = Vector2(660, 0)
	var v := K.vbox(10)
	p.add_child(v)
	v.add_child(K.label("%s invites you to %s [%s]" % [from, g.get("name", ""), g.get("tag", "")], 26, K.TXT, K.f_bold))
	var h := K.hbox(12)
	v.add_child(h)
	h.add_child(K.button("Join the crew", "primary", func():
		Net.act("gang_join", {"g": g.id}, func(r):
			if r.ok: banner("CREW", "You're in %s" % g.get("name", ""), "hoodie")
			else: Game.world.reply_toast(r))
		p.queue_free(), 260))
	h.add_child(K.button("No thanks", "dark", func(): p.queue_free(), 200))
	top.add_child(p)
	get_tree().create_timer(30.0).timeout.connect(func(): if is_instance_valid(p): p.queue_free())

func crew_line(n: String, m: String) -> void:
	var tag := Game.crew_tag(Game.my_gang())
	feed(("[%s] %s: %s" % [tag, n, m]) if n != "" else ("[%s] %s" % [tag, m]))

func chat_line(n: String, m: String) -> void:
	if Game.settings.get("chat", true): feed("%s: %s" % [n, m])

func xp_popup(n: int, why: String) -> void:
	var l := K.label("+%d XP%s" % [n, ("  ·  " + why) if why != "" else ""], 24, K.ORANGE, K.f_head)
	l.set_anchors_preset(Control.PRESET_CENTER)
	l.position = Vector2(-200, -130)
	l.custom_minimum_size.x = 400
	l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	top.add_child(l)
	var tw := create_tween().set_parallel()
	tw.tween_property(l, "position:y", -180.0, 1.4).set_ease(Tween.EASE_OUT)
	tw.tween_property(l, "modulate:a", 0.0, 1.4).set_delay(0.6)
	tw.chain().tween_callback(l.queue_free)

## Where you are: the district name fades in under the top bar and away again.
var _place: Control
func place_name(t: String, sub: String) -> void:
	if is_instance_valid(_place): _place.queue_free()
	var v := K.vbox(0)
	v.set_anchors_preset(Control.PRESET_CENTER_TOP)
	v.position = Vector2(-300, 232)       # under the toasts (they stack down from 96), above the crosshair
	v.custom_minimum_size.x = 600
	v.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var tl := K.title(t, 40)
	tl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	tl.add_theme_constant_override("outline_size", 10)
	tl.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.55))
	v.add_child(tl)
	var bar := ColorRect.new()
	bar.color = K.ORANGE
	bar.custom_minimum_size = Vector2(90, 4)
	bar.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	bar.mouse_filter = Control.MOUSE_FILTER_IGNORE
	v.add_child(bar)
	var sl := K.label(sub, 20, Color(1, 1, 1, 0.92))
	sl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	sl.add_theme_constant_override("outline_size", 8)
	sl.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.5))
	v.add_child(sl)
	top.add_child(v)
	_place = v
	v.modulate.a = 0.0
	var tw := create_tween()
	tw.tween_property(v, "modulate:a", 1.0, 0.5)
	tw.tween_interval(2.6)
	tw.tween_property(v, "modulate:a", 0.0, 0.9)
	tw.tween_callback(v.queue_free)

func banner(t: String, sub: String, ic := "") -> void:
	var p := PanelContainer.new()
	var s := StyleBoxFlat.new()
	s.bg_color = Color(K.INK, 0.9)
	s.skew = Vector2(0.15, 0)
	s.border_width_bottom = 6
	s.border_color = K.ORANGE
	s.content_margin_left = 50
	s.content_margin_right = 50
	s.content_margin_top = 14
	s.content_margin_bottom = 14
	p.add_theme_stylebox_override("panel", s)
	p.set_anchors_preset(Control.PRESET_CENTER_TOP)
	p.position = Vector2(-320, 150)
	p.custom_minimum_size.x = 640
	p.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var v := K.vbox(0)
	var h := K.hbox(16)
	h.alignment = BoxContainer.ALIGNMENT_CENTER
	if ic != "": h.add_child(K.icon_rect(K.icon(ic), 44, K.ORANGE))
	var tl := K.title(t, 52)
	h.add_child(tl)
	v.add_child(h)
	var sl := K.label(sub, 22, K.TXT2)
	sl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	v.add_child(sl)
	p.add_child(v)
	top.add_child(p)
	p.scale = Vector2(0.9, 0.9)
	p.pivot_offset = Vector2(320, 50)
	p.modulate.a = 0
	var tw := create_tween()
	tw.tween_property(p, "modulate:a", 1.0, 0.2)
	tw.parallel().tween_property(p, "scale", Vector2.ONE, 0.25).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	tw.tween_interval(3.0)
	tw.tween_property(p, "modulate:a", 0.0, 0.4)
	tw.tween_callback(p.queue_free)

func alert(m: Dictionary) -> void:
	match m.get("k", ""):
		"crime":
			Sfx.ui("ui_bong_001", -2.0)
			toast("Dispatch: %s — %s" % [m.why, m.name], "bad")
		"breakin", "raid", "robbed":
			Sfx.ui("ui_glass_002", 0.0)
			banner("ALERT", m.m, "padlock")
		_: toast(m.get("m", "Alert"), "bad")

## City police line under the wanted chip ("" hides it).
func police_status(t: String, col: Color) -> void:
	if pol_l == null: return
	pol_l.visible = t != ""
	if pol_l.text != t: pol_l.text = t
	pol_l.add_theme_color_override("font_color", col)

## Being cuffed: progress 0..1 in the middle of the screen (< 0 hides it).
func cuffing(f: float) -> void:
	if absf(f - _cuff_shown) < 0.01: return
	_cuff_shown = f
	if f < 0.0:
		if cuff_box: cuff_box.visible = false
		return
	if cuff_box == null:
		cuff_box = K.vbox(6)
		cuff_box.set_anchors_preset(Control.PRESET_CENTER)
		cuff_box.position = Vector2(-210, -200)      # above the crosshair: the prompt sits below it
		cuff_box.custom_minimum_size = Vector2(420, 0)
		cuff_box.mouse_filter = Control.MOUSE_FILTER_IGNORE
		var l := K.label("GETTING CUFFED — HIT THEM OR RUN", 26, K.BAD, K.f_head)
		l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		l.add_theme_constant_override("outline_size", 8)
		l.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.6))
		cuff_box.add_child(l)
		cuff_bar = _bar(K.BAD, Vector2(420, 10))
		cuff_bar.max_value = 1.0
		cuff_box.add_child(cuff_bar)
		root.add_child(cuff_box)
	cuff_box.visible = true
	cuff_bar.value = clampf(f, 0.0, 1.0)

## Full-screen colour flash (taser hit).
func flash(col: Color) -> void:
	var r := ColorRect.new()
	r.color = col
	r.set_anchors_preset(Control.PRESET_FULL_RECT)
	r.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(r)
	create_tween().tween_property(r, "color:a", 0.0, 0.6).finished.connect(r.queue_free)

func hurt(dmg: int) -> void:
	var r := ColorRect.new()
	r.color = Color(0.8, 0.05, 0.05, clampf(dmg / 60.0, 0.15, 0.5))
	r.set_anchors_preset(Control.PRESET_FULL_RECT)
	r.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(r)
	create_tween().tween_property(r, "color:a", 0.0, 0.5).finished.connect(r.queue_free)

var _fade_id := 0
func fade(to_black: bool) -> void:
	_fade_id += 1
	var my := _fade_id
	var tw := create_tween()
	tw.tween_property(fade_rect, "color:a", 1.0 if to_black else 0.0, 0.3)
	await tw.finished
	if to_black:
		# safety net: never leave the screen black if whatever faded out doesn't fade back in
		get_tree().create_timer(5.0).timeout.connect(func():
			if my == _fade_id and fade_rect.color.a > 0.5: fade(false))

# --- full-screen states ---------------------------------------------------------------------------------
func show_down(by) -> void:
	if Holo.is_open(): close_sheet()
	var s := _sheet("You're down", "Everything you carried was dropped where you fell" + (" · by %s" % by if by else ""))
	s.get_meta("body").add_child(K.para("Cash and items not stored in a locker or the bank are in a bag at that spot for 6 minutes.", 22, K.TXT2))
	s.get_meta("body").add_child(K.button("Wake up at St. Agnes", "primary", func():
		Net.act("respawn", {})
		close_sheet(), 380))
	_modal(s)

func show_jail(secs: int, fine: int, seized: int, by: String) -> void:
	if Holo.is_open(): close_sheet()
	var s := _sheet("Arrested", "By %s · %d s in a cell" % [by, secs])
	var b: VBoxContainer = s.get_meta("body")
	b.add_child(K.label("Fine: %s   ·   Seized: %d illegal items" % [Game.money(fine), seized], 24, K.TXT))
	var l := K.title(str(secs), 120)
	b.add_child(l)
	_modal(s)
	var t := secs
	while t > 0 and is_instance_valid(l):
		await get_tree().create_timer(1.0).timeout
		t -= 1
		if is_instance_valid(l): l.text = str(t)
	if is_instance_valid(s): close_sheet()

func show_disconnected(reason: String) -> void:
	if Holo.is_open(): close_sheet()
	var s := _sheet("Disconnected", reason)
	s.get_meta("body").add_child(K.button("Back to menu", "primary", func():
		close_sheet()
		if Game.world: Game.world.detach_city()
		get_tree().change_scene_to_file("res://src/main.tscn"), 320))
	_modal(s)

# --- sheets (panels) ------------------------------------------------------------------------------------
## Full-screen panel with a big slanted title (the "HERO GALLERY" look) and an ESC/BACK chip.
func _sheet(t: String, sub := "") -> Control:
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	mouse_captured = false
	Game.world.player.move_in = Vector2.ZERO
	var s := Control.new()
	s.set_anchors_preset(Control.PRESET_FULL_RECT)
	s.mouse_filter = Control.MOUSE_FILTER_STOP
	var dim := ColorRect.new()
	dim.color = Color(0.03, 0.035, 0.05, 0.38)      # the holo screen supplies the dark background
	dim.set_anchors_preset(Control.PRESET_FULL_RECT)
	s.add_child(dim)
	var big := K.title(t, 96)
	big.add_theme_color_override("font_color", Color(1, 1, 1, 0.92))
	big.position = Vector2(60, 26)
	s.add_child(big)
	if sub != "":
		var sl := K.label(sub, 22, K.TXT2, K.f_bold)
		sl.position = Vector2(66, 136)
		s.add_child(sl)
	var scroll := ScrollContainer.new()
	scroll.set_anchors_preset(Control.PRESET_FULL_RECT)
	scroll.offset_left = 60
	scroll.offset_top = 180
	scroll.offset_right = -60
	scroll.offset_bottom = -84
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	s.add_child(scroll)
	var body := K.vbox(16)
	body.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	scroll.add_child(body)
	s.set_meta("body", body)
	var back := Button.new()
	back.flat = true
	back.focus_mode = Control.FOCUS_NONE
	back.set_anchors_preset(Control.PRESET_BOTTOM_RIGHT)
	back.position = Vector2(-230, -70)
	back.add_child(K.keychip("Esc", "Back"))
	back.custom_minimum_size = Vector2(180, 52)
	back.pressed.connect(func():
		if not s.get_meta("modal", false):
			Sfx.back()
			close_sheet())
	s.add_child(back)
	s.set_meta("back", back)
	var money_l := K.label(Game.money(Game.me.get("cash", 0)), 34, K.MONEY, K.f_title)
	money_l.set_anchors_preset(Control.PRESET_TOP_RIGHT)
	money_l.position = Vector2(-330, 40)
	money_l.custom_minimum_size.x = 270
	money_l.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	s.add_child(money_l)
	s.set_meta("money", money_l)
	s.theme = K.theme()
	sheet = s
	present(s)
	var tw := create_tween().set_parallel().set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	if int(Game.settings.get("motion", 1)) == 1:
		big.position.x = 20
		tw.tween_property(big, "position:x", 60.0, 0.32)
		scroll.offset_top = 220
		scroll.offset_bottom = -44
		tw.tween_property(scroll, "offset_top", 180.0, 0.3)
		tw.tween_property(scroll, "offset_bottom", -84.0, 0.3)
	UIW.stagger.call_deferred(body, 0.03, 18)
	Sfx.ui("ui_open_002", -8.0)
	return s

## Puts a full-screen panel on the 3D holo screen (opens it, or swaps content if one is up).
func present(c: Control) -> void:
	Holo.present(c, [root])

## Back (Android back gesture, Esc): closes the open panel, or cancels placing. False if nothing was open.
## Panels you must answer (down, arrested, disconnected) stay up.
func go_back() -> bool:
	if sheet:
		if not sheet.get_meta("modal", false):
			Sfx.back()
			close_sheet()
		return true
	if Holo.is_open():
		Holo.dismiss()
		return true
	var pl: Player = Game.world.player
	if pl.placing != "":
		pl.end_place()
		_show_place_bar(false)
		return true
	return false

## A panel that has to be answered: no Back chip.
func _modal(s: Control) -> void:
	s.set_meta("modal", true)
	if s.has_meta("back"): (s.get_meta("back") as Control).visible = false

func close_sheet() -> void:
	if sheet:
		sheet = null
		Holo.dismiss()

func _on_refresh(s: Control, f: Callable) -> void:
	s.set_meta("refresh", func():
		if s.has_meta("money"): (s.get_meta("money") as Label).text = Game.money(Game.me.get("cash", 0))
		f.call())

func _grid(cols := 6) -> GridContainer:
	var g := GridContainer.new()
	g.columns = cols
	g.add_theme_constant_override("h_separation", 18)
	g.add_theme_constant_override("v_separation", 18)
	return g

func _wrap_row() -> HFlowContainer:
	var f := HFlowContainer.new()
	f.add_theme_constant_override("h_separation", 18)
	f.add_theme_constant_override("v_separation", 18)
	return f

## A shop: slanted item cards. Tap a card to buy one.
func open_shop(kind: String, title_text: String) -> void:
	var s := _sheet(title_text, {"growshop": "Seeds, pots and lights. What you grow is your business.", "hardware": "Tools, locks and things that swing.",
		"electronics": "Crypto miners and exchange", "food": "Hot food restores health", "market": "Snacks and first aid"}.get(kind, ""))
	var body: VBoxContainer = s.get_meta("body")
	var row := _wrap_row()
	body.add_child(row)
	var fill := func():
		for c in row.get_children(): c.queue_free()
		var keys := []
		for k in Game.items:
			if Game.items[k].get("shop", "") == kind: keys.append(k)
		for k in keys:
			var it: Dictionary = Game.items[k]
			var lvl := int(it.get("lvl", 1))
			var locked := Game.level() < lvl
			var have := Game.inv_count(k)
			var foot := ("LV %d" % lvl) if locked else Game.money(it.price)
			var c := K.card(it.name + ("  ×%d" % have if have > 0 else ""), foot, K.CAT_COL.get(it.cat, K.LINE), K.item_icon(k), func(): _buy(k), 200, 230, locked)
			c.tooltip_text = it.get("desc", "")
			row.add_child(c)
	fill.call()
	_on_refresh(s, fill)
	if kind == "electronics":
		body.add_child(_btc_row())

func _buy(k: String) -> void:
	var it: Dictionary = Game.item(k)
	var n := 1
	if it.cat in ["seed", "supply", "food", "ammo"] and int(it.get("stack", 1)) >= 10: n = 5 if it.price < 20 else 1
	Net.act("buy", {"k": k, "n": n}, func(r):
		if r.ok:
			Sfx.cash()
			toast("Bought %s%s" % [it.name, " ×%d" % n if n > 1 else ""], "good")
		else: Game.world.reply_toast(r))

func _btc_row() -> Control:
	var h := K.hbox(18)
	var l := K.label("", 26, K.WARN, K.f_head)
	var upd := func(): l.text = "WALLET  %.5f BTC  ≈  %s" % [float(Game.me.get("btc", 0)), Game.money(float(Game.me.get("btc", 0)) * Game.btc)]
	upd.call()
	h.add_child(l)
	h.add_child(K.button("Sell all to bank", "secondary", func():
		Net.act("sellbtc", {}, func(r):
			if r.ok:
				Sfx.cash()
				toast("Sold for %s — sent to your bank" % Game.money(r.usd), "good")
			else: Game.world.reply_toast(r)), 280))
	return h

func open_panel(name: String) -> void:
	match name:
		"bank": _bank()
		"locker": _locker()
		"police": _police()
		"jobs": _jobs()
		"cars": _cars()
		"clothing": _clothing()
		"pawn": _pawn()
		"cashier": _casino()

func _bank() -> void:
	var s := _sheet("Calder Savings", "Money in the bank is safe. Cash in your pocket drops when you go down.")
	var b: VBoxContainer = s.get_meta("body")
	var info := K.label("", 34, K.TXT, K.f_head)
	b.add_child(info)
	var row := K.hbox(14)
	b.add_child(row)
	for amt in [100, 1000, 10000]:
		row.add_child(K.button("Deposit %s" % Game.money(amt), "secondary", func(): _bank_act("deposit", amt), 220))
	row.add_child(K.button("Deposit all", "primary", func(): _bank_act("deposit", 1e9), 220))
	var row2 := K.hbox(14)
	b.add_child(row2)
	for amt in [100, 1000, 10000]:
		row2.add_child(K.button("Withdraw %s" % Game.money(amt), "dark", func(): _bank_act("withdraw", amt), 220))
	b.add_child(_btc_row())
	var f := func(): info.text = "CASH %s     BANK %s" % [Game.money(Game.me.get("cash", 0)), Game.money(Game.me.get("bank", 0))]
	f.call()
	_on_refresh(s, f)

func _bank_act(a: String, n: float) -> void:
	Net.act(a, {"n": n}, func(r):
		if r.ok: Sfx.cash()
		else: Game.world.reply_toast(r))

func _locker() -> void:
	var s := _sheet("SafeKeep Locker", "Store items here to keep them. Anything in your pockets can be lost.")
	var b: VBoxContainer = s.get_meta("body")
	var cols := K.hbox(40)
	b.add_child(cols)
	var left := K.vbox(10)
	var right := K.vbox(10)
	cols.add_child(left)
	cols.add_child(right)
	var f := func():
		for c in left.get_children(): c.queue_free()
		for c in right.get_children(): c.queue_free()
		left.add_child(K.head("Pockets", 28, K.TXT2))
		right.add_child(K.head("Locker", 28, K.TXT2))
		for k in Game.me.get("inv", {}):
			if Game.item(k).get("keep", false): continue
			left.add_child(_row_item(k, int(Game.me.inv[k]), "Store", func(): Net.act("stash", {"k": k, "n": 999}, Game.world.reply_toast)))
		for k in Game.me.get("stash", {}):
			right.add_child(_row_item(k, int(Game.me.stash[k]), "Take", func(): Net.act("unstash", {"k": k, "n": 999}, Game.world.reply_toast)))
	f.call()
	_on_refresh(s, f)

func _row_item(k: String, n: int, act: String, cb: Callable) -> Control:
	var h := K.hbox(14)
	h.custom_minimum_size = Vector2(560, 60)
	h.add_child(K.icon_rect(K.item_icon(k), 40, K.CAT_COL.get(Game.item(k).cat, K.TXT)))
	var l := K.label("%s  ×%d" % [Game.item(k).name, n], 24, K.TXT, K.f_bold)
	l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	h.add_child(l)
	h.add_child(K.button(act, "secondary", cb, 140))
	return h

func _police() -> void:
	var s := _sheet("CPD Precinct 4", "Officers can only act on people who are WANTED — caught in the act.")
	var b: VBoxContainer = s.get_meta("body")
	var lvl := Game.level()
	var on: bool = Game.me.get("duty", false)
	b.add_child(K.para("Pay: $25 / minute on duty (Sergeant $45). You get a baton, a service pistol and the dispatch radio.\nHurting anyone who isn't wanted is blocked. Raids need a warrant: the owner must be wanted.", 22, K.TXT2))
	if lvl < 5: b.add_child(K.label("Requires level 5. You are level %d." % lvl, 26, K.BAD, K.f_head))
	b.add_child(K.button("Go off duty" if on else "Go on duty", "danger" if on else "primary", func():
		Net.act("duty", {"on": not on}, func(r):
			Game.world.reply_toast(r)
			if r.ok: close_sheet()), 300))

func _jobs() -> void:
	var s := _sheet("City Job Center", "Honest money. Better jobs unlock as you level up.")
	var b: VBoxContainer = s.get_meta("body")
	var row := _wrap_row()
	b.add_child(row)
	for k in Game.jobs:
		var j: Dictionary = Game.jobs[k]
		var locked := Game.level() < int(j.lvl)
		var cb := func(): pass
		if k == "courier":
			cb = func():
				Net.act("courier", {}, func(r):
					if r.ok:
						toast("Package picked up — follow the beam to the address", "good")
						close_sheet()
					else: Game.world.reply_toast(r))
		elif k == "police" or k == "sergeant":
			cb = func(): toast("Report to CPD Precinct 4", "info")
		var c := K.card(j.name, ("LV %d" % int(j.lvl)) if locked else "OPEN", K.BLUE if not locked else K.LINE, K.icon("cardboard-box-closed" if k == "courier" else "police-badge"), cb, 240, 250, locked)
		c.tooltip_text = j.desc
		row.add_child(c)
	var job = Game.me.get("job")
	if job is Dictionary:
		b.add_child(K.label("Current delivery: %s" % job.get("label", ""), 24, K.WARN, K.f_bold))

func _cars() -> void:
	var s := _sheet("Calder Motors", "Bought cars are yours to call from your phone.")
	var row := _wrap_row()
	s.get_meta("body").add_child(row)
	for k in Game.cars:
		var c: Dictionary = Game.cars[k]
		if c.get("police", false): continue
		var owned: bool = k in Game.me.get("cars", [])
		var locked := Game.level() < int(c.get("lvl", 1))
		var foot := "OWNED" if owned else (("LV %d" % int(c.lvl)) if locked else Game.money(c.price))
		row.add_child(K.card(c.name, foot, K.GOOD if owned else K.ORANGE, K.icon("city-car"), func():
			if owned: return
			Net.act("buycar", {"k": k}, func(r):
				if r.ok:
					Sfx.cash()
					banner("NEW CAR", c.name, "city-car")
				else: Game.world.reply_toast(r)), 220, 230, locked))

func _clothing() -> void:
	Wardrobe.open(self, true)

func _pawn() -> void:
	var s := _sheet("Lucky Pawn", "We buy almost anything. No questions — except about drugs.")
	var b: VBoxContainer = s.get_meta("body")
	var list := K.vbox(10)
	b.add_child(list)
	var f := func():
		for c in list.get_children(): c.queue_free()
		for k in Game.me.get("inv", {}):
			var it: Dictionary = Game.item(k)
			if int(it.get("sell", 0)) <= 0: continue
			list.add_child(_row_item(k, int(Game.me.inv[k]), "Sell %s" % Game.money(it.sell), func(): Net.act("sell", {"k": k, "n": 1}, func(r):
				if r.ok: Sfx.cash()
				else: Game.world.reply_toast(r))))
		if list.get_child_count() == 0: list.add_child(K.label("Nothing they'd buy. Bring valuables, tools, furniture or weapons.", 22, K.TXT2))
	f.call()
	_on_refresh(s, f)

func _casino() -> void:
	var s := _sheet("The Velvet Ace", "Bets are taken from your cash. Real odds, server-side.")
	var row := _wrap_row()
	s.get_meta("body").add_child(row)
	row.add_child(K.card("Slots", "FROM $5", K.ORANGE, K.icon("slot-machine"), func(): Casino.open_slots(self), 230, 250))
	row.add_child(K.card("Roulette", "EUROPEAN", K.BAD, K.icon("rolling-dices"), func(): Casino.open_roulette(self), 230, 250))
	row.add_child(K.card("Blackjack", "3:2", K.GOOD, K.icon("poker-hand"), func(): Casino.open_blackjack(self), 230, 250))

## Seed picker for an empty pot.
func open_seed_picker(uid: String, pid: String) -> void:
	var s := _sheet("Plant", "Pick seeds from your pockets")
	var row := _wrap_row()
	s.get_meta("body").add_child(row)
	var any := false
	for k in Game.me.get("inv", {}):
		var it: Dictionary = Game.item(k)
		if it.cat != "seed": continue
		any = true
		var g: Dictionary = it.grow
		row.add_child(K.card(it.name.replace(" Seeds", ""), "%d MIN · %d–%d" % [int(g.time / 60), int(g.yield[0]), int(g.yield[1])], K.CAT_COL.seed, K.item_icon(k), func():
			close_sheet()
			Game.world.player.channel(1.5, "Planting", func():
				Net.act("plant", {"u": uid, "id": pid, "seed": k}, func(r):
					if r.ok: toast("Planted. Keep it watered.", "good")
					else: Game.world.reply_toast(r)))
			Game.world.player.do_anim("plant"), 220, 230))
	if not any: s.get_meta("body").add_child(K.label("You have no seeds. Green Thumb Supply sells them.", 24, K.TXT2))

func open_elevator(e) -> void:
	var s := _sheet("Elevator", e.b.get("name", "") if e.b.get("name", "") != "" else "Choose a floor")
	var row := _wrap_row()
	s.get_meta("body").add_child(row)
	for f in e.floors():
		var here: bool = int(f.i) == e.level
		var b := K.button(f.name if not here else f.name + " ·", "primary" if not here else "dark", func():
			close_sheet()
			e.ride(int(f.i)), 220)
		b.disabled = here
		row.add_child(b)

func confirm_claim(uid: String) -> void:
	var u: Dictionary = Game.unit(uid)
	var s := _sheet("Claim", "%s · %s m² · %s" % [u.get("label", ""), u.get("area", 0), u.get("type", "").capitalize()])
	var b: VBoxContainer = s.get_meta("body")
	b.add_child(K.para("The door locks for you while you're online. If you leave the game you have 15 minutes to come back, then the place resets and your things return to your pockets. Others can still break in.", 22, K.TXT2))
	var t := K.title(Game.money(u.get("price", 0)), 84)
	t.add_theme_color_override("font_color", K.MONEY)
	b.add_child(t)
	b.add_child(K.button("Claim for %s" % Game.money(u.get("price", 0)), "primary", func():
		Net.act("claim", {"u": uid}, func(r):
			if r.ok:
				close_sheet()
				Sfx.ui("jingles_SAX07", -6.0)
				banner("CLAIMED", u.get("label", "") + " is yours while you're online", "key")
			else: Game.world.reply_toast(r)), 360))

func open_chat() -> void:
	var s := _sheet("Chat", "Local chat — people within 40 m hear you")
	var b: VBoxContainer = s.get_meta("body")
	var le := LineEdit.new()
	le.max_length = 140
	le.custom_minimum_size = Vector2(1000, 64)
	le.placeholder_text = "Say something…"
	b.add_child(le)
	var crew := Game.my_gang() != ""
	var to_crew := [false]
	var send := func():
		var t := le.text.strip_edges()
		if t != "": Net.act("gang_chat" if to_crew[0] else "chat", {"m": t}, func(r): if not r.ok: Game.world.reply_toast(r))
		close_sheet()
	le.text_submitted.connect(func(_t): send.call())
	var row := K.hbox(12)
	b.add_child(row)
	row.add_child(K.button("Say nearby", "primary", send, 240))
	if crew:
		row.add_child(K.button("Tell the crew", "secondary", func():
			to_crew[0] = true
			send.call(), 260))
	le.grab_focus()

func open_phone() -> void:
	Phone.open(self)
