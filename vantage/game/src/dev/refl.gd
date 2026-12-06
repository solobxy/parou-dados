extends Node3D
## Reflexos da arma na mão: os mesmos sítios do mapa sem (linha de cima) e com (linha de baixo) os pontos de
## reflexo. Imprime a diferença média por sítio para confirmar que os reflexos mudaram mesmo.
## Uso: xvfb-run godot --path game --rendering-method mobile -- --dev=refl [--skin=azulejo:vanguard] [--map=verge]
##      → /home/claude/shots/refl.png e refl_full.png
const CCS := [1.0, 0.4]

func _ready() -> void:
	var skins := ["azulejo:vanguard", "vanguard"]
	for a in OS.get_cmdline_user_args(): if a.begins_with("--skins="): skins = Array(a.substr(8).split(","))
	var sk: String = skins[0]
	var lv := Level.new(); lv.probes_on = false; add_child(lv); lv.build(Data.map, 1)
	var cam := Camera3D.new(); cam.fov = 103; cam.keep_aspect = Camera3D.KEEP_WIDTH
	add_child(cam); cam.current = true
	var arms: ViewArms = null
	var wkey := func(id: String) -> String: return id.split(":")[1] if ":" in id else id
	var set_skin := func(id: String) -> void:
		if arms: arms.queue_free()
		arms = ViewArms.new(Data.agents[0].look)
		cam.add_child(arms)
		arms.skins = {wkey.call(id): id} if ":" in id else {}
		arms.key = wkey.call(id)
		await get_tree().process_frame
	var set_cc := func(v: float) -> void:
		for mi in arms.find_children("*", "MeshInstance3D", true, false):
			var m: MeshInstance3D = mi
			for si in m.get_surface_override_material_count():
				var mt := m.get_active_material(si)
				if mt is ShaderMaterial: (mt as ShaderMaterial).set_shader_parameter("cc_k", v)
			if m.material_override is ShaderMaterial: (m.material_override as ShaderMaterial).set_shader_parameter("cc_k", v)
	await set_skin.call(sk)
	# sítios: nomes do mapa (ou zonas), à altura dos olhos, a olhar pela rua mais comprida
	var W: SimWorld = Data.world
	var pts: Array = []
	var meta: Dictionary = Data.map.meta
	if meta.has("callouts"):
		for c in meta.callouts: pts.append(Vector2(c[1], c[2]))
	elif meta.has("zones"):
		for zn in meta.zones: pts.append(Vector2((zn[1] + zn[3]) * 0.5, (zn[2] + zn[4]) * 0.5))
	var spots: Array = []
	for i in [0, 2, 4, 6, 8, 10]:
		if i >= pts.size(): break
		var p: Vector2 = pts[i]
		var d := W.ray(p.x, 12.0, p.y, 0.0, -1.0, 0.0, 30.0)
		var fy := 12.0 - d if d < 30.0 else 0.0
		if fy > 3.0 or W.blocked(p.x, fy + 0.05, p.y, 0.4, 1.8): continue
		var best := Vector3.FORWARD; var bl := 0.0
		for k in 8:
			var dir := Vector3(cos(k * PI / 4.0), 0.0, sin(k * PI / 4.0))
			var L := W.ray(p.x, fy + 1.6, p.y, dir.x, 0.0, dir.z, 60.0)
			if L > bl: bl = L; best = dir
		spots.append([Vector3(p.x, fy + 1.62, p.y), best])
		if spots.size() >= 4: break
	await get_tree().create_timer(1.5).timeout
	Engine.time_scale = 0.0
	var shoot := func(ccs: Array) -> Array:
		var out := []
		for id in skins:
			Engine.time_scale = 1.0
			await set_skin.call(id)
			await get_tree().create_timer(1.2).timeout
			Engine.time_scale = 0.0
			for v in ccs:
				set_cc.call(v)
				for s in spots:
					cam.position = s[0]; cam.look_at(s[0] + s[1] + Vector3(0, -0.12, 0), Vector3.UP)
					for f in 4: await get_tree().process_frame
					await RenderingServer.frame_post_draw
					out.append(get_viewport().get_texture().get_image())
		return out
	var off: Array = await shoot.call([1.0])
	var t0 := Time.get_ticks_msec()
	lv.add_probes(Data.map, 1)
	print("REFL pontos: %d" % lv.probes.size())
	get_viewport().scaling_3d_scale = 0.1    # imagem pequena enquanto se espera (mais rápido no xvfb)
	for f in lv.probes.size() * 14 + 30: await get_tree().process_frame
	get_viewport().scaling_3d_scale = 1.0
	print("REFL espera %d ms" % (Time.get_ticks_msec() - t0))
	var on: Array = await shoot.call(CCS)
	var w0: int = (off[0] as Image).get_width(); var h0: int = (off[0] as Image).get_height()
	var cx := int(w0 * 0.45); var cy := int(h0 * 0.55); var cw := int(w0 * 0.27); var ch := h0 - cy
	var ns := spots.size(); var nc := CCS.size()
	var rows := skins.size() * (1 + nc)
	var sheet := Image.create(cw * ns, ch * rows, false, Image.FORMAT_RGBA8)
	var put := func(im: Image, col: int, row: int) -> Image:
		im.convert(Image.FORMAT_RGBA8)
		var r := im.get_region(Rect2i(cx, cy, cw, ch))
		sheet.blit_rect(r, Rect2i(0, 0, cw, ch), Vector2i(col * cw, row * ch))
		return r
	for si in skins.size():
		for i in ns:
			var ra: Image = put.call(off[si * ns + i], i, si * (1 + nc))
			for ci in nc:
				var rb: Image = put.call(on[(si * nc + ci) * ns + i], i, si * (1 + nc) + 1 + ci)
				var diff := 0.0; var n := 0
				for y in range(0, ch, 3):
					for x in range(0, cw, 3):
						var ca := ra.get_pixel(x, y); var cb := rb.get_pixel(x, y)
						diff += absf(ca.r - cb.r) + absf(ca.g - cb.g) + absf(ca.b - cb.b); n += 1
				print("REFL %s cc %.2f sitio %d dif %.4f" % [skins[si], CCS[ci], i, diff / n])
	sheet.save_png("/home/claude/shots/refl.png")
	(on[1] as Image).save_png("/home/claude/shots/refl_full.png")
	print("REFL FIM")
	get_tree().quit()
