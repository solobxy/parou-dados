extends Node
## HUD do «feel» sem servidor (MatchView com jogadores falsos): explicação do dinheiro na fase de compra (HUD e menu
## de compra), placas de fim de ronda (ROUND WON/LOST, THRIFTY, FLAWLESS, ACE), brilho do dano à esquerda/direita/atrás
## e o marcador de acerto subtil vs completo. Uso: xvfb-run -a godot --path . --resolution 1280x720 -- --dev=feelhud
var mv: MatchView
var out := "/home/claude/shots/feel"

func _ready() -> void:
	for a in OS.get_cmdline_user_args(): if a.begins_with("--out="): out = a.substr(6)
	DirAccess.make_dir_recursive_absolute(out)
	var sp := Vector3(44.77, 0, 12.54)
	mv = MatchView.new()
	mv.setup({"you": 1, "team": 0, "atk": 0, "phase": "buy", "phase_end": 999999, "round": 5, "score": [2, 2], "tick": 0, "seed": 7,
		"players": [{"pid": 1, "name": "Dinis", "team": 0, "agent": "kairo"}, {"pid": 2, "name": "Rook", "team": 1, "agent": "bram"},
			{"pid": 3, "name": "Lia", "team": 0, "agent": "sola"}]})
	add_child(mv)
	await get_tree().process_frame
	mv.started = true; mv.alive = true
	mv.cur_pos = sp; mv.prev_pos = sp
	mv.st.x = sp.x; mv.st.y = sp.y; mv.st.z = sp.z; mv.st.ground = true
	mv.yaw = 1.3251
	# início da ronda: econ com a explicação (2 abates, derrota, sequência, plantar)
	mv._on_msg({"t": "econ", "credits": 4150, "armor": 0, "minNext": 2400, "mates": [{"pid": 1, "credits": 4150, "inv": [-1, 1, 0], "armor": 0}, {"pid": 3, "credits": 3800, "inv": [-1, 1, 0], "armor": 0}],
		"reset": true, "spawnYaw": 1.3251, "earned": {"kills": 2, "kill": 400, "win": 0, "loss": 1900, "streak": 500, "save": 0, "plant": 300, "got": 3100}})
	mv.hud.buy.close()
	await get_tree().create_timer(1.5).timeout
	await _snap("hud_econ_line")
	mv.hud.buy.open()
	await get_tree().create_timer(0.8).timeout
	await _snap("hud_econ_buymenu")
	mv.hud.buy.close()
	# fim de ronda: placas
	mv.phase = "end"
	var cases := [
		["won", {"winner": 0, "reason": "elimination", "score": [3, 2], "titles": {"thrifty": false, "flawless": false, "ace": 0}}],
		["lost", {"winner": 1, "reason": "detonation", "score": [2, 3], "titles": {"thrifty": false, "flawless": false, "ace": 0}}],
		["thrifty", {"winner": 0, "reason": "defuse", "score": [3, 2], "titles": {"thrifty": true, "flawless": false, "ace": 0}}],
		["flawless", {"winner": 0, "reason": "elimination", "score": [3, 2], "titles": {"thrifty": true, "flawless": true, "ace": 0}}],
		["ace", {"winner": 0, "reason": "elimination", "score": [3, 2], "titles": {"thrifty": false, "flawless": true, "ace": 1}}],
	]
	for c in cases:
		var m: Dictionary = c[1]
		m["t"] = "round"
		mv._on_msg(m)
		await get_tree().create_timer(0.6).timeout
		await _snap("hud_round_" + c[0])
	mv.hud.banner.modulate.a = 0.0
	mv.hud._banner_t = 0.0
	# dano de vários lados (o arco perto do centro e o brilho na margem)
	var fwd := Vector3(-sin(mv.yaw), 0, -cos(mv.yaw))
	var right := fwd.cross(Vector3.UP)
	mv.hud.damage_from(sp - right * 8.0, 35)
	await get_tree().create_timer(0.15).timeout
	await _snap("hud_dmg_left")
	await get_tree().create_timer(1.3).timeout
	mv.hud.damage_from(sp + right * 8.0 - fwd * 3.0, 80)
	await get_tree().create_timer(0.15).timeout
	await _snap("hud_dmg_right")
	await get_tree().create_timer(1.3).timeout
	mv.hud.damage_from(sp - fwd * 8.0, 50)
	await get_tree().create_timer(0.15).timeout
	await _snap("hud_dmg_back")
	await get_tree().create_timer(1.3).timeout
	# marcador de acerto: subtil e completo, lado a lado (parados a meio da animação)
	var row := Control.new(); row.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT); mv.hud.root.add_child(row)
	var bg := ColorRect.new(); bg.color = Color(0.36, 0.37, 0.39); bg.position = Vector2(340, 260); bg.size = Vector2(600, 200); row.add_child(bg)
	var k := 0
	for mode in [1, 2]:
		for hk in [[false, false], [true, false], [false, true]]:
			var h := Hud.HitMarker.new()
			h.position = Vector2(390 + k * 100, 360)
			row.add_child(h)
			h.show_hit(hk[0], hk[1], mode)
			h.t = h.t0 * 0.7
			h.set_process(false)
			h.queue_redraw()
			k += 1
	await get_tree().create_timer(0.3).timeout
	await _snap("hud_hitmarkers")
	print("FEELHUD OK")
	get_tree().quit()

func _snap(nm: String) -> void:
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png("%s/%s.png" % [out, nm])
	print("SHOT ", nm)
