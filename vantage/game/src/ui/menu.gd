class_name Menu
extends Control
## Menus fora da partida: barra de topo (como no Valorant), início com o agente em 3D, jogar/fila,
## agentes, coleção (skins), loja, carreira e definições. Transições curtas (150-250 ms, ease-out).

signal play_requested(mode: String)

var tabs := ["HOME", "AGENTS", "COLLECTION", "STORE", "CAREER"]
var cur := "HOME"
var bar: Control
var content: Control
var stage: SubViewportContainer
var stage_vp: SubViewport
var stage_av: Avatar
var stage_cam: Camera3D
var stage_name: Label3D
var stage_rim: SpotLight3D
var prism_l: Label
var lvl_l: Label
var mode := "unrated"
var queue_state := "idle"
var queue_t := 0.0
var queue_box: Control
var queue_l: Label
var store_data := {}
var status_l: Label
var _t := 0.0
var fav_agent := "kairo"

func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	var bg := ColorRect.new()
	bg.color = UI.INK
	bg.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(bg)
	_build_stage()
	content = Control.new()
	content.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	content.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(content)
	_build_bar()
	status_l = UI.caps("", 15, UI.TEXT3)
	var vs0 := get_viewport_rect().size
	status_l.position = Vector2(vs0.x - 330, vs0.y - 26); status_l.size = Vector2(316, 20)
	status_l.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	add_child(status_l)
	Net.message.connect(_on_msg)
	Net.status_changed.connect(func(_s): _status())
	_status()
	show_tab("HOME")

func _exit_tree() -> void:
	if Net.message.is_connected(_on_msg): Net.message.disconnect(_on_msg)

func _status() -> void:
	match Net.state:
		"online": status_l.text = "Connected  ·  %d ms" % Net.rtt
		"connecting": status_l.text = "Connecting to server…"
		_: status_l.text = "Offline  ·  retrying"
	if Net.profile.has("prism"): _profile()

func _process(d: float) -> void:
	# música: a do menu continua enquanto procura partida; a tensa entra quando a partida é encontrada
	Music.play("queue" if queue_state == "found" else "menu")
	_t += d
	if stage_cam:
		stage_cam.position = Vector3(sin(_t * 0.18) * 0.05, 1.0 + sin(_t * 0.23) * 0.015, 5.2)
		stage_cam.rotation_degrees = Vector3(-3, 0, 0)
	if queue_state == "searching":
		queue_t += d
		if queue_l: queue_l.text = "FINDING MATCH  %d:%02d" % [int(queue_t) / 60, int(queue_t) % 60]
	if int(_t * 2.0) != int((_t - d) * 2.0): _status()

# ------------------------------------------------------------------ palco 3D de fundo
func _build_stage() -> void:
	# o palco ocupa só a parte direita: o agente fica sempre centrado nela, seja qual for a proporção do ecrã
	stage = SubViewportContainer.new()
	stage.stretch = true
	stage.anchor_left = 0.38; stage.anchor_right = 1.0; stage.anchor_bottom = 1.0
	stage.offset_top = 0; stage.offset_bottom = 0; stage.offset_left = 0; stage.offset_right = 0
	stage.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(stage)
	stage_vp = SubViewport.new()
	stage_vp.own_world_3d = true
	stage_vp.msaa_3d = Viewport.MSAA_2X
	stage_vp.transparent_bg = true
	stage.add_child(stage_vp)
	stage_cam = Camera3D.new()
	stage_cam.fov = 30
	stage_vp.add_child(stage_cam)
	var env := WorldEnvironment.new()
	var e := Environment.new()
	e.background_mode = Environment.BG_CLEAR_COLOR
	e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	e.ambient_light_color = Color(0.42, 0.47, 0.6); e.ambient_light_energy = 0.6
	e.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	e.glow_enabled = true; e.glow_intensity = 0.5; e.glow_bloom = 0.0
	env.environment = e
	stage_vp.add_child(env)
	# luz de estúdio: principal quente à frente, enchimento frio suave e um contorno de luz atrás na cor do agente
	var key := DirectionalLight3D.new(); key.rotation_degrees = Vector3(-24, 28, 0); key.light_energy = 1.35; key.light_color = Color(1.0, 0.96, 0.9)
	stage_vp.add_child(key)
	var fill := DirectionalLight3D.new(); fill.rotation_degrees = Vector3(-8, -140, 0); fill.light_energy = 0.35; fill.light_color = Color(0.7, 0.8, 1.0)
	stage_vp.add_child(fill)
	stage_rim = SpotLight3D.new(); stage_rim.position = Vector3(-1.4, 2.6, -1.8); stage_rim.light_energy = 6.0; stage_rim.spot_range = 7.0; stage_rim.spot_angle = 42.0
	stage_vp.add_child(stage_rim); stage_rim.look_at(Vector3(0, 1.1, 0))
	# poça de luz suave no chão (gradiente radial), sem disco sólido
	var pool := MeshInstance3D.new()
	var q := QuadMesh.new(); q.size = Vector2(3.6, 3.6); q.orientation = PlaneMesh.FACE_Y
	pool.mesh = q
	var gt := GradientTexture2D.new()
	gt.fill = GradientTexture2D.FILL_RADIAL; gt.fill_from = Vector2(0.5, 0.5); gt.fill_to = Vector2(1.0, 0.5)
	var g := Gradient.new(); g.set_color(0, Color(0.55, 0.95, 0.9, 0.32)); g.set_color(1, Color(0.2, 0.5, 0.6, 0.0))
	gt.gradient = g; gt.width = 256; gt.height = 256
	var pm := StandardMaterial3D.new(); pm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	pm.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA; pm.albedo_texture = gt
	pool.material_override = pm
	pool.position = Vector3(0, 0.005, 0)
	stage_vp.add_child(pool)
	stage_name = Label3D.new()
	stage_name.font = UI.font("display")
	stage_name.font_size = 512
	stage_name.pixel_size = 0.0022
	stage_name.modulate = Color(1, 1, 1, 0.06)
	stage_name.outline_size = 0
	stage_name.shaded = false
	stage_name.position = Vector3(0, 1.55, -2.4)
	stage_vp.add_child(stage_name)
	set_stage_agent(fav_agent)

func set_stage_agent(k: String) -> void:
	var ag: Dictionary = Data.agent_by_key.get(k, Data.agents[0])
	if stage_av: stage_av.queue_free()
	stage_av = Avatar.new(ag.look, Color(0, 0, 0, 0), false, true)
	stage_vp.add_child(stage_av)
	var head_y := 1.606 if stage_av.sex == "m" else 1.556
	stage_av.scale = Vector3.ONE * (RemotePlayer.HEAD_Y / (head_y * CharKit.SCALE))
	stage_av.position = Vector3(0, 0, 0)
	stage_av.rotation_degrees = Vector3(0, -16, 0)
	stage_av.play("fold_arms")   # pose confiante de lobby (braços cruzados), como os agentes no menu do Valorant
	stage_name.text = str(ag.name).to_upper()
	if stage_rim: stage_rim.light_color = Color(str(ag.get("color", "#7fd8ff"))).lerp(Color.WHITE, 0.25)
	# entrada: aparece a subir ligeiramente
	stage_av.position.y = -0.08
	var tw := stage_av.create_tween()
	tw.tween_property(stage_av, "position:y", 0.0, 0.35).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_CUBIC)

# ------------------------------------------------------------------ barra de topo
func _build_bar() -> void:
	bar = Control.new()
	bar.anchor_right = 1.0; bar.offset_bottom = 64
	add_child(bar)
	var bb := ColorRect.new()
	bb.color = Color(0.03, 0.04, 0.06, 0.82)
	bb.anchor_right = 1.0; bb.offset_bottom = 64
	bar.add_child(bb)
	var line := ColorRect.new()
	line.color = UI.LINE
	line.anchor_right = 1.0; line.offset_top = 64; line.offset_bottom = 65
	bar.add_child(line)
	var logo := Logo.new()
	logo.position = Vector2(20, 12); logo.size = Vector2(130, 40)
	bar.add_child(logo)
	var vs := get_viewport_rect().size
	# lado direito: moeda, nível e definições (medidos pelo texto, nunca se sobrepõem)
	var cog := TextureButton.new()
	cog.texture_normal = UI.icon("cog")
	cog.ignore_texture_size = true
	cog.stretch_mode = TextureButton.STRETCH_KEEP_ASPECT_CENTERED
	cog.position = Vector2(vs.x - 58, 12); cog.size = Vector2(44, 40)
	cog.modulate = UI.TEXT2
	cog.pressed.connect(func(): show_tab("SETTINGS"))
	bar.add_child(cog)
	lvl_l = UI.label("LV 1", "cond", 18, UI.TEXT2, HORIZONTAL_ALIGNMENT_RIGHT)
	lvl_l.position = Vector2(vs.x - 124, 19); lvl_l.size = Vector2(56, 26)
	bar.add_child(lvl_l)
	prism_l = UI.label("◆ 0", "cond", 20, UI.TEXT, HORIZONTAL_ALIGNMENT_RIGHT)
	prism_l.position = Vector2(vs.x - 250, 18); prism_l.size = Vector2(118, 26)
	bar.add_child(prism_l)
	# separadores: JOGAR ao centro (como no Valorant) se couber; senão, distribuídos pelo espaço do meio
	var f := UI.font("cond")
	var lo := 160.0
	var hi := vs.x - 262.0
	var play_w := clampf(vs.x * 0.13, 150.0, 200.0)
	var names := ["HOME", "CAREER", "PLAY", "AGENTS", "COLLECTION", "STORE"]
	var ws := []
	for n in names: ws.append(play_w if n == "PLAY" else f.get_string_size(n, HORIZONTAL_ALIGNMENT_LEFT, -1, 18).x + 26.0)
	var gap := 22.0
	var cx := vs.x / 2.0
	var left_need: float = ws[0] + ws[1] + gap * 2
	var right_need: float = ws[3] + ws[4] + ws[5] + gap * 3
	var xs := []
	if cx - play_w / 2.0 - left_need >= lo and cx + play_w / 2.0 + right_need <= hi:
		var x := cx - play_w / 2.0
		xs = [x - gap - ws[1] - gap - ws[0], x - gap - ws[1], x, 0.0, 0.0, 0.0]
		x = cx + play_w / 2.0 + gap
		for i in [3, 4, 5]: xs[i] = x; x += ws[i] + gap
	else:
		var total := 0.0
		for w in ws: total += w
		var g2 := maxf(4.0, (hi - lo - total) / 6.0)
		var x := lo + g2 * 0.5
		for i in names.size(): xs.append(x); x += ws[i] + g2
	for i in names.size():
		if names[i] == "PLAY":
			var play := PlayTab.new()
			play.position = Vector2(xs[i], 0); play.size = Vector2(play_w, 64)
			play.pressed.connect(func(): show_tab("PLAY"))
			bar.add_child(play)
		else:
			_tab(names[i], Vector2(xs[i], 0), ws[i])

func _tab(t: String, pos: Vector2, w: float) -> void:
	var b := TabBtn.new()
	b.text_ = t
	b.position = pos; b.size = Vector2(w, 64)
	b.pressed.connect(func(): show_tab(t))
	b.name = "tab_" + t
	bar.add_child(b)

func _profile() -> void:
	var p := Net.profile
	prism_l.text = "◆ " + UI.money(int(p.get("prism", 0)))
	lvl_l.text = "LV %d" % int(p.get("level", 1))

func show_tab(t: String) -> void:
	if t != cur: Sfx.play("select", -9.0)
	cur = t
	for c in bar.get_children():
		if c is TabBtn: c.active = c.text_ == t; c.queue_redraw()
	for c in content.get_children(): c.queue_free()
	stage.visible = t in ["HOME", "AGENTS"]
	var page := Control.new()
	page.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	page.mouse_filter = Control.MOUSE_FILTER_IGNORE
	content.add_child(page)
	match t:
		"HOME": _home(page)
		"PLAY": _lobby(page)
		"AGENTS": _agents(page)
		"COLLECTION": page.add_child(CollectionScreen.new())
		"STORE": page.add_child(StoreScreen.new())
		"CAREER": _career(page)
		"SETTINGS": page.add_child(SettingsScreen.new())
	page.modulate.a = 0.0
	page.position.y = 8
	var tw := page.create_tween().set_parallel()
	tw.tween_property(page, "modulate:a", 1.0, 0.2).set_ease(Tween.EASE_OUT)
	tw.tween_property(page, "position:y", 0.0, 0.22).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_CUBIC)

# ------------------------------------------------------------------ início / jogar
func _home(page: Control) -> void:
	var vs := get_viewport_rect().size
	var p := Net.profile
	# cartão do jogador
	var card := PlayerCard.new()
	card.position = Vector2(36, vs.y - 150); card.size = Vector2(520, 120)
	page.add_child(card)
	# modos
	var ts := int(Data.cfg.match.teamSize)
	var modes := [["unrated", "UNRATED", "%dv%d  ·  First to %d  ·  " % [ts, ts, int(Data.cfg.rounds.toWin)] + str(Data.map.meta.name)], ["practice", "PRACTICE", "You and bots  ·  starts now"]]
	var x := 36.0
	for i in modes.size():
		var m: Array = modes[i]
		var mc := ModeCard.new()
		mc.key = m[0]; mc.title = m[1]; mc.sub = m[2]; mc.sel = mode == m[0]
		mc.position = Vector2(x + i * 266, vs.y - 330); mc.size = Vector2(254, 78)
		mc.pressed.connect(func(): mode = m[0]; show_tab(cur))
		page.add_child(mc)
	var play := W.btn("PLAY" if queue_state != "searching" else "CANCEL", Vector2(520, 68), queue_state != "searching", func():
		if queue_state == "searching":
			Net.send_json({"t": "unqueue"}); queue_state = "idle"; show_tab(cur)
		else:
			if Net.state != "online": return
			Net.send_json({"t": "queue", "mode": mode}); queue_state = "searching"; queue_t = 0.0; show_tab(cur))
	play.position = Vector2(36, vs.y - 240)
	page.add_child(play)
	if queue_state == "searching":
		queue_l = UI.label("FINDING MATCH", "cond", 18, UI.TEXT, HORIZONTAL_ALIGNMENT_CENTER)
		queue_l.position = Vector2(36, vs.y - 364); queue_l.size = Vector2(520, 24)
		page.add_child(queue_l)

# ------------------------------------------------------------------ lobby (JOGAR)
## Lobby: modo e mapa em cima, cartões da party ao centro (tu + lugares que o matchmaking preenche), INICIAR em baixo.
func _lobby(page: Control) -> void:
	var vs := get_viewport_rect().size
	var cx := vs.x / 2.0
	# modos (separadores)
	var modes := [["unrated", "UNRATED"], ["practice", "PRACTICE"]]
	var mx := cx - 230.0
	for i in modes.size():
		var m: Array = modes[i]
		var b := ModeTab.new()
		b.title = m[1]; b.sel = mode == m[0]
		b.position = Vector2(mx + i * 240, 86); b.size = Vector2(220, 40)
		b.pressed.connect(func(): mode = m[0]; Sfx.play("select", -8.0); show_tab("PLAY"))
		page.add_child(b)
	var tsz := int(Data.cfg.match.teamSize)
	var sub := UI.caps(("%dv%d  ·  first to %d rounds  ·  " % [tsz, tsz, int(Data.cfg.rounds.toWin)] if mode == "unrated" else "you + bots  ·  starts instantly  ·  ") + str(Data.map.meta.name), 14, UI.TEXT3)
	sub.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	sub.position = Vector2(0, 136); sub.size = Vector2(vs.x, 18)
	page.add_child(sub)
	# cartões da party
	var top_y := 168.0
	var ch := clampf(vs.y - top_y - 116.0, 200.0, 480.0)
	var n_cards := int(Data.cfg.match.teamSize)
	var gap := 16.0
	var cw := clampf(minf((vs.x - 60.0 - gap * (n_cards - 1)) / n_cards, ch * 0.72), 120.0, 230.0)
	var total := cw * n_cards + gap * (n_cards - 1)
	var x0 := cx - total / 2.0
	for i in n_cards:
		var c := PartyCard.new()
		c.leader = i == 0
		c.slot_i = i
		c.agent = fav_agent if i == 0 else ""
		c.position = Vector2(x0 + i * (cw + gap), 170); c.size = Vector2(cw, ch)
		page.add_child(c)
		c.modulate.a = 0.0; c.position.y += 14
		var tw := c.create_tween().set_parallel()
		tw.tween_interval(0.05 * i)
		tw.chain().tween_property(c, "modulate:a", 1.0, 0.22)
		tw.parallel().tween_property(c, "position:y", top_y, 0.26).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_CUBIC)
	# iniciar / cancelar
	var searching := queue_state == "searching"
	var go := W.btn("CANCEL" if searching else "START", Vector2(320, 64), not searching, func():
		if queue_state == "searching":
			Net.send_json({"t": "unqueue"}); queue_state = "idle"; show_tab("PLAY")
		else:
			if Net.state != "online": return
			Net.send_json({"t": "queue", "mode": mode}); queue_state = "searching"; queue_t = 0.0; show_tab("PLAY"))
	go.position = Vector2(cx - 160, top_y + ch + 18)
	page.add_child(go)
	queue_l = UI.label("FINDING MATCH" if searching else "", "cond", 17, UI.TEXT2, HORIZONTAL_ALIGNMENT_CENTER)
	queue_l.position = Vector2(cx - 200, top_y + ch + 86); queue_l.size = Vector2(400, 22)
	page.add_child(queue_l)

# ------------------------------------------------------------------ agentes
func _agents(page: Control) -> void:
	var vs := get_viewport_rect().size
	var ag: Dictionary = Data.agent_by_key[fav_agent]
	var short := vs.y < 640.0
	var name_fs := 72 if short else 96
	var y := 84.0 if short else 104.0
	var role := UI.caps(str(ag.role), 15, Color(ag.color))
	role.position = Vector2(48, y)
	page.add_child(role)
	y += 16.0
	var nm := UI.label(str(ag.name), "display", name_fs, Color(ag.color))
	nm.position = Vector2(44, y)
	page.add_child(nm)
	y += nm.get_minimum_size().y - name_fs * 0.08
	var org := UI.caps(str(ag.origin), 14, UI.TEXT3)
	org.position = Vector2(48, y)
	page.add_child(org)
	y += 24.0
	var col_w := minf(500.0, vs.x * 0.4)
	var bio := UI.label(str(ag.bio), "medium", 16, UI.TEXT2)
	bio.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	bio.position = Vector2(48, y); bio.size = Vector2(col_w, 0)
	page.add_child(bio)
	var bf := UI.font("medium")
	y += bf.get_multiline_string_size(str(ag.bio), HORIZONTAL_ALIGNMENT_LEFT, col_w, 16).y + 14.0
	# 4 habilidades: espaço igual entre elas no que sobra da altura
	var step := clampf((vs.y - 16.0 - y) / 4.0, 50.0, 66.0)
	for slot in ["c", "q", "e", "x"]:
		var ab: Dictionary = ag.abilities[slot]
		var ic := TextureRect.new()
		ic.texture = UI.icon("ab_" + str(ab.key))
		ic.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		ic.modulate = Color(ag.color)
		ic.position = Vector2(48, y + 2); ic.size = Vector2(32, 32)
		page.add_child(ic)
		var an := UI.label(str(ab.name).to_upper(), "cond", 18, UI.TEXT)
		an.position = Vector2(92, y - 3)
		page.add_child(an)
		var ad := UI.label(str(ab.desc), "medium", 14, UI.TEXT3)
		ad.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		ad.position = Vector2(92, y + 19); ad.size = Vector2(col_w - 44, 0)
		ad.max_lines_visible = 2
		page.add_child(ad)
		y += step
	# grelha dos agentes: 2 colunas encostadas à direita, do topo ao fundo
	var n := Data.agents.size()
	var rows := int(ceil(n / 2.0))
	var ts := clampf((vs.y - 84.0 - 36.0) / rows - 6.0, 56.0, 84.0)
	for i in n:
		var a: Dictionary = Data.agents[i]
		var t := AgentSelect.Tile.new()
		t.agent = a; t.sel = a.key == fav_agent
		t.position = Vector2(vs.x - 22 - 2 * (ts + 6) + (i % 2) * (ts + 6), 84 + (i / 2) * (ts + 6)); t.size = Vector2(ts, ts)
		t.pressed.connect(func():
			fav_agent = a.key
			set_stage_agent(fav_agent)
			show_tab("AGENTS"))
		page.add_child(t)

# ------------------------------------------------------------------ carreira
func _career(page: Control) -> void:
	var vs := get_viewport_rect().size
	var p := Net.profile
	var st: Dictionary = p.get("stats", {})
	var t := UI.label("CAREER", "display", 56, UI.TEXT)
	t.position = Vector2(60, 90)
	page.add_child(t)
	var kd := float(st.get("kills", 0)) / maxf(1.0, float(st.get("deaths", 0)))
	var hs := 100.0 * float(st.get("hs", 0)) / maxf(1.0, float(st.get("hits", 0)))
	var wr := 100.0 * float(st.get("wins", 0)) / maxf(1.0, float(st.get("matches", 0)))
	var cards := [["MATCHES", str(int(st.get("matches", 0)))], ["WIN RATE", "%.0f%%" % wr], ["K/D", "%.2f" % kd], ["HEADSHOT %", "%.0f%%" % hs], ["KILLS", str(int(st.get("kills", 0)))]]
	for i in cards.size():
		var c := StatCard.new()
		c.title = cards[i][0]; c.value = cards[i][1]
		var cwid := minf(186.0, (vs.x - 120.0 - 4 * 14.0) / 5.0)
		c.position = Vector2(60 + i * (cwid + 14.0), 180); c.size = Vector2(cwid, 100)
		page.add_child(c)
	var cap := UI.caps("Recent matches", 15, UI.TEXT2)
	cap.position = Vector2(60, 310)
	page.add_child(cap)
	var y := 336.0
	var hist: Array = p.get("history", [])
	hist = hist.duplicate()
	hist.reverse()
	if hist.is_empty():
		var e := UI.label("No matches yet. Your first one is one tap away.", "medium", 17, UI.TEXT3)
		e.position = Vector2(60, y)
		page.add_child(e)
	for h in hist:
		var row := MatchRow.new()
		row.data = h
		row.position = Vector2(60, y); row.size = Vector2(minf(900.0, vs.x - 120.0), 46)
		page.add_child(row)
		y += 52
		if y > vs.y - 60: break

# ------------------------------------------------------------------ mensagens
func _on_msg(m: Dictionary) -> void:
	match m.get("t", ""):
		"welcome", "profile", "name", "purchase", "equip": _profile()
		"queue":
			if m.state == "found": queue_state = "found"
			elif m.state == "idle": queue_state = "idle"

# ==================================================================== componentes
class Logo extends Control:
	# marca própria: T de duas peças (barra teal com pontas em bisel + haste creme) e o ponto de mira por baixo
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_IGNORE
	func _draw() -> void:
		var h := 38.0
		var o := Vector2(-6, -6)
		var P := func(pts: Array) -> PackedVector2Array:
			var r := PackedVector2Array()
			for q in pts: r.append(o + Vector2(q.x, q.y) * h)
			return r
		draw_colored_polygon(P.call([Vector2(0.2, 0.24), Vector2(0.8, 0.24), Vector2(0.75, 0.35), Vector2(0.25, 0.35)]), UI.ALLY)
		draw_colored_polygon(P.call([Vector2(0.445, 0.385), Vector2(0.555, 0.385), Vector2(0.535, 0.7), Vector2(0.5, 0.74), Vector2(0.465, 0.7)]), UI.TEXT)
		draw_circle(o + Vector2(0.5, 0.81) * h, 2.2, UI.ENEMY, true, -1.0, true)
		draw_string(UI.font("display"), Vector2(36, 32), "TURF", HORIZONTAL_ALIGNMENT_LEFT, -1, 30, UI.TEXT)

class TabBtn extends Control:
	signal pressed
	var text_ := ""
	var active := false
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_STOP
	func _gui_input(e: InputEvent) -> void:
		if UI.tap_up(e): pressed.emit()
	func _draw() -> void:
		draw_string(UI.font("cond"), Vector2(0, 40), text_, HORIZONTAL_ALIGNMENT_CENTER, size.x, 18, UI.TEXT if active else UI.TEXT2)
		if active: draw_rect(Rect2(size.x / 2.0 - 18, size.y - 3, 36, 3), UI.ALLY)

class PlayTab extends Control:
	signal pressed
	var t := 0.0
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_STOP
	func _gui_input(e: InputEvent) -> void:
		if UI.tap_up(e): pressed.emit()
	func _process(d: float) -> void:
		t += d
		queue_redraw()
	func _draw() -> void:
		var p := PackedVector2Array([Vector2(0, 0), Vector2(size.x, 0), Vector2(size.x - 22, size.y), Vector2(22, size.y)])
		draw_colored_polygon(p, UI.ENEMY)
		# brilho diagonal que passa de 4 em 4 segundos
		var u := fmod(t, 4.0) / 0.9
		if u < 1.0:
			var x := lerpf(-40.0, size.x + 40.0, u)
			var stripe := PackedVector2Array([Vector2(x, 0), Vector2(x + 18, 0), Vector2(x - 4, size.y), Vector2(x - 22, size.y)])
			for poly in Geometry2D.intersect_polygons(stripe, p): draw_colored_polygon(poly, Color(1, 1, 1, 0.18))
		draw_string(UI.font("display"), Vector2(0, 46), "PLAY", HORIZONTAL_ALIGNMENT_CENTER, size.x, 34, UI.INK)

class PlayerCard extends Control:
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_IGNORE
	func _process(_d: float) -> void: queue_redraw()
	func _draw() -> void:
		var p := Net.profile
		draw_colored_polygon(UI.chamfer_points(Rect2(Vector2.ZERO, size), 14, [true, false, true, false]), Color(0.04, 0.05, 0.07, 0.78))
		draw_rect(Rect2(0, 0, 4, size.y), UI.ALLY)
		draw_string(UI.font("display"), Vector2(22, 52), str(p.get("name", "Agent")), HORIZONTAL_ALIGNMENT_LEFT, size.x - 40, 34, UI.TEXT)
		draw_string(UI.font("cond"), Vector2(22, 76), "#" + str(p.get("tag", "0000")), HORIZONTAL_ALIGNMENT_LEFT, -1, 16, UI.TEXT3)
		var lv := int(p.get("level", 1))
		var need := 2000 + lv * 250
		var xp := float(p.get("xp", 0))
		draw_string(UI.font("cond"), Vector2(22, 112), "LEVEL %d" % lv, HORIZONTAL_ALIGNMENT_LEFT, -1, 15, UI.TEXT2)
		draw_rect(Rect2(22, 122, size.x - 44, 4), Color(1, 1, 1, 0.1))
		draw_rect(Rect2(22, 122, (size.x - 44) * clampf(xp / need, 0.0, 1.0), 4), UI.ALLY)
		draw_string(UI.font("cond"), Vector2(22, 112), "%d / %d XP" % [int(xp), need], HORIZONTAL_ALIGNMENT_RIGHT, size.x - 44, 15, UI.TEXT3)

class ModeCard extends Control:
	signal pressed
	var key := ""
	var title := ""
	var sub := ""
	var sel := false
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_STOP
	func _gui_input(e: InputEvent) -> void:
		if UI.tap_up(e): pressed.emit()
	func _draw() -> void:
		var r := Rect2(Vector2.ZERO, size)
		draw_colored_polygon(UI.chamfer_points(r, 12, [true, false, true, false]), Color(1, 1, 1, 0.06) if not sel else Color(UI.ALLY, 0.14))
		if sel: draw_rect(Rect2(0, size.y - 3, size.x, 3), UI.ALLY)
		draw_string(UI.font("display"), Vector2(18, 38), title, HORIZONTAL_ALIGNMENT_LEFT, -1, 26, UI.TEXT if sel else UI.TEXT2)
		draw_string(UI.font("cond"), Vector2(18, 62), sub.to_upper(), HORIZONTAL_ALIGNMENT_LEFT, size.x - 30, 15, UI.TEXT3)

class StatCard extends Control:
	var title := ""
	var value := ""
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_IGNORE
	func _draw() -> void:
		draw_colored_polygon(UI.chamfer_points(Rect2(Vector2.ZERO, size), 12, [true, false, true, false]), Color(1, 1, 1, 0.05))
		draw_string(UI.font("cond"), Vector2(16, 28), title, HORIZONTAL_ALIGNMENT_LEFT, -1, 15, UI.TEXT3)
		draw_string(UI.font("display"), Vector2(16, 78), value, HORIZONTAL_ALIGNMENT_LEFT, -1, 40, UI.TEXT)

class MatchRow extends Control:
	var data := {}
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_IGNORE
	func _draw() -> void:
		var won: bool = data.get("won", false)
		var c := UI.ALLY if won else UI.ENEMY
		draw_rect(Rect2(Vector2.ZERO, size), Color(c, 0.08))
		draw_rect(Rect2(0, 0, 3, size.y), c)
		draw_string(UI.font("display"), Vector2(16, 32), "VICTORY" if won else "DEFEAT", HORIZONTAL_ALIGNMENT_LEFT, -1, 22, c)
		var ag: Dictionary = Data.agent_by_key.get(str(data.get("agent", "")), {})
		draw_string(UI.font("cond"), Vector2(150, 30), str(ag.get("name", "")), HORIZONTAL_ALIGNMENT_LEFT, -1, 17, Color(ag.get("color", "#999999")))
		draw_string(UI.font("cond"), Vector2(260, 30), "%d / %d / %d" % [int(data.get("k", 0)), int(data.get("d", 0)), int(data.get("a", 0))], HORIZONTAL_ALIGNMENT_LEFT, -1, 18, UI.TEXT)
		draw_string(UI.font("cond"), Vector2(400, 30), "ACS %d" % int(data.get("acs", 0)), HORIZONTAL_ALIGNMENT_LEFT, -1, 17, UI.TEXT2)
		var dt := Time.get_datetime_dict_from_unix_time(int(float(data.get("at", 0)) / 1000.0))
		draw_string(UI.font("cond"), Vector2(0, 30), "%02d/%02d %02d:%02d" % [dt.day, dt.month, dt.hour, dt.minute], HORIZONTAL_ALIGNMENT_RIGHT, size.x - 16, 15, UI.TEXT3)

class ModeTab extends Control:
	signal pressed
	var title := ""
	var sel := false
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_STOP
	func _gui_input(e: InputEvent) -> void:
		if UI.tap_up(e): pressed.emit()
	func _draw() -> void:
		draw_colored_polygon(UI.chamfer_points(Rect2(Vector2.ZERO, size), 10, [true, false, true, false]), Color(UI.ALLY, 0.16) if sel else Color(1, 1, 1, 0.05))
		if sel: draw_rect(Rect2(0, size.y - 2, size.x, 2), UI.ALLY)
		draw_string(UI.font("cond"), Vector2(0, 27), title, HORIZONTAL_ALIGNMENT_CENTER, size.x, 18, UI.TEXT if sel else UI.TEXT2)

## cartão vertical de jogador: arte com a cor do agente favorito, a marca, nome, nível; lugares livres a pulsar
class PartyCard extends Control:
	var leader := false
	var slot_i := 0
	var agent := ""
	var t := 0.0
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_IGNORE
	func _process(d: float) -> void:
		t += d
		queue_redraw()
	func _draw() -> void:
		var r := Rect2(Vector2.ZERO, size)
		var pts := UI.chamfer_points(r, 16, [true, false, true, false])
		if not leader:
			var a := 0.08 + 0.04 * sin(t * 2.0 + slot_i)
			draw_colored_polygon(pts, Color(1, 1, 1, a * 0.6))
			var outline := pts.duplicate(); outline.append(pts[0])
			draw_polyline(outline, Color(1, 1, 1, 0.16), 1.0, true)
			var c := size / 2.0
			draw_line(c + Vector2(-14, 0), c + Vector2(14, 0), Color(1, 1, 1, 0.35), 2.0, true)
			draw_line(c + Vector2(0, -14), c + Vector2(0, 14), Color(1, 1, 1, 0.35), 2.0, true)
			draw_string(UI.font("cond"), Vector2(0, c.y + 44), "OPEN SLOT", HORIZONTAL_ALIGNMENT_CENTER, size.x, 15, UI.TEXT3)
			draw_string(UI.font("cond"), Vector2(0, c.y + 64), "MATCHMAKING FILLS IT", HORIZONTAL_ALIGNMENT_CENTER, size.x, 15, Color(UI.TEXT3, 0.8))
			return
		var ag: Dictionary = Data.agent_by_key.get(agent, {})
		var col := Color(str(ag.get("color", "#2fe6c8")))
		var split := size.y - 104.0          # parte de baixo fixa (nome e nível), a arte ocupa o resto
		# arte: fundo escuro, gradiente da cor do agente na parte de cima, faixas diagonais e a marca em marca de água
		draw_colored_polygon(pts, Color(0.04, 0.05, 0.07, 0.95))
		var top := PackedVector2Array([Vector2(0, 0), Vector2(size.x, 0), Vector2(size.x, split), Vector2(0, split)])
		for poly in Geometry2D.intersect_polygons(pts, top):
			var cols := PackedColorArray()
			for v in poly: cols.append(Color(col, 0.78 * (1.0 - v.y / (split)) + 0.06))
			draw_polygon(poly, cols)
		for k in 3:
			var o := fmod(t * 14.0 + k * size.y * 0.33, size.y * 1.2) - size.y * 0.2
			var band := PackedVector2Array([Vector2(0, o), Vector2(size.x, o - size.x * 0.5), Vector2(size.x, o - size.x * 0.5 + 10), Vector2(0, o + 10)])
			for poly in Geometry2D.intersect_polygons(band, pts): draw_colored_polygon(poly, Color(1, 1, 1, 0.05))
		var h := minf(size.x * 0.62, split * 0.8)
		var mc := Vector2(size.x / 2.0, split * 0.5)
		var M := func(q: Vector2) -> Vector2: return mc + (q - Vector2(0.5, 0.5)) * h
		draw_colored_polygon(PackedVector2Array([M.call(Vector2(0.2, 0.24)), M.call(Vector2(0.8, 0.24)), M.call(Vector2(0.75, 0.35)), M.call(Vector2(0.25, 0.35))]), Color(1, 1, 1, 0.22))
		draw_colored_polygon(PackedVector2Array([M.call(Vector2(0.445, 0.385)), M.call(Vector2(0.555, 0.385)), M.call(Vector2(0.535, 0.7)), M.call(Vector2(0.5, 0.74)), M.call(Vector2(0.465, 0.7))]), Color(1, 1, 1, 0.22))
		draw_rect(Rect2(0, size.y - 3, size.x, 3), col)
		var p := Net.profile
		var f := UI.font("display")
		draw_string(UI.font("cond"), Vector2(16, split + 26), "PARTY LEADER", HORIZONTAL_ALIGNMENT_LEFT, -1, 13, col)
		draw_string(f, Vector2(16, split + 60), str(p.get("name", "Agent")), HORIZONTAL_ALIGNMENT_LEFT, size.x - 30, UI.fit_size(f, str(p.get("name", "Agent")), size.x - 30, 30, 18), UI.TEXT)
		draw_string(UI.font("cond"), Vector2(16, split + 82), "#" + str(p.get("tag", "")) + "   ·   LV " + str(int(p.get("level", 1))), HORIZONTAL_ALIGNMENT_LEFT, -1, 15, UI.TEXT3)
		draw_string(UI.font("cond"), Vector2(16, 30), str(ag.get("name", "")).to_upper(), HORIZONTAL_ALIGNMENT_LEFT, -1, 16, Color(1, 1, 1, 0.85))
