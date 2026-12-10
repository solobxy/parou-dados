extends Node
## Corpos a cair (outros jogadores e bots): uma MatchView sem servidor com um inimigo e um colega à frente; morrem
## (o inimigo com um tiro meu de frente, o colega com um tiro de lado) e grava uma folha com o corpo ao longo do tempo
## (/tmp/bodyfall.png) e a altura da anca (tem de ir ao chão e ficar lá até desaparecer).
## Uso: xvfb-run -a godot --path . --rendering-method mobile --resolution 1280x720 -- --dev=bodyfall --dev-timeout=300
var mv: MatchView
const ME := 1
const FOE := 2
const MATE := 3
const MARKS := [0.0, 0.15, 0.3, 0.5, 0.9, 2.5, 3.3, 4.2]

func _st(pos: Vector3, yaw: float, alive := true) -> Array:
	return [0, pos, yaw, 0.0, 0.0, (1 if alive else 0) | 2, Data.weapon_by_key["vanguard"].id, 100, 50]

func _ready() -> void:
	var sp := Vector3(44.77, 0, 12.54)
	var yaw := 1.3251
	mv = MatchView.new()
	mv.setup({"you": ME, "team": 0, "atk": 0, "phase": "live", "phase_end": 999999, "round": 4, "score": [2, 1], "tick": 0, "seed": 7,
		"players": [{"pid": ME, "name": "Dinis", "team": 0, "agent": "kairo"}, {"pid": FOE, "name": "Rook", "team": 1, "agent": "bram"},
			{"pid": MATE, "name": "Lia", "team": 0, "agent": "sola"}]})
	add_child(mv)
	await get_tree().process_frame
	mv.started = true
	mv.alive = true
	mv.cur_pos = sp; mv.prev_pos = sp
	mv.st.x = sp.x; mv.st.y = sp.y; mv.st.z = sp.z; mv.st.ground = true
	mv.yaw = yaw; mv.pitch = -0.12
	mv.st.inv = PackedInt32Array([Data.weapon_by_key["vanguard"].id, 1, 0]); mv.st.slot = 0
	var fwd := Vector3(-sin(yaw), 0, -cos(yaw))
	var rt := Vector3(cos(yaw), 0, -sin(yaw))
	var foe_pos := sp + fwd * 5.0 - rt * 1.0
	var mate_pos := sp + fwd * 5.0 + rt * 1.4
	for pid in [FOE, MATE]: mv._make_remote(pid)
	var tick := mv.server_tick_now()
	mv.rbuf[FOE] = [_st(foe_pos, yaw + PI)]
	mv.rbuf[MATE] = [_st(mate_pos, yaw + PI * 0.5)]
	for pid in mv.rbuf: mv.rbuf[pid][0][0] = int(tick)
	mv.hud.buy.close()
	mv.hud.touch.autoplay = false
	await get_tree().create_timer(1.5).timeout
	# morrem os dois: o inimigo com um tiro meu (de frente), o colega com um tiro vindo da direita dele
	for pr in [[FOE, foe_pos, yaw + PI, ME], [MATE, mate_pos, yaw + PI * 0.5, FOE]]:
		mv.rbuf[pr[0]].append(_st(pr[1], pr[2], false)); mv.rbuf[pr[0]][-1][0] = int(mv.server_tick_now()) - 6
		mv._on_msg({"t": "kill", "k": pr[3], "v": pr[0], "wid": Data.weapon_by_key["vanguard"].id, "hs": false, "players": []})
	var W := 640; var H := 360
	var sheet := Image.create(W * 4, H * 2, false, Image.FORMAT_RGB8)
	var t := 0.0
	var ok := true
	var hips := []
	var respawned := false
	for i in MARKS.size():
		while t < MARKS[i]:
			await get_tree().process_frame
			t += get_process_delta_time()
			# como no Deathmatch: o colega renasce 1,5 s depois, longe; o corpo tem de ficar no chão (cadáver)
			if t >= 1.5 and not respawned:
				respawned = true
				mv.rbuf[MATE].append(_st(sp + fwd * 30.0, yaw, true)); mv.rbuf[MATE][-1][0] = int(mv.server_tick_now()) - 6
		await RenderingServer.frame_post_draw
		var img := get_viewport().get_texture().get_image()
		img.convert(Image.FORMAT_RGB8); img.resize(W, H)
		sheet.blit_rect(img, Rect2i(0, 0, W, H), Vector2i((i % 4) * W, (i / 4) * H))
		var r: RemotePlayer = mv.remotes[FOE]
		var r2: RemotePlayer = mv.remotes[MATE]
		var hy: float = r.body_center().y - r.global_position.y
		var hy2: float = r2.body_center().y - r2.global_position.y
		if MARKS[i] == 2.5: hips.append("corpses=%d" % RemotePlayer.Corpse._all.size())
		if MARKS[i] == 2.5 and RemotePlayer.Corpse._all.size() != 1: ok = false
		hips.append("%.1fs:%.2f/%.2f%s" % [t, hy, hy2, "" if r.visible else "(gone)"])
		if MARKS[i] >= 0.5 and MARKS[i] <= 2.5 and (hy > 0.45 or (hy2 > 0.45 and t < 1.5)): ok = false   # tem de estar no chão
		if MARKS[i] >= 4.2 and (r.visible or not RemotePlayer.Corpse._all.is_empty()): ok = false                       # e depois desaparece
	sheet.save_png("/tmp/bodyfall.png")
	print("BODYFALL hips ", hips)
	print("BODYFALL %s" % ("OK" if ok else "FAIL"))
	get_tree().quit()
