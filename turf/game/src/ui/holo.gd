class_name Holo
extends CanvasLayer
## Menus as a curved holographic screen in 3D (in the spirit of The Division): the panel is rendered into
## a viewport and mapped onto a concave cylinder seen from slightly behind its axis, so the sides lean
## towards you. Behind it: a blurred still of the game, a grid floor and drifting particles that give
## depth with a slow camera sway. Touches are ray-cast onto the curve and passed to the panel.
## While open the game world stops rendering (big battery/GPU saving).

const K = preload("res://src/ui/kit.gd")
const R := 3.0          # cylinder radius (m)
const D := 1.2          # camera distance behind the axis
static var inst: Holo

var bg: TextureRect
var container: SubViewportContainer
var world_vp: SubViewport
var ui_vp: SubViewport
var ui_root: Control
var cam: Camera3D
var screen: MeshInstance3D
var catcher: Control
var content: Control
var A := 0.6            # half angle of the curve (rad)
var H := 1.5            # screen height (m)
var _t := 0.0
var _closing := false
var _main_vp: Viewport
var _hidden: Array = []   # canvas items hidden while open (HUD)

## Shows `c` on the holo screen (opening it if needed, or swapping the current content smoothly).
static func present(c: Control, hide_nodes: Array = []) -> Holo:
	if inst and is_instance_valid(inst) and not inst._closing:
		inst._swap(c)
		return inst
	var h := Holo.new()
	h.layer = 20
	inst = h
	(Engine.get_main_loop() as SceneTree).root.add_child(h)
	h._open(c, hide_nodes)
	return h

static func is_open() -> bool:
	return inst != null and is_instance_valid(inst) and not inst._closing

## Closes with the exit animation; frees the content.
static func dismiss() -> void:
	if inst and is_instance_valid(inst): inst._close()

func _open(c: Control, hide_nodes: Array) -> void:
	_main_vp = get_viewport()
	var vis := _main_vp.get_visible_rect().size
	var low := int(Game.settings.get("quality", 1)) == 0
	var base := ColorRect.new()
	base.color = Color(0.025, 0.03, 0.04, 0.0)
	base.set_anchors_preset(Control.PRESET_FULL_RECT)
	base.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(base)
	create_tween().tween_property(base, "color:a", 0.96, UIW.dur(0.2))
	# blurred still of the game behind everything (captured on the next clean frame, HUD hidden)
	bg = TextureRect.new()
	bg.set_anchors_preset(Control.PRESET_FULL_RECT)
	bg.mouse_filter = Control.MOUSE_FILTER_IGNORE
	bg.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	bg.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	bg.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	var sh := Shader.new()
	sh.code = """shader_type canvas_item;
uniform float amount = 0.0;
void fragment(){
	vec3 c = textureLod(TEXTURE, UV, 3.5 * amount).rgb;
	float v = smoothstep(1.15, 0.25, length(UV - vec2(0.5)));
	c *= mix(1.0, 0.32, amount) * mix(0.55, 1.0, v);
	c += vec3(0.95, 0.55, 0.15) * 0.05 * amount * (1.0 - v);
	COLOR = vec4(c, 1.0);
}"""
	var bm := ShaderMaterial.new()
	bm.shader = sh
	bg.material = bm
	add_child(bg)
	# the 3D stage
	container = SubViewportContainer.new()
	container.set_anchors_preset(Control.PRESET_FULL_RECT)
	container.stretch = true
	container.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(container)
	world_vp = SubViewport.new()
	world_vp.own_world_3d = true
	world_vp.transparent_bg = true
	world_vp.msaa_3d = Viewport.MSAA_DISABLED if low else Viewport.MSAA_2X
	world_vp.handle_input_locally = false
	world_vp.gui_disable_input = true
	container.add_child(world_vp)
	var we := WorldEnvironment.new()
	var env := Environment.new()
	env.background_mode = Environment.BG_CLEAR_COLOR
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color.WHITE
	we.environment = env
	world_vp.add_child(we)
	cam = Camera3D.new()
	cam.position = Vector3(0, 0, D)
	world_vp.add_child(cam)
	# the panel's own viewport, supersampled for crisp text on the curve
	ui_vp = SubViewport.new()
	ui_vp.transparent_bg = true
	ui_vp.size = Vector2i(vis * (1.0 if low else 1.5))
	ui_vp.size_2d_override = Vector2i(vis)
	ui_vp.size_2d_override_stretch = true
	ui_vp.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	ui_vp.handle_input_locally = true
	add_child(ui_vp)
	ui_root = Control.new()
	ui_root.size = vis
	ui_root.theme = K.theme()
	ui_vp.add_child(ui_root)
	_fit(vis)
	screen = MeshInstance3D.new()
	screen.mesh = _curve_mesh()
	var sm := StandardMaterial3D.new()
	sm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	sm.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	sm.albedo_texture = ui_vp.get_texture()
	sm.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR
	sm.cull_mode = BaseMaterial3D.CULL_DISABLED
	screen.material_override = sm
	world_vp.add_child(screen)
	_depth_props()
	# input catcher on top
	catcher = Control.new()
	catcher.set_anchors_preset(Control.PRESET_FULL_RECT)
	catcher.mouse_filter = Control.MOUSE_FILTER_STOP
	catcher.gui_input.connect(_on_input)
	add_child(catcher)
	for n in hide_nodes:
		if is_instance_valid(n) and n.visible:
			n.visible = false
			_hidden.append(n)
	_capture_bg()
	content = c
	ui_root.add_child(c)
	# entrance: background blurs in, the screen flies forward and settles
	var full := int(Game.settings.get("motion", 1)) == 1
	screen.position = Vector3(0, 0, -0.9 if full else 0.0)
	screen.rotation = Vector3(0, deg_to_rad(9.0) if full else 0.0, 0)
	sm.albedo_color = Color(1, 1, 1, 0)
	var tw := create_tween().set_parallel().set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	tw.tween_property(sm, "albedo_color:a", 1.0, UIW.dur(0.22))
	tw.tween_property(screen, "position:z", 0.0, UIW.dur(0.42))
	tw.tween_property(screen, "rotation:y", 0.0, UIW.dur(0.5))
	tw.tween_method(func(v: float): bm.set_shader_parameter("amount", v), 0.0, 1.0, UIW.dur(0.3))

func _capture_bg() -> void:
	if DisplayServer.get_name() == "headless":
		_main_vp.disable_3d = true
		return
	bg.modulate.a = 0.0
	await RenderingServer.frame_post_draw
	if _closing or not is_instance_valid(bg): return
	var img := _main_vp.get_texture().get_image()
	if img:
		img.generate_mipmaps()
		bg.texture = ImageTexture.create_from_image(img)
		create_tween().tween_property(bg, "modulate:a", 1.0, UIW.dur(0.18))
	_main_vp.disable_3d = true      # the world stops rendering while the menu is up

## Camera framing for the canvas aspect: undistorted text, edges a little taller than the centre.
func _fit(vis: Vector2) -> void:
	var asp := vis.x / vis.y
	A = 0.6
	H = 2.0 * R * A / asp
	var edge_depth := R * cos(A) + D
	var x_edge := R * sin(A) / edge_depth
	var tan_half := maxf(x_edge / (asp * 0.965), (H / 2.0) / edge_depth / 0.985)
	cam.fov = rad_to_deg(2.0 * atan(tan_half))

func _curve_mesh() -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var cols := 48
	for i in cols:
		var a0 := -A + 2.0 * A * i / cols
		var a1 := -A + 2.0 * A * (i + 1) / cols
		var u0 := float(i) / cols
		var u1 := float(i + 1) / cols
		var p := [Vector3(R * sin(a0), H / 2, -R * cos(a0)), Vector3(R * sin(a1), H / 2, -R * cos(a1)),
			Vector3(R * sin(a1), -H / 2, -R * cos(a1)), Vector3(R * sin(a0), -H / 2, -R * cos(a0))]
		var uv := [Vector2(u0, 0), Vector2(u1, 0), Vector2(u1, 1), Vector2(u0, 1)]
		for k in [0, 1, 2, 0, 2, 3]:
			st.set_uv(uv[k])
			st.add_vertex(p[k])
	return st.commit()

## Grid floor and drifting particles at different depths: parallax that reads as space.
func _depth_props() -> void:
	var floor := MeshInstance3D.new()
	var pm := PlaneMesh.new()
	pm.size = Vector2(30, 30)
	floor.mesh = pm
	floor.position = Vector3(0, -H / 2.0 - 0.55, -4.0)
	var gs := Shader.new()
	gs.code = """shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_disabled;
varying vec3 wp;
void vertex(){ wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; }
void fragment(){
	vec2 g = abs(fract(wp.xz * 1.25) - 0.5);
	float line = 1.0 - smoothstep(0.0, 0.025, min(g.x, g.y));
	float fade = clamp(1.0 - length(wp.xz - vec2(0.0, -2.5)) / 9.0, 0.0, 1.0);
	ALBEDO = vec3(0.95, 0.58, 0.18);
	ALPHA = line * fade * 0.16;
}"""
	var gm := ShaderMaterial.new()
	gm.shader = gs
	floor.material_override = gm
	world_vp.add_child(floor)
	var parts := CPUParticles3D.new()
	parts.amount = 70
	parts.lifetime = 14.0
	parts.preprocess = 14.0
	parts.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	parts.emission_box_extents = Vector3(7.0, 2.5, 4.0)
	parts.position = Vector3(0, 0, -4.0)
	parts.direction = Vector3(0, 1, 0)
	parts.spread = 25.0
	parts.gravity = Vector3.ZERO
	parts.initial_velocity_min = 0.03
	parts.initial_velocity_max = 0.12
	parts.scale_amount_min = 0.6
	parts.scale_amount_max = 1.4
	var q := QuadMesh.new()
	q.size = Vector2(0.018, 0.018)
	var qm := StandardMaterial3D.new()
	qm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	qm.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
	qm.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	qm.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	qm.albedo_color = Color(1.0, 0.62, 0.22, 0.85)
	q.material = qm
	parts.mesh = q
	world_vp.add_child(parts)

func _process(d: float) -> void:
	_t += d
	if _inertia and is_instance_valid(_inertia) and _vel.length() > 8.0:
		_inertia.scroll_vertical += int(round(_vel.y * d))
		_vel *= exp(-5.0 * d)
	elif _inertia:
		_inertia = null
	if int(Game.settings.get("motion", 1)) == 1 and cam:
		# slow sway: the particles and grid move against the screen
		cam.position = Vector3(sin(_t * 0.31) * 0.035, sin(_t * 0.23) * 0.02, D)
		cam.rotation = Vector3(sin(_t * 0.23) * 0.004, sin(_t * 0.31) * 0.006, 0)

## Swaps the content: old slides out to the left, new slides in from the right.
func _swap(c: Control) -> void:
	var old := content
	content = c
	ui_root.add_child(c)
	if is_instance_valid(old):
		old.mouse_filter = Control.MOUSE_FILTER_IGNORE
		var to := old.create_tween().set_parallel().set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_IN)
		to.tween_property(old, "modulate:a", 0.0, UIW.dur(0.14))
		if int(Game.settings.get("motion", 1)) == 1: to.tween_property(old, "position:x", -60.0, UIW.dur(0.16))
		to.chain().tween_callback(old.queue_free)
	c.modulate.a = 0.0
	var tw := c.create_tween().set_parallel().set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	tw.tween_property(c, "modulate:a", 1.0, UIW.dur(0.2)).set_delay(UIW.dur(0.06))
	if int(Game.settings.get("motion", 1)) == 1:
		c.position.x = 70.0
		tw.tween_property(c, "position:x", 0.0, UIW.dur(0.3)).set_delay(UIW.dur(0.04))

func _close() -> void:
	if _closing: return
	_closing = true
	catcher.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_main_vp.disable_3d = false
	for n in _hidden:
		if is_instance_valid(n): n.visible = true
	var sm: StandardMaterial3D = screen.material_override
	var bm: ShaderMaterial = bg.material
	var tw := create_tween().set_parallel().set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_IN)
	tw.tween_property(sm, "albedo_color:a", 0.0, UIW.dur(0.16))
	tw.tween_property(screen, "position:z", -0.6, UIW.dur(0.2))
	tw.tween_method(func(v: float): bm.set_shader_parameter("amount", v), 1.0, 0.0, UIW.dur(0.2))
	tw.tween_property(bg, "modulate:a", 0.0, UIW.dur(0.2))
	tw.chain().tween_callback(func():
		if inst == self: inst = null
		queue_free())

# --- input: ray onto the curve → panel pixel ------------------------------------------------------------
func _map(p: Vector2) -> Vector2:
	var vp_size := Vector2(world_vp.size)
	var sp := p * vp_size / catcher.size
	var o := cam.project_ray_origin(sp)
	var dir := cam.project_ray_normal(sp)
	# into the screen's local frame (it may be moving during the entrance)
	var inv := screen.global_transform.affine_inverse()
	o = inv * o
	dir = (inv.basis * dir).normalized()
	var a := dir.x * dir.x + dir.z * dir.z
	var b := 2.0 * (o.x * dir.x + o.z * dir.z)
	var c := o.x * o.x + o.z * o.z - R * R
	var disc := b * b - 4.0 * a * c
	if a < 1e-6 or disc < 0.0: return Vector2(-1, -1)
	var t := (-b + sqrt(disc)) / (2.0 * a)
	var hit := o + dir * t
	var u := 0.5 + atan2(hit.x, -hit.z) / (2.0 * A)
	var v := 0.5 - hit.y / H
	if u < 0.0 or u > 1.0 or v < 0.0 or v > 1.0: return Vector2(-1, -1)
	return Vector2(u, v) * Vector2(ui_vp.size_2d_override)      # pushed input uses the panel's logical size

# Drag-to-scroll is done here (not by the ScrollContainers): a drag that starts on a button or card
# would otherwise be swallowed by it. Taps still reach the buttons; a drag cancels the tap.
var _press_pos := Vector2.ZERO
var _press_down := false
var _drag_sc: ScrollContainer
var _dragging := false
var _last_ui := Vector2.ZERO
var _vel := Vector2.ZERO
var _inertia: ScrollContainer

func _scroll_at(ui_p: Vector2) -> ScrollContainer:
	var best: ScrollContainer = null
	for sc in ui_root.find_children("*", "ScrollContainer", true, false):
		var r: Rect2 = (sc as Control).get_global_rect()
		if (sc as Control).is_visible_in_tree() and r.has_point(ui_p):
			if best == null or r.get_area() < best.get_global_rect().get_area(): best = sc
	return best

func _on_input(e: InputEvent) -> void:
	if _closing: return
	catcher.accept_event()
	# touch events arrive twice on phones (touch + emulated mouse): the panel works from the mouse ones
	if e is InputEventScreenTouch or e is InputEventScreenDrag: return
	var ev := e.duplicate()
	if ev is InputEventMouse:
		var mp := _map(e.position)
		if e is InputEventMouseButton and e.button_index == MOUSE_BUTTON_LEFT:
			if e.pressed:
				if mp.x < 0.0: return
				_press_down = true
				_press_pos = e.position
				_dragging = false
				_inertia = null
				_vel = Vector2.ZERO
				_last_ui = mp
				var hov := _push_motion(mp)
				_drag_sc = null if (hov and (hov is UIW.TSlider or hov.get_parent() is UIW.TSlider or hov is CharPreview)) else _scroll_at(mp)
			else:
				_press_down = false
				if _dragging:
					_dragging = false
					_inertia = _drag_sc
					return
		elif e is InputEventMouseMotion and _press_down and _drag_sc:
			var moved: Vector2 = e.position - _press_pos
			if not _dragging and absf(moved.y) > 14.0 and absf(moved.y) > absf(moved.x):
				_dragging = true
				# move the pressed finger off the button, then release there: no button fires
				var away := InputEventMouseMotion.new()
				away.position = Vector2(-9999, -9999)
				away.global_position = away.position
				away.button_mask = MOUSE_BUTTON_MASK_LEFT
				ui_vp.push_input(away, true)
				var cancel := InputEventMouseButton.new()
				cancel.button_index = MOUSE_BUTTON_LEFT
				cancel.pressed = false
				cancel.position = Vector2(-9999, -9999)
				cancel.global_position = cancel.position
				ui_vp.push_input(cancel, true)
			if _dragging:
				if mp.x >= 0.0:
					var dlt := mp - _last_ui
					_drag_sc.scroll_vertical -= int(round(dlt.y))
					var dt := maxf(get_process_delta_time(), 0.001)
					_vel = _vel.lerp(-dlt / dt, 0.35)
					_last_ui = mp
				return
		if mp.x < 0.0:
			if e is InputEventMouseButton and not e.pressed: ui_vp.push_input(ev, true)
			return
		ev.position = mp
		(ev as InputEventMouse).global_position = mp
		if ev is InputEventMouseMotion:
			var prev := _map(e.position - e.relative)
			if prev.x >= 0.0: ev.relative = mp - prev
	ui_vp.push_input(ev, true)

func _push_motion(mp: Vector2) -> Control:
	var mv := InputEventMouseMotion.new()
	mv.position = mp
	mv.global_position = mp
	ui_vp.push_input(mv, true)
	return ui_vp.gui_get_hovered_control()

## Typing (chat, names) goes to the panel when one of its text fields has focus.
func _input(e: InputEvent) -> void:
	if _closing or not (e is InputEventKey): return
	var f := ui_vp.gui_get_focus_owner()
	if f is LineEdit or f is TextEdit:
		ui_vp.push_input(e, true)
		get_viewport().set_input_as_handled()
