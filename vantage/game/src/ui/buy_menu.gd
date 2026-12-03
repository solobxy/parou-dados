class_name BuyMenu
extends Control
## Loja da fase de compras (como no Valorant): colunas por categoria, preço, o que já tem, o que não dá
## para pagar, escudos e habilidades; tocar outra vez no que comprou nesta ronda devolve o dinheiro.

var view: MatchView
var grid: Control
var credits_l: Label
var mates_box: VBoxContainer
const COLS := [
	["SIDEARMS", ["pulse", "snub", "buzz", "needle", "jackal", "verdict"]],
	["SMGS", ["wasp", "hornet"]],
	["SHOTGUNS", ["bruiser", "gavel"]],
	["RIFLES", ["mastiff", "sentry", "phase", "vanguard", "halberd"]],
	["SNIPERS", ["kestrel", "outrider", "longbow"]],
	["HEAVIES", ["anvil", "titan"]],
]

func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_STOP

func open() -> void:
	if view == null or not view.alive: return
	visible = true
	refresh()
	modulate.a = 0.0
	create_tween().tween_property(self, "modulate:a", 1.0, 0.16)
	Sfx.play("open", -8.0)

func close() -> void:
	if not visible: return
	visible = false
	Sfx.play("close", -10.0)

func refresh() -> void:
	for c in get_children(): c.queue_free()
	var vs := get_viewport_rect().size
	var bg := ColorRect.new()
	bg.color = Color(0.03, 0.04, 0.06, 0.82)
	bg.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	bg.mouse_filter = Control.MOUSE_FILTER_STOP
	add_child(bg)
	var title := UI.label("BUY", "display", 40, UI.TEXT)
	title.position = Vector2(40, 18)
	add_child(title)
	var cr := int(view.econ.get("credits", 0))
	credits_l = UI.label("¤ " + UI.money(cr), "display", 30, UI.GOLD)
	credits_l.position = Vector2(130, 24)
	add_child(credits_l)
	var hint := UI.caps("Tap an item bought this round again to sell it", 12, UI.TEXT3)
	hint.position = Vector2(42, 70)
	add_child(hint)
	var close_b := _btn("CLOSE", Vector2(vs.x - 160, 22), Vector2(120, 44), func(): close())
	add_child(close_b)
	# grelha de armas
	var x0 := 40.0
	var colw := (vs.x - 80.0 - 250.0) / COLS.size()
	var bought: Array = view.econ.get("bought", [])
	for ci in COLS.size():
		var col: Array = COLS[ci]
		var cap := UI.caps(col[0], 13, UI.TEXT2)
		cap.position = Vector2(x0 + ci * colw, 100)
		add_child(cap)
		var keys: Array = col[1]
		for ri in keys.size():
			var w: Dictionary = Data.weapon_by_key[keys[ri]]
			var card := ItemCard.new()
			card.position = Vector2(x0 + ci * colw, 124 + ri * 92)
			card.size = Vector2(colw - 10, 84)
			card.w = w
			card.owned = view.st.inv[int(w.slot)] == int(w.id)
			card.afford = cr >= int(w.cost) or card.owned or bought.has(w.key)
			card.bought = bought.has(w.key)
			card.pressed.connect(func(): Net.send_json({"t": "buy", "item": w.key}))
			add_child(card)
	# escudos e habilidades
	var rx := vs.x - 240.0
	var cap2 := UI.caps("SHIELDS", 13, UI.TEXT2)
	cap2.position = Vector2(rx, 100)
	add_child(cap2)
	var armor := int(view.econ.get("armor", 0))
	for i in 2:
		var item: String = ["light", "heavy"][i]
		var cost: int = [400, 1000][i]
		var val: int = [25, 50][i]
		var b := _btn("%s SHIELD  ¤%d" % ["LIGHT" if i == 0 else "HEAVY", cost], Vector2(rx, 124 + i * 56), Vector2(210, 48), func(): Net.send_json({"t": "buy", "item": item}))
		b.modulate.a = 1.0 if (cr >= cost or armor >= val or bought.has(item)) else 0.45
		if armor >= val: b.add_theme_color_override("font_color", UI.ALLY)
		add_child(b)
	var ag: Dictionary = view.my_agent()
	if not ag.is_empty():
		var cap3 := UI.caps("ABILITIES", 13, UI.TEXT2)
		cap3.position = Vector2(rx, 250)
		add_child(cap3)
		var y0 := 274.0
		for slot in ["c", "q"]:
			var ab: Dictionary = ag.abilities[slot]
			var card := AbilCard.new()
			card.ab = ab; card.slot = slot; card.col = Color(str(ag.color))
			card.n = view.charges(slot)
			card.afford = cr >= int(ab.cost)
			card.can_sell = bought.has(slot + ":" + str(card.n))
			card.position = Vector2(rx, y0); card.size = Vector2(210, 52)
			card.pressed.connect(func(): Net.send_json({"t": "buy", "item": slot}))
			card.sold.connect(func(): Net.send_json({"t": "buy", "item": slot + "-"}))
			add_child(card)
			y0 += 58
	# colegas
	var cap4 := UI.caps("TEAM", 13, UI.TEXT2)
	cap4.position = Vector2(rx, 400)
	add_child(cap4)
	var y := 424.0
	for m in view.econ.get("mates", []):
		var pid := int(m.pid)
		var r: Dictionary = view.roster.get(pid, {})
		var nm := UI.label(str(r.get("name", "?")), "body", 15, UI.TEXT if pid != view.me else UI.ALLY)
		nm.position = Vector2(rx, y); nm.size = Vector2(140, 22)
		add_child(nm)
		var c := UI.label("¤ " + UI.money(int(m.credits)), "cond", 15, UI.GOLD, HORIZONTAL_ALIGNMENT_RIGHT)
		c.position = Vector2(rx + 120, y); c.size = Vector2(90, 22)
		add_child(c)
		y += 26

func _btn(text: String, pos: Vector2, sz: Vector2, cb: Callable) -> Button:
	var b := Button.new()
	b.text = text
	b.position = pos; b.size = sz
	b.add_theme_font_override("font", UI.font("cond"))
	b.add_theme_font_size_override("font_size", 16)
	b.add_theme_stylebox_override("normal", UI.box(Color(1, 1, 1, 0.06), Color(1, 1, 1, 0.18), 1))
	b.add_theme_stylebox_override("hover", UI.box(Color(1, 1, 1, 0.1), Color(1, 1, 1, 0.3), 1))
	b.add_theme_stylebox_override("pressed", UI.box(Color(1, 1, 1, 0.16), UI.ALLY, 1))
	b.add_theme_stylebox_override("focus", StyleBoxEmpty.new())
	b.pressed.connect(cb)
	return b

class ItemCard extends Control:
	signal pressed
	var w: Dictionary
	var owned := false
	var afford := true
	var bought := false
	var _down := false
	func _ready() -> void:
		mouse_filter = Control.MOUSE_FILTER_STOP
	func _gui_input(e: InputEvent) -> void:
		if (e is InputEventMouseButton and e.button_index == MOUSE_BUTTON_LEFT) or e is InputEventScreenTouch:
			if e.pressed: _down = true; queue_redraw()
			elif _down:
				_down = false; queue_redraw()
				pressed.emit()
	func _draw() -> void:
		var r := Rect2(Vector2.ZERO, size)
		var bg := Color(1, 1, 1, 0.05)
		if owned: bg = Color(UI.ALLY, 0.16)
		if _down: bg = Color(1, 1, 1, 0.14)
		draw_colored_polygon(UI.chamfer_points(r, 10, [true, false, true, false]), bg)
		if owned: draw_rect(Rect2(0, size.y - 2, size.x, 2), UI.ALLY)
		var a := 1.0 if afford else 0.35
		var t := Icons.get_icon(w.key)
		draw_texture_rect(t, Rect2(Vector2(10, 18), Vector2(size.x - 20, size.y - 38)), false, Color(1, 1, 1, 0.85 * a))
		draw_string(UI.font("cond"), Vector2(10, 18), str(w.name).to_upper(), HORIZONTAL_ALIGNMENT_LEFT, -1, 15, Color(UI.TEXT, a))
		var price := "FREE" if int(w.cost) == 0 else UI.money(int(w.cost))
		draw_string(UI.font("cond"), Vector2(10, size.y - 6), price, HORIZONTAL_ALIGNMENT_LEFT, size.x - 20, 15, Color(UI.GOLD if afford else UI.TEXT3, a))
		if bought: draw_string(UI.font("cond"), Vector2(10, size.y - 6), "SELL", HORIZONTAL_ALIGNMENT_RIGHT, size.x - 20, 13, UI.ENEMY)

## carga de habilidade à venda: ícone, nome, cargas (pontos), preço; o "−" devolve a última comprada
class AbilCard extends Control:
	signal pressed
	signal sold
	var ab: Dictionary
	var slot := "c"
	var col := Color.WHITE
	var n := 0
	var afford := true
	var can_sell := false
	var _down := false
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_STOP
	func _gui_input(e: InputEvent) -> void:
		if (e is InputEventMouseButton and e.button_index == MOUSE_BUTTON_LEFT) or e is InputEventScreenTouch:
			if e.pressed: _down = true; queue_redraw()
			elif _down:
				_down = false; queue_redraw()
				if can_sell and e.position.x > size.x - 34: sold.emit()
				else: pressed.emit()
	func _draw() -> void:
		var full := n >= int(ab.charges)
		var a := 1.0 if (afford or full) else 0.4
		draw_colored_polygon(UI.chamfer_points(Rect2(Vector2.ZERO, size), 8, [true, false, true, false]), Color(1, 1, 1, 0.14 if _down else 0.06))
		var t := UI.icon("ab_" + str(ab.key))
		if t: draw_texture_rect(t, Rect2(8, 9, 34, 34), false, Color(col, a))
		draw_string(UI.font("cond"), Vector2(50, 22), str(ab.name).to_upper(), HORIZONTAL_ALIGNMENT_LEFT, size.x - 90, 14, Color(UI.TEXT, a))
		for i in int(ab.charges):
			draw_circle(Vector2(54 + i * 10, 38), 3.2, Color(col, a) if i < n else Color(1, 1, 1, 0.22))
		var price := "MAX" if full else "¤" + UI.money(int(ab.cost))
		draw_string(UI.font("cond"), Vector2(0, 42), price, HORIZONTAL_ALIGNMENT_RIGHT, size.x - (40 if can_sell else 10), 15, Color(UI.GOLD if not full else UI.TEXT3, a))
		if can_sell:
			draw_rect(Rect2(size.x - 32, 10, 24, 32), Color(UI.ENEMY, 0.25))
			draw_string(UI.font("cond"), Vector2(size.x - 32, 32), "−", HORIZONTAL_ALIGNMENT_CENTER, 24, 20, UI.TEXT)
