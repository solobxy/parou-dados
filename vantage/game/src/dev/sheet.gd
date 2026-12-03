extends Node
## Folha de armas: todas as armas com várias skins, para rever modelos e acabamentos.
var vp: SubViewport
var frames := 0

func _ready() -> void:
	var root := Node3D.new()
	add_child(root)
	var env := WorldEnvironment.new()
	var e := Environment.new()
	e.background_mode = Environment.BG_COLOR
	e.background_color = Color(0.06, 0.07, 0.09)
	e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	e.ambient_light_color = Color(0.5, 0.55, 0.65)
	e.ambient_light_energy = 0.6
	e.tonemap_mode = Environment.TONE_MAPPER_ACES
	e.glow_enabled = true
	env.environment = e
	root.add_child(env)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-40, 35, 0)
	sun.light_energy = 1.4
	root.add_child(sun)
	var rim := DirectionalLight3D.new()
	rim.rotation_degrees = Vector3(-10, 200, 0)
	rim.light_energy = 0.8
	rim.light_color = Color(0.6, 0.8, 1.0)
	root.add_child(rim)
	var skins := ["", "aurora", "obsidian", "sovereign", "kintsugi", "synth", "verdant", "tide"]
	var keys := ["pulse", "needle", "verdict", "hornet", "bruiser", "vanguard", "phase", "kestrel", "longbow", "edge"]
	for r in keys.size():
		for c in skins.size():
			var sid: String = (skins[c] + ":" + keys[r]) if skins[c] != "" else ""
			var g := WeaponModels.make(keys[r], sid)
			g.rotation_degrees = Vector3(0, 90, 0)
			var L := 0.45 if keys[r] in ["pulse", "needle", "verdict", "edge"] else 1.0
			g.scale = Vector3.ONE * (0.75 / L) * 0.62
			g.position = Vector3(c * 0.82 - skins.size() * 0.41 + 0.41, -r * 0.42 + keys.size() * 0.21, 0)
			root.add_child(g)
	var cam := Camera3D.new()
	cam.projection = Camera3D.PROJECTION_ORTHOGONAL
	cam.size = keys.size() * 0.43
	cam.position = Vector3(0, 0, 3)
	root.add_child(cam)
	get_window().size = Vector2i(1800, 1400)

func _process(d: float) -> void:
	frames += 1
	if frames == 8:
		var img := get_viewport().get_texture().get_image()
		img.save_png("/home/claude/shots/weapons_sheet.png")
		get_tree().quit()
