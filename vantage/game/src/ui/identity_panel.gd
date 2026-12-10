class_name IdentityPanel
extends Control
## Cartão de jogador e título (abre ao tocar no cartão do líder no PLAY): à esquerda a pré-visualização como os outros
## te veem (cartão alto, nome, título, nível); à direita CARDS / TITLES com tudo o que existe (os trancados dizem o
## agente e o nível de mestria que pedem). EQUIP manda os dois ao servidor, que os valida.

signal closed
var tab := "card"
var pick_card := ""
var pick_title := ""
var grid_box: Control
var preview: Preview
var equip_b: Button
var _sc: ScrollContainer
var _sv := 0              # posição da lista (refazer o painel não a perde)

func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_STOP
	pick_card = str(Net.profile.get("card", "turf"))
	pick_title = str(Net.profile.get("title", ""))
	Net.message.connect(_on_msg)
	_build()
	modulate.a = 0.0
	create_tween().tween_property(self, "modulate:a", 1.0, 0.18)

func _exit_tree() -> void:
	if Net.message.is_connected(_on_msg): Net.message.disconnect(_on_msg)

func _on_msg(m: Dictionary) -> void:
	if m.get("t", "") != "identity": return
	if m.get("ok", false):
		pick_card = str(Net.profile.get("card", pick_card))
		pick_title = str(Net.profile.get("title", pick_title))
		Sfx.play("confirm", -6.0)
		Menu.toast(self, "Equipped")
	else: Menu.toast(self, str(m.get("why", "Can't equip that")))
	_build()

func close() -> void:
	closed.emit()
	var tw := create_tween()
	tw.tween_property(self, "modulate:a", 0.0, 0.15)
	tw.tween_callback(queue_free)

func _build() -> void:
	if _sc and is_instance_valid(_sc): _sv = _sc.scroll_vertical
	for c in get_children(): c.queue_free()
	var vs := get_viewport_rect().size
	var dim := ColorRect.new()
	dim.color = Color(0.03, 0.035, 0.05, 1.0)
	dim.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(dim)
	var top := 24.0
	var hd := UI.label("CARD & TITLE", "display", 40, UI.TEXT)
	hd.position = Vector2(40, top - 4)
	add_child(hd)
	var x := W.btn("CLOSE", Vector2(130, 46), false, close)
	x.position = Vector2(vs.x - 170, top)
	add_child(x)
	# ---- pré-visualização
	var ph := vs.y - 120.0
	var pw := minf(ph * 0.5, vs.x * 0.26)
	preview = Preview.new()
	preview.card = pick_card; preview.title = pick_title
	preview.position = Vector2(40, 84); preview.size = Vector2(pw, ph - 70)
	add_child(preview)
	var changed := pick_card != str(Net.profile.get("card", "turf")) or pick_title != str(Net.profile.get("title", ""))
	equip_b = W.btn("EQUIP" if changed else "EQUIPPED", Vector2(pw, 54), changed, func():
		Net.send_json({"t": "identity", "card": pick_card, "title": pick_title}))
	equip_b.disabled = not changed
	equip_b.position = Vector2(40, vs.y - 92)
	add_child(equip_b)
	# ---- separadores
	var gx := 40.0 + pw + 36.0
	var gw := vs.x - gx - 40.0
	var tabs := [["card", "PLAYER CARDS"], ["title", "TITLES"]]
	for i in tabs.size():
		var k: String = tabs[i][0]
		var tb := Menu.TabBtn.new()
		tb.text_ = tabs[i][1]; tb.active = tab == k
		tb.position = Vector2(gx + i * 170.0, 54); tb.size = Vector2(160, 44)
		tb.pressed.connect(func():
			if tab == k: return
			tab = k
			_sv = 0
			_sc = null
			Sfx.play("select", -9.0)
			_build())
		add_child(tb)
	var owned := 0
	var items := Mastery.all_items(tab)
	for id in items: if Mastery.owned(tab, id): owned += 1
	var cnt := UI.caps("%d / %d UNLOCKED" % [owned, items.size()], 14, UI.TEXT3)
	cnt.position = Vector2(gx, 74); cnt.size = Vector2(gw, 18); cnt.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	add_child(cnt)
	var sc := ScrollContainer.new()
	sc.position = Vector2(gx, 108); sc.size = Vector2(gw, vs.y - 108 - 24)
	sc.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	sc.vertical_scroll_mode = ScrollContainer.SCROLL_MODE_SHOW_NEVER
	add_child(sc)
	_sc = sc
	sc.set_deferred("scroll_vertical", _sv)
	var grid := GridContainer.new()
	var cols := 8 if tab == "card" else 4
	var gap := 10.0
	grid.columns = cols
	grid.add_theme_constant_override("h_separation", int(gap))
	grid.add_theme_constant_override("v_separation", int(gap))
	sc.add_child(grid)
	var iw := floorf((gw - gap * (cols - 1)) / cols)
	var ih := iw * 1.75 if tab == "card" else 64.0
	if tab == "title":
		# «sem título» primeiro
		items = [""] + items
	for id in items:
		var it := Item.new()
		it.kind = tab; it.id = id
		it.got = id == "" or Mastery.owned(tab, id)
		it.sel = id == (pick_card if tab == "card" else pick_title)
		it.custom_minimum_size = Vector2(iw, ih)
		it.pressed.connect(func():
			if not it.got and Season.is_item(tab, id):
				Menu.toast(self, "Reach tier %d of the season pass" % Season.item_tier(tab, id))
				Sfx.play("deny", -8.0)
				return
			if not it.got:
				var ag: Dictionary = Data.agent_by_key.get(Mastery.item_agent(id), {})
				var need := 0
				for r in Mastery.rewards(str(ag.get("key", ""))): if r.id == id: need = int(r.lv)
				Menu.toast(self, "Reach %s mastery level %d" % [str(ag.get("name", "agent")), need])
				Sfx.play("deny", -8.0)
				return
			if tab == "card": pick_card = id
			else: pick_title = id
			Sfx.play("select", -9.0)
			_build())
		grid.add_child(it)

## pré-visualização: o cartão alto com o nome, o título e o nível por baixo (como no cartão do grupo)
class Preview extends Control:
	var card := "turf"
	var title := ""
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_IGNORE
	func _draw() -> void:
		var r := Rect2(Vector2.ZERO, size)
		var ph := minf(110.0, size.y * 0.24)
		Mastery.draw_cover(self, Mastery.card_tex(card), Rect2(0, 0, size.x, size.y - ph), 0.5, 0.4)
		var pr := Rect2(0, size.y - ph, size.x, ph)
		draw_rect(pr, Color(0.03, 0.04, 0.06, 0.94))
		draw_rect(Rect2(0, pr.position.y, size.x, 2), UI.ALLY)
		var fd := UI.font("display")
		var fc := UI.font("cond")
		var nm := str(Net.profile.get("name", "Agent"))
		draw_string(fd, Vector2(14, pr.position.y + ph * 0.42), nm, HORIZONTAL_ALIGNMENT_LEFT, size.x - 28, UI.fit_size(fd, nm, size.x - 28, 30, 14), UI.TEXT)
		var tt := Mastery.title_text(title)
		draw_string(fc, Vector2(14, pr.position.y + ph * 0.64), tt.to_upper() if tt != "" else "NO TITLE", HORIZONTAL_ALIGNMENT_LEFT, size.x - 28, 15, UI.GOLD if tt != "" else UI.TEXT3)
		draw_string(fc, Vector2(14, pr.position.y + ph * 0.86), "LV %d   ·   %s" % [int(Net.profile.get("level", 1)), Mastery.item_name("card", card).to_upper()], HORIZONTAL_ALIGNMENT_LEFT, size.x - 28, 13, UI.TEXT3)
		draw_rect(r, Color(1, 1, 1, 0.16), false, 1.0)

## um cartão ou título da grelha
class Item extends Control:
	signal pressed
	var kind := "card"
	var id := ""
	var got := true
	var sel := false
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_STOP
	func _gui_input(e: InputEvent) -> void:
		if UI.tap_up(e): pressed.emit()
	func _draw() -> void:
		var r := Rect2(Vector2.ZERO, size)
		var fc := UI.font("cond")
		var ag: Dictionary = Data.agent_by_key.get(Mastery.item_agent(id), {})
		var col := Color(str(ag.get("color", "#2fe6c8")))
		if kind == "card":
			Mastery.draw_cover(self, Mastery.card_tex(id), r, 0.5, 0.35, Color(1, 1, 1, 1.0 if got else 0.28))
		else:
			draw_rect(r, Color(col.darkened(0.75), 0.9) if got else Color(1, 1, 1, 0.03))
			draw_rect(Rect2(0, 0, 3, size.y), col if got else Color(col, 0.3))
			var txt := Mastery.title_text(id).to_upper() if id != "" else "NO TITLE"
			draw_string(UI.font("display"), Vector2(14, size.y * 0.5 + 2), txt, HORIZONTAL_ALIGNMENT_LEFT, size.x - 24, UI.fit_size(UI.font("display"), txt, size.x - 24, 22, 12), Color(UI.TEXT, 1.0 if got else 0.35))
			var src := str(ag.get("name", "")) if not ag.is_empty() else ("DEFAULT" if id != "" else "")
			if src != "": draw_string(UI.font("condsp"), Vector2(14, size.y - 9), src.to_upper(), HORIZONTAL_ALIGNMENT_LEFT, size.x - 24, 13, Color(col, 0.9 if got else 0.4))
		if not got:
			var need := 0
			for q in Mastery.rewards(str(ag.get("key", ""))): if q.id == id: need = int(q.lv)
			var c := Vector2(size.x - 16, 18) if kind == "title" else Vector2(size.x / 2.0, size.y * 0.5)
			draw_arc(c + Vector2(0, -6), 5, PI, TAU, 10, UI.TEXT2, 2.0, true)
			draw_rect(Rect2(c + Vector2(-7, -6), Vector2(14, 11)), UI.TEXT2)
			if kind == "card": draw_string(UI.font("condsp"), Vector2(0, c.y + 24), "%s %d" % [str(ag.get("name", "")), need], HORIZONTAL_ALIGNMENT_CENTER, size.x, 13, UI.TEXT2)
		if sel: draw_rect(r, UI.TEXT, false, 2.5)
		else: draw_rect(r, Color(1, 1, 1, 0.12), false, 1.0)
