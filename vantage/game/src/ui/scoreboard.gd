class_name Scoreboard
extends Control
## Tabela de pontuação (K / D / A, ACS, créditos dos colegas) e menu rápido (sair da partida).

var view: MatchView
var with_menu := false

func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_STOP

func toggle(menu := false) -> void:
	with_menu = menu
	visible = not visible
	if visible:
		refresh()
		_enter()
		Sfx.play("panel", -10.0)

## abrir: o fundo escurece em 140 ms e o resto desce 14 px e aparece, linha a linha (12 ms entre elas, até 150 ms)
func _enter() -> void:
	var i := 0
	for c in get_children():
		if not (c is CanvasItem): continue
		if i == 0:
			c.modulate.a = 0.0
			Motion.tw(c, "enter").tween_property(c, "modulate:a", 1.0, 0.14).set_ease(Tween.EASE_OUT)
		else:
			Motion.enter(c, minf(0.012 * i, 0.15), Vector2(0, -14), 0.2)
		i += 1

func refresh() -> void:
	for c in get_children(): c.queue_free()
	var vs := get_viewport_rect().size
	var bg := ColorRect.new()
	bg.color = Color(0.03, 0.04, 0.06, 0.94)
	bg.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	bg.gui_input.connect(func(e): if UI.tap_down(e): visible = false)
	add_child(bg)
	var w := minf(980.0, vs.x - 80.0)
	var x0 := (vs.x - w) / 2.0
	var my := view.team
	var dm: bool = view.dm()
	var htxt := "%d  —  %d" % [view.score[my], view.score[1 - my]]
	# Deathmatch: uma só lista, por abates; no topo o meu lugar e o objetivo
	if dm: htxt = "%s  ·  FIRST TO %d" % [UI.ordinal(view.dm_place()).to_upper(), int(view.info.tdm.get("kills", 40))]
	var head := UI.label(htxt, "display", 44, UI.TEXT, HORIZONTAL_ALIGNMENT_CENTER)
	head.position = Vector2(x0, 20); head.size = Vector2(w, 56)
	add_child(head)
	var cols := [["AGENT", 0.0], ["PLAYER", 0.08], ["ACS", 0.5], ["K", 0.62], ["D", 0.7], ["A", 0.78], ["PLACE" if dm else "CREDITS", 0.86]]
	for c in cols:
		var l := UI.caps(c[0], 14, UI.TEXT3)
		l.position = Vector2(x0 + w * c[1], 90)
		add_child(l)
	var y := 114.0
	# 10 jogadores (5 contra 5): as linhas encolhem se o ecrã for baixo, para caber tudo acima do botão
	var rh := clampf((vs.y - 114.0 - 100.0 - 28.0) / maxf(1.0, float(view.roster.size())), 30.0, 44.0)
	for t in ([-1] if dm else [my, 1 - my]):
		var ids := []
		for pid in view.roster:
			if dm or int(view.roster[pid].get("team", -1)) == t: ids.append(pid)
		if dm: ids.sort_custom(func(a, b): return view.dm_place(int(a)) < view.dm_place(int(b)))
		else: ids.sort_custom(func(a, b): return int(view.roster[a].get("score", 0)) > int(view.roster[b].get("score", 0)))
		for pid in ids:
			var r: Dictionary = view.roster[pid]
			var row := Row.new()
			row.position = Vector2(x0, y); row.size = Vector2(w, rh - 4.0)
			row.col = UI.team_color(pid == view.me if dm else t == my)
			row.me = pid == view.me
			row.card = "" if r.get("bot", false) else str(r.get("card", ""))
			add_child(row)
			# tocar na linha de outro jogador (humano): silenciar ou denunciar (como no Valorant)
			if pid != view.me and not r.get("bot", false):
				var hit := Button.new()
				hit.flat = true; hit.focus_mode = Control.FOCUS_NONE
				hit.position = row.position; hit.size = row.size
				hit.add_theme_stylebox_override("normal", StyleBoxEmpty.new())
				hit.add_theme_stylebox_override("hover", UI.box(Color(1, 1, 1, 0.04), Color(1, 1, 1, 0.12), 1))
				hit.add_theme_stylebox_override("pressed", UI.box(Color(1, 1, 1, 0.08), Color(1, 1, 1, 0.2), 1))
				var ppid := int(pid); var nm := str(r.get("name", "?")); var ry := y
				hit.pressed.connect(func(): _player_menu(ppid, nm, Vector2(x0 + w - 330, ry + rh)))
				add_child(hit)
			if VoiceChat.muted.has(int(pid)):
				var ml := UI.caps("MUTED", 12, UI.TEXT3)
				ml.position = Vector2(x0 + w * 0.44, y + 12)
				add_child(ml)
			var ag: Dictionary = Data.agent_by_key.get(str(r.get("agent", "")), {})
			var a := UI.label(str(ag.get("name", "—")), "display", 18, Color(ag.get("color", "#888888")))
			a.position = Vector2(x0 + 12, y + 6)
			add_child(a)
			var n := UI.label(str(r.get("name", "?")), "bold", 17, UI.TEXT)
			n.position = Vector2(x0 + w * 0.08 + 40, y + 8)
			add_child(n)
			# título equipado (dourado) a seguir ao nome
			var tt := Mastery.title_text(str(r.get("title", "")))
			if tt != "":
				var tl := UI.label(tt.to_upper(), "cond", 14, UI.GOLD)
				tl.position = Vector2(n.position.x + n.get_minimum_size().x + 12, y + 11)
				tl.size = Vector2(maxf(0.0, x0 + w * 0.48 - tl.position.x), 18)
				tl.clip_text = true
				add_child(tl)
			var rounds := maxi(1, view.round_n)
			var vals := [str(int(round(float(r.get("score", 0)) / rounds))), str(int(r.get("k", 0))), str(int(r.get("d", 0))), str(int(r.get("a", 0)))]
			var xs := [0.5, 0.62, 0.7, 0.78]
			for i in 4:
				var l := UI.label(vals[i], "cond", 18, UI.TEXT)
				l.position = Vector2(x0 + w * xs[i], y + 8)
				add_child(l)
			if dm:
				var pl := view.dm_place(int(pid))
				var l3 := UI.label(UI.ordinal(pl).to_upper(), "cond", 18, UI.GOLD if pl == 1 else UI.TEXT)
				l3.position = Vector2(x0 + w * 0.86, y + 8)
				add_child(l3)
			elif t == my:
				var cr := 0
				for m in view.econ.get("mates", []):
					if int(m.pid) == pid: cr = int(m.credits)
				var l2 := UI.label("\uE001 " + UI.money(cr), "cond", 18, UI.GOLD)
				l2.position = Vector2(x0 + w * 0.86, y + 8)
				add_child(l2)
			y += rh
		y += 14
	if with_menu:
		var b := Button.new()
		b.text = "LEAVE MATCH"
		b.position = Vector2(vs.x / 2.0 - 110, vs.y - 74); b.size = Vector2(220, 50)
		b.add_theme_font_override("font", UI.font("cond"))
		b.add_theme_font_size_override("font_size", 18)
		b.add_theme_stylebox_override("normal", UI.box(Color(UI.ENEMY, 0.18), UI.ENEMY, 1))
		b.add_theme_stylebox_override("pressed", UI.box(Color(UI.ENEMY, 0.35), UI.ENEMY, 1))
		b.add_theme_stylebox_override("focus", StyleBoxEmpty.new())
		b.pressed.connect(func(): Net.send_json({"t": "leave"}))
		add_child(b)

class Row extends Control:
	var col := Color.WHITE
	var me := false
	var card := ""
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_IGNORE
	func _draw() -> void:
		# cartão de jogador (arte larga) por trás do nome, escurecido
		if card != "":
			var cr := Rect2(size.x * 0.08, 0, size.x * 0.4, size.y)
			Mastery.draw_cover(self, Mastery.card_tex(card, true), cr, 0.5, 0.5, Color(0.45, 0.45, 0.5, 0.85))
		draw_rect(Rect2(Vector2.ZERO, size), Color(col, 0.16 if me else 0.08))
		draw_rect(Rect2(0, 0, 3, size.y), col)

## menu de um jogador da tabela: silenciar (voz e texto) e denunciar com um motivo
var _pm: Control
func _player_menu(pid: int, pname: String, at: Vector2) -> void:
	if _pm: _pm.queue_free()
	var vs := get_viewport_rect().size
	var box := PanelContainer.new()
	var sb := UI.box(Color(0.04, 0.05, 0.07, 0.97), Color(1, 1, 1, 0.18), 1)
	sb.content_margin_left = 12; sb.content_margin_right = 12; sb.content_margin_top = 10; sb.content_margin_bottom = 10
	box.add_theme_stylebox_override("panel", sb)
	var col := VBoxContainer.new(); col.add_theme_constant_override("separation", 8)
	box.add_child(col)
	col.add_child(UI.label(pname, "bold", 17, UI.TEXT))
	var muted := VoiceChat.muted.has(pid)
	col.add_child(W.btn("UNMUTE" if muted else "MUTE VOICE AND TEXT", Vector2(306, 44), false, func():
		if muted: VoiceChat.muted.erase(pid)
		else: VoiceChat.muted[pid] = true
		_pm.queue_free(); _pm = null; refresh()))
	col.add_child(UI.caps("REPORT", 12, UI.TEXT3))
	var grid := GridContainer.new(); grid.columns = 2
	grid.add_theme_constant_override("h_separation", 6); grid.add_theme_constant_override("v_separation", 6)
	col.add_child(grid)
	for rs in [["CHEATING", "cheating"], ["ABUSIVE CHAT", "abuse"], ["AFK", "afk"], ["GRIEFING", "griefing"]]:
		var key: String = rs[1]
		grid.add_child(W.btn(rs[0], Vector2(150, 40), false, func():
			Net.send_json({"t": "report", "pid": pid, "reason": key})
			_pm.queue_free(); _pm = null))
	add_child(box)
	_pm = box
	await get_tree().process_frame
	box.position = Vector2(clampf(at.x, 10.0, vs.x - box.size.x - 10.0), clampf(at.y, 10.0, vs.y - box.size.y - 10.0))

