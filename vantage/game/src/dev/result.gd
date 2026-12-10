extends Control
## Captura do ecrã de fim de partida com dados de exemplo (5 contra 5), à escala de telemóvel se pedida.
## --step=mvp|progress|rank|board abre nesse passo; --rr=up|down|same (competitivo); --lose; --practice;
## --dm (Deathmatch, lugares); --at=segundos (quando tirar a captura, 1,5 por omissão); --out=ficheiro.png
func _ready() -> void:
	Settings.apply()
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	var step := "mvp"; var rr := "up"; var at := 1.5; var out := "/home/claude/shots/result.png"; var lose := false; var prac := false
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--step="): step = a.substr(7)
		elif a.begins_with("--rr="): rr = a.substr(5)
		elif a.begins_with("--at="): at = float(a.substr(5))
		elif a.begins_with("--out="): out = a.substr(6)
		elif a == "--lose": lose = true
		elif a == "--practice": prac = true
	var r := ResultScreen.new()
	var ps := []
	var names := ["Dinis", "Vesper (bot)", "Rook (bot)", "Juno (bot)", "Onyx (bot)", "Pike (bot)", "Sable (bot)", "Wren (bot)", "Talon (bot)", "Moss (bot)"]
	for i in 10:
		ps.append({"pid": i + 1, "team": i % 2, "name": names[i], "agent": Data.agents[i % Data.agents.size()].key, "acs": [212, 305, 268, 190, 241, 160, 288, 201, 133, 176][i], "k": 20 - i, "d": 10 + i, "a": i, "dmg": 3000 - i * 200, "hs": 10, "bodyHits": 30, "legs": 5, "fb": i % 3, "tr": (i * 2) % 3, "plants": (i + 1) % 4 if i % 2 == 0 else 0, "defuses": i % 2})
	var rrd := {"delta": 24, "r": 10, "rr": 12, "name": "Gold 2", "up": true, "down": false, "from": {"r": 9, "rr": 88, "name": "Gold 1"}}
	if rr == "down": rrd = {"delta": -18, "r": 8, "rr": 90, "name": "Silver 3", "up": false, "down": true, "from": {"r": 9, "rr": 8, "name": "Gold 1"}}
	elif rr == "same": rrd = {"delta": 21, "r": 9, "rr": 63, "name": "Gold 1", "up": false, "down": false, "from": {"r": 9, "rr": 42, "name": "Gold 1"}}
	var daily := [
		{"id": "win", "text": "Win a match", "goal": 1, "xp": 1500, "before": 0, "prog": 1, "done": true, "now": true},
		{"id": "kills", "text": "Get 15 kills", "goal": 15, "xp": 1500, "before": 3, "prog": 15, "done": true, "now": true},
		{"id": "dmg", "text": "Deal 5,000 damage", "goal": 5000, "xp": 2000, "before": 1200, "prog": 4200, "done": false, "now": false},
		{"id": "plants", "text": "Plant the spike 3 times", "goal": 3, "xp": 2000, "before": 3, "prog": 3, "done": true, "now": false}]
	var rw := {"xp": 5640, "prism": 150, "rad": 3, "rr": rrd if not prac else null, "level0": 7, "xp0": 2900, "level": 9, "xpNow": 790,
		"parts": [["Match played", 500] if lose else ["Victory", 1000], ["Rounds played", 520], ["Kills", 400]] + ([] if prac else [["Daily challenges", 3000]]), "daily": null if prac else daily, "dailyXp": 0 if prac else 3000, "dailyOff": prac,
		"weekly": null if prac else [{"id": "wkills", "text": "Get 60 kills", "goal": 60, "xp": 6500, "before": 22, "prog": 42, "done": false, "now": false}],
		"weeklyXp": 0,
		"pass": null if prac else {"season": "s1", "gain": 5640, "xp0": 21000, "xp": 26640, "tier0": 6, "tier": 7, "rewards": [{"tier": 7, "kind": "rad", "amount": 10}]},
		"mastery": null if prac else {"agent": "kairo", "gain": 1120, "xp0": 1900, "xp": 3020, "lv0": 2, "lv": 3, "rewards": [{"lv": 3, "kind": "card", "id": "kairo_1"}]}}
	var draw := "--draw" in OS.get_cmdline_user_args()   # empate no prolongamento do Competitivo
	r.res = {"team": 0, "winner": -1 if draw else (1 if lose else 0), "draw": draw, "score": [15, 15] if draw else ([13, 9] if not lose else [9, 13]), "players": ps, "you": 1, "mode": "practice" if prac else "comp", "reward": rw}
	# --dm: Deathmatch (lugares pelos abates; com --lose fico em 4.º)
	if "--dm" in OS.get_cmdline_user_args():
		var order := range(10)
		if lose: order = [1, 2, 3, 0, 4, 5, 6, 7, 8, 9]
		for i in 10:
			var q: Dictionary = ps[order[i]]
			q.place = i + 1; q.k = 40 - i * 3; q.team = order[i] % 2
		r.res.merge({"dm": true, "first": int(ps[order[0]].pid), "winner": -1, "mode": "deathmatch", "score": [0, 0]}, true)
		r.res.reward.rr = null
	r.start_step = step
	add_child(r)
	await get_tree().create_timer(at).timeout
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png(out)
	print("SHOT result ", out)
	get_tree().quit()
