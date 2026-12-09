extends Node
## Retratos 2D dos agentes (ecrã VS, cartões de jogador, mestria): cada agente da cintura para cima, 3/4, braços cruzados,
## luz de estúdio com contorno na cor dele, fundo transparente. Saída: assets/ui/agents/<chave>.png (640x800).
## Uso: xvfb-run -a godot --path game --rendering-method mobile --resolution 640x800 -- --dev=portraits [--only=kairo,igna] [--out=pasta]
const W := 640
const H := 800

func _ready() -> void:
	var out := ProjectSettings.globalize_path("res://assets/ui/agents")
	var only := []
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--out="): out = a.substr(6)
		if a.begins_with("--only="): only = a.substr(7).split(",")
	DirAccess.make_dir_recursive_absolute(out)
	var vp := SubViewport.new()
	vp.size = Vector2i(W, H)
	vp.transparent_bg = true
	vp.own_world_3d = true
	vp.msaa_3d = Viewport.MSAA_4X
	vp.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	add_child(vp)
	var env := WorldEnvironment.new()
	var e := Environment.new()
	e.background_mode = Environment.BG_CLEAR_COLOR
	e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	e.ambient_light_color = Color(0.42, 0.47, 0.6); e.ambient_light_energy = 0.55
	e.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	env.environment = e
	vp.add_child(env)
	var key := DirectionalLight3D.new(); key.rotation_degrees = Vector3(-24, 32, 0); key.light_energy = 1.4; key.light_color = Color(1.0, 0.96, 0.9)
	vp.add_child(key)
	var fill := DirectionalLight3D.new(); fill.rotation_degrees = Vector3(-8, -140, 0); fill.light_energy = 0.35; fill.light_color = Color(0.7, 0.8, 1.0)
	vp.add_child(fill)
	var rim := SpotLight3D.new(); rim.position = Vector3(-1.3, 2.4, -1.6); rim.light_energy = 7.0; rim.spot_range = 7.0; rim.spot_angle = 40.0
	vp.add_child(rim); rim.look_at(Vector3(0, 1.2, 0))
	var rim2 := SpotLight3D.new(); rim2.position = Vector3(1.5, 2.0, -1.4); rim2.light_energy = 3.0; rim2.spot_range = 7.0; rim2.spot_angle = 40.0
	vp.add_child(rim2); rim2.look_at(Vector3(0, 1.2, 0))
	var cam := Camera3D.new()
	cam.fov = 22
	cam.position = Vector3(-0.04, 1.34, 2.8)
	cam.rotation_degrees = Vector3(-1.0, 0, 0)
	vp.add_child(cam)
	cam.current = true
	var n := 0
	for ag in Data.agents:
		if not only.is_empty() and not only.has(ag.key): continue
		var av := Avatar.new(ag.look, Color(0, 0, 0, 0), false, true)
		vp.add_child(av)
		var head_y := 1.606 if av.sex == "m" else 1.556
		av.scale = Vector3.ONE * (RemotePlayer.HEAD_Y / (head_y * CharKit.SCALE))
		av.rotation_degrees = Vector3(0, -22, 0)
		av.play("fold_arms")
		var col := Color(str(ag.get("color", "#7fd8ff")))
		rim.light_color = col.lerp(Color.WHITE, 0.2)
		rim2.light_color = col.lerp(Color.WHITE, 0.5)
		# a animação assenta e as texturas carregam
		for i in 40: await get_tree().process_frame
		await RenderingServer.frame_post_draw
		var img := vp.get_texture().get_image()
		img.save_png(out.path_join("%s.png" % ag.key))
		print("PORTRAIT ", ag.key)
		av.queue_free()
		n += 1
		await get_tree().process_frame
	print("PORTRAITS ", n)
	get_tree().quit()
