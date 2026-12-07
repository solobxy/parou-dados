extends Node3D
## Capturas das habilidades sem servidor: cria entidades como se viessem da rede e fotografa cada uma.
class Stub extends Node:
	var roster := {1: {"agent": "kovac"}, 2: {"agent": "hemlock"}, 3: {"agent": "igna"}, 4: {"agent": "bram"}, 5: {"agent": "tecton"}}
	var T := 128.0
	var me := 9
	var fx: Fx
	var cam: Camera3D
	func is_mate(_p) -> bool: return true
	func shake(_k) -> void: pass

var av: AbilitiesView
var stub: Stub

func _ent(id: int, vk: int, owner: int, pos: Vector3, a := 0.0, b := 0.0, r := 1.0, left := 10.0) -> PackedByteArray:
	var p := PackedByteArray(); p.resize(30)
	p.encode_u16(0, id); p[2] = vk; p[3] = 0; p[4] = owner
	p.encode_float(5, pos.x); p.encode_float(9, pos.y); p.encode_float(13, pos.z); p.encode_float(17, a); p.encode_float(21, b)
	p[25] = int(r * 10); p.encode_u16(26, int(left * 128 / 4)); p.encode_u16(28, 0)
	return p

func _ready() -> void:
	var lv := Level.new(); add_child(lv); lv.build(Data.map, 2)
	stub = Stub.new(); add_child(stub)
	stub.fx = Fx.new(); add_child(stub.fx)
	var cam := Camera3D.new(); cam.fov = 90; cam.keep_aspect = Camera3D.KEEP_WIDTH; add_child(cam); cam.current = true
	stub.cam = cam
	av = AbilitiesView.new(); av.view = stub; add_child(av)
	# local: centro do mapa (mid)
	var c := Vector3(0, 0, 0)
	var scenes := [
		["smoke_fire", [[1, 1, 1, c + Vector3(-3, 2.2, -12), 0, 0, 4.3], [2, 2, 3, c + Vector3(3, 0.05, -8), 0, 0, 3.2], [3, 4, 2, c + Vector3(-8, 0, -6), 8, -18, 1.2]]],
		["wall_barrier", [[4, 15, 4, c + Vector3(0, 0, -7), 4.5, -7, 3.0], [5, 5, 3, c + Vector3(-7, 0, -12), 7, -12, 1.2], [6, 3, 2, c + Vector3(4, 0.05, -5), 0, 0, 3.0]]],
		["small", [[7, 8, 4, c + Vector3(-2, 0.05, -6), 0, 0, 6.0], [8, 10, 1, c + Vector3(3, 0.05, -10), 0, 0, 6.5], [9, 18, 3, c + Vector3(0, 1.6, -4), 0, 0, 0.3], [10, 23, 5, c + Vector3(-3, 0.1, -5), 0, 0, 1.0], [11, 13, 2, c + Vector3(2, 2.0, -3.5), 0, 0, 1.0]]],
	]
	var i := 0
	for sc in scenes:
		for e in sc[1]:
			var b := PackedByteArray([0])
			b[0] = 1
			b.append_array(_ent(e[0], e[1], e[2], e[3], e[4], e[5], e[6]))
		var all := PackedByteArray([sc[1].size()])
		for e in sc[1]: all.append_array(_ent(e[0], e[1], e[2], e[3], e[4], e[5], e[6]))
		av.read(all, 0)
		cam.position = c + Vector3(0, 1.62, 2.0)
		cam.look_at(c + Vector3(0, 1.2, -8), Vector3.UP)
		await get_tree().create_timer(2.5).timeout
		await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png("/home/claude/shots/abil_%d_%s.png" % [i, sc[0]])
		i += 1
		av.read(PackedByteArray([0]), 0)
		await get_tree().create_timer(0.5).timeout
	# explosão e clarão
	av.fx(1, 3, c + Vector3(0, 0.3, -7), 60, Vector3.INF)
	await get_tree().create_timer(0.12).timeout
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png("/home/claude/shots/abil_%d_boom.png" % i)
	print("SHOTS ", i + 1)
	get_tree().quit()
