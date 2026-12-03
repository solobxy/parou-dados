class_name W
extends RefCounted
## Peças de interface reutilizáveis: botões chanfrados, separadores, barras, palcos 3D (arma e agente).

static func btn(text: String, size := Vector2(200, 52), primary := false, cb := Callable()) -> Button:
	var b := Button.new()
	b.text = text
	b.custom_minimum_size = size
	b.size = size
	b.add_theme_font_override("font", UI.font("display" if primary else "cond"))
	b.add_theme_font_size_override("font_size", 26 if primary else 17)
	b.add_theme_color_override("font_color", UI.INK if primary else UI.TEXT)
	b.add_theme_color_override("font_hover_color", UI.INK if primary else UI.TEXT)
	b.add_theme_color_override("font_pressed_color", UI.INK if primary else UI.TEXT)
	var base := UI.ENEMY if primary else Color(1, 1, 1, 0.05)
	b.add_theme_stylebox_override("normal", UI.box(base, Color(1, 1, 1, 0.0 if primary else 0.16), 0 if primary else 1))
	b.add_theme_stylebox_override("hover", UI.box(base.lightened(0.08) if primary else Color(1, 1, 1, 0.09), Color(1, 1, 1, 0.3), 0 if primary else 1))
	b.add_theme_stylebox_override("pressed", UI.box(base.darkened(0.12) if primary else Color(1, 1, 1, 0.14), UI.ALLY, 0 if primary else 1))
	b.add_theme_stylebox_override("disabled", UI.box(Color(1, 1, 1, 0.04), UI.LINE, 1))
	b.add_theme_stylebox_override("focus", StyleBoxEmpty.new())
	b.pivot_offset = size / 2.0
	b.button_down.connect(func():
		Sfx.play("click", -8.0)
		var t := b.create_tween(); t.tween_property(b, "scale", Vector2(0.97, 0.97), 0.06))
	b.button_up.connect(func():
		var t := b.create_tween(); t.tween_property(b, "scale", Vector2.ONE, 0.12).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT))
	if cb.is_valid(): b.pressed.connect(cb)
	return b

static func slider(label: String, v: float, lo: float, hi: float, step: float, fmt: String, cb: Callable) -> Control:
	var row := HBoxContainer.new()
	row.custom_minimum_size = Vector2(560, 46)
	row.add_theme_constant_override("separation", 16)
	var l := UI.label(label, "body", 17, UI.TEXT)
	l.custom_minimum_size = Vector2(220, 0)
	l.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	row.add_child(l)
	var s := HSlider.new()
	s.min_value = lo; s.max_value = hi; s.step = step; s.value = v
	s.custom_minimum_size = Vector2(240, 40)
	s.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	s.add_theme_stylebox_override("slider", UI.box(Color(1, 1, 1, 0.12)))
	s.add_theme_stylebox_override("grabber_area", UI.box(UI.ALLY))
	s.add_theme_stylebox_override("grabber_area_highlight", UI.box(UI.ALLY))
	row.add_child(s)
	var val := UI.label(fmt % v, "cond", 18, UI.ALLY)
	val.custom_minimum_size = Vector2(70, 0)
	val.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	row.add_child(val)
	s.value_changed.connect(func(x):
		val.text = fmt % x
		cb.call(x))
	return row

static func toggle(label: String, on: bool, cb: Callable) -> Control:
	var row := HBoxContainer.new()
	row.custom_minimum_size = Vector2(560, 46)
	var l := UI.label(label, "body", 17, UI.TEXT)
	l.custom_minimum_size = Vector2(236, 0)
	l.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	row.add_child(l)
	var c := CheckButton.new()
	c.button_pressed = on
	c.focus_mode = Control.FOCUS_NONE
	c.toggled.connect(func(x): Sfx.play("switch", -10.0); cb.call(x))
	row.add_child(c)
	return row

static func choice(label: String, opts: Array, cur: int, cb: Callable) -> Control:
	var row := HBoxContainer.new()
	row.custom_minimum_size = Vector2(560, 46)
	row.add_theme_constant_override("separation", 8)
	var l := UI.label(label, "body", 17, UI.TEXT)
	l.custom_minimum_size = Vector2(228, 0)
	l.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	row.add_child(l)
	var group := ButtonGroup.new()
	for i in opts.size():
		var b := Button.new()
		b.text = str(opts[i])
		b.toggle_mode = true
		b.button_group = group
		b.button_pressed = i == cur
		b.custom_minimum_size = Vector2(76, 38)
		b.focus_mode = Control.FOCUS_NONE
		b.add_theme_font_override("font", UI.font("cond"))
		b.add_theme_font_size_override("font_size", 15)
		b.add_theme_stylebox_override("normal", UI.box(Color(1, 1, 1, 0.05), Color(1, 1, 1, 0.14), 1))
		b.add_theme_stylebox_override("hover", UI.box(Color(1, 1, 1, 0.09), Color(1, 1, 1, 0.24), 1))
		b.add_theme_stylebox_override("pressed", UI.box(Color(UI.ALLY, 0.2), UI.ALLY, 1))
		b.add_theme_stylebox_override("focus", StyleBoxEmpty.new())
		var idx := i
		b.pressed.connect(func(): Sfx.play("switch", -10.0); cb.call(idx))
		row.add_child(b)
	return row

## palco 3D com uma arma a rodar devagar (loja, coleção)
class WeaponStage extends SubViewportContainer:
	var vp: SubViewport
	var pivot: Node3D
	var gun: Node3D
	var spin := 0.25
	var key := ""
	var skin := ""
	func _init() -> void:
		stretch = true
		mouse_filter = Control.MOUSE_FILTER_PASS
		vp = SubViewport.new()
		vp.own_world_3d = true
		vp.transparent_bg = true
		vp.msaa_3d = Viewport.MSAA_4X
		add_child(vp)
		var cam := Camera3D.new()
		cam.position = Vector3(0, 0.05, 1.6)
		cam.fov = 30
		vp.add_child(cam)
		var k := DirectionalLight3D.new(); k.rotation_degrees = Vector3(-35, 25, 0); k.light_energy = 1.5; vp.add_child(k)
		var r := DirectionalLight3D.new(); r.rotation_degrees = Vector3(-10, 200, 0); r.light_energy = 1.2; r.light_color = Color(0.6, 0.85, 1.0); vp.add_child(r)
		var env := WorldEnvironment.new()
		var e := Environment.new()
		e.background_mode = Environment.BG_CLEAR_COLOR
		e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
		e.ambient_light_color = Color(0.5, 0.55, 0.65); e.ambient_light_energy = 0.55
		e.tonemap_mode = Environment.TONE_MAPPER_FILMIC
		e.glow_enabled = true; e.glow_intensity = 0.5
		env.environment = e
		vp.add_child(env)
		pivot = Node3D.new()
		vp.add_child(pivot)
	func show_weapon(k: String, s := "") -> void:
		if k == key and s == skin and gun: return
		key = k; skin = s
		if gun: gun.queue_free()
		gun = WeaponModels.make(k, s)
		pivot.add_child(gun)
		var aabb := AABB()
		var first := true
		for mi in gun.find_children("*", "MeshInstance3D", true, false):
			var a: AABB = (mi as MeshInstance3D).transform * (mi as MeshInstance3D).get_aabb()
			aabb = a if first else aabb.merge(a)
			first = false
		var L := maxf(aabb.size.z, 0.2)
		gun.scale = Vector3.ONE * (0.95 / L)
		gun.position = -aabb.get_center() * gun.scale.x
		gun.rotation_degrees = Vector3(0, 0, 0)
		pivot.rotation_degrees = Vector3(8, 90, 0)
	func _process(d: float) -> void:
		if pivot: pivot.rotation.y += d * spin
