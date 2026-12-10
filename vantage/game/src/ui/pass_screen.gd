class_name PassScreen
extends Control
## PASSE (separador da barra de cima, como o BATTLEPASS do Valorant; só o trilho grátis): nome da temporada e tempo que
## falta, escalão atual com a barra de XP até ao seguinte, trilho horizontal com os 30 prémios (arrastar para os ver;
## o atual em destaque), em baixo o prémio escolhido (pré-visualização e EQUIP) e as missões semanais.
## O servidor dá os prémios ao chegar ao escalão; aqui só se mostra e equipa (validado no servidor).

var sel := -1                # índice do prémio escolhido
var picked := false          # o jogador escolheu um (senão segue o próximo escalão por ganhar)
var _sc: ScrollContainer
var _sx := -1                # posição do trilho (mantém-se ao refazer)
var t := 0.0

func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	Net.message.connect(_on_msg)
	if Net.state == "online": Net.send_json({"t": "pass"})
	_build()

func _exit_tree() -> void:
	if Net.message.is_connected(_on_msg): Net.message.disconnect(_on_msg)

func _on_msg(m: Dictionary) -> void:
	var k := str(m.get("t", ""))
	if k in ["identity", "cosequip", "equip"]:
		if m.has("ok") and not m.get("ok", false): Menu.toast(self, str(m.get("why", "Can't equip that")))
		elif m.get("ok", false): Sfx.play("confirm", -6.0); Menu.toast(self, "Equipped")
		_build()
	elif k in ["pass", "welcome", "profile"]: _build()

func _process(d: float) -> void: t += d

func _build() -> void:
	if _sc and is_instance_valid(_sc): _sx = _sc.scroll_horizontal
	for c in get_children(): c.queue_free()
	var vs := get_viewport_rect().size
	var short := vs.y < 640.0
	var me := Season.mine()
	var tier := int(me.get("tier", 1))
	var x0 := 40.0
	var w := vs.x - 80.0
	# ---- cabeçalho
	var head := Header.new()
	head.position = Vector2(x0, 80); head.size = Vector2(w, 70)
	add_child(head)
	# ---- trilho
	var ty := 162.0 if not short else 156.0
	var th := clampf(vs.y * 0.34, 170.0, 250.0)
	var tw := th * 0.62
	var gap := 10.0
	var list := Season.tiers()
	if not picked: sel = clampi(tier, 0, list.size() - 1)   # o próximo por ganhar (índice = escalão seguinte - 1)
	_sc = ScrollContainer.new()
	_sc.position = Vector2(x0, ty); _sc.size = Vector2(w, th + 34)
	_sc.vertical_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	_sc.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_SHOW_NEVER
	add_child(_sc)
	var row := Control.new()
	row.custom_minimum_size = Vector2(list.size() * (tw + gap) - gap, th + 34)
	row.mouse_filter = Control.MOUSE_FILTER_PASS
	_sc.add_child(row)
	for i in list.size():
		var r: Dictionary = list[i]
		var tile := Tile.new()
		tile.r = r; tile.got = int(r.tier) <= tier; tile.next = int(r.tier) == tier + 1; tile.sel = i == sel
		tile.position = Vector2(i * (tw + gap), 0); tile.size = Vector2(tw, th)
		tile.pressed.connect(func():
			sel = i; picked = true
			Sfx.play("select", -9.0)
			_build())
		row.add_child(tile)
	var line := TrackLine.new()
	line.n = list.size(); line.tier = tier; line.tw = tw; line.gap = gap
	line.position = Vector2(0, th + 6); line.size = Vector2(row.custom_minimum_size.x, 26)
	row.add_child(line)
	# começa com o escalão atual à vista
	var want := _sx if _sx >= 0 else int(maxf(0.0, (tier - 2) * (tw + gap)))
	_sc.set_deferred("scroll_horizontal", want)
	# ---- em baixo: prémio escolhido (esquerda) e missões semanais (direita)
	var by := ty + th + 50.0
	var bh := vs.y - by - 20.0
	var dw := minf(w * 0.5, 620.0)
	_detail(list[sel], Rect2(x0, by, dw, bh), tier)
	var wk := Weekly.new()
	wk.position = Vector2(x0 + dw + 40.0, by); wk.size = Vector2(w - dw - 40.0, bh)
	add_child(wk)

func _detail(r: Dictionary, rect: Rect2, tier: int) -> void:
	var got := int(r.tier) <= tier
	var pv := Preview.new()
	pv.r = r; pv.got = got
	var ps := minf(rect.size.y, 190.0)
	pv.position = rect.position; pv.size = Vector2(ps * (0.62 if r.kind == "card" else 1.0), ps)
	add_child(pv)
	var x := rect.position.x + pv.size.x + 20.0
	var cw := rect.end.x - x
	var cap := UI.caps("%s  ·  TIER %d" % [Season.kind_name(str(r.kind)), int(r.tier)], 14, UI.GOLD if got else UI.TEXT3)
	cap.position = Vector2(x, rect.position.y); add_child(cap)
	var nm := Season.reward_name(r)
	var fd := UI.font("display")
	var nl := UI.label(("“%s”" % nm) if r.kind == "title" else nm.to_upper(), "display", UI.fit_size(fd, nm.to_upper(), cw, 34, 18), UI.TEXT)
	nl.position = Vector2(x, rect.position.y + 16); nl.size = Vector2(cw, 44)
	add_child(nl)
	var desc := ""
	if r.kind == "spray": desc = str(Cosmetics.spray(str(r.id)).get("desc", ""))
	elif r.kind == "buddy": desc = str(Cosmetics.buddy(str(r.id)).get("desc", ""))
	elif r.kind in ["rad", "prism"]: desc = "Added to your balance when you reach the tier."
	elif r.kind == "skin": desc = "Goes to your Collection. Already own it? You get its price in Prism."
	else: desc = "Season 1 exclusive. Shown on your party card, the loading screen and the scoreboard."
	var dl := UI.label(desc, "medium", 14, UI.TEXT2)
	dl.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	dl.position = Vector2(x, rect.position.y + 62); dl.size = Vector2(cw, 40)
	add_child(dl)
	var b: Button
	var bw := minf(240.0, cw)
	if not got:
		b = W.btn("REACH TIER %d" % int(r.tier), Vector2(bw, 50)); b.disabled = true
	elif r.kind in ["rad", "prism"]:
		b = W.btn("COLLECTED", Vector2(bw, 50)); b.disabled = true
	elif _equipped(r):
		b = W.btn("EQUIPPED", Vector2(bw, 50)); b.disabled = true
	else:
		b = W.btn("EQUIP", Vector2(bw, 50), true, func(): _equip(r))
	b.position = Vector2(x, minf(rect.end.y - 54.0, rect.position.y + 112.0))
	add_child(b)

func _equipped(r: Dictionary) -> bool:
	var id := str(r.get("id", ""))
	match str(r.kind):
		"card": return str(Net.profile.get("card", "")) == id
		"title": return str(Net.profile.get("title", "")) == id
		"spray": return Cosmetics.wheel().has(id)
		"buddy": return not Cosmetics.weapons_with(id).is_empty()
		"skin": return str((Net.profile.get("equipped", {}) as Dictionary).get(id.split(":")[1], "")) == id
	return false

func _equip(r: Dictionary) -> void:
	var id := str(r.get("id", ""))
	match str(r.kind):
		"card": Net.send_json({"t": "identity", "card": id})
		"title": Net.send_json({"t": "identity", "title": id})
		"spray":
			var w := Cosmetics.wheel()
			var slot := w.find("")
			Net.send_json({"t": "cosequip", "kind": "spray", "slot": slot if slot >= 0 else 0, "id": id})
		"buddy":
			var pk := Accessories.WeaponPick.new(); pk.buddy = id
			pk.tree_exited.connect(func(): if is_inside_tree() and not is_queued_for_deletion(): _build())
			add_child(pk)
		"skin": Net.send_json({"t": "equip", "weapon": id.split(":")[1], "skin": id})

## nome da temporada, tempo que falta, escalão e barra de XP até ao seguinte
class Header extends Control:
	var _acc := 0.0
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_IGNORE
	func _process(d: float) -> void:
		_acc += d
		if _acc > 1.0: _acc = 0.0; queue_redraw()
	func _draw() -> void:
		var fd := UI.font("display"); var fc := UI.font("cond")
		var me := Season.mine()
		var sd := Season.data()
		draw_string(fd, Vector2(0, 40), str(sd.name).to_upper(), HORIZONTAL_ALIGNMENT_LEFT, size.x * 0.55, UI.fit_size(fd, str(sd.name).to_upper(), size.x * 0.55, 40, 22), UI.TEXT)
		var sub := "FREE TRACK  ·  "
		if me.is_empty(): sub += "CONNECT TO SEE YOUR PROGRESS"
		elif not me.get("active", false): sub += ("STARTS IN " + Menu.short_time(float(me.get("startsIn", 0)))) if int(me.get("startsIn", 0)) > 0 else "SEASON ENDED"
		else: sub += "ENDS IN " + Menu.short_time(float(me.get("endsIn", 0)))
		draw_string(fc, Vector2(2, 64), sub, HORIZONTAL_ALIGNMENT_LEFT, -1, 14, UI.TEXT3)
		# escalão e barra
		var tier := int(me.get("tier", 1)); var mx := Season.max_tier()
		var bx := size.x * 0.58; var bw := size.x - bx
		var bc := Vector2(bx + 24, 34)
		Mastery.draw_badge(self, bc, 26, tier, UI.ALLY)
		var x := bx + 64.0; var w := bw - 64.0
		var need := int(me.get("need", Season.cost(tier + 1)))
		var inn := int(me.get("inTier", 0))
		var top := tier >= mx
		draw_string(fc, Vector2(x, 20), ("TIER %d  ·  ALL REWARDS EARNED" % tier) if top else "TIER %d  →  %d" % [tier, tier + 1], HORIZONTAL_ALIGNMENT_LEFT, -1, 16, UI.GOLD if top else UI.TEXT)
		draw_rect(Rect2(x, 30, w, 8), Color(1, 1, 1, 0.1))
		draw_rect(Rect2(x, 30, w * (1.0 if top else clampf(float(inn) / maxf(1.0, need), 0.0, 1.0)), 8), UI.GOLD if top else UI.ALLY)
		if not top: draw_string(fc, Vector2(x, 60), "%s / %s XP" % [UI.money(inn), UI.money(need)], HORIZONTAL_ALIGNMENT_LEFT, -1, 14, UI.TEXT2)
		draw_string(UI.font("condsp"), Vector2(x, 60), "MATCHES, DAILIES AND WEEKLIES  ·  NOT IN PRACTICE", HORIZONTAL_ALIGNMENT_RIGHT, w, 13, UI.TEXT3)

## um escalão do trilho: o prémio, o número; ganhos a cores, trancados esbatidos com cadeado; o seguinte com contorno
class Tile extends Control:
	signal pressed
	var r := {}
	var got := false
	var next := false
	var sel := false
	var _down := Vector2.ZERO
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_PASS
	func _gui_input(e: InputEvent) -> void:
		if UI.tap_down(e): _down = (e as InputEventMouseButton).position if e is InputEventMouseButton else (e as InputEventScreenTouch).position if e is InputEventScreenTouch else Vector2.ZERO
		elif UI.tap_up(e):
			var p: Vector2 = (e as InputEventMouseButton).position if e is InputEventMouseButton else (e as InputEventScreenTouch).position if e is InputEventScreenTouch else Vector2.ZERO
			if p.distance_to(_down) < 14.0: pressed.emit()   # arrastar o trilho não escolhe
	func _draw() -> void:
		var rr := Rect2(Vector2.ZERO, size)
		var pts := UI.chamfer_points(rr, 10, [true, false, true, false])
		draw_colored_polygon(pts, Color(0.06, 0.075, 0.1, 0.96) if got else Color(0.04, 0.05, 0.07, 0.9))
		if got: draw_colored_polygon(pts, Color(UI.ALLY, 0.06))
		var art := Rect2(6, 26, size.x - 12, size.y - 58)
		Season.draw_reward(self, r, art, got)
		var fc := UI.font("cond")
		draw_string(UI.font("condsp"), Vector2(0, 18), Season.kind_name(str(r.kind)), HORIZONTAL_ALIGNMENT_CENTER, size.x, 13, UI.GOLD if got else UI.TEXT3)
		draw_rect(Rect2(0, size.y - 28, size.x, 28), Color(UI.ALLY, 0.85) if got else Color(1, 1, 1, 0.05))
		draw_string(UI.font("display"), Vector2(0, size.y - 7), "%d" % int(r.tier), HORIZONTAL_ALIGNMENT_CENTER, size.x, 22, UI.INK if got else UI.TEXT2)
		if not got:
			var c := Vector2(size.x - 16, size.y - 14)
			draw_arc(c + Vector2(0, -5), 4, PI, TAU, 10, UI.TEXT3, 1.8, true)
			draw_rect(Rect2(c + Vector2(-6, -5), Vector2(12, 9)), UI.TEXT3)
		var o := pts.duplicate(); o.append(pts[0])
		if sel: draw_polyline(o, UI.TEXT, 2.5, true)
		elif next: draw_polyline(o, UI.ALLY, 2.0, true)
		else: draw_polyline(o, Color(1, 1, 1, 0.1), 1.0, true)

## linha por baixo do trilho: cheia até ao escalão atual
class TrackLine extends Control:
	var n := 30
	var tier := 1
	var tw := 100.0
	var gap := 10.0
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_IGNORE
	func _draw() -> void:
		draw_rect(Rect2(0, 6, size.x, 3), Color(1, 1, 1, 0.08))
		draw_rect(Rect2(0, 6, (tier - 1) * (tw + gap) + tw / 2.0, 3), UI.ALLY)
		var c := Vector2((tier - 1) * (tw + gap) + tw / 2.0, 7.5)
		draw_colored_polygon(PackedVector2Array([c + Vector2(0, -7), c + Vector2(7, 0), c + Vector2(0, 7), c + Vector2(-7, 0)]), UI.ALLY)
		draw_string(UI.font("condsp"), Vector2(c.x + 12, 22), "YOU ARE HERE", HORIZONTAL_ALIGNMENT_LEFT, -1, 13, UI.ALLY)

## pré-visualização grande do prémio escolhido
class Preview extends Control:
	var r := {}
	var got := false
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_IGNORE
	func _draw() -> void:
		var pts := UI.chamfer_points(Rect2(Vector2.ZERO, size), 12, [true, false, true, false])
		draw_colored_polygon(pts, Color(0.06, 0.075, 0.1, 0.96))
		Season.draw_reward(self, r, Rect2(Vector2(4, 4), size - Vector2(8, 8)), true)
		var o := pts.duplicate(); o.append(pts[0])
		draw_polyline(o, Color(UI.GOLD, 0.6) if got else Color(1, 1, 1, 0.12), 1.5, true)

## missões semanais: 3 linhas com texto, XP e barra; quando mudam
class Weekly extends Control:
	var _acc := 0.0
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_IGNORE
	func _process(d: float) -> void:
		_acc += d
		if _acc > 1.0: _acc = 0.0; queue_redraw()
	func _draw() -> void:
		var wl = Net.profile.get("weekly")
		Menu.draw_missions(self, wl.get("list", []) if wl is Dictionary else [], "WEEKLY MISSIONS", "NEW IN " + Menu.short_time(float(wl.get("endsIn", 0)) - Menu.profile_age()) if wl is Dictionary else "", 70.0)
