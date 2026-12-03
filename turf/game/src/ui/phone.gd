class_name Phone
extends RefCounted
## The phone: map, pockets, my places, crew, crypto, cars, progress and settings.

const K = preload("res://src/ui/kit.gd")

static func open(hud, tab := "map") -> void:
	var s: Control = hud._sheet("Phone", Game.me.get("name", ""))
	var b: VBoxContainer = s.get_meta("body")
	var tabs := K.hbox(10)
	b.add_child(tabs)
	var page := K.vbox(14)
	b.add_child(page)
	var names := [["today", "Today"], ["map", "Map"], ["pockets", "Pockets"], ["places", "My places"], ["crew", "Crew"], ["crypto", "Crypto"], ["cars", "Cars"], ["progress", "Progress"], ["settings", "Settings"]]
	var show := func(t: String): pass
	show = func(t: String):
		for c in page.get_children(): c.queue_free()
		for i in tabs.get_child_count():
			tabs.get_child(i).modulate = Color.WHITE if names[i][0] == t else Color(1, 1, 1, 0.5)
		match t:
			"today": _today(page)
			"map": page.add_child(_map())
			"pockets": _pockets(hud, page)
			"places": _places(hud, page)
			"crew": Crew.build(hud, page)
			"crypto": _crypto(hud, page)
			"cars": _cars(hud, page)
			"progress": _progress(page)
			"settings":
				hud.sheet = SettingsUI.build(hud.close_sheet)
				hud.present(hud.sheet)
				return
		s.set_meta("tab", t)
	for n in names:
		tabs.add_child(K.button(n[1], "dark", func(): show.call(n[0]), 140))
	show.call(tab)
	hud._on_refresh(s, func(): show.call(s.get_meta("tab", tab)))

## Today's three contracts: what, how far along, what they pay. New ones every day.
static func _today(page: Control) -> void:
	var d: Dictionary = Game.me.get("daily", {})
	page.add_child(K.head("Today's contracts", 34, K.ORANGE))
	page.add_child(K.label("Three jobs a day for extra cash and XP. Finish all three for a $150 bonus. New ones tomorrow.", 22, K.TXT2))
	for x in d.get("list", []):
		var row := K.hbox(18)
		var done: bool = x.get("done", false)
		row.add_child(K.icon_rect(K.icon("check-mark" if done else "scroll-unfurled"), 40, K.GOOD if done else K.TXT2))
		var col := K.vbox(2)
		col.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		col.add_child(K.label(str(x.t), 26, K.TXT if not done else K.TXT2, K.f_bold))
		var n := int(x.n)
		var have := mini(int(x.get("have", 0)), n)
		col.add_child(K.label("Done" if done else ("%d / %d" % [have, n] if str(x.k) != "banked" else "%s / %s" % [Game.money(have), Game.money(n)]), 20, K.GOOD if done else K.TXT2))
		row.add_child(col)
		row.add_child(K.label(Game.money(int(x.pay)), 26, K.MONEY, K.f_bold))
		page.add_child(row)
	if d.get("list", []).is_empty():
		page.add_child(K.label("No contracts right now.", 22, K.TXT2))

static func _map() -> Control:
	var m := CityMap.new()
	m.custom_minimum_size = Vector2(1480, 440)
	return m

static func _pockets(hud, page: Control) -> void:
	var inv: Dictionary = Game.me.get("inv", {})
	var split := K.hbox(28)
	page.add_child(split)
	var held: String = Game.world.player.held
	var cp := CharPreview.new("", held, Vector2(400, 520))
	split.add_child(cp)
	var right := K.vbox(14)
	right.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	split.add_child(right)
	var g = Game.me.get("gang")
	var who := K.title(Game.me.get("name", ""), 54)
	right.add_child(who)
	var sub := "Level %d" % Game.level()
	if Wardrobe.vip_on(): sub += " · VIP"
	if g is Dictionary: sub += " · [%s] %s" % [Game.crew_tag(str(g.id)), Game.gangs.get(str(g.id), {}).get("name", "")]
	right.add_child(K.label(sub, 22, K.TXT2, K.f_bold))
	right.add_child(K.button("Wardrobe", "secondary", func(): Wardrobe.open(hud, false), 220))
	right.add_child(K.label("Pockets %d/16 · items in your pockets drop if you go down. Store them at a SafeKeep locker." % inv.size(), 20, K.TXT2))
	var flow := HFlowContainer.new()
	flow.add_theme_constant_override("h_separation", 14)
	flow.add_theme_constant_override("v_separation", 14)
	right.add_child(flow)
	for k in inv:
		var it: Dictionary = Game.item(k)
		flow.add_child(K.card(it.name + "  ×%d" % int(inv[k]), it.cat.to_upper(), K.CAT_COL.get(it.cat, K.LINE), K.item_icon(k), func():
			hud.close_sheet()
			hud._slot_use(k), 170, 190))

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
		# what is growing / mining there, with live progress
		for it in Game.claims[u].get("pl", []):
			var g = it.get("g")
			if it.k == "pot" and g is Dictionary:
				var nm: String = Game.item(g.seed).name.replace(" Seeds", "")
				var f := 1.0 if g.get("ready", false) else clampf(float(g.get("prog", 0)), 0, 1)
				var row := K.hbox(14)
				var tl := K.label("   " + nm, 22, K.TXT2, K.f_bold)
				tl.custom_minimum_size.x = 220
				row.add_child(tl)
				var bar := UIW.Bar.new(560, 12)
				bar.col = K.GOOD if g.get("ready", false) else (K.WARN if float(g.get("water", 1)) <= 0.0 else K.CAT_COL.seed)
				bar.size_flags_vertical = Control.SIZE_SHRINK_CENTER
				row.add_child(bar)
				bar.value = f
				row.add_child(K.label("READY" if g.get("ready", false) else "%d%%%s" % [int(f * 100), "  · THIRSTY" if float(g.get("water", 1)) <= 0.0 else ""], 22, K.TXT, K.f_head))
				page.add_child(row)
			elif Game.item(it.k).has("hash"):
				var row2 := K.hbox(14)
				var ml := K.label("   " + Game.item(it.k).name, 22, K.TXT2, K.f_bold)
				ml.custom_minimum_size.x = 220
				row2.add_child(ml)
				row2.add_child(K.label("%.5f BTC waiting" % float(it.get("btc", 0.0)), 22, K.WARN, K.f_head))
				page.add_child(row2)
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
