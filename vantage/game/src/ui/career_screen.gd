class_name CareerScreen
extends Control
## Carreira: totais do jogador em cima e o histórico das partidas (a mais recente primeiro), como no Valorant:
## vitória/derrota, resultado, mapa, modo, agente, K/D/A, ACS e data. O servidor guarda até 50 partidas por jogador;
## o ecrã mostra logo as 10 que vêm no perfil e pede a lista toda ('career') ao abrir.

var matches: Array = []
var stats: Dictionary = {}
var list_box: VBoxContainer
var scroll: ScrollContainer
var count_l: Label
var cards: Array = []
var short := false

func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	stats = Net.profile.get("stats", {})
	var h: Array = (Net.profile.get("history", []) as Array).duplicate()
	h.reverse()
	matches = h
	_build()
	Net.message.connect(_on_msg)
	Net.send_json({"t": "career"})

func _exit_tree() -> void:
	if Net.message.is_connected(_on_msg): Net.message.disconnect(_on_msg)

func _on_msg(m: Dictionary) -> void:
	# ligou (ou voltou a ligar) com o ecrã aberto: volta a pedir a lista
	if m.get("t", "") == "welcome":
		Net.send_json({"t": "career"})
		return
	if m.get("t", "") != "career": return
	if m.get("stats") is Dictionary: stats = m.stats
	if m.get("matches") is Array: matches = m.matches
	_fill_stats()
	_fill_list()

func _build() -> void:
	var vs := get_viewport_rect().size
	short = vs.y < 640.0
	var head := UI.label("CAREER", "display", 40 if short else 48, UI.TEXT)
	head.position = Vector2(60, 76 if short else 84)
	add_child(head)
	# totais: 5 cartões numa linha; em ecrãs baixos (telemóvel) ficam ao lado do título para sobrar altura à lista
	var top := 160.0
	var ch := 92.0
	var x0 := 60.0
	if short:
		top = 78.0; ch = 62.0
		x0 = 60.0 + UI.font("display").get_string_size("CAREER", HORIZONTAL_ALIGNMENT_LEFT, -1, 40).x + 28.0
	var n := 5
	var gap := 10.0 if short else 14.0
	var cw := (vs.x - 60.0 - x0 - gap * (n - 1)) / n
	for i in n:
		var c := StatCard.new()
		c.compact = short
		c.position = Vector2(x0 + i * (cw + gap), top); c.size = Vector2(cw, ch)
		add_child(c)
		cards.append(c)
	_fill_stats()
	var ly := top + ch + (16.0 if short else 28.0)
	# mestria: os 4 agentes com mais XP (como os agentes de topo da carreira do Valorant)
	var mcap := UI.caps("Agent mastery", 15, UI.TEXT2)
	mcap.position = Vector2(60, ly)
	add_child(mcap)
	var mh := 56.0 if short else 66.0
	var mg := 10.0 if short else 14.0
	var mw := (vs.x - 120.0 - mg * 3.0) / 4.0
	for i in 4:
		var mc := MasteryCard.new()
		mc.rank_i = i
		mc.position = Vector2(60 + i * (mw + mg), ly + 22); mc.size = Vector2(mw, mh)
		add_child(mc)
	ly += 22.0 + mh + (14.0 if short else 22.0)
	var cap := UI.caps("Match history", 15, UI.TEXT2)
	cap.position = Vector2(60, ly)
	add_child(cap)
	count_l = UI.caps("", 14, UI.TEXT3)
	count_l.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	count_l.position = Vector2(vs.x - 360, ly + 1); count_l.size = Vector2(300, 18)
	add_child(count_l)
	scroll = ScrollContainer.new()
	scroll.position = Vector2(60, ly + 26); scroll.size = Vector2(vs.x - 120, vs.y - ly - 26 - 34)   # por baixo fica o estado da ligação
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	scroll.vertical_scroll_mode = ScrollContainer.SCROLL_MODE_SHOW_NEVER   # arrasta-se com o dedo; sem barra
	add_child(scroll)
	list_box = VBoxContainer.new()
	list_box.add_theme_constant_override("separation", 6)
	list_box.custom_minimum_size = Vector2(vs.x - 120, 0)
	scroll.add_child(list_box)
	_fill_list()

func _fill_stats() -> void:
	if cards.is_empty(): return
	var st := stats
	var kd := float(st.get("kills", 0)) / maxf(1.0, float(st.get("deaths", 0)))
	var hs := 100.0 * float(st.get("hs", 0)) / maxf(1.0, float(st.get("hits", 0)))
	var wr := 100.0 * float(st.get("wins", 0)) / maxf(1.0, float(st.get("matches", 0)))
	var adr := float(st.get("dmg", 0)) / maxf(1.0, float(st.get("rounds", 0)))
	var vals := [["MATCHES", str(int(st.get("matches", 0)))], ["WIN RATE", "%.0f%%" % wr], ["K/D", "%.2f" % kd],
		["HEADSHOT %", "%.0f%%" % hs], ["DMG / ROUND", "%.0f" % adr]]
	for i in cards.size():
		cards[i].title = vals[i][0]; cards[i].value = vals[i][1]
		cards[i].queue_redraw()

func _fill_list() -> void:
	for c in list_box.get_children(): c.queue_free()
	var wins := 0
	for h in matches: if h.get("won", false): wins += 1
	count_l.text = ("LAST %d  ·  %dW  %dL" % [matches.size(), wins, matches.size() - wins]) if not matches.is_empty() else ""
	if matches.is_empty():
		var e := UI.label("No matches yet. Play one and it shows up here.", "medium", 17, UI.TEXT3)
		list_box.add_child(e)
		return
	var rh := 58.0 if short else 70.0
	for i in matches.size():
		var row := MatchRow.new()
		row.data = matches[i]
		row.custom_minimum_size = Vector2(list_box.custom_minimum_size.x, rh)
		list_box.add_child(row)
		# entrada em cascata (só as primeiras, as outras já estão fora do ecrã)
		if i < 10:
			row.modulate.a = 0.0
			var tw := row.create_tween()
			tw.tween_interval(0.03 * i)
			tw.tween_property(row, "modulate:a", 1.0, 0.18).set_ease(Tween.EASE_OUT)

## data local (o servidor guarda em ms UTC): «TODAY», «YESTERDAY» ou «07 DEC»; e a hora
static func when(at_ms: float) -> Array:
	if at_ms <= 0.0: return ["", ""]
	var bias := int(Time.get_time_zone_from_system().get("bias", 0)) * 60
	var t := int(at_ms / 1000.0) + bias
	var now := int(Time.get_unix_time_from_system()) + bias
	var d := Time.get_datetime_dict_from_unix_time(t)
	var day := int(t / 86400.0)
	var today := int(now / 86400.0)
	var months := ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
	var dl := "TODAY" if day == today else ("YESTERDAY" if day == today - 1 else "%02d %s" % [d.day, months[clampi(int(d.month) - 1, 0, 11)]])
	return [dl, "%02d:%02d" % [d.hour, d.minute]]

class StatCard extends Control:
	var title := ""
	var value := ""
	var compact := false
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_IGNORE
	func _draw() -> void:
		draw_colored_polygon(UI.chamfer_points(Rect2(Vector2.ZERO, size), 12, [true, false, true, false]), Color(1, 1, 1, 0.05))
		var px := 12.0 if compact else 16.0
		draw_string(UI.font("cond"), Vector2(px, 21 if compact else 28), title, HORIZONTAL_ALIGNMENT_LEFT, size.x - px - 8, 14 if compact else 15, UI.TEXT3)
		var f := UI.font("display")
		draw_string(f, Vector2(px, size.y - (9 if compact else 16)), value, HORIZONTAL_ALIGNMENT_LEFT, -1, UI.fit_size(f, value, size.x - px - 12, 28 if compact else 40, 18), UI.TEXT)

## uma partida: agente | resultado | K/D/A | ACS | data
class MatchRow extends Control:
	var data := {}
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_IGNORE
	func _draw() -> void:
		var won: bool = data.get("won", false)
		var c := UI.ALLY if won else UI.ENEMY
		var W := size.x
		var H := size.y
		var cy := H / 2.0
		var fd := UI.font("display")
		var fc := UI.font("cond")
		# fundo: faixa da cor do resultado à esquerda, a desvanecer para a direita
		var bg := PackedVector2Array([Vector2(0, 0), Vector2(W, 0), Vector2(W, H), Vector2(0, H)])
		draw_polygon(bg, PackedColorArray([Color(c, 0.16), Color(1, 1, 1, 0.035), Color(1, 1, 1, 0.035), Color(c, 0.16)]))
		draw_rect(Rect2(0, 0, 4, H), c)
		# arte do mapa à direita, esbatida (como o histórico do Valorant)
		var mt := Mastery.map_tex(str(data.get("map", "")))
		if mt: Mastery.draw_cover(self, mt, Rect2(W * 0.56, 0, W * 0.44, H), 0.5, 0.5, Color(1, 1, 1, 0.16))
		# agente: quadrado com a cor do agente e o ícone da função, nome e modo/mapa ao lado
		var ag: Dictionary = Data.agent_by_key.get(str(data.get("agent", "")), {})
		var acol := Color(str(ag.get("color", "#7f8a99")))
		var s := H - 16.0
		var tile := Rect2(16, 8, s, s)
		draw_colored_polygon(UI.chamfer_points(tile, 8, [true, false, true, false]), Color(acol, 0.28))
		draw_rect(Rect2(tile.position.x + 8, tile.end.y - 3, s - 8, 3), acol)
		if not ag.is_empty() and Mastery.portrait(str(ag.key)): Mastery.draw_bust(self, str(ag.key), tile.grow(-1))
		else:
			var ic := UI.icon(UI.role_icon(str(ag.get("role", ""))))
			if ic: draw_texture_rect(ic, Rect2(tile.get_center() - Vector2(s, s) * 0.27, Vector2(s, s) * 0.54), false, Color(1, 1, 1, 0.9))
		var nx := tile.end.x + 14.0
		var a_end := W * 0.34 - 10.0
		var an := str(ag.get("name", "—")).to_upper()
		draw_string(fd, Vector2(nx, cy - 2), an, HORIZONTAL_ALIGNMENT_LEFT, a_end - nx, UI.fit_size(fd, an, a_end - nx, 24 if H > 60 else 21, 14), UI.TEXT)
		var mk := str(data.get("mode", ""))
		var mode := (str(Menu.mode_info(mk)[0]) if mk in Menu.MODE_KEYS else mk).to_upper()   # nome do modo como no PLAY (TDM → TEAM DEATHMATCH)
		var mp := str(data.get("map", "")).to_upper()
		var parts := PackedStringArray()
		for x in [mode, mp]: if x != "": parts.append(x)
		var sub := "  ·  ".join(parts) if not parts.is_empty() else "MATCH"
		if UI.icon(UI.mode_icon(mk)):
			UI.draw_icon_at(self, UI.mode_icon(mk), Vector2(nx + 8, cy + 14), 17.0, Color(1, 1, 1, 0.75))
			draw_string(fc, Vector2(nx + 21, cy + 19), sub, HORIZONTAL_ALIGNMENT_LEFT, a_end - nx - 21, 14, UI.TEXT3)
		else: draw_string(fc, Vector2(nx, cy + 19), sub, HORIZONTAL_ALIGNMENT_LEFT, a_end - nx, 14, UI.TEXT3)
		# resultado: 13 – 9 grande na cor, VITÓRIA/DERROTA por baixo
		var rx := W * 0.34
		var sc: Array = data.get("score", [])
		var score_t := "%d – %d" % [int(sc[0]), int(sc[1])] if sc.size() == 2 else ("WIN" if won else "LOSS")
		draw_string(fd, Vector2(rx, cy + 4), score_t, HORIZONTAL_ALIGNMENT_LEFT, -1, 30 if H > 60 else 26, c)
		var res_t := "VICTORY" if won else "DEFEAT"
		if int(data.get("place", 0)) > 0: res_t = ("%s PLACE" % UI.ordinal(int(data.place))).to_upper()   # Deathmatch: o lugar
		match str(data.get("ff", "")):
			"us": res_t += "  ·  SURRENDERED"
			"them": res_t += "  ·  ENEMY FF"
		draw_string(fc, Vector2(rx, cy + 22), res_t, HORIZONTAL_ALIGNMENT_LEFT, W * 0.22, 14, Color(c, 0.8))
		# K / D / A
		var kx := W * 0.58
		var kda := "%d / %d / %d" % [int(data.get("k", 0)), int(data.get("d", 0)), int(data.get("a", 0))]
		draw_string(fd, Vector2(kx, cy + 2), kda, HORIZONTAL_ALIGNMENT_LEFT, -1, 24 if H > 60 else 21, UI.TEXT)
		draw_string(fc, Vector2(kx, cy + 21), "K / D / A", HORIZONTAL_ALIGNMENT_LEFT, -1, 14, UI.TEXT3)
		# ACS
		var sx := W * 0.75
		draw_string(fd, Vector2(sx, cy + 2), str(int(data.get("acs", 0))), HORIZONTAL_ALIGNMENT_LEFT, -1, 24 if H > 60 else 21, UI.TEXT)
		draw_string(fc, Vector2(sx, cy + 21), "ACS", HORIZONTAL_ALIGNMENT_LEFT, -1, 14, UI.TEXT3)
		# data e hora à direita
		var wd: Array = CareerScreen.when(float(data.get("at", 0)))
		draw_string(fc, Vector2(0, cy + 1), wd[0], HORIZONTAL_ALIGNMENT_RIGHT, W - 18, 16, UI.TEXT2)
		draw_string(fc, Vector2(0, cy + 20), wd[1], HORIZONTAL_ALIGNMENT_RIGHT, W - 18, 14, UI.TEXT3)

## mestria de um agente: retrato, nome, emblema do nível e barra de XP até ao seguinte
class MasteryCard extends Control:
	var rank_i := 0       # posição na lista dos agentes com mais XP (o perfil pode chegar depois de o ecrã abrir)
	var _acc := 0.0
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_IGNORE
	func _process(d: float) -> void:
		_acc += d
		if _acc > 0.5: _acc = 0.0; queue_redraw()
	func _draw() -> void:
		var keys := []
		for a in Data.agents: keys.append(str(a.key))
		keys.sort_custom(func(a, b): return int(Mastery.mine(a).get("xp", 0)) > int(Mastery.mine(b).get("xp", 0)))
		var agent: String = keys[rank_i] if rank_i < keys.size() else ""
		var ag: Dictionary = Data.agent_by_key.get(agent, {})
		if ag.is_empty(): return
		var col := Color(str(ag.color))
		var me := Mastery.mine(agent)
		var pr := Mastery.progress(int(me.get("xp", 0)))
		var r := Rect2(Vector2.ZERO, size)
		draw_colored_polygon(UI.chamfer_points(r, 10, [true, false, true, false]), Color(1, 1, 1, 0.05))
		var s := size.y
		var pr_r := Rect2(0, 0, s, s)
		draw_rect(pr_r, Color(col.darkened(0.6), 0.9))
		Mastery.draw_bust(self, agent, pr_r)
		draw_rect(Rect2(0, s - 3, s, 3), col)
		var fd := UI.font("display")
		var fc := UI.font("cond")
		var x := s + 12.0
		var bs := minf(15.0, s * 0.26)
		Mastery.draw_badge(self, Vector2(size.x - bs - 10.0, s * 0.42), bs, int(pr[0]), col)
		draw_string(fd, Vector2(x, s * 0.48), str(ag.name), HORIZONTAL_ALIGNMENT_LEFT, size.x - x - bs * 2 - 20, UI.fit_size(fd, str(ag.name), size.x - x - bs * 2 - 20, 24, 14), UI.TEXT)
		var top := int(pr[0]) >= Mastery.max_level()
		var k := 1.0 if top else float(pr[1]) / maxf(1.0, float(pr[2]))
		var bw := size.x - x - 12.0
		draw_rect(Rect2(x, s * 0.64, bw, 3), Color(1, 1, 1, 0.1))
		draw_rect(Rect2(x, s * 0.64, bw * k, 3), UI.GOLD if top else col)
		draw_string(UI.font("condsp"), Vector2(x, s * 0.64 + 16), "MAX LEVEL" if top else "LV %d  ·  %s / %s XP" % [int(pr[0]), UI.money(int(pr[1])), UI.money(int(pr[2]))], HORIZONTAL_ALIGNMENT_LEFT, bw, 13, UI.TEXT3)
