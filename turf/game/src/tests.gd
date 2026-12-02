class_name Tests
extends RefCounted
## Automated runs with screenshots (TURF_TEST=menu|play, TURF_SHOTS=dir, TURF_SERVER=ws://...).

static var shots_dir := ""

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
		main._connect()
		var t0 := Time.get_ticks_msec()
		while Game.world == null and Time.get_ticks_msec() - t0 < 15000: await tree.process_frame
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

static func _play(tree: SceneTree) -> void:
	var w = Game.world
	var pl: Player = w.player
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
