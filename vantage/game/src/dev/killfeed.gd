extends Node
## Kill feed sem servidor: 4 abates (meu, de um colega, a minha morte, um tiro na cabeça). Grava killfeed.png.
## Uso: xvfb-run -a godot --path . --rendering-method mobile --resolution 1600x720 -- --dev=killfeed --out=/pasta
func _ready() -> void:
	var out := "/tmp"
	for a in OS.get_cmdline_user_args(): if a.begins_with("--out="): out = a.substr(6)
	var sp := Vector3(44.77, 0, 12.54)
	var mv := MatchView.new()
	mv.setup({"you": 1, "team": 0, "atk": 0, "phase": "live", "phase_end": 999999, "round": 5, "score": [2, 2], "tick": 0, "seed": 7,
		"players": [{"pid": 1, "name": "Dinis", "team": 0, "agent": "kairo"}, {"pid": 2, "name": "Rook", "team": 1, "agent": "bram"},
			{"pid": 3, "name": "Lia", "team": 0, "agent": "sola"}, {"pid": 4, "name": "Vex", "team": 1, "agent": "saba"}]})
	add_child(mv)
	await get_tree().process_frame
	mv.started = true; mv.alive = true
	mv.cur_pos = sp; mv.prev_pos = sp
	mv.st.x = sp.x; mv.st.y = sp.y; mv.st.z = sp.z; mv.st.ground = true
	mv.yaw = 1.3251
	await get_tree().create_timer(1.0).timeout
	mv.hud.on_kill({"k": 1, "v": 2, "wid": 13, "hs": true})
	mv.hud.on_kill({"k": 3, "v": 4, "wid": 14, "hs": false})
	mv.hud.on_kill({"k": 4, "v": 3, "wid": 255, "hs": false})
	mv.hud.on_kill({"k": 2, "v": 1, "wid": 1, "hs": false})
	await get_tree().create_timer(1.2).timeout
	mv.hud.damage_from(sp + Vector3(5, 0, 2), 40)   # vermelho nas margens (o tiro que levei)
	mv.hud.event_plate("SPIKE CARRIER KILLED", UI.ALLY)
	mv.hud.event_plate("ALLY PLANTING", UI.ALLY)
	await get_tree().create_timer(0.12).timeout
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png(out + "/killfeed.png")
	print("KILLFEED OK draw calls 2D=%d" % get_viewport().get_render_info(Viewport.RENDER_INFO_TYPE_CANVAS, Viewport.RENDER_INFO_DRAW_CALLS_IN_FRAME))
	get_tree().quit()
