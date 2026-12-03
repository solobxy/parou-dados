class_name Crafting
extends RefCounted
## Workbench: make weapons, ammo and gunpowder from scrap and parts. Rare recipes need a blueprint (kept) and
## can fail (half the materials lost). Built-in benches in someone else's place can only be searched.

const K = preload("res://src/ui/kit.gd")

static func recipes() -> Dictionary:
	return Game.catalog.get("recipes", {})

## A workbench that came with the building: yours -> craft; someone else's (broken into) -> search it.
static func open_bench(hud, ci: int, uid: String) -> void:
	if uid != "" and Game.claim_owner_is_me(uid):
		open(hud)
	else:
		Game.world.player.search({"i": ci}, "workbench")

static func open(hud) -> void:
	var s: Control = hud._sheet("Workbench", "Scrap and parts in, tools out. Rare recipes need a blueprint and can fail.")
	var b: VBoxContainer = s.get_meta("body")
	var fill := func(): pass
	fill = func():
		for c in b.get_children(): c.queue_free()
		var keys: Array = recipes().keys()
		keys.sort_custom(func(x, y): return int(recipes()[x].get("lvl", 1)) < int(recipes()[y].get("lvl", 1)))
		for r in keys: b.add_child(_row(hud, r, recipes()[r]))
	fill.call()
	hud._on_refresh(s, fill)

static func _have(k: String) -> int:
	return int(Game.me.get("inv", {}).get(k, 0))

static func _row(hud, r: String, R: Dictionary) -> Control:
	var out: String = R.out[0]
	var it: Dictionary = Game.item(out)
	var row := PanelContainer.new()
	row.add_theme_stylebox_override("panel", K.panel_style(0.72, 6))
	var h := K.hbox(18)
	row.add_child(h)
	var ic := K.icon_rect(K.item_icon(out), 56, K.CAT_COL.get(it.get("cat", ""), K.TXT))
	h.add_child(ic)
	var mid := K.vbox(6)
	mid.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	h.add_child(mid)
	var name := "%s%s" % [it.get("name", out), ("  ×%d" % int(R.out[1])) if int(R.out[1]) > 1 else ""]
	mid.add_child(K.label(name, 28, K.TXT, K.f_bold))
	# ingredients, each green when you have enough
	var need := K.hbox(16)
	mid.add_child(need)
	var ready := true
	for k in R["in"]:
		var n := int(R["in"][k])
		var ok := _have(k) >= n
		ready = ready and ok
		var l := K.label("%s %d/%d" % [Game.item(k).get("name", k), mini(_have(k), n), n], 20, K.GOOD if ok else K.TXT2)
		need.add_child(l)
	var notes := []
	var lvl := int(R.get("lvl", 1))
	var locked := Game.level() < lvl
	if locked: notes.append("Level %d" % lvl)
	if R.has("bp"):
		var has_bp := _have(R.bp) > 0
		ready = ready and has_bp
		notes.append(("✓ " if has_bp else "Needs ") + Game.item(R.bp).get("name", R.bp))
	if R.has("chance"): notes.append("%d%% success" % int(float(R.chance) * 100.0))
	notes.append("%d s" % int(R.time))
	mid.add_child(K.label(" · ".join(notes), 18, K.WARN if locked else K.TXT2))
	var btn := K.button("Craft", "primary" if ready and not locked else "dark", func(): _craft(hud, r, R), 180)
	btn.disabled = not ready or locked
	h.add_child(btn)
	return row

static func _craft(hud, r: String, R: Dictionary) -> void:
	var pl: Player = Game.world.player
	Net.act("craft_start", {"r": r}, func(res):
		if not res.ok:
			Game.world.reply_toast(res)
			return
		hud.close_sheet()
		Sfx.ui("metalClick", -6.0)
		pl.channel(float(res.get("secs", R.time)), "Crafting " + Game.item(R.out[0]).get("name", ""), func():
			Net.act("craft", {"r": r}, func(r2):
				if r2.ok:
					Sfx.ui("jingles_SAX03", -8.0)
					hud.banner("CRAFTED", Game.item(r2.k).get("name", r2.k), K.ITEM_ICON.get(r2.k, "anvil"))
				else: Game.world.reply_toast(r2)), "kneel_fix"))
