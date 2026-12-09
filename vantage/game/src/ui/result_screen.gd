class_name ResultScreen
extends Control
## Fim de partida: VITÓRIA/DERROTA, resultado, tabela das duas equipas (ACS, K/D/A, dano, HS%) e recompensas.

signal done

var res := {}

func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	var bg := ColorRect.new()
	bg.color = UI.INK
	bg.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(bg)
	var vs := get_viewport_rect().size
	if res.get("aborted", false):
		var t := UI.label("MATCH ENDED", "display", 72, UI.TEXT, HORIZONTAL_ALIGNMENT_CENTER)
		t.position = Vector2(0, vs.y * 0.3); t.size = Vector2(vs.x, 90)
		add_child(t)
		var s := UI.label(str(res.get("why", "The match was closed before the end.")), "medium", 18, UI.TEXT3, HORIZONTAL_ALIGNMENT_CENTER)
		s.position = Vector2(0, vs.y * 0.3 + 96); s.size = Vector2(vs.x, 30)
		add_child(s)
		_continue(vs)
		return
	var my_team := int(res.get("team", 0))
	var won: bool = int(res.get("winner", -1)) == my_team
	var sc: Array = res.get("score", [0, 0])
	var c := UI.ALLY if won else UI.ENEMY
	var glow := Glow.new()
	glow.col = c
	glow.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(glow)
	# ecrãs baixos (telemóvel): cabeçalho mais compacto e linhas da tabela pela altura que sobra
	var short := vs.y < 640.0
	var title := UI.label("VICTORY" if won else "DEFEAT", "display", 64 if short else 96, c, HORIZONTAL_ALIGNMENT_CENTER)
	title.position = Vector2(0, 16 if short else 40); title.size = Vector2(vs.x, 80 if short else 110)
	add_child(title)
	var score_l := UI.label("%d  —  %d" % [int(sc[my_team]), int(sc[1 - my_team])], "display", 34 if short else 40, UI.TEXT, HORIZONTAL_ALIGNMENT_CENTER)
	score_l.position = Vector2(0, 92 if short else 146); score_l.size = Vector2(vs.x, 44)
	add_child(score_l)
	var sub := UI.caps(str(Data.map.meta.name) + "  ·  " + str(res.get("mode", "unrated")), 15, UI.TEXT3)
	sub.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	sub.position = Vector2(0, 134 if short else 198); sub.size = Vector2(vs.x, 20)
	add_child(sub)
	# tabela
	var players: Array = res.get("players", [])
	players = players.duplicate()
	players.sort_custom(func(a, b): return int(a.get("acs", 0)) > int(b.get("acs", 0)))
	var tw := minf(980.0, vs.x - 120.0)
	var tx := (vs.x - tw) / 2.0
	var y := 162.0 if short else 236.0
	var has_rw: bool = res.get("reward") != null and not (res.get("reward") as Dictionary).is_empty()
	var bottom := vs.y - (136.0 if has_rw and vs.y >= 640.0 else 84.0)
	var row_h := clampf((bottom - y - 30.0 - 10.0) / maxf(1.0, players.size()) - 3.0, 28.0, 40.0)
	var hdr := Row.new()
	hdr.header = true
	hdr.position = Vector2(tx, y); hdr.size = Vector2(tw, 26)
	add_child(hdr)
	y += 30
	var y0 := y
	var mvp_pid := int(players[0].pid) if not players.is_empty() else -1
	for t in [my_team, 1 - my_team]:
		for p in players:
			if int(p.team) != t: continue
			var r := Row.new()
			r.data = p; r.mate = t == my_team; r.me = int(p.pid) == int(res.get("you", -1)); r.mvp = int(p.pid) == mvp_pid
			r.position = Vector2(tx, y); r.size = Vector2(tw, row_h)
			add_child(r)
			r.modulate.a = 0.0
			var tn := r.create_tween()
			tn.tween_interval(0.25 + 0.035 * ((y - y0) / (row_h + 3.0)))
			tn.tween_property(r, "modulate:a", 1.0, 0.2)
			y += row_h + 3.0
		y += 10
	# recompensas
	var rw: Dictionary = res.get("reward", {}) if res.get("reward") != null else {}
	if not rw.is_empty():
		var rtxt := "+%d XP      +◆ %d" % [int(rw.get("xp", 0)), int(rw.get("prism", 0))]
		if int(rw.get("rad", 0)) > 0: rtxt += "      +%d RADIANITE" % int(rw.rad)
		# competitivo: RR ganho ou perdido e a divisão nova
		if rw.get("rr") is Dictionary:
			var rr: Dictionary = rw.rr
			var dd := int(rr.get("delta", 0))
			rtxt += "      %s%d RR  ·  %s%s" % ["+" if dd >= 0 else "−", absi(dd), str(rr.get("name", "")).to_upper(), "  ▲" if rr.get("up", false) else ("  ▼" if rr.get("down", false) else "")]
		var rl := UI.label(rtxt, "cond", 22, UI.GOLD, HORIZONTAL_ALIGNMENT_CENTER)
		# telemóvel: no canto de cima à direita (em baixo estão os dois botões)
		rl.position = Vector2(0, vs.y - 128) if vs.y >= 640.0 else Vector2(vs.x - 320, 22)
		rl.size = Vector2(vs.x, 30) if vs.y >= 640.0 else Vector2(296, 30)
		if vs.y < 640.0:   # largura pelo texto (XP, Prism, Radianite e, no competitivo, RR)
			rl.size.x = UI.font("cond").get_string_size(rtxt, HORIZONTAL_ALIGNMENT_LEFT, -1, 22).x + 16.0
			rl.position.x = vs.x - 24.0 - rl.size.x
		if vs.y < 640.0: rl.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		add_child(rl)
	if res.get("profile") != null: Net.profile = res.profile
	_continue(vs)
	# vitória: música própria (o toque curto fica só para a derrota)
	Music.play("victory" if won else "defeat", 0.4)

## CONTINUE volta ao menu (sozinho ao fim de AUTO_BACK s, como no Valorant); PLAY AGAIN entra logo na fila do mesmo modo
const AUTO_BACK := 20.0
var again := false
var _left := AUTO_BACK
var _cont: Button
var _gone := false

func _continue(vs: Vector2) -> void:
	var by := vs.y - (76 if vs.y < 640.0 else 92)
	var aborted: bool = res.get("aborted", false)
	_cont = W.btn("CONTINUE", Vector2(300, 60), aborted, func(): _finish(false))
	_cont.position = Vector2((vs.x - 300) / 2.0 + (0.0 if aborted else 160.0), by)
	add_child(_cont)
	if not aborted:
		var pa := W.btn("PLAY AGAIN", Vector2(300, 60), true, func(): _finish(true))
		pa.position = Vector2((vs.x - 300) / 2.0 - 160.0, by)
		add_child(pa)

func _finish(play_again: bool) -> void:
	if _gone: return
	_gone = true
	again = play_again
	done.emit()

func _process(d: float) -> void:
	if _cont == null or _gone: return
	_left -= d
	_cont.text = "CONTINUE  %d" % maxi(0, int(ceil(_left)))
	if _left <= 0.0: _finish(false)

class Glow extends Control:
	var col := Color.WHITE
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_IGNORE
	func _draw() -> void:
		var w := size.x
		var g := PackedColorArray([Color(col, 0.0), Color(col, 0.0), Color(col, 0.16), Color(col, 0.16)])
		draw_polygon(PackedVector2Array([Vector2(0, 260), Vector2(w, 260), Vector2(w, 0), Vector2(0, 0)]), g)

class Row extends Control:
	var data := {}
	var header := false
	var mate := true
	var me := false
	var mvp := false
	const COLS := [["", 0.0], ["ACS", 0.40], ["K", 0.48], ["D", 0.53], ["A", 0.58], ["DMG", 0.64], ["HS%", 0.72], ["FB", 0.79], ["TR", 0.85], ["P/D", 0.91]]
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_IGNORE
	func _draw() -> void:
		var f := UI.font("cond")
		if header:
			for c in COLS: if c[0] != "": draw_string(f, Vector2(size.x * c[1], 18), c[0], HORIZONTAL_ALIGNMENT_LEFT, -1, 15, UI.TEXT3)
			return
		var c := UI.ALLY if mate else UI.ENEMY
		draw_rect(Rect2(Vector2.ZERO, size), Color(c, 0.13 if me else 0.07))
		draw_rect(Rect2(0, 0, 3, size.y), c)
		var ag: Dictionary = Data.agent_by_key.get(str(data.get("agent", "")), {})
		var x := 14.0
		if not ag.is_empty():
			draw_string(f, Vector2(x, size.y / 2.0 + 6), str(ag.name).to_upper(), HORIZONTAL_ALIGNMENT_LEFT, 110, 16, Color(ag.color))
		x += 110
		draw_string(f, Vector2(x, size.y / 2.0 + 7), str(data.get("name", "")), HORIZONTAL_ALIGNMENT_LEFT, size.x * 0.40 - x - 60, 18, UI.TEXT if me else UI.TEXT2)
		if mvp: draw_string(f, Vector2(size.x * 0.40 - 54, size.y / 2.0 + 6), "MVP", HORIZONTAL_ALIGNMENT_LEFT, -1, 16, UI.GOLD)
		var hits := int(data.get("hs", 0)) + int(data.get("bodyHits", 0)) + int(data.get("legs", 0))
		var hs := 100.0 * float(data.get("hs", 0)) / maxf(1.0, float(hits))
		var vals := [str(int(data.get("acs", 0))), str(int(data.get("k", 0))), str(int(data.get("d", 0))), str(int(data.get("a", 0))), str(int(data.get("dmg", 0))), "%d%%" % int(hs), str(int(data.get("fb", 0))), str(int(data.get("tr", 0))), "%d/%d" % [int(data.get("plants", 0)), int(data.get("defuses", 0))]]
		for i in vals.size():
			draw_string(f, Vector2(size.x * COLS[i + 1][1], size.y / 2.0 + 7), vals[i], HORIZONTAL_ALIGNMENT_LEFT, -1, 18, UI.TEXT)
