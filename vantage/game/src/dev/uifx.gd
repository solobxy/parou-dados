extends Node
## Animações da interface frame a frame, sem servidor: abranda o tempo (Engine.time_scale) e tira capturas seguidas
## de uma zona do ecrã, cada uma com o tempo da interface no nome (ms), para ver entradas, viragens e deslizes.
## Uso: xvfb-run -a godot --path . --rendering-method mobile --resolution 1600x720 -- --dev=uifx --scene=feed|market|menu
##      --out=/pasta [--sf=/tmp/menufx] [--slow=0.08]
## feed: duas kills seguidas (a 1.ª desce quando entra a 2.ª) e depois a saída; market: as cartas a entrar, duas a virar
## (o servidor responde a meio) e a revelação; menu: modo novo (realce a deslizar), separador novo (traço e página)
## e um aviso. No fim imprime «UIFX OK» com o número de capturas e as draw calls 2D do último frame.
var out := "/tmp"
var sf := "/tmp/menufx"
var slow := 0.08
var n := 0

func _ready() -> void:
	var scene := "feed"
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--out="): out = a.substr(6)
		elif a.begins_with("--scene="): scene = a.substr(8)
		elif a.begins_with("--sf="): sf = a.substr(5)
		elif a.begins_with("--slow="): slow = float(a.substr(7))
	DirAccess.make_dir_recursive_absolute(out)
	await get_tree().process_frame
	match scene:
		"feed": await _feed()
		"market": await _market()
		"menu": await _menu()
		"card": await _card()
	print("UIFX OK %s frames=%d draw2d=%d" % [scene, n, get_viewport().get_render_info(Viewport.RENDER_INFO_TYPE_CANVAS, Viewport.RENDER_INFO_DRAW_CALLS_IN_FRAME)])
	get_tree().quit()

## capturas até o relógio da interface avançar «secs» (tempo abrandado), recortadas em «r»
func _frames(tag: String, secs: float, r: Rect2i, every := 0.0) -> void:
	var t0 := Sfx.clock
	var last := -1.0
	while Sfx.clock - t0 < secs:
		await RenderingServer.frame_post_draw
		var el := Sfx.clock - t0
		if every > 0.0 and last >= 0.0 and el - last < every: continue
		last = el
		if OS.get_cmdline_user_args().has("--verbose"): print("FRAME %s %.3f real=%d" % [tag, el, Time.get_ticks_msec()])
		var img := get_viewport().get_texture().get_image()
		img.get_region(r).save_png("%s/%s_%04d.png" % [out, tag, int(round(el * 1000.0))])
		n += 1

func _wait(secs: float) -> void:
	var t0 := Sfx.clock
	while Sfx.clock - t0 < secs: await get_tree().process_frame

# ---------------------------------------------------------------- kill feed
func _feed() -> void:
	var sp := Vector3(44.77, 0, 12.54)
	var mv := MatchView.new()
	mv.setup({"you": 1, "team": 0, "atk": 0, "phase": "live", "phase_end": 999999, "round": 5, "score": [2, 2], "tick": 0, "seed": 7,
		"players": [{"pid": 1, "name": "Dinis", "team": 0, "agent": "kairo"}, {"pid": 2, "name": "Rook", "team": 1, "agent": "bram"},
			{"pid": 3, "name": "Lia", "team": 0, "agent": "sola"}, {"pid": 4, "name": "Vex", "team": 1, "agent": "saba"}]})
	add_child(mv)
	await get_tree().process_frame
	mv.started = true; mv.alive = true
	mv.cur_pos = sp; mv.prev_pos = sp
	mv.st.x = sp.x; mv.st.y = sp.y; mv.st.z = sp.z; mv.st.ground = true
	mv.yaw = 1.3251
	await get_tree().create_timer(1.0).timeout
	# sem o 3D (com o llvmpipe cada frame do mapa leva segundos): só o HUD por cima de um fundo cinzento
	get_viewport().disable_3d = true
	var vs := get_viewport().get_visible_rect().size
	var r := Rect2i(int(vs.x - 700), 60, 690, 150)
	Engine.time_scale = slow
	mv.hud.on_kill({"k": 1, "v": 2, "wid": 13, "hs": true})
	await _frames("feed_in", 0.34, r, 0.03)
	mv.hud.on_kill({"k": 3, "v": 4, "wid": 14, "hs": false})
	await _frames("feed_push", 0.34, r, 0.03)
	# saída: avança as duas linhas para o fim dos 6 s
	for row in mv.hud.feed.get_children(): row.t = 5.98
	await _frames("feed_out", 0.5, r, 0.05)
	Engine.time_scale = 1.0

# ---------------------------------------------------------------- After Hours
func _market() -> void:
	var a: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(sf + "/sf_before.json"))
	var b: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(sf + "/sf_after.json"))
	var bg := ColorRect.new(); bg.color = Color(0.06, 0.07, 0.09)
	bg.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT); add_child(bg)
	var s := StoreScreen.new()
	add_child(s)
	await get_tree().process_frame
	s._on_msg(a)
	await get_tree().create_timer(1.5).timeout
	var vs := get_viewport().get_visible_rect().size
	var full := Rect2i(0, 0, int(vs.x), int(vs.y))
	# o palco 3D do pacote fica por baixo do painel; sem ele cada frame é muito mais rápido no llvmpipe
	for v in s.find_children("*", "SubViewport", true, false): (v as SubViewport).disable_3d = true
	Engine.time_scale = slow
	s.market_open = true
	s._market()
	await _frames("market_deal", 0.6, full, 0.06)
	await _wait(0.3)
	# virar a 1.ª carta e, 60 ms depois, a 2.ª (como dois toques seguidos)
	var cards := s.find_children("*", "", true, false).filter(func(c): return c is StoreScreen.MarketCard)
	cards[0].pressed.emit()
	await _wait(0.06)
	cards[1].pressed.emit()
	# o servidor responde 0,25 s depois do 1.º toque (a carta fica de lado à espera e depois acaba de virar)
	var half := Rect2i(int(cards[0].global_position.x) - 30, int(cards[0].global_position.y) - 30, int(cards[0].size.x * 2 + 18 + 60), int(cards[0].size.y + 60))
	var t0 := Sfx.clock
	var replied := false
	while Sfx.clock - t0 < (0.5 if OS.get_cmdline_user_args().has("--probe") else 1.3):
		if not replied and Sfx.clock - t0 > 0.25:
			replied = true
			s._on_msg(b)
			await get_tree().process_frame
			for c in s.find_children("*", "", true, false):
				if c is StoreScreen.MarketCard: print("CARD i=%s rev=%s a=%.2f parent=%s" % [c.item.get("i"), c.item.get("revealed"), c.modulate.a, c.get_parent().get_parent().name])
		await RenderingServer.frame_post_draw
		var img := get_viewport().get_texture().get_image()
		img.get_region(half).save_png("%s/market_flip_%04d.png" % [out, int(round((Sfx.clock - t0) * 1000.0))])
		n += 1
	Engine.time_scale = 1.0
	await get_tree().create_timer(0.5).timeout
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png(out + "/market_after.png")

# ---------------------------------------------------------------- menu (modos, separadores, aviso)
func _menu() -> void:
	var m := Menu.new()
	add_child(m)
	await get_tree().create_timer(2.0).timeout
	if OS.get_cmdline_user_args().has("--no3d"):
		for v in m.find_children("*", "SubViewport", true, false): (v as SubViewport).disable_3d = true
	var vs := get_viewport().get_visible_rect().size
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png(out + "/menu_play.png")
	Engine.time_scale = slow
	if not OS.get_cmdline_user_args().has("--skip-mode"):
		m.set_mode("comp")
		await _frames("menu_mode", 0.3, Rect2i(0, 60, 420, 420), 0.03)
		m.set_mode("tdm")
		await _frames("menu_mode2", 0.3, Rect2i(0, 60, 420, 420), 0.03)
	m.show_tab("COLLECTION")
	await _frames("menu_tab", 0.36, Rect2i(0, 0, int(vs.x), int(vs.y)), 0.04)
	m.show_tab("CAREER")
	await _frames("menu_tab2", 0.36, Rect2i(0, 0, int(vs.x), int(vs.y)), 0.06)
	Menu.toast(m, "Equipped on Vanguard")
	await _frames("menu_toast", 0.3, Rect2i(int(vs.x / 2 - 300), int(vs.y - 130), 600, 120), 0.04)
	Engine.time_scale = 1.0

# uma carta revelada sozinha (sem loja), para ver o desenho da frente
func _card() -> void:
	var b: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(sf + "/sf_after.json"))
	var c := StoreScreen.MarketCard.new()
	c.item = b.market.items[0]
	c.position = Vector2(40, 40); c.size = Vector2(480, 260)
	add_child(c)
	var c2 := StoreScreen.MarketCard.new()
	c2.item = b.market.items[3]
	c2.position = Vector2(560, 40); c2.size = Vector2(480, 260)
	add_child(c2)
	await get_tree().create_timer(1.0).timeout
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().get_region(Rect2i(0, 0, 1100, 340)).save_png(out + "/card.png")
	n += 1
