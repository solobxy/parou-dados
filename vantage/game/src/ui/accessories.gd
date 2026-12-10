class_name Accessories
extends RefCounted
## Ecrãs dos acessórios (sprays e gun buddies), como no Valorant:
##  - Coleção › SPRAYS: a roda de 4 lugares à esquerda e todos os sprays à direita (tocar num lugar e depois num spray)
##  - Coleção › BUDDIES: todas as buddies; tocar numa que se tem escolhe em que armas vai
##  - Coleção › arma: o botão BUDDY por cima do palco (a buddy aparece pendurada na arma)
##  - Loja › ACCESSORIES: sprays e buddies à venda com Prism
## O servidor valida tudo (ter o item, lugar, arma) e responde com o perfil novo (cosequip / cosbuy).

## botão-separador pequeno (WEAPONS / SPRAYS / BUDDIES, ACCESSORIES)
static func tab(text: String, on: bool, cb: Callable, col := UI.ALLY) -> Button:
	var b := Button.new()
	b.text = text
	b.focus_mode = Control.FOCUS_NONE
	b.add_theme_font_override("font", UI.font("cond"))
	b.add_theme_font_size_override("font_size", 16)
	b.add_theme_stylebox_override("normal", UI.box(Color(col, 0.2 if on else 0.05), Color(col, 0.9 if on else 0.3), 1))
	b.add_theme_stylebox_override("hover", UI.box(Color(col, 0.14), Color(col, 0.7), 1))
	b.add_theme_stylebox_override("pressed", UI.box(Color(col, 0.3), col, 1))
	for st in ["font_color", "font_hover_color", "font_pressed_color"]: b.add_theme_color_override(st, UI.TEXT if on else UI.TEXT2)
	b.custom_minimum_size = Vector2(120, 36)
	b.pressed.connect(func(): Sfx.play("tap", -10.0); cb.call())
	return b

## página cheia por cima da grelha da coleção (fundo opaco), com BACK e os separadores
class Page extends Control:
	signal closed
	var kind := "sprays"
	var body: Control
	var sel_slot := 0
	var info_l: Label
	var desc_l: Label
	func _ready() -> void:
		set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		Net.message.connect(_on_msg)
		_build()
	func _exit_tree() -> void:
		if Net.message.is_connected(_on_msg): Net.message.disconnect(_on_msg)
	func _on_msg(m: Dictionary) -> void:
		if str(m.get("t", "")) == "cosequip":
			Sfx.play("confirm" if m.get("ok", false) else "deny", -6.0)
			for c in get_children(): if c is WeaponPick and not c.is_queued_for_deletion(): return   # refaz-se quando a escolha fechar
			_build()
	func _build() -> void:
		for c in get_children(): c.queue_free()
		var vs := get_viewport_rect().size
		var bg := ColorRect.new(); bg.color = UI.INK
		bg.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		add_child(bg)
		var back := W.btn("‹  BACK", Vector2(130, 46), false, func(): closed.emit(); queue_free())
		back.position = Vector2(60, 84)
		add_child(back)
		var head := UI.label(kind.to_upper(), "display", 44, UI.TEXT)
		head.position = Vector2(210, 80)
		add_child(head)
		var tabs := HBoxContainer.new()
		tabs.add_theme_constant_override("separation", 6)
		tabs.position = Vector2(vs.x - 60 - 3 * 126, 92)
		add_child(tabs)
		tabs.add_child(Accessories.tab("WEAPONS", false, func(): closed.emit(); queue_free()))
		for k in ["sprays", "buddies"]:
			var kk: String = k
			tabs.add_child(Accessories.tab(k.to_upper(), k == kind, func(): kind = kk; _build()))
		if kind == "sprays": _sprays(vs)
		else: _buddies(vs)
	# ---------------- sprays: roda + todos
	func _sprays(vs: Vector2) -> void:
		var w := Cosmetics.wheel()
		var cap := UI.caps("Spray wheel  ·  tap a slot, then a spray", 14, UI.TEXT3)
		cap.position = Vector2(64, 150); add_child(cap)
		var cx := 60.0 + 210.0; var cy := 150.0 + (vs.y - 150.0) / 2.0
		var cell := clampf((vs.y - 230.0) / 4.4, 70.0, 110.0)
		for i in 4:
			var t := Tile.new()
			var d := SprayWheel.dir(i)
			t.tex = Cosmetics.spray_tex(str(w[i])) if str(w[i]) != "" else null
			t.title = str(Cosmetics.spray(str(w[i])).get("name", "Empty")) if str(w[i]) != "" else "EMPTY"
			t.sel = i == sel_slot; t.compact = true
			t.size = Vector2(cell, cell) * 1.1
			t.position = Vector2(cx, cy) + d * cell * 1.25 - t.size / 2.0
			var ii := i
			t.pressed.connect(func(): sel_slot = ii; Sfx.play("select", -10.0); _build())
			add_child(t)
		var hub := UI.label("SLOT %d" % (sel_slot + 1), "cond", 18, UI.ALLY, HORIZONTAL_ALIGNMENT_CENTER)
		hub.position = Vector2(cx - 60, cy - 12); hub.size = Vector2(120, 24); add_child(hub)
		var clr := W.btn("CLEAR SLOT", Vector2(170, 42), false, func(): Net.send_json({"t": "cosequip", "kind": "spray", "slot": sel_slot, "id": ""}))
		clr.position = Vector2(cx - 85, vs.y - 64); clr.disabled = str(w[sel_slot]) == ""
		add_child(clr)
		# todos os sprays
		var gx := 470.0
		var gw := vs.x - gx - 60.0
		var cols := 4 if gw > 640 else 3
		var tw := (gw - 12.0 * (cols - 1)) / cols
		var all := Cosmetics.sprays()
		var rows := int(ceil(all.size() / float(cols)))
		var th := minf(tw * 0.82, (vs.y - 150.0 - 70.0 - 12.0 * (rows - 1)) / rows)
		var cap2 := UI.caps("All sprays  ·  %d / %d owned" % [all.filter(func(s): return Cosmetics.owned("spray:" + str(s.id))).size(), all.size()], 14, UI.TEXT3)
		cap2.position = Vector2(gx + 4, 150); add_child(cap2)
		for i in all.size():
			var s: Dictionary = all[i]
			var id := str(s.id)
			var t := Tile.new()
			t.tex = Cosmetics.spray_tex(id); t.title = str(s.name)
			t.owned = Cosmetics.owned("spray:" + id)
			t.sub = ("SLOT %d" % (w.find(id) + 1)) if w.has(id) else ("" if t.owned else Cosmetics.price_text(s))
			t.on = w.has(id)
			t.position = Vector2(gx + (i % cols) * (tw + 12.0), 176 + (i / cols) * (th + 12.0)); t.size = Vector2(tw, th)
			t.pressed.connect(func():
				if not t.owned:
					Sfx.play("deny", -8.0); _toast(("Reach tier %d of the season pass" % Season.item_tier("spray", id)) if str(s.get("pass", "")) != "" else "Get %s in Store › Accessories" % str(s.name)); return
				Net.send_json({"t": "cosequip", "kind": "spray", "slot": sel_slot, "id": id}))
			add_child(t)
	# ---------------- buddies: todas; tocar numa que se tem escolhe as armas
	func _buddies(vs: Vector2) -> void:
		var all := Cosmetics.buddies()
		var cap := UI.caps("Gun buddies  ·  %d / %d owned  ·  tap one to choose its weapons" % [all.filter(func(b): return Cosmetics.owned("buddy:" + str(b.id))).size(), all.size()], 14, UI.TEXT3)
		cap.position = Vector2(64, 150); add_child(cap)
		var cols := 4
		var gw := vs.x - 120.0
		var tw := (gw - 14.0 * (cols - 1)) / cols
		var th := minf(tw * 0.62, (vs.y - 190.0 - 14.0) / 2.0)
		for i in all.size():
			var b: Dictionary = all[i]
			var id := str(b.id)
			var t := Tile.new()
			t.tex = Cosmetics.buddy_tex(id); t.title = str(b.name)
			t.owned = Cosmetics.owned("buddy:" + id)
			var on := Cosmetics.weapons_with(id)
			t.on = not on.is_empty()
			t.sub = (("ON " + ", ".join(on.map(func(k): return str(Data.weapon_by_key[k].name).to_upper()))) if not on.is_empty() else "NOT EQUIPPED") if t.owned else Cosmetics.price_text(b)
			t.position = Vector2(60 + (i % cols) * (tw + 14.0), 178 + (i / cols) * (th + 14.0)); t.size = Vector2(tw, th)
			t.pressed.connect(func():
				if not t.owned:
					Sfx.play("deny", -8.0); _toast(("Reach tier %d of the season pass" % Season.item_tier("buddy", id)) if str(b.get("pass", "")) != "" else "Get %s in Store › Accessories" % str(b.name)); return
				Sfx.play("select", -10.0)
				var pk := WeaponPick.new(); pk.buddy = id
				pk.tree_exited.connect(func(): if is_inside_tree() and not is_queued_for_deletion(): _build())
				add_child(pk))
			add_child(t)
	func _toast(text: String) -> void:
		var l := UI.label(text, "cond", 18, UI.TEXT, HORIZONTAL_ALIGNMENT_CENTER)
		var vs := get_viewport_rect().size
		l.position = Vector2(vs.x / 2.0 - 300, vs.y - 44); l.size = Vector2(600, 30)
		add_child(l)
		var tw := l.create_tween(); tw.tween_interval(1.8); tw.tween_property(l, "modulate:a", 0.0, 0.3); tw.tween_callback(l.queue_free)

## escolher em que armas vai uma buddy (cada toque põe ou tira; o servidor confirma)
class WeaponPick extends Control:
	var buddy := ""
	func _ready() -> void:
		set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		Net.message.connect(_on_msg)
		_build()
	func _exit_tree() -> void:
		if Net.message.is_connected(_on_msg): Net.message.disconnect(_on_msg)
	func _on_msg(m: Dictionary) -> void:
		if str(m.get("t", "")) == "cosequip": _build()
	func _build() -> void:
		for c in get_children(): c.queue_free()
		var vs := get_viewport_rect().size
		var dim := ColorRect.new(); dim.color = Color(0, 0, 0, 0.78)
		dim.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		dim.gui_input.connect(func(e): if UI.tap_up(e): queue_free())
		add_child(dim)
		var keys := []
		for w in Data.weapons: if w != null and Cosmetics.buddy_weapon(str(w.key)): keys.append(str(w.key))
		var cols := 5
		var cw := minf(200.0, (vs.x - 200.0) / cols); var ch := 64.0
		var rows := int(ceil(keys.size() / float(cols)))
		var x0 := (vs.x - cols * cw - (cols - 1) * 8.0) / 2.0
		var y0 := maxf(120.0, (vs.y - rows * (ch + 8.0)) / 2.0 + 20.0)
		var bt := TextureRect.new()
		bt.texture = Cosmetics.buddy_tex(buddy); bt.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		bt.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		bt.position = Vector2(x0 - 6, y0 - 104); bt.size = Vector2(80, 80)
		add_child(bt)
		var t := UI.label(str(Cosmetics.buddy(buddy).get("name", "")).to_upper(), "display", 34, UI.TEXT)
		t.position = Vector2(x0 + 80, y0 - 100); add_child(t)
		var s := UI.caps("Tap a weapon to hang it there or take it off  ·  one buddy per weapon", 14, UI.TEXT3)
		s.position = Vector2(x0 + 82, y0 - 50); add_child(s)
		var done := W.btn("DONE", Vector2(150, 44), true, func(): queue_free())
		done.position = Vector2(x0 + cols * cw + (cols - 1) * 8.0 - 150, y0 - 96); add_child(done)
		for i in keys.size():
			var k: String = keys[i]
			var c := Tile.new()
			c.wide = true
			c.tex = Icons.get_icon(k, "", true)
			var cur := Cosmetics.buddy_on(k)
			c.title = str(Data.weapon_by_key[k].name).to_upper()
			c.on = cur == buddy
			c.sub = "✓ ON" if cur == buddy else (str(Cosmetics.buddy(cur).get("name", "")) if cur != "" else "")
			c.position = Vector2(x0 + (i % cols) * (cw + 8.0), y0 + (i / cols) * (ch + 8.0)); c.size = Vector2(cw, ch)
			c.pressed.connect(func(): Net.send_json({"t": "cosequip", "kind": "buddy", "weapon": k, "id": "" if cur == buddy else buddy}))
			add_child(c)

## ladrilho: imagem, nome, linha de estado; apagado e com cadeado se não se tem; risca verde-água se está equipado
class Tile extends Control:
	signal pressed
	var tex: Texture2D
	var title := ""
	var sub := ""
	var owned := true
	var on := false
	var sel := false
	var compact := false     # só a imagem (lugares da roda)
	var wide := false        # imagem à direita (armas)
	var hover := 0.0
	func _ready() -> void:
		mouse_filter = Control.MOUSE_FILTER_STOP
		mouse_entered.connect(func(): create_tween().tween_property(self, "hover", 1.0, 0.1))
		mouse_exited.connect(func(): create_tween().tween_property(self, "hover", 0.0, 0.18))
	func _process(_d: float) -> void: queue_redraw()
	func _gui_input(e: InputEvent) -> void:
		if UI.tap_up(e): pressed.emit()
	func _draw() -> void:
		var r := Rect2(Vector2.ZERO, size)
		var pts := UI.chamfer_points(r, 10.0)
		draw_colored_polygon(pts, Color(UI.ALLY, 0.14) if sel else Color(1, 1, 1, 0.045 + 0.04 * hover))
		var line := pts.duplicate(); line.append(pts[0])
		draw_polyline(line, UI.ALLY if sel else Color(1, 1, 1, 0.12 + 0.18 * hover), 2.0 if sel else 1.0, true)
		var f := UI.font("cond")
		var a := 1.0 if owned else 0.38
		if wide:
			if tex: draw_texture_rect(tex, Rect2(size.x * 0.42, 8, size.x * 0.55, size.y - 16), false, Color(1, 1, 1, 0.75))
			draw_string(f, Vector2(12, 26), title, HORIZONTAL_ALIGNMENT_LEFT, size.x * 0.5, 16, UI.TEXT)
			draw_string(f, Vector2(12, 48), sub, HORIZONTAL_ALIGNMENT_LEFT, size.x * 0.5, 13, UI.ALLY if on else UI.TEXT3)
			if on: draw_rect(Rect2(0, size.y - 3, size.x, 3), UI.ALLY)
			return
		var pad := 10.0
		var ih := size.y - (pad * 2.0 if compact else 58.0)
		var side := minf(ih, size.x - pad * 2.0)
		if tex: draw_texture_rect(tex, Rect2((size.x - side) / 2.0, pad, side, side), false, Color(1, 1, 1, a))
		elif compact: draw_string(f, Vector2(0, size.y / 2.0 + 5), "EMPTY", HORIZONTAL_ALIGNMENT_CENTER, size.x, 14, UI.TEXT3)
		if not compact:
			draw_string(f, Vector2(12, size.y - 30), title.to_upper(), HORIZONTAL_ALIGNMENT_LEFT, size.x - 24, 16, Color(UI.TEXT, maxf(a, 0.7)))
			draw_string(f, Vector2(12, size.y - 11), sub, HORIZONTAL_ALIGNMENT_LEFT, size.x - 24, 13, UI.ALLY if on else (UI.TEXT2 if owned else UI.GOLD))
		if not owned:
			var c := Vector2(size.x - 22, 22)
			draw_rect(Rect2(c + Vector2(-7, -1), Vector2(14, 11)), Color(UI.TEXT, 0.85))
			draw_arc(c + Vector2(0, -1), 4.5, PI, TAU, 10, Color(UI.TEXT, 0.85), 2.0, true)
		if on and not compact: draw_rect(Rect2(10, size.y - 3, size.x - 20, 3), UI.ALLY)

## botão BUDDY por cima do palco da arma: ícone e nome da buddy desta arma; tocar abre a escolha
class BuddyChip extends Control:
	signal pressed
	var weapon := ""
	var hover := 0.0
	func _ready() -> void:
		mouse_filter = Control.MOUSE_FILTER_STOP
		mouse_entered.connect(func(): create_tween().tween_property(self, "hover", 1.0, 0.1))
		mouse_exited.connect(func(): create_tween().tween_property(self, "hover", 0.0, 0.18))
	func _process(_d: float) -> void: queue_redraw()
	func _gui_input(e: InputEvent) -> void:
		if UI.tap_up(e): pressed.emit()
	func _draw() -> void:
		var r := Rect2(Vector2.ZERO, size)
		var pts := UI.chamfer_points(r, 8.0)
		draw_colored_polygon(pts, Color(1, 1, 1, 0.05 + 0.05 * hover))
		var line := pts.duplicate(); line.append(pts[0])
		draw_polyline(line, Color(1, 1, 1, 0.18 + 0.2 * hover), 1.0, true)
		var id := Cosmetics.buddy_on(weapon)
		var f := UI.font("cond")
		var tex := Cosmetics.buddy_tex(id) if id != "" else null
		if tex: draw_texture_rect(tex, Rect2(6, 4, size.y - 8, size.y - 8), false)
		else:
			draw_arc(Vector2(size.y / 2.0, size.y / 2.0), 9.0, 0, TAU, 20, Color(UI.TEXT3, 0.8), 2.0, true)
			draw_line(Vector2(size.y / 2.0, size.y / 2.0 - 5), Vector2(size.y / 2.0, size.y / 2.0 + 5), UI.TEXT3, 2.0)
			draw_line(Vector2(size.y / 2.0 - 5, size.y / 2.0), Vector2(size.y / 2.0 + 5, size.y / 2.0), UI.TEXT3, 2.0)
		draw_string(f, Vector2(size.y + 4, 20), "GUN BUDDY", HORIZONTAL_ALIGNMENT_LEFT, -1, 12, UI.TEXT3)
		draw_string(f, Vector2(size.y + 4, 40), str(Cosmetics.buddy(id).get("name", "")).to_upper() if id != "" else "NONE", HORIZONTAL_ALIGNMENT_LEFT, size.x - size.y - 10, 16, UI.TEXT if id != "" else UI.TEXT2)

## escolher a buddy de uma arma (na página da arma): Nenhuma + as que se tem
class BuddyPick extends Control:
	var weapon := ""
	func _ready() -> void:
		set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		var vs := get_viewport_rect().size
		var dim := ColorRect.new(); dim.color = Color(0, 0, 0, 0.78)
		dim.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		dim.gui_input.connect(func(e): if UI.tap_up(e): queue_free())
		add_child(dim)
		var opts := [""]
		for b in Cosmetics.buddies(): if Cosmetics.owned("buddy:" + str(b.id)): opts.append(str(b.id))
		var cols := mini(5, opts.size()); var cw := 170.0; var ch := 170.0
		var rows := int(ceil(opts.size() / float(cols)))
		var x0 := (vs.x - cols * cw - (cols - 1) * 10.0) / 2.0
		var y0 := maxf(150.0, (vs.y - rows * (ch + 10.0)) / 2.0 + 30.0)
		var t := UI.label("GUN BUDDY  ·  " + str(Data.weapon_by_key[weapon].name).to_upper(), "display", 34, UI.TEXT)
		t.position = Vector2(x0, y0 - 92); add_child(t)
		var s := UI.caps("Hangs on the left of the gun  ·  more in Store › Accessories", 14, UI.TEXT3)
		s.position = Vector2(x0 + 2, y0 - 42); add_child(s)
		var cur := Cosmetics.buddy_on(weapon)
		for i in opts.size():
			var id: String = opts[i]
			var c := Tile.new()
			c.tex = Cosmetics.buddy_tex(id) if id != "" else null
			c.title = str(Cosmetics.buddy(id).get("name", "")) if id != "" else "None"
			c.sub = "EQUIPPED" if id == cur else ""
			c.on = id == cur
			c.position = Vector2(x0 + (i % cols) * (cw + 10.0), y0 + (i / cols) * (ch + 10.0)); c.size = Vector2(cw, ch)
			c.pressed.connect(func():
				Net.send_json({"t": "cosequip", "kind": "buddy", "weapon": weapon, "id": id})
				queue_free())
			add_child(c)

## loja › ACCESSORIES: sprays e buddies com o preço em Prism; tocar abre a confirmação
class StorePage extends Control:
	var dialog: Control
	func _ready() -> void:
		set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		Net.message.connect(_on_msg)
		_build()
	func _exit_tree() -> void:
		if Net.message.is_connected(_on_msg): Net.message.disconnect(_on_msg)
	func _on_msg(m: Dictionary) -> void:
		if str(m.get("t", "")) != "cosbuy": return
		if m.get("ok", false):
			Sfx.play("purchase", -4.0)
			Net.send_json({"t": "store"})   # o saldo de Prism na barra de cima
		else: Sfx.play("deny", -6.0)
		_build()
		if not m.get("ok", false): _toast(str(m.get("why", "Purchase failed")))
		else: _toast("%s is yours. Equip it in Collection." % str(_def(str(m.get("id", ""))).get("name", "Item")))
	func _def(full: String) -> Dictionary:
		var p := full.split(":")
		if p.size() < 2: return {}
		return Cosmetics.spray(p[1]) if p[0] == "spray" else Cosmetics.buddy(p[1])
	func _build() -> void:
		for c in get_children(): c.queue_free()
		var vs := get_viewport_rect().size
		var bg := ColorRect.new(); bg.color = UI.INK
		bg.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		add_child(bg)
		var t := UI.label("ACCESSORIES", "display", 44, UI.TEXT)
		t.position = Vector2(60, 76); add_child(t)
		var sub := UI.caps("Sprays and gun buddies  ·  paid with Prism  ·  balance ◆ " + UI.money(int(Net.profile.get("prism", 0))), 14, UI.TEXT3)
		sub.position = Vector2(64, 130); add_child(sub)
		var close := W.btn("CLOSE", Vector2(150, 44), false, func(): queue_free())
		close.position = Vector2(vs.x - 60 - 150, 84); add_child(close)
		# exclusivos do passe de temporada não se vendem
		var sp := Cosmetics.sprays().filter(func(s): return not s.get("free", false) and str(s.get("pass", "")) == "")
		var bd := Cosmetics.buddies().filter(func(b): return not b.get("free", false) and str(b.get("pass", "")) == "")
		var cols := 7
		var gw := vs.x - 120.0
		var tw := (gw - 10.0 * (cols - 1)) / cols
		var avail := vs.y - 160.0 - 2 * 26.0 - 20.0
		var th := minf(tw * 1.05, avail / 3.0 - 10.0)
		var y := 160.0
		var rows: Array = [["Sprays", sp, "spray"], ["Gun buddies", bd, "buddy"]]
		for sec in rows:
			var cap := UI.caps(str(sec[0]), 15, UI.TEXT2)
			cap.position = Vector2(64, y); add_child(cap)
			y += 24.0
			var list: Array = sec[1]
			for i in list.size():
				var d: Dictionary = list[i]
				var full := str(sec[2]) + ":" + str(d.id)
				var c := Tile.new()
				c.tex = Cosmetics.spray_tex(str(d.id)) if sec[2] == "spray" else Cosmetics.buddy_tex(str(d.id))
				c.title = str(d.name)
				c.on = Cosmetics.owned(full)
				c.sub = "OWNED" if c.on else "◆ " + UI.money(int(d.price))
				c.position = Vector2(60 + (i % cols) * (tw + 10.0), y + (i / cols) * (th + 10.0)); c.size = Vector2(tw, th)
				c.pressed.connect(func(): if not Cosmetics.owned(full): _confirm(full, d))
				add_child(c)
			y += ceil(list.size() / float(cols)) * (th + 10.0) + 12.0
	func _confirm(full: String, d: Dictionary) -> void:
		if dialog: dialog.queue_free()
		var vs := get_viewport_rect().size
		var prism := int(Net.profile.get("prism", 0)); var price := int(d.price)
		dialog = Control.new()
		dialog.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		add_child(dialog)
		var dim := ColorRect.new(); dim.color = Color(0, 0, 0, 0.72)
		dim.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		dim.gui_input.connect(func(e): if UI.tap_up(e): dialog.queue_free())
		dialog.add_child(dim)
		var box := Panel.new()
		box.add_theme_stylebox_override("panel", UI.box(UI.PANEL, UI.LINE, 1))
		box.size = Vector2(560, 250); box.position = (vs - box.size) / 2.0
		dialog.add_child(box)
		var img := TextureRect.new()
		img.texture = Cosmetics.spray_tex(str(d.id)) if full.begins_with("spray:") else Cosmetics.buddy_tex(str(d.id))
		img.expand_mode = TextureRect.EXPAND_IGNORE_SIZE; img.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		img.position = Vector2(24, 28); img.size = Vector2(150, 150)
		box.add_child(img)
		var cap := UI.caps("Confirm purchase  ·  " + ("spray" if full.begins_with("spray:") else "gun buddy"), 13, UI.TEXT3)
		cap.position = Vector2(196, 28); box.add_child(cap)
		var nm := UI.label(str(d.name).to_upper(), "display", 32, UI.TEXT)
		nm.position = Vector2(194, 46); box.add_child(nm)
		var ds := UI.label(str(d.get("desc", "")), "medium", 14, UI.TEXT2)
		ds.position = Vector2(196, 96); ds.size = Vector2(340, 44); ds.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		box.add_child(ds)
		var after := prism - price
		var bal := UI.label("◆ %s  →  ◆ %s" % [UI.money(prism), UI.money(maxi(0, after))], "cond", 16, UI.TEXT2 if after >= 0 else UI.ENEMY)
		bal.position = Vector2(196, 146); box.add_child(bal)
		var cancel := W.btn("CANCEL", Vector2(140, 48), false, func(): dialog.queue_free())
		cancel.position = Vector2(196, 186); box.add_child(cancel)
		var ok := W.btn("BUY  ◆ " + UI.money(price), Vector2(190, 48), true, func():
			Net.send_json({"t": "cosbuy", "id": full})
			dialog.queue_free())
		ok.position = Vector2(346, 186); ok.disabled = after < 0
		box.add_child(ok)
	func _toast(text: String) -> void:
		var l := UI.label(text, "cond", 18, UI.TEXT, HORIZONTAL_ALIGNMENT_CENTER)
		var vs := get_viewport_rect().size
		l.position = Vector2(vs.x / 2.0 - 300, vs.y - 40); l.size = Vector2(600, 30)
		add_child(l)
		var tw := l.create_tween(); tw.tween_interval(2.0); tw.tween_property(l, "modulate:a", 0.0, 0.3); tw.tween_callback(l.queue_free)
