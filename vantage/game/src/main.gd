extends Node
## Raiz da aplicação: ecrã de ligação, nome na primeira entrada, menus, partida e ecrã de resultado.
## Argumentos de teste: --dev=nome (ferramentas), --autoplay (entra logo em prática; --agent=chave escolhe o agente), --tab=STORE (abre um separador),
## --shot=ficheiro.png (tira uma captura ao fim de --shot-after segundos e sai), --open=buy|board|nobuy|report (abre um painel
## 2,5 s antes da captura; report = relatório de combate com dados de exemplo), --open=weapon:CHAVE[:COLEÇÃO[:VARIANTE]] (abre a
## arma na coleção, com essa skin e variante de cor escolhidas), --open=queue (procura partida 5 s antes da captura),
## --open=bundle (toca no cartão do pacote em destaque do PLAY).

var ui: CanvasLayer
var menu: Menu
var match_view: MatchView
var result: ResultScreen
var name_box: Control
var autoplay := false
var test_agent := ""          # teste (com --autoplay): --agent=faro escolhe e tranca esse agente ao entrar na partida
var start_tab := ""
var shot := ""
var shot_after := 6.0
var auto_mode := "practice"
var test_name := ""
var _shot_at := 0
var series_every := 0.0       # teste: captura de N em N segundos (tempo real) para rever uma partida inteira
var _series_next := 0
var _series_i := 0
var open_panel := ""          # teste: abre um painel da partida antes da captura (buy, board)

func _ready() -> void:
	UI.warm_icons()
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--dev="):
			get_tree().create_timer(90.0).timeout.connect(func(): print("DEV TIMEOUT"); get_tree().quit(2))
			var n: Node = load("res://src/dev/%s.gd" % a.substr(6)).new()
			add_child(n)
			return
		elif a == "--autoplay": autoplay = true
		elif a.begins_with("--queue="): auto_mode = a.substr(8)   # com --autoplay: practice (omissão), unrated ou tdm
		elif a == "--touchtest": add_child(load("res://src/dev/touchtest.gd").new())
		elif a.begins_with("--name="): test_name = a.substr(7)
		elif a.begins_with("--agent="): test_agent = a.substr(8)
		elif a.begins_with("--tab="): start_tab = a.substr(6)
		elif a.begins_with("--shot="): shot = a.substr(7)
		elif a.begins_with("--shot-after="): shot_after = float(a.substr(13))
		elif a.begins_with("--open="): open_panel = a.substr(7)
		elif a.begins_with("--series="): series_every = float(a.substr(9))
	get_window().min_size = Vector2i(960, 540)
	ui = CanvasLayer.new()
	ui.layer = 10
	add_child(ui)
	Net.message.connect(_on_msg)
	# tamanho da interface mudado nas definições: refaz os menus à nova escala e volta às definições
	Settings.changed.connect(func(k: String):
		if k == "ui_size" and match_view == null and menu:
			menu.queue_free(); menu = null
			start_tab = "SETTINGS"
			_show_menu())
	_show_menu()
	if shot != "":
		# tempo real (com poucos FPS o tempo do motor anda mais devagar)
		_shot_at = Time.get_ticks_msec() + int(shot_after * 1000.0)
		var tm := Timer.new(); tm.wait_time = 5.0; tm.autostart = true; add_child(tm)
		tm.timeout.connect(_perf_line)

## linha de diagnóstico a cada 5 s (capturas de teste): FPS, desenho e memória
func _perf_line() -> void:
	var P := Performance
	print("t=%.0f fps=%d match=%s draws=%d objs=%d prims=%dk mem=%dM obj=%d res=%d nodes=%d orphan=%d vmem=%dM tex=%dM buf=%dM" % [
		Time.get_ticks_msec() / 1000.0, Engine.get_frames_per_second(), match_view != null,
		RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME),
		RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_OBJECTS_IN_FRAME),
		RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME) / 1000,
		int(P.get_monitor(P.MEMORY_STATIC) / 1048576.0), int(P.get_monitor(P.OBJECT_COUNT)), int(P.get_monitor(P.OBJECT_RESOURCE_COUNT)),
		int(P.get_monitor(P.OBJECT_NODE_COUNT)), int(P.get_monitor(P.OBJECT_ORPHAN_NODE_COUNT)),
		int(P.get_monitor(P.RENDER_VIDEO_MEM_USED) / 1048576.0), int(P.get_monitor(P.RENDER_TEXTURE_MEM_USED) / 1048576.0),
		int(P.get_monitor(P.RENDER_BUFFER_MEM_USED) / 1048576.0)])

func _process(_d: float) -> void:
	# a caixa do nome sobe quando o teclado do telemóvel aparece (nunca fica tapada)
	if name_box and is_instance_valid(_name_v):
		var vs := get_viewport().get_visible_rect().size
		var kh := UI.keyboard_height(get_viewport())
		var want := vs.y * 0.26
		if kh > 0.0: want = minf(want, vs.y - kh - _name_v.size.y - 16.0)
		_name_v.position.y = lerpf(_name_v.position.y, maxf(8.0, want), minf(1.0, _d * 14.0))
	if series_every > 0.0 and Time.get_ticks_msec() >= _series_next:
		_series_next = Time.get_ticks_msec() + int(series_every * 1000.0)
		_series_i += 1
		var img := get_viewport().get_texture().get_image()
		img.resize(img.get_width() / 2, img.get_height() / 2)
		img.save_png("/home/claude/shots/series_%03d.png" % _series_i)
	# teste: --open=weapon:vanguard abre essa arma na coleção (com --tab=COLLECTION) antes da captura;
	# --open=weapon:phase:redline:venom escolhe também essa skin e variante de cor
	if open_panel.begins_with("weapon:") and menu and Net.profile.has("owned"):
		var op := open_panel.substr(7).split(":")
		for cs in menu.find_children("*", "CollectionScreen", true, false):
			cs._open(op[0])
			cs.detail.modulate.a = 1.0   # sem a entrada suave: com o palco 3D o xvfb anda a <1 fps e a captura apanhava-a a meio
			if op.size() >= 2:
				cs.sel_skin = op[1] + ":" + op[0]
				cs.sel_var = op[2] if op.size() >= 3 else CollectionScreen.variant_for(cs.sel_skin)
				cs._fill_list()
		open_panel = ""
	# --open=queue: começa a procurar partida 5 s antes da captura (tempo e X na barra, fundo vermelho no PLAY)
	if open_panel == "queue" and menu and Net.state == "online" and _shot_at > 0 and Time.get_ticks_msec() >= _shot_at - 5000:
		menu.start_queue()
		open_panel = ""
	# --open=bundle: toca no cartão do pacote em destaque do PLAY (abre a loja nesse pacote) 6 s antes da captura
	if open_panel == "bundle" and menu and not menu.store_data.is_empty() and _shot_at > 0 and Time.get_ticks_msec() >= _shot_at - 6000:
		menu._news_tap("bundle")
		open_panel = ""
	if open_panel != "" and _shot_at > 0 and Time.get_ticks_msec() >= _shot_at - (15000 if open_panel == "report" else 2500) and match_view and match_view.hud:
		if open_panel == "buy": match_view.hud.buy.open()
		elif open_panel == "board": match_view.hud.board.toggle()
		elif open_panel == "nobuy": match_view.hud.buy.close()   # capturas da fase de compra sem o menu
		elif open_panel == "report": match_view.hud.buy.close(); match_view.hud.report.show_demo()   # relatório de combate (dados de exemplo)
		open_panel = ""
	if _shot_at > 0 and Time.get_ticks_msec() >= _shot_at:
		_shot_at = 0
		_take_shot()

func _take_shot() -> void:
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png(shot)
	print("SHOT ", shot)
	get_tree().quit()

func _show_menu() -> void:
	if menu: return
	menu = Menu.new()
	ui.add_child(menu)
	if start_tab != "": menu.call_deferred("show_tab", start_tab)

func _on_msg(m: Dictionary) -> void:
	match m.get("t", ""):
		"welcome":
			if test_name != "": Net.send_json({"t": "name", "name": test_name})
			elif str(m.profile.get("name", "Agent")) == "Agent" and not autoplay: _ask_name()
			elif str(m.profile.get("name", "Agent")) == "Agent" and autoplay: Net.send_json({"t": "name", "name": "Tester%d" % (randi() % 900 + 100)})
			if autoplay and match_view == null: Net.send_json({"t": "queue", "mode": auto_mode})
		"match":
			_start_match(m)
		"name":
			if name_box and m.get("ok", false):
				var nb := name_box
				name_box = null
				var tw := nb.create_tween()
				tw.tween_property(nb, "modulate:a", 0.0, 0.2)
				tw.tween_callback(nb.queue_free)
			elif name_box:
				var err: Label = name_box.find_child("err", true, false)
				if err: err.text = "Use 3 to 16 letters, numbers, spaces, dots, dashes or underscores."

func _start_match(m: Dictionary) -> void:
	if match_view: return
	if menu: menu.queue_free(); menu = null
	if result: result.queue_free(); result = null
	Settings.in_match = true
	Settings.apply()
	match_view = MatchView.new()
	match_view.setup(m)
	match_view.finished.connect(_on_finished)
	add_child(match_view)
	if autoplay and test_agent != "" and str(m.get("phase", "")) == "select": Net.send_json({"t": "agent", "key": test_agent, "lock": true})
	# partida nova (início da escolha de agente): «MATCH FOUND» por cima, como no Valorant
	if str(m.get("phase", "")) == "select":
		var mf := MatchFound.new()
		mf.map_name = str(m.get("map", ""))
		mf.mode_name = "practice" if str(m.get("mode", "")) == "practice" else "unrated"
		var top := CanvasLayer.new()
		top.layer = 50   # por cima do HUD e da escolha de agente (camada 10)
		add_child(top)
		top.add_child(mf)
		mf.tree_exited.connect(top.queue_free)

func _on_finished(res: Dictionary) -> void:
	if match_view:
		match_view.queue_free()
		match_view = null
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	Settings.in_match = false
	Settings.apply()
	result = ResultScreen.new()
	result.res = res
	result.done.connect(func():
		var again := result.again
		result.queue_free(); result = null
		_show_menu()
		if autoplay: Net.send_json({"t": "queue", "mode": auto_mode})
		elif again and menu:
			# PLAY AGAIN: volta logo para a fila do mesmo modo
			var rm := str(res.get("mode", "unrated"))
			menu.mode = rm if rm in Menu.MODE_KEYS else "unrated"
			Net.send_json({"t": "queue", "mode": menu.mode})
			menu.queue_state = "searching"; menu.queue_t = 0.0
			menu.call_deferred("show_tab", "PLAY"))
	ui.add_child(result)

var _name_v: Control

## sugestão de nome (dá para entrar logo; tocar na caixa seleciona tudo para escrever por cima)
func _suggest_name() -> String:
	var a := ["Swift", "Iron", "Neon", "Silent", "Rapid", "Ghost", "Lunar", "Crimson", "Frost", "Echo", "Nova", "Steel"]
	var b := ["Fox", "Wolf", "Hawk", "Viper", "Raven", "Lynx", "Cobra", "Tiger", "Falcon", "Shark"]
	return "%s%s%d" % [a[randi() % a.size()], b[randi() % b.size()], randi() % 90 + 10]

static func _name_ok(t: String) -> bool:
	var re := RegEx.create_from_string("^[\\p{L}\\p{N} _.-]{3,16}$")
	return re.search(t) != null

func _ask_name() -> void:
	if name_box: return
	var vs := get_viewport().get_visible_rect().size
	name_box = Control.new()
	name_box.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	ui.add_child(name_box)
	var dim := ColorRect.new()
	dim.color = Color(UI.INK, 0.94)
	dim.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	name_box.add_child(dim)
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 14)
	v.position = Vector2(vs.x / 2.0 - 260, vs.y * 0.26); v.size = Vector2(520, 0)
	name_box.add_child(v)
	v.add_child(UI.caps("Welcome, agent", 15, UI.ALLY))
	v.add_child(UI.label("CHOOSE YOUR NAME", "display", 52, UI.TEXT))
	v.add_child(UI.label("This is how other players will see you. You can change it later in Settings.", "medium", 16, UI.TEXT2))
	var le := UI.text_field("Your name", 16, Vector2(520, 60), 24)
	le.name = "name"
	le.text = _suggest_name()
	v.add_child(le)
	var err := UI.label("", "medium", 15, UI.ENEMY)
	err.name = "err"
	v.add_child(err)
	var ok := W.btn("CONFIRM", Vector2(520, 60), true, func():
		var t := le.text.strip_edges()
		if not _name_ok(t):
			err.text = "Use 3 to 16 letters, numbers, spaces, dots, dashes or underscores."
			return
		err.text = ""
		Net.send_json({"t": "name", "name": t}))
	v.add_child(ok)
	le.text_submitted.connect(func(_t): ok.pressed.emit())
	le.text_changed.connect(func(_t): err.text = "")
	le.call_deferred("grab_focus")
	_name_v = v
