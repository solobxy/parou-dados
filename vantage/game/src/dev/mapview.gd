extends Node3D
## Capturas do mapa sem servidor: vários pontos de vista (spawns, sites, mid) à altura dos olhos.
func _ready() -> void:
	var lv := Level.new()
	add_child(lv)
	lv.build(Data.map, 2)
	var cam := Camera3D.new()
	cam.fov = 103; cam.keep_aspect = Camera3D.KEEP_WIDTH; cam.far = 220
	add_child(cam)
	cam.current = true
	var m: Dictionary = Data.map.meta
	var views := []
	for k in ["atk", "def"]:
		var b: Array = m.buy[k]
		views.append([Vector3((b[0] + b[2]) / 2.0, 1.62, (b[1] + b[3]) / 2.0), k])
	for k in m.sites:
		var r: Array = m.sites[k]
		views.append([Vector3((r[0] + r[2]) / 2.0, 1.62, (r[1] + r[3]) / 2.0), "site" + k])
	views.append([Vector3(0, 1.62, 0), "mid"])
	var i := 0
	for v in views:
		cam.position = v[0]
		# olhar para o centro do mapa (ou para o lado, se for o centro)
		var tgt := Vector3(0, 1.4, 0) if v[0].length() > 5.0 else Vector3(20, 1.4, 5)
		cam.look_at(tgt, Vector3.UP)
		await get_tree().create_timer(1.5).timeout
		await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png("/home/claude/shots/map_%d_%s.png" % [i, v[1]])
		i += 1
	print("SHOTS ", i)
	get_tree().quit()
