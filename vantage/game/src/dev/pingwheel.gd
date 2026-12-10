extends Node3D
## Captura das marcações: marcas no mundo (inimigo, aqui, A, ajuda), uma fora do ecrã presa à borda e a roda aberta.
class FakeView:
	extends Node
	var cam: Camera3D
	var alive := true
	var cur_pos := Vector3.ZERO
	var remotes := {}
	var hud = null

func _ready() -> void:
	var lv := Level.new(); add_child(lv); lv.build(Data.map, 1)
	var cam := Camera3D.new(); cam.fov = 103; cam.keep_aspect = Camera3D.KEEP_WIDTH
	add_child(cam); cam.current = true
	cam.position = Vector3(44.8, 1.62, 12.5); cam.look_at(Vector3(20, 1.5, 6), Vector3.UP)
	var fv := FakeView.new(); fv.cam = cam; fv.cur_pos = cam.position - Vector3(0, 1.62, 0); add_child(fv)
	var layer := CanvasLayer.new(); add_child(layer)
	var p := Pings.new(); p.view = fv
	p.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	layer.add_child(p)
	var t0 := cam.position + (Vector3(20, 1.5, 6) - cam.position).normalized() * 18.0
	p.add({"kind": "enemy", "from": 2, "name": "Juno (bot)", "x": t0.x, "y": t0.y, "z": t0.z})
	p.add({"kind": "look", "from": 3, "name": "Tester", "x": t0.x - 4, "y": 1.0, "z": t0.z + 6})
	p.add({"kind": "help", "from": 4, "name": "Wren (bot)", "x": 60.0, "y": 1.0, "z": 30.0})
	# duas marcas quase no mesmo sítio fora do ecrã, à direita: não se podem tapar (texto também não sai do ecrã)
	for i in 2:
		var q := cam.position + cam.global_transform.basis.x * 30.0 - cam.global_transform.basis.z * (2.0 + i * 1.5)
		p.add({"kind": "enemy", "from": 10 + i, "name": "Edge %d" % i, "x": q.x, "y": 1.2, "z": q.z})
	var a: Array = Data.map.meta.sites["A"]
	p.add({"kind": "goa", "from": 5, "name": "Rook (bot)", "x": (a[0] + a[2]) / 2.0, "y": 0.6, "z": (a[1] + a[3]) / 2.0})
	await get_tree().create_timer(0.6).timeout
	p.open_wheel(Vector2(420, 330))
	p.wheel_drag(Vector2(420 + 90, 330 - 90))
	await get_tree().create_timer(0.3).timeout
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png("/home/claude/shots/pingwheel.png")
	print("PINGWHEEL FIM")
	get_tree().quit()
