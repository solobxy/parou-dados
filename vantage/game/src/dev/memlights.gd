extends Node3D
## Memória do processo vs. pipelines compilados (Mobile + llvmpipe): mapa visto do meio, depois 1, 2 e 8 luzes
## omni (como os clarões dos tiros), uma spot e as luzes a passear pelo mapa. Em cada passo espera que os pipelines
## parem de subir e escreve RSS e contadores. Uso: xvfb-run godot --path . -- --dev=memlights --dev-timeout=900
var cam: Camera3D

func _pipes() -> Array:
	var P := Performance
	return [int(P.get_monitor(P.PIPELINE_COMPILATIONS_SURFACE)), int(P.get_monitor(P.PIPELINE_COMPILATIONS_DRAW)),
		int(P.get_monitor(P.PIPELINE_COMPILATIONS_SPECIALIZATION)), int(P.get_monitor(P.PIPELINE_COMPILATIONS_MESH))]

func _settle(tag: String) -> void:
	var t0 := Time.get_ticks_msec()
	var last := []
	var same := 0
	while same < 6 and Time.get_ticks_msec() - t0 < 120000:
		await RenderingServer.frame_post_draw
		var p := _pipes()
		if p == last: same += 1
		else: same = 0
		last = p
	var ft := Time.get_ticks_usec()
	for i in 4: await RenderingServer.frame_post_draw
	print("MEM %-26s rss=%5dM pipes(surf/draw/spec/mesh)=%s frame=%dms draws=%d took=%.0fs" % [tag, _rss(), str(_pipes()),
		(Time.get_ticks_usec() - ft) / 4000, RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME),
		(Time.get_ticks_msec() - t0) / 1000.0])

func _rss() -> int:
	var f := FileAccess.open("/proc/self/status", FileAccess.READ)
	while f and not f.eof_reached():
		var l := f.get_line()
		if l.begins_with("VmRSS:"): return int(l.substr(6).strip_edges().split(" ")[0]) / 1024
	return 0

func _omni(at: Vector3) -> OmniLight3D:
	var l := OmniLight3D.new()
	l.light_color = Color(1.0, 0.72, 0.42); l.light_energy = 1.6; l.omni_range = 3.5; l.shadow_enabled = false
	add_child(l); l.global_position = at
	return l

func _ready() -> void:
	await _settle("vazio")
	var lv := Level.new(); add_child(lv); lv.build(Data.map, 1)
	var dv := DoorsView.new(); add_child(dv); dv.build(Data.map)
	cam = Camera3D.new(); cam.fov = 103; cam.keep_aspect = Camera3D.KEEP_WIDTH; cam.far = 220
	add_child(cam); cam.current = true
	cam.position = Vector3(0, 1.62, 0); cam.look_at(Vector3(-30, 1.4, -40), Vector3.UP)
	await _settle("mapa")
	var fwd := -cam.global_transform.basis.z
	var ls: Array[OmniLight3D] = []
	ls.append(_omni(cam.position + fwd * 2.0))
	await _settle("1 omni")
	ls.append(_omni(cam.position + fwd * 3.0 + Vector3(1, 0, 0)))
	await _settle("2 omni")
	for i in 6: ls.append(_omni(cam.position + fwd * (2.0 + i) + Vector3(-1 + i * 0.4, 0.2, 0)))
	await _settle("8 omni")
	var sp := SpotLight3D.new(); sp.spot_range = 8.0; add_child(sp); sp.global_position = cam.position + Vector3(0, 1, 0)
	sp.look_at(cam.position + fwd * 4.0 - Vector3(0, 1, 0))
	await _settle("8 omni + spot")
	sp.queue_free()
	# luzes a passear pelo mapa (vários pontos de vista)
	var views := [[Vector3(44.8, 1.62, 12.5), Vector3(0, 1.4, 0)], [Vector3(-26, 1.62, -44), Vector3(-37, 2, -52)], [Vector3(-31, 1.62, 40), Vector3(-25, 1.5, 17)]]
	var k := 0
	for v in views:
		cam.position = v[0]; cam.look_at(v[1], Vector3.UP)
		await _settle("vista %d sem luzes" % k)
		for i in ls.size():
			var f := -cam.global_transform.basis.z
			ls[i].global_position = cam.position + f * (2.0 + i * 1.5) + Vector3(randf_range(-2, 2), 0.3, randf_range(-2, 2))
		await _settle("vista %d com luzes" % k)
		k += 1
	print("MEMLIGHTS FIM")
	get_tree().quit()
