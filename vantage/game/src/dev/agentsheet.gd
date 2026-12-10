extends Node3D
## Folha de verificação dos agentes como aparecem em jogo (RemotePlayer com Vandal, IK das mãos e mira):
## frente, 3/4, lado, costas e cara de perto, parado e a andar. Uma imagem por agente e vista.
## Uso: xvfb-run -a godot --path game --rendering-method mobile --resolution 900x900 -- --dev=agentsheet --out=/pasta [--only=kovac,igna] [--anim=idle|walk]
##      [--weapon=hornet --skin=shogun:hornet:jade] (arma e skin, com variante de cor) [--views=side,arms]
func _ready() -> void:
	var out := "user://shots"; var only := []; var anim := "idle"
	var wkey := "vanguard"; var skin := ""; var views := []
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--weapon="): wkey = a.substr(9)
		if a.begins_with("--skin="): skin = a.substr(7)
		if a.begins_with("--views="): views = a.substr(8).split(",")
		if a.begins_with("--out="): out = a.substr(6)
		if a.begins_with("--only="): only = a.substr(7).split(",")
		if a.begins_with("--anim="): anim = a.substr(7)
	DirAccess.make_dir_recursive_absolute(out)
	var env := WorldEnvironment.new(); env.environment = Environment.new()
	env.environment.background_mode = Environment.BG_COLOR
	env.environment.background_color = Color(0.32, 0.34, 0.37)
	env.environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.environment.ambient_light_color = Color(0.75, 0.77, 0.8); env.environment.ambient_light_energy = 0.7
	add_child(env)
	var sun := DirectionalLight3D.new(); sun.rotation_degrees = Vector3(-40, 30, 0); sun.light_energy = 1.2; add_child(sun)
	var fill := DirectionalLight3D.new(); fill.rotation_degrees = Vector3(-20, 200, 0); fill.light_energy = 0.4; add_child(fill)
	var cam := Camera3D.new(); add_child(cam); cam.current = true; cam.fov = 35
	for ag in Data.agents:
		if not only.is_empty() and not only.has(ag.key): continue
		var rp := RemotePlayer.new()
		add_child(rp)
		rp.setup(1, 1, true, ag.look, ag.name, {wkey: skin} if skin != "" else {})
		rp.set_weapon(wkey)
		# folha limpa: sem a silhueta dos colegas através das paredes (o teste de profundidade invertido pinta o próprio corpo)
		for mi in rp.find_children("*", "MeshInstance3D", true, false): (mi as MeshInstance3D).material_overlay = null
		var t := 0.0
		var pos := Vector3.ZERO
		# 1,5 s de estado para o IK e as animações assentarem
		for i in 90:
			var dt := 1.0 / 60.0
			if anim == "walk": pos += Vector3(0, 0, -2.4 * dt)
			rp.apply(pos, 0.0, 0.0, 0.0, 1 | 2, -1, dt)
			await get_tree().process_frame
		var c := rp.global_position
		var shots := {
			"front": [Vector3(0, 1.15, -3.6), Vector3(0, 1.0, 0)],
			"q34": [Vector3(-2.4, 1.3, -2.6), Vector3(0, 1.05, 0)],
			"side": [Vector3(-3.6, 1.15, 0), Vector3(0, 1.0, 0)],
			"back": [Vector3(0, 1.3, 3.6), Vector3(0, 1.0, 0)],
			"face": [Vector3(0.12, 1.62, -0.85), Vector3(0, 1.57, 0)],
			"arms": [Vector3(-1.1, 1.45, -1.3), Vector3(0, 1.25, -0.15)],
		}
		for nm in shots:
			if not views.is_empty() and not views.has(nm): continue
			cam.position = c + shots[nm][0]
			cam.look_at(c + shots[nm][1], Vector3.UP)
			if anim == "walk":
				pos += Vector3(0, 0, -2.4 / 60.0)
				rp.apply(pos, 0.0, 0.0, 0.0, 1 | 2, -1, 1.0 / 60.0)
			await get_tree().process_frame
			await RenderingServer.frame_post_draw
			get_viewport().get_texture().get_image().save_png("%s/%s_%s_%s%s.png" % [out, ag.key, anim, nm, ("_" + skin.replace(":", "_")) if skin != "" else ""])
		rp.queue_free()
		await get_tree().process_frame
	print("AGENTSHEET OK")
	get_tree().quit()
