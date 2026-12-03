extends Node3D
## Três jogadores a apontar para a câmara: um anda para a frente, outro de lado, outro para trás.
## As pernas devem ir para onde andam e o tronco/arma para a mira (sem "patinar").
var rps := []
var t := 0.0
func _ready() -> void:
	var lv := Level.new(); add_child(lv); lv.build(Data.map, 1)
	var cam := Camera3D.new(); cam.fov = 60; add_child(cam); cam.current = true
	cam.position = Vector3(36.2, 5.5, 13.6); cam.look_at(Vector3(36.2, 0.0, 13.5), Vector3.UP)
	var looks := [Data.agent_by_key["kairo"].look, Data.agent_by_key["sola"].look, Data.agent_by_key["kovac"].look]
	for i in 3:
		var rp := RemotePlayer.new()
		add_child(rp)
		rp.setup(i + 1, 1, false, looks[i], "P%d" % i, {})
		rps.append(rp)
	for f in 7:
		await get_tree().create_timer(0.35).timeout
		await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png("/home/claude/shots/strafe_%d.png" % f)
	print("STRAFE FIM")
	get_tree().quit()

func _process(d: float) -> void:
	t += d
	# todos olham para a câmara (+Z); 0 anda para a câmara, 1 anda para a direita, 2 afasta-se (de costas)
	var yaw := 0.0 + PI   # virado para +Z
	var dirs := [Vector3(0, 0, 1), Vector3(1, 0, 0), Vector3(0, 0, -1)]
	for i in rps.size():
		var rp: RemotePlayer = rps[i]
		var base := Vector3(34.0 + i * 2.2, 0.0, 12.5)
		var p: Vector3 = base + dirs[i] * fmod(t * 2.4, 3.0)
		rp.apply(p, yaw, 0.0, 0.0, 1 | 2, 14, d)
