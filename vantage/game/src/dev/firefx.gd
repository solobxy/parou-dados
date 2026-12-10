extends Node3D
## Disparos em câmara lenta, vistos como o jogador os vê: clarão da boca do cano, traçadores, impactos na parede,
## recuo da arma. Grava fotogramas para rever o "feel" do tiro.
var cam: Camera3D
var arms: ViewArms
var fx: Fx

func _ready() -> void:
	var lv := Level.new(); add_child(lv); lv.build(Data.map, 1)
	cam = Camera3D.new(); cam.fov = 103; cam.keep_aspect = Camera3D.KEEP_WIDTH; cam.near = 0.02
	add_child(cam); cam.current = true
	cam.position = Vector3(44.8, 1.62, 12.5)
	# apontar para a primeira parede/caixa a menos de 14 m (para ver os impactos de perto)
	var tgt := Vector3(38.5, 1.0, 9.0)
	for a in range(0, 360, 5):
		var d := Vector3(-sin(deg_to_rad(a)), -0.06, -cos(deg_to_rad(a))).normalized()
		var tt := Data.world.ray(44.8, 1.62, 12.5, d.x, d.y, d.z, 14.0)
		if tt < 14.0 and tt > 5.0: tgt = cam.position + d * tt; break
	cam.look_at(tgt, Vector3.UP)
	arms = ViewArms.new(Data.agent_by_key["kairo"].look)
	cam.add_child(arms)
	fx = Fx.new(); add_child(fx)
	var w := "vanguard"
	for a in OS.get_cmdline_user_args(): if a.begins_with("--w="): w = a.substr(4)
	arms.key = w
	await get_tree().create_timer(1.5).timeout
	Engine.time_scale = 0.12
	var n := 0
	for shot in 1:
		var mz := arms.muzzle()
		var dir := -cam.global_transform.basis.z
		dir = (dir + Vector3(randf_range(-0.01, 0.01), randf_range(-0.005, 0.015), 0)).normalized()
		var o := cam.global_position
		var t := Data.world.ray(o.x, o.y, o.z, dir.x, dir.y, dir.z, 200.0)
		var end := o + dir * (t if t != INF else 200.0)
		fx.tracer(mz, end, Color(1.0, 0.93, 0.75), 0.013)
		if t != INF: fx.impact(end, -dir, 1)
		fx.flash(mz, dir)
		fx.shell(arms.eject_point(), cam.global_transform.basis.x, cam.global_transform.basis.y, cam.global_transform.basis.z, arms.view_scale())
		arms.recoil(0.55)
		for f in 10:
			await get_tree().create_timer(0.007).timeout
			await RenderingServer.frame_post_draw
			n += 1
			get_viewport().get_texture().get_image().save_png("/home/claude/shots/fire_%02d.png" % n)
	Engine.time_scale = 1.0
	print("FIRE FIM ", n)
	get_tree().quit()
