class_name Tests
extends RefCounted
## Automated runs with screenshots (TURF_TEST=menu|play, TURF_SHOTS=dir, TURF_SERVER=ws://...).

static var shots_dir := ""
static var _back := 0                 # "back" part: 1 = left the world, waiting for the title screen

static func mem(tag: String) -> void:
	print("MEM ", tag, " static=", int(Performance.get_monitor(Performance.MEMORY_STATIC) / 1e6), "MB objs=", Performance.get_monitor(Performance.OBJECT_COUNT), " nodes=", Performance.get_monitor(Performance.OBJECT_NODE_COUNT), " vmem=", int(Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED) / 1e6), "MB")

static func shot(tree: SceneTree, name: String) -> void:
	if DisplayServer.get_name() == "headless":      # nothing is drawn: frame_post_draw never comes
		await tree.process_frame
		print("SHOT ", name, " (skipped, headless)")
		return
	await tree.process_frame
	await tree.process_frame
	await RenderingServer.frame_post_draw
	var img := tree.root.get_viewport().get_texture().get_image()
	img.save_png("%s/%s.png" % [shots_dir, name])
	print("SHOT ", name)

static func wait(tree: SceneTree, s: float) -> void:
	await tree.create_timer(s).timeout

static func run(main) -> void:
	shots_dir = OS.get_environment("TURF_SHOTS")
	if shots_dir == "": shots_dir = "/tmp/turf_shots"
	DirAccess.make_dir_recursive_absolute(shots_dir)
	var tree: SceneTree = main.get_tree()
	var mode := Game.test_mode
	if OS.get_environment("TURF_QUALITY") != "": Game.set_preset(int(OS.get_environment("TURF_QUALITY")))
	if OS.get_environment("TURF_AO") == "0": Game.settings.ao = false
	if OS.get_environment("TURF_ISH") != "": Game.settings.ishadows = int(OS.get_environment("TURF_ISH"))
	tree.root.scaling_3d_scale = 0.5
	City.near_override = 140.0
	if _back == 1:
		await _back_to_world(main, tree)
		return
	if _back == 2:
		await wait(tree, 1.5)
		print("BACK logout -> title: ", main.state == "menu", " holo closed: ", not Holo.is_open(), " city: ", Game.city.is_inside_tree(), " 3d on: ", not tree.root.disable_3d)
		if OS.get_environment("TURF_ORPHANS") != "": Node.print_orphan_nodes()
		tree.quit()
		return
	# let the background city stream in
	await Game.city.build_all_near(Vector3(-8, 0, -5))
	await wait(tree, 1.0)
	if mode == "fit":
		_fit_size(tree)
		await wait(tree, 0.3)
		var vr: Rect2 = main.get_viewport().get_visible_rect()
		print("FIT screen %s" % vr)
		main._menu()
		await wait(tree, 0.5)
		_fit("menu", main.ui, vr)
		for variant in ["new", "login", "existing"]:
			Game.token = "x" if variant == "existing" else ""
			main.login_mode = variant == "login"
			main._creator()
			await wait(tree, 0.6)
			_fit("creator " + variant, main.ui, vr)
		Game.token = ""
		main.login_mode = false
		main._howto()
		await wait(tree, 0.4)
		_fit("how to play", main.ui, vr)
		main._credits()
		await wait(tree, 0.4)
		_fit("credits", main.ui, vr)
		main._menu()
		await wait(tree, 0.3)
		main._settings()
		await wait(tree, 1.0)
		if Holo.inst:
			for t in ["Graphics", "Audio", "Controls", "Gameplay", "Account"]:
				_press(Holo.inst.ui_root, t)
				await wait(tree, 0.4)
				_fit("settings " + t, Holo.inst.ui_root, Rect2(Vector2.ZERO, Holo.inst.ui_root.size))
		print("FIT TITLE %s" % ("OK" if fit_fails == 0 else "FAILED %d" % fit_fails))
		tree.quit()
		return
	if mode == "menu":
		await shot(tree, "01_menu")
		main._creator()
		await wait(tree, 1.0)
		await shot(tree, "02_creator")
		if OS.get_environment("TURF_MENU_ONLY") == "creator":
			Game.token = "x"
			main._creator()
			await wait(tree, 1.0)
			await shot(tree, "02b_creator_existing")
			Game.token = ""
			tree.quit()
			return
		main._howto()
		await wait(tree, 0.4)
		await shot(tree, "03_howto")
		main._menu()
		await wait(tree, 0.3)
		var st: Control = SettingsUI.open(main.ui)
		await wait(tree, 0.8)
		await shot(tree, "04_settings_graphics")
		var tabs: Control = st.get_child(2)
		for i in [1, 2, 3, 4]:
			(tabs.get_child(i) as Button).pressed.emit()
			await wait(tree, 0.6)
			await shot(tree, "05_settings_%d" % i)
		st.queue_free()
		var ld := Loading.begin("Port Calder", "Building the city", Loading.capture(tree.root.get_viewport()))
		ld.step(0.48)
		await wait(tree, 1.5)
		await shot(tree, "06_loading")
		Loading.close_now()
		tree.quit()
		return
	if mode == "play":
		Game.token = ""
		Game.name_ = "Tester%d" % (randi() % 9000 + 1000)
		main._pass = "test1234"
		main._connect()
		var t0 := Time.get_ticks_msec()
		while Game.world == null and Time.get_ticks_msec() - t0 < 120000: await tree.process_frame
		if Game.world == null:
			print("FAIL no world")
			tree.quit(1)
			return
		await _play(tree)
		if _back == 1: return
		await Game.quit_clean()

static func _back_to_world(main, tree: SceneTree) -> void:
	if not (is_instance_valid(Game.city) and Game.city.is_inside_tree()):
		print("FAIL city missing on the title screen")
		tree.quit(1)
		return
	print("BACK title ok")
	main._howto()
	await wait(tree, 0.5)
	Game.go_back()
	await wait(tree, 0.3)
	print("BACK how-to -> title: ", main.state == "menu")
	main._settings()
	await wait(tree, 0.8)
	Game.go_back()
	await wait(tree, 0.8)
	print("BACK settings -> title: ", main.state == "menu", " holo closed: ", not Holo.is_open())
	await wait(tree, 1.0)
	_back = 2
	main._connect()
	var t0 := Time.get_ticks_msec()
	while Game.world == null and Time.get_ticks_msec() - t0 < 60000: await tree.process_frame
	if Game.world == null:
		print("FAIL no world after coming back")
		tree.quit(1)
		return
	while Loading.inst != null and Time.get_ticks_msec() - t0 < 120000: await tree.process_frame
	await wait(tree, 2.0)
	print("BACK OK world again, city in world: ", Game.city.get_parent() == Game.world)
	# log out from the phone's settings
	Game.world.hud.open_phone()
	await wait(tree, 0.6)
	_press(Holo.inst.ui_root, "Settings")
	await wait(tree, 0.5)
	_press(Holo.inst.ui_root, "Account")
	await wait(tree, 0.5)
	if not _press(Holo.inst.ui_root, "Log out"):
		print("FAIL no log out")
		tree.quit(1)

## Buttons, text fields and scroll areas on show that stick out of the screen rect (a control inside a scroll
## area is fine as long as the scroll area itself is on screen). Returns one line per problem.
static func _offscreen(root: Node, vr: Rect2) -> Array:
	var out := []
	for c in root.find_children("*", "Control", true, false):
		var ctl := c as Control
		if not ctl.is_visible_in_tree(): continue
		if not (ctl is BaseButton or ctl is LineEdit or ctl is ScrollContainer or ctl is Slider): continue
		var p := ctl.get_parent()
		var scrolled := false
		while p != null and p != root:
			if p is ScrollContainer:
				scrolled = true
				break
			p = p.get_parent()
		if scrolled: continue
		var r := ctl.get_global_rect()
		if r.size.x < 1.0 or r.size.y < 1.0: continue
		if not vr.grow(2.0).encloses(r):
			out.append("%s '%s' %s" % [ctl.get_class(), str(ctl.get("text")) if ctl.get("text") != null else ctl.name, r])
	return out

## The phone's screen shape for the fit checks (TURF_FIT_SIZE, default a 20:9 phone like Dinis's: 2576x1159).
static func _fit_size(tree: SceneTree) -> void:
	var sz := OS.get_environment("TURF_FIT_SIZE")
	if sz == "": sz = "2576x1159"
	var p := sz.split("x")
	tree.root.size = Vector2i(int(p[0]), int(p[1]))

static var fit_fails := 0
static func _fit(tag: String, root: Node, vr: Rect2) -> void:
	var bad := _offscreen(root, vr)
	if bad.is_empty():
		print("FIT ok   %s" % tag)
		return
	fit_fails += 1
	print("FIT FAIL %s (%d): %s" % [tag, bad.size(), " | ".join(bad.slice(0, 6))])

static func _look(pl: Player, at: Vector3) -> void:
	var d := at - pl.cam.global_position
	pl.yaw = atan2(-d.x, -d.z)
	pl.pitch = atan2(d.y, Vector2(d.x, d.z).length())

static func _visual(tree: SceneTree) -> void:
	var w = Game.world
	var pl: Player = w.player
	var b: Dictionary
	for bb in Game.city.data.buildings:
		if bb.kind == "apt" and bb.levels.size() > 5: b = bb; break
	var xf: Transform3D = Game.city.building_xform(b)
	for h in [14.0, 19.0, 22.5]:
		Game.hour_override = h
		pl.teleport(xf * Vector3(10, 0.1, b.d / 2.0 + 9.0), 0)
		await Game.city.build_all_near(pl.global_position)
		_look(pl, xf * Vector3(-4, 6, 0))
		await wait(tree, 2.0)
		await shot(tree, "30_street_%02d" % int(h))
		print("STATS street %d draws=%d prims=%.2fM objs=%d" % [int(h), int(Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME)), Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME) / 1e6, int(Performance.get_monitor(Performance.RENDER_TOTAL_OBJECTS_IN_FRAME))])
	Game.hour_override = 13.0
	pl.teleport(xf * Vector3(0, 0.1, b.d / 2.0 - 1.5), 0)
	await wait(tree, 1.0)
	_look(pl, xf * Vector3(0, 1.2, -b.d / 2.0))
	await wait(tree, 1.5)
	await shot(tree, "31_lobby")
	var u: Dictionary = Game.city.units[b.units[3]]
	var r: Array = u.rect
	var lvy: float = b.levels[int(u.level)].y
	pl.teleport(xf * Vector3(minf(r[0], r[2]) + 0.8, lvy + 0.1, minf(r[1], r[3]) + 0.8), 0)
	await wait(tree, 1.0)
	_look(pl, xf * Vector3((r[0] + r[2]) / 2.0, lvy + 0.8, maxf(r[1], r[3])))
	await wait(tree, 2.0)
	await shot(tree, "32_apartment")
	Game.hour_override = 22.0
	await wait(tree, 1.5)
	await shot(tree, "33_apartment_night")
	print("VISUAL OK")

static func act(t: String, o: Dictionary) -> Dictionary:
	var res := {"done": false}
	Net.act(t, o, func(r):
		res.r = r
		res.done = true)
	var tree := Engine.get_main_loop() as SceneTree
	var t0 := Time.get_ticks_msec()
	while not res.done and Time.get_ticks_msec() - t0 < 40000: await tree.process_frame
	if not res.get("r", {}).get("ok", false): print("ACT FAIL ", t, " ", res.get("r", {}).get("e", "timeout"))
	return res.get("r", {})

static func _goto_shop(pl: Player, kind: String) -> void:
	for b in Game.city.data.buildings:
		if b.get("extra", {}).get("shop", "") == kind:
			pl.teleport(Game.city.building_xform(b) * Vector3(0, 0.1, 0), 0)
			pl._send = 0.0
			await wait(pl.get_tree(), 0.4)
			return

static func _flow(tree: SceneTree) -> void:
	var w = Game.world
	var pl: Player = w.player
	Game.hour_override = 13.0
	mem("start")
	await _goto_shop(pl, "growshop")
	mem("growshop")
	await act("buy", {"k": "pot", "n": 3})
	await act("buy", {"k": "seed_og", "n": 3})
	await act("buy", {"k": "grow_lamp", "n": 1})
	await act("buy", {"k": "baggies", "n": 20})
	await _goto_shop(pl, "electronics")
	await act("buy", {"k": "miner_2", "n": 1})
	await _goto_shop(pl, "hardware")
	await act("buy", {"k": "bat", "n": 1})
	# claim the first studio of an apartment building
	var u: Dictionary
	for uu in Game.city.data.units:
		if uu.type == "apartment" and not Game.claims.has(uu.id): u = uu; break
	var b: Dictionary = Game.city.buildings[u.b]
	var xf: Transform3D = Game.city.building_xform(b)
	var lvy: float = b.levels[int(u.level)].y
	var r: Array = u.rect
	pl.teleport(xf * Vector3((r[0] + r[2]) / 2.0, lvy + 0.1, (r[1] + r[3]) / 2.0), 0)
	await wait(tree, 0.5)
	mem("before claim")
	await act("claim", {"u": u.id})
	var cx: float = (r[0] + r[2]) / 2.0
	var cz: float = (r[1] + r[3]) / 2.0
	var ids := []
	for k in 3:
		var res := await act("place", {"u": u.id, "k": "pot", "x": cx - 1.0 + k * 0.7, "y": lvy, "z": cz - 1.0, "r": 0})
		ids.append(res.get("id", ""))
	await act("place", {"u": u.id, "k": "grow_lamp", "x": cx - 0.3, "y": lvy, "z": cz - 1.8, "r": 0})
	await act("place", {"u": u.id, "k": "miner_2", "x": cx + 1.5, "y": lvy, "z": cz - 1.2, "r": 0})
	for k in 2: await act("plant", {"u": u.id, "id": ids[k], "seed": "seed_og"})
	await act("water", {"u": u.id, "id": ids[0]})
	mem("placed")
	await wait(tree, 6.0)
	mem("after wait")
	pl.teleport(xf * Vector3(cx, lvy + 0.1, cz + 1.4), 0)
	_look(pl, xf * Vector3(cx, lvy + 0.4, cz - 1.2))
	await wait(tree, 2.0)
	await shot(tree, "40_grow_room")
	pl.equip("bat")
	await wait(tree, 1.0)
	await shot(tree, "41_holding_bat")
	pl.equip("bat")
	pl.channel(3.0, "Watering", func(): pass)
	await wait(tree, 1.4)
	await shot(tree, "41b_progress_ring")
	await wait(tree, 2.0)
	# street with people, then a car
	var bl: Dictionary = Game.city.data.blocks[17]
	var rr: Array = bl.rect
	pl.teleport(Vector3(rr[0] + 10, 0.1, rr[3] + 1.5), 0)
	_look(pl, Vector3(rr[0] + 30, 1.5, rr[3] + 1.5))
	await Game.city.build_all_near(pl.global_position)
	await wait(tree, 4.0)
	await shot(tree, "42_sidewalk_people")
	var back_to := pl.global_position
	for poi in Game.city.data.pois:
		if poi.t == "cars":
			pl.teleport(Vector3(poi.p[0], 0.3, poi.p[1] - 2.0), 0.0)
			await wait(tree, 0.6)
	await act("buycar", {"k": "sedan"})
	pl.teleport(back_to, pl.yaw)
	await wait(tree, 0.6)
	w.spawn_my_car("sedan")
	await wait(tree, 1.5)
	_look(pl, w.my_car.global_position + Vector3(0, 0.8, 0))
	await wait(tree, 1.0)
	await shot(tree, "43_car")
	pl.enter_car(w.my_car)
	w.my_car.throttle_in = 1.0
	await wait(tree, 2.5)
	w.my_car.throttle_in = 0.0
	await shot(tree, "44_driving")
	pl.exit_car()
	print("FLOW OK")

static func _press(root: Node, label: String) -> bool:
	for b in root.find_children("*", "Button", true, false):
		if (b as Button).text.to_upper().begins_with(label.to_upper()) and not (b as Button).disabled:
			(b as Button).pressed.emit()
			return true
	print("SMOKE no button ", label)
	return false

## Opens every panel, tab, setting and casino game through the real UI code; errors show in the log.
static func _smoke(tree: SceneTree) -> void:
	var w = Game.world
	var hud = w.hud
	print("SMOKE start")
	for k in ["growshop", "electronics", "hardware", "market", "food", "bar", "pawn"]:
		hud.open_shop(k, k)
		await wait(tree, 0.25)
		print("SMOKE shop ", k, " ok")
	for p in ["bank", "locker", "police", "jobs", "cars", "clothing", "pawn", "cashier"]:
		hud.open_panel(p)
		await wait(tree, 0.25)
		print("SMOKE panel ", p, " ok")
	# casino games, with a play each
	Casino.open_slots(hud)
	await wait(tree, 0.3)
	_press(Holo.inst.ui_root, "Spin")
	await wait(tree, 2.5)
	Casino.open_roulette(hud)
	await wait(tree, 0.3)
	_press(Holo.inst.ui_root, "Red")
	await wait(tree, 0.2)
	_press(Holo.inst.ui_root, "Spin")
	await wait(tree, 4.0)
	Casino.open_blackjack(hud)
	await wait(tree, 0.3)
	_press(Holo.inst.ui_root, "Deal")
	await wait(tree, 1.5)
	_press(Holo.inst.ui_root, "Stand")
	await wait(tree, 2.0)
	print("SMOKE casino ok")
	# phone: every tab
	hud.open_phone()
	await wait(tree, 0.3)
	for t in ["Pockets", "My places", "Crypto", "Cars", "Progress", "Crew", "Map"]:
		_press(Holo.inst.ui_root, t)
		await wait(tree, 0.5 if t == "Crew" else 0.3)
	print("SMOKE phone ok")
	# crew: found one from the Crew tab form
	_press(Holo.inst.ui_root, "Crew")
	await wait(tree, 0.8)
	var les: Array = Holo.inst.ui_root.find_children("*", "LineEdit", true, false)
	if les.size() >= 2:
		(les[0] as LineEdit).text = "Smoke Crew %d" % (randi() % 1000)
		(les[1] as LineEdit).text = "S%d" % (randi() % 100)
		_press(Holo.inst.ui_root, "Found the crew")
		await wait(tree, 1.0)
	print("SMOKE crew ", Game.my_gang() != "", " tag=", Game.crew_tag(Game.my_gang()))
	hud._update_turf()
	print("SMOKE turf chip '", hud.turf_l.text, "'")
	# workbench panel and crafting rows
	Crafting.open(hud)
	await wait(tree, 0.4)
	var crafts := 0
	for b in Holo.inst.ui_root.find_children("*", "Button", true, false):
		if (b as Button).text.to_upper().begins_with("CRAFT"): crafts += 1
	print("SMOKE workbench rows ", crafts)
	hud.close_sheet()
	await wait(tree, 0.4)
	# search the nearest street bin
	var pl: Player = w.player
	var bins: Array = Game.city.data.furniture.filter(func(f): return f[0] == "street_bin")
	pl.teleport(Vector3(bins[0][1] + 0.9, 0.3, bins[0][2]), 0.0)
	await wait(tree, 0.4)
	pl.search({"bin": 0}, "bin")
	await wait(tree, 3.2)
	print("SMOKE searched bin, toast seen")
	# first-person arms: swap through items, swing, eat
	for k in ["bat", "pistol", "knife", ""]:
		pl.held = k
		await wait(tree, 0.5)
		pl.attack()
		await wait(tree, 0.6)
	pl.arms.eat("burger")
	await wait(tree, 1.8)
	print("SMOKE arms ok shown='", pl.arms.shown, "'")
	# pedestrians: a punch reaches them, enough hits knock one out, it can be searched once (server pays)
	var ped = null
	for c in Game.world.find_children("*", "Node3D", true, false):
		if c.get("nid") != null and c.has_method("hurt"):
			ped = c
			break
	if ped:
		pl.teleport(ped.global_position + ped.global_basis.z * 1.2, 0)
		pl.held = ""
		var hit := false
		for i in 6:
			pl.teleport(ped.global_position + ped.global_basis.z * 1.0, 0)
			await tree.physics_frame
			var to: Vector3 = ped.global_position + Vector3(0, 1.3, 0) - pl.cam.global_position
			pl.yaw = atan2(-to.x, -to.z)
			pl.rotation.y = pl.yaw
			pl.pitch = atan2(to.y, Vector2(to.x, to.z).length())
			pl.head.rotation.x = pl.pitch
			await tree.physics_frame
			pl._attack_cd = 0.0
			pl.attack()
			await wait(tree, 0.25)
			if ped.down > 0.0:
				hit = true
				break
		print("SMOKE npc knocked out=", hit, " hp=", ped.hp)
		if hit:
			var m0 := int(Game.me.get("cash", 0))
			ped._use()
			await wait(tree, 1.5)
			print("SMOKE npc mugged cash+", int(Game.me.get("cash", 0)) - m0, " searched=", ped.searched)
			var r2 := await act("mug", {"npc": "again"})
			print("SMOKE npc second mug refused=", not r2.get("ok", true), " ", r2.get("e", ""))
	else:
		print("SMOKE npc none nearby")
	# wardrobe from the phone: opens, tabs work, a free change is worn
	Wardrobe.open(hud, false)
	await wait(tree, 0.5)
	for t in ["Legs", "Feet", "Head", "Hair", "Top"]:
		_press(Holo.inst.ui_root, t)
		await wait(tree, 0.25)
	var lk: Dictionary = CharKit.normalize(Game.me.look).duplicate(true)
	lk.w.top = ["tee", "navy"]
	var rr := await act("look", {"look": lk})
	await wait(tree, 0.4)
	print("SMOKE wardrobe look ok=", rr.get("ok", false), " top=", Game.me.look.w.top)
	hud.close_sheet()
	await wait(tree, 0.3)
	print("SMOKE objectives step='", hud.objectives.cur, "' target=", hud.objectives.target != null)
	# settings: every tab and every choice on the graphics page
	hud.open_phone()
	await wait(tree, 0.4)
	_press(Holo.inst.ui_root, "Settings")
	await wait(tree, 0.4)
	for t in ["Audio", "Controls", "Gameplay", "Account", "Graphics"]:
		_press(Holo.inst.ui_root, t)
		await wait(tree, 0.3)
	var q0 := int(Game.settings.quality)
	for preset in ["Low", "Medium", "High", "Ultra"]:
		_press(Holo.inst.ui_root, preset)
		await wait(tree, 0.3)
	for opt in ["Off", "FXAA", "MSAA 2x", "MSAA 4x", "30", "90", "Max", "60", "Low", "High", "1 lamp", "2 lamps"]:
		_press(Holo.inst.ui_root, opt)
		await wait(tree, 0.15)
	Game.set_preset(q0)
	print("SMOKE settings ok q=", Game.settings.quality)
	hud.close_sheet()
	await wait(tree, 0.4)
	# chat with the keyboard path
	hud.open_chat()
	await wait(tree, 0.3)
	for le in Holo.inst.ui_root.find_children("*", "LineEdit", true, false):
		(le as LineEdit).text = "hello from the smoke test"
		(le as LineEdit).text_submitted.emit((le as LineEdit).text)
	await wait(tree, 0.4)
	print("SMOKE chat ok")
	# claim dialog, seed picker, elevator panel without riding
	var u: Dictionary = Game.city.data.units[5]
	hud.confirm_claim(u.id)
	await wait(tree, 0.3)
	hud.open_seed_picker(u.id, "nope")
	await wait(tree, 0.3)
	hud.close_sheet()
	await wait(tree, 0.4)
	# feedback widgets
	hud.toast("Toast", "good")
	hud.banner("BANNER", "sub", "padlock")
	hud.xp_popup(25, "test")
	hud.alert({"k": "crime", "why": "Assault", "name": "X"})
	hud.alert({"k": "breakin", "m": "Someone is picking your lock"})
	hud.hurt(30)
	hud.feed("feed line")
	hud.set_progress(0.5, "Testing")
	await wait(tree, 0.3)
	hud.set_progress(-1)
	# full-screen states
	hud.show_jail(3, 10, 1, "Officer")
	await wait(tree, 0.6)
	hud.close_sheet()
	await wait(tree, 0.4)
	hud.show_down("Someone")
	await wait(tree, 0.6)
	hud.close_sheet()
	await wait(tree, 0.4)
	print("SMOKE states ok")
	# driving controls on/off
	hud.set_driving(true)
	await wait(tree, 0.2)
	hud.set_driving(false)
	print("SMOKE DONE holo=", Holo.is_open(), " 3d_off=", tree.root.disable_3d, " sheet=", hud.sheet)

## Rides the elevator up and down through the real UI path (panel button → ride).
static func _elevator(tree: SceneTree) -> void:
	var w = Game.world
	var pl: Player = w.player
	var b: Dictionary
	for bb in Game.city.data.buildings:
		if bb.kind == "apt" and bb.levels.size() > 4: b = bb; break
	var xf: Transform3D = Game.city.building_xform(b)
	for hop in [[0, 3], [3, 1], [1, 0]]:
		var from: int = hop[0]
		pl.teleport(xf * Vector3(0, float(b.levels[from].y) + 0.1, -b.d / 2.0 + 2.6), 0)
		await wait(tree, 1.0)
		var lvl: Node3D = w.interiors.levels.get("%s:%d" % [b.id, from])
		var e: Elevator = null
		if lvl:
			for c in lvl.get_children():
				if c is Elevator: e = c
		print("ELEV at level ", from, " found=", e != null)
		if e == null: continue
		w.hud.open_elevator(e)
		await wait(tree, 0.8)
		var btn: Button = null
		for c in Holo.inst.ui_root.find_children("*", "Button", true, false):
			if (c as Button).text.begins_with(str(b.levels[hop[1]].name).to_upper()): btn = c
		print("ELEV button ", btn.text if btn else "none")
		if btn: btn.pressed.emit()
		await wait(tree, 2.5)
		print("ELEV after ride y=", snappedf(pl.global_position.y, 0.1), " want=", b.levels[hop[1]].y, " fade=", snappedf(w.hud.fade_rect.color.a, 0.01), " holo=", Holo.is_open(), " 3d_off=", tree.root.disable_3d)
	# interaction prompt with buttons (Claim) must sit centred on screen
	var door: Door = null
	for lk in w.interiors.levels:
		for c in w.interiors.levels[lk].get_children():
			if c is Door and c.unit != "" and not Game.claims.has(c.unit): door = c
	if door:
		pl.target = door
		w.hud._last_prompt = ""
		w.hud._update_prompt()
		await tree.process_frame
		var r: Rect2 = w.hud.prompt_box.get_global_rect()
		var vs: Vector2 = w.hud.root.size
		print("PROMPT rect=", r, " screen=", vs, " inside=", r.position.x >= 0 and r.end.x <= vs.x and r.end.y <= vs.y, " centred=", absf(r.get_center().x - vs.x / 2.0) < 4.0)
	await shot(tree, "80_after_elevator")
	print("ELEV DONE")

## The 3D menu screen: open, tap a tab through the curved-screen mapping, swap, close.
static func _holo(tree: SceneTree) -> void:
	var w = Game.world
	var pl: Player = w.player
	Game.hour_override = 18.5
	await Game.city.build_all_near(pl.global_position)
	await wait(tree, 1.0)
	w.hud.open_phone()
	await wait(tree, 1.5)
	await shot(tree, "70_holo_phone")
	var h: Holo = Holo.inst
	# find the "Settings" tab button in the panel and tap its centre via the screen mapping
	var target: Button = null
	for b in h.ui_root.find_children("*", "Button", true, false):
		if (b as Button).text == "SETTINGS": target = b
	if target:
		var c := target.get_global_rect().get_center()          # panel canvas coords
		var uv := c / h.ui_root.size
		var th := (uv.x - 0.5) * 2.0 * h.A
		var p3 := h.screen.global_transform * Vector3(Holo.R * sin(th), (0.5 - uv.y) * h.H, -Holo.R * cos(th))
		var sp := h.cam.unproject_position(p3) * h.catcher.size / Vector2(h.world_vp.size)
		for pressed in [true, false]:
			var ev := InputEventMouseButton.new()
			ev.button_index = MOUSE_BUTTON_LEFT
			ev.pressed = pressed
			ev.position = sp
			h._on_input(ev)
			await tree.process_frame
		print("HOLO tapped Settings at ", sp)
	await wait(tree, 1.2)
	await shot(tree, "71_holo_settings")
	# drag the settings list up, starting on a button: it must scroll and not press the button
	var sc: ScrollContainer = null
	for c in h.ui_root.find_children("*", "ScrollContainer", true, false): sc = c
	var before := sc.scroll_vertical if sc else -1
	var q0: int = int(Game.settings.quality)
	var start := Vector2(1100, 470)
	var ev0 := InputEventMouseButton.new()
	ev0.button_index = MOUSE_BUTTON_LEFT
	ev0.pressed = true
	ev0.position = start
	h._on_input(ev0)
	for k in 12:
		var mv := InputEventMouseMotion.new()
		mv.position = start - Vector2(0, 25 * (k + 1))
		mv.relative = Vector2(0, -25)
		mv.button_mask = MOUSE_BUTTON_MASK_LEFT
		h._on_input(mv)
		await tree.process_frame
	var ev1 := InputEventMouseButton.new()
	ev1.button_index = MOUSE_BUTTON_LEFT
	ev1.pressed = false
	ev1.position = start - Vector2(0, 300)
	h._on_input(ev1)
	await wait(tree, 0.6)
	print("HOLO scroll before=", before, " after=", sc.scroll_vertical if sc else -1, " preset unchanged=", int(Game.settings.quality) == q0)
	await shot(tree, "71b_holo_scrolled")
	w.hud.close_sheet()
	await wait(tree, 0.8)
	await shot(tree, "72_holo_closed")
	# menus with the 3D character, crew and workbench
	pl.held = "bat"
	await wait(tree, 0.6)
	Phone.open(w.hud, "pockets")
	await wait(tree, 1.5)
	await shot(tree, "73_pockets_3d")
	w.hud.open_panel("clothing")
	await wait(tree, 1.5)
	await shot(tree, "74_clothing_3d")
	Phone.open(w.hud, "crew")
	await wait(tree, 1.5)
	await shot(tree, "75_crew")
	Crafting.open(w.hud)
	await wait(tree, 1.2)
	await shot(tree, "76_workbench")
	w.hud.close_sheet()
	await wait(tree, 0.8)
	print("HOLO OK sheet=", w.hud.sheet, " open=", Holo.is_open(), " 3d_disabled=", tree.root.disable_3d)

## Walks the streets and into buildings, logging frame times (CPU side): spikes = hitches.
static func _perf(tree: SceneTree) -> void:
	var w = Game.world
	var pl: Player = w.player
	print("PERF world ready, waiting loading")
	var tw0 := Time.get_ticks_msec()
	while Loading.inst != null and Time.get_ticks_msec() - tw0 < 60000: await tree.process_frame
	print("PERF loading done ", Time.get_ticks_msec() - tw0, "ms")
	var xs: Array = []
	for r in Game.city.data.roads:
		if absf(float(r.a[0]) - float(r.b[0])) < 0.1: xs.append(float(r.a[0]))
	xs.sort()
	var path: Array = []
	# along two avenues on the sidewalk, then through an apartment lobby and up the floors
	for x in [xs[2] + 7.5, xs[4] + 7.5]:
		for k in 60: path.append(Vector3(x, 0.1, -170.0 + k * 5.5))
	var worst := 0.0
	var spikes := 0
	var frames := 0
	var sum := 0.0
	var t0 := Time.get_ticks_msec()
	var last := Time.get_ticks_usec()
	var pi := 0
	for p in path:
		pi += 1
		if pi % 20 == 0: print("PERF step ", pi, " worst ", worst)
		pl.teleport(p, 0)
		for f in 3:
			await tree.process_frame
			var now := Time.get_ticks_usec()
			var ms := (now - last) / 1000.0
			last = now
			frames += 1
			sum += ms
			if ms > worst: worst = ms
			if ms > 50.0:
				spikes += 1
				print("PERF spike %.0fms at step %d (levels %d, queue %d, chunks %d, active %d)" % [ms, pi, w.interiors.levels.size(), w.interiors._queue.size(), Game.city.ready_chunks, w.interiors.active.size()])
	print("PERF frames=%d avg=%.1fms worst=%.1fms spikes(>50ms)=%d time=%ds levels=%d queue=%d" % [frames, sum / frames, worst, spikes, (Time.get_ticks_msec() - t0) / 1000, w.interiors.levels.size(), w.interiors._queue.size()])
	print("PERF memory: static %d MB, video %d MB (textures %d MB, buffers %d MB), objects %d, nodes %d" % [OS.get_static_memory_usage() / 1048576, Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED) / 1048576, Performance.get_monitor(Performance.RENDER_TEXTURE_MEM_USED) / 1048576, Performance.get_monitor(Performance.RENDER_BUFFER_MEM_USED) / 1048576, Performance.get_monitor(Performance.OBJECT_COUNT), Performance.get_monitor(Performance.OBJECT_NODE_COUNT)])
	mem("perf end")

## Plan views (no ceilings, no city shell) and a first-person look of sample units of each kind and style.
static func _interiors(tree: SceneTree) -> void:
	var w = Game.world
	var pl: Player = w.player
	Game.hour_override = 13.0
	Interiors.no_ceiling = OS.get_environment("TURF_PLAN") != ""
	var want := {}
	var picks := []
	for u in Game.city.data.units:
		var b: Dictionary = Game.city.buildings[u.b]
		var key: String = u.type + ":" + str(b.get("extra", {}).get("style", "-"))
		var only := OS.get_environment("TURF_ONLY")
		if want.has(key) or (only == "" and u.type == "warehouse"): continue
		if only != "" and not (u.type in only.split(",")): continue
		want[key] = true
		picks.append(u)
		if OS.get_environment("TURF_MAX") != "" and picks.size() >= int(OS.get_environment("TURF_MAX")): break
	for u in picks:
		var b: Dictionary = Game.city.buildings[u.b]
		var xf: Transform3D = Game.city.building_xform(b)
		var lvy: float = b.levels[int(u.level)].y
		var r: Array = u.rect
		var c := Vector3((r[0] + r[2]) / 2.0, lvy, (r[1] + r[3]) / 2.0)
		pl.teleport(xf * (c + Vector3(0, 0.1, 0)), 0)
		await wait(tree, 1.2)
		var tag: String = "%s_%s_%s" % [u.type, b.get("extra", {}).get("style", "-"), u.id]
		if Interiors.no_ceiling:
			Game.city.visible = false
			var root: Node3D = w.interiors.active.get(b.id)
			var cam := Camera3D.new()
			w.add_child(cam)
			cam.projection = Camera3D.PROJECTION_ORTHOGONAL
			cam.size = maxf(absf(r[2] - r[0]), absf(r[3] - r[1])) + 1.0
			cam.global_transform = Transform3D(Basis(), xf * (c + Vector3(0, 8.0, 0)))
			cam.look_at(xf * c, xf.basis * Vector3(0, 0, -1))
			cam.current = true
			pl.visible = false
			await wait(tree, 0.6)
			await shot(tree, "60_plan_" + tag)
			if u.type == "townhouse" and root and root.has_node("L1"):
				cam.global_position += xf.basis * Vector3(0, 3.0, 0)
				await wait(tree, 0.3)
				await shot(tree, "60_plan_" + tag + "_up")
				root.get_node("L1").visible = false
				await wait(tree, 0.3)
				await shot(tree, "60_plan_" + tag + "_ground")
				root.get_node("L1").visible = true
			cam.queue_free()
			pl.visible = true
			Game.city.visible = true
		else:
			# from the entrance looking towards the windows
			var dr: Dictionary = {}
			for dd in b.levels[int(u.level)].doors:
				if dd.get("u", "") == u.id: dr = dd
			var dp := Vector3(dr.p[0], lvy, dr.p[1])
			var into := (c - dp)
			into.y = 0
			pl.teleport(xf * (dp + into.normalized() * 1.2 + Vector3(0, 0.1, 0)), 0)
			await Game.city.build_all_near(pl.global_position)
			await wait(tree, 0.8)
			_look(pl, xf * (c + Vector3(0, 1.0, 0) + into.normalized() * 2.0))
			await wait(tree, 1.2)
			await shot(tree, "61_fp_" + tag)
			print("STATS %s draws=%d prims=%.2fM objs=%d" % [tag, int(Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME)), Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME) / 1e6, int(Performance.get_monitor(Performance.RENDER_TOTAL_OBJECTS_IN_FRAME))])
	print("INTERIORS OK ", picks.size())

## City police: a patrol arrives, officers get out and cuff you; you lose them out of sight; you hide indoors;
## you hit one (heat 3, guns out). Dev server only (dev_wanted).
static func _police(tree: SceneTree) -> void:
	var pl: Player = Game.world.player
	var P = Game.world.police
	var gl := OS.get_environment("TURF_SHOTS_ON") != ""
	var fails := 0
	var sp: Array = Game.city.data.spawn
	var start := Vector3(float(sp[0]), 0.2, float(sp[1]))
	var report := func(tag: String) -> void:
		var cr := ""
		for c in P.cruisers: cr += " car@%.0fm v=%.1f parked=%s aboard=%d" % [c.global_position.distance_to(pl.global_position), c.speed, c.parked, c.aboard.size()]
		var of := ""
		for o in P.officers: of += " cop:%s@%.1fm" % [o.mode, o.global_position.distance_to(pl.global_position)]
		print("POLICE %s lvl=%d phase=%s seen=%s unseen=%.1f cuff=%.2f%s%s | hud='%s'" % [tag, P.lvl, P.phase, P.seen, P.unseen_t, P.cuff, cr, of, Game.world.hud.pol_l.text])
	# 1. wanted: a patrol drives in, parks, officers get out and cuff you if you stand still
	pl.teleport(start, 0)
	await wait(tree, 1.0)
	var r := await act("dev_wanted", {"secs": 120, "why": "Burglary"})
	await wait(tree, 0.8)
	report.call("dispatched")
	if P.lvl != 2 or P.cruisers.size() != 1:
		print("FAIL no patrol")
		fails += 1
	var t0 := Time.get_ticks_msec()
	var arrived := false
	var shot_done := false
	while Time.get_ticks_msec() - t0 < 60000 and int(Game.me.get("jail", 0)) <= 0:
		await wait(tree, 1.0)
		if int((Time.get_ticks_msec() - t0) / 1000) % 3 == 0: report.call("t%ds" % int((Time.get_ticks_msec() - t0) / 1000))
		if P.phase == "chase" and not arrived:
			arrived = true
			print("POLICE arrived after %.1f s" % ((Time.get_ticks_msec() - t0) / 1000.0))
		if gl and arrived and not shot_done and P.officers.size() > 0 and P.officers[0].global_position.distance_to(pl.global_position) < 9.0:
			shot_done = true
			_look(pl, P.officers[0].global_position + Vector3(0, 1.4, 0))
			await shot(tree, "p1_officers")
	print("POLICE caught standing still: jail=%d arrived=%s" % [int(Game.me.get("jail", 0)), arrived])
	if int(Game.me.get("jail", 0)) <= 0:
		print("FAIL not caught")
		fails += 1
	await wait(tree, 1.0)
	print("POLICE after jail: lvl=%d cars=%d" % [P.lvl, P.cruisers.size()])
	await act("dev_wanted", {"free": 1})
	Game.world.hud.close_sheet()
	await wait(tree, 1.0)
	# 2. escape: once they're out, get far away behind the blocks
	pl.teleport(start, 0)
	await wait(tree, 0.5)
	await act("dev_wanted", {"secs": 200, "why": "Burglary"})
	t0 = Time.get_ticks_msec()
	while P.phase != "chase" and Time.get_ticks_msec() - t0 < 60000: await wait(tree, 0.5)
	report.call("chase")
	if gl:
		for c in P.cruisers: _look(pl, c.global_position + Vector3(0, 1.0, 0))
		await wait(tree, 0.3)
		await shot(tree, "p2_cruiser")
		if OS.get_environment("TURF_POLSHOT_ONLY") != "": return
	# far away, on a street two blocks over, out of their sight
	pl.teleport(Vector3(111.0, 0.0, 100.0), 0)
	t0 = Time.get_ticks_msec()
	var lost_seen := false
	while Time.get_ticks_msec() - t0 < 30000 and not lost_seen:
		await wait(tree, 0.5)
		var pp0 = Game.me.get("pol")
		lost_seen = pp0 is Dictionary and int(pp0.get("lost", 0)) == 1
		if int((Time.get_ticks_msec() - t0) / 500) % 2 == 0: report.call("hiding")
	var pol = Game.me.get("pol")
	print("POLICE lost them: phase=%s pol=%s wanted=%s ach=%s" % [P.phase, pol, Game.me.get("wanted"), "getaway" in Game.me.get("ach", [])])
	if not lost_seen:
		print("FAIL not lost")
		fails += 1
	t0 = Time.get_ticks_msec()
	while Game.me.get("wanted") != null and Time.get_ticks_msec() - t0 < 20000: await wait(tree, 1.0)
	await wait(tree, 1.0)
	report.call("after wanted ends")
	# 3. hide indoors: they wait outside, then give up
	var bid := ""
	for id in Game.city.buildings:
		var b: Dictionary = Game.city.buildings[id]
		if str(b.get("extra", {}).get("shop", "")) == "" and Vector2(float(b.x), float(b.z)).distance_to(Vector2(start.x, start.z)) < 80.0:
			bid = id
			break
	await act("dev_wanted", {"secs": 200, "why": "Breaking and entering"})
	t0 = Time.get_ticks_msec()
	while P.phase != "chase" and Time.get_ticks_msec() - t0 < 60000: await wait(tree, 0.5)
	var bb: Dictionary = Game.city.buildings[bid]
	pl.teleport(Game.city.building_xform(bb) * Vector3(0, 0.15, 0), 0)
	await wait(tree, 2.0)
	report.call("indoors=%s" % Game.world.indoors)
	t0 = Time.get_ticks_msec()
	var gave_up := false
	while Time.get_ticks_msec() - t0 < 90000 and not gave_up:
		await wait(tree, 1.0)
		var pp1 = Game.me.get("pol")
		gave_up = pp1 is Dictionary and int(pp1.get("lost", 0)) == 1
		if int((Time.get_ticks_msec() - t0) / 1000) % 3 == 0: report.call("inside")
	pol = Game.me.get("pol")
	print("POLICE gave up waiting: %s" % [pol])
	if not gave_up:
		print("FAIL did not give up waiting")
		fails += 1
	t0 = Time.get_ticks_msec()
	while Game.me.get("wanted") != null and Time.get_ticks_msec() - t0 < 20000: await wait(tree, 1.0)
	# 4. fight back: punch an officer, heat 3, they draw and shoot
	pl.teleport(start, 0)
	await wait(tree, 1.0)
	await act("dev_wanted", {"secs": 200, "why": "Burglary"})
	t0 = Time.get_ticks_msec()
	while (P.officers.is_empty() or P.officers[0].mode != "chase") and Time.get_ticks_msec() - t0 < 60000: await wait(tree, 0.5)
	var o = P.officers[0]
	o.hurt(pl.global_position, 12)
	await wait(tree, 1.5)
	var hp0 := int(Game.me.get("hp", 100))
	print("POLICE hit an officer: heat=%d (server %s) pistol=%s" % [P.lvl, Game.me.get("wanted"), o.av.held_key])
	if P.lvl != 3:
		print("FAIL heat did not go up")
		fails += 1
	t0 = Time.get_ticks_msec()
	Game.world.hud.joy_id = 99
	while Time.get_ticks_msec() - t0 < 20000 and int(Game.me.get("jail", 0)) <= 0:
		pl.move_in = Vector2(0, -1)
		pl.sprint = true
		await wait(tree, 1.0)
		report.call("running hp=%d" % int(Game.me.get("hp", 100)))
	pl.move_in = Vector2.ZERO
	Game.world.hud.joy_id = -1
	print("POLICE heat 3: hp %d -> %d, jail=%d, cars=%d" % [hp0, int(Game.me.get("hp", 100)), int(Game.me.get("jail", 0)), P.cruisers.size()])
	await act("dev_wanted", {"free": 1})
	print("POLICE OK" if fails == 0 else "POLICE FAILED %d" % fails)

static func _play(tree: SceneTree) -> void:
	var w = Game.world
	var pl: Player = w.player
	var tl := Time.get_ticks_msec()
	while Loading.inst != null and Time.get_ticks_msec() - tl < 180000: await tree.process_frame
	print("LOADED in %d ms" % (Time.get_ticks_msec() - tl))
	if OS.get_environment("TURF_PART") == "newbie":
		# a new player's first loop through the objective card (server: TURF_NEWBIE, TURF_GROWX)
		var ob: Objectives = Game.world.hud.objectives
		var gl := OS.get_environment("TURF_SHOTS_ON") != ""
		var card := func(tag: String) -> void:
			await wait(tree, 1.3)
			print("CARD %s | %s | %s | %s | beam=%s" % [tag, ob.title_l.text, ob.sub_l.text, ob.dist_l.text, ob.beam.visible])
			if gl: await shot(tree, "9_" + tag)
		var home_u: Dictionary
		var ppos: Vector3 = pl.global_position
		print("NEWBIE cash=%d lvl=%d" % [int(Game.me.cash), Game.level()])
		await card.call("a_spawn")
		# walk to the door the beam shows
		home_u = ob.claim_unit
		print("NEWBIE beam at ", home_u.get("id"), " ", home_u.get("type"), " $", home_u.get("price"))
		var hb: Dictionary = Game.city.buildings[home_u.b]
		var hx: Transform3D = Game.city.building_xform(hb)
		var door_w := Vector3(home_u.wpos[0], home_u.wpos[1], home_u.wpos[2])
		pl.teleport(door_w + Vector3(0, 0.1, 0), 0)
		await Game.city.build_all_near(door_w)
		await wait(tree, 1.5)
		var door: Door = null
		for dn in tree.get_nodes_in_group("doors"):
			if (dn as Door).unit == home_u.id: door = dn
		if door:
			var fwd := door.global_transform.basis.z
			pl.teleport(door.global_position + Vector3(0.55, 0.1, 0) + fwd * 1.6, 0)
			await wait(tree, 0.6)
			_look(pl, door.global_position + Vector3(0.55, 1.2, 0))
		await card.call("b_door")
		print("NEWBIE door target: ", pl.target, " ", (pl.target as Object).get_class() if pl.target else "")
		var r := await act("claim", {"u": home_u.id})
		print("NEWBIE claim ", r.get("ok"), " ", r.get("e", ""))
		await card.call("c_claimed")
		var gsp = ob._shop("growshop")
		pl.teleport(gsp + Vector3(0, 0.1, 0), 0)
		await Game.city.build_all_near(gsp)
		await wait(tree, 1.0)
		for kn in [["pot", 1], ["seed_og", 1], ["baggies", 5]]:
			r = await act("buy", {"k": kn[0], "n": kn[1]})
			print("NEWBIE buy ", kn[0], " ", r.get("ok"), " ", r.get("e", ""))
		await card.call("d_bought")
		pl.teleport(door_w + Vector3(0, 0.1, 0), 0)
		await wait(tree, 1.0)
		await card.call("e_home")
		var lc: Vector3 = hx.affine_inverse() * door_w
		r = await act("place", {"u": home_u.id, "k": "pot", "x": lc.x, "y": float(home_u.wpos[1]), "z": lc.z, "r": 0})
		print("NEWBIE place ", r.get("ok"), " ", r.get("e", ""))
		await wait(tree, 5.5)
		await card.call("f_placed")
		var pid := ""
		for it in Game.claims[home_u.id].get("pl", []): if it.k == "pot": pid = it.id
		r = await act("plant", {"u": home_u.id, "id": pid, "seed": "seed_og"})
		print("NEWBIE plant ", r.get("ok"), " ", r.get("e", ""))
		await wait(tree, 5.5)
		await card.call("g_growing")
		var t0 := Time.get_ticks_msec()
		while Time.get_ticks_msec() - t0 < 60000:
			await wait(tree, 1.0)
			if ob.title_l.text.contains("dry") or ob.title_l.text.contains("Harvest"): break
		await card.call("h_dry_or_ripe")
		while not ob.title_l.text.contains("Harvest") and Time.get_ticks_msec() - t0 < 120000:
			await act("water", {"u": home_u.id, "id": pid})
			await wait(tree, 2.0)
		await card.call("i_ripe")
		r = await act("harvest", {"u": home_u.id, "id": pid})
		print("NEWBIE harvest ", r.get("ok"), " ", r.get("n", 0), " ", r.get("e", ""))
		pl.teleport(ppos, 0)
		await card.call("j_buds_outside")
		pl.teleport(door_w + Vector3(0, 0.1, 0), 0)
		await wait(tree, 1.0)
		r = await act("bag", {"k": "bud_og", "n": 50})
		print("NEWBIE bag ", r.get("ok"), " ", r.get("e", ""))
		pl.teleport(ppos, 0)
		await card.call("k_bags")
		# people: the prompt says what you can do (offer a bag; crouched behind them, pick a pocket)
		var ped = null
		var pd := 1e9
		for pp2 in Game.world.npcs.people:
			var dd: float = pp2.global_position.distance_to(pl.global_position)
			if dd < pd and pp2.down <= 0:
				pd = dd
				ped = pp2
		if ped:
			for crouched in [false, true]:
				pl.crouch = crouched
				ped.stop = 3.0
				var fw: Vector3 = ped.global_transform.basis.z
				pl.teleport(ped.global_position - fw * 1.3 + Vector3(0, 0.1, 0), 0)
				await wait(tree, 0.2)
				_look(pl, ped.global_position + Vector3(0, 0.9 if crouched else 1.2, 0))
				await wait(tree, 0.4)
				print("NEWBIE ped prompt crouched=%s: %s" % [crouched, str(pl.target.prompt()) if pl.target else "nothing in sight"])
			pl.crouch = false
		Phone.open(Game.world.hud, "today")
		await wait(tree, 1.0)
		if gl: await shot(tree, "9_n_today")
		Game.world.hud.close_sheet()
		var jcp = ob._shop("jobs")
		pl.teleport(jcp + Vector3(0, 0.1, 0), 0)
		await wait(tree, 1.0)
		r = await act("courier", {})
		print("NEWBIE courier ", r.get("ok"), " ", r.get("e", ""))
		await wait(tree, 0.5)
		await card.call("l_courier")
		var to = Game.me.get("job", {}).get("to", null)
		if to != null:
			var c0 := int(Game.me.cash)
			pl.teleport(Vector3(to[0], 0.1, to[1]), 0)
			await wait(tree, 3.0)
			print("NEWBIE delivered automatically: ", Game.me.get("job") == null, " +$", int(Game.me.cash) - c0)
		await card.call("m_after_job")
		print("NEWBIE OK")
		tree.quit()
		return
	if OS.get_environment("TURF_PART") == "visual6":
		# each building its own: a mural, a fire escape, shop awnings, the roofs from above
		Game.hour_override = 16.0
		var cam6 := Camera3D.new()
		Game.world.add_child(cam6)
		cam6.far = 600.0
		cam6.fov = 70.0
		var shots := []
		var mm: MeshInstance3D = Game.city.get_node_or_null("Murals")
		if mm:
			var va: PackedVector3Array = mm.mesh.surface_get_arrays(0)[Mesh.ARRAY_VERTEX]
			var na: PackedVector3Array = mm.mesh.surface_get_arrays(0)[Mesh.ARRAY_NORMAL]
			for k in [0, 4]:
				if va.size() > k + 3:
					var mc: Vector3 = (va[k] + va[k + 2]) / 2.0
					shots.append(["8%d_mural" % (k / 4), mc + na[k] * 13.0 + Vector3(2.0, -mc.y + 1.7, 0), mc])
		for i in mini(2, FacadeDress.fire_spots.size()):
			var fx: Transform3D = FacadeDress.fire_spots[i * 7 % FacadeDress.fire_spots.size()]
			var fc := fx.origin + Vector3(0, 6.0, 0)
			shots.append(["82_fire%d" % i, fx.origin + fx.basis * Vector3(4.0, 1.7, 11.0), fc])
		if FacadeDress.awning_spots.size() > 0:
			var ax: Transform3D = FacadeDress.awning_spots[3 % FacadeDress.awning_spots.size()]
			shots.append(["84_awnings", ax.origin + ax.basis * Vector3(-7.0, 1.7, 6.0), ax.origin + ax.basis * Vector3(2.0, 2.4, 0.5)])
		var sp: Vector3 = pl.global_position
		shots.append(["85_roofs", sp + Vector3(30, 34, 30), sp + Vector3(-10, 0, -10)])
		for e in shots:
			var eye: Vector3 = e[1]
			pl.teleport(Vector3(eye.x, 0.1, eye.z) + (Vector3(eye.x, 0, eye.z) - Vector3((e[2] as Vector3).x, 0, (e[2] as Vector3).z)).normalized() * 3.0, 0)
			await Game.city.build_all_near(Vector3(eye.x, 0, eye.z))
			await wait(tree, 1.0)
			cam6.look_at_from_position(eye, e[2])
			cam6.current = true
			await wait(tree, 1.2)
			await shot(tree, e[0])
		print("VISUAL6 OK")
		tree.quit()
		return
	if OS.get_environment("TURF_PART") == "visual5":
		# one street per district: walls, pavements, grime, clutter, litter, the district name
		Game.hour_override = 15.5
		var cam5 := Camera3D.new()
		Game.world.add_child(cam5)
		cam5.far = 600.0
		cam5.fov = 72.0
		var picks := {"industrial": "70_docks", "downtown": "71_downtown", "midtown": "72_midtown", "residential": "73_rows"}
		for dname in picks:
			var best: Dictionary
			var bd := 1e9
			for bl in Game.city.data.blocks:
				if str(bl.district) != dname: continue
				var r: Array = bl.rect
				var c := Vector2((r[0] + r[2]) / 2.0, (r[1] + r[3]) / 2.0)
				if c.length() < bd:
					bd = c.length()
					best = bl
			var rr: Array = best.rect
			var eye := Vector2(rr[0] + (rr[2] - rr[0]) * 0.25, rr[1] - 1.4)
			var look := Vector2(rr[0] + (rr[2] - rr[0]) * 0.75, rr[1] + 3.0)
			var back := (eye - look).normalized() * 3.0
			pl.teleport(Vector3(eye.x + back.x, 0.1, eye.y + back.y), 0)     # behind the camera, out of the shot
			await Game.city.build_all_near(Vector3(eye.x, 0, eye.y))
			await wait(tree, 1.0)
			cam5.look_at_from_position(Vector3(eye.x, 1.7, eye.y), Vector3(look.x, 2.6, look.y))
			cam5.current = true
			await wait(tree, 1.2)
			await shot(tree, picks[dname])
		print("VISUAL5 OK")
		tree.quit()
		return
	if OS.get_environment("TURF_PART") == "visual4":
		# the wardrobe and the first-minutes objective on the street (no interiors: lavapipe runs out of memory)
		Game.hour_override = 14.0
		await wait(tree, 2.0)
		Wardrobe.open(Game.world.hud, true)
		await wait(tree, 2.0)
		await shot(tree, "54_wardrobe")
		Game.world.hud.close_sheet()
		await wait(tree, 1.0)
		await shot(tree, "55_objective")
		print("VISUAL4 OK")
		tree.quit()
		return
	if OS.get_environment("TURF_PART") == "indoorcount":
		# what is still drawn when you're inside a townhouse (GL runs showed ~800 draw calls)
		var u0: Dictionary
		for u in Game.city.data.units:
			if u.type == "townhouse": u0 = u; break
		var b0: Dictionary = Game.city.buildings[u0.b]
		var x0: Transform3D = Game.city.building_xform(b0)
		var r0: Array = u0.rect
		var c0 := Vector3((r0[0] + r0[2]) / 2.0, b0.levels[int(u0.level)].y + 0.1, (r0[1] + r0[3]) / 2.0)
		pl.teleport(x0 * c0, 0)
		await wait(tree, 3.0)
		var eye: Vector3 = pl.global_position
		var groups := {}
		var tris := {}
		for gi in Game.world.find_children("*", "GeometryInstance3D", true, false):
			var g := gi as GeometryInstance3D
			if not g.is_visible_in_tree(): continue
			var dd := g.global_position.distance_to(eye)
			if g.visibility_range_end > 0.0 and dd > g.visibility_range_end + g.visibility_range_end_margin: continue
			var top := g as Node
			while top.get_parent() and top.get_parent() != Game.world and top.get_parent() != Game.city: top = top.get_parent()
			var key := str(top.get_parent().name) + "/" + str(top.name).left(12)
			if key.contains("chunk"): key = "City/chunks"
			if key.begins_with("@"):
				var m0: Mesh = (g as MeshInstance3D).mesh if g is MeshInstance3D else null
				key = "?/" + (m0.resource_path.get_file() if m0 and m0.resource_path != "" else (m0.resource_name if m0 else g.get_class())) + " <" + str(g.get_parent().name).left(16)
			groups[key] = int(groups.get(key, 0)) + 1
			var m: Mesh = (g as MeshInstance3D).mesh if g is MeshInstance3D else null
			if m: tris[key] = int(tris.get(key, 0)) + (m.get_faces().size() / 3 if m.get_surface_count() < 8 else 0)
		var keys := groups.keys()
		keys.sort_custom(func(a, b): return groups[a] > groups[b])
		var total := 0
		for k in keys: total += int(groups[k])
		print("INDOOR total visible instances=%d groups=%d" % [total, keys.size()])
		for k in keys.slice(0, 30): print("INDOOR %s n=%d tris=%d" % [k, groups[k], int(tris.get(k, 0))])
		print("INDOORCOUNT OK indoors=", Game.world.indoors)
		tree.quit()
		return
	if OS.get_environment("TURF_PART") == "aptmem":
		# memory and nodes when walking into the biggest apartment block (GL runs ran out of memory here)
		mem("start")
		var b2: Dictionary
		for bb in Game.city.data.buildings:
			if bb.kind == "apt" and bb.levels.size() > 3: b2 = bb; break
		var x2: Transform3D = Game.city.building_xform(b2)
		var u2: Dictionary = Game.city.units[b2.units[2]]
		var r2: Array = u2.rect
		var ly: float = b2.levels[int(u2.level)].y
		print("APT ", b2.id, " levels=", b2.levels.size(), " units=", b2.units.size())
		pl.teleport(x2 * Vector3(minf(r2[0], r2[2]) + 0.8, ly + 0.1, minf(r2[1], r2[3]) + 0.8), 0)
		for i in 6:
			await wait(tree, 1.0)
			var lights := 0
			var shadow_lights := 0
			for l in Game.world.find_children("*", "Light3D", true, false):
				if (l as Light3D).visible:
					lights += 1
					if (l as Light3D).shadow_enabled: shadow_lights += 1
			print("APT t=%d lights=%d shadowed=%d" % [i, lights, shadow_lights])
			mem("apt%d" % i)
		print("APTMEM OK")
		tree.quit()
		return
	if OS.get_environment("TURF_PART") == "visual3":
		# street level: parked cars, lane arrows, graffiti and the shop sign, day and night
		Game.hour_override = 15.0
		var sp: Vector3 = pl.global_position
		var best_r: Dictionary
		var best_d := 1e9
		var best_q := Vector2.ZERO
		for r in Game.city.data.roads:
			var a := Vector2(r.a[0], r.a[1])
			var b := Vector2(r.b[0], r.b[1])
			var t := clampf((Vector2(sp.x, sp.z) - a).dot(b - a) / (b - a).length_squared(), 0.1, 0.9)
			var q := a + (b - a) * t
			if q.distance_to(Vector2(sp.x, sp.z)) < best_d:
				best_d = q.distance_to(Vector2(sp.x, sp.z))
				best_r = r
				best_q = q
		var rd := (Vector2(best_r.b[0], best_r.b[1]) - Vector2(best_r.a[0], best_r.a[1])).normalized()
		var sv := Vector2(-rd.y, rd.x)
		var eye := best_q + sv * 7.6
		var cam3 := Camera3D.new()
		Game.world.add_child(cam3)
		cam3.far = 600.0
		cam3.fov = 70.0
		pl.teleport(Vector3(eye.x, 0.1, eye.y), 0)
		await Game.city.build_all_near(Vector3(eye.x, 0, eye.y))
		await wait(tree, 1.0)
		var tgt := best_q + rd * 45.0 + sv * 2.0
		cam3.look_at_from_position(Vector3(eye.x, 1.7, eye.y), Vector3(tgt.x, 1.0, tgt.y))
		cam3.current = true
		await wait(tree, 6.0)       # traffic gets going
		var tr = Game.world.traffic
		var moving := 0
		for c in tr.cars: if c.visible and c.speed > 1.0: moving += 1
		print("TRAFFIC cars=%d moving=%d" % [tr.cars.size(), moving])
		await shot(tree, "60_street")
		# windows of the homes across the street, day and night
		var fac := best_q - sv * 9.0 + rd * 6.0
		cam3.look_at_from_position(Vector3(eye.x, 1.6, eye.y) + Vector3(rd.x, 0, rd.y) * 2.0, Vector3(fac.x, 7.0, fac.y))
		await wait(tree, 1.5)
		await shot(tree, "65_windows_day")
		Game.hour_override = 22.5
		await wait(tree, 2.5)
		await shot(tree, "66_windows_night")
		Game.hour_override = 15.0
		await wait(tree, 1.0)
		# nearest graffiti
		var gm: MeshInstance3D = Game.city.get_node_or_null("Graffiti")
		if gm:
			var va: PackedVector3Array = gm.mesh.surface_get_arrays(0)[Mesh.ARRAY_VERTEX]
			var na: PackedVector3Array = gm.mesh.surface_get_arrays(0)[Mesh.ARRAY_NORMAL]
			var order := []
			for i in range(0, va.size(), 4): order.append([va[i].distance_to(sp), i])
			order.sort()
			var gc := Vector3.ZERO
			var gn := Vector3.FORWARD
			var space: PhysicsDirectSpaceState3D = Game.world.get_world_3d().direct_space_state
			for e in order.slice(0, 40):
				var c0: Vector3 = (va[e[1]] + va[e[1] + 2]) / 2.0
				var n0: Vector3 = na[e[1]]
				var q := PhysicsRayQueryParameters3D.create(c0 + n0 * 4.0 + Vector3(0, 0.2, 0), c0 + n0 * 0.3)
				if space.intersect_ray(q).is_empty():
					gc = c0
					gn = n0
					break
			pl.teleport(gc + gn * 5.0 + Vector3(0, -gc.y + 0.1, 0), 0)
			await Game.city.build_all_near(gc)
			await wait(tree, 1.0)
			cam3.look_at_from_position(gc + gn * 4.0 + Vector3(0, 0.2, 0), gc)
			await wait(tree, 1.5)
			await shot(tree, "61_graffiti")
		var sb: Dictionary
		for bb in Game.city.data.buildings:
			if str(bb.get("extra", {}).get("shop", "")) == "hospital": sb = bb
		var sx: Transform3D = Game.city.building_xform(sb)
		pl.teleport(sx * Vector3(0, 0.1, sb.d / 2.0 + 6.0), 0)
		await Game.city.build_all_near(sx * Vector3(0, 0, sb.d / 2.0 + 6.0))
		await wait(tree, 1.0)
		cam3.look_at_from_position(sx * Vector3(-4, 1.7, sb.d / 2.0 + 10.0), sx * Vector3(0, 3.2, sb.d / 2.0))
		await wait(tree, 1.5)
		await shot(tree, "62_sign_day")
		Game.hour_override = 22.5
		await wait(tree, 2.5)
		await shot(tree, "63_sign_night")
		pl.teleport(Vector3(eye.x, 0.1, eye.y), 0)
		await wait(tree, 1.0)
		cam3.look_at_from_position(Vector3(eye.x, 1.7, eye.y), Vector3(tgt.x, 1.0, tgt.y))
		await wait(tree, 1.5)
		await shot(tree, "64_street_night")
		print("VISUAL3 OK")
		tree.quit()
		return
	if OS.get_environment("TURF_PART") == "visual2":
		Game.hour_override = 14.0
		await Game.city.build_all_near(pl.global_position)
		await wait(tree, 1.5)
		var cam2 := Camera3D.new()
		Game.world.add_child(cam2)
		cam2.far = 600.0
		cam2.look_at_from_position(pl.global_position + Vector3(40, 45, 40), pl.global_position)
		cam2.current = true
		await wait(tree, 1.5)
		await shot(tree, "50_air")
		# the clinic (spawn) sign from across the street
		var sb: Dictionary
		for bb in Game.city.data.buildings:
			if str(bb.get("extra", {}).get("shop", "")) == "hospital": sb = bb
		var sx: Transform3D = Game.city.building_xform(sb)
		cam2.look_at_from_position(sx * Vector3(-6, 1.7, sb.d / 2.0 + 13.0), sx * Vector3(0, 3.0, sb.d / 2.0))
		await wait(tree, 1.5)
		await shot(tree, "51_shop_day")
		Game.hour_override = 22.0
		await wait(tree, 2.0)
		await shot(tree, "52_shop_night")
		Game.hour_override = 14.0
		cam2.current = false
		pl.cam.current = true
		await wait(tree, 0.5)
		# an apartment inside
		var b2: Dictionary
		for bb in Game.city.data.buildings:
			if bb.kind == "apt" and bb.levels.size() > 3: b2 = bb; break
		var x2: Transform3D = Game.city.building_xform(b2)
		var u2: Dictionary = Game.city.units[b2.units[2]]
		var r2: Array = u2.rect
		var ly: float = b2.levels[int(u2.level)].y
		pl.teleport(x2 * Vector3(minf(r2[0], r2[2]) + 0.8, ly + 0.1, minf(r2[1], r2[3]) + 0.8), 0)
		await wait(tree, 1.5)
		_look(pl, x2 * Vector3((r2[0] + r2[2]) / 2.0, ly + 0.9, maxf(r2[1], r2[3])))
		await wait(tree, 2.0)
		await shot(tree, "53_apartment")
		Wardrobe.open(Game.world.hud, true)
		await wait(tree, 1.5)
		await shot(tree, "54_wardrobe")
		Game.world.hud.close_sheet()
		print("VISUAL2 OK")
		tree.quit()
		return
	if OS.get_environment("TURF_PART") == "paintshot":
		await Game.city.build_all_near(pl.global_position)
		await wait(tree, 1.0)
		var cam := Camera3D.new()
		Game.world.add_child(cam)
		cam.far = 600.0
		Game.hour_override = 14.0
		await wait(tree, 1.0)
		cam.look_at_from_position(pl.global_position + Vector3(40, 45, 40), pl.global_position)
		cam.current = true
		await wait(tree, 1.5)
		await shot(tree, "40_city_air")
		cam.look_at_from_position(pl.global_position + Vector3(-30, 6, -10), pl.global_position + Vector3(10, 8, 30))
		await wait(tree, 1.0)
		await shot(tree, "41_city_street")
		tree.quit()
		return
	if OS.get_environment("TURF_PART") == "paint":
		await Game.city.build_all_near(pl.global_position)
		var seen := 0
		for ch in Game.city.get_children():
			for mi in ch.get_children():
				if mi is MeshInstance3D and (mi as MeshInstance3D).material_override and (mi as MeshInstance3D).material_override.resource_name == "MI_RedBrick" and seen < 3:
					seen += 1
					var m: Mesh = (mi as MeshInstance3D).mesh
					var arr := m.surface_get_arrays(0)
					var cols = arr[Mesh.ARRAY_COLOR]
					var painted := 0
					if cols: for c in cols: if c.a > 0.5: painted += 1
					print("PAINTCHK ", ch.name, " mat=", (mi as MeshInstance3D).material_override.get_class(), " verts=", arr[Mesh.ARRAY_VERTEX].size(), " cols=", cols.size() if cols else -1, " painted=", painted)
		tree.quit()
		return
	if OS.get_environment("TURF_PART") == "flow":
		await _flow(tree)
		return
	if OS.get_environment("TURF_PART") == "smoke":
		await _smoke(tree)
		return
	if OS.get_environment("TURF_PART") == "elevator":
		await _elevator(tree)
		return
	if OS.get_environment("TURF_PART") == "holo":
		await _holo(tree)
		return
	if OS.get_environment("TURF_PART") == "perf":
		await _perf(tree)
		return
	if OS.get_environment("TURF_PART") == "perfsend":
		# the once-a-minute performance report really leaves the phone
		Game.world.perf_test = true
		Game.world._pf_skip = 0.0
		await wait(tree, 64.0)
		print("PERFSEND sent (frames left in buffer: %d)" % Game.world._pf_ms.size())
		tree.quit()
		return
	if OS.get_environment("TURF_PART") == "fitworld":
		_fit_size(tree)
		await wait(tree, 0.3)
		var hud = Game.world.hud
		var vr: Rect2 = Game.world.get_viewport().get_visible_rect()
		print("FIT screen %s" % vr)
		_fit("hud", hud, vr)
		var hr := func() -> Rect2: return Rect2(Vector2.ZERO, Holo.inst.ui_root.size)
		for k in ["growshop", "electronics", "hardware", "market", "food", "bar", "pawn"]:
			hud.open_shop(k, k)
			await wait(tree, 0.4)
			_fit("shop " + k, Holo.inst.ui_root, hr.call())
		for p in ["bank", "locker", "police", "jobs", "cars", "clothing", "pawn", "cashier"]:
			hud.open_panel(p)
			await wait(tree, 0.4)
			_fit("panel " + p, Holo.inst.ui_root, hr.call())
		Casino.open_slots(hud)
		await wait(tree, 0.4)
		_fit("slots", Holo.inst.ui_root, hr.call())
		Casino.open_roulette(hud)
		await wait(tree, 0.4)
		_fit("roulette", Holo.inst.ui_root, hr.call())
		Casino.open_blackjack(hud)
		await wait(tree, 0.4)
		_fit("blackjack", Holo.inst.ui_root, hr.call())
		hud.open_phone()
		await wait(tree, 0.4)
		for t in ["Today", "Pockets", "My places", "Crypto", "Cars", "Progress", "Crew", "Map", "Settings"]:
			_press(Holo.inst.ui_root, t)
			await wait(tree, 0.5)
			_fit("phone " + t, Holo.inst.ui_root, hr.call())
		Wardrobe.open(hud, true)
		await wait(tree, 0.6)
		for t in ["Top", "Legs", "Feet", "Head", "Hair"]:
			_press(Holo.inst.ui_root, t)
			await wait(tree, 0.3)
			_fit("wardrobe " + t, Holo.inst.ui_root, hr.call())
		hud.close_sheet()
		await wait(tree, 0.4)
		print("FIT WORLD %s" % ("OK" if fit_fails == 0 else "FAILED %d" % fit_fails))
		tree.quit()
		return
	if OS.get_environment("TURF_PART") == "curb":
		# can you walk from the road up onto the sidewalk?
		pl.teleport(Vector3(-89.0, 0.0, 59.0), PI)
		await wait(tree, 1.0)
		print("CURB start ", pl.global_position)
		Game.world.hud.joy_id = 99      # keyboard polling off: the test drives the stick
		pl.move_in = Vector2(0, -1)
		for i in 6:
			await wait(tree, 0.5)
			print("CURB t=%.1f pos=%s floor=%s" % [i * 0.5, pl.global_position, pl.is_on_floor()])
		pl.move_in = Vector2.ZERO
		tree.quit()
		return
	if OS.get_environment("TURF_PART") == "policecar":
		# in a car: the cruiser chases you on the roads; stop and they get out and pull you out
		var P = Game.world.police
		pl.teleport(Vector3(-80.0, 0.1, 55.0), 0)
		await Game.city.build_all_near(pl.global_position)
		await wait(tree, 1.5)
		Game.world.spawn_my_car("sedan")
		await wait(tree, 1.0)
		var car = Game.world.my_car
		pl.enter_car(car)
		await wait(tree, 0.5)
		await act("dev_wanted", {"secs": 300, "why": "Burglary"})
		var t0 := Time.get_ticks_msec()
		while Time.get_ticks_msec() - t0 < 30000:
			await wait(tree, 0.5)
			if not P.cruisers.is_empty() and P.cruisers[0].global_position.distance_to(pl.global_position) < 45.0: break
		var line := func(tag: String) -> void:
			var cr = P.cruisers[0] if not P.cruisers.is_empty() else null
			print("POLICECAR %s phase=%s seen=%s my_kmh=%.0f in_car=%s cruiser=%s v=%.1f parked=%s aboard=%d offs=%s jail=%d" % [tag, P.phase, P.seen, car.speed_kmh, pl.in_vehicle != null,
				("%.0fm" % cr.global_position.distance_to(pl.global_position)) if cr else "-", cr.speed if cr else 0.0, cr.parked if cr else false, cr.aboard.size() if cr else 0,
				P.officers.filter(func(o): return o.mode != "aboard").map(func(o): return "%s@%.0f" % [o.mode, o.global_position.distance_to(pl.global_position)]), int(Game.me.get("jail", 0))])
		line.call("close")
		Game.world.hud.joy_id = 99
		pl.move_in = Vector2(0, -1)
		for i in 8:
			await wait(tree, 1.0)
			line.call("driving %d" % i)
		pl.move_in = Vector2(0, 0)
		car.brake_in = true
		t0 = Time.get_ticks_msec()
		while Time.get_ticks_msec() - t0 < 40000 and int(Game.me.get("jail", 0)) <= 0:
			await wait(tree, 1.0)
			line.call("stopped")
		car.brake_in = false
		Game.world.hud.joy_id = -1
		print("POLICECAR pulled out and caught: jail=%d" % int(Game.me.get("jail", 0)))
		await act("dev_wanted", {"free": 1})
		tree.quit()
		return
	if OS.get_environment("TURF_PART") == "policeshot":
		# the patrol up close: cruiser parked across the street, officers getting out and coming at you
		var P = Game.world.police
		var road_z := 62.0
		pl.teleport(Vector3(-80.0, 0.1, 55.0), 0)
		await Game.city.build_all_near(pl.global_position)
		await wait(tree, 2.0)
		await act("dev_wanted", {"secs": 300, "why": "Burglary"})
		var t0 := Time.get_ticks_msec()
		while P.cruisers.is_empty() and Time.get_ticks_msec() - t0 < 10000: await wait(tree, 0.2)
		var c = P.cruisers[0]
		# put it on the lane right in front of us, driving slowly so it parks
		var ri := -1
		for i in P._T._roads.size():
			var rd: Array = P._T._roads[i]
			if absf((rd[0] as Vector2).y - road_z) < 0.5 and absf((rd[1] as Vector2).x) > 0.9: ri = i
		if ri >= 0:
			var a0: Vector2 = P._T._roads[ri][0]
			c.road = ri
			c.s = 1.0
			c.t = (-92.0) - a0.x
			c.turn = []
			c.speed = 6.0
		await wait(tree, 0.7)
		var mi0: MeshInstance3D = c.get_child(0)
		var m0: ArrayMesh = mi0.mesh
		print("POLICESHOT cruiser visible=%s in_tree=%s pos=%s surfaces=%d aabb=%s layers=%d" % [c.is_visible_in_tree(), c.is_inside_tree(), c.global_position, m0.get_surface_count(), m0.get_aabb(), mi0.layers])
		for si in m0.get_surface_count(): print("POLICESHOT surf ", si, " verts=", m0.surface_get_array_len(si), " idx=", m0.surface_get_array_index_len(si))
		var tp0: Dictionary = StreetDress.car_template("police_sedan")
		var kinds := [0, 0, 0, 0, 0, 0]
		for v in (tp0.light as PackedByteArray): kinds[mini(int(v), 5)] += 1
		var tcars: Array = Game.world.traffic.cars
		if not tcars.is_empty(): print("POLICESHOT traffic car surfaces=", (tcars[0].get_node("Body") as MeshInstance3D).mesh.get_surface_count())
		print("POLICESHOT template verts=%d idx=%d kinds=%s props=%d" % [(tp0.pos as PackedVector3Array).size(), (tp0.idx as PackedInt32Array).size(), kinds, Props.instance("car_police_sedan").get_child_count()])
		_look(pl, c.global_position + Vector3(0, 0.8, 0))
		await wait(tree, 0.4)
		await shot(tree, "q1_cruiser")
		t0 = Time.get_ticks_msec()
		while Time.get_ticks_msec() - t0 < 12000:
			await wait(tree, 0.25)
			if not P.officers.is_empty() and P.officers[0].mode == "chase" and P.officers[0].global_position.distance_to(pl.global_position) < 6.0: break
		if not P.officers.is_empty():
			_look(pl, P.officers[0].global_position + Vector3(0, 1.3, 0))
		await wait(tree, 0.3)
		await shot(tree, "q2_officers")
		print("POLICESHOT car=%s officers=%s hud='%s'" % [c.global_position, P.officers.map(func(o): return o.global_position.distance_to(pl.global_position)), Game.world.hud.pol_l.text])
		await act("dev_wanted", {"free": 1})
		tree.quit()
		return
	if OS.get_environment("TURF_PART") == "police":
		await _police(tree)
		tree.quit()
		return
	if OS.get_environment("TURF_PART") == "back":
		# lose the connection, go back to the title screen, then sign in again
		# back gesture: closes the phone, cancels nothing else, never quits
		Game.world.hud.open_phone()
		await wait(tree, 0.6)
		Game.go_back()
		await wait(tree, 0.8)
		print("BACK phone closed: ", not Holo.is_open())
		_back = 1
		Net.ws.close()
		var t0 := Time.get_ticks_msec()
		while not Holo.is_open() and Time.get_ticks_msec() - t0 < 5000: await tree.process_frame
		await wait(tree, 0.6)
		Game.go_back()
		await wait(tree, 0.6)
		print("BACK disconnected panel stays: ", Holo.is_open())
		if not _press(Holo.inst.ui_root, "Back to menu"):
			print("FAIL no back button")
			tree.quit(1)
		return
	if OS.get_environment("TURF_PART") == "interiors":
		await _interiors(tree)
		return
	if OS.get_environment("TURF_PART") == "visual":
		await _visual(tree)
		return
	await Game.city.build_all_near(pl.global_position)
	await wait(tree, 1.5)
	await shot(tree, "10_spawn")
	# walk to the nearest unclaimed apartment building lobby
	var b: Dictionary
	for bb in Game.city.data.buildings:
		if bb.kind == "apt" and bb.levels.size() > 3:
			b = bb
			break
	var xf: Transform3D = Game.city.building_xform(b)
	var front: Vector3 = xf * Vector3(0, 0.1, b.d / 2.0 + 3.0)
	pl.teleport(front, b.rot * PI / 180.0)
	await Game.city.build_all_near(pl.global_position)
	await wait(tree, 1.5)
	await shot(tree, "11_building_front")
	pl.teleport(xf * Vector3(0, 0.1, b.d / 2.0 - 2.0), b.rot * PI / 180.0)
	await wait(tree, 1.0)
	await shot(tree, "12_lobby")
	# ride to floor 2 and look at the unit doors
	var e: Elevator = null
	for n in tree.get_nodes_in_group("interact"):
		if n is Usable and n.get_parent().get_parent() is Elevator: e = n.get_parent().get_parent()
	pl.teleport(xf * Vector3(0, b.levels[2].y + 0.1, -b.d / 2.0 + 2.6), (b.rot + 180) * PI / 180.0)
	await wait(tree, 1.0)
	await shot(tree, "13_corridor")
	var u: Dictionary = Game.city.units[b.units[2]]
	var r: Array = u.rect
	pl.teleport(xf * Vector3((r[0] + r[2]) / 2.0, b.levels[2].y + 0.1, (r[1] + r[3]) / 2.0), (b.rot + 180) * PI / 180.0)
	await wait(tree, 1.0)
	await shot(tree, "14_apartment")
	# panels
	w.hud.open_shop("growshop", "Green Thumb Supply")
	await wait(tree, 0.5)
	await shot(tree, "20_shop")
	w.hud.close_sheet()
	Casino.open_slots(w.hud)
	await wait(tree, 0.5)
	await shot(tree, "21_slots")
	Casino.open_blackjack(w.hud)
	await wait(tree, 0.5)
	await shot(tree, "22_blackjack")
	Phone.open(w.hud, "map")
	await wait(tree, 0.5)
	await shot(tree, "23_phone_map")
	w.hud.confirm_claim(u.id)
	await wait(tree, 0.5)
	await shot(tree, "24_claim")
	w.hud.close_sheet()
	print("PLAY OK")
