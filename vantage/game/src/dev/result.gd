extends Control
## Captura do ecrã de fim de partida com dados de exemplo (8 jogadores), à escala de telemóvel se pedida.
func _ready() -> void:
	Settings.apply()
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	var r := ResultScreen.new()
	var ps := []
	var names := ["Dinis", "Vesper (bot)", "Rook (bot)", "Juno (bot)", "Onyx (bot)", "Pike (bot)", "Sable (bot)", "Wren (bot)"]
	for i in 8:
		ps.append({"pid": i + 1, "team": i % 2, "name": names[i], "agent": Data.agents[i].key, "acs": 300 - i * 30, "k": 20 - i, "d": 10 + i, "a": i, "dmg": 3000 - i * 200, "hs": 10, "bodyHits": 30, "legs": 5, "fb": i % 3, "tr": (i * 2) % 3, "plants": (i + 1) % 4 if i % 2 == 0 else 0, "defuses": i % 2})
	r.res = {"team": 0, "winner": 0, "score": [7, 5], "players": ps, "you": 1, "mode": "unrated", "reward": {"xp": 1450, "prism": 120, "rr": {"delta": 24, "r": 10, "rr": 12, "name": "Gold 2", "up": true}}}
	add_child(r)
	await get_tree().create_timer(1.5).timeout
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png("/home/claude/shots/result.png")
	print("SHOT result")
	get_tree().quit()
