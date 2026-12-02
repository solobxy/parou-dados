class_name Tests
extends RefCounted
## Automated runs with screenshots (TURF_TEST=menu|play, TURF_SHOTS=dir, TURF_SERVER=ws://...).

static var shots_dir := ""

static func mem(tag: String) -> void:
	print("MEM ", tag, " static=", int(Performance.get_monitor(Performance.MEMORY_STATIC) / 1e6), "MB objs=", Performance.get_monitor(Performance.OBJECT_COUNT), " nodes=", Performance.get_monitor(Performance.OBJECT_NODE_COUNT), " vmem=", int(Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED) / 1e6), "MB")

static func shot(tree: SceneTree, name: String) -> void:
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
	tree.root.scaling_3d_scale = 0.5
	City.near_override = 140.0
	# let the background city stream in
	await Game.city.build_all_near(Vector3(-8, 0, -5))
	await wait(tree, 1.0)
	if mode == "menu":
		await shot(tree, "01_menu")
		main._creator()
		await wait(tree, 1.0)
		await shot(tree, "02_creator")
		main._howto()
		await wait(tree, 0.4)
		await shot(tree, "03_howto")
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
		tree.quit()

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
	# street with people, then a car
	var bl: Dictionary = Game.city.data.blocks[17]
	var rr: Array = bl.rect
	pl.teleport(Vector3(rr[0] + 10, 0.1, rr[3] + 1.5), 0)
	_look(pl, Vector3(rr[0] + 30, 1.5, rr[3] + 1.5))
	await Game.city.build_all_near(pl.global_position)
	await wait(tree, 4.0)
	await shot(tree, "42_sidewalk_people")
	await act("buycar", {"k": "sedan"})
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
	# ambient traffic: stand at a corner, check cars actually move along the lanes
	var jx: float = w.traffic.xs[3]
	var jz: float = w.traffic.zs[3]
	pl.teleport(Vector3(jx + 7.5, 0.1, jz + 7.5), 0)
	await Game.city.build_all_near(pl.global_position)
	await wait(tree, 10.0)
	var n: int = w.traffic.cars.size()
	var moved := 0.0
	if n > 0:
		var c0: Vector3 = w.traffic.cars[0].pos
		await wait(tree, 2.0)
		if w.traffic.cars.size() > 0: moved = w.traffic.cars[0].pos.distance_to(c0)
	print("TRAFFIC cars=", n, " moved=", snappedf(moved, 0.1))
	if n == 0 or moved < 3.0: print("FAIL traffic")
	# wait for a car to come close, then look at it
	var best: Vector3 = Vector3(jx + 7.5, 1.4, jz + 60.0)
	for i in 40:
		var bd := 1e9
		for bt in w.traffic.cars:
			var dd: float = bt.pos.distance_to(pl.global_position)
			if dd < bd: bd = dd; best = bt.pos
		if bd < 28.0: break
		await wait(tree, 0.5)
	_look(pl, best + Vector3(0, 0.8, 0))
	await wait(tree, 0.2)
	await shot(tree, "45_traffic")
	print("FLOW OK")

static func _traffic(tree: SceneTree) -> void:
	var w = Game.world
	var pl: Player = w.player
	Game.hour_override = 13.0
	var jx: float = w.traffic.xs[3]
	var jz: float = w.traffic.zs[3]
	pl.teleport(Vector3(jx + 7.5, 0.1, jz + 7.5), 0)
	await Game.city.build_all_near(pl.global_position)
	await wait(tree, 8.0)
	for i in 40:
		var bd := 1e9
		var nb = null
		for bt in w.traffic.cars:
			var dd: float = bt.pos.distance_to(pl.global_position)
			if dd < bd: bd = dd; nb = bt
		if bd < 22.0 and not nb.turning:
			var cam: Camera3D = pl.cam
			_look(pl, nb.pos + Vector3(0, 0.8, 0))
			await wait(tree, 0.05)
			var fwd_scr := cam.unproject_position(nb.pos + nb.fwd * 3.0) - cam.unproject_position(nb.pos)
			var right_scr := cam.unproject_position(nb.pos + nb.fwd.cross(Vector3.UP) * 3.0) - cam.unproject_position(nb.pos)
			print("NEAR pos=", nb.pos, " fwd=", nb.fwd, " fwd_on_screen=", fwd_scr, " right_on_screen=", right_scr, " car_basis_z=", nb.car.global_basis.z)
			await shot(tree, "50_traffic_near")
			break
		await wait(tree, 0.5)
	# bird's eye
	var c2 := Camera3D.new()
	w.add_child(c2)
	c2.global_position = Vector3(jx, 45, jz)
	c2.look_at(Vector3(jx, 0, jz), Vector3(0, 0, -1))
	c2.current = true
	await wait(tree, 1.5)
	for bt in w.traffic.cars: print("CAR ", bt.pos, " fwd ", bt.fwd)
	await shot(tree, "51_traffic_top")
	print("TRAFFIC OK")

static func _play(tree: SceneTree) -> void:
	var w = Game.world
	var pl: Player = w.player
	if OS.get_environment("TURF_PART") == "flow":
		await _flow(tree)
		return
	if OS.get_environment("TURF_PART") == "traffic":
		await _traffic(tree)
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
