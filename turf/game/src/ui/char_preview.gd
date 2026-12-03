class_name CharPreview
extends SubViewportContainer
## Your character in 3D inside a menu: breathing idle, outfit and the item in hand, lit like a showroom
## (warm key, cool rim, a glow on the floor). Drag sideways to turn it; it eases back to face you.

const K = preload("res://src/ui/kit.gd")

var vp: SubViewport
var av: Avatar
var pivot: Node3D
var _yaw := 0.35
var _yaw_vel := 0.0
var _drag := false
var _idle_t := 0.0

func _init(skin = "", item := "", sz := Vector2(460, 640)) -> void:
	custom_minimum_size = sz
	stretch = true
	mouse_filter = Control.MOUSE_FILTER_STOP
	vp = SubViewport.new()
	vp.transparent_bg = true
	vp.own_world_3d = true
	vp.msaa_3d = Viewport.MSAA_2X
	vp.render_target_update_mode = SubViewport.UPDATE_WHEN_VISIBLE
	add_child(vp)
	var env := WorldEnvironment.new()
	var e := Environment.new()
	e.background_mode = Environment.BG_CLEAR_COLOR
	e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	e.ambient_light_color = Color(0.32, 0.36, 0.45)
	e.ambient_light_energy = 0.75
	e.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	e.tonemap_exposure = 1.05
	env.environment = e
	vp.add_child(env)
	var key := DirectionalLight3D.new()
	key.light_color = Color(1.0, 0.9, 0.78)
	key.light_energy = 1.35
	key.rotation_degrees = Vector3(-28, 38, 0)
	vp.add_child(key)
	var rim := DirectionalLight3D.new()
	rim.light_color = Color(0.45, 0.68, 1.0)
	rim.light_energy = 1.6
	rim.rotation_degrees = Vector3(-12, 200, 0)
	vp.add_child(rim)
	var cam := Camera3D.new()
	cam.fov = 30.0
	vp.add_child(cam)
	cam.transform = Transform3D(Basis.looking_at(Vector3(0, 0.93, 0) - Vector3(0, 1.0, 4.1), Vector3.UP), Vector3(0, 1.0, 4.1))
	vp.add_child(_floor_glow())
	pivot = Node3D.new()
	vp.add_child(pivot)
	set_look(skin if not (skin is String and skin == "") else Game.me.get("look", Game.look), item)

func _floor_glow() -> MeshInstance3D:
	var n := 64
	var img := Image.create(n, n, false, Image.FORMAT_RGBA8)
	for y in n:
		for x in n:
			var r := Vector2((x + 0.5) / n * 2.0 - 1.0, (y + 0.5) / n * 2.0 - 1.0).length()
			var ring := exp(-pow((r - 0.78) / 0.07, 2.0)) * 0.9          # a thin orange ring
			var pool := clampf(1.0 - r, 0.0, 1.0) * 0.35                    # and a soft dark pool under the feet
			img.set_pixel(x, y, Color(K.ORANGE.r * ring, K.ORANGE.g * ring, K.ORANGE.b * ring, clampf(ring + pool, 0.0, 1.0)) if r < 1.0 else Color(0, 0, 0, 0))
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.albedo_texture = ImageTexture.create_from_image(img)
	var q := MeshInstance3D.new()
	var pm := PlaneMesh.new()
	pm.size = Vector2(1.5, 1.5)
	q.mesh = pm
	q.material_override = m
	q.position.y = 0.005
	return q

## Outfit and item in hand. The figure spins once when the outfit changes.
func set_look(skin, item := "") -> void:
	var changed := av != null and CharKit.key_of(CharKit.normalize(skin)) != CharKit.key_of(av.look)
	if av == null:
		av = Avatar.new(skin, Color(0, 0, 0, 0), true, true)
		pivot.add_child(av)
		av.play("idle")
	else:
		av.set_skin(skin)
	av.hold(item)
	if item != "" and Game.item(item).get("cat", "") == "gun": av.play("pistol_idle")
	else: av.play("idle")
	if changed and int(Game.settings.get("motion", 1)) == 1:
		_yaw_vel = 9.0

func _gui_input(e: InputEvent) -> void:
	if e is InputEventMouseButton and e.button_index == MOUSE_BUTTON_LEFT:
		_drag = e.pressed
		accept_event()
	elif e is InputEventMouseMotion and (e.button_mask & MOUSE_BUTTON_MASK_LEFT):
		_yaw += e.relative.x * 0.012
		_yaw_vel = e.relative.x * 0.5
		_idle_t = 0.0
		accept_event()

func _process(d: float) -> void:
	_idle_t += d
	if not _drag:
		_yaw += _yaw_vel * d
		_yaw_vel = move_toward(_yaw_vel, 0.0, d * 10.0)
		if _idle_t > 2.5 and absf(_yaw_vel) < 0.1:
			_yaw = lerp_angle(_yaw, 0.35, minf(1.0, d * 1.5))      # drift back to a three-quarter view
	pivot.rotation.y = _yaw
