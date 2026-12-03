extends Node3D
## Captura de perto de uma espingarda em cada coleção (para rever as skins).
func _ready() -> void:
	var env := WorldEnvironment.new(); var e := Environment.new()
	e.background_mode = Environment.BG_COLOR; e.background_color = Color(0.07, 0.08, 0.1)
	e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR; e.ambient_light_color = Color(0.55, 0.58, 0.65); e.ambient_light_energy = 0.6
	e.tonemap_mode = Environment.TONE_MAPPER_FILMIC; e.glow_enabled = true; e.glow_intensity = 0.4
	env.environment = e; add_child(env)
	var k := DirectionalLight3D.new(); k.rotation_degrees = Vector3(-35, 30, 0); k.light_energy = 1.4; add_child(k)
	var r := DirectionalLight3D.new(); r.rotation_degrees = Vector3(-10, 200, 0); r.light_energy = 0.9; r.light_color = Color(0.7, 0.85, 1.0); add_child(r)
	var cols := ["", "aurora", "obsidian", "sovereign", "kintsugi", "synth", "verdant", "tide"]
	for i in cols.size():
		var sk: String = "" if cols[i] == "" else cols[i] + ":vanguard"
		var g := WeaponModels.make("vanguard", sk)
		g.rotation_degrees = Vector3(0, 90, 0)
		g.position = Vector3((i % 2) * 1.05 - 0.52, 1.25 - (i / 2) * 0.62, 0)
		g.scale = Vector3.ONE * 1.25
		add_child(g)
	var cam := Camera3D.new(); cam.projection = Camera3D.PROJECTION_ORTHOGONAL; cam.size = 2.6; cam.position = Vector3(0, 0.33, 3); add_child(cam); cam.current = true
	await get_tree().create_timer(2.0).timeout
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png("/home/claude/shots/skins.png")
	print("SHOT")
	get_tree().quit()
