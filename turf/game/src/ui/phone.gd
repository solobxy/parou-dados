class_name Phone
extends RefCounted
## The phone: map, pockets, my places, crypto, cars, progress and settings.

const K = preload("res://src/ui/kit.gd")

static func open(hud, tab := "map") -> void:
	var s: Control = hud._sheet("Phone", Game.me.get("name", ""))
	var b: VBoxContainer = s.get_meta("body")
	var tabs := K.hbox(10)
	b.add_child(tabs)
	var page := K.vbox(14)
	b.add_child(page)
	var names := [["map", "Map"], ["pockets", "Pockets"], ["places", "My places"], ["crypto", "Crypto"], ["cars", "Cars"], ["progress", "Progress"], ["settings", "Settings"]]
	var show := func(t: String): pass
	show = func(t: String):
		for c in page.get_children(): c.queue_free()
		for i in tabs.get_child_count():
			tabs.get_child(i).modulate = Color.WHITE if names[i][0] == t else Color(1, 1, 1, 0.5)
		match t:
			"map": page.add_child(_map())
			"pockets": _pockets(hud, page)
			"places": _places(hud, page)
			"crypto": _crypto(hud, page)
			"cars": _cars(hud, page)
			"progress": _progress(page)
			"settings": _settings(page)
		s.set_meta("tab", t)
	for n in names:
		tabs.add_child(K.button(n[1], "dark", func(): show.call(n[0]), 150))
	show.call(tab)
	hud._on_refresh(s, func(): show.call(s.get_meta("tab", tab)))

static func _map() -> Control:
	var m := CityMap.new()
	m.custom_minimum_size = Vector2(1480, 440)
	return m

static func _pockets(hud, page: Control) -> void:
	var inv: Dictionary = Game.me.get("inv", {})
	page.add_child(K.label("Pockets %d/16 · items in your pockets drop if you go down. Store them at a SafeKeep locker." % inv.size(), 20, K.TXT2))
	var flow := HFlowContainer.new()
	flow.add_theme_constant_override("h_separation", 14)
	flow.add_theme_constant_override("v_separation", 14)
	page.add_child(flow)
	for k in inv:
		var it: Dictionary = Game.item(k)
		flow.add_child(K.card(it.name + "  ×%d" % int(inv[k]), it.cat.to_upper(), K.CAT_COL.get(it.cat, K.LINE), K.item_icon(k), func():
			hud.close_sheet()
			hud._slot_use(k), 180, 200))

static func _places(hud, page: Control) -> void:
	var any := false
	for u in Game.claims:
		if not Game.claim_owner_is_me(u): continue
		any = true
		var ud: Dictionary = Game.unit(u)
		var h := K.hbox(14)
		var b: Dictionary = Game.city.buildings[ud.b]
		h.add_child(K.icon_rect(K.icon("house"), 44, K.ORANGE))
		var l := K.label("%s · %s m² · %d things placed" % [ud.label, ud.area, Game.claims[u].get("pl", []).size()], 24, K.TXT, K.f_bold)
		l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		h.add_child(l)
		h.add_child(K.button("Release", "danger", func():
			Net.act("unclaim", {"u": u}, Game.world.reply_toast), 160))
		page.add_child(h)
	if not any: page.add_child(K.label("You haven't claimed anywhere. Walk into any building, find a free door and claim it.", 24, K.TXT2))

static func _crypto(hud, page: Control) -> void:
	var chart := PriceChart.new()
	chart.custom_minimum_size = Vector2(1100, 300)
	page.add_child(chart)
	page.add_child(hud._btc_row())
	page.add_child(K.label("Miners run only while you're online. Sell at the bank or ByteHaus terminals — the money goes straight to your bank.", 20, K.TXT2))

static func _cars(hud, page: Control) -> void:
	var owned: Array = Game.me.get("cars", [])
	if Game.me.get("duty", false): owned = owned + ["police"]
	if owned.is_empty():
		page.add_child(K.label("No cars yet. Calder Motors sells them.", 24, K.TXT2))
	for k in owned:
		var c: Dictionary = Game.cars.get(k, {})
		var h := K.hbox(14)
		h.add_child(K.icon_rect(K.icon("city-car"), 44, K.BLUE))
		var l := K.label(c.get("name", k), 26, K.TXT, K.f_bold)
		l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		h.add_child(l)
		h.add_child(K.button("Bring it here", "primary", func():
			Net.act("callcar", {"k": k}, func(r):
				if r.ok:
					hud.close_sheet()
					Game.world.spawn_my_car(k)
				else: Game.world.reply_toast(r)), 240))
		page.add_child(h)

static func _progress(page: Control) -> void:
	var me := Game.me
	page.add_child(K.title("Level %d" % int(me.get("lvl", 1)), 56))
	page.add_child(K.label("%d XP" % int(me.get("xp", 0)), 22, K.TXT2))
	var st: Dictionary = me.get("stats", {})
	page.add_child(K.label("Deals %d · Harvests %d · Deliveries %d · Arrests %d · Times arrested %d · Earned %s" % [int(st.get("deals", 0)), int(st.get("harvests", 0)), int(st.get("deliveries", 0)), int(st.get("arrests", 0)), int(st.get("arrested", 0)), Game.money(st.get("earned", 0))], 22, K.TXT))
	page.add_child(K.head("Achievements", 30, K.ORANGE))
	var got: Array = me.get("ach", [])
	page.add_child(K.label("%d unlocked" % got.size(), 20, K.TXT2))

static func _settings(page: Control) -> void:
	for spec in [["sens", "Look sensitivity", 0.3, 2.5], ["fov", "Field of view", 60.0, 95.0], ["sfx", "Sound", 0.0, 1.0]]:
		var h := K.hbox(16)
		var l := K.label(spec[1], 24, K.TXT, K.f_bold)
		l.custom_minimum_size.x = 260
		h.add_child(l)
		var sl := HSlider.new()
		sl.min_value = spec[2]
		sl.max_value = spec[3]
		sl.step = 0.05 if spec[3] <= 3 else 1.0
		sl.value = float(Game.settings[spec[0]])
		sl.custom_minimum_size = Vector2(500, 48)
		sl.value_changed.connect(func(v):
			Game.settings[spec[0]] = v
			if spec[0] == "fov": Game.world.player.cam.fov = v
			Game.save_cfg())
		h.add_child(sl)
		page.add_child(h)
	var qrow := K.hbox(12)
	var ql := K.label("Graphics", 24, K.TXT, K.f_bold)
	ql.custom_minimum_size.x = 260
	qrow.add_child(ql)
	for i in 3:
		var b := K.button(["Low", "Medium", "High"][i], "primary" if int(Game.settings.quality) == i else "dark", func():
			Game.settings.quality = i
			Game.save_cfg()
			Game.world.apply_quality()
			Phone.open(Game.world.hud, "settings"), 150)
		qrow.add_child(b)
	page.add_child(qrow)
	page.add_child(K.label("TURF %s · Made by dinissousa.pt" % ProjectSettings.get_setting("application/config/version"), 18, K.TXT2))
