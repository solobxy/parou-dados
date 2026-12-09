extends Node3D
## Captura do relatório de combate (dados de exemplo) por cima do mapa.
func _ready() -> void:
	var lv := Level.new(); add_child(lv); lv.build(Data.map, 1)
	var cam := Camera3D.new(); cam.fov = 103; cam.keep_aspect = Camera3D.KEEP_WIDTH
	add_child(cam); cam.current = true
	cam.position = Vector3(44.8, 1.62, 12.5); cam.look_at(Vector3(20, 1.5, 6), Vector3.UP)
	var layer := CanvasLayer.new(); add_child(layer)
	var r := CombatReport.new(); r.position = Vector2(14, 236); layer.add_child(r)
	r.show_demo()
	await get_tree().create_timer(4.0).timeout
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png("/home/claude/shots/report.png")
	print("REPORT FIM")
	get_tree().quit()
