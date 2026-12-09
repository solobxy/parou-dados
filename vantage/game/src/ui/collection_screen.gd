class_name CollectionScreen
extends Control
## Coleção: grelha de armas (como no menu de compra) com a skin equipada; tocar numa arma abre o palco 3D
## com as skins que o jogador tem dessa arma e o botão de equipar.
## Skins novas (compradas e ainda não vistas) têm um ponto amarelo na arma, como no Valorant; ao abrir a arma
## o servidor fica a saber que foram vistas (o estado fica no perfil, junto do inventário).
## Variantes de cor (chromas) das skins Premium+: fila de cores por baixo do palco; as que faltam desbloqueiam-se com
## Radianite (o servidor valida a compra e o equipar). A variante escolhida de cada skin fica em profile.variant.

const RAD_COL := Color("c6f26b")   # cor da Radianite (cristal verde-amarelo, como no Valorant)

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
var sel_var := ""         # variante escolhida no palco ("" = origem)
var var_box: Control      # fila das variantes (por baixo do palco)
var rad_l: RadTag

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
	return s if Data.skin_valid(s) and s.split(":").size() == 2 else ""

## variante escolhida de uma skin ("" = origem), só se o jogador a tiver e ainda existir
static func variant_for(skin: String) -> String:
	if skin == "": return ""
	var v := str(Net.profile.get("variant", {}).get(skin, ""))
	return v if v != "" and has_variant(skin, v) else ""

static func has_variant(skin: String, v: String) -> bool:
	if v == "": return true
	return not Data.variant_def(skin.split(":")[0], v).is_empty() and (Net.profile.get("chromas", []) as Array).has(skin + ":" + v)

## id com a variante escolhida (o que se vê na partida): "coleção:arma" ou "coleção:arma:variante"
static func with_variant(skin: String) -> String:
	var v := variant_for(skin)
	return skin + ":" + v if v != "" else skin

static func rad() -> int:
	return int(Net.profile.get("rad", 0))

func _shown() -> String:
	return sel_skin + ":" + sel_var if sel_skin != "" and sel_var != "" else sel_skin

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
	if m.get("t", "") == "chroma":
		Sfx.play("confirm" if m.get("ok", false) else "deny", -4.0 if m.get("ok", false) else -6.0)
		if detail:
			_fill_list()
			if m.get("ok", false): _flash_unlock()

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
				c.skin = with_variant(_equipped(k))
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
	sel_var = variant_for(sel_skin)   # abre na variante com que a skin está equipada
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
	# variantes de cor: por baixo do palco, à esquerda (aparecem só nas skins que as têm)
	var_box = Control.new()
	var_box.position = Vector2(60, vs.y - 112); var_box.size = Vector2(vs.x - 500, 92)
	var_box.mouse_filter = Control.MOUSE_FILTER_IGNORE
	detail.add_child(var_box)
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
		if sel_var != "" and not has_variant(sel_skin, sel_var):
			Net.send_json({"t": "chroma", "skin": sel_skin, "v": sel_var})
		else:
			Net.send_json({"t": "equip", "weapon": sel_weapon, "skin": _shown()}))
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
		r.variant = variant_for(s)
		r.pressed.connect(func(): sel_skin = s; sel_var = variant_for(s); _fill_list())
		list_box.add_child(r)
	if opts.size() == 1:
		var hint := UI.label("No skins for this weapon yet.", "medium", 15, UI.TEXT3)
		hint.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		hint.custom_minimum_size = Vector2(320, 60)
		list_box.add_child(hint)
	if sel_skin == "" or Data.variant_def(sel_skin.split(":")[0], sel_var).is_empty(): sel_var = ""
	stage.show_weapon(sel_weapon, _shown())
	var wname := str(Data.weapon_by_key[sel_weapon].name)
	if sel_skin == "":
		title_l.text = wname.to_upper()
		sub_l.text = "STANDARD"
	else:
		var col: Dictionary = Data.collections[sel_skin.split(":")[0]]
		title_l.text = (str(col.name) + " " + Data.skin_weapon_name(sel_skin)).to_upper()
		sub_l.text = str(Data.skins.tiers[col.tier].name).to_upper() + " EDITION"
		if sel_var != "": sub_l.text += "  ·  " + str(Data.variant_def(col.key, sel_var).name).to_upper()
	_fill_variants()
	var on := sel_skin == equipped and (sel_skin == "" or sel_var == variant_for(sel_skin))
	var locked := sel_var != "" and not has_variant(sel_skin, sel_var)
	if locked:
		var cost := int(Data.variant_def(sel_skin.split(":")[0], sel_var).get("cost", 0))
		equip_b.text = "UNLOCK  ·  %d RADIANITE" % cost
		equip_b.disabled = rad() < cost
		equip_b.add_theme_font_size_override("font_size", 22)
	else:
		equip_b.add_theme_font_size_override("font_size", 26)
		equip_b.disabled = on
		equip_b.text = "EQUIPPED" if on else "EQUIP"

## fila das variantes da skin escolhida: origem + variantes (cadeado e custo nas que faltam), saldo de Radianite
func _fill_variants() -> void:
	for c in var_box.get_children(): c.queue_free()
	rad_l = null
	if sel_skin == "": return
	var col: Dictionary = Data.collections[sel_skin.split(":")[0]]
	var vs: Array = Data.variants_of(col.key)
	if vs.is_empty(): return
	var cap := UI.caps("Variants", 14, UI.TEXT3)
	cap.position = Vector2(0, 0)
	var_box.add_child(cap)
	var f: Dictionary = col.get("finish", {})
	var base_c := Color(str(f.get("body", "#808080")))
	if base_c.v < 0.18: base_c = Color(str(f.get("accent", "#808080")))
	var opts := [["", "Base", base_c, 0]]
	for v in vs: opts.append([str(v.id), str(v.name), Color(str(v.get("swatch", v.get("tint", "#808080")))), int(v.get("cost", 0))])
	var x := 0.0
	for o in opts:
		var sw := Swatch.new()
		sw.col = o[2]; sw.vname = o[1]; sw.cost = o[3]
		sw.owned = has_variant(sel_skin, o[0]); sw.sel = o[0] == sel_var
		sw.equipped = sel_skin == _equipped(sel_weapon) and o[0] == variant_for(sel_skin)
		sw.position = Vector2(x, 24); sw.size = Vector2(62, 62)
		var vid: String = o[0]
		sw.pressed.connect(func():
			if vid == sel_var: return
			sel_var = vid
			Sfx.play("select", -10.0)
			_fill_list())
		var_box.add_child(sw)
		x += 72.0
	rad_l = RadTag.new()
	rad_l.text_ = "%d" % rad()
	rad_l.position = Vector2(x + 14, 44); rad_l.size = Vector2(160, 26)
	var_box.add_child(rad_l)

## ao desbloquear: o palco dá um brilho (faixa de luz da inspeção a passar na arma)
func _flash_unlock() -> void:
	if stage == null or stage.gun == null: return
	var g := stage.gun
	var mis := g.find_children("*", "MeshInstance3D", true, false)
	var tw := g.create_tween()
	tw.tween_method(func(v: float):
		for mi in mis: (mi as GeometryInstance3D).set_instance_shader_parameter("sweep", v), -0.6, 0.7, 0.9)
	tw.tween_callback(func():
		for mi in mis: if is_instance_valid(mi): (mi as GeometryInstance3D).set_instance_shader_parameter("sweep", -9.0))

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

## cristal de Radianite (desenhado: não depende de um símbolo existir nas letras)
static func draw_rad_icon(ci: CanvasItem, c: Vector2, r: float, col := RAD_COL) -> void:
	var pts := PackedVector2Array([c + Vector2(0, -r), c + Vector2(r * 0.62, -r * 0.2), c + Vector2(0, r), c + Vector2(-r * 0.62, -r * 0.2)])
	ci.draw_colored_polygon(pts, col)
	ci.draw_colored_polygon(PackedVector2Array([c + Vector2(0, -r), c + Vector2(r * 0.62, -r * 0.2), c + Vector2(0, -r * 0.05)]), col.lightened(0.45))
	ci.draw_polyline(PackedVector2Array([pts[0], pts[1], pts[2], pts[3], pts[0]]), col.darkened(0.35), 1.0, true)

## saldo de Radianite: cristal + número
class RadTag extends Control:
	var text_ := ""
	var compact := false     # barra de cima do menu: só o cristal e o número
	func _ready() -> void:
		mouse_filter = Control.MOUSE_FILTER_IGNORE
		tooltip_text = "Radianite"
	func _draw() -> void:
		CollectionScreen.draw_rad_icon(self, Vector2(8, size.y / 2.0), 8.0)
		draw_string(UI.font("cond"), Vector2(22, size.y / 2.0 + 7), text_, HORIZONTAL_ALIGNMENT_LEFT, -1, 20, UI.TEXT)
		if compact: return
		draw_string(UI.font("cond"), Vector2(28 + UI.font("cond").get_string_size(text_, HORIZONTAL_ALIGNMENT_LEFT, -1, 20).x, size.y / 2.0 + 6), "RADIANITE", HORIZONTAL_ALIGNMENT_LEFT, -1, 13, UI.TEXT3)

## botão de uma variante: quadrado chanfrado com a cor; cadeado e custo se faltar desbloquear
class Swatch extends Control:
	signal pressed
	var col := Color.GRAY
	var vname := ""
	var cost := 0
	var owned := true
	var sel := false
	var equipped := false
	var hover := 0.0
	func _ready() -> void:
		mouse_filter = Control.MOUSE_FILTER_STOP
		tooltip_text = vname
		mouse_entered.connect(func(): create_tween().tween_property(self, "hover", 1.0, 0.1))
		mouse_exited.connect(func(): create_tween().tween_property(self, "hover", 0.0, 0.18))
	func _process(_d: float) -> void: queue_redraw()
	func _gui_input(e: InputEvent) -> void:
		if UI.tap_up(e): pressed.emit()
	func _draw() -> void:
		var r := Rect2(Vector2(4, 4), size - Vector2(8, 8))
		var pts := UI.chamfer_points(r, 8.0)
		draw_colored_polygon(pts, col if owned else col.darkened(0.45))
		# reflexo na diagonal (lê-se como tinta, não como um quadrado chapado)
		draw_colored_polygon(PackedVector2Array([r.position + Vector2(8, 0), Vector2(r.end.x, r.position.y), Vector2(r.end.x, r.position.y + r.size.y * 0.35), r.position + Vector2(0, r.size.y * 0.75), r.position + Vector2(0, 8)]), Color(1, 1, 1, 0.10 + 0.06 * hover))
		var line := pts.duplicate(); line.append(pts[0])
		draw_polyline(line, UI.TEXT if sel else Color(1, 1, 1, 0.18 + 0.2 * hover), 2.0 if sel else 1.0, true)
		if sel:
			var outer := UI.chamfer_points(Rect2(Vector2.ZERO, size), 10.0); outer.append(outer[0])
			draw_polyline(outer, Color(UI.TEXT, 0.35), 1.0, true)
		if equipped: draw_rect(Rect2(r.position.x, r.end.y + 2, r.size.x, 2), UI.ALLY)
		if not owned:
			# cadeado e custo
			var c := r.get_center() + Vector2(0, -6)
			draw_rect(Rect2(c + Vector2(-7, -1), Vector2(14, 11)), Color(UI.TEXT, 0.9))
			draw_arc(c + Vector2(0, -1), 4.5, PI, TAU, 10, Color(UI.TEXT, 0.9), 2.0, true)
			var cs := "%d" % cost
			var f := UI.font("cond")
			var tw := f.get_string_size(cs, HORIZONTAL_ALIGNMENT_LEFT, -1, 13).x
			CollectionScreen.draw_rad_icon(self, Vector2(r.get_center().x - tw / 2.0 - 5, r.end.y - 9), 5.0)
			draw_string(f, Vector2(r.get_center().x - tw / 2.0 + 3, r.end.y - 4), cs, HORIZONTAL_ALIGNMENT_LEFT, -1, 13, UI.TEXT)

class SkinRow extends Control:
	signal pressed
	var weapon := ""
	var skin := ""
	var variant := ""
	var sel := false
	var equipped := false
	var fresh := false
	var tex: Texture2D
	func _ready() -> void:
		mouse_filter = Control.MOUSE_FILTER_STOP
		tex = Icons.get_icon(weapon, skin + ":" + variant if variant != "" else skin, false, Vector2i(240, 90))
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
