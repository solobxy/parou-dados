extends Node3D
## Capturas dos efeitos das habilidades (shaders) sem servidor: cada cena cria entidades como se viessem da rede
## e fotografa; os efeitos de um instante são fotografados a meio. Uso (precisa de ecrã, por exemplo xvfb-run):
## godot --path game --rendering-method mobile --resolution 1280x576 -- --dev=vfxshots [--only=nome]
class Stub extends Node:
	var roster := {1: {"agent": "kovac"}, 2: {"agent": "hemlock"}, 3: {"agent": "igna"}, 4: {"agent": "bram"}, 5: {"agent": "tecton"},
		6: {"agent": "sola"}, 7: {"agent": "tecton"}, 8: {"agent": "riot"}, 9: {"agent": "static"}, 10: {"agent": "kairo"},
		11: {"agent": "faro"}, 12: {"agent": "saba"}, 13: {"agent": "suzu"}, 14: {"agent": "caju"}}
	var T := 128.0
	var me := 99
	var fx: Fx
	var cam: Camera3D
	func is_mate(_p) -> bool: return true
	func shake(_k) -> void: pass

var av: AbilitiesView
var stub: Stub
var cam: Camera3D
var only := ""
var n_shots := 0

func _ent(id: int, vk: int, owner: int, pos: Vector3, a := 0.0, b := 0.0, r := 1.0, left := 10.0, hp := 15, wait := 0.0) -> PackedByteArray:
	var p := PackedByteArray(); p.resize(30)
	p.encode_u16(0, id); p[2] = vk; p[3] = hp & 15; p[4] = owner
	p.encode_float(5, pos.x); p.encode_float(9, pos.y); p.encode_float(13, pos.z); p.encode_float(17, a); p.encode_float(21, b)
	p[25] = clampi(int(r * 10), 0, 255); p.encode_u16(26, int(left * 128 / 4)); p.encode_u16(28, int(wait * 128 / 4))
	return p

func _put(ents: Array) -> void:
	var all := PackedByteArray([ents.size()])
	for e in ents: all.append_array(_ent.callv(e))
	av.read(all, 0)

func _look(from: Vector3, to: Vector3) -> void:
	cam.position = from
	cam.look_at(to, Vector3.UP)

func _shot(nm: String) -> void:
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png("/home/claude/shots/vfx_%s.png" % nm)
	n_shots += 1

func _want(nm: String) -> bool:
	return only == "" or nm.begins_with(only)

func _ready() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--only="): only = a.substr(7)
	var lv := Level.new(); add_child(lv); lv.build(Data.map, 2)
	stub = Stub.new(); add_child(stub)
	stub.fx = Fx.new(); add_child(stub.fx)
	cam = Camera3D.new(); cam.fov = 90; cam.keep_aspect = Camera3D.KEEP_WIDTH; add_child(cam); cam.current = true
	stub.cam = cam
	av = AbilitiesView.new(); av.view = stub; add_child(av)
	var c := Vector3(0, 0, 0)
	_look(c + Vector3(0, 1.62, 2.0), c + Vector3(0, 1.2, -8))
	var scenes := [
		["smokes", [[1, 1, 1, c + Vector3(-4.5, 2.2, -12), 0, 0, 4.3], [2, 1, 5, c + Vector3(4.5, 2.1, -11), 0, 0, 4.2]]],
		["pools", [[3, 2, 1, c + Vector3(-3.2, 0.02, -7), 0, 0, 3.6], [4, 3, 2, c + Vector3(3.2, 0.02, -7), 0, 0, 3.0]]],
		["walls", [[5, 4, 2, c + Vector3(-9, 0, -7), 8, -7, 1.2], [6, 5, 3, c + Vector3(-7, 0, -13), 7, -13, 1.2]]],
		["barrier", [[7, 15, 4, c + Vector3(0, 0, -8), 4.5, -8, 3.0, 20.0, 15], [8, 15, 4, c + Vector3(-5, 0, -14), -0.5, -14, 3.0, 20.0, 4]]],
		["fields", [[9, 8, 4, c + Vector3(-4, 0.02, -8), 0, 0, 6.0], [10, 9, 1, c + Vector3(4, 0.02, -8), 0, 0, 6.0], [11, 10, 1, c + Vector3(0, 0.02, -16), 0, 0, 6.5]]],
		["rift", [[12, 20, 7, c + Vector3(-1.5, 0.0, -3), -1.5, -24, 1.5, 0.5], [13, 21, 7, c + Vector3(3, 0.0, -2), 0.0, 0, 20.0, 0.6]]],
		["small", [[14, 18, 3, c + Vector3(-2.5, 1.5, -5), 0, 0, 0.3], [15, 23, 5, c + Vector3(1.5, 0.05, -6), 0, 0, 1.0], [16, 24, 3, c + Vector3(-1, 0.05, -9), 0, 0, 1.0],
			[17, 25, 6, c + Vector3(3.5, 1.6, -5), 0, -40, 0.75, 5.0, 15, 0.4], [18, 22, 7, c + Vector3(-4.5, 1.2, -6), 0, 0, 3.5], [19, 12, 6, c + Vector3(0.5, 1.4, -4), 0, 0, 1.0]]],
		["blind", [[20, 19, 11, c + Vector3(0, 1.2, -9), 0, 0, 2.2]]],
		# Faro: farol (feixe a apontar para a esquerda-frente) e vaga de luz; Saba: corte da rainha, frasco, colmeia e enxame
		["faro_lamp", [[21, 29, 11, c + Vector3(1.5, 0.0, -7), 0.6, 0, 20.0, 30.0, 15]]],
		["saba_zone", [[22, 30, 12, c + Vector3(1, 0.02, -12), 0, 0, 9.0], [23, 28, 12, c + Vector3(-4, 0.02, -6), 0, 0, 3.4],
			[24, 26, 12, c + Vector3(2.2, 0.02, -4.5), 0, 0, 8.0, 600.0, 1], [25, 27, 12, c + Vector3(0.6, 1.3, -3.5), 0, 0, 0.8]]],
		# Suzu: cascalho, omamori, sino e o grande sino; Caju: a roda
		["suzu_set", [[26, 31, 13, c + Vector3(-2.5, 0.02, -7), 0, 0, 3.2], [27, 32, 13, c + Vector3(2.2, 0.0, -5), 0, 0, 4.5],
			[28, 33, 13, c + Vector3(0.2, 0.0, -4), 0.0, 0, 10.0, 600.0, 15]]],
		["suzu_toll", [[29, 34, 13, c + Vector3(0, 0.02, -9), 0, 0, 26.0, 4.0]]],
		["caju_roda", [[30, 35, 14, c + Vector3(0, 0.02, -8), 0, 0, 7.0, 12.0]]],
	]
	for sc in scenes:
		if not _want(sc[0]): continue
		_put(sc[1])
		await get_tree().create_timer(1.6).timeout
		await _shot(sc[0])
		_put([])
		await get_tree().create_timer(0.6).timeout
	# explosões: Riot (fogo), Sola (choque) e Tecton (pó), em três momentos
	var booms := [["boom_riot", 8, 60], ["boom_sola", 6, 40], ["boom_tecton", 7, 35]]
	for bm in booms:
		if not _want(bm[0]): continue
		var t0 := 0.0
		for when in [0.08, 0.3, 0.7]:
			av.fx(1, bm[1], c + Vector3(0, 0.1, -8), bm[2], Vector3.INF)
			await get_tree().create_timer(when).timeout
			await _shot("%s_%d" % [bm[0], int(when * 100)])
			await get_tree().create_timer(2.0).timeout
	var inst := [["flashpop", 2, 3, 0.1, 0], ["teleport", 3, 5, 0.2, 0], ["beam", 5, 6, 0.1, 0], ["heal", 7, 4, 0.25, 0], ["revive", 8, 4, 0.3, 0],
		["reveal", 9, 6, 0.3, 0], ["quake", 10, 7, 0.2, 1], ["break", 12, 4, 0.15, 0], ["knife", 6, 10, 0.05, 0],
		["gale", 10, 11, 0.3, 1], ["sting", 13, 12, 0.1, 1], ["hive_out", 13, 12, 0.25, 0],
		["sand", 10, 14, 0.25, 1], ["kick", 15, 14, 0.12, 0], ["sweep", 15, 14, 0.12, 1], ["bellring", 14, 13, 0.25, 0], ["toll", 14, 13, 0.3, 1], ["crunch", 14, 13, 0.15, 2]]
	for it in inst:
		if not _want(it[0]): continue
		var at := c + Vector3(0, 0.1, -7)
		var ex := c + Vector3(6, 1.5, -40) if it[1] == 5 or it[1] == 6 else Vector3.INF
		if it[1] == 5: at = c + Vector3(-6, 1.5, -4)
		if it[0] == "gale" or it[0] == "sand": at = c + Vector3(0, 0.1, -1.5); ex = at + Vector3(0, 0, -1)
		if it[0] == "kick": at = c + Vector3(0, 1.0, -5)
		av.fx(it[1], it[2], at, it[4], ex)
		await get_tree().create_timer(it[3]).timeout
		await _shot(it[0])
		await get_tree().create_timer(1.5).timeout
	print("VFXSHOTS ", n_shots)
	get_tree().quit()
