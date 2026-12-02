class_name UIW
extends RefCounted
## Animated widgets in the TURF style: progress ring, slanted progress bar with percentage, slider,
## segmented choice, press/appear animations. Shapes are drawn (no bitmaps) so they stay crisp at any DPI.

const K = preload("res://src/ui/kit.gd")

## Seconds scaled by the "motion" setting (0 = reduced: near-instant, no bounces).
static func dur(s: float) -> float:
	return s if int(Game.settings.get("motion", 1)) == 1 else s * 0.25

## Pop-in for any control: fade + slide up a little (+ optional delay for staggered lists).
static func appear(c: CanvasItem, delay := 0.0, dist := 18.0) -> void:
	if not is_instance_valid(c): return
	var ctl := c as Control
	c.modulate.a = 0.0
	var tw := c.create_tween().set_parallel(true).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	tw.tween_property(c, "modulate:a", 1.0, dur(0.22)).set_delay(dur(delay))
	if ctl and int(Game.settings.get("motion", 1)) == 1:
		ctl.set_meta("_y0", ctl.position.y)
		var y0 := ctl.position.y
		ctl.position.y = y0 + dist
		tw.tween_property(ctl, "position:y", y0, dur(0.28)).set_delay(dur(delay))

## Staggered appear of a container's children.
static func stagger(box: Node, step := 0.035, max_items := 14) -> void:
	var i := 0
	for c in box.get_children():
		if c is CanvasItem:
			# containers re-layout children, so animate opacity + scale instead of position
			(c as CanvasItem).modulate.a = 0.0
			var tw := (c as CanvasItem).create_tween()
			tw.tween_property(c, "modulate:a", 1.0, dur(0.2)).set_delay(dur(minf(i, max_items) * step))
			i += 1

## Squash on press, spring back on release.
static func press_anim(b: BaseButton) -> void:
	b.button_down.connect(func():
		b.pivot_offset = b.size / 2.0
		var s0: Vector2 = b.get_meta("_s", Vector2.ONE)
		b.create_tween().tween_property(b, "scale", s0 * 0.94, dur(0.06)))
	b.button_up.connect(func():
		b.pivot_offset = b.size / 2.0
		var s0: Vector2 = b.get_meta("_s", Vector2.ONE)
		b.create_tween().set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT).tween_property(b, "scale", s0, dur(0.22)))

## Number that rolls to its new value (money, XP).
static func roll(l: Label, from: float, to: float, fmt: Callable, secs := 0.45) -> void:
	if from == to or int(Game.settings.get("motion", 1)) == 0:
		l.text = fmt.call(to)
		return
	var tw := l.create_tween().set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	tw.tween_method(func(v: float): l.text = fmt.call(v), from, to, secs)

# --- progress ring ----------------------------------------------------------------------------------
class Ring extends Control:
	var value := 0.0:            # 0..1
		set(v):
			value = clampf(v, 0.0, 1.0)
			queue_redraw()
	var spinning := false        # indeterminate: a rotating arc
	var col := Color("f29a2e")
	var track := Color(1, 1, 1, 0.14)
	var width := 7.0
	var show_pct := true
	var _a := 0.0
	var _pct: Label

	func _init(sz := 96.0, w := 7.0) -> void:
		custom_minimum_size = Vector2(sz, sz)
		size = custom_minimum_size
		width = w
		mouse_filter = Control.MOUSE_FILTER_IGNORE
		_pct = Label.new()
		_pct.add_theme_font_override("font", load("res://assets/fonts/BarlowCondensed-ExtraBoldItalic.ttf"))
		_pct.add_theme_font_size_override("font_size", int(sz * 0.3))
		_pct.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		_pct.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		_pct.set_anchors_preset(Control.PRESET_FULL_RECT)
		_pct.mouse_filter = Control.MOUSE_FILTER_IGNORE
		add_child(_pct)

	func _process(d: float) -> void:
		if spinning:
			_a = fmod(_a + d * 5.5, TAU)
			queue_redraw()

	func _draw() -> void:
		var c := size / 2.0
		var r := minf(size.x, size.y) / 2.0 - width
		draw_arc(c, r, 0, TAU, 64, track, width, true)
		if spinning:
			draw_arc(c, r, _a, _a + PI * 0.6, 32, col, width, true)
		elif value > 0.0:
			draw_arc(c, r, -PI / 2, -PI / 2 + TAU * value, maxi(8, int(64 * value)), col, width, true)
		_pct.visible = show_pct and not spinning
		_pct.text = "%d%%" % int(round(value * 100.0))

# --- slanted progress bar -----------------------------------------------------------------------------
class Bar extends Control:
	var value := 0.0:
		set(v):
			var nv := clampf(v, 0.0, 1.0)
			if smooth and is_inside_tree():
				create_tween().set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT).tween_property(self, "_shown", nv, UIW.dur(0.35))
			else:
				_shown = nv
			value = nv
	var _shown := 0.0:
		set(v):
			_shown = v
			queue_redraw()
	var col := Color("f29a2e")
	var bg := Color(1, 1, 1, 0.12)
	var skew := 10.0
	var smooth := true
	var shine := true
	var _t := 0.0

	func _init(w := 600.0, h := 14.0) -> void:
		custom_minimum_size = Vector2(w, h)
		mouse_filter = Control.MOUSE_FILTER_IGNORE

	func _process(d: float) -> void:
		if shine and _shown > 0.0 and _shown < 1.0:
			_t = fmod(_t + d * 0.6, 1.4)
			queue_redraw()

	func _para(x0: float, x1: float, c: Color) -> void:
		var h := size.y
		draw_colored_polygon(PackedVector2Array([Vector2(x0 + skew, 0), Vector2(x1 + skew, 0), Vector2(x1, h), Vector2(x0, h)]), c)

	func _draw() -> void:
		var w := size.x - skew
		_para(0, w, bg)
		if _shown > 0.0:
			_para(0, w * _shown, col)
			if shine and _shown < 1.0:
				var sx := w * _shown * (_t - 0.2)
				if sx > 0 and sx < w * _shown - 30:
					_para(sx, sx + 30, Color(1, 1, 1, 0.18))

# --- slider -------------------------------------------------------------------------------------------
class TSlider extends Control:
	signal changed(v: float)
	var min_v := 0.0
	var max_v := 1.0
	var step := 0.05
	var value := 0.0
	var fmt: Callable
	var col := Color("f29a2e")
	var _drag := false
	var _lbl: Label

	func _init(w := 520.0) -> void:
		custom_minimum_size = Vector2(w, 60)
		mouse_filter = Control.MOUSE_FILTER_STOP
		_lbl = Label.new()
		_lbl.add_theme_font_override("font", load("res://assets/fonts/BarlowCondensed-BoldItalic.ttf"))
		_lbl.add_theme_font_size_override("font_size", 28)
		_lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		_lbl.custom_minimum_size = Vector2(96, 60)
		_lbl.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		_lbl.mouse_filter = Control.MOUSE_FILTER_IGNORE
		add_child(_lbl)

	func setup(a: float, b: float, st: float, v: float, f: Callable) -> TSlider:
		min_v = a
		max_v = b
		step = st
		value = v
		fmt = f
		_sync()
		return self

	func _sync() -> void:
		_lbl.text = fmt.call(value) if fmt.is_valid() else str(value)
		_lbl.position = Vector2(size.x - 96, 0)
		queue_redraw()

	func _notification(what: int) -> void:
		if what == NOTIFICATION_RESIZED: _sync()

	func _track() -> Rect2:
		return Rect2(10, size.y / 2.0 - 5, size.x - 130, 10)

	func _gui_input(e: InputEvent) -> void:
		var pressed := false
		var pos := Vector2.ZERO
		if e is InputEventMouseButton and e.button_index == MOUSE_BUTTON_LEFT:
			_drag = e.pressed
			pressed = e.pressed
			pos = e.position
		elif (e is InputEventMouseMotion and _drag) or (e is InputEventScreenDrag):
			pressed = true
			pos = e.position
		elif e is InputEventScreenTouch:
			_drag = e.pressed
			pressed = e.pressed
			pos = e.position
		if pressed:
			var r := _track()
			var f := clampf((pos.x - r.position.x) / r.size.x, 0.0, 1.0)
			var v := snappedf(lerpf(min_v, max_v, f), step)
			if v != value:
				value = v
				_sync()
				changed.emit(v)
			accept_event()

	func _draw() -> void:
		var r := _track()
		var f := inverse_lerp(min_v, max_v, value)
		draw_rect(r, Color(1, 1, 1, 0.14))
		draw_rect(Rect2(r.position, Vector2(r.size.x * f, r.size.y)), col)
		var hx := r.position.x + r.size.x * f
		var hh := 34.0
		var sk := 6.0
		var y0 := size.y / 2.0 - hh / 2.0
		draw_colored_polygon(PackedVector2Array([Vector2(hx - 6 + sk, y0), Vector2(hx + 6 + sk, y0), Vector2(hx + 6 - sk, y0 + hh), Vector2(hx - 6 - sk, y0 + hh)]), Color("f2f2ee"))

## Segmented choice: a row of slanted buttons, the chosen one lit. Returns the row.
static func seg(options: Array, current: int, cb: Callable, w := 150) -> HBoxContainer:
	var row := K.hbox(8)
	var paint := func(sel: int):
		for i in row.get_child_count():
			var b: Button = row.get_child(i)
			b.modulate = Color.WHITE if i == sel else Color(1, 1, 1, 0.55)
			var s: StyleBoxFlat = b.get_theme_stylebox("normal").duplicate()
			s.bg_color = K.ORANGE if i == sel else K.SURF2
			b.add_theme_stylebox_override("normal", s)
			b.add_theme_stylebox_override("hover", s)
			b.add_theme_color_override("font_color", Color("1b1206") if i == sel else K.TXT)
			b.add_theme_color_override("font_hover_color", Color("1b1206") if i == sel else K.TXT)
	for i in options.size():
		var b := K.button(str(options[i]), "dark", Callable(), w)
		b.pressed.connect(func():
			Sfx.click()
			paint.call(i)
			cb.call(i))
		press_anim(b)
		row.add_child(b)
	paint.call(current)
	return row
