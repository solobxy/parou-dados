class_name Casino
extends RefCounted
## Casino games UI: slots (spinning reels), roulette (wheel result + betting board), blackjack.
## All outcomes come from the server.

const K = preload("res://src/ui/kit.gd")
const SYM := {"cherry": ["cherry", Color("e5484d")], "lemon": ["lemon", Color("f2c94c")], "bell": ["ringing-bell", Color("f29a2e")],
	"bar": ["metal-bar", Color("c8ccd4")], "diamond": ["cut-diamond", Color("5ec8f2")], "seven": ["", Color("e5484d")]}
const BETS := [5, 10, 25, 50, 100, 250, 500]

static func _bet_picker(parent: Control, state: Dictionary) -> Control:
	var h := K.hbox(10)
	h.add_child(K.tag("Bet", 22, K.TXT2))
	var btns := []
	for b in BETS:
		var bt := K.button("$%d" % b, "dark", Callable(), 92)
		bt.pressed.connect(func():
			state.bet = b
			Sfx.ui("chip-lay-1", -4.0)
			for x in btns: x.modulate = Color(1, 1, 1, 0.55)
			bt.modulate = Color.WHITE)
		bt.modulate = Color.WHITE if b == state.bet else Color(1, 1, 1, 0.55)
		btns.append(bt)
		h.add_child(bt)
	parent.add_child(h)
	return h

static func _reel_cell(sym: String) -> Control:
	var p := PanelContainer.new()
	var s := StyleBoxFlat.new()
	s.bg_color = Color("f4f1e8")
	s.set_corner_radius_all(8)
	s.shadow_color = Color(0, 0, 0, 0.4)
	s.shadow_size = 6
	p.add_theme_stylebox_override("panel", s)
	p.custom_minimum_size = Vector2(170, 170)
	_set_sym(p, sym)
	return p

static func _set_sym(p: Control, sym: String) -> void:
	for c in p.get_children(): c.queue_free()
	var d: Array = SYM[sym]
	if d[0] == "":
		var l := K.title("7", 140)
		l.add_theme_color_override("font_color", d[1])
		l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		l.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		p.add_child(l)
	else:
		p.add_child(K.icon_rect(K.icon(d[0]), 120, d[1]))

static func open_slots(hud) -> void:
	var s: Control = hud._sheet("Slots", "Three of a kind pays. Two cherries pay ×2, two diamonds ×3. Sevens pay ×100.")
	var b: VBoxContainer = s.get_meta("body")
	var state := {"bet": 10, "spinning": false}
	var reels := K.hbox(18)
	reels.alignment = BoxContainer.ALIGNMENT_CENTER
	b.add_child(reels)
	var cells := []
	for i in 3:
		var c := _reel_cell(["seven", "bell", "cherry"][i])
		reels.add_child(c)
		cells.append(c)
	var res := K.title("", 54)
	res.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	b.add_child(res)
	_bet_picker(b, state)
	var pay := K.label("Cherry ×5 · Lemon ×8 · Bell ×15 · Bar ×30 · Diamond ×50 · Seven ×100", 20, K.TXT2)
	b.add_child(pay)
	var spin := K.button("Spin", "primary", Callable(), 300)
	b.add_child(spin)
	spin.pressed.connect(func():
		if state.spinning: return
		state.spinning = true
		res.text = ""
		Sfx.ui("ui_switch_002", -2.0)
		Net.act("slot", {"bet": state.bet}, func(r):
			if not r.ok:
				state.spinning = false
				Game.world.reply_toast(r)
				return
			var keys := SYM.keys()
			for i in 3:
				var c: Control = cells[i]
				var n := 10 + i * 6
				for k in n:
					_set_sym(c, keys[randi() % keys.size()])
					await hud.get_tree().create_timer(0.05 + k * 0.004).timeout
					if not is_instance_valid(c): return
				_set_sym(c, r.r[i])
				Sfx.ui("ui_tick_002", -2.0)
			state.spinning = false
			if int(r.win) > 0:
				res.text = "WIN " + Game.money(r.win)
				res.add_theme_color_override("font_color", K.MONEY)
				Sfx.ui("chips-stack-1", 0.0)
				if int(r.win) >= state.bet * 30: Sfx.ui("jingles_SAX00", -2.0)
			else:
				res.text = "NO WIN"
				res.add_theme_color_override("font_color", K.TXT2))
	)

static func open_roulette(hud) -> void:
	var s: Control = hud._sheet("Roulette", "European wheel, single zero. Pick bets, then spin.")
	var b: VBoxContainer = s.get_meta("body")
	var state := {"bet": 10, "bets": [], "spinning": false}
	var top := K.hbox(30)
	b.add_child(top)
	var num := K.title("—", 120)
	num.custom_minimum_size = Vector2(220, 140)
	num.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	top.add_child(num)
	var slip := K.label("No bets", 24, K.TXT, K.f_bold)
	slip.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	slip.custom_minimum_size.x = 600
	top.add_child(slip)
	_bet_picker(b, state)
	var red := [1, 3, 5, 7, 9, 12, 14, 16, 18, 19, 21, 23, 25, 27, 30, 32, 34, 36]
	var upd := func():
		var parts := []
		var tot := 0
		for x in state.bets:
			parts.append("%s %s" % [x.lbl, Game.money(x.a)])
			tot += x.a
		slip.text = ("  ·  ".join(parts) + "\nTotal " + Game.money(tot)) if parts.size() else "No bets"
	var add := func(t: String, v: int, lbl: String):
		if state.bets.size() >= 12: return
		state.bets.append({"t": t, "v": v, "a": state.bet, "lbl": lbl})
		Sfx.ui("chip-lay-2", -4.0)
		upd.call()
	var board := GridContainer.new()
	board.columns = 12
	board.add_theme_constant_override("h_separation", 4)
	board.add_theme_constant_override("v_separation", 4)
	for n in range(1, 37):
		var bt := Button.new()
		bt.text = str(n)
		bt.custom_minimum_size = Vector2(70, 54)
		bt.focus_mode = Control.FOCUS_NONE
		var st := StyleBoxFlat.new()
		st.bg_color = Color("b3242a") if n in red else Color("1a1c20")
		st.set_corner_radius_all(3)
		bt.add_theme_stylebox_override("normal", st)
		bt.add_theme_stylebox_override("hover", st)
		bt.add_theme_stylebox_override("pressed", st)
		bt.add_theme_font_override("font", K.f_head)
		bt.add_theme_font_size_override("font_size", 24)
		bt.pressed.connect(func(): add.call("n", n, str(n)))
		board.add_child(bt)
	var felt := PanelContainer.new()
	var fs := StyleBoxFlat.new()
	fs.bg_color = Color("0f5132")
	fs.set_corner_radius_all(8)
	fs.content_margin_left = 14
	fs.content_margin_right = 14
	fs.content_margin_top = 14
	fs.content_margin_bottom = 14
	felt.add_theme_stylebox_override("panel", fs)
	felt.add_child(board)
	b.add_child(felt)
	var outs := K.hbox(10)
	b.add_child(outs)
	for o in [["red", "Red"], ["black", "Black"], ["even", "Even"], ["odd", "Odd"], ["low", "1–18"], ["high", "19–36"]]:
		outs.add_child(K.button(o[1], "dark", func(): add.call(o[0], 0, o[1]), 120))
	for dz in [1, 2, 3]:
		outs.add_child(K.button("Dozen %d" % dz, "dark", func(): add.call("doz", dz, "Doz %d" % dz), 130))
	var row := K.hbox(14)
	b.add_child(row)
	row.add_child(K.button("Clear", "dark", func():
		state.bets.clear()
		upd.call(), 160))
	var spin := K.button("Spin", "primary", Callable(), 260)
	row.add_child(spin)
	spin.pressed.connect(func():
		if state.spinning or state.bets.is_empty(): return
		state.spinning = true
		var payload := []
		for x in state.bets: payload.append({"t": x.t, "v": x.v, "a": x.a})
		Sfx.ui("dice-throw-1", -2.0)
		Net.act("roulette", {"bets": payload}, func(r):
			if not r.ok:
				state.spinning = false
				Game.world.reply_toast(r)
				return
			for k in 22:
				var q := randi() % 37
				num.text = str(q)
				num.add_theme_color_override("font_color", K.GOOD if q == 0 else (Color("e5484d") if q in red else K.TXT))
				await hud.get_tree().create_timer(0.04 + k * 0.01).timeout
				if not is_instance_valid(num): return
			var n := int(r.n)
			num.text = str(n)
			num.add_theme_color_override("font_color", K.GOOD if n == 0 else (Color("e5484d") if n in red else K.TXT))
			Sfx.ui("chips-collide-1", -2.0)
			slip.text = ("WIN " + Game.money(r.win)) if int(r.win) > 0 else "No win on %d" % n
			state.bets.clear()
			state.spinning = false))

static func _card_name(v: int, i: int) -> String:
	var ranks := {1: "ace", 11: "jack", 12: "queen", 13: "king"}
	var suits := ["spades", "hearts", "clubs", "diamonds"]
	return "card-%s-%s" % [ranks.get(v, str(v)), suits[(v * 7 + i * 3) % 4]]

static func _hand_row(cards: Array, hidden := 0) -> HBoxContainer:
	var h := K.hbox(-30)
	for i in cards.size():
		var nm := _card_name(int(cards[i]), i)
		var p := PanelContainer.new()
		var s := StyleBoxFlat.new()
		s.bg_color = Color("fbfaf5")
		s.set_corner_radius_all(10)
		s.shadow_color = Color(0, 0, 0, 0.45)
		s.shadow_size = 8
		p.add_theme_stylebox_override("panel", s)
		p.custom_minimum_size = Vector2(120, 168)
		var red := nm.contains("hearts") or nm.contains("diamonds")
		p.add_child(K.icon_rect(load("res://assets/icons/cards/%s.svg" % nm), 150, Color("b3242a") if red else Color("16181c")))
		h.add_child(p)
	for i in hidden:
		var p := PanelContainer.new()
		var s := StyleBoxFlat.new()
		s.bg_color = Color("8b1e24")
		s.border_color = Color("fbfaf5")
		s.set_border_width_all(6)
		s.set_corner_radius_all(10)
		p.add_theme_stylebox_override("panel", s)
		p.custom_minimum_size = Vector2(120, 168)
		h.add_child(p)
	return h

static func open_blackjack(hud) -> void:
	var s: Control = hud._sheet("Blackjack", "Dealer stands on 17. Blackjack pays 3:2.")
	var b: VBoxContainer = s.get_meta("body")
	var state := {"bet": 25, "live": false}
	var felt := PanelContainer.new()
	var fs := StyleBoxFlat.new()
	fs.bg_color = Color("0f5132")
	fs.set_corner_radius_all(12)
	fs.content_margin_left = 24
	fs.content_margin_right = 24
	fs.content_margin_top = 18
	fs.content_margin_bottom = 18
	felt.add_theme_stylebox_override("panel", fs)
	b.add_child(felt)
	var table := K.vbox(12)
	felt.add_child(table)
	var dl := K.tag("Dealer", 22, Color(1, 1, 1, 0.7))
	var dealer := K.hbox(0)
	var pl := K.tag("You", 22, Color(1, 1, 1, 0.7))
	var mine := K.hbox(0)
	var res := K.title("", 46)
	table.add_child(dl)
	table.add_child(dealer)
	table.add_child(pl)
	table.add_child(mine)
	table.add_child(res)
	_bet_picker(b, state)
	var acts := K.hbox(12)
	b.add_child(acts)
	var show := func(r: Dictionary):
		for c in dealer.get_children(): c.queue_free()
		for c in mine.get_children(): c.queue_free()
		var d: Array = r.get("d", [])
		dealer.add_child(_hand_row(d, 1 if not r.has("res") else 0))
		mine.add_child(_hand_row(r.get("p", [])))
		pl.text = "YOU · %d" % int(r.get("v", 0))
		dl.text = "DEALER" + (" · %d" % int(r.dv) if r.has("dv") else "")
		Sfx.ui("card-place-1", -4.0)
		if r.has("res"):
			state.live = false
			var txt: String = {"bust": "BUST", "blackjack": "BLACKJACK!", "win": "YOU WIN", "push": "PUSH", "lose": "DEALER WINS"}.get(r.res, r.res)
			res.text = txt + ("  +" + Game.money(r.win) if int(r.win) > 0 else "")
			res.add_theme_color_override("font_color", K.MONEY if int(r.win) > 0 else K.TXT)
			if int(r.win) > 0: Sfx.ui("chips-stack-1", 0.0)
		else:
			state.live = true
			res.text = ""
	var call := func(a: String):
		var o := {"a": a}
		if a == "deal": o.bet = state.bet
		Net.act("bj", o, func(r):
			if r.ok: show.call(r)
			else: Game.world.reply_toast(r))
	acts.add_child(K.button("Deal", "primary", func():
		if not state.live:
			Sfx.ui("card-shuffle", -4.0)
			call.call("deal"), 180))
	acts.add_child(K.button("Hit", "secondary", func(): if state.live: call.call("hit"), 150))
	acts.add_child(K.button("Stand", "secondary", func(): if state.live: call.call("stand"), 150))
	acts.add_child(K.button("Double", "dark", func(): if state.live: call.call("double"), 150))
