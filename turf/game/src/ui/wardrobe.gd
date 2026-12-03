class_name Wardrobe
extends RefCounted
## Clothes, hair and paints on your 3D character. At Threadline you can buy; from the phone you can only
## change into what you own. Locked things show what unlocks them (level, achievement, crew, turf, VIP).

const K = preload("res://src/ui/kit.gd")
const TABS := [["top", "Top", "t-shirt"], ["legs", "Legs", "trousers"], ["feet", "Feet", "running-shoe"],
	["head", "Head", "billed-cap"], ["face", "Face", "sunglasses"], ["neck", "Neck", "necklace"],
	["hands", "Hands", "winter-gloves"], ["hair", "Hair", "hair-strands"]]
const ICON := {"tee": "t-shirt", "longsleeve": "shirt", "muscle": "t-shirt", "hoodie": "hoodie", "hoodie_up": "hoodie",
	"bomber": "pirate-coat", "vest": "sleeveless-jacket", "puffer": "moncler-jacket", "jeans": "trousers", "joggers": "trousers",
	"shorts": "shorts", "cargo": "trousers", "sneakers": "running-shoe", "hightops": "converse-shoe", "boots": "leather-boot",
	"cap": "billed-cap", "beanie": "winter-hat", "balaclava": "balaclava", "shades": "sunglasses", "bandana": "bandana",
	"gloves": "winter-gloves", "chain": "necklace"}
const RAR := {"c": Color("9aa0a6"), "u": Color("3dd68c"), "r": Color("2e9bf2"), "e": Color("9b6bf2"), "l": Color("f29a2e"), "v": Color("f2c94c")}
const RAR_NAME := {"c": "Common", "u": "Uncommon", "r": "Rare", "e": "Epic", "l": "Legendary", "v": "VIP"}
const OPTIONAL := ["head", "face", "neck", "hands"]

static func now_ms() -> float:
	return Time.get_unix_time_from_system() * 1000.0

static func vip_on() -> bool:
	return float(Game.me.get("vip", 0)) > now_ms()

static func defs(kind: String) -> Dictionary:
	match kind:
		"w": return CharKit.wear()
		"p": return CharKit.paints()
		"h": return CharKit.hairs()
		"c": return CharKit.hair_colors()
	return {}

static func is_free(d: Dictionary) -> bool:
	return int(d.get("price", 0)) == 0 and not d.has("lvl") and not d.has("ach") and not d.get("vip", false) and not d.get("crew", false) and not d.has("turf")

static func owns(kind: String, id: String) -> bool:
	var d: Dictionary = defs(kind).get(id, {})
	if d.is_empty(): return false
	if d.get("vip", false): return vip_on()
	return is_free(d) or Game.me.get("wd", {}).has(kind + ":" + id)

## Why this can't be bought yet ("" when it can).
static func lock_why(d: Dictionary) -> String:
	if d.get("vip", false): return "VIP only"
	if d.has("lvl") and Game.level() < int(d.lvl): return "Level %d" % int(d.lvl)
	if d.has("ach") and not (str(d.ach) in Game.me.get("ach", [])): return "Achievement"
	if d.get("crew", false) and Game.my_gang() == "": return "Join a crew"
	if d.has("turf") and int(Game.me.get("crewBlocks", 0)) < int(d.turf): return "Crew holds %d blocks" % int(d.turf)
	return ""

static func ach_name(id: String) -> String:
	return {"break_in": "Uninvited — pick a lock on a claimed door", "courier_10": "Signed, Sealed — 10 deliveries",
		"deals_50": "Kingpin — 50 street sales", "first_arrest": "To Serve — make an arrest", "jackpot": "Jackpot — three sevens"}.get(id, id)

static func open(hud, in_shop := true) -> void:
	var s: Control = hud._sheet("Threadline" if in_shop else "Wardrobe",
		"Pick, paint and preview. Buy here, change anywhere from your phone." if in_shop else "Change into anything you own. New pieces are sold at Threadline.")
	var st := {"draft": CharKit.normalize(Game.me.get("look", Game.look)).duplicate(true), "tab": "top", "shop": in_shop}
	var split := K.hbox(28)
	s.get_meta("body").add_child(split)
	var cp := CharPreview.new(st.draft, "", Vector2(420, 600))
	split.add_child(cp)
	if Game.my_gang() != "": cp.av.set_crew_color(Game.crew_col(Game.my_gang()))
	var right := K.vbox(14)
	right.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	split.add_child(right)
	var fill := func(): pass
	fill = func():
		for c in right.get_children(): c.queue_free()
		_build(hud, st, cp, right, fill)
	fill.call()
	hud._on_refresh(s, fill)

static func _build(hud, st: Dictionary, cp: CharPreview, right: VBoxContainer, fill: Callable) -> void:
	var draft: Dictionary = st.draft
	var redraw := func():
		cp.set_look(draft)
		fill.call()
	# VIP strip
	var vip := K.hbox(14)
	right.add_child(vip)
	if vip_on():
		var dt := Time.get_datetime_dict_from_unix_time(int(float(Game.me.vip) / 1000.0))
		vip.add_child(K.tag("VIP until %02d/%02d" % [dt.day, dt.month], 22, RAR.v))
	elif st.shop:
		vip.add_child(K.button("VIP · $25,000 · 30 days", "secondary", func():
			Net.act("vip_buy", {}, func(r):
				if r.ok:
					Sfx.cash()
					hud.banner("VIP", "Gold, chrome, holo and neon are yours for 30 days", "crown")
				else: Game.world.reply_toast(r))))
		vip.add_child(K.tag("Gold, chrome, holo, neon ice and VIP hair colours", 18, K.TXT2))
	# real money (card, MB WAY, Multibanco): opens the checkout page in the browser; VIP turns on when it's paid
	var vp = Game.me.get("vipPay")
	if vp is Dictionary:
		vip.add_child(K.button(("Add %d days · %s" if vip_on() else "VIP · %d days · %s") % [int(vp.get("days", 30)), str(vp.get("price", ""))], "primary", func():
			Net.act("vip_link", {}, func(r):
				if r.ok:
					OS.shell_open(str(r.url))
					hud.toast("Pay in the browser — VIP turns on here as soon as it's paid", "info")
				else: Game.world.reply_toast(r))))
	# tabs
	var tabs := HFlowContainer.new()
	tabs.add_theme_constant_override("h_separation", 8)
	tabs.add_theme_constant_override("v_separation", 8)
	right.add_child(tabs)
	for t in TABS:
		var b := K.button(t[1], "secondary" if st.tab == t[0] else "dark", func():
			st.tab = t[0]
			fill.call())
		b.custom_minimum_size.y = 54
		b.add_theme_font_size_override("font_size", 21)
		tabs.add_child(b)
	if st.tab == "hair":
		_hair(st, right, redraw)
	else:
		_slot(st, right, redraw)
	_actions(hud, st, cp, right, fill)

static func _slot(st: Dictionary, right: VBoxContainer, redraw: Callable) -> void:
	var draft: Dictionary = st.draft
	var slot: String = st.tab
	var w: Dictionary = draft.w
	var cur = w.get(slot)
	var cur_item: String = str(cur[0]) if cur is Array and cur.size() > 0 and cur[0] != null else ""
	var grid := HFlowContainer.new()
	grid.add_theme_constant_override("h_separation", 12)
	grid.add_theme_constant_override("v_separation", 12)
	right.add_child(grid)
	if slot in OPTIONAL or (slot == "top" and draft.b == "m"):
		grid.add_child(K.card("Nothing", "OFF" if cur_item == "" else "TAKE OFF", K.TXT2, K.icon("cancel"), func():
			w[slot] = null
			redraw.call(), 150, 170))
	var items := CharKit.wear()
	var keys := items.keys().filter(func(k): return items[k].slot == slot)
	keys.sort_custom(func(a, b): return int(items[a].get("price", 0)) < int(items[b].get("price", 0)))
	for k in keys:
		var d: Dictionary = items[k]
		var have := owns("w", k)
		var foot := "WEARING" if k == cur_item else ("OWNED" if have else (lock_why(d) if lock_why(d) != "" else Game.money(int(d.get("price", 0)))))
		grid.add_child(K.card(str(d.name), foot.to_upper(), RAR.get(str(d.get("rar", "c")), K.TXT2), K.icon(ICON.get(k, "t-shirt")), func():
			var paint := str(cur[1]) if cur is Array and cur.size() > 1 else "black"
			w[slot] = [k, paint]
			Sfx.ui("cloth2", -8.0)
			redraw.call(), 150, 170))
	if cur_item == "": return
	right.add_child(K.tag("Paint · %s" % str(items.get(cur_item, {}).get("name", "")), 20, K.TXT2))
	var sw := HFlowContainer.new()
	sw.add_theme_constant_override("h_separation", 10)
	sw.add_theme_constant_override("v_separation", 10)
	right.add_child(sw)
	var ps := CharKit.paints()
	var cur_paint := str(cur[1]) if cur.size() > 1 else "black"
	for pid in ps:
		var p: Dictionary = ps[pid]
		var a := Color.html(str(p.a))
		if pid == "crew" and Game.my_gang() != "": a = Game.crew_col(Game.my_gang())
		var b := K.swatch(a, pid == cur_paint, func():
			w[slot] = [cur_item, pid]
			redraw.call(), 48, Color.html(str(p.b)) if int(p.get("pat", 0)) > 0 else RAR.get(str(p.get("rar", "c")), K.LINE), not owns("p", pid))
		b.tooltip_text = str(p.name)
		sw.add_child(b)
	var pd: Dictionary = ps.get(cur_paint, {})
	var line := "%s · %s" % [str(pd.get("name", "")), RAR_NAME.get(str(pd.get("rar", "c")), "")]
	if not owns("p", cur_paint):
		var why := lock_why(pd)
		line += " · " + (why if why != "" else Game.money(int(pd.get("price", 0))))
		if pd.has("ach") and why == "Achievement": line += " (" + ach_name(str(pd.ach)) + ")"
	right.add_child(K.label(line, 20, RAR.get(str(pd.get("rar", "c")), K.TXT), K.f_bold))

static func _hair(st: Dictionary, right: VBoxContainer, redraw: Callable) -> void:
	var draft: Dictionary = st.draft
	var grid := HFlowContainer.new()
	grid.add_theme_constant_override("h_separation", 12)
	grid.add_theme_constant_override("v_separation", 12)
	right.add_child(grid)
	var hs := CharKit.hairs()
	for k in hs:
		var d: Dictionary = hs[k]
		var have := owns("h", k)
		var foot := "WEARING" if str(draft.get("hr", "")) == k else ("OWNED" if have else (lock_why(d) if lock_why(d) != "" else Game.money(int(d.get("price", 0)))))
		grid.add_child(K.card(str(d.name), foot.to_upper(), RAR.get(str(d.get("rar", "c")), K.TXT2), K.icon("hair-strands" if k != "" else "scissors"), func():
			draft.hr = k
			redraw.call(), 150, 170))
	if draft.b == "m":
		grid.add_child(K.card("Beard", "ON" if int(draft.get("bd", 0)) == 1 else "OFF", K.TXT2, K.icon("beard"), func():
			draft.bd = 1 - int(draft.get("bd", 0))
			redraw.call(), 150, 170))
	right.add_child(K.tag("Hair colour", 20, K.TXT2))
	var cs := HFlowContainer.new()
	cs.add_theme_constant_override("h_separation", 10)
	cs.add_theme_constant_override("v_separation", 10)
	right.add_child(cs)
	var hc := CharKit.hair_colors()
	for k in hc:
		var d: Dictionary = hc[k]
		cs.add_child(K.swatch(Color.html(str(d.c)), str(draft.get("hc", "")) == k, func():
			draft.hc = k
			redraw.call(), 46, RAR.v if d.get("vip", false) else Color(0, 0, 0, 0), not owns("c", k)))
	right.add_child(K.tag("Skin", 20, K.TXT2))
	var ts := K.hbox(10)
	right.add_child(ts)
	var tones := CharKit.skin_tones()
	for i in tones.size():
		ts.add_child(K.swatch(Color.html(tones[i]), int(draft.get("sk", 3)) == i, func():
			draft.sk = i
			redraw.call(), 46))

## What the draft still needs before it can be worn: [[kind:id, name, price, why]]
static func missing(draft: Dictionary) -> Array:
	var out := []
	var hr := str(draft.get("hr", ""))
	if hr != "" and not owns("h", hr): out.append(["h:" + hr, str(CharKit.hairs()[hr].name), CharKit.hairs()[hr]])
	var hc := str(draft.get("hc", ""))
	if not owns("c", hc): out.append(["c:" + hc, "Hair colour", CharKit.hair_colors().get(hc, {})])
	for slot in CharKit.SLOTS:
		var e = draft.w.get(slot)
		if not (e is Array) or e.size() < 2 or e[0] == null: continue
		if not owns("w", str(e[0])): out.append(["w:" + str(e[0]), str(CharKit.wear()[str(e[0])].name), CharKit.wear()[str(e[0])]])
		if not owns("p", str(e[1])): out.append(["p:" + str(e[1]), str(CharKit.paints()[str(e[1])].name), CharKit.paints()[str(e[1])]])
	return out

static func _actions(hud, st: Dictionary, cp: CharPreview, right: VBoxContainer, fill: Callable) -> void:
	var draft: Dictionary = st.draft
	var bar := K.hbox(14)
	right.add_child(bar)
	var need := missing(draft)
	var changed := CharKit.key_of(draft) != CharKit.key_of(CharKit.normalize(Game.me.get("look", {})))
	if need.is_empty():
		var wear_b := K.button("Wear this" if changed else "Wearing", "primary" if changed else "dark", func():
			Net.act("look", {"look": draft}, func(r):
				if r.ok:
					Sfx.ui("cloth4", -4.0)
					st.draft = CharKit.normalize(r.get("look", draft)).duplicate(true)
					fill.call()
				else: Game.world.reply_toast(r)))
		wear_b.disabled = not changed
		bar.add_child(wear_b)
	else:
		var first: Array = need[0]
		var d: Dictionary = first[2]
		var why := lock_why(d)
		if not st.shop:
			bar.add_child(K.label("%s is sold at Threadline" % first[1], 22, K.TXT2, K.f_bold))
		elif why != "":
			var t := "%s · %s" % [first[1], why]
			if why == "Achievement": t += " — " + ach_name(str(d.get("ach", "")))
			bar.add_child(K.label(t, 22, K.WARN, K.f_bold))
		else:
			bar.add_child(K.button("Buy %s · %s" % [first[1], Game.money(int(d.get("price", 0)))], "primary", func():
				Net.act("wd_buy", {"k": first[0]}, func(r):
					if r.ok:
						Sfx.cash()
						fill.call()
					else: Game.world.reply_toast(r))))
	if changed:
		bar.add_child(K.button("Undo", "dark", func():
			st.draft = CharKit.normalize(Game.me.get("look", {})).duplicate(true)
			cp.set_look(st.draft)
			fill.call(), 140))
