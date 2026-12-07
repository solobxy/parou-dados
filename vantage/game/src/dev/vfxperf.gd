extends Node3D
## Custo dos efeitos das habilidades: cena carregada (2 fumos, 2 poças, 2 paredes, barreira, campo) vista de perto,
## mede o tempo médio de cada imagem e as chamadas de desenho. Para comparar versões no mesmo computador.
class Stub extends Node:
	var roster := {1: {"agent": "kovac"}, 2: {"agent": "hemlock"}, 3: {"agent": "igna"}, 4: {"agent": "bram"}, 5: {"agent": "tecton"}}
	var T := 128.0
	var me := 99
	var fx: Fx
	var cam: Camera3D
	func is_mate(_p) -> bool: return true
	func shake(_k) -> void: pass

func _ent(id: int, vk: int, owner: int, pos: Vector3, a := 0.0, b := 0.0, r := 1.0) -> PackedByteArray:
	var p := PackedByteArray(); p.resize(30)
	p.encode_u16(0, id); p[2] = vk; p[3] = 15; p[4] = owner
	p.encode_float(5, pos.x); p.encode_float(9, pos.y); p.encode_float(13, pos.z); p.encode_float(17, a); p.encode_float(21, b)
	p[25] = clampi(int(r * 10), 0, 255); p.encode_u16(26, int(20.0 * 128 / 4)); p.encode_u16(28, 0)
	return p

func _ms(n: int) -> float:
	for i in 5: await RenderingServer.frame_post_draw
	var t0 := Time.get_ticks_usec()
	for i in n: await RenderingServer.frame_post_draw
	return (Time.get_ticks_usec() - t0) / 1000.0 / n

func _ready() -> void:
	var lv := Level.new(); add_child(lv); lv.build(Data.map, 1)
	var stub := Stub.new(); add_child(stub)
	stub.fx = Fx.new(); add_child(stub.fx)
	var cam := Camera3D.new(); cam.fov = 90; add_child(cam); cam.current = true
	stub.cam = cam
	cam.position = Vector3(0, 1.62, 2.0); cam.look_at(Vector3(0, 1.2, -8), Vector3.UP)
	var av := AbilitiesView.new(); av.view = stub; add_child(av)
	var base := await _ms(40)
	var es := [[1, 1, 1, Vector3(-4.5, 2.2, -12), 0, 0, 4.3], [2, 1, 5, Vector3(4.5, 2.1, -11), 0, 0, 4.2], [3, 2, 1, Vector3(-3.2, 0.02, -6), 0, 0, 3.6],
		[4, 3, 2, Vector3(3.2, 0.02, -6), 0, 0, 3.0], [5, 4, 2, Vector3(-9, 0, -8), 8, -8, 1.2], [6, 5, 3, Vector3(-7, 0, -15), 7, -15, 1.2],
		[7, 15, 4, Vector3(0, 0, -5), 3.0, -5, 3.0], [8, 8, 4, Vector3(0, 0.02, -3), 0, 0, 6.0]]
	var all := PackedByteArray([es.size()])
	for e in es: all.append_array(_ent.callv(e))
	av.read(all, 0)
	await get_tree().create_timer(1.5).timeout
	var full := await _ms(40)
	var dc := RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME)
	# dentro do fumo (o pior caso: o ecrã todo coberto)
	cam.position = Vector3(-4.5, 1.6, -12); cam.look_at(Vector3(-4.5, 1.5, -20), Vector3.UP)
	var inside := await _ms(40)
	print("VFXPERF mapa=%.1f ms  com_efeitos=%.1f ms  dentro_do_fumo=%.1f ms  draws=%d" % [base, full, inside, dc])
	get_tree().quit()
