extends Node3D
## Agentes com modelo próprio (Meshy) em 3.ª pessoa: por agente frente / 3/4 / costas / com arma, e alinhamento dos 10.
## --dev=agentview [--agents=kovac,nyx] [--out=/caminho]  ->  <out>/<key>_body.png, <out>/lineup.png
var out := "/workspace/turf-agents/shots"
var only: Array = []
func _ready() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--out="): out = a.substr(6)
		elif a.begins_with("--agents="): only = Array(a.substr(9).split(","))
	DirAccess.make_dir_recursive_absolute(out)
	var env := WorldEnvironment.new(); var e := Environment.new()
	e.background_mode = Environment.BG_COLOR; e.background_color = Color(0.30, 0.32, 0.36)
	e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR; e.ambient_light_color = Color(0.62, 0.64, 0.7); e.ambient_light_energy = 0.8
	env.environment = e; add_child(env)
	var sun := DirectionalLight3D.new(); sun.rotation_degrees = Vector3(-40, 25, 0); sun.light_energy = 1.3; add_child(sun)
	var rim := DirectionalLight3D.new(); rim.rotation_degrees = Vector3(-15, 200, 0); rim.light_energy = 0.7; add_child(rim)
	var cam := Camera3D.new(); cam.fov = 34; add_child(cam); cam.current = true
	var gun := ""
	for w in Data.weapons: if w != null and str(w.key) == "pulse": gun = "pulse"
	if gun == "": gun = str(Data.weapons[1].key)
	var ags: Array = []
	for a in Data.agents: if only.is_empty() or only.has(a.key): ags.append(a)
	for ag in ags:
		print("AGENT ", ag.key, " mdl=", ag.look.get("mdl", ""), " model=", not CharKit.agent_model(str(ag.look.get("mdl", ""))).is_empty())
		var rp := RemotePlayer.new(); add_child(rp)
		rp.setup(1, 0, true, ag.look, str(ag.name), {})
		rp.set_weapon("")
		await get_tree().create_timer(0.6).timeout
		var shots: Array = []
		var views := [[Vector3(0.3, 1.2, -2.6), ""], [Vector3(-1.4, 1.35, -2.0), ""], [Vector3(1.6, 1.1, 2.4), ""], [Vector3(-0.9, 1.4, -2.2), gun]]
		for v in views:
			rp.set_weapon(v[1])
			cam.global_position = v[0]; cam.look_at(Vector3(0, 0.95, 0))
			for i in 8:
				rp.apply(Vector3.ZERO, 0.0, 0.0, 0.0, 3, -1, 0.016); await get_tree().process_frame
			await RenderingServer.frame_post_draw
			var im := get_viewport().get_texture().get_image(); im.convert(Image.FORMAT_RGBA8)
			var cw := int(im.get_height() * 0.62)
			shots.append(im.get_region(Rect2i((im.get_width() - cw) / 2, 0, cw, im.get_height())))
		var W: int = shots[0].get_width(); var H: int = shots[0].get_height()
		var sheet := Image.create(W * shots.size(), H, false, Image.FORMAT_RGBA8)
		for i in shots.size(): sheet.blit_rect(shots[i], Rect2i(0, 0, W, H), Vector2i(W * i, 0))
		sheet.save_png(out + "/%s_body.png" % ag.key)
		rp.queue_free(); await get_tree().process_frame
	if only.is_empty() or only.size() > 1:
		var row: Array = []
		for i in ags.size():
			var rp := RemotePlayer.new(); add_child(rp)
			rp.setup(1, 0, true, ags[i].look, str(ags[i].name), {})
			rp.set_weapon(""); rp.position = Vector3(((ags.size() - 1) * 0.5 - i) * 0.95, 0, 0)
			row.append(rp)
		await get_tree().create_timer(0.8).timeout
		get_viewport().size = Vector2i(2400, 900)
		cam.fov = 30; cam.global_position = Vector3(0, 1.1, -float(ags.size()) * 0.95 - 1.2); cam.look_at(Vector3(0, 0.95, 0))
		for i in 90:
			for rp in row: rp.apply(rp.position, 0.0, 0.0, 0.0, 3, -1, 0.016)
			await get_tree().process_frame
		await RenderingServer.frame_post_draw
		var im := get_viewport().get_texture().get_image(); im.save_png(out + "/lineup.png")
	print("AGENTVIEW FIM ", ags.size())
	get_tree().quit()
