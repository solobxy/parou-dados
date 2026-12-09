extends Node
## Câmara da própria morte, sem servidor: uma MatchView com 3 jogadores falsos (eu, um colega vivo para espectar, um
## colega que morre antes para o ícone no chão e o corpo a dissolver) e um inimigo à frente. Levo dano do inimigo
## (brilho na margem), morro, e grava fotogramas da câmara a sair, do corpo a cair, do escurecer, da cortina e do colega.
## Uso: xvfb-run -a godot --path . --resolution 1280x720 -- --dev=deathcam [--out=/pasta]
var mv: MatchView
var out := "/home/claude/shots/feel"
const ME := 1
const FOE := 2
const MATE := 3
const MATE2 := 4

func _st(pos: Vector3, yaw: float, alive := true) -> Array:
	return [0, pos, yaw, 0.0, 0.0, (1 if alive else 0) | 2, Data.weapon_by_key["vanguard"].id, 100, 50]

func _ready() -> void:
	for a in OS.get_cmdline_user_args(): if a.begins_with("--out="): out = a.substr(6)
	DirAccess.make_dir_recursive_absolute(out)
	var sp := Vector3(44.77, 0, 12.54)
	var yaw := 1.3251
	mv = MatchView.new()
	mv.setup({"you": ME, "team": 0, "atk": 0, "phase": "live", "phase_end": 999999, "round": 4, "score": [2, 1], "tick": 0, "seed": 7,
		"players": [{"pid": ME, "name": "Dinis", "team": 0, "agent": "kairo"}, {"pid": FOE, "name": "Rook", "team": 1, "agent": "bram"},
			{"pid": MATE, "name": "Lia", "team": 0, "agent": "sola"}, {"pid": MATE2, "name": "Vex", "team": 0, "agent": "hemlock"}]})
	add_child(mv)
	await get_tree().process_frame
	mv.started = true
	mv.alive = true
	mv.cur_pos = sp; mv.prev_pos = sp
	mv.st.x = sp.x; mv.st.y = sp.y; mv.st.z = sp.z; mv.st.ground = true
	mv.yaw = yaw; mv.pitch = -0.02
	mv.st.inv = PackedInt32Array([Data.weapon_by_key["vanguard"].id, 1, 0]); mv.st.slot = 0
	var fwd := Vector3(-sin(yaw), 0, -cos(yaw))
	var foe_pos := sp + fwd * 8.0 + Vector3(0, 0, -1.2)
	var mate_pos := Vector3(46.27, 0, 15.04)
	var mate2_pos := sp + fwd * 3.2 + Vector3(0, 0, 1.6)
	for pid in [FOE, MATE, MATE2]: mv._make_remote(pid)
	var tick := mv.server_tick_now()
	mv.rbuf[FOE] = [_st(foe_pos, yaw + PI)]
	mv.rbuf[MATE] = [_st(mate_pos, yaw - 0.4)]
	mv.rbuf[MATE2] = [_st(mate2_pos, yaw)]
	for pid in mv.rbuf: mv.rbuf[pid][0][0] = int(tick)
	mv.hud.buy.close()
	await get_tree().create_timer(1.5).timeout
	Engine.time_scale = 0.25
	# o colega Vex morre primeiro (ícone no chão + corpo a dissolver ao fim de 2 s)
	mv.rbuf[MATE2].append(_st(mate2_pos, yaw, false)); mv.rbuf[MATE2][-1][0] = int(mv.server_tick_now()) - 6
	mv._on_msg({"t": "kill", "k": FOE, "v": MATE2, "wid": Data.weapon_by_key["vanguard"].id, "hs": true, "players": []})
	await _snap("dc_00_alive")
	# levo dois tiros (brilho na margem do lado do inimigo) e morro
	mv._damage_event(FOE, ME, 40, 2, false, foe_pos)
	await _snap("dc_01_hit")
	mv._damage_event(FOE, ME, 160, 1, true, foe_pos)
	mv._on_msg({"t": "kill", "k": FOE, "v": ME, "wid": Data.weapon_by_key["vanguard"].id, "hs": true, "players": []})
	mv.alive = false
	mv.arms.visible = false
	mv._start_deathcam()
	mv.hud.on_death()
	var marks := [[0.15, "dc_02_t015"], [0.5, "dc_03_t05"], [1.0, "dc_04_t10"], [1.8, "dc_05_t18"], [2.15, "dc_06_t215"], [2.37, "dc_07_fade"], [2.6, "dc_08_wipe"], [3.4, "dc_09_spec"]]
	var t0 := Time.get_ticks_msec()
	var game_t := 0.0
	for m in marks:
		while true:
			var dct: float = mv._dc_t if mv._dc_t >= 0.0 else 2.5 + game_t
			if dct >= float(m[0]): break
			await get_tree().process_frame
			if mv._dc_t < 0.0: game_t += get_process_delta_time()
		await _snap(m[1])
		print("DEATHCAM %s dc_t=%.2f" % [m[1], mv._dc_t])
	Engine.time_scale = 1.0
	print("DEATHCAM OK ", (Time.get_ticks_msec() - t0) / 1000.0, " s")
	get_tree().quit()

func _snap(nm: String) -> void:
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png("%s/%s.png" % [out, nm])
