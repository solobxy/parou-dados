class_name CollectionScreen
extends Control
## Coleção: grelha de armas (como no menu de compra) com a skin equipada; tocar numa arma abre o palco 3D
## com as skins que o jogador tem dessa arma e o botão de equipar.
## Skins novas (compradas e ainda não vistas) têm um ponto amarelo na arma, como no Valorant; ao abrir a arma
## o servidor fica a saber que foram vistas (o estado fica no perfil, junto do inventário).

## colunas como no Valorant: cada coluna tem uma ou mais secções da loja de compras
const LAYOUT := [[0, 6], [1, 2], [3], [4, 5]]

var detail: Control
var stage: W.WeaponStage
var sel_weapon := ""
var sel_skin := ""
var list_box: VBoxContainer
var equip_b: Button
var title_l: Label
var sub_l: Label
var new_here := {}        # skins desta arma que eram novas ao abrir (continuam marcadas até sair do palco)

func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	Net.message.connect(_on_msg)
	_grid()

func _exit_tree() -> void:
	if Net.message.is_connected(_on_msg): Net.message.disconnect(_on_msg)

## skins do perfil que ainda existem nos dados (ids de skins removidas, ex. de um perfil antigo, ficam de fora: aspeto de origem)
static func _owned() -> Array:
	var out := []
	for s in Net.profile.get("owned", []): if Data.skin_valid(str(s)): out.append(str(s))
	return out

## skins novas (ainda não vistas) que o jogador tem
static func fresh() -> Array:
	var out := []
	var owned := _owned()
	for s in Net.profile.get("fresh", []): if str(s) in owned: out.append(str(s))
	return out

static func fresh_for(weapon: String) -> Array:
	var out := []
	for s in fresh(): if s.ends_with(":" + weapon): out.append(s)
	return out

static func _equipped(weapon: String) -> String:
	var s := str(Net.profile.get("equipped", {}).get(weapon, ""))
	return s if Data.skin_valid(s) else ""

func _on_msg(m: Dictionary) -> void:
	# o perfil chegou (ou voltou a ligar) com a grelha aberta: refaz com as skins e os pontos de itens novos certos
	if m.get("t", "") == "welcome" and detail == null:
		for c in get_children(): c.queue_free()
		_grid()
		return
	if m.get("t", "") == "equip":
		if m.get("ok", false):
			Sfx.play("confirm", -6.0)
			if detail: _fill_list()
		else: Sfx.play("deny", -6.0)

func _grid() -> void:
	var vs := get_viewport_rect().size
	var short := vs.y < 640.0
	var head := UI.label("COLLECTION", "display", 40 if short else 48, UI.TEXT)
	head.position = Vector2(60, 76 if short else 84)
	add_child(head)
	var owned: Array = _owned()
	var cnt := UI.caps("%d skins owned" % owned.size(), 15, UI.TEXT3)
	# em ecrãs baixos o contador fica ao lado do título (ganha uma linha para as armas)
	cnt.position = Vector2(64, 140) if not short else Vector2(64 + UI.font("display").get_string_size("COLLECTION", HORIZONTAL_ALIGNMENT_LEFT, -1, 40).x + 18, 100)
	add_child(cnt)
	var nfresh := fresh().size()
	if nfresh > 0:
		var nl := NewTag.new()
		nl.text_ = "%d NEW" % nfresh
		nl.position = cnt.position + Vector2(cnt.get_combined_minimum_size().x + 18, -1)   # mede com o espaçamento das letras
		nl.size = Vector2(90, 20)
		add_child(nl)
	var sections: Array = BuyMenu.COLS.duplicate(true)
	sections.append(["MELEE", ["edge"]])
	var top := 132.0 if short else 176.0
	var ncol := LAYOUT.size()
	var colw := (vs.x - 120.0 - 16.0 * (ncol - 1)) / ncol
	# altura das células pela coluna mais cheia
	var worst := 0.0
	for col in LAYOUT:
		var cells := 0; var caps := 0
		for si in col: cells += sections[si][1].size(); caps += 1
		worst = maxf(worst, cells + caps * 0.45)
	var cell_h := clampf((vs.y - top - 16.0) / worst - 8.0, 40.0, 92.0)
	var x := 60.0
	for col in LAYOUT:
		var y := top
		for si in col:
			var cap := UI.caps(sections[si][0], 14, UI.TEXT3)
			cap.position = Vector2(x, y)
			add_child(cap)
			y += 22
			for k in sections[si][1]:
				var c := Cell.new()
				c.key = k
				c.skin = _equipped(k)
				c.fresh = not fresh_for(k).is_empty()
				c.position = Vector2(x, y); c.size = Vector2(colw, cell_h)
				c.pressed.connect(func(): _open(k))
				add_child(c)
				y += cell_h + 8
			y += 6
		x += colw + 16

func _open(k: String) -> void:
	sel_weapon = k
	sel_skin = _equipped(k)
	# as novas desta arma ficam marcadas enquanto o palco está aberto; o servidor já as conta como vistas
	new_here = {}
	var nf := fresh_for(k)
	for s in nf: new_here[s] = true
	if not nf.is_empty():
		var left := []
		for s in Net.profile.get("fresh", []): if not (str(s) in nf): left.append(s)
		Net.profile["fresh"] = left
		Net.send_json({"t": "seen", "ids": nf})
	Sfx.play("select", -8.0)
	if detail: detail.queue_free()
	var vs := get_viewport_rect().size
	detail = Control.new()
	detail.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(detail)
	var bg := ColorRect.new()
	bg.color = UI.INK   # opaco: a grelha por baixo via-se atrás do botão BACK e do título
	bg.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	detail.add_child(bg)
	stage = W.WeaponStage.new()
	stage.position = Vector2(40, 140); stage.size = Vector2(vs.x - 460, vs.y - 230)
	detail.add_child(stage)
	var back := W.btn("‹  BACK", Vector2(130, 46), false, func():
		detail.queue_free(); detail = null
		for c in get_children(): c.queue_free()
		_grid())
	back.position = Vector2(60, 84)
	detail.add_child(back)
	title_l = UI.label("", "display", 44, UI.TEXT)
	title_l.position = Vector2(210, 80)
	detail.add_child(title_l)
	sub_l = UI.caps("", 15, UI.TEXT3)
	sub_l.position = Vector2(214, 132)
	detail.add_child(sub_l)
	var cap := UI.caps("Your skins", 15, UI.TEXT2)
	cap.position = Vector2(vs.x - 400, 96)
	detail.add_child(cap)
	var sc := ScrollContainer.new()
	sc.position = Vector2(vs.x - 400, 122); sc.size = Vector2(340, vs.y - 230)
	sc.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	detail.add_child(sc)
	list_box = VBoxContainer.new()
	list_box.add_theme_constant_override("separation", 8)
	list_box.custom_minimum_size = Vector2(330, 0)
	sc.add_child(list_box)
	equip_b = W.btn("EQUIP", Vector2(340, 58), true, func():
		Net.send_json({"t": "equip", "weapon": sel_weapon, "skin": sel_skin}))
	equip_b.position = Vector2(vs.x - 400, vs.y - 96)
	detail.add_child(equip_b)
	_fill_list()
	detail.modulate.a = 0.0
	detail.create_tween().tween_property(detail, "modulate:a", 1.0, 0.18)

func _fill_list() -> void:
	for c in list_box.get_children(): c.queue_free()
	var owned: Array = _owned()
	var equipped := _equipped(sel_weapon)
	var opts := [""]
	for s in owned: if str(s).ends_with(":" + sel_weapon): opts.append(str(s))
	for s in opts:
		var r := SkinRow.new()
		r.weapon = sel_weapon; r.skin = s
		r.sel = s == sel_skin; r.equipped = s == equipped; r.fresh = new_here.has(s)
		r.custom_minimum_size = Vector2(330, 74)
		r.pressed.connect(func(): sel_skin = s; _fill_list())
		list_box.add_child(r)
	if opts.size() == 1:
		var hint := UI.label("No skins for this weapon yet.", "medium", 15, UI.TEXT3)
		hint.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		hint.custom_minimum_size = Vector2(320, 60)
		list_box.add_child(hint)
	stage.show_weapon(sel_weapon, sel_skin)
	var wname := str(Data.weapon_by_key[sel_weapon].name)
	if sel_skin == "":
		title_l.text = wname.to_upper()
		sub_l.text = "STANDARD"
	else:
		var col: Dictionary = Data.collections[sel_skin.split(":")[0]]
		title_l.text = (str(col.name) + " " + Data.skin_weapon_name(sel_skin)).to_upper()
		sub_l.text = str(Data.skins.tiers[col.tier].name).to_upper() + " EDITION"
	equip_b.disabled = sel_skin == equipped
	equip_b.text = "EQUIPPED" if sel_skin == equipped else "EQUIP"

## ponto amarelo de item novo (com um anel escuro para se ver por cima da imagem da arma)
static func draw_new_dot(ci: CanvasItem, at: Vector2, r := 5.0) -> void:
	ci.draw_circle(at, r + 2.0, Color(UI.INK, 0.85), true, -1.0, true)
	ci.draw_circle(at, r, UI.GOLD, true, -1.0, true)

## «3 NEW» em amarelo ao lado do contador de skins
class NewTag extends Control:
	var text_ := ""
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_IGNORE
	func _draw() -> void:
		CollectionScreen.draw_new_dot(self, Vector2(5, 9), 4.0)
		draw_string(UI.font("cond"), Vector2(16, 15), text_, HORIZONTAL_ALIGNMENT_LEFT, -1, 15, UI.GOLD)

class Cell extends Control:
	signal pressed
	var key := ""
	var skin := ""
	var fresh := false
	var tex: Texture2D
	var hover := 0.0
	func _ready() -> void:
		mouse_filter = Control.MOUSE_FILTER_STOP
		tex = Icons.get_icon(key, skin, skin == "", Vector2i(300, 110))
		mouse_entered.connect(func(): create_tween().tween_property(self, "hover", 1.0, 0.1))
		mouse_exited.connect(func(): create_tween().tween_property(self, "hover", 0.0, 0.18))
	func _process(_d: float) -> void: queue_redraw()
	func _gui_input(e: InputEvent) -> void:
		if UI.tap_up(e): pressed.emit()
	func _draw() -> void:
		var r := Rect2(Vector2.ZERO, size)
		draw_rect(r, Color(1, 1, 1, 0.04 + 0.05 * hover))
		draw_rect(r, Color(1, 1, 1, 0.1 + 0.15 * hover), false, 1.0)
		if skin != "":
			var col: Dictionary = Data.collections.get(skin.split(":")[0], {})
			if not col.is_empty(): draw_rect(Rect2(0, size.y - 2, size.x, 2), Data.tier_color(col.tier))
		# nome à esquerda, arma à direita a ocupar a altura toda (lê-se bem mesmo em células baixas)
		var nm := str(Data.weapon_by_key[key].name).to_upper()
		var f := UI.font("cond")
		var fs := 17
		var tw := f.get_string_size(nm, HORIZONTAL_ALIGNMENT_LEFT, -1, fs).x
		if tex:
			var h := size.y - 10.0
			var w := minf(size.x - tw - 30.0, h * 300.0 / 110.0)
			draw_texture_rect(tex, Rect2(size.x - w - 8.0, 5, w, h), false, Color(1, 1, 1, 0.85 + 0.15 * hover))
		draw_string(f, Vector2(10, size.y / 2.0 + fs * 0.36), nm, HORIZONTAL_ALIGNMENT_LEFT, -1, fs, UI.TEXT)
		if fresh: CollectionScreen.draw_new_dot(self, Vector2(size.x - 10, 10))

class SkinRow extends Control:
	signal pressed
	var weapon := ""
	var skin := ""
	var sel := false
	var equipped := false
	var fresh := false
	var tex: Texture2D
	func _ready() -> void:
		mouse_filter = Control.MOUSE_FILTER_STOP
		tex = Icons.get_icon(weapon, skin, false, Vector2i(240, 90))
	func _process(_d: float) -> void: queue_redraw()
	func _gui_input(e: InputEvent) -> void:
		if UI.tap_up(e): pressed.emit()
	func _draw() -> void:
		var r := Rect2(Vector2.ZERO, size)
		var tc := UI.TEXT3
		var nm := "STANDARD"
		if skin != "":
			var col: Dictionary = Data.collections[skin.split(":")[0]]
			tc = Data.tier_color(col.tier); nm = str(col.name).to_upper()
		draw_rect(r, Color(tc, 0.16) if sel else Color(1, 1, 1, 0.04))
		draw_rect(r, tc if sel else Color(1, 1, 1, 0.1), false, 1.0)
		if tex: draw_texture_rect(tex, Rect2(size.x - 150, 6, 140, size.y - 12), false)
		draw_string(UI.font("cond"), Vector2(14, 32), nm, HORIZONTAL_ALIGNMENT_LEFT, size.x - 170, 17, UI.TEXT)
		if equipped: draw_string(UI.font("cond"), Vector2(14, 54), "EQUIPPED", HORIZONTAL_ALIGNMENT_LEFT, -1, 14, UI.ALLY)
		elif fresh: draw_string(UI.font("cond"), Vector2(14, 54), "NEW", HORIZONTAL_ALIGNMENT_LEFT, -1, 14, UI.GOLD)
		if fresh: CollectionScreen.draw_new_dot(self, Vector2(size.x - 10, 10))
