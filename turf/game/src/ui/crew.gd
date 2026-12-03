class_name Crew
extends RefCounted
## Phone tab: found a crew or run yours — members, ranks, invites, crew bank, turf held.
## Turf: stand in a city block with your crew (on foot) and no rival crew there; held blocks pay the crew bank
## and street deals in them pay 15% more.

const K = preload("res://src/ui/kit.gd")

static func build(hud, page: Control) -> void:
	page.add_child(K.label("Loading…", 22, K.TXT2))
	Net.act("gang_info", {}, func(r):
		if not is_instance_valid(page): return
		for c in page.get_children(): c.queue_free()
		if not r.ok:
			page.add_child(K.label(str(r.get("e", "Not connected")), 22, K.BAD))
			return
		Game.set_gangs(r.get("gangs", []))
		Game.set_turf(r.get("turf", []))
		if r.get("g") is Dictionary: _mine(hud, page, r.g)
		else: _found(hud, page, r.get("inv")))

static func _refresh(hud, page: Control) -> void:
	for c in page.get_children(): c.queue_free()
	build(hud, page)

# --- no crew yet ---------------------------------------------------------------------------------------
static func _found(hud, page: Control, inv) -> void:
	if inv is Dictionary:
		var h := K.hbox(14)
		h.add_child(K.label("You have an invite from %s [%s]" % [inv.name, inv.tag], 26, K.ORANGE, K.f_bold))
		h.add_child(K.button("Join", "primary", func():
			Net.act("gang_join", {"g": inv.id}, func(r):
				Game.world.reply_toast(r)
				if r.ok: _refresh(hud, page)), 160))
		page.add_child(h)
	page.add_child(K.head("Found a crew", 34, K.TXT))
	page.add_child(K.para("Costs %s and needs level 5. Crews take city blocks by standing their ground in them, on foot, with no rival crew around. Held blocks pay the crew bank every 10 minutes and street deals in them pay 15%% more." % Game.money(5000), 22))
	var row := K.hbox(14)
	page.add_child(row)
	var name := LineEdit.new()
	name.placeholder_text = "Crew name"
	name.max_length = 20
	name.custom_minimum_size = Vector2(520, 64)
	row.add_child(name)
	var tag := LineEdit.new()
	tag.placeholder_text = "TAG"
	tag.max_length = 4
	tag.custom_minimum_size = Vector2(160, 64)
	row.add_child(tag)
	var col := [0]
	var sw := K.hbox(10)
	page.add_child(sw)
	var swatches: Array[Button] = []
	for i in K.CREW.size():
		var b := Button.new()
		b.custom_minimum_size = Vector2(64, 64)
		b.focus_mode = Control.FOCUS_NONE
		var st := StyleBoxFlat.new()
		st.bg_color = K.CREW[i]
		st.set_corner_radius_all(6)
		st.set_border_width_all(4 if i == 0 else 0)
		st.border_color = Color.WHITE
		for k in ["normal", "hover", "pressed"]: b.add_theme_stylebox_override(k, st.duplicate())
		var idx := i
		b.pressed.connect(func():
			col[0] = idx
			for j in swatches.size():
				for k in ["normal", "hover", "pressed"]: (swatches[j].get_theme_stylebox(k) as StyleBoxFlat).set_border_width_all(4 if j == idx else 0))
		swatches.append(b)
		sw.add_child(b)
	page.add_child(K.button("Found the crew · %s" % Game.money(5000), "primary", func():
		Net.act("gang_create", {"name": name.text.strip_edges(), "tag": tag.text.strip_edges().to_upper(), "col": col[0]}, func(r):
			if r.ok:
				hud.banner("CREW FOUNDED", "%s [%s]" % [r.g.name, r.g.tag], "hoodie")
				_refresh(hud, page)
			else: Game.world.reply_toast(r)), 420))
	_crew_list(page)

# --- your crew -----------------------------------------------------------------------------------------
static func _mine(hud, page: Control, g: Dictionary) -> void:
	var me_rank := ""
	for m in g.members:
		if m.name == Game.me.get("name", ""): me_rank = m.rank
	var head := K.hbox(16)
	page.add_child(head)
	var dot := ColorRect.new()
	dot.color = K.CREW[clampi(int(g.col), 0, K.CREW.size() - 1)]
	dot.custom_minimum_size = Vector2(18, 56)
	head.add_child(dot)
	head.add_child(K.title("%s [%s]" % [g.name, g.tag], 48))
	page.add_child(K.label("%d/12 members · %d blocks held · crew bank %s · boss %s" % [int(g.n), int(g.blocks), Game.money(g.bank), g.boss], 22, K.TXT2))
	# bank
	var bank := K.hbox(12)
	page.add_child(bank)
	for amt in [100, 1000]:
		bank.add_child(K.button("Put in %s" % Game.money(amt), "secondary", func():
			Net.act("gang_bank", {"n": amt}, func(r):
				Game.world.reply_toast(r)
				if r.ok: _refresh(hud, page)), 230))
	if me_rank == "boss":
		bank.add_child(K.button("Take out %s" % Game.money(1000), "dark", func():
			Net.act("gang_bank", {"n": -1000}, func(r):
				Game.world.reply_toast(r)
				if r.ok: _refresh(hud, page)), 250))
	# invite people nearby
	if me_rank in ["boss", "lt"]:
		var near := []
		var pl: Player = Game.world.player
		for id in Game.world.remotes:
			var rp: RemotePlayer = Game.world.remotes[id]
			if rp.crew == "" and rp.global_position.distance_to(pl.global_position) < 40.0: near.append(rp)
		if not near.is_empty():
			page.add_child(K.head("Invite someone nearby", 28, K.TXT))
			var row := HFlowContainer.new()
			row.add_theme_constant_override("h_separation", 12)
			page.add_child(row)
			for rp in near:
				var pid: int = rp.id
				row.add_child(K.button(rp.pname, "secondary", func():
					Net.act("gang_invite", {"id": pid}, func(r):
						if r.ok: Game.world.hud.toast("Invite sent", "good")
						else: Game.world.reply_toast(r)), 220))
		else:
			page.add_child(K.label("To invite someone, stand near them (or look at them and tap Invite).", 20, K.TXT2))
	# members
	page.add_child(K.head("Members", 28, K.TXT))
	for m in g.members:
		var h := K.hbox(14)
		var l := K.label("%s  ·  LV %d  ·  %s%s" % [m.name, int(m.lvl), {"boss": "BOSS", "lt": "LIEUTENANT", "member": "MEMBER"}.get(m.rank, m.rank), "  ·  online" if m.on else ""], 24, K.TXT if m.on else K.TXT2, K.f_bold)
		l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		h.add_child(l)
		var mine: bool = m.name == Game.me.get("name", "")
		if me_rank == "boss" and not mine:
			var nm: String = m.name
			h.add_child(K.button("Demote" if m.rank == "lt" else "Make lieutenant", "dark", func():
				Net.act("gang_rank", {"name": nm}, func(r):
					Game.world.reply_toast(r)
					if r.ok: _refresh(hud, page)), 250))
		if not mine and (me_rank == "boss" or (me_rank == "lt" and m.rank == "member")):
			var nm2: String = m.name
			h.add_child(K.button("Kick", "dark", func():
				Net.act("gang_kick", {"name": nm2}, func(r):
					Game.world.reply_toast(r)
					if r.ok: _refresh(hud, page)), 140))
		page.add_child(h)
	page.add_child(K.para("Turf: stand in a block with your crew, on foot. Alone it takes about 75 seconds; two or three of you go faster. A rival crew in the block freezes it. Held blocks pay %s each every 10 minutes while one of you is around." % Game.money(30), 20))
	page.add_child(K.button("Leave the crew", "dark", func():
		Net.act("gang_leave", {}, func(r):
			Game.world.reply_toast(r)
			if r.ok: _refresh(hud, page)), 280))
	_crew_list(page)

static func _crew_list(page: Control) -> void:
	if Game.gangs.is_empty(): return
	page.add_child(K.head("Crews in Port Calder", 28, K.TXT))
	var list: Array = Game.gangs.values()
	list.sort_custom(func(a, b): return int(a.get("blocks", 0)) > int(b.get("blocks", 0)))
	for g in list:
		var l := K.label("[%s] %s · %d members · %d blocks" % [g.tag, g.name, int(g.n), int(g.get("blocks", 0))], 22, K.CREW[clampi(int(g.col), 0, K.CREW.size() - 1)], K.f_bold)
		page.add_child(l)
