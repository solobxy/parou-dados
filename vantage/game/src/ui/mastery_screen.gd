class_name MasteryPage
extends Control
## AGENTES › MESTRIA: nível de mestria do agente com a barra de XP e o trilho de 9 prémios (níveis 2 a 10: cartões de
## jogador e títulos). Tocar num prémio mostra-o em baixo; os ganhos equipam-se (o servidor valida).

var agent := ""
var right := 0.0          # onde acaba a área (começa a grelha dos agentes)
var sel := -1             # índice do prémio escolhido
var tiles: Array = []
var detail: Control
var t := 0.0

func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	Net.message.connect(_on_msg)
	_build()

func _exit_tree() -> void:
	if Net.message.is_connected(_on_msg): Net.message.disconnect(_on_msg)

func _on_msg(m: Dictionary) -> void:
	if m.get("t", "") == "identity":
		if not m.get("ok", false): Menu.toast(self, str(m.get("why", "Can't equip that")))
		else: Sfx.play("confirm", -6.0)
		_build()
	elif m.get("t", "") in ["welcome", "profile"]: _build()

func _build() -> void:
	for c in get_children(): c.queue_free()
	tiles.clear()
	var vs := get_viewport_rect().size
	var ag: Dictionary = Data.agent_by_key.get(agent, Data.agents[0])
	var col := Color(str(ag.color))
	var short := vs.y < 640.0
	var x0 := 48.0
	var w := right - x0
	var me := Mastery.mine(agent)
	var pr := Mastery.progress(int(me.get("xp", 0)))
	var lv := int(pr[0])
	# ---- cabeçalho: nome, emblema, barra de XP e como se ganha
	var y := 124.0 if not short else 112.0
	var head := Header.new()
	head.agent = ag; head.pr = pr
	head.position = Vector2(x0, y); head.size = Vector2(w, 96)
	add_child(head)
	y += 110.0
	# ---- trilho
	var rw := Mastery.rewards(agent)
	var n := rw.size()
	var gap := 10.0
	var tw := (w - gap * (n - 1)) / n
	var th := minf(tw * 1.9, vs.y - y - (150.0 if not short else 128.0))
	if sel < 0:
		sel = 0
		for i in n: if int(rw[i].lv) <= lv: sel = i
		# o próximo prémio por ganhar (se houver), senão o último ganho
		for i in n:
			if int(rw[i].lv) > lv: sel = i; break
	for i in n:
		var r: Dictionary = rw[i]
		var tile := RewardTile.new()
		tile.r = r; tile.col = col; tile.got = lv >= int(r.lv); tile.sel = i == sel
		tile.equipped = (str(Net.profile.get("card", "turf")) if r.kind == "card" else str(Net.profile.get("title", ""))) == str(r.id)
		tile.position = Vector2(x0 + i * (tw + gap), y); tile.size = Vector2(tw, th)
		tile.pressed.connect(func():
			sel = i
			Sfx.play("select", -9.0)
			_build())
		add_child(tile)
		tiles.append(tile)
		tile.modulate.a = 0.0
		var tn := tile.create_tween()
		tn.tween_interval(0.025 * i)
		tn.tween_property(tile, "modulate:a", 1.0, 0.18)
	# linha de progresso por baixo dos prémios
	var line := TrackLine.new()
	line.n = n; line.lv = lv; line.col = col; line.tw = tw; line.gap = gap; line.levels = rw.map(func(q): return int(q.lv))
	line.position = Vector2(x0, y + th + 8.0); line.size = Vector2(w, 30)
	add_child(line)
	# ---- detalhe do escolhido: nome, tipo, estado e EQUIP
	var dy := y + th + 46.0
	var r: Dictionary = rw[sel]
	var got := lv >= int(r.lv)
	var nm := Mastery.item_name(str(r.kind), str(r.id))
	var kind_t := "PLAYER CARD" if r.kind == "card" else "TITLE"
	var cap := UI.caps(kind_t + "  ·  MASTERY LEVEL %d" % int(r.lv), 14, col.lerp(UI.TEXT, 0.2))
	cap.position = Vector2(x0, dy)
	add_child(cap)
	var name_l := UI.label(nm.to_upper() if r.kind == "card" else "“" + nm + "”", "display", 34 if not short else 28, UI.TEXT)
	name_l.position = Vector2(x0, dy + 14)
	add_child(name_l)
	var bw := 240.0
	var b: Button
	var equipped := (str(Net.profile.get("card", "turf")) if r.kind == "card" else str(Net.profile.get("title", ""))) == str(r.id)
	if not got:
		b = W.btn("REACH LEVEL %d" % int(r.lv), Vector2(bw, 52))
		b.disabled = true
	elif equipped:
		b = W.btn("EQUIPPED", Vector2(bw, 52))
		b.disabled = true
	else:
		b = W.btn("EQUIP", Vector2(bw, 52), true, func():
			Net.send_json({"t": "identity", "card": r.id} if r.kind == "card" else {"t": "identity", "title": r.id}))
	b.position = Vector2(right - bw, dy + 4)
	add_child(b)
	var hint := "Shown on your party card, on the loading screen and on the scoreboard." if got else "Play %s to earn mastery XP: every round, kill and win counts (not in Practice)." % str(ag.name)
	var hl := UI.label(hint, "medium", 15, UI.TEXT3)
	hl.position = Vector2(x0, dy + 58 if not short else dy + 50); hl.size = Vector2(right - x0 - bw - 20, 20)
	add_child(hl)

## cabeçalho: papel + nome, emblema grande do nível, barra de XP
class Header extends Control:
	var agent := {}
	var pr := [1, 0, 0]
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_IGNORE
	func _draw() -> void:
		var col := Color(str(agent.color))
		var fd := UI.font("display")
		var fc := UI.font("cond")
		var lv := int(pr[0])
		var top := lv >= Mastery.max_level()
		Mastery.draw_badge(self, Vector2(40, 46), 38, lv, col)
		var x := 96.0
		draw_string(fc, Vector2(x, 22), str(agent.role).to_upper() + "  ·  AGENT MASTERY", HORIZONTAL_ALIGNMENT_LEFT, -1, 15, col)
		draw_string(fd, Vector2(x - 2, 74), str(agent.name), HORIZONTAL_ALIGNMENT_LEFT, -1, 50, UI.TEXT)
		var nw := fd.get_string_size(str(agent.name), HORIZONTAL_ALIGNMENT_LEFT, -1, 50).x
		var cw := fc.get_string_size(str(agent.role).to_upper() + "  ·  AGENT MASTERY", HORIZONTAL_ALIGNMENT_LEFT, -1, 15).x
		var bx := x + maxf(nw, cw) + 36.0
		var bw := clampf(size.x - bx - 10.0, 120.0, 460.0)
		draw_string(fc, Vector2(bx, 34), ("MAX LEVEL" if top else "LEVEL %d  →  %d" % [lv, lv + 1]), HORIZONTAL_ALIGNMENT_LEFT, -1, 17, UI.GOLD if top else UI.TEXT)
		var k := 1.0 if top else float(pr[1]) / maxf(1.0, float(pr[2]))
		draw_rect(Rect2(bx, 44, bw, 6), Color(1, 1, 1, 0.1))
		draw_rect(Rect2(bx, 44, bw * k, 6), UI.GOLD if top else col)
		var xp_t := "ALL REWARDS EARNED" if top else "%s / %s XP" % [UI.money(int(pr[1])), UI.money(int(pr[2]))]
		draw_string(fc, Vector2(bx, 70), xp_t, HORIZONTAL_ALIGNMENT_LEFT, bw, 14, UI.TEXT2)

## um prémio do trilho: cartão (arte alta) ou título (placa com o texto)
class RewardTile extends Control:
	signal pressed
	var r := {}
	var col := Color.WHITE
	var got := false
	var sel := false
	var equipped := false
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_STOP
	func _gui_input(e: InputEvent) -> void:
		if UI.tap_up(e): pressed.emit()
	func _draw() -> void:
		var rr := Rect2(Vector2.ZERO, size)
		var pts := UI.chamfer_points(rr, 10, [true, false, true, false])
		var fd := UI.font("display")
		var fc := UI.font("cond")
		if r.kind == "card":
			Mastery.draw_cover(self, Mastery.card_tex(str(r.id)), rr, 0.5, 0.35, Color(1, 1, 1, 1.0 if got else 0.3))
		else:
			draw_colored_polygon(pts, Color(col.darkened(0.7), 0.95 if got else 0.5))
			Menu.stripes(self, pts, size, 0.0, 4, 6.0, Color(col, 0.06))
			var txt := Mastery.item_name("title", str(r.id)).to_upper()
			var fs := UI.fit_size(fd, txt, size.x - 16, 24, 12)
			draw_multiline_string(fd, Vector2(8, size.y * 0.46), txt, HORIZONTAL_ALIGNMENT_CENTER, size.x - 16, fs, 3, Color(UI.TEXT, 1.0 if got else 0.4))
			draw_string(UI.font("condsp"), Vector2(0, 22), "TITLE", HORIZONTAL_ALIGNMENT_CENTER, size.x, 13, Color(UI.GOLD, 0.9 if got else 0.4))
		if not got:
			# cadeado
			var c := Vector2(size.x / 2.0, size.y * 0.72)
			draw_arc(c + Vector2(0, -9), 7, PI, TAU, 12, UI.TEXT2, 2.5, true)
			draw_rect(Rect2(c + Vector2(-10, -9), Vector2(20, 15)), UI.TEXT2)
			draw_string(fc, Vector2(0, c.y + 26), "LEVEL %d" % int(r.lv), HORIZONTAL_ALIGNMENT_CENTER, size.x, 13, UI.TEXT2)
		var o := pts.duplicate(); o.append(pts[0])
		if sel: draw_polyline(o, UI.TEXT, 2.5, true)
		elif equipped: draw_polyline(o, UI.ALLY, 2.0, true)
		else: draw_polyline(o, Color(1, 1, 1, 0.14), 1.0, true)
		if equipped:
			var er := Rect2(0, size.y - 22, size.x, 22)
			draw_rect(er, Color(UI.ALLY, 0.9))
			draw_string(fc, Vector2(0, size.y - 6), "EQUIPPED", HORIZONTAL_ALIGNMENT_CENTER, size.x, 13, UI.INK)

## linha por baixo do trilho: um losango por prémio, cheio até ao nível atual, e o nível
class TrackLine extends Control:
	var n := 9
	var lv := 1
	var col := Color.WHITE
	var tw := 100.0
	var gap := 10.0
	var levels: Array = []
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_IGNORE
	func _draw() -> void:
		var y := 8.0
		draw_rect(Rect2(0, y - 1, size.x, 2), Color(1, 1, 1, 0.1))
		var reach := 0.0
		for i in n:
			var cx := i * (tw + gap) + tw / 2.0
			if int(levels[i]) <= lv: reach = cx
		if reach > 0.0: draw_rect(Rect2(0, y - 1, reach, 2), col)
		for i in n:
			var cx := i * (tw + gap) + tw / 2.0
			var got := int(levels[i]) <= lv
			var d := PackedVector2Array([Vector2(cx, y - 6), Vector2(cx + 6, y), Vector2(cx, y + 6), Vector2(cx - 6, y)])
			draw_colored_polygon(d, col if got else Color(0.1, 0.12, 0.16))
			if not got:
				var o := d.duplicate(); o.append(d[0])
				draw_polyline(o, UI.TEXT3, 1.5, true)
			draw_string(UI.font("condsp"), Vector2(cx - 30, y + 22), "LV %d" % int(levels[i]), HORIZONTAL_ALIGNMENT_CENTER, 60, 13, UI.TEXT2 if got else UI.TEXT3)
