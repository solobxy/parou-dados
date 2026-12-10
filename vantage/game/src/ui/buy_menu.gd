class_name BuyMenu
extends Control
## Loja da fase de compras, com o desenho da do Valorant Mobile: painel ao centro com a equipa à esquerda (dinheiro e
## o que cada um tem), uma coluna por tipo de arma (cabeçalho claro, nome, silhueta, preço), escudos e habilidades à
## direita. Tocar outra vez no que comprou nesta ronda devolve o dinheiro. "RECOMMENDED" compra a melhor arma e escudo
## que o dinheiro paga.

var view   # MatchView (sem tipo para dev/buyshot.gd poder mostrar o menu sem uma partida)
## categorias pela ordem da loja (a coleção usa esta lista)
const COLS := [
	["SIDEARMS", ["pulse", "snub", "buzz", "needle", "jackal", "verdict"]],
	["SMGS", ["wasp", "hornet"]],
	["SHOTGUNS", ["bruiser", "gavel"]],
	["RIFLES", ["mastiff", "sentry", "phase", "vanguard", "halberd"]],
	["SNIPERS", ["kestrel", "outrider", "longbow"]],
	["HEAVIES", ["anvil", "titan"]],
]
## colunas da loja, como no Valorant Mobile (SMG e caçadeiras numa coluna, snipers e metralhadoras noutra)
const COLUMNS := [
	[["SIDEARMS", ["pulse", "snub", "buzz", "needle", "jackal", "verdict"]]],
	[["SMGS", ["wasp", "hornet"]], ["SHOTGUNS", ["bruiser", "gavel"]]],
	[["RIFLES", ["mastiff", "sentry", "phase", "vanguard", "halberd"]]],
	[["SNIPERS", ["kestrel", "outrider", "longbow"]], ["MACHINE GUNS", ["anvil", "titan"]]],
]
## arma cujos números estão abertos (toque no «i» do cartão), como o painel de detalhes da loja do Valorant
var stats_key := ""
const SLATE := Color(0.105, 0.13, 0.165, 0.78)
const SLATE_OWN := Color(0.04, 0.05, 0.065, 0.86)
const HEAD := Color(0.9, 0.88, 0.84)

var _prev_bought := []   # o que já estava comprado no último desenho (o que entra de novo dá o «pop» de compra)
var _prev_cr := -1      # créditos mostrados (descem a contar quando se compra)

func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_STOP

func open() -> void:
	if view == null or not view.alive: return
	visible = true
	_prev_bought = (view.econ.get("bought", []) as Array).duplicate()
	_prev_cr = -1
	refresh()
	modulate.a = 0.0
	create_tween().tween_property(self, "modulate:a", 1.0, 0.16)
	Sfx.play("open", -8.0)

func close() -> void:
	if not visible: return
	visible = false
	stats_key = ""
	Sfx.play("close", -10.0)

func _owns(key: String) -> bool:
	var w: Dictionary = Data.weapon_by_key[key]
	return int(view.st.inv[int(w.slot)]) == int(w.id)

func refresh() -> void:
	for c in get_children(): c.queue_free()
	var vs := get_viewport_rect().size
	# fundo escurecido: o jogo continua a ver-se à volta, como no Valorant
	var dim := ColorRect.new()
	dim.color = Color(0, 0, 0, 0.22)
	dim.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	dim.mouse_filter = Control.MOUSE_FILTER_STOP
	add_child(dim)
	# painel centrado (16:9 dentro de ecrãs mais largos)
	# não ocupa o ecrã todo (Dinis): ~84% da altura, o jogo vê-se à volta; em tablets (4:3) limita pela largura
	var ph := minf(vs.y * 0.84, (vs.x - 60.0) / 1.45)
	var pw := minf(vs.x - 60.0, ph * 1.85)
	var P := Rect2((vs.x - pw) * 0.5, (vs.y - ph) * 0.5, pw, ph)
	var panel := Frame.new()
	panel.position = P.position; panel.size = P.size
	add_child(panel)
	var painter := Painter.new()
	painter.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(painter)
	painter.add(panel)
	var u := ph / 100.0     # unidade: 1% da altura do painel
	var cr := int(view.econ.get("credits", 0))
	var bought: Array = view.econ.get("bought", [])
	var my_req := ""
	for m in view.econ.get("mates", []):
		if int(m.pid) == int(view.me) and m.get("request") != null: my_req = str(m.request)
	# barra de cima: dinheiro, dica, recomendado, fechar
	var top := P.position.y + u * 2.5
	# Deathmatch: armas de graça, escudo pesado incluído, sem habilidades; a escolha fica para a vida seguinte
	var dm: bool = view.dm()
	var money := UI.label("FREE GUNS" if dm else "\uE001 " + UI.money(cr), "display", int(u * 6.2), UI.GOLD)
	money.position = Vector2(P.position.x + u * 3, top - u * 0.6)
	add_child(money)
	# o dinheiro conta até ao valor novo (a descer ao comprar, a subir ao vender), 350 ms
	if not dm and _prev_cr >= 0 and _prev_cr != cr:
		Motion.count(money, float(_prev_cr), float(cr), func(v: float): money.text = "¤ " + UI.money(int(v)), 0.35, false)
	_prev_cr = cr
	var hint_t := "Tap again to sell · can't afford it? Tap to ask the team"
	if my_req != "": hint_t = "Asking for " + str(Data.weapon_by_key[my_req].name) + " · tap your card to cancel"
	if dm: hint_t = "Pick a primary and a sidearm · you keep them when you respawn · heavy shield included"
	# como no Valorant: o mínimo que toda a equipa terá na próxima ronda, mesmo perdendo
	if view.econ.has("minNext") and not view.tdm():
		var mn := UI.label("Team min. next round  \uE001 " + UI.money(int(view.econ.minNext)), "cond", int(u * 3.4), UI.TEXT)
		mn.position = Vector2(P.position.x + pw * 0.22, top - u * 0.4)
		add_child(mn)
	var hint := UI.label(hint_t, "body", int(u * 2.7), UI.GOLD if my_req != "" else UI.TEXT2)
	hint.position = Vector2(P.position.x + pw * 0.22, top + u * 3.6)
	hint.size = Vector2(pw * 0.5, u * 5)
	hint.clip_text = true
	hint.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	add_child(hint)
	# porque é que se ganhou o dinheiro na ronda anterior (servidor), por baixo do dinheiro
	if view.get("earned") != null:
		var el := Hud.EconLine.new()
		el.items = Hud.econ_items(view.earned)
		el.fsize = int(u * 2.5)
		el.center = false
		el.position = Vector2(P.position.x + u * 3 + 12, top + u * 6.9); el.size = Vector2(pw * 0.62, u * 3.6)
		add_child(el)
	var close_b := _btn("✕", Vector2(P.end.x - u * 10, top), Vector2(u * 7.5, u * 7.5), func(): close(), int(u * 4.5))
	add_child(close_b)
	var rec := _btn("RECOMMENDED", Vector2(P.end.x - u * 10 - pw * 0.19, top), Vector2(pw * 0.17, u * 7.5), func(): _recommended(), int(u * 3.4))
	rec.visible = not dm
	add_child(rec)
	var y0 := P.position.y + u * 13.0
	var gh := P.end.y - u * 3.0 - y0     # altura útil das colunas
	var gap := u * 0.8
	# equipa (esquerda)
	var tx := P.position.x + u * 2.5
	var tw := pw * 0.17
	var ty := y0
	var mates: Array = view.econ.get("mates", [])
	var th := minf(u * 15.5, (gh - gap * 4) / maxf(1.0, mates.size()))
	for m in mates:
		var card := MateCard.new()
		card.position = Vector2(tx, ty); card.size = Vector2(tw, th)
		card.m = m
		card.r = view.roster.get(int(m.pid), {})
		card.me = int(m.pid) == int(view.me)
		card.can_pay = cr >= int(Data.weapon_by_key.get(str(m.get("request", "")), {"cost": 99999}).cost)
		if not card.me and m.get("request") != null:
			var pid := int(m.pid); var it := str(m.request)
			card.pressed.connect(func(): Net.send_json({"t": "buyfor", "pid": pid, "item": it}))
		elif card.me and m.get("request") != null:
			card.pressed.connect(func(): Net.send_json({"t": "request", "item": null}))
		add_child(card); painter.add(card)
		ty += th + gap
	# armas: 4 colunas
	var gx := tx + tw + u * 3.0
	var shw := 0.0 if dm else pw * 0.085
	var abw := 0.0 if dm else pw * 0.105
	var gw := P.end.x - u * 2.5 - abw - shw - (0.0 if dm else gap * 2) - gx
	var cw := (gw - gap * 3) / 4.0
	var hh := u * 4.0
	for ci in COLUMNS.size():
		var groups: Array = COLUMNS[ci]
		var n_cards := 0
		for g in groups: n_cards += (g[1] as Array).size()
		var ch := (gh - hh * groups.size() - gap * (n_cards + groups.size() - 1)) / n_cards
		var x := gx + ci * (cw + gap)
		var y := y0
		for g in groups:
			_header(g[0], Vector2(x, y), Vector2(cw, hh), u, painter)
			y += hh
			for key in g[1]:
				var w: Dictionary = Data.weapon_by_key[key]
				var card := ItemCard.new()
				card.position = Vector2(x, y); card.size = Vector2(cw, ch)
				card.w = w; card.u = u
				card.owned = _owns(key)
				card.bought = bought.has(key)
				card.afford = cr >= int(w.cost) or card.owned or card.bought or dm
				card.free = dm
				card.requested = my_req == key
				card.info.connect(func(): stats_key = key; refresh())
				# sem dinheiro: o toque pede a arma à equipa (outra vez cancela), como no Valorant
				if card.afford:
					card.pressed.connect(func(): Net.send_json({"t": "buy", "item": key}))
				else:
					var req = null if my_req == key else key
					card.pressed.connect(func(): Net.send_json({"t": "request", "item": req}))
				add_child(card); painter.add(card)
				_pop_if_new(card, key, bought)
				y += ch + gap
			y += gap
	# escudos
	var sx := gx + gw + gap
	if not dm: _header("SHIELDS", Vector2(sx, y0), Vector2(shw, hh), u, painter)
	var armor := int(view.econ.get("armor", 0))
	var kind := str(view.econ.get("armorKind", "")) if view.econ.get("armorKind") != null else ""
	var kinds := [["light", 400, 25], ["regen", 650, 25], ["heavy", 1000, 50]]     # como no Valorant: leve, regenerativo, pesado
	var sh := (gh - hh - gap * kinds.size()) / kinds.size()
	for i in (0 if dm else kinds.size()):
		var card := ShieldCard.new()
		card.position = Vector2(sx, y0 + hh + i * (sh + gap)); card.size = Vector2(shw, sh)
		card.kind = kinds[i][0]; card.u = u
		card.cost = kinds[i][1]; card.val = kinds[i][2]
		card.armor = armor
		card.have = kind == card.kind and (armor > 0 or int(view.econ.get("regenPool", 0)) > 0)
		card.pool = int(view.econ.get("regenPool", 0))
		card.bought = bought.has(card.kind)
		card.afford = cr >= card.cost
		var item: String = card.kind
		card.pressed.connect(func(): Net.send_json({"t": "buy", "item": item}))
		add_child(card); painter.add(card)
		_pop_if_new(card, item, bought)
	# habilidades
	var ax := sx + shw + gap
	if not dm: _header("ABILITIES", Vector2(ax, y0), Vector2(abw, hh), u, painter)
	var ag: Dictionary = view.my_agent()
	if not ag.is_empty() and not dm:
		var slots := ["c", "q", "e", "x"]
		var ah := (gh - hh - gap * slots.size()) / slots.size()
		var ay := y0 + hh
		for slot in slots:
			var ab: Dictionary = ag.abilities[slot]
			var card := AbilCard.new()
			card.ab = ab; card.slot = slot; card.col = Color(str(ag.color)); card.u = u
			card.n = view.charges(slot)
			card.buyable = slot in ["c", "q"]
			card.afford = cr >= int(ab.get("cost", 0))
			card.can_sell = bought.has(slot + ":" + str(card.n))
			card.position = Vector2(ax, ay); card.size = Vector2(abw, ah)
			if card.buyable:
				card.pressed.connect(func(): Net.send_json({"t": "buy", "item": slot}))
				card.sold.connect(func(): Net.send_json({"t": "buy", "item": slot + "-"}))
			add_child(card); painter.add(card)
			_pop_if_new(card, slot + ":" + str(card.n), bought)
			ay += ah + gap
	if stats_key != "" and Data.weapon_by_key.has(stats_key):
		var sp := WeaponStats.new()
		sp.w = Data.weapon_by_key[stats_key]; sp.u = u
		sp.position = P.position; sp.size = P.size
		sp.closed.connect(func(): stats_key = ""; refresh())
		add_child(sp)

## compra nova (o servidor confirmou): som de compra e um «pop» por cima do cartão: clarão teal e um contorno que se
## abre e apaga em 350 ms. Desenhado à parte (o cartão é pintado em lote pelo Painter, não escala).
func _pop_if_new(card: Control, key: String, bought: Array) -> void:
	if not bought.has(key) or _prev_bought.has(key): return
	_prev_bought.append(key)
	Sfx.play("purchase", -8.0)
	var p := BuyPop.new()
	p.position = card.position; p.size = card.size
	add_child(p)

class BuyPop extends Control:
	var k := 0.0
	func _ready() -> void:
		mouse_filter = Control.MOUSE_FILTER_IGNORE
		var t := Motion.tw(self, "pop")
		t.tween_property(self, "k", 1.0, 0.35).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_CUBIC)
		t.tween_callback(queue_free)
	func _process(_d: float) -> void: queue_redraw()
	func _draw() -> void:
		draw_rect(Rect2(Vector2.ZERO, size), Color(UI.ALLY, 0.35 * (1.0 - k)))
		var g := 0.0 if Motion.reduced() else k * 10.0
		draw_rect(Rect2(Vector2(-g, -g), size + Vector2(g, g) * 2.0), Color(UI.ALLY, 0.9 * (1.0 - k)), false, 2.0)

func _header(text: String, pos: Vector2, sz: Vector2, u: float, painter: Painter) -> void:
	var h := Header.new()
	h.text = text; h.u = u
	h.position = pos; h.size = sz
	add_child(h); painter.add(h)

## melhor arma principal e escudo que o dinheiro paga (o que já tem conta): espingarda > Spectre; pesado > leve
func _recommended() -> void:
	var cr := int(view.econ.get("credits", 0))
	var has_primary := int(view.st.inv[0]) > 0
	var want := ""
	if not has_primary:
		for k in ["vanguard", "phase", "hornet", "bruiser"]:
			if int(Data.weapon_by_key[k].cost) <= cr: want = k; break
	if want != "":
		Net.send_json({"t": "buy", "item": want})
		cr -= int(Data.weapon_by_key[want].cost)
	var armor := int(view.econ.get("armor", 0))
	if armor < 50 and cr >= 1000: Net.send_json({"t": "buy", "item": "heavy"})
	elif armor < 25 and cr >= 400: Net.send_json({"t": "buy", "item": "light"})
	Sfx.play("open", -12.0)

func _btn(text: String, pos: Vector2, sz: Vector2, cb: Callable, fs := 16) -> Button:
	var b := Button.new()
	b.text = text
	b.position = pos; b.size = sz
	b.add_theme_font_override("font", UI.font("cond"))
	b.add_theme_font_size_override("font_size", fs)
	b.add_theme_color_override("font_color", UI.TEXT)
	b.add_theme_stylebox_override("normal", UI.box(Color(0.16, 0.19, 0.24, 0.95), Color(1, 1, 1, 0.08), 1))
	b.add_theme_stylebox_override("hover", UI.box(Color(0.2, 0.24, 0.3, 0.95), Color(1, 1, 1, 0.2), 1))
	b.add_theme_stylebox_override("pressed", UI.box(Color(0.24, 0.29, 0.36, 1), UI.ALLY, 1))
	b.add_theme_stylebox_override("focus", StyleBoxEmpty.new())
	b.pressed.connect(cb)
	return b

## parte com desenho de um ícone (os renders das armas têm margens vazias de tamanhos diferentes): para todas
## ficarem do mesmo tamanho na loja
static var _used := {}
static func used_rect(t: Texture2D) -> Rect2:
	var id := t.get_rid().get_id()
	if not _used.has(id):
		var im := t.get_image()
		var r := Rect2(Vector2.ZERO, t.get_size())
		if im:
			var ur := im.get_used_rect()
			if ur.size.x > 2 and ur.size.y > 2: r = Rect2(ur)
		_used[id] = r
	return _used[id]

## desenha só a parte com desenho do ícone, centrada em box e sem deformar
static func draw_icon(c, t: Texture2D, box: Rect2, col: Color, align_left := false) -> float:
	var src := used_rect(t)
	var k := minf(box.size.x / src.size.x, box.size.y / src.size.y)
	var d := src.size * k
	var pos := box.position + (box.size - d) * (Vector2(0, 0.5) if align_left else Vector2(0.5, 0.5))
	if c is CanvasItem: c.draw_texture_rect_region(t, Rect2(pos, d), src, col)
	else: c.texture_rect_region(t, Rect2(pos, d), src, col)    # Layers (pintura por camadas)
	return d.x

## Compra ao TOCAR (como o clique do Valorant), não ao largar: cada compra faz o servidor responder e o menu
## refaz as cartas; ao comprar a 2.ª carga depressa, o dedo descia numa carta que já tinha sido trocada e o largar
## caía na nova, que nunca o tinha visto descer -> o toque perdia-se. O realce do toque dura um instante.
static func tappable(c: Control, e: InputEvent) -> bool:
	if not UI.is_tap(e) or not e.pressed: return false
	c.set_meta("down", true); redraw(c)
	c.get_tree().create_timer(0.12).timeout.connect(func():
		if is_instance_valid(c): c.set_meta("down", false); redraw(c))
	return true

## Os cartões não se desenham a si próprios: o Painter pinta-os todos de uma vez, por camadas (fundos numa draw call,
## silhuetas do atlas numa, textos por fonte e tamanho). Desenhados um a um, cada troca de textura ou de fonte partia
## o lote e a loja aberta dava ~250 draw calls. Os nós continuam lá para os toques.
const Layers := preload("res://src/ui/layers.gd")
class Painter extends Control:
	var parts: Array = []
	var L := Layers.new()
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_IGNORE
	func add(c: Control) -> void:
		parts.append(c)
		c.set_meta("painter", self)
	func _draw() -> void:
		L.clear()
		for c in parts:
			if not is_instance_valid(c) or not c.visible: continue
			# o motor arredonda a origem de cada Control ao píxel (gui/common/snap_controls_to_pixels): o mesmo aqui
			L.offset = c.position.round()
			c.paint(L)
		L.offset = Vector2.ZERO
		L.flush(self)

## pede o redesenho a quem pinta o cartão (o Painter da loja ou o próprio cartão fora dela)
static func redraw(c: Control) -> void:
	var p = c.get_meta("painter", null)
	if p != null and is_instance_valid(p): p.queue_redraw()
	else: c.queue_redraw()

## cartão fora da loja (testes): pinta-se sozinho
static func paint_alone(c: Control) -> void:
	if c.has_meta("painter"): return
	var L := Layers.new()
	c.paint(L)
	L.flush(c)

## moldura do painel: fundo escuro com linhas finas em cima e em baixo e o símbolo da marca ao centro do topo
class Frame extends Control:
	func _draw() -> void: BuyMenu.paint_alone(self)
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_IGNORE
	func paint(L) -> void:
		L.rect(Rect2(Vector2.ZERO, size), Color(0.055, 0.07, 0.09, 0.62))
		L.rect(Rect2(0, 0, size.x, 2), Color(1, 1, 1, 0.35))
		L.rect(Rect2(0, size.y - 2, size.x, 2), Color(1, 1, 1, 0.35))
		var c := Vector2(size.x * 0.5, 1)
		var lg := UI.icon("logo")
		if lg: L.texture_rect(lg, Rect2(c - Vector2(13, 13), Vector2(26, 26)))

class Header extends Control:
	func _draw() -> void: BuyMenu.paint_alone(self)
	var text := ""
	var u := 7.0
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_IGNORE
	func paint(L) -> void:
		L.rect(Rect2(Vector2.ZERO, size), HEAD)
		L.string(UI.font("bold"), Vector2(u * 1.2, size.y * 0.5 + u * 1.05), text, HORIZONTAL_ALIGNMENT_LEFT, size.x - u * 2, int(u * 2.7), Color(0.12, 0.14, 0.18))

class ItemCard extends Control:
	func _draw() -> void: BuyMenu.paint_alone(self)
	signal pressed
	signal info
	var w: Dictionary
	var u := 7.0
	var requested := false
	var owned := false
	var afford := true
	var bought := false
	var free := false    # Deathmatch: tudo de graça
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_STOP
	func _process(_d: float) -> void: BuyMenu.redraw(self)
	## canto de baixo à direita: abre os números da arma em vez de comprar (alvo de ~6 u, acima dos 24 px)
	func info_rect() -> Rect2:
		var s := u * 6.0
		return Rect2(size.x - s, size.y - s, s, s)
	func _gui_input(e: InputEvent) -> void:
		if UI.is_tap(e) and e.pressed and info_rect().has_point(e.position):
			accept_event(); info.emit(); return
		if BuyMenu.tappable(self, e): pressed.emit()
	func paint(L) -> void:
		var down: bool = get_meta("down", false)
		var bg := SLATE_OWN if owned else SLATE
		if down: bg = bg.lightened(0.12)
		L.rect(Rect2(Vector2.ZERO, size), bg)
		if bought: L.rect(Rect2(Vector2.ZERO, size), Color(UI.ALLY, 0.5), false, 2.0)
		var a := 1.0 if afford else 0.42      # sem dinheiro: apagado, mas ainda legível ao sol
		var fs := int(u * 2.7)
		L.string(UI.font("body"), Vector2(u * 1.1, u * 3.2), str(w.name), HORIZONTAL_ALIGNMENT_LEFT, size.x - u * 2, fs, Color(UI.TEXT2, a))
		# silhueta branca da arma, centrada e sem deformar
		var t := Icons.get_icon(w.key)
		set_process(t == null or t.get_width() == 0)    # o ícone é desenhado em segundo plano: volta a desenhar quando chegar
		if t and t.get_width() > 0:
			var box := Rect2(size.x * 0.14, u * 3.9, size.x * 0.72, size.y - u * 9.0)
			BuyMenu.draw_icon(L, t, box, Color(1, 1, 1, 0.92 * a))
		var by := size.y - u * 1.6
		var pf := int(u * 3.6)
		if owned:
			L.string(UI.font("bold"), Vector2(0, by), "OWNED", HORIZONTAL_ALIGNMENT_CENTER, size.x, pf, UI.ALLY)
		else:
			var price := "FREE" if int(w.cost) == 0 or free else "\uE001 " + UI.money(int(w.cost))
			L.string(UI.font("cond"), Vector2(0, by), price, HORIZONTAL_ALIGNMENT_CENTER, size.x, pf, Color(UI.TEXT, a))
		var ir := info_rect()
		var ic := ir.get_center() - Vector2(u * 0.4, u * 0.4)
		L.arc(ic, u * 1.45, 0.0, TAU, 20, Color(UI.TEXT2, 0.75), maxf(1.0, u * 0.22), true)
		L.string(UI.font("bold"), ic + Vector2(-u * 1.5, u * 0.75), "i", HORIZONTAL_ALIGNMENT_CENTER, u * 3.0, int(u * 2.2), Color(UI.TEXT2, 0.9))
		if bought: L.string(UI.font("cond"), Vector2(0, u * 3.2), "SELL", HORIZONTAL_ALIGNMENT_RIGHT, size.x - u * 1.1, fs, UI.ENEMY)
		elif requested:
			L.rect(Rect2(Vector2.ZERO, size), Color(UI.GOLD, 0.6), false, 2.0)
			L.string(UI.font("cond"), Vector2(0, u * 3.2), "ASKED", HORIZONTAL_ALIGNMENT_RIGHT, size.x - u * 1.1, fs, UI.GOLD)

class ShieldCard extends Control:
	func _draw() -> void: BuyMenu.paint_alone(self)
	signal pressed
	var kind := "light"
	var u := 7.0
	var cost := 400
	var val := 25
	var armor := 0
	var pool := 0
	var have := false
	var afford := true
	var bought := false
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_STOP
	func _gui_input(e: InputEvent) -> void:
		if BuyMenu.tappable(self, e): pressed.emit()
	func paint(L) -> void:
		var down: bool = get_meta("down", false)
		var bg := SLATE_OWN if have else SLATE
		if down: bg = bg.lightened(0.12)
		L.rect(Rect2(Vector2.ZERO, size), bg)
		if bought: L.rect(Rect2(Vector2.ZERO, size), Color(UI.ALLY, 0.5), false, 2.0)
		var a := 1.0 if (afford or have or bought) else 0.42
		var fs := int(u * 2.6)
		L.string(UI.font("bold"), Vector2(0, u * 3.6), {"light": "LIGHT", "regen": "REGEN", "heavy": "HEAVY"}[kind], HORIZONTAL_ALIGNMENT_CENTER, size.x, fs, Color(UI.TEXT, a))
		var t := UI.icon("checked-shield")
		var s := minf(size.x * 0.42, size.y * 0.36)
		var c := Vector2(size.x * 0.5, size.y * 0.5)
		var col := Color(0.55, 1.0, 0.7, a) if kind == "regen" else Color(1, 1, 1, a)
		if t: L.texture_rect(t, Rect2(c - Vector2(s, s) * 0.5, Vector2(s, s)), col)
		if kind == "regen": L.arc(c, s * 0.68, 0.0, TAU, 40, Color(0.55, 1.0, 0.7, 0.8 * a), maxf(1.5, u * 0.35))
		var by := size.y - u * 1.4
		var pf := int(u * 2.9)
		if have:
			var line := "%d/%d" % [mini(armor, val), val] + (("  +%d" % pool) if kind == "regen" and pool > 0 else "")
			L.string(UI.font("cond"), Vector2(0, by), line, HORIZONTAL_ALIGNMENT_CENTER, size.x, pf, UI.ALLY)
		else:
			L.string(UI.font("cond"), Vector2(0, by), "\uE001 " + UI.money(cost), HORIZONTAL_ALIGNMENT_CENTER, size.x, pf, Color(UI.TEXT, a))

## habilidade: nome, ícone, cargas (pontos) e preço; "FULL" a verde quando cheia; o "−" devolve a última comprada
class AbilCard extends Control:
	func _draw() -> void: BuyMenu.paint_alone(self)
	signal pressed
	signal sold
	var ab: Dictionary
	var slot := "c"
	var col := Color.WHITE
	var u := 7.0
	var n := 0
	var buyable := true
	var afford := true
	var can_sell := false
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_STOP if buyable else Control.MOUSE_FILTER_IGNORE
	func _gui_input(e: InputEvent) -> void:
		var ep = e.get("position")
		if ep == null: ep = Vector2.ZERO
		if BuyMenu.tappable(self, e):
			if can_sell and ep.x > size.x - u * 5: sold.emit()
			else: pressed.emit()
	func paint(L) -> void:
		var down: bool = get_meta("down", false)
		var full := n >= int(ab.get("charges", 1))
		L.rect(Rect2(Vector2.ZERO, size), SLATE.lightened(0.12) if down else SLATE)
		var a := 1.0 if (afford or full or not buyable) else 0.42
		var fs := int(u * 2.4)
		L.string(UI.font("body"), Vector2(u * 1.1, u * 3.0), str(ab.name), HORIZONTAL_ALIGNMENT_LEFT, size.x - u * 2, fs, Color(UI.TEXT2, a))
		var t := UI.icon("ab_" + str(ab.key))
		var s := minf(size.x * 0.34, size.y * 0.36)
		if t: L.texture_rect(t, Rect2(Vector2((size.x - s) * 0.5, size.y * 0.46 - s * 0.5), Vector2(s, s)), Color(1, 1, 1, a))
		var mx := int(ab.get("charges", 1))
		for i in mx:
			L.circle(Vector2(u * 2.0, size.y * 0.42 + (i - (mx - 1) * 0.5) * u * 2.2), u * 0.55, Color(UI.ALLY, a) if i < n else Color(1, 1, 1, 0.2))
		var by := size.y - u * 1.5
		var pf := int(u * 3.0)
		var price := ""
		var pc := Color(UI.TEXT, a)
		if slot == "x": price = "ULTIMATE"; pc = Color(col, 0.9)
		elif full: price = "FULL"; pc = UI.ALLY
		elif not buyable: price = "FREE"; pc = UI.TEXT2
		else: price = "\uE001 " + UI.money(int(ab.cost))
		L.string(UI.font("cond"), Vector2(0, by), price, HORIZONTAL_ALIGNMENT_CENTER, size.x, pf, pc)
		if can_sell:
			L.rect(Rect2(size.x - u * 4.6, u * 0.8, u * 3.8, u * 4.2), Color(UI.ENEMY, 0.3))
			L.string(UI.font("cond"), Vector2(size.x - u * 4.6, u * 4.2), "−", HORIZONTAL_ALIGNMENT_CENTER, u * 3.8, int(u * 3.4), UI.TEXT)

## colega: cor e iniciais do agente, nome, dinheiro e o que tem (escudo, pistola, arma principal)
class MateCard extends Control:
	func _draw() -> void: BuyMenu.paint_alone(self)
	signal pressed
	var m: Dictionary
	var r: Dictionary
	var me := false
	var can_pay := false
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_STOP if m.get("request") != null else Control.MOUSE_FILTER_IGNORE
	func _gui_input(e: InputEvent) -> void:
		if BuyMenu.tappable(self, e): pressed.emit()
	func _process(_d: float) -> void: BuyMenu.redraw(self)
	func paint(L) -> void:
		var u := size.y / 15.5
		var waiting := false
		var ag: Dictionary = Data.agent_by_key.get(str(r.get("agent", "")), {})
		var col := Color(str(ag.get("color", "#8a94a3")))
		var req = m.get("request")
		var bgc := Color(0.36, 0.42, 0.2, 0.85) if me else SLATE
		if req != null and not me: bgc = Color(0.72, 0.13, 0.2, 0.92) if can_pay else Color(0.42, 0.12, 0.16, 0.9)
		if get_meta("down", false): bgc = bgc.lightened(0.15)
		L.rect(Rect2(Vector2.ZERO, size), bgc)
		L.rect(Rect2(Vector2.ZERO, size), Color(1, 1, 1, 0.12), false, 1.0)
		# retrato do agente sobre um quadrado da cor dele (sem retrato: as iniciais)
		var s := size.y * 0.52
		var pr := Rect2(u * 1.0, u * 1.0, s, s)
		L.rect(pr, Color(col, 0.85))
		var pt := Hud.AgentChip.portrait(str(r.get("agent", "")))
		if pt != null:
			L.texture_rect_region(pt, pr, Rect2(Vector2.ZERO, pt.get_size()))
		else:
			var ini := str(ag.get("name", "?")).substr(0, 2).to_upper()
			L.string(UI.font("display"), Vector2(pr.position.x, pr.position.y + s * 0.7), ini, HORIZONTAL_ALIGNMENT_CENTER, s, int(s * 0.5), Color(0.06, 0.07, 0.09))
		var nx := pr.end.x + u * 1.2
		L.string(UI.font("bold"), Vector2(nx, u * 4.8), str(r.get("name", "?")), HORIZONTAL_ALIGNMENT_LEFT, size.x - nx - u, int(u * 3.4), UI.TEXT)
		L.string(UI.font("cond"), Vector2(nx, u * 8.6), "\uE001 " + UI.money(int(m.get("credits", 0))), HORIZONTAL_ALIGNMENT_LEFT, size.x - nx - u, int(u * 3.8), UI.GOLD)
		# pedido de arma: "quer a Phantom" e o preço (toque para pagar) em vez do que tem
		if req != null:
			var w: Dictionary = Data.weapon_by_key.get(str(req), {})
			var line := ("Asking for " if me else "Wants ") + str(w.get("name", "?"))
			L.string(UI.font("bold"), Vector2(u, u * 12.0), line, HORIZONTAL_ALIGNMENT_LEFT, size.x - u * 2, int(u * 2.7), UI.GOLD if me else UI.TEXT)
			var act := "Tap to cancel" if me else ("Tap to buy  \uE001 " + UI.money(int(w.get("cost", 0))) if can_pay else "Not enough \uE001")
			L.string(UI.font("cond"), Vector2(u, u * 14.7), act, HORIZONTAL_ALIGNMENT_LEFT, size.x - u * 2, int(u * 2.5), UI.TEXT2 if me else UI.TEXT)
			set_process(false)
			return
		# o que tem
		var iy := size.y - u * 4.2
		var ix := u * 1.0
		if int(m.get("armor", 0)) > 0:
			var t := UI.icon("checked-shield")
			if t: L.texture_rect(t, Rect2(ix, iy, u * 3.2, u * 3.2), Color(1, 1, 1, 0.85))
			ix += u * 4.4
		var inv: Array = m.get("inv", [])
		for slot in [1, 0]:
			if slot >= inv.size(): continue
			var id := int(inv[slot])
			if id <= 0 or id >= Data.weapons.size(): continue
			var t := Icons.get_icon(str(Data.weapons[id].key))
			if t == null or t.get_width() == 0:
				waiting = true
				continue
			var h := u * 3.2
			var wd := BuyMenu.draw_icon(L, t, Rect2(ix, iy, minf(h * 4.0, size.x - ix - u), h), Color(1, 1, 1, 0.85), true)
			ix += wd + u * 1.6
		set_process(waiting)

## Números da arma, como o painel de detalhes da loja do Valorant: dano à cabeça, corpo e pernas por distância,
## cadência, carregador, recarga, tempo de sacar, velocidade a correr e penetração. Toque em qualquer sítio fecha.
class WeaponStats extends Control:
	signal closed
	var w: Dictionary
	var u := 7.0
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_STOP
	func _gui_input(e: InputEvent) -> void:
		if UI.is_tap(e) and e.pressed: accept_event(); closed.emit()
	static func bands(dmg: Array) -> Array:
		var out := []
		for i in dmg.size():
			var a := int(dmg[i][0])
			var lbl := "ALL RANGES" if dmg.size() == 1 else "%d m+" % a if i == dmg.size() - 1 else "%d-%d m" % [a, int(dmg[i + 1][0])]
			out.append([lbl, int(dmg[i][1]), int(dmg[i][2]), int(dmg[i][3])])
		return out
	func _draw() -> void:
		draw_rect(Rect2(Vector2.ZERO, size), Color(0.02, 0.025, 0.035, 0.72))
		var bw := minf(size.x * 0.62, u * 120.0)
		var B := Rect2((size.x - bw) * 0.5, u * 8.0, bw, size.y - u * 16.0)
		draw_rect(B, Color(0.075, 0.09, 0.115, 1.0))
		draw_rect(Rect2(B.position, Vector2(B.size.x, 2)), Color(1, 1, 1, 0.4))
		var x := B.position.x + u * 4; var y := B.position.y + u * 9
		var cw := B.size.x - u * 8
		var pel := int(w.get("pellets", 1))
		draw_string(UI.font("display"), Vector2(x, y), str(w.name).to_upper(), HORIZONTAL_ALIGNMENT_LEFT, cw * 0.6, int(u * 6), UI.TEXT)
		var price := "FREE" if int(w.cost) == 0 else "\uE001 " + UI.money(int(w.cost))
		draw_string(UI.font("cond"), Vector2(x, y), price, HORIZONTAL_ALIGNMENT_RIGHT, cw, int(u * 4.4), UI.GOLD)
		var t := Icons.get_icon(w.key)
		if t and t.get_width() > 0:
			BuyMenu.draw_icon(self, t, Rect2(x, y + u * 2, cw * 0.42, u * 13), Color(1, 1, 1, 0.9), true)
		# linhas de números (à direita da silhueta)
		var pen := str(w.get("pen", "none")).capitalize()
		var rows := [
			["FIRE RATE", "%s / s" % _num(float(w.rps))],
			["MAGAZINE", "%d  (%d reserve)" % [int(w.mag), int(w.get("reserve", 0))] if int(w.mag) > 0 else "-"],
			["RELOAD", "%s s" % _num(float(w.get("reloadS", 0)))],
			["EQUIP", "%s s" % _num(float(w.get("equipS", 0)))],
			["RUN SPEED", "%s m/s" % _num(float(w.get("speed", 0)))],
			["WALL PENETRATION", pen],
		]
		var rx := x + cw * 0.46; var ry := y + u * 5
		var fs := int(u * 2.9)
		for r in rows:
			draw_string(UI.font("cond"), Vector2(rx, ry), r[0], HORIZONTAL_ALIGNMENT_LEFT, cw * 0.3, fs, UI.TEXT2)
			draw_string(UI.font("bold"), Vector2(rx, ry), r[1], HORIZONTAL_ALIGNMENT_RIGHT, cw * 0.54, fs, UI.TEXT)
			ry += u * 4.2
		# tabela de dano por distância
		var ty := maxf(ry, y + u * 17) + u * 3
		draw_string(UI.font("cond"), Vector2(x, ty), "DAMAGE" + ("  (per pellet, %d pellets)" % pel if pel > 1 else ""), HORIZONTAL_ALIGNMENT_LEFT, cw, int(u * 3.1), UI.TEXT2)
		ty += u * 2
		var bl := bands(w.dmg)
		var colw := (cw - cw * 0.22) / maxf(2.0, bl.size())
		var heads := ["HEAD", "BODY", "LEGS"]
		var rh := u * 4.6
		for i in bl.size():
			var cx := x + cw * 0.22 + i * colw
			draw_rect(Rect2(cx + u * 0.3, ty, colw - u * 0.6, rh), Color(1, 1, 1, 0.08))
			draw_string(UI.font("cond"), Vector2(cx, ty + rh * 0.72), bl[i][0], HORIZONTAL_ALIGNMENT_CENTER, colw, fs, UI.TEXT2)
		for j in 3:
			var yy := ty + rh * (j + 1) + u * 0.6 * (j + 1)
			draw_rect(Rect2(x, yy, cw, rh), Color(1, 1, 1, 0.035 if j % 2 == 0 else 0.0))
			draw_string(UI.font("cond"), Vector2(x + u, yy + rh * 0.72), heads[j], HORIZONTAL_ALIGNMENT_LEFT, cw * 0.2, fs, UI.TEXT2)
			for i in bl.size():
				var v: int = bl[i][j + 1]
				var col := UI.ENEMY if (j == 0 and v >= 150) else UI.TEXT
				draw_string(UI.font("bold"), Vector2(x + cw * 0.22 + i * colw, yy + rh * 0.72), str(v), HORIZONTAL_ALIGNMENT_CENTER, colw, int(u * 3.2), col)
		draw_string(UI.font("body"), Vector2(B.position.x, B.end.y - u * 2.5), "Tap anywhere to close", HORIZONTAL_ALIGNMENT_CENTER, B.size.x, int(u * 2.5), UI.TEXT2)
	static func _num(v: float) -> String:
		return str(int(v)) if is_equal_approx(v, roundf(v)) else ("%.2f" % v).rstrip("0")
