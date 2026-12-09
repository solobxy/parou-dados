extends Node3D
## Sangue dos acertos visto de perto: um alvo imaginário a 1,5 m de uma parede, tiros no corpo e na cabeça,
## fotogramas do jorro e da mancha que fica na parede. Uso: xvfb-run -a godot --path . --rendering-method mobile
## --resolution 1280x720 -- --dev=bloodfx --out=/pasta
func _ready() -> void:
	var out := "/tmp"
	for a in OS.get_cmdline_user_args(): if a.begins_with("--out="): out = a.substr(6)
	var lv := Level.new(); add_child(lv); lv.build(Data.map, 1)
	var cam := Camera3D.new(); cam.fov = 80; cam.near = 0.02
	add_child(cam); cam.current = true
	var o := Vector3(44.8, 1.4, 12.5)
	# a primeira parede entre 4 e 10 m
	var d := Vector3.FORWARD; var t := 0.0
	for a in range(0, 360, 5):
		var dd := Vector3(-sin(deg_to_rad(a)), 0.0, -cos(deg_to_rad(a)))
		var tt := Data.world.ray(o.x, o.y, o.z, dd.x, dd.y, dd.z, 10.0)
		if tt < 10.0 and tt > 4.0: d = dd; t = tt; break
	var tgt := o + d * (t - 1.5)       # o "alvo" fica a 1,5 m da parede
	cam.position = o + d * maxf(0.0, t - 5.0)
	cam.look_at(tgt, Vector3.UP)
	var fx := Fx.new(); add_child(fx)
	await get_tree().create_timer(1.0).timeout
	Engine.time_scale = 0.25
	fx.blood(tgt + Vector3(0, 0.1, 0), d, false)
	fx.blood(tgt + Vector3(0.3, 0.45, 0.1), d, true)
	var i := 0
	for wt in [0.02, 0.03, 0.05, 0.1, 0.3]:
		await get_tree().create_timer(wt * Engine.time_scale).timeout
		await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png("%s/blood_%d.png" % [out, i]); i += 1
	Engine.time_scale = 1.0
	await get_tree().create_timer(1.0).timeout
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png("%s/blood_after.png" % out)
	print("BLOOD OK")
	get_tree().quit()
