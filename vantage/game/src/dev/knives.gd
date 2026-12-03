extends Node3D
## Folha das facas: cada forma com várias skins, de lado e de cima. Grava /home/claude/shots/knives.png
func _ready() -> void:
	var env := WorldEnvironment.new(); var e := Environment.new()
	e.background_mode = Environment.BG_COLOR; e.background_color = Color(0.07, 0.08, 0.1)
	e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR; e.ambient_light_color = Color(0.55, 0.58, 0.65); e.ambient_light_energy = 0.7
	e.tonemap_mode = Environment.TONE_MAPPER_FILMIC; e.glow_enabled = true
	env.environment = e; add_child(env)
	var sun := DirectionalLight3D.new(); sun.rotation_degrees = Vector3(-40, 30, 0); sun.light_energy = 1.3; add_child(sun)
	var rim := DirectionalLight3D.new(); rim.rotation_degrees = Vector3(-10, 200, 0); rim.light_energy = 0.8; add_child(rim)
	var skins := ["", "aurora:edge", "obsidian:edge", "sovereign:edge", "kintsugi:edge", "synth:edge", "tide:edge"]
	var kn := 0
	var bn := 0
	for i in skins.size():
		var n := WeaponModels.make("edge", skins[i])
		add_child(n)
		var kr := WeaponModels.knife_form(skins[i]) == "karambit"
		n.position = Vector3(0.11 + kn * 0.06, 0.0, 0.0) if kr else Vector3(-0.08, (3 - bn) * 0.06 - 0.03, 0.0)
		if kr: kn += 1
		else: bn += 1
		n.rotation_degrees = Vector3(0, 90, 0)
	var cam := Camera3D.new(); cam.projection = Camera3D.PROJECTION_ORTHOGONAL; cam.size = 0.38
	cam.position = Vector3(0, 0, 0.6); add_child(cam); cam.current = true
	await get_tree().create_timer(1.5).timeout
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png("/home/claude/shots/knives.png")
	print("KNIVES FIM")
	get_tree().quit()
