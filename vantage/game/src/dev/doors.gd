extends Node3D
## Capturas das portas mecânicas (A e B): abertas, a meio e fechadas, dos dois lados, e o interruptor de perto.
func _ready() -> void:
	var lv := Level.new()
	add_child(lv)
	lv.build(Data.map, 2)
	var dv := DoorsView.new()
	add_child(dv)
	dv.build(Data.map)
	var cam := Camera3D.new()
	cam.fov = 90; cam.keep_aspect = Camera3D.KEEP_WIDTH; cam.far = 220
	add_child(cam)
	cam.current = true
	var shots := 0
	for d in dv.doors:
		var bx: Array = d.def.box
		var c := Vector3((bx[0] + bx[3]) / 2.0, 1.5, (bx[2] + bx[5]) / 2.0)
		var nrm: Array = d.def.n
		var site := Vector3(float(nrm[0]), 0, float(nrm[1]))     # lado do site (interruptor)
		for st in [[0.0, 0, "aberta"], [0.5, 4, "meio"], [1.0, 5, "fechada"]]:
			dv._state(d, st[0], st[1], 1.0); d.shown = st[0]; dv._apply(d)
			for side in [["fora", -site * 6.5 + Vector3(1.2, 0.2, 0)], ["site", site * 6.5 + Vector3(-1.6, 0.2, 0)]]:
				if st[2] == "meio" and side[0] == "site": continue
				cam.position = c + side[1]
				cam.look_at(c + Vector3(0, 0.4, 0), Vector3.UP)
				await get_tree().create_timer(0.6).timeout
				await RenderingServer.frame_post_draw
				get_viewport().get_texture().get_image().save_png("/home/claude/shots/door_%s_%s_%s.png" % [d.def.id, st[2], side[0]])
				shots += 1
		# interruptor de perto
		var sw: Array = d.def.sw
		var swp := Vector3(float(sw[0]), float(sw[1]), float(sw[2]))
		cam.position = swp + site * 1.6 + Vector3(0.6, 0.3, 0)
		cam.look_at(swp, Vector3.UP)
		await get_tree().create_timer(0.4).timeout
		await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png("/home/claude/shots/door_%s_switch.png" % d.def.id)
		shots += 1
	# alturas (meta.heights): cada uma vista do centro do site mais perto e o site visto de cima dela
	var views := []
	for h in Data.map.meta.get("heights", []):
		var hb: Array = h.box
		var deck := Vector3((float(hb[0]) + float(hb[3])) / 2.0, float(hb[4]), (float(hb[2]) + float(hb[5])) / 2.0)
		var near := Vector3.ZERO; var bd := 1e9
		for k in Data.map.meta.sites:
			var r: Array = Data.map.meta.sites[k]
			var sc := Vector3((float(r[0]) + float(r[2])) / 2.0, 0.0, (float(r[1]) + float(r[3])) / 2.0)
			if sc.distance_to(deck) < bd: bd = sc.distance_to(deck); near = sc
		var nm := str(h.id).to_lower().replace(" ", "_")
		views.append([near + Vector3(0, 1.62, 0), deck + Vector3(0, 0.8, 0), nm + "_site"])
		views.append([deck + Vector3(0, 1.62, 0), near + Vector3(0, 0.8, 0), nm + "_top"])
	for v in views:
		cam.position = v[0]
		cam.look_at(v[1], Vector3.UP)
		await get_tree().create_timer(0.5).timeout
		await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png("/home/claude/shots/%s.png" % v[2])
		shots += 1
	print("SHOTS ", shots)
	get_tree().quit()
