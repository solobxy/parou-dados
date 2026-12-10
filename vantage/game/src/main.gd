extends Node
## Raiz da aplicação: ecrã de ligação, nome na primeira entrada, menus, partida e ecrã de resultado.
## Argumentos de teste: --dev=nome (ferramentas), --autoplay (entra logo em prática; --agent=chave escolhe o agente), --tab=STORE (abre um separador),
## --shot=ficheiro.png (tira uma captura ao fim de --shot-after segundos e sai), --open=buy|board|nobuy|report (abre um painel
## 2,5 s antes da captura; report = relatório de combate com dados de exemplo), --open=weapon:CHAVE[:COLEÇÃO[:VARIANTE[:NÍVEL]]] (abre a
## arma na coleção, com essa skin, variante de cor e nível escolhidos), --open=queue (procura partida 5 s antes da captura),
## --open=bundle (toca no cartão do pacote em destaque do PLAY), --open=market (abre o After Hours na loja; servidor com
## VANTAGE_MARKET=1 para o evento estar aberto), --open=identity[:cartão[:título]] (equipa e abre o cartão e título),
## --open=mastery[:agente] (AGENTES › MESTRIA), --open=hurt (levar tiro com 22 de vida, virado para o site mais perto), --open=xray (virado para o colega mais longe).
## Acessórios: --open=spray (vira-se para a parede mais perto e usa o 1.º spray), --open=spraywheel (roda dos sprays aberta),
## --open=gun:CHAVE (compra essa arma na fase de compras; com --name=dinis há dinheiro), --buddy=ARMA:BUDDY (equipa a buddy ao entrar),
## --open=still (fica parado: buddy e arma em repouso), --tab=COLLECTION --open=sprays|buddies|buddypick:ARMA, --tab=STORE --open=accessories.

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
var _spray_at := 0            # --open=spray: hora (real) de usar o spray
var test_buy := ""            # --buy=arma: compra-a no início da 1.ª fase de compras (capturas da 1.ª pessoa)
var test_buddy := ""          # --buddy=arma:buddy (equipa no perfil ao entrar)
var _shot_at := 0
var series_every := 0.0       # teste: captura de N em N segundos (tempo real) para rever uma partida inteira
var _series_next := 0
var _series_i := 0
var open_panel := ""          # teste: abre um painel da partida antes da captura (buy, board)
var shot_on := ""             # --shot-on=FASE[:segundos]: captura quando a partida entra nessa fase (select, load, buy...)
var _shot_on_wait := 2.5
var perf := false             # --perf: linha de desempenho de 5 em 5 s
var _fr_n := 0                # frames e pior frame desde a última linha de desempenho
var _fr_worst := 0.0
var _fr_t0 := 0
var _fr_last := 0               # µs do frame anterior (o delta do motor vem limitado; isto é o tempo real)
var _perf_next := 0

func _ready() -> void:
	UI.warm_icons()
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--dev="):
			var lim := 90.0   # --dev-timeout=N para ferramentas longas (medições com llvmpipe)
			for b in OS.get_cmdline_user_args(): if b.begins_with("--dev-timeout="): lim = float(b.substr(14))
			get_tree().create_timer(lim, true, false, true).timeout.connect(func(): print("DEV TIMEOUT"); get_tree().quit(2))
			var n: Node = load("res://src/dev/%s.gd" % a.substr(6)).new()
			add_child(n)
			return
		elif a == "--autoplay": autoplay = true
		elif a.begins_with("--queue="): auto_mode = a.substr(8)   # com --autoplay: practice (omissão), unrated ou tdm
		elif a == "--touchtest": add_child(load("res://src/dev/touchtest.gd").new())
		elif a.begins_with("--name="): test_name = a.substr(7)
		elif a.begins_with("--buddy="): test_buddy = a.substr(8)
		elif a.begins_with("--buy="): test_buy = a.substr(6)
		elif a.begins_with("--agent="): test_agent = a.substr(8)
		elif a.begins_with("--tab="): start_tab = a.substr(6)
		elif a.begins_with("--shot="): shot = a.substr(7)
		elif a.begins_with("--shot-after="): shot_after = float(a.substr(13))
		elif a.begins_with("--open="): open_panel = a.substr(7)
		elif a.begins_with("--series="): series_every = float(a.substr(9))
		elif a.begins_with("--shot-on="):
			var so := a.substr(10).split(":")
			shot_on = so[0]
			if so.size() > 1: _shot_on_wait = float(so[1])
		elif a == "--perf": perf = true   # linha de desempenho a cada 5 s mesmo sem captura (ver _perf_line)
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
	if shot != "" and shot_on == "":
		# tempo real (com poucos FPS o tempo do motor anda mais devagar)
		_shot_at = Time.get_ticks_msec() + int(shot_after * 1000.0)
	if shot != "" or perf: _perf_next = Time.get_ticks_msec() + 5000
	if perf:
		# acontecimentos da partida com a hora e a memória do processo (para ligar picos de memória ou de frames a uma causa)
		Net.message.connect(func(m: Dictionary):
			var t := str(m.get("t", ""))
			if t in ["phase", "abil", "ult", "kill", "round", "spike", "buy", "match", "over"]:
				var info := str(m.get("phase", m.get("slot", "")))
				if t == "kill": info = "k=%d v=%d me=%d feed=%d" % [int(m.k), int(m.v), match_view.me if match_view else -1,
					match_view.hud.feed.get_child_count() if match_view and match_view.hud else -1]
				print("EV t=%.1f %s %s rss=%dM" % [Time.get_ticks_msec() / 1000.0, t, info, _rss_mb()]))

## linha de diagnóstico a cada 5 s (capturas de teste e --perf): FPS médio e pior frame do intervalo, fase da partida,
## desenho (draw calls, objetos, primitivas), memória do motor (mem), de vídeo (vmem/tex/buf) e do processo (rss, Linux) e
## pipelines compilados até agora (canvas/malha/superfície/desenho/especialização: cada um custa memória ao driver)
func _perf_line() -> void:
	var P := Performance
	var now := Time.get_ticks_msec()
	var fps_avg := 1000.0 * _fr_n / maxf(1.0, now - _fr_t0)
	var vp := get_viewport()
	var dsplit := "%d/%d/%d" % [vp.get_render_info(Viewport.RENDER_INFO_TYPE_VISIBLE, Viewport.RENDER_INFO_DRAW_CALLS_IN_FRAME),
		vp.get_render_info(Viewport.RENDER_INFO_TYPE_SHADOW, Viewport.RENDER_INFO_DRAW_CALLS_IN_FRAME),
		vp.get_render_info(Viewport.RENDER_INFO_TYPE_CANVAS, Viewport.RENDER_INFO_DRAW_CALLS_IN_FRAME)]
	print("t=%.0f fps=%.1f worst=%dms phase=%s draws=%d(3d/sombra/2d %s) objs=%d prims=%dk mem=%dM obj=%d res=%d nodes=%d orphan=%d vmem=%dM tex=%dM buf=%dM rss=%dM pipes=%d/%d/%d/%d/%d" % [
		now / 1000.0, fps_avg, int(_fr_worst * 1000.0), match_view.phase if match_view else "menu",
		RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME), dsplit,
		RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_OBJECTS_IN_FRAME),
		RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME) / 1000,
		int(P.get_monitor(P.MEMORY_STATIC) / 1048576.0), int(P.get_monitor(P.OBJECT_COUNT)), int(P.get_monitor(P.OBJECT_RESOURCE_COUNT)),
		int(P.get_monitor(P.OBJECT_NODE_COUNT)), int(P.get_monitor(P.OBJECT_ORPHAN_NODE_COUNT)),
		int(P.get_monitor(P.RENDER_VIDEO_MEM_USED) / 1048576.0), int(P.get_monitor(P.RENDER_TEXTURE_MEM_USED) / 1048576.0),
		int(P.get_monitor(P.RENDER_BUFFER_MEM_USED) / 1048576.0), _rss_mb(),
		int(P.get_monitor(P.PIPELINE_COMPILATIONS_CANVAS)), int(P.get_monitor(P.PIPELINE_COMPILATIONS_MESH)),
		int(P.get_monitor(P.PIPELINE_COMPILATIONS_SURFACE)), int(P.get_monitor(P.PIPELINE_COMPILATIONS_DRAW)),
		int(P.get_monitor(P.PIPELINE_COMPILATIONS_SPECIALIZATION))])
	_fr_n = 0; _fr_worst = 0.0; _fr_t0 = now
	if perf and match_view and match_view.phase == "live" and not _dumped:
		_dumped = true
		_perf_dump()
	if perf and match_view and not _dumped2d.has(match_view.phase) and match_view.phase in ["buy", "live"]:
		_dumped2d[match_view.phase] = true
		_perf_dump2d()

var _dumped2d := {}

## 2D (--perf, uma vez na compra e outra na ronda): nós de desenho visíveis por ramo do HUD (≈ draw calls do canvas)
func _perf_dump2d() -> void:
	var root: Node = match_view.hud
	while root.get_child_count() <= 2 and root.get_child_count() > 0: root = root.get_child(0)
	var rows := []
	for c in root.get_children():
		var n := 0
		for d in [c] + c.find_children("*", "CanvasItem", true, false):
			if d is CanvasItem and (d as CanvasItem).is_visible_in_tree(): n += 1
		if n > 0: rows.append([n, str(c.name) + ":" + c.get_class()])
	rows.sort_custom(func(a, b): return a[0] > b[0])
	for r in rows.slice(0, 20): print("DUMP2D %s %-40s visíveis=%d" % [match_view.phase, r[1], r[0]])
	if "--perf-attr" in OS.get_cmdline_user_args(): _perf_attrib2d(root, match_view.phase)

## draw calls 2D de cada ramo do HUD: esconde-o 2 frames e vê quanto descem (--perf --perf-attr; um ramo de cada vez;
## lento com o renderizador por software: ~6 frames por ramo)
func _perf_attrib2d(root: Node, ph: String) -> void:
	var vp := get_viewport()
	var rows := []
	for c in root.get_children():
		if not (c is CanvasItem) or not (c as CanvasItem).visible or match_view == null: continue
		for _i in 2: await RenderingServer.frame_post_draw
		if not is_instance_valid(c) or match_view == null: return
		var b0 := vp.get_render_info(Viewport.RENDER_INFO_TYPE_CANVAS, Viewport.RENDER_INFO_DRAW_CALLS_IN_FRAME)
		(c as CanvasItem).visible = false
		for _i in 2: await RenderingServer.frame_post_draw
		if not is_instance_valid(c): return
		var b1 := vp.get_render_info(Viewport.RENDER_INFO_TYPE_CANVAS, Viewport.RENDER_INFO_DRAW_CALLS_IN_FRAME)
		(c as CanvasItem).visible = true
		rows.append([b0 - b1, b0, str(c.name) + ":" + c.get_class()])
	rows.sort_custom(func(a, b): return a[0] > b[0])
	for r in rows: if r[0] != 0: print("DRAW2D %s %-40s %d (de %d)" % [ph, r[2], r[0], r[1]])

var _dumped := false

## uma vez por partida (--perf, ronda a decorrer): malhas visíveis agrupadas pelo ramo da cena, com superfícies e
## triângulos, para ver o que pesa nas draw calls
func _perf_dump() -> void:
	var groups := {}
	for n in match_view.find_children("*", "GeometryInstance3D", true, false):
		var gi := n as GeometryInstance3D
		if not gi.is_visible_in_tree(): continue
		var rel := str(match_view.get_path_to(gi)).split("/")
		var key := "/".join(rel.slice(0, mini(2, rel.size() - 1))) + ":" + gi.get_class()
		var g: Array = groups.get(key, [0, 0, 0])
		g[0] += 1
		if gi is MeshInstance3D and (gi as MeshInstance3D).mesh:
			var mesh: Mesh = (gi as MeshInstance3D).mesh
			g[1] += mesh.get_surface_count()
			if mesh is ArrayMesh:
				for si in mesh.get_surface_count(): g[2] += (mesh as ArrayMesh).surface_get_array_index_len(si) / 3 if (mesh as ArrayMesh).surface_get_array_index_len(si) > 0 else (mesh as ArrayMesh).surface_get_array_len(si) / 3
		groups[key] = g
	var keys := groups.keys()
	keys.sort_custom(func(a, b): return groups[a][1] > groups[b][1])
	for k in keys: print("DUMP %-60s n=%d surf=%d tris=%d" % [k, groups[k][0], groups[k][1], groups[k][2]])

## memória residente do processo em MB (/proc/self/status; 0 fora do Linux/Android)
static func _rss_mb() -> int:
	var f := FileAccess.open("/proc/self/status", FileAccess.READ)
	if f == null: return 0
	while not f.eof_reached():
		var l := f.get_line()
		if l.begins_with("VmRSS:"): return int(l.substr(6).strip_edges().split(" ")[0]) / 1024
	return 0

func _process(_d: float) -> void:
	var us := Time.get_ticks_usec()
	if _fr_last > 0:
		_fr_n += 1
		_fr_worst = maxf(_fr_worst, (us - _fr_last) / 1000000.0)
	_fr_last = us
	if _perf_next > 0 and Time.get_ticks_msec() >= _perf_next:
		_perf_next = Time.get_ticks_msec() + 5000
		_perf_line()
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
	# --open=weapon:phase:redline:venom:3 (ou redline::3) escolhe ainda o nível da skin
	if open_panel.begins_with("weapon:") and menu and Net.profile.has("owned"):
		var op := open_panel.substr(7).split(":")
		for cs in menu.find_children("*", "CollectionScreen", true, false):
			cs._open(op[0])
			cs.detail.modulate.a = 1.0   # sem a entrada suave: com o palco 3D o xvfb anda a <1 fps e a captura apanhava-a a meio
			if op.size() >= 2:
				cs.sel_skin = op[1] + ":" + op[0]
				cs.sel_var = op[2] if op.size() >= 3 else CollectionScreen.variant_for(cs.sel_skin)
				# --open=weapon:phase:redline::3 (ou :venom:3) escolhe também o nível da skin
				cs.sel_lv = int(op[3]) if op.size() >= 4 else (CollectionScreen.level_shown(cs.sel_skin) if CollectionScreen.has_levels(cs.sel_skin) else 0)
				cs._fill_list()
				if op.size() >= 4: cs._preview_level(false)
		open_panel = ""
	# acessórios: --tab=COLLECTION --open=sprays|buddies|buddypick:ARMA ; --tab=STORE --open=accessories
	if open_panel in ["sprays", "buddies"] and menu and Net.profile.has("cos"):
		var cl := menu.find_children("*", "CollectionScreen", true, false)
		for cs in cl: (cs as CollectionScreen).open_page(open_panel)
		if not cl.is_empty(): open_panel = ""
	if open_panel.begins_with("buddypick:") and menu and Net.profile.has("cos") and not menu.find_children("*", "CollectionScreen", true, false).is_empty():
		for cs in menu.find_children("*", "CollectionScreen", true, false):
			cs._open(open_panel.substr(10))
			cs.detail.modulate.a = 1.0
			var bp := Accessories.BuddyPick.new(); bp.weapon = open_panel.substr(10)
			cs.detail.add_child(bp)
		open_panel = ""
	if open_panel == "accessories" and menu and Net.profile.has("cos"):
		for ss in menu.find_children("*", "StoreScreen", true, false):
			if not (ss as StoreScreen).data.is_empty():
				(ss as StoreScreen).open_accessories()
				open_panel = ""
	# --open=identity[:CARTÃO[:TÍTULO]]: equipa (no servidor) e abre o painel do cartão e título;
	# --open=mastery[:AGENTE]: AGENTES › MESTRIA desse agente
	if (open_panel.begins_with("identity") or open_panel.begins_with("mastery")) and menu and Net.profile.has("mastery") and (test_name == "" or str(Net.profile.get("name", "")) == test_name):
		var op := open_panel.split(":")
		if op[0] == "identity":
			if op.size() >= 2: Net.send_json({"t": "identity", "card": op[1], "title": op[2] if op.size() >= 3 else ""})
			menu.open_identity()
		else:
			if op.size() >= 2: menu.fav_agent = op[1]; menu.set_stage_agent(op[1])
			menu.agents_sub = "MASTERY"
			menu.show_tab("AGENTS")
		open_panel = ""
	# --open=queue: começa a procurar partida 5 s antes da captura (tempo e X na barra, fundo vermelho no PLAY)
	# --open=party[:CÓDIGO]: entra no grupo desse código (testes com um 2.º cliente) e abre o painel do grupo
	if open_panel.begins_with("party") and menu and Net.state == "online" and _shot_at > 0 and Time.get_ticks_msec() >= _shot_at - 6000:
		var pc := open_panel.substr(6)
		if pc != "": Net.send_json({"t": "party", "op": "join", "code": pc})
		else: Net.send_json({"t": "party", "op": "create"})
		# --friend=Nome#TAG: adiciona esse amigo (testes da lista de amigos)
		for a in OS.get_cmdline_user_args(): if a.begins_with("--friend="): Net.send_json({"t": "friends", "op": "add", "who": a.substr(9)})
		open_panel = "open_party_panel"
	if open_panel == "open_party_panel" and menu and _shot_at > 0 and Time.get_ticks_msec() >= _shot_at - 3000:
		open_panel = ""
		menu.open_party()
	# --open=hudedit[:3]: abre o editor de botões (e a predefinição de 3 dedos) para capturas
	if open_panel.begins_with("hudedit") and menu and _shot_at > 0 and Time.get_ticks_msec() >= _shot_at - 3000:
		var three := open_panel == "hudedit:3"
		open_panel = ""
		var ed := HudEditor.new()
		get_tree().root.add_child(ed)
		if three:
			await get_tree().create_timer(0.5).timeout
			ed.tc._layout(false); ed.tc.apply_layout(HudEditor.PRESET_3); ed._refresh()
	if open_panel == "queue" and menu and Net.state == "online" and _shot_at > 0 and Time.get_ticks_msec() >= _shot_at - 5000:
		menu.start_queue()
		open_panel = ""
	# --open=bundle: toca no cartão do pacote em destaque do PLAY (abre a loja nesse pacote) 6 s antes da captura
	if open_panel == "market:flip" and menu and Net.state == "online" and _shot_at > 0 and Time.get_ticks_msec() >= _shot_at - 9000:
		# teste: vira as duas primeiras cartas e depois abre o painel
		Net.send_json({"t": "reveal", "i": 0}); Net.send_json({"t": "reveal", "i": 1}); Net.send_json({"t": "store"})
		open_panel = "market"
	if open_panel == "market" and menu and _shot_at > 0 and Time.get_ticks_msec() >= _shot_at - 6000:
		for ss in menu.find_children("*", "StoreScreen", true, false):
			if (ss as StoreScreen).data.get("market") is Dictionary:
				(ss as StoreScreen).market_open = true
				(ss as StoreScreen)._market()
				open_panel = ""
	if open_panel == "bundle" and menu and not menu.store_data.is_empty() and _shot_at > 0 and Time.get_ticks_msec() >= _shot_at - 6000:
		menu._news_tap("bundle")
		open_panel = ""
	if open_panel != "" and _shot_at > 0 and Time.get_ticks_msec() >= _shot_at - (15000 if open_panel in ["report", "knife"] else 9000 if open_panel == "spray" or open_panel.begins_with("gun:") else 2500) and match_view and match_view.hud:
		if open_panel == "buy": match_view.hud.buy.open()
		elif open_panel.begins_with("wstats"):   # números de uma arma na loja (--open=wstats:gavel)
			match_view.hud.buy.stats_key = open_panel.get_slice(":", 1) if ":" in open_panel else "vanguard"
			match_view.hud.buy.open()
		elif open_panel == "board": match_view.hud.board.toggle()
		elif open_panel == "pmenu":   # tabela com o menu de um jogador aberto (silenciar / denunciar)
			match_view.hud.board.toggle()
			var other := 0
			for pid in match_view.roster: if int(pid) != match_view.me: other = int(pid)
			match_view.hud.board._player_menu(other, str(match_view.roster.get(other, {}).get("name", "?")), Vector2(600, 300))
		elif open_panel == "nobuy": match_view.hud.buy.close()   # capturas da fase de compra sem o menu
		elif open_panel == "report": match_view.hud.buy.close(); match_view.hud.report.show_demo()   # relatório de combate (dados de exemplo)
		elif open_panel == "abarm" or open_panel == "abcast":   # 2 toques: escolhe o E (a captura mostra o CANCELAR); abcast também dispara
			var tc = match_view.hud.touch
			tc.autoplay = false; match_view.hud.buy.close(); match_view.buttons = 0
			var n0: int = match_view.charges("e")
			tc._btn_down("ab_e"); tc._btn_up("ab_e")
			print("ABARM armed=%s n=%d tap=%d" % [tc.armed, n0, match_view.tap])
			if open_panel == "abcast":
				get_tree().create_timer(0.6).timeout.connect(func():
					tc._btn_down("fire"); print("ABCAST pressed armed=%s tap=%d" % [tc.armed, match_view.tap])
					get_tree().create_timer(0.3).timeout.connect(func(): tc._btn_up("fire"))
					get_tree().create_timer(1.6).timeout.connect(func(): print("ABCAST after n=%d (before %d) armed=%s" % [match_view.charges("e"), n0, tc.armed])))
		elif open_panel == "rech": match_view.hud.buy.close(); match_view.ab_n["e"] = 0; match_view.rech_at = Time.get_ticks_msec() + 27400   # assinatura a recarregar (contagem no botão)
		elif open_panel == "autorun":   # corrida automática: joystick até ao cadeado, larga; a captura mostra se continuou a andar
			match_view.hud.touch.autoplay = false; match_view.hud.buy.close(); match_view.hud.touch.demo_lock()
			print("AUTORUN lock=%s pos=%s" % [match_view.hud.touch.run_lock, match_view.cur_pos])
			get_tree().create_timer(1.2).timeout.connect(func(): print("AUTORUN after pos=%s lock=%s" % [match_view.cur_pos, match_view.hud.touch.run_lock]))
		elif open_panel == "xhair":   # definições da mira (linhas de fora ligadas) por cima da partida
			match_view.hud.buy.close(); Settings.set_v("xh_outer", true); Settings.set_v("xh_dot", true); match_view.hud.open_settings()
			for ss in match_view.hud.find_children("*", "SettingsScreen", true, false): ss._show("CROSSHAIR")
		elif open_panel == "hurt":   # levar tiro da frente-esquerda com pouca vida (seta âmbar, vida a piscar, marcas dos sites)
			match_view.hud.buy.close(); match_view.hud.dev_hp = 22
			match_view.hud.touch.autoplay = false
			# virar para o site mais perto (as letras dos sites com a distância ficam à vista)
			var sl: Array = Hud.SiteMarks.site_list(Data.map.meta.get("sites", {}), match_view.cur_pos)
			if not sl.is_empty():
				var to: Vector3 = sl[0][1] - match_view.cur_pos
				match_view.yaw = -atan2(to.x, -to.z); match_view.pitch = 0.0
			var mv := match_view
			var fw := Vector3(-sin(mv.yaw), 0, -cos(mv.yaw)); var rt := Vector3(cos(mv.yaw), 0, -sin(mv.yaw))
			mv.hud.dmg_ind.hold = true
			mv.hud.damage_from(mv.cur_pos + Vector3(0, 1.5, 0) + fw * 8.0 - rt * 5.0, 52)
		elif open_panel == "xray":   # virar para o colega vivo mais longe (quase sempre atrás de uma parede): silhueta verde-água
			match_view.hud.buy.close(); match_view.hud.touch.autoplay = false
			var far := -1.0; var tgt := Vector3.ZERO
			for pid in match_view.remotes:
				var rp: RemotePlayer = match_view.remotes[pid]
				if rp.mate and rp.alive and rp.global_position.distance_to(match_view.cur_pos) > far:
					far = rp.global_position.distance_to(match_view.cur_pos); tgt = rp.global_position
			if far > 0.0:
				var to: Vector3 = tgt - match_view.cur_pos
				match_view.yaw = -atan2(to.x, -to.z); match_view.pitch = 0.0
		elif open_panel == "drops":   # armas no chão à frente (só no cliente, para ver como ficam)
			match_view.hud.buy.close(); match_view.hud.touch.autoplay = false
			var mv := match_view
			var fw := Vector3(-sin(mv.yaw), 0, -cos(mv.yaw)); var rt := Vector3(cos(mv.yaw), 0, -sin(mv.yaw))
			var l := []
			var ks := ["vanguard", "verdict", "longbow", "hornet"]
			for i in ks.size():
				var at: Vector3 = mv.cur_pos + fw * (2.2 + i * 0.9) + rt * (i - 1.5) * 0.9
				l.append([i + 1, int(Data.weapon_by_key[ks[i]].id), at.x, mv.cur_pos.y, at.z, i * 0.8])
			mv.drops.set_list(l)
			mv.pitch = -0.45
		elif open_panel == "knife": match_view.hud.buy.close(); match_view.slot_req = 3   # faca na mão (ícone do disparo)
		elif open_panel == "spray":   # virar para a parede mais perto (1,3–4,5 m) e usar o 1.º spray da roda
			match_view.hud.buy.close(); match_view.hud.touch.autoplay = false
			_face_wall(match_view)
			_spray_at = Time.get_ticks_msec() + 2500   # tempo real: as entradas com a mira nova chegam primeiro ao servidor
		elif open_panel == "spraywheel":   # roda aberta com o spray de cima escolhido
			match_view.hud.buy.close(); match_view.hud.touch.autoplay = false
			var sw: SprayWheel = match_view.hud.spray_wheel
			sw.open(get_viewport().get_visible_rect().size / 2.0)
			sw.drag(sw.c + Vector2(0, -90))
		elif open_panel.begins_with("gun:"):   # comprar uma arma (a buddy dessa arma aparece na 1.ª pessoa)
			match_view.hud.buy.close(); match_view.hud.touch.autoplay = false
			Net.send_json({"t": "buy", "item": open_panel.substr(4)})
			match_view.slot_req = 1
		elif open_panel == "still":
			match_view.hud.buy.close(); match_view.hud.touch.autoplay = false
		open_panel = ""
	# --shot-on=load: captura N s depois de a partida entrar nessa fase (o ecrã VS, a escolha de agente...)
	if shot_on != "" and match_view and match_view.phase == shot_on:
		shot_on = ""
		_shot_at = Time.get_ticks_msec() + int(_shot_on_wait * 1000.0)
	# --open=mapcard: o MATCH FOUND já no cartão do mapa (--map=KILN), por cima do menu
	if open_panel == "mapcard" and menu and _shot_at > 0 and Time.get_ticks_msec() >= _shot_at - 1200:
		open_panel = ""
		var mf := MatchFound.new()
		mf.map_name = str(Data.map.meta.name); mf.mode_key = "unrated"; mf.mode_name = "UNRATED"
		mf.t = MatchFound.DUR + 1.2
		var top := CanvasLayer.new(); top.layer = 50
		add_child(top); top.add_child(mf)
	if test_buy != "" and match_view and match_view.phase == "buy" and match_view.started:
		Net.send_json({"t": "buy", "item": test_buy})
		match_view.slot_req = 1
		test_buy = ""
	if _spray_at > 0 and Time.get_ticks_msec() >= _spray_at and match_view:
		_spray_at = 0
		match_view.hud.spray_wheel.quick()
	if _shot_at > 0 and Time.get_ticks_msec() >= _shot_at:
		_shot_at = 0
		_take_shot()

## testes: vira a vista para a parede mais perto entre 1,3 e 4,5 m (16 direções, um pouco para baixo)
func _face_wall(mv: MatchView) -> void:
	var o := mv.cur_pos + Vector3(0, 1.55, 0)
	var best := INF; var by := mv.yaw
	for k in 24:
		var a := TAU * k / 24.0
		var d := Vector3(-sin(a), -0.08, -cos(a)).normalized()
		var t: float = Data.world.ray(o.x, o.y, o.z, d.x, d.y, d.z, 4.5)
		if t >= 1.3 and t < best: best = t; by = a
	mv.yaw = by; mv.pitch = -0.08
	print("FACEWALL d=%.2f yaw=%.2f" % [best, by])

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
	# --mode=custom: o PLAY já com esse modo escolhido (capturas)
	for a in OS.get_cmdline_user_args(): if a.begins_with("--mode="): menu.call_deferred("set_mode", a.substr(7))

func _on_msg(m: Dictionary) -> void:
	match m.get("t", ""):
		"welcome":
			if test_name != "": Net.send_json({"t": "name", "name": test_name})
			if test_buddy.contains(":"): Net.send_json({"t": "cosequip", "kind": "buddy", "weapon": test_buddy.split(":")[0], "id": test_buddy.split(":")[1]})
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
	# o servidor escolhe o mapa de cada partida (rotação): mundo de colisão, nível, minimapa e callouts passam a ser os dele
	if not Data.use_map(str(m.get("map", ""))): push_warning("mapa desconhecido: %s" % str(m.get("map", "")))
	match_view = MatchView.new()
	match_view.setup(m)
	match_view.finished.connect(_on_finished)
	add_child(match_view)
	if autoplay and test_agent != "" and str(m.get("phase", "")) == "select": Net.send_json({"t": "agent", "key": test_agent, "lock": true})
	# partida nova (início da escolha de agente): «MATCH FOUND» por cima, como no Valorant
	if str(m.get("phase", "")) == "select":
		var mf := MatchFound.new()
		mf.map_name = str(m.get("map", ""))
		mf.mode_key = str(m.get("mode", "unrated"))
		mf.mode_name = str(Menu.mode_info(mf.mode_key)[0])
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
