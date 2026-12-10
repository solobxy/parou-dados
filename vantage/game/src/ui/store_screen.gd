class_name StoreScreen
extends Control
## Loja: pacote em destaque (muda à segunda-feira) e 4 ofertas diárias iguais para todos, como no Valorant.

var data := {}
var t_recv := 0.0
var banner: BundleStage
var offers: Array = []
var feat_l: Label
var feat_t: Label
var daily_t: Label
var buy_btn: Button
var dialog: Control
var sel_b := 0          # pacote escolhido quando há vários à venda (separadores por cima do palco)
var preview := {}       # oferta diária aberta no palco grande (comprada ou não), como no Valorant; {} = destaque
var pending: Array = []  # itens novos da compra em curso: mostrados um a um depois de o servidor confirmar
var market_open := false   # o painel do After Hours fica aberto quando a montra se reconstrói (virar uma carta)
var market_t: Label
var market_dealt := false  # as cartas já entraram (a dar) uma vez: ao reconstruir depois de virar não voltam a entrar
## cartas a virar: índice -> {"t0": ms do toque, "rev": ms em que o servidor revelou (-1 à espera), "snd": já soou}
## (a carta é refeita quando chega a resposta; a animação continua pelo relógio, sem saltos)
var flips := {}

func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	Net.message.connect(_on_msg)
	var load_l := UI.caps("Loading store…", 15, UI.TEXT3)
	load_l.name = "loading"
	load_l.position = Vector2(60, 110)
	add_child(load_l)

func _exit_tree() -> void:
	if Net.message.is_connected(_on_msg): Net.message.disconnect(_on_msg)

func _on_msg(m: Dictionary) -> void:
	match m.get("t", ""):
		"store":
			data = m; t_recv = Time.get_ticks_msec() / 1000.0
			var mk = m.get("market")
			if mk is Dictionary:
				for it in mk.get("items", []):
					var fi := int(it.get("i", -1))
					if flips.has(fi) and it.get("revealed", false) and int(flips[fi].rev) < 0: flips[fi].rev = Motion.now_ms()
			# a oferta aberta continua aberta (ex.: depois de a comprar passa a «OWNED»), se ainda estiver à venda
			if not preview.is_empty():
				var still := (data.get("daily", []) as Array).filter(func(o): return str(o.id) == str(preview.id))
				preview = still[0] if not still.is_empty() else {}
			_build()
		"purchase":
			if m.get("ok", false):
				Sfx.play("purchase", -4.0)
				Net.send_json({"t": "store"})
				if not pending.is_empty():
					# como no Valorant: «IN PROGRESS…» e depois cada item em grande, com EQUIP / CONTINUE
					var rv := PurchaseReveal.new()
					rv.items = pending
					add_child(rv)
			else:
				Sfx.play("deny", -6.0)
				_toast(str(m.get("why", "Purchase failed")))
			pending = []

var _req_t := 0.0

func _process(d: float) -> void:
	if data.is_empty():
		_req_t -= d
		if _req_t <= 0.0 and Net.state == "online":
			_req_t = 2.0
			Net.send_json({"t": "store"})
		return
	var el := Time.get_ticks_msec() / 1000.0 - t_recv
	if feat_t and data.get("featured") is Dictionary: feat_t.text = _left(float(_bundles()[sel_b].endsIn) - el)
	if daily_t: daily_t.text = _left(float(data.dailyEndsIn) - el)
	if market_t and is_instance_valid(market_t) and data.get("market") is Dictionary: market_t.text = _left(float(data.market.endsIn) - el)

func _left(s: float) -> String:
	s = maxf(0.0, s)
	var d := int(s) / 86400
	var h := (int(s) % 86400) / 3600
	var m := (int(s) % 3600) / 60
	if d > 0: return "%dD %02dH %02dM" % [d, h, m]
	return "%02d:%02d:%02d" % [h, m, int(s) % 60]

## pacotes à venda: a lista nova (vários ao mesmo tempo) ou só o destaque (servidor antigo)
func _bundles() -> Array:
	var out := []
	for b in data.get("bundles", []):
		if b is Dictionary and Data.collections.has(str(b.get("col", ""))): out.append(b)
	if out.is_empty() and data.get("featured") is Dictionary: out.append(data.featured)
	sel_b = clampi(sel_b, 0, maxi(0, out.size() - 1))
	return out

## preço do resto do pacote para quem já tem parte (igual ao servidor: desconta o que já tem; a faca grátis não conta)
static func bundle_price(f: Dictionary, owned: Array) -> int:
	var items: Array = f.items
	var has_knife := false; var has_gun := false
	for it in items:
		if str(it.weapon) == "edge": has_knife = true
		else: has_gun = true
	var knife_free := has_knife and has_gun
	var base := 0; var paid := 0
	for it in items:
		if knife_free and str(it.weapon) == "edge": continue
		base += int(it.price)
		if owned.has(it.id): paid += int(it.price)
	if not knife_free: base = int(f.full)
	return maxi(0, roundi((float(f.price) - float(paid) * float(f.price) / maxf(1.0, base)) / 5.0) * 5)

func _build() -> void:
	for c in get_children(): c.queue_free()
	offers.clear()
	var vs := get_viewport_rect().size
	var owned: Array = data.get("owned", [])
	# sem skins à venda (v25.1 não tem nenhuma) ou com uma coleção que já não existe nos dados: loja vazia, sem falhar
	if not (data.get("featured") is Dictionary) or not Data.collections.has(str(data.featured.get("col", ""))):
		var empty := UI.label("STORE", "display", 48, UI.TEXT)
		empty.position = Vector2(60, 76.0 if vs.y < 640.0 else 84.0)
		add_child(empty)
		var msg := UI.caps("No skins for sale right now.", 15, UI.TEXT3)
		msg.position = Vector2(64, (76.0 if vs.y < 640.0 else 84.0) + 66.0)
		add_child(msg)
		feat_t = null; daily_t = null
		return
	var bl := _bundles()
	var f: Dictionary = bl[sel_b]
	# acessórios (sprays e gun buddies): separador dourado na fila dos pacotes, abre a página por cima da loja
	var acc := Accessories.tab("ACCESSORIES", false, func(): open_accessories(), UI.GOLD)
	acc.custom_minimum_size = Vector2(160, 30)
	add_child(acc)
	var is_offer := not preview.is_empty() and Data.collections.has(str(preview.get("col", "")))
	if is_offer:
		# oferta diária no palco: o mesmo palco e a mesma faixa do destaque, com essa skin sozinha
		f = {"col": preview.col, "items": [preview], "price": int(preview.price), "full": int(preview.price), "endsIn": f.get("endsIn", 0)}
	var col: Dictionary = Data.collections[f.col]
	var tier_c := Data.tier_color(col.tier)
	var top := 92.0
	var right_w := clampf(vs.x * 0.27, 300.0, 400.0)
	var left_w := vs.x - right_w - 60.0 - 76.0
	# ---------------- destaque
	if is_offer:
		var back := Button.new()
		back.text = "◀  FEATURED"
		back.focus_mode = Control.FOCUS_NONE
		back.add_theme_font_override("font", UI.font("cond"))
		back.add_theme_font_size_override("font_size", 15)
		back.add_theme_stylebox_override("normal", UI.box(Color(1, 1, 1, 0.06), Color(1, 1, 1, 0.3), 1))
		back.add_theme_stylebox_override("hover", UI.box(Color(1, 1, 1, 0.12), Color(1, 1, 1, 0.5), 1))
		back.add_theme_stylebox_override("pressed", UI.box(Color(1, 1, 1, 0.18), UI.TEXT, 1))
		back.custom_minimum_size = Vector2(0, 30)
		back.position = Vector2(56, top - 8)
		back.pressed.connect(func():
			preview = {}
			Sfx.play("tap", -10.0)
			_build())
		add_child(back)
		var head := UI.caps("Daily offer  ·  " + str(col.name) + " " + str(Data.weapon_by_key[preview.weapon].name), 15, UI.TEXT2)
		head.position = Vector2(200, top)
		add_child(head)
	elif bl.size() <= 1:
		var head := UI.caps("Featured  ·  " + str(col.name), 15, UI.TEXT2)
		head.position = Vector2(60, top)
		add_child(head)
	else:
		# vários pacotes: um separador por pacote, com a cor do escalão
		var tabs := HBoxContainer.new()
		tabs.add_theme_constant_override("separation", 6)
		tabs.position = Vector2(56, top - 8)
		add_child(tabs)
		for i in bl.size():
			var bc: Dictionary = Data.collections[bl[i].col]
			var tb := Button.new()
			tb.text = str(bc.name).to_upper()
			tb.focus_mode = Control.FOCUS_NONE
			tb.add_theme_font_override("font", UI.font("cond"))
			tb.add_theme_font_size_override("font_size", 15)
			var on := i == sel_b
			var tcol := Data.tier_color(bc.tier)
			tb.add_theme_stylebox_override("normal", UI.box(Color(tcol, 0.22 if on else 0.06), Color(tcol, 0.9 if on else 0.35), 1))
			tb.add_theme_stylebox_override("hover", UI.box(Color(tcol, 0.16), Color(tcol, 0.7), 1))
			tb.add_theme_stylebox_override("pressed", UI.box(Color(tcol, 0.3), tcol, 1))
			for st in ["font_color", "font_hover_color", "font_pressed_color"]: tb.add_theme_color_override(st, UI.TEXT if on else UI.TEXT2)
			tb.custom_minimum_size = Vector2(0, 30)
			var idx := i
			tb.pressed.connect(func():
				if sel_b != idx or not preview.is_empty():
					sel_b = idx
					preview = {}
					Sfx.play("tap", -10.0)
					_build())
			tabs.add_child(tb)
	var hb := HBoxContainer.new()
	var endl := UI.caps("Ends in", 14, UI.TEXT3)
	feat_t = UI.label("", "cond", 15, UI.TEXT2)
	hb.add_child(endl); hb.add_child(feat_t)
	hb.add_theme_constant_override("separation", 8)
	hb.position = Vector2(60 + left_w - 200, top - 2); hb.size = Vector2(200, 20)
	hb.alignment = BoxContainer.ALIGNMENT_END
	add_child(hb)
	acc.position = Vector2(60 + left_w - 200 - 176, top - 8)   # à esquerda do «Ends in», na fila dos separadores
	var total_h := vs.y - top - 26 - 36
	# a faixa de miniaturas só faz sentido num pacote; com uma skin sozinha o palco fica com esse espaço
	var thumbs_h := 80.0 if (f.items as Array).size() > 1 else 0.0
	var info_h := 104.0
	var bh := total_h - info_h - thumbs_h - (16 if thumbs_h > 0.0 else 0)
	var frame := BannerFrame.new()
	frame.tier_c = tier_c
	frame.position = Vector2(60, top + 26); frame.size = Vector2(left_w, bh)
	add_child(frame)
	banner = BundleStage.new()
	banner.position = Vector2.ZERO; banner.size = frame.size
	frame.add_child(banner)
	banner.show_bundle(f.items, tier_c)
	# faixa de informação por baixo do palco (texto sobre fundo liso: contraste garantido)
	var info := InfoStrip.new()
	info.tier_c = tier_c
	info.position = Vector2(60, top + 26 + bh); info.size = Vector2(left_w, info_h)
	add_child(info)
	var tier_l := UI.caps(UI.tier_glyph(col.tier) + str(Data.skins.tiers[col.tier].name) + " edition", 13, tier_c)
	tier_l.position = Vector2(24, 14)
	info.add_child(tier_l)
	# o título encolhe para caber antes do preço riscado e do botão (nunca se sobrepõem)
	var text_w := left_w - 24.0 - 220.0 - 150.0 - 24.0
	var tfs := UI.fit_size(UI.font("display"), str(col.name).to_upper(), text_w, 44, 24)
	feat_l = UI.label(str(col.name).to_upper(), "display", tfs, UI.TEXT)
	feat_l.position = Vector2(22, 26 + (44 - tfs) * 0.6)
	info.add_child(feat_l)
	var desc := UI.label(str(col.desc), "medium", 14, UI.TEXT2)
	desc.position = Vector2(24, 76); desc.size = Vector2(text_w, 22)
	desc.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	desc.clip_text = true
	info.add_child(desc)
	var n_owned := 0
	for it in f.items: if owned.has(it.id): n_owned += 1
	var all_owned: bool = n_owned == f.items.size()
	var price := bundle_price(f, owned)
	var what := ("bundle:" + str(f.col)) if data.has("bundles") and not (data.bundles as Array).is_empty() else "bundle"
	var title := str(col.name) + (" bundle" if f.items.size() > 1 else "")
	if is_offer:
		what = str(preview.id)
		title = str(col.name) + " " + str(Data.weapon_by_key[preview.weapon].name)
	buy_btn = W.btn("OWNED" if all_owned else "\uE000 " + UI.money(price), Vector2(220, 56), not all_owned, func(): _confirm(what, title, price, f.items))
	buy_btn.disabled = all_owned
	buy_btn.position = Vector2(left_w - 24 - 220, (info_h - 56) / 2.0)
	info.add_child(buy_btn)
	if n_owned == 0 and price < int(f.full):   # só há desconto num pacote de 2+ itens
		var full := UI.label("\uE000 " + UI.money(int(f.full)), "cond", 16, UI.TEXT3, HORIZONTAL_ALIGNMENT_RIGHT)
		full.position = Vector2(left_w - 24 - 220 - 132, info_h / 2.0 - 12); full.size = Vector2(120, 22)
		info.add_child(full)
		var strike := ColorRect.new(); strike.color = UI.TEXT3
		strike.position = Vector2(left_w - 24 - 220 - 74, info_h / 2.0); strike.size = Vector2(62, 1)
		info.add_child(strike)
		var save := UI.caps("Bundle −%d%%" % roundi((1.0 - float(f.price) / maxf(1.0, float(f.full))) * 100.0), 15, UI.ALLY)
		save.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		save.position = Vector2(left_w - 24 - 220 - 132, info_h / 2.0 + 10); save.size = Vector2(120, 18)
		info.add_child(save)
	# itens do pacote com preço individual (toque = rodar essa arma no palco)
	var n: int = f.items.size() if thumbs_h > 0.0 else 0
	var tw_: float = (left_w - 8.0 * (n - 1)) / maxi(1, n)
	for i in n:
		var it: Dictionary = f.items[i]
		var th := Thumb.new()
		th.item = it; th.owned = owned.has(it.id); th.tier_c = tier_c
		th.position = Vector2(60 + i * (tw_ + 8.0), top + 26 + bh + info_h + 16); th.size = Vector2(tw_, thumbs_h)
		var idx: int = i
		th.pressed.connect(func(): banner.focus_id(str(f.items[idx].id)))
		add_child(th)
	bh = total_h
	# ---------------- ofertas diárias
	var rx := vs.x - right_w - 60.0
	var oh := UI.caps("Your daily offers", 15, UI.TEXT2)
	oh.position = Vector2(rx, top)
	add_child(oh)
	daily_t = UI.label("", "cond", 15, UI.TEXT2, HORIZONTAL_ALIGNMENT_RIGHT)
	daily_t.position = Vector2(rx + right_w - 140, top - 2); daily_t.size = Vector2(140, 20)
	add_child(daily_t)
	var gap := 12.0
	# com o After Hours, as 4 ofertas encolhem para o botão caber por baixo (antes tapava a 4.ª oferta)
	var mk_h := 40.0 if data.get("market") is Dictionary else 0.0
	var avail := bh - (mk_h + gap if mk_h > 0.0 else 0.0)
	var ch := (avail - gap * 3) / 4.0
	for i in data.daily.size():
		var s: Dictionary = data.daily[i]
		var oc := OfferCard.new()
		oc.item = s; oc.owned = owned.has(s.id); oc.selected = is_offer and str(preview.id) == str(s.id)
		oc.position = Vector2(rx, top + 26 + i * (ch + gap)); oc.size = Vector2(right_w, ch)
		# tocar numa oferta (comprada ou não) mostra-a no palco grande; comprar é no botão de baixo, como no Valorant
		oc.pressed.connect(func():
			preview = {} if (is_offer and str(preview.id) == str(s.id)) else s
			Sfx.play("tap", -10.0)
			_build())
		add_child(oc)
		offers.append(oc)
		oc.modulate.a = 0.0
		var tw := oc.create_tween()
		tw.tween_interval(0.04 * i)
		tw.tween_property(oc, "modulate:a", 1.0, 0.2)
	# ---------------- After Hours (evento): botão por baixo das ofertas diárias
	market_t = null
	if data.get("market") is Dictionary:
		var mk: Dictionary = data.market
		var mb := MarketButton.new()
		mb.title = str(mk.get("name", "After Hours")).to_upper()
		mb.hidden_n = (mk.items as Array).filter(func(x): return not x.revealed).size()
		mb.position = Vector2(rx, top + 26 + avail + gap); mb.size = Vector2(right_w, mk_h)
		mb.pressed.connect(func():
			market_open = true
			Sfx.play("tap", -10.0)
			_market())
		add_child(mb)
		if market_open: _market()

## Loja › ACCESSORIES: sprays e gun buddies (Prism)
func open_accessories() -> void:
	add_child(Accessories.StorePage.new())

## After Hours: 6 cartas viradas para baixo; tocar vira (o servidor guarda), tocar numa virada abre a compra
func _market() -> void:
	var mk: Dictionary = data.get("market", {})
	if mk.is_empty(): market_open = false; return
	var vs := get_viewport_rect().size
	var ov := Control.new()
	ov.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(ov)
	var bg := MarketBack.new()
	bg.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	ov.add_child(bg)
	var top := 84.0
	var t := UI.label(str(mk.get("name", "After Hours")).to_upper(), "display", 48, UI.TEXT)
	t.position = Vector2(60, top); ov.add_child(t)
	var sub := UI.caps("6 offers, only for you  ·  flip to see the price  ·  ends in", 14, UI.TEXT2)
	sub.position = Vector2(64, top + 60); ov.add_child(sub)
	market_t = UI.label("", "cond", 16, Color("ff7ab4"))
	market_t.position = Vector2(64 + sub.get_minimum_size().x + 10, top + 58); ov.add_child(market_t)
	var first := not market_dealt
	if first:
		Motion.enter(t, 0.0, Vector2(-16, 0))
		Motion.enter(sub, 0.05, Vector2(-16, 0))
		Motion.enter(market_t, 0.05, Vector2(-16, 0))
		bg.modulate.a = 0.0
		Motion.tw(bg, "in").tween_property(bg, "modulate:a", 1.0, 0.2).set_ease(Tween.EASE_OUT)
		Sfx.play("whoosh", -8.0)
	var close := W.btn("CLOSE", Vector2(150, 44), false, func():
		market_open = false
		market_dealt = false
		market_t = null
		Sfx.play("back", -8.0)
		Motion.leave(ov, Vector2(0, 10), 0.16))
	close.position = Vector2(vs.x - 60 - 150, top + 6); ov.add_child(close)
	var owned: Array = data.get("owned", [])
	var items: Array = mk.items
	var cols := 3
	var gx := 18.0
	var area := Rect2(60, top + 100, vs.x - 120, vs.y - top - 100 - 30)
	var cw := (area.size.x - gx * (cols - 1)) / cols
	var rows := int(ceil(items.size() / float(cols)))
	var chh := (area.size.y - gx * (rows - 1)) / rows
	for i in items.size():
		var it: Dictionary = items[i]
		var c := MarketCard.new()
		c.item = it; c.owned = it.get("revealed", false) and owned.has(str(it.get("id", "")))
		c.store = self
		c.position = area.position + Vector2((i % cols) * (cw + gx), (i / cols) * (chh + gx)); c.size = Vector2(cw, chh)
		c.set_meta("press_silent", true)   # virar tem o seu próprio som
		c.pressed.connect(func():
			if not it.get("revealed", false):
				if flips.has(int(it.i)): return
				flips[int(it.i)] = {"t0": Motion.now_ms(), "rev": -1, "snd": false}
				Sfx.play("flip", -4.0)
				Net.send_json({"t": "reveal", "i": int(it.i)})
			elif not c.owned:
				_confirm("market:" + str(it.id), str(Data.collections[it.col].name) + " " + str(Data.weapon_by_key[it.weapon].name), int(it.price), [it]))
		ov.add_child(c)
		# 1.ª vez: as cartas são dadas uma a uma (40 ms entre elas), de baixo e a crescer
		if first: Motion.enter(c, 0.08 + Motion.STAGGER * i, Vector2(0, 26), 0.28)
	market_dealt = true

func _confirm(what: String, title: String, price: int, items: Array) -> void:
	if dialog: dialog.queue_free()
	var prism := int(Net.profile.get("prism", 0))
	dialog = Control.new()
	dialog.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(dialog)
	var dim := ColorRect.new()
	dim.color = Color(0, 0, 0, 0.72)
	dim.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	dim.gui_input.connect(func(e): if e is InputEventMouseButton and e.pressed: dialog.queue_free())
	dialog.add_child(dim)
	var vs := get_viewport_rect().size
	var box := PanelContainer.new()
	box.add_theme_stylebox_override("panel", UI.box(UI.PANEL, UI.LINE, 1))
	box.size = Vector2(560, 0)
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 14)
	box.add_child(v)
	var m := MarginContainer.new()
	for side in ["left", "right", "top", "bottom"]: m.add_theme_constant_override("margin_" + side, 28)
	box.remove_child(v); box.add_child(m); m.add_child(v)
	v.add_child(UI.caps("Confirm purchase", 15, UI.TEXT3))
	v.add_child(UI.label(title.to_upper(), "display", 34, UI.TEXT))
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 6)
	for it in items.slice(0, 6):
		var tr := TextureRect.new()
		tr.texture = Icons.get_icon(it.weapon, it.id, false, Vector2i(200, 80))
		tr.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		tr.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		tr.custom_minimum_size = Vector2(80, 40)
		row.add_child(tr)
	v.add_child(row)
	var after := prism - price
	var bal := UI.label("Balance  \uE000 %s   →   \uE000 %s" % [UI.money(prism), UI.money(maxi(after, 0))], "cond", 17, UI.TEXT2 if after >= 0 else UI.ENEMY)
	v.add_child(bal)
	if after < 0:
		v.add_child(UI.label("You need \uE000 %s more. Prism is earned by playing matches." % UI.money(-after), "medium", 15, UI.ENEMY))
	var btns := HBoxContainer.new()
	btns.add_theme_constant_override("separation", 12)
	btns.alignment = BoxContainer.ALIGNMENT_END
	btns.add_child(W.btn("CANCEL", Vector2(150, 52), false, func(): dialog.queue_free()))
	var ok := W.btn("BUY  \uE000 " + UI.money(price), Vector2(220, 52), true, func():
		var have: Array = Net.profile.get("owned", [])
		pending = items.filter(func(it): return not have.has(it.id))
		Net.send_json({"t": "purchase", "what": what})
		dialog.queue_free())
	ok.disabled = after < 0
	btns.add_child(ok)
	v.add_child(btns)
	dialog.add_child(box)
	await get_tree().process_frame
	box.position = (vs - box.size) / 2.0
	box.pivot_offset = box.size / 2.0
	box.scale = Vector2(0.96, 0.96); box.modulate.a = 0.0
	var tw := box.create_tween().set_parallel()
	tw.tween_property(box, "scale", Vector2.ONE, 0.18).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_CUBIC)
	tw.tween_property(box, "modulate:a", 1.0, 0.15)

func _toast(text: String) -> void:
	Menu.toast(self, text)

# ==================================================================== componentes
## Depois de comprar (como no Valorant): «IN PROGRESS…» com pontos a rodar, depois cada item novo em 3D,
## a faixa de todos os itens em baixo (com visto nos já vistos) e EQUIP / CONTINUE à direita.
class PurchaseReveal extends Control:
	var items: Array = []
	var i := 0
	var t := 0.0
	var phase := "progress"
	var seen := {}
	var stage: BundleStage
	var name_l: Label
	var tier_l: Label
	var count_l: Label
	var equip_b: Button
	var next_b: Button
	var strip: HBoxContainer
	var prog_l: Label
	func _ready() -> void:
		set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		mouse_filter = Control.MOUSE_FILTER_STOP
		Net.message.connect(_on_msg)
		prog_l = UI.label("IN PROGRESS…", "display", 30, UI.TEXT, HORIZONTAL_ALIGNMENT_CENTER)
		add_child(prog_l)
	func _exit_tree() -> void:
		if Net.message.is_connected(_on_msg): Net.message.disconnect(_on_msg)
	func _on_msg(m: Dictionary) -> void:
		if m.get("t", "") == "equip" and phase == "reveal": _refresh()
	func _process(d: float) -> void:
		t += d
		var vs := get_viewport_rect().size
		if phase == "progress":
			prog_l.position = Vector2(0, vs.y * 0.5 + 34); prog_l.size = Vector2(vs.x, 40)
			if t > 1.1: _start()
		queue_redraw()
	func _draw() -> void:
		var vs := get_viewport_rect().size
		draw_rect(Rect2(Vector2.ZERO, vs), Color(0.035, 0.05, 0.1, 1.0))
		if phase == "progress":
			var c := Vector2(vs.x * 0.5, vs.y * 0.5 - 14)
			for k in 10:   # 10 pontos em círculo, um mais aceso a rodar
				var a := TAU * k / 10.0 - PI * 0.5
				var lit := fposmod(t * 10.0 - k, 10.0)
				draw_circle(c + Vector2(cos(a), sin(a)) * 22.0, 3.2, Color(1, 1, 1, clampf(1.0 - lit / 6.0, 0.15, 1.0)))
		elif not items.is_empty():
			var col: Dictionary = Data.collections[items[i].col]
			var tc := Data.tier_color(col.tier)
			# brilho da cor do escalão por trás do item
			for r in 24:
				draw_circle(Vector2(vs.x * 0.5, vs.y * 0.46), vs.y * (0.62 - r * 0.022), Color(tc, 0.009))
	func _start() -> void:
		phase = "reveal"
		prog_l.queue_free()
		var vs := get_viewport_rect().size
		var short := vs.y < 640.0
		stage = BundleStage.new()
		stage.position = Vector2(vs.x * 0.12, 70); stage.size = Vector2(vs.x * 0.76, vs.y - (220.0 if not short else 180.0))
		add_child(stage)
		tier_l = UI.caps("", 14, UI.TEXT3)
		tier_l.position = Vector2(40, 30)
		add_child(tier_l)
		name_l = UI.label("", "display", 40 if short else 52, UI.TEXT)
		name_l.position = Vector2(38, 48)
		add_child(name_l)
		count_l = UI.caps("", 14, UI.TEXT3)
		count_l.position = Vector2(vs.x - 140, 34); count_l.size = Vector2(100, 20)
		count_l.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		add_child(count_l)
		strip = HBoxContainer.new()
		strip.add_theme_constant_override("separation", 10)
		strip.alignment = BoxContainer.ALIGNMENT_CENTER
		var th := 64.0 if short else 80.0
		strip.position = Vector2(40, vs.y - th - 24); strip.size = Vector2(vs.x - 80 - 260, th)
		add_child(strip)
		strip.visible = items.size() > 1
		for k in items.size():
			var tb := RevealThumb.new()
			tb.item = items[k]; tb.idx = k; tb.owner_ = self
			tb.custom_minimum_size = Vector2(th * 2.2, th)
			strip.add_child(tb)
		var bx := vs.x - 260.0
		equip_b = W.btn("EQUIP", Vector2(220, 56), true, func():
			var it: Dictionary = items[i]
			Net.send_json({"t": "equip", "weapon": it.weapon, "skin": it.id}))
		equip_b.position = Vector2(bx, vs.y - (th + 24) - 72 - 64)
		add_child(equip_b)
		next_b = W.btn("CONTINUE", Vector2(220, 52), false, func(): _next())
		next_b.position = Vector2(bx, vs.y - (th + 24) - 64 + 4)
		add_child(next_b)
		_show(0)
	func _show(k: int) -> void:
		i = k
		seen[i] = true
		var it: Dictionary = items[i]
		var col: Dictionary = Data.collections[it.col]
		var tc := Data.tier_color(col.tier)
		stage.show_bundle([it], tc)   # sem rodar à volta: de frente balança devagar (de ponta parecia pequena)
		tier_l.text = UI.tier_glyph(col.tier) + str(Data.skins.tiers[col.tier].name).to_upper()
		tier_l.add_theme_color_override("font_color", tc)
		name_l.text = (str(col.name) + " " + Data.skin_weapon_name(str(col.key) + ":" + str(it.weapon))).to_upper()
		count_l.text = "%d / %d" % [i + 1, items.size()] if items.size() > 1 else ""
		Sfx.play("confirm", -8.0)
		_refresh()
	func _refresh() -> void:
		var it: Dictionary = items[i]
		var on := str(Net.profile.get("equipped", {}).get(it.weapon, "")) == str(it.id)
		equip_b.text = "EQUIPPED" if on else "EQUIP"
		equip_b.disabled = on
		next_b.text = "CONTINUE" if i < items.size() - 1 else "DONE"
		for c in strip.get_children(): c.queue_redraw()
	func _next() -> void:
		if i < items.size() - 1: _show(i + 1)
		else:
			var tw := create_tween()
			tw.tween_property(self, "modulate:a", 0.0, 0.18)
			tw.tween_callback(queue_free)

class RevealThumb extends Control:
	var item := {}
	var idx := 0
	var owner_: PurchaseReveal
	var tex: Texture2D
	func _ready() -> void:
		mouse_filter = Control.MOUSE_FILTER_STOP
		tex = Icons.get_icon(item.weapon, item.id, false, Vector2i(300, 120))
	func _process(_d: float) -> void: queue_redraw()   # o ícone pode chegar uns frames depois
	func _gui_input(e: InputEvent) -> void:
		if UI.tap_up(e) and owner_ and owner_.phase == "reveal": owner_._show(idx)
	func _draw() -> void:
		var r := Rect2(Vector2.ZERO, size)
		var cur := owner_ != null and owner_.i == idx
		var tc := Data.tier_color(Data.collections[item.col].tier)
		draw_rect(r, Color(1, 1, 1, 0.1 if cur else 0.04))
		draw_rect(r, Color(tc, 0.95) if cur else Color(1, 1, 1, 0.14), false, 2.0 if cur else 1.0)
		if tex: draw_texture_rect(tex, Rect2(8, 6, size.x - 16, size.y - 12), false, Color(1, 1, 1, 1.0 if cur else 0.6))
		if owner_ != null and owner_.seen.has(idx) and not cur:   # visto: já passou por este item
			var c := Vector2(size.x - 13, 13)
			draw_circle(c, 8, Color(UI.ALLY, 0.9))
			draw_polyline(PackedVector2Array([c + Vector2(-4, 0), c + Vector2(-1, 3), c + Vector2(4, -3)]), UI.INK, 2.0)

class BannerFrame extends Control:
	var tier_c := Color.WHITE
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_PASS; clip_contents = true
	func _draw() -> void:
		# fundo escuro com um brilho da cor do escalão vindo de trás da arma principal
		draw_rect(Rect2(Vector2.ZERO, size), Color(0.045, 0.05, 0.07))
		var c := size / 2.0
		var rings := 24
		for i in rings:
			var k := 1.0 - float(i) / rings
			var r := Vector2(size.x * 0.55, size.y * 0.75) * k
			draw_set_transform(c, 0.0, Vector2(1.0, r.y / maxf(1.0, r.x)))
			draw_circle(Vector2.ZERO, r.x, Color(tier_c, 0.012 + 0.0 * k))
		draw_set_transform(Vector2.ZERO)
		draw_rect(Rect2(0, size.y - 1, size.x, 1), Color(1, 1, 1, 0.06))

class InfoStrip extends Control:
	var tier_c := Color.WHITE
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_PASS
	func _draw() -> void:
		draw_rect(Rect2(Vector2.ZERO, size), Color(0.07, 0.08, 0.11))
		draw_rect(Rect2(0, 0, 3, size.y), tier_c)

class Thumb extends Control:
	signal pressed
	var item := {}
	var owned := false
	var tier_c := Color.WHITE
	var tex: Texture2D
	func _ready() -> void:
		mouse_filter = Control.MOUSE_FILTER_STOP
		tex = Icons.get_icon(item.weapon, item.id, false, Vector2i(236, 124))
	func _process(_d: float) -> void: queue_redraw()
	func _gui_input(e: InputEvent) -> void:
		if UI.tap_up(e): pressed.emit()
	func _draw() -> void:
		draw_rect(Rect2(Vector2.ZERO, size), Color(1, 1, 1, 0.04))
		draw_rect(Rect2(Vector2.ZERO, size), Color(1, 1, 1, 0.1), false, 1.0)
		# nome em cima, arma ao meio, preço em baixo: cabe em qualquer largura
		var f := UI.font("cond")
		var nm := str(Data.weapon_by_key[item.weapon].name).to_upper()
		draw_string(f, Vector2(8, 18), nm, HORIZONTAL_ALIGNMENT_LEFT, size.x - 16, UI.fit_size(f, nm, size.x - 16, 15, 12), UI.TEXT2)
		if tex:
			var h := size.y - 44.0
			var w := minf(size.x - 16.0, h * 236.0 / 124.0)
			draw_texture_rect(tex, Rect2((size.x - w) / 2.0, 22, w, h), false)
		draw_string(f, Vector2(0, size.y - 7), "OWNED" if owned else "\uE000 " + UI.money(int(item.price)), HORIZONTAL_ALIGNMENT_RIGHT, size.x - 8, 15, UI.ALLY if owned else UI.TEXT)

class OfferCard extends Control:
	signal pressed
	var item := {}
	var owned := false
	var selected := false
	var tex: Texture2D
	var hover := 0.0
	func _ready() -> void:
		mouse_filter = Control.MOUSE_FILTER_STOP
		tex = Icons.get_icon(item.weapon, item.id, false, Vector2i(420, 160))
		mouse_entered.connect(func(): create_tween().tween_property(self, "hover", 1.0, 0.12))
		mouse_exited.connect(func(): create_tween().tween_property(self, "hover", 0.0, 0.2))
	func _process(_d: float) -> void: queue_redraw()
	func _gui_input(e: InputEvent) -> void:
		if UI.tap_up(e): pressed.emit()
	func _draw() -> void:
		var col: Dictionary = Data.collections[item.col]
		var tc := Data.tier_color(col.tier)
		var r := Rect2(Vector2.ZERO, size)
		# fundo com um brilho da cor do escalão a partir do canto
		draw_rect(r, Color(0.06, 0.07, 0.1, 0.92))
		var g := PackedColorArray([Color(tc, 0.22 + 0.08 * hover), Color(tc, 0.0), Color(tc, 0.0), Color(tc, 0.1)])
		draw_polygon(PackedVector2Array([Vector2(size.x, 0), Vector2(size.x * 0.35, 0), Vector2(size.x * 0.35, size.y), Vector2(size.x, size.y)]), g)
		draw_rect(r, Color(1, 1, 1, 0.08 + 0.1 * hover), false, 1.0)
		if selected: draw_rect(r, Color(tc, 0.95), false, 2.0)   # a oferta aberta no palco
		draw_rect(Rect2(0, 0, 3, size.y), tc)
		if tex:
			var h := size.y - 50.0
			var w := minf(size.x - 40.0, h * 420.0 / 160.0)
			draw_texture_rect(tex, Rect2(size.x - w - 16, 12, w, h), false)
		var name_ := (str(col.name) + " " + Data.skin_weapon_name(str(col.key) + ":" + str(item.weapon))).to_upper()
		draw_string(UI.font("cond"), Vector2(16, size.y - 16), name_, HORIZONTAL_ALIGNMENT_LEFT, size.x - 120, UI.fit_size(UI.font("cond"), name_, size.x - 120, 17, 13), UI.TEXT)
		var pt := "OWNED" if owned else "\uE000 " + UI.money(int(item.price))
		draw_string(UI.font("cond"), Vector2(0, size.y - 16), pt, HORIZONTAL_ALIGNMENT_RIGHT, size.x - 16, 18, UI.ALLY if owned else UI.TEXT)
		draw_string(UI.font("cond"), Vector2(16, 26), UI.tier_glyph(col.tier) + str(Data.skins.tiers[col.tier].name).to_upper(), HORIZONTAL_ALIGNMENT_LEFT, -1, 13, tc)

class MarketButton extends Control:
	signal pressed
	var title := ""
	var hidden_n := 0
	var t := 0.0
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_STOP
	func _process(d: float) -> void: t += d; queue_redraw()
	func _gui_input(e: InputEvent) -> void:
		if UI.tap_up(e): pressed.emit()
	func _draw() -> void:
		var a := Color("ff5fa2"); var b := Color("7a5cff")
		draw_rect(Rect2(Vector2.ZERO, size), Color(0.08, 0.05, 0.12))
		var k := 0.5 + 0.5 * sin(t * 2.4)
		draw_polygon(PackedVector2Array([Vector2.ZERO, Vector2(size.x, 0), size, Vector2(0, size.y)]), PackedColorArray([Color(b, 0.35), Color(a, 0.35 + 0.15 * k), Color(a, 0.2), Color(b, 0.2)]))
		draw_rect(Rect2(Vector2.ZERO, size), Color(a, 0.6 + 0.3 * k), false, 1.5)
		var f := UI.font("cond")
		draw_string(f, Vector2(14, size.y / 2.0 + 7), title, HORIZONTAL_ALIGNMENT_LEFT, -1, 19, UI.TEXT)
		var r := ("%d TO FLIP" % hidden_n) if hidden_n > 0 else "ALL FLIPPED"
		draw_string(f, Vector2(0, size.y / 2.0 + 6), r + "  ›", HORIZONTAL_ALIGNMENT_RIGHT, size.x - 14, 15, Color(a, 1.0))

class MarketBack extends Control:
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_STOP
	func _draw() -> void:
		draw_rect(Rect2(Vector2.ZERO, size), Color(0.04, 0.03, 0.07, 0.97))
		# faixas diagonais em néon muito ténue (o evento tem a sua cor)
		for i in range(-8, 30):
			var x := i * 90.0
			draw_line(Vector2(x, size.y), Vector2(x + size.y * 0.6, 0), Color(0.48, 0.36, 1.0, 0.05), 18.0)

## carta do After Hours: costas com um padrão e «?»; ao virar, a skin, o desconto e o preço.
## Virar (como uma carta a sério, em 3D): a carta levanta-se um pouco, roda sobre o eixo vertical com perspetiva
## (inclina para o lado que se afasta e escurece), fica de lado à espera da resposta do servidor, e acaba de rodar
## já com a frente; ao chegar à frente acende um clarão e um contorno na cor do escalão que se abre e apaga, com o
## som de revelação (mais forte nos escalões Exclusive e Ultra). O tempo vem de StoreScreen.flips (sobrevive a refazer).
class MarketCard extends Control:
	signal pressed
	const HALF := 0.2       # 1.ª metade (até ficar de lado), ease-in
	const SECOND := 0.3     # 2.ª metade (de lado até à frente), ease-out
	const GLOW := 0.7       # clarão e contorno depois de revelar
	var item := {}
	var owned := false
	var store: StoreScreen
	var tex: Texture2D
	var flip_k := 0.0       # 0 costas, 0.5 de lado, 1 frente
	var glow := 0.0         # 1 → 0 depois de revelar
	var hover := 0.0
	var _t := 0.0
	func _ready() -> void:
		mouse_filter = Control.MOUSE_FILTER_STOP
		if item.get("revealed", false): tex = Icons.get_icon(item.weapon, item.id, false, Vector2i(420, 160)); flip_k = 1.0
		mouse_entered.connect(func(): Motion.tw(self, "hover").tween_property(self, "hover", 1.0, 0.12))
		mouse_exited.connect(func(): Motion.tw(self, "hover").tween_property(self, "hover", 0.0, 0.2))
	func _tier() -> String:
		return str(Data.collections.get(str(item.get("col", "")), {}).get("tier", "deluxe"))
	func _process(d: float) -> void:
		_t += d
		var st = store.flips.get(int(item.get("i", -1))) if store else null
		if st is Dictionary:
			var now := Motion.now_ms()
			var el := (now - int(st.t0)) / 1000.0
			if el < HALF: flip_k = 0.5 * pow(el / HALF, 2.0)      # ease-in até ficar de lado
			elif int(st.rev) < 0 or not item.get("revealed", false): flip_k = 0.5   # de lado à espera do servidor
			else:
				var s0 := maxf(HALF, (int(st.rev) - int(st.t0)) / 1000.0)
				var u := clampf((el - s0) / SECOND, 0.0, 1.0)
				flip_k = 0.5 + 0.5 * (1.0 - pow(1.0 - u, 3.0))    # ease-out até à frente
				if not st.snd:
					st.snd = true
					Sfx.play("reveal_big" if _tier() in ["ultra", "exclusive"] else "reveal", -4.0)
				if u >= 1.0:
					var g := 1.0 - clampf((el - s0 - SECOND) / GLOW, 0.0, 1.0)
					glow = g
					if g <= 0.0: store.flips.erase(int(item.i))
			if item.get("revealed", false) and tex == null and flip_k >= 0.5:
				tex = Icons.get_icon(item.weapon, item.id, false, Vector2i(420, 160))
			queue_redraw()
		elif hover > 0.0 or glow > 0.0 or (Motion.ambient() and not item.get("revealed", false)):
			queue_redraw()
	func _gui_input(e: InputEvent) -> void:
		if UI.tap_up(e): pressed.emit()
	func _draw() -> void:
		var th := flip_k * PI
		var c := absf(cos(th))                  # largura aparente
		var s := sin(th)                        # 0 de frente, 1 de lado
		var lift := 1.0 + 0.06 * s              # levanta-se ao virar
		var side := -1.0 if flip_k < 0.5 else 1.0
		# sombra no «chão» enquanto está levantada
		if s > 0.02:
			draw_rect(Rect2(Vector2(size.x * 0.08, size.y * 0.06 + 10.0 * s), size * Vector2(0.84, 0.92)), Color(0, 0, 0, 0.35 * s))
		# perspetiva: escala horizontal pelo coseno, a borda que se afasta sobe (inclinação) e a carta cresce um pouco
		var cen := size / 2.0
		var xf := Transform2D(0.0, Vector2(maxf(0.02, c) * lift, lift), 0.22 * s * side, Vector2.ZERO)
		draw_set_transform_matrix(Transform2D(0.0, cen) * xf * Transform2D(0.0, -cen))
		var r := Rect2(Vector2.ZERO, size)
		var a := Color("ff5fa2"); var b := Color("7a5cff")
		if not item.get("revealed", false) or flip_k < 0.5:
			_back(r, a, b)
		else:
			_front(r, a)
		# sombreado do lado que se afasta e brilho que passa ao rodar
		if s > 0.02:
			draw_rect(r, Color(0, 0, 0, 0.45 * s))
			var x := size.x * (0.5 + 0.5 * cos(th * 2.0))
			draw_colored_polygon(PackedVector2Array([Vector2(x - 30, 0), Vector2(x, 0), Vector2(x - 40, size.y), Vector2(x - 70, size.y)]), Color(1, 1, 1, 0.12 * s))
		draw_set_transform_matrix(Transform2D.IDENTITY)
		# revelação: clarão branco por cima e contorno na cor do escalão que se abre para fora
		if glow > 0.0:
			var tc := Data.tier_color(_tier())
			draw_rect(Rect2(Vector2.ZERO, size), Color(1, 1, 1, 0.32 * pow(glow, 4.0)))
			var grow := (1.0 - glow) * 16.0
			for k in 3:
				var g := grow + k * 3.0
				draw_rect(Rect2(Vector2(-g, -g), size + Vector2(g, g) * 2.0), Color(tc, glow * (0.9 - k * 0.28)), false, 2.0)
	func _back(r: Rect2, a: Color, b: Color) -> void:
		draw_rect(r, Color(0.09, 0.06, 0.14))
		# padrão de linhas que corre devagar (parado com Reduce motion ou Battery saver)
		# (cortado à carta: antes as linhas saíam por cima e por baixo e riscavam as cartas vizinhas já viradas)
		var st := 22.0
		var hh := size.x * 0.5
		var y := -hh + fposmod(Motion.amb_t(_t) * 8.0, st)
		while y < size.y:
			var t0 := maxf(0.0, -y / hh)
			var t1 := minf(1.0, (size.y - y) / hh)
			if t1 > t0: draw_line(Vector2(t0 * size.x, y + t0 * hh), Vector2(t1 * size.x, y + t1 * hh), Color(b, 0.18), 2.0)
			y += st
		draw_rect(r, Color(a, 0.5 + 0.4 * hover), false, 2.0)
		draw_string(UI.font("display"), Vector2(0, size.y / 2.0 + 26), "?", HORIZONTAL_ALIGNMENT_CENTER, size.x, 72, Color(a, 0.9))
		draw_string(UI.font("cond"), Vector2(0, size.y - 18), "TAP TO FLIP", HORIZONTAL_ALIGNMENT_CENTER, size.x, 14, UI.TEXT2)
	func _front(r: Rect2, a: Color) -> void:
		var col: Dictionary = Data.collections.get(str(item.col), {})
		var tc := Data.tier_color(str(col.get("tier", "deluxe")))
		draw_rect(r, Color(0.07, 0.06, 0.11))
		draw_rect(r, Color(tc, 0.12 + 0.08 * hover))
		draw_rect(r, Color(a, 0.7), false, 2.0)
		if tex:
			var h := size.y - 84.0
			var tw := minf(size.x - 30.0, h * 420.0 / 160.0)
			draw_texture_rect(tex, Rect2((size.x - tw) / 2.0, 16, tw, h), false)
		var f := UI.font("cond")
		var nm := (str(col.get("name", "")) + " " + Data.skin_weapon_name(str(item.col) + ":" + str(item.weapon))).to_upper()
		draw_string(f, Vector2(14, size.y - 40), nm, HORIZONTAL_ALIGNMENT_LEFT, size.x - 28, UI.fit_size(f, nm, size.x - 28, 18, 13), UI.TEXT)
		draw_string(f, Vector2(14, size.y - 14), "−%d%%" % int(item.off), HORIZONTAL_ALIGNMENT_LEFT, -1, 22, Color("ff7ab4"))
		if owned:
			draw_string(f, Vector2(0, size.y - 14), "OWNED", HORIZONTAL_ALIGNMENT_RIGHT, size.x - 14, 18, UI.ALLY)
		else:
			draw_string(f, Vector2(0, size.y - 14), "\uE000 " + UI.money(int(item.price)), HORIZONTAL_ALIGNMENT_RIGHT, size.x - 14, 20, UI.TEXT)
			# preço antigo riscado
			var old := "\uE000 " + UI.money(int(item.full))
			var ow := f.get_string_size(old, HORIZONTAL_ALIGNMENT_LEFT, -1, 14).x
			draw_string(f, Vector2(0, size.y - 38), old, HORIZONTAL_ALIGNMENT_RIGHT, size.x - 14, 14, UI.TEXT2)
			draw_line(Vector2(size.x - 14 - ow, size.y - 43), Vector2(size.x - 14, size.y - 43), UI.TEXT2, 1.5)

## palco 3D do pacote: as armas dispostas em leque, luz da cor do escalão, a respirar devagar
class BundleStage extends SubViewportContainer:
	var vp: SubViewport
	var root: Node3D
	var guns: Array = []
	var t := 0.0
	var focus_i := -1
	var order: Array = []
	var cam: Camera3D
	func _init() -> void:
		stretch = true
		mouse_filter = Control.MOUSE_FILTER_IGNORE
		vp = SubViewport.new()
		vp.own_world_3d = true
		vp.transparent_bg = true
		vp.msaa_3d = Viewport.MSAA_4X
		add_child(vp)
		cam = Camera3D.new()
		# largura fixa: a composição (±2,4 m) cabe sempre, seja o palco largo (telemóvel) ou alto (tablet)
		cam.keep_aspect = Camera3D.KEEP_WIDTH
		cam.fov = 58
		cam.position = Vector3(0, 0.05, 4.4)
		vp.add_child(cam)
		root = Node3D.new()
		vp.add_child(root)
	func show_bundle(items: Array, tc: Color) -> void:
		for c in root.get_children(): c.queue_free()
		guns.clear()
		var env := WorldEnvironment.new()
		var e := Environment.new()
		e.background_mode = Environment.BG_CLEAR_COLOR
		e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
		e.ambient_light_color = Color(0.5, 0.55, 0.65); e.ambient_light_energy = 0.5
		e.tonemap_mode = Environment.TONE_MAPPER_FILMIC
		e.glow_enabled = true; e.glow_intensity = 0.35; e.glow_bloom = 0.0
		var sky := Sky.new(); var skm := ProceduralSkyMaterial.new()
		skm.sky_top_color = Color(0.55, 0.62, 0.75); skm.sky_horizon_color = Color(0.85, 0.85, 0.88)
		skm.ground_bottom_color = Color(0.18, 0.18, 0.2); skm.ground_horizon_color = Color(0.6, 0.6, 0.62)
		sky.sky_material = skm; e.sky = sky
		e.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
		e.ambient_light_energy = 0.8
		env.environment = e
		root.add_child(env)
		var key := DirectionalLight3D.new(); key.rotation_degrees = Vector3(-30, 20, 0); key.light_energy = 1.4; root.add_child(key)
		var rim := DirectionalLight3D.new(); rim.rotation_degrees = Vector3(-15, 190, 0); rim.light_energy = 2.2; rim.light_color = tc.lightened(0.2); root.add_child(rim)
		# a arma principal é a mais cara (normalmente a espingarda); a faca nunca é a principal
		items = items.duplicate()
		items.sort_custom(func(a, b):
			var ca := -1 if a.weapon == "edge" else int(Data.weapon_by_key[a.weapon].cost)
			var cb := -1 if b.weapon == "edge" else int(Data.weapon_by_key[b.weapon].cost)
			return ca > cb)
		order = []
		for it in items: order.append(it.id)
		var n := items.size()
		for i in n:
			var it: Dictionary = items[i]
			var g := WeaponModels.make(it.weapon, it.id)
			var holder := Node3D.new()
			root.add_child(holder)
			holder.add_child(g)
			var aabb := AABB(); var first := true
			for mi in g.find_children("*", "MeshInstance3D", true, false):
				var a: AABB = (mi as MeshInstance3D).transform * (mi as MeshInstance3D).get_aabb()
				aabb = a if first else aabb.merge(a); first = false
			var L := maxf(aabb.size.z, 0.2)
			var big := 1.0 if i == 0 else 0.5
			if it.weapon == "edge": big *= 0.75
			g.scale = Vector3.ONE * (2.0 * big / L)
			g.position = -aabb.get_center() * g.scale.x
			holder.rotation_degrees = Vector3(0, 90, 0)
			var slot := _slot(i, n)
			holder.position = slot
			holder.set_meta("base", slot)
			holder.set_meta("ph", float(i) * 1.3)
			guns.append(holder)
	func _slot(i: int, n: int) -> Vector3:
		# principal ao centro; as restantes em arco por trás (metade de cada lado), sem se tocarem
		if i == 0: return Vector3(0.0, -0.1, 0.5)
		var k := i - 1
		var m := maxi(1, n - 1)
		var side := -1.0 if k % 2 == 0 else 1.0
		var j := k / 2
		var per_side := int(ceil(m / 2.0))
		var y := 0.55 - j * (1.2 / maxf(1.0, per_side - 0.5))
		return Vector3(side * (1.75 + j * 0.12), y, -0.9)
	func focus_id(id: String) -> void:
		focus_i = order.find(id)
	func _process(d: float) -> void:
		t += d
		for i in guns.size():
			var h: Node3D = guns[i]
			var b: Vector3 = h.get_meta("base")
			var ph: float = h.get_meta("ph")
			h.position = b + Vector3(0, sin(t * 0.8 + ph) * 0.025, 0)
			if i == focus_i:
				h.rotation_degrees.y += d * 45.0
			else:
				var target_y := 90.0 + sin(t * 0.35 + ph) * 8.0
				h.rotation_degrees.y = lerpf(wrapf(h.rotation_degrees.y, -90.0, 270.0), target_y, minf(1.0, d * 3.0))
			h.rotation_degrees.z = sin(t * 0.5 + ph) * 3.0
