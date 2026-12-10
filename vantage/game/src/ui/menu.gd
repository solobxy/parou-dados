class_name Menu
extends Control
## Menus fora da partida: barra de topo, ecrã PLAY (o centro de tudo: agente em 3D no meio da party, modos, desafios
## do dia, novidades e FIND MATCH), agentes, coleção (skins), loja, carreira e definições.
## Enquanto procura partida, o separador PLAY da barra mostra o tempo e um X para cancelar em todos os ecrãs.
## Transições curtas (150-250 ms, ease-out).

signal play_requested(mode: String)

var cur := "PLAY"
var bar: Control
var under: Control          # por baixo do palco 3D: fundo da procura e arte do cartão do líder (o agente fica à frente)
var content: Control
var stage: SubViewportContainer
var stage_vp: SubViewport
var stage_av: Avatar
var stage_cam: Camera3D
var stage_name: Label3D
var stage_rim: SpotLight3D
var stage_pool: MeshInstance3D
var cam_base := Vector3(0, 1.0, 5.2)
var cam_rot := -3.0
var prism_l: Label
var rad_l: CollectionScreen.RadTag   # Radianite (variantes de cor das skins)
var lvl_l: Label
var play_tab: PlayTab
var mode := "unrated"
var queue_state := "idle"   # idle | searching | found
var queue_t := 0.0
var search_a := 0.0         # 0..1: entrada suave do fundo vermelho da procura
var store_data := {}
var store_t := 0.0          # quando chegou a montra (para o tempo do pacote)
var store_sel := -1         # pacote a abrir na loja (cartão do pacote em destaque)
var status_l: Label
var _t := 0.0
var fav_agent := "kairo"
var agents_sub := "ID"       # AGENTES: AGENT (história e habilidades) ou MASTERY (trilho de prémios)
var identity: IdentityPanel
var party := {}            # grupo por código (servidor: t=party); vazio = sozinho
var party_panel: PartyPanel
var _store_req := -10.0
## jogo personalizado: modo, mapa ("" = rotação), bots e equipas (juntas ou divididas no grupo)
var custom := {"game": "unrated", "map": "", "bots": true, "split": false}
var _daily_p: Control
var _custom_p: Control
var mode_hl: ModeHighlight     # realce dos modos que desliza para o escolhido
var find_btn: Control
var tab_line: TabLine          # traço dos separadores que desliza para o ativo
var _shown_prism := -1.0       # Prism e nível mostrados (sobem a contar quando mudam)
var _shown_lvl := -1

const MODE_KEYS := ["unrated", "comp", "swift", "rush", "deathmatch", "tdm", "escalation", "replication", "practice", "range", "custom"]

## [título, linha curta (cartão do modo), linha completa (botão e cartão do dia)]
static func mode_info(k: String) -> Array:
	var ts := int(Data.cfg.match.teamSize)
	var tw := int(Data.cfg.rounds.toWin)
	var vs := "%dv%d" % [ts, ts]
	match k:
		"comp": return ["COMPETITIVE", "Ranked  ·  RR", "Ranked  ·  win to gain RR  ·  first to %d" % tw]
		"swift": return ["SWIFTPLAY", "First to 5", "%s  ·  first to 5 rounds  ·  short match" % vs]
		"rush": return ["SPIKE RUSH", "Same gun  ·  to 4", "%s  ·  same random gun for all  ·  first to 4" % vs]
		"tdm": return ["TEAM DEATHMATCH", "Respawns  ·  100 kills", "%s team deathmatch  ·  4 stages  ·  first to 100 kills" % vs]
		"deathmatch": return ["DEATHMATCH", "Free for all  ·  40 kills", "Free for all  ·  up to %d players  ·  free guns  ·  no abilities  ·  first to 40 kills" % (ts * 2)]
		"practice": return ["PRACTICE", "You + bots", "You and bots  ·  starts right away"]
		"custom": return ["CUSTOM", "Your rules", "Custom game  ·  your map, mode, teams and bots  ·  no XP"]
		"replication": return ["REPLICATION", "Same agent  ·  to 5", "%s  ·  your whole team plays the agent it votes for  ·  first to 5" % vs]
		"escalation": return ["ESCALATION", "12 gun levels", "%s  ·  the team levels up its gun every 3 kills  ·  a knife kill wins" % vs]
		"range": return ["THE RANGE", "Targets  ·  free", "Solo  ·  moving targets  ·  free guns and abilities  ·  no XP"]
	return ["UNRATED", "First to %d" % tw, "%s  ·  first to %d rounds  ·  %s" % [vs, tw, Data.map_pool()]]

## modo em destaque hoje (muda à meia-noite UTC, como as ofertas da loja)
static func mode_of_day() -> String:
	var day := int(Time.get_unix_time_from_system() / 86400.0)
	return ["swift", "rush", "tdm", "deathmatch", "comp"][day % 5]

static var _news := {}
static func news() -> Dictionary:
	if _news.is_empty():
		var j = JSON.parse_string(FileAccess.get_file_as_string("res://data/news.json"))
		_news = j if j is Dictionary else {"items": []}
	return _news

func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	var bg := ColorRect.new()
	bg.color = UI.INK
	bg.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(bg)
	under = Control.new()
	under.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	under.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(under)
	_build_stage()
	content = Control.new()
	content.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	content.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(content)
	_build_bar()
	status_l = UI.caps("", 13, UI.TEXT3)
	var vs0 := get_viewport_rect().size
	status_l.position = Vector2(vs0.x - 330, vs0.y - 22); status_l.size = Vector2(316, 18)
	status_l.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	add_child(status_l)
	Net.message.connect(_on_msg)
	Net.status_changed.connect(func(_s): _status())
	profile_t = Time.get_ticks_msec() / 1000.0   # o perfil pode ter chegado antes (fim de partida)
	prof_at = profile_t
	_status()
	show_tab("PLAY")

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
		stage_cam.position = cam_base + Vector3(sin(_t * 0.18) * 0.05, sin(_t * 0.23) * 0.015, 0)
		stage_cam.rotation_degrees = Vector3(cam_rot, 0, 0)
	if queue_state == "searching": queue_t += d
	# montra para o cartão do pacote em destaque (pede de novo se ainda não chegou)
	if cur == "PLAY" and store_data.is_empty() and Net.state == "online" and _t - _store_req > 3.0:
		_store_req = _t
		Net.send_json({"t": "store"})
	search_a = move_toward(search_a, 1.0 if queue_state != "idle" else 0.0, d * 3.0)
	if int(_t * 2.0) != int((_t - d) * 2.0): _status()

## procurar partida no modo escolhido / cancelar (da barra de topo, em qualquer ecrã, ou do botão do PLAY)
func start_queue() -> void:
	if queue_state != "idle": return
	if Net.state != "online":
		Sfx.play("deny", -6.0)
		return
	# em grupo só o líder procura (o servidor também o garante)
	if not party.is_empty() and party.get("members", []).size() > 1 and int(party.get("me", 0)) != int(party.get("leader", 0)):
		Sfx.play("deny", -6.0)
		Menu.toast(self, "Only the party leader can start the queue")
		return
	if mode == "custom": Net.send_json({"t": "queue", "mode": "custom", "game": custom.game, "map": custom.map, "bots": custom.bots, "split": custom.split})
	else: Net.send_json({"t": "queue", "mode": mode})
	queue_state = "searching"; queue_t = 0.0
	Sfx.play("queue", -6.0)
	if find_btn and is_instance_valid(find_btn): Motion.pop(find_btn, 1.05)

## convite de um amigo: placa em cima ao meio com ENTRAR / ✕ (some sozinha ao fim de 20 s)
var _invite: Control
func _show_invite(from: String, code: String) -> void:
	if _invite and is_instance_valid(_invite): _invite.queue_free()
	Sfx.play("confirm", -6.0)
	var vs := get_viewport_rect().size
	var pc := Panel.new()
	pc.add_theme_stylebox_override("panel", UI.box(Color(0.05, 0.06, 0.085, 0.97), UI.ALLY, 1))
	pc.size = Vector2(560, 74); pc.position = Vector2((vs.x - 560) / 2.0, 78)
	pc.z_index = 20
	add_child(pc)
	_invite = pc
	var l := UI.label("%s invited you to their party" % from, "cond", 20, UI.TEXT)
	l.position = Vector2(18, 10); l.size = Vector2(330, 26); l.clip_text = true; pc.add_child(l)
	var c := UI.caps("PARTY INVITE", 13, UI.ALLY)
	c.position = Vector2(18, 42); pc.add_child(c)
	var j := W.btn("JOIN", Vector2(110, 48), true, func():
		Net.send_json({"t": "party", "op": "join", "code": code})
		pc.queue_free())
	j.position = Vector2(370, 13); pc.add_child(j)
	var x := W.btn("✕", Vector2(52, 48), false, func(): pc.queue_free())
	x.position = Vector2(490, 13); pc.add_child(x)
	var tw := pc.create_tween()
	tw.tween_interval(20.0)
	tw.tween_callback(func(): if is_instance_valid(pc): pc.queue_free())

## grupo por código (tocar num lugar livre do PLAY)
func open_party() -> void:
	if party_panel and is_instance_valid(party_panel): return
	if Net.state != "online":
		Sfx.play("deny", -6.0)
		return
	Sfx.play("click", -8.0)
	party_panel = PartyPanel.new()
	party_panel.menu = self
	add_child(party_panel)

## lugares do PLAY à volta do líder, pela ordem em que os colegas aparecem (o mais perto do meio primeiro)
static func slot_rank(slot_i: int, n: int) -> int:
	var mid := n / 2
	var order := []
	for d in range(1, n):
		for s in [mid - d, mid + d]:
			if s >= 0 and s < n: order.append(s)
	return order.find(slot_i)

## os outros do grupo (sem mim), pela ordem do servidor
func party_others() -> Array:
	var out := []
	var mem: Array = party.get("members", [])
	for i in mem.size():
		if i != int(party.get("me", -1)):
			var e: Dictionary = (mem[i] as Dictionary).duplicate()
			e["leader"] = i == int(party.get("leader", 0))
			out.append(e)
	return out

func cancel_queue() -> void:
	if queue_state != "searching": return
	Net.send_json({"t": "unqueue"})
	queue_state = "idle"
	Sfx.play("back", -6.0)

func set_mode(k: String) -> void:
	if queue_state != "idle":
		if k != mode: Sfx.play("deny", -8.0)
		return
	if k == mode: return
	mode = k
	Sfx.play("mode", -7.0)
	if mode_hl and is_instance_valid(mode_hl): mode_hl.go(mode)
	_custom_vis()

func _custom_vis() -> void:
	if is_instance_valid(_daily_p): _daily_p.visible = mode != "custom"
	if is_instance_valid(_custom_p): _custom_p.visible = mode == "custom"

## painel do jogo personalizado (no lugar dos desafios): cada linha muda ao tocar
func _custom_panel(at: Vector2, w: float) -> Control:
	var box := VBoxContainer.new()
	box.position = at; box.size = Vector2(w, 0)
	box.add_theme_constant_override("separation", 8)
	box.add_child(UI.caps("Custom game", 13, UI.TEXT3))
	var games := ["unrated", "swift", "rush", "deathmatch", "tdm", "escalation", "replication"]
	var maps: Array = [""] + Array(Data.map_pool().split(" / "))
	var rows := [
		["MODE", func(): return str(mode_info(custom.game)[0]), func(): custom.game = games[(games.find(custom.game) + 1) % games.size()]],
		["MAP", func(): return "ROTATION" if custom.map == "" else str(custom.map), func(): custom.map = maps[(maps.find(custom.map) + 1) % maps.size()]],
		["TEAMS", func(): return "SPLIT PARTY" if custom.split else "PARTY TOGETHER", func(): custom.split = not custom.split],
		["BOTS", func(): return "FILL WITH BOTS" if custom.bots else "NO BOTS (SPLIT ONLY)", func(): custom.bots = not custom.bots],
	]
	for r in rows:
		var b := W.btn("", Vector2(w, 50), false)
		b.alignment = HORIZONTAL_ALIGNMENT_LEFT
		var get_t: Callable = r[1]; var nxt: Callable = r[2]; var lab: String = r[0]
		b.text = "  %s   ·   %s" % [lab, get_t.call()]
		b.pressed.connect(func():
			if queue_state != "idle": return
			nxt.call(); b.text = "  %s   ·   %s" % [lab, get_t.call()]; Sfx.play("select", -10.0))
		box.add_child(b)
	box.add_child(UI.label("Starts right away. No XP, RR or challenges.", "body", 13, UI.TEXT3))
	return box

## abre a loja já no pacote do cartão (índice igual ao da lista de pacotes da loja)
func open_store_bundle(col: String) -> void:
	var idx := 0
	var i := 0
	for b in store_data.get("bundles", []):
		if not (b is Dictionary) or not Data.collections.has(str(b.get("col", ""))): continue
		if str(b.col) == col: idx = i
		i += 1
	store_sel = idx
	show_tab("STORE")

# ------------------------------------------------------------------ palco 3D de fundo
func _build_stage() -> void:
	stage = SubViewportContainer.new()
	stage.stretch = true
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
	stage_pool = MeshInstance3D.new()
	var q := QuadMesh.new(); q.size = Vector2(3.6, 3.6); q.orientation = PlaneMesh.FACE_Y
	stage_pool.mesh = q
	var gt := GradientTexture2D.new()
	gt.fill = GradientTexture2D.FILL_RADIAL; gt.fill_from = Vector2(0.5, 0.5); gt.fill_to = Vector2(1.0, 0.5)
	var g := Gradient.new(); g.set_color(0, Color(0.55, 0.95, 0.9, 0.32)); g.set_color(1, Color(0.2, 0.5, 0.6, 0.0))
	gt.gradient = g; gt.width = 256; gt.height = 256
	var pm := StandardMaterial3D.new(); pm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	pm.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA; pm.albedo_texture = gt
	stage_pool.material_override = pm
	stage_pool.position = Vector3(0, 0.005, 0)
	stage_vp.add_child(stage_pool)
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
	stage_av.play("fold_arms")   # pose confiante de lobby (braços cruzados)
	stage_name.text = str(ag.name).to_upper()
	if stage_rim: stage_rim.light_color = Color(str(ag.get("color", "#7fd8ff"))).lerp(Color.WHITE, 0.25)
	# entrada: aparece a subir ligeiramente
	stage_av.position.y = -0.08
	var tw := stage_av.create_tween()
	tw.tween_property(stage_av, "position:y", 0.0, 0.35).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_CUBIC)

## AGENTES: palco na parte direita (o agente sempre centrado nela, seja qual for a proporção do ecrã)
func _stage_agents() -> void:
	var vs := get_viewport_rect().size
	stage.position = Vector2(vs.x * 0.38, 0); stage.size = Vector2(vs.x * 0.62, vs.y)
	stage_cam.fov = 30
	cam_base = Vector3(0, 1.0, 5.2); cam_rot = -3.0
	stage_name.visible = true
	stage_pool.visible = true

## PLAY: o agente de pé no cartão do líder, com a cabeça perto do topo do cartão e os pés escondidos atrás da placa
## do nome. A câmara é calculada para isso: píxeis por metro = altura pedida / altura do agente.
func _stage_hub(card: Rect2, head_px: float, feet_px: float) -> void:
	var r := Rect2(card.position.x - card.size.x * 0.5, 64.0, card.size.x * 2.0, feet_px + 30.0 - 64.0)
	stage.position = r.position; stage.size = r.size
	stage_cam.fov = 24
	var tall := 1.72                       # do chão ao alto do cabelo, à escala do jogo (medido nas capturas)
	var ppm := (feet_px - head_px) / tall
	var vh := r.size.y / ppm
	var dist := vh / (2.0 * tan(deg_to_rad(stage_cam.fov) / 2.0))
	var cy := (feet_px - r.position.y) / ppm - vh / 2.0
	cam_base = Vector3(0.0, cy, dist); cam_rot = 0.0
	stage_name.visible = false
	stage_pool.visible = false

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
	prism_l = UI.label("\uE000 0", "cond", 20, UI.TEXT, HORIZONTAL_ALIGNMENT_RIGHT)
	prism_l.position = Vector2(vs.x - 250, 18); prism_l.size = Vector2(118, 26)
	bar.add_child(prism_l)
	rad_l = CollectionScreen.RadTag.new()
	rad_l.compact = true
	rad_l.position = Vector2(vs.x - 326, 19); rad_l.size = Vector2(70, 26)
	bar.add_child(rad_l)
	# separadores: PLAY ao centro, dois de cada lado, se couber; senão, distribuídos pelo espaço do meio
	var f := UI.font("cond")
	var lo := 160.0
	var hi := vs.x - 338.0
	var play_w := clampf(vs.x * 0.13, 168.0, 210.0)
	var names := ["CAREER", "PASS", "AGENTS", "PLAY", "COLLECTION", "STORE"]
	var pi := names.find("PLAY")
	var ws := []
	for n in names: ws.append(play_w if n == "PLAY" else f.get_string_size(n, HORIZONTAL_ALIGNMENT_LEFT, -1, 18).x + 26.0)
	var gap := 22.0
	var cx := vs.x / 2.0
	var left_need := 0.0
	var right_need := 0.0
	for i in names.size():
		if i < pi: left_need += ws[i] + gap
		elif i > pi: right_need += ws[i] + gap
	var xs := []
	xs.resize(names.size())
	if cx - play_w / 2.0 - left_need >= lo and cx + play_w / 2.0 + right_need <= hi:
		# PLAY ao centro, os outros encostados dos dois lados
		var x := cx - play_w / 2.0
		xs[pi] = x
		for i in range(pi - 1, -1, -1): x -= gap + ws[i]; xs[i] = x
		x = cx + play_w / 2.0 + gap
		for i in range(pi + 1, names.size()): xs[i] = x; x += ws[i] + gap
	else:
		var total := 0.0
		for w in ws: total += w
		# ecrãs estreitos (4:3): letra dos separadores mais pequena para caberem todos
		if total + 4.0 * names.size() > hi - lo:
			var k := clampf((hi - lo - 4.0 * names.size() - play_w) / maxf(1.0, total - play_w), 0.6, 1.0)
			for i in names.size(): if i != pi: ws[i] *= k
			_tab_fs = int(18 * k)
			total = 0.0
			for w in ws: total += w
		var g2 := maxf(4.0, (hi - lo - total) / names.size())
		var x := lo + g2 * 0.5
		for i in names.size(): xs[i] = x; x += ws[i] + g2
	for i in names.size():
		if names[i] == "PLAY":
			play_tab = PlayTab.new()
			play_tab.menu = self
			play_tab.position = Vector2(xs[i], 0); play_tab.size = Vector2(play_w, 64)
			play_tab.pressed.connect(func(): show_tab("PLAY"))
			play_tab.cancel.connect(cancel_queue)
			bar.add_child(play_tab)
		else:
			_tab(names[i], Vector2(xs[i], 0), ws[i])
	tab_line = TabLine.new()
	tab_line.menu = self
	bar.add_child(tab_line)

var _tab_fs := 18

func _tab(t: String, pos: Vector2, w: float) -> void:
	var b := TabBtn.new()
	b.text_ = t
	b.fs = _tab_fs
	b.position = pos; b.size = Vector2(w, 64)
	b.pressed.connect(func(): show_tab(t))
	b.own_line = false
	b.name = "tab_" + t
	bar.add_child(b)

func _profile() -> void:
	var p := Net.profile
	var pr := float(p.get("prism", 0))
	if _shown_prism < 0.0 or pr < _shown_prism: _shown_prism = pr; prism_l.text = "\uE000 " + UI.money(int(pr))
	elif pr > _shown_prism:
		Motion.count(prism_l, _shown_prism, pr, func(v: float): prism_l.text = "\uE000 " + UI.money(int(v)), 0.8)
		Motion.pop(prism_l, 1.08)
		_shown_prism = pr
	rad_l.text_ = str(int(p.get("rad", 0)))
	rad_l.queue_redraw()
	var lv := int(p.get("level", 1))
	if _shown_lvl >= 0 and lv > _shown_lvl:
		Motion.pop(lvl_l, 1.18)
		Sfx.play("tierup", -8.0)
	_shown_lvl = lv
	lvl_l.text = "LV %d" % lv
	# ponto amarelo no separador COLEÇÃO enquanto houver skins novas por ver
	var ct: TabBtn = bar.get_node_or_null("tab_COLLECTION")
	if ct:
		ct.dot = not CollectionScreen.fresh().is_empty()
		ct.queue_redraw()

const TAB_ORDER := ["CAREER", "PASS", "AGENTS", "PLAY", "COLLECTION", "STORE", "SETTINGS"]

func show_tab(t: String) -> void:
	if t == "HOME": t = "PLAY"   # o antigo INÍCIO juntou-se ao PLAY
	var changed := t != cur
	# direção da troca (como no Valorant: o ecrã novo entra do lado do separador tocado)
	var dir := signf(float(TAB_ORDER.find(t) - TAB_ORDER.find(cur))) if changed else 0.0
	if changed: Sfx.play("tab", -6.0)
	cur = t
	for c in bar.get_children():
		if c is TabBtn: c.active = c.text_ == t; c.queue_redraw()
	if play_tab: play_tab.active = t == "PLAY"
	if tab_line: tab_line.go(t)
	# a página que sai desvanece por baixo da nova (120 ms, sem toques) em vez de desaparecer de repente
	for c in content.get_children():
		if not changed or Motion.reduced(): c.queue_free(); continue
		# (sem desligar o processamento: o tween da saída está preso ao nó e pararia com ele)
		Motion.mute_input(c)
		Motion.leave(c, Vector2(-18.0 * dir, 0), 0.12)
	for c in under.get_children(): c.queue_free()
	var stage_on := t in ["PLAY", "AGENTS"]
	if stage_on and not stage.visible and changed:
		stage.modulate.a = 0.0
		Motion.tw(stage, "fade").tween_property(stage, "modulate:a", 1.0, 0.25).set_ease(Tween.EASE_OUT)
	stage.visible = stage_on
	var page := Control.new()
	page.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	page.mouse_filter = Control.MOUSE_FILTER_IGNORE
	content.add_child(page)
	match t:
		"PLAY": _hub(page)
		"AGENTS": _stage_agents(); _agents(page)
		"COLLECTION": page.add_child(CollectionScreen.new())
		"STORE":
			var ss := StoreScreen.new()
			if store_sel >= 0: ss.sel_b = store_sel
			store_sel = -1
			page.add_child(ss)
		"CAREER": page.add_child(CareerScreen.new())
		"PASS": page.add_child(PassScreen.new())
		"SETTINGS": page.add_child(SettingsScreen.new())
	Motion.enter(page, 0.03 if changed else 0.0, Vector2(28.0 * dir, 8.0 if dir == 0.0 else 0.0), 0.24)

# ------------------------------------------------------------------ PLAY (início e lobby num só ecrã)
## Esquerda: modos e desafios do dia. Centro: party (tu ao meio, com o agente em 3D) e FIND MATCH.
## Direita: novidades (pacote em destaque, o que há de novo, modo do dia).
func _hub(page: Control) -> void:
	var vs := get_viewport_rect().size
	var top := 84.0
	var bottom := vs.y - 26.0
	var side_w := clampf(vs.x * 0.215, 250.0, 360.0)
	var lx := 24.0
	var rx := vs.x - 24.0 - side_w
	# fundo da procura (faixas vermelhas) por baixo de tudo
	var back := HubBack.new()
	back.menu = self
	back.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	under.add_child(back)
	# ---- esquerda: modos (2 colunas) e desafios
	var hdr := UI.caps("Mode", 13, UI.TEXT3)
	hdr.position = Vector2(lx + 2, top - 4)
	page.add_child(hdr)
	var chip_h := 52.0 if vs.y < 640.0 else 58.0
	var cw := (side_w - 8.0) / 2.0
	var y := top + 20.0
	mode_hl = ModeHighlight.new()
	mode_hl.menu = self
	page.add_child(mode_hl)
	for i in MODE_KEYS.size():
		var k: String = MODE_KEYS[i]
		var mc := ModeChip.new()
		mc.menu = self; mc.key = k
		mc.position = Vector2(lx + (i % 2) * (cw + 8.0), y + (i / 2) * (chip_h + 8.0)); mc.size = Vector2(cw, chip_h)
		mc.pressed.connect(func(): set_mode(k))
		page.add_child(mc)
		mode_hl.rects[k] = Rect2(mc.position, mc.size)
		Motion.enter(mc, 0.02 * i, Vector2(-12, 0), 0.2)
	mode_hl.go(mode, true)
	y += ceilf(MODE_KEYS.size() / 2.0) * (chip_h + 8.0) + 12.0
	var dp := DailyPanel.new()
	dp.menu = self
	dp.position = Vector2(lx, y); dp.size = Vector2(side_w, bottom - y)
	page.add_child(dp)
	_daily_p = dp
	_custom_p = _custom_panel(Vector2(lx, y), side_w)
	page.add_child(_custom_p)
	_custom_vis()
	# ---- direita: novidades
	var kinds := ["bundle", "news", "mode"]
	var tg := 12.0
	var th := (bottom - top - tg * 2.0) / 3.0
	for i in kinds.size():
		var nt := NewsTile.new()
		nt.menu = self; nt.kind = kinds[i]
		nt.position = Vector2(rx, top - 4.0 + i * (th + tg)); nt.size = Vector2(side_w, th)
		nt.pressed.connect(_news_tap.bind(kinds[i]))
		page.add_child(nt)
		nt.modulate.a = 0.0
		var tn := nt.create_tween()
		tn.tween_interval(0.08 + 0.06 * i)
		tn.tween_property(nt, "modulate:a", 1.0, 0.25)
	if Net.state == "online" and (store_data.is_empty() or Time.get_ticks_msec() / 1000.0 - store_t > 300.0): Net.send_json({"t": "store"})
	# ---- centro: party (o líder ao meio, mais largo) e o botão
	var c0 := lx + side_w + 22.0
	var c1 := rx - 22.0
	var cwid := c1 - c0
	var cx := (c0 + c1) / 2.0
	var btn_h := 62.0 if vs.y < 640.0 else 68.0
	var card_top := top + 8.0
	var card_bot := bottom - btn_h - 16.0
	var n := int(Data.cfg.match.teamSize)
	var gap := 12.0
	var lead_k := 1.4
	var w := (cwid - gap * (n - 1)) / (n - 1 + lead_k)
	w = minf(w, (card_bot - card_top) * 0.36)
	var lw := w * lead_k
	var total := w * (n - 1) + lw + gap * (n - 1)
	var x := cx - total / 2.0
	var mid := n / 2
	var plate_h := 118.0 if vs.y >= 640.0 else 100.0
	for i in n:
		var cwi := lw if i == mid else w
		var r := Rect2(x, card_top, cwi, card_bot - card_top)
		if i == mid:
			var art := LeadArt.new()
			art.agent = fav_agent; art.menu = self
			art.position = r.position; art.size = r.size
			under.add_child(art)
			var plate := LeadPlate.new()
			plate.agent = fav_agent; plate.menu = self
			plate.position = Vector2(r.position.x, r.end.y - plate_h); plate.size = Vector2(r.size.x, plate_h)
			plate.pressed.connect(open_identity)
			page.add_child(plate)
			_stage_hub(r, r.position.y + 30.0, r.end.y - plate_h + 24.0)
		else:
			var os := OpenSlot.new()
			os.menu = self; os.slot_i = i
			os.position = r.position + Vector2(0, 26); os.size = r.size - Vector2(0, 52)
			page.add_child(os)
			os.modulate.a = 0.0
			var tw := os.create_tween()
			tw.tween_interval(0.05 * absi(i - mid))
			tw.tween_property(os, "modulate:a", 1.0, 0.22)
		x += cwi + gap
	var bw := minf(460.0, cwid)
	var fb := FindBtn.new()
	find_btn = fb
	fb.menu = self
	fb.position = Vector2(cx - bw / 2.0, bottom - btn_h); fb.size = Vector2(bw, btn_h)
	page.add_child(fb)
	status_l.position = Vector2(vs.x - 330, vs.y - 22)

func _news_tap(kind: String) -> void:
	match kind:
		"bundle":
			var b := hub_bundle()
			if not b.is_empty(): open_store_bundle(str(b.col))
			else: show_tab("STORE")
		"mode":
			if queue_state == "idle": set_mode(mode_of_day())
			else: Sfx.play("deny", -6.0)
		"news": pass

## o pacote em destaque na montra (o 1.º da loja), {} se ainda não chegou ou não há
func hub_bundle() -> Dictionary:
	for b in store_data.get("bundles", []):
		if b is Dictionary and Data.collections.has(str(b.get("col", ""))): return b
	var f = store_data.get("featured")
	if f is Dictionary and Data.collections.has(str(f.get("col", ""))): return f
	return {}

# ------------------------------------------------------------------ agentes
func _agents(page: Control) -> void:
	var vs := get_viewport_rect().size
	var ag: Dictionary = Data.agent_by_key[fav_agent]
	var short := vs.y < 640.0
	var name_fs := 72 if short else 96
	# grelha dos agentes (2 colunas encostadas à direita), com o meu nível de mestria em cada um
	var n := Data.agents.size()
	var gcols := 2 if n <= 16 else 3          # 20 agentes: 3 colunas para caber na altura
	var rows := int(ceil(float(n) / gcols))
	var ts := clampf((vs.y - 84.0 - 36.0) / rows - 6.0, 48.0, 84.0)
	var grid_x := vs.x - 22 - gcols * (ts + 6)
	for i in n:
		var a: Dictionary = Data.agents[i]
		var t := AgentSelect.Tile.new()
		t.agent = a; t.sel = a.key == fav_agent
		t.ml = Mastery.my_level(str(a.key))
		t.position = Vector2(grid_x + (i % gcols) * (ts + 6), 84 + (i / gcols) * (ts + 6)); t.size = Vector2(ts, ts)
		t.pressed.connect(func():
			fav_agent = a.key
			set_stage_agent(fav_agent)
			show_tab("AGENTS"))
		page.add_child(t)
	# AGENT | MASTERY (como os separadores da página do agente no Valorant)
	var subs := [["ID", "AGENT"], ["MASTERY", "MASTERY  ·  LV %d" % Mastery.my_level(fav_agent)]]
	var sx := 48.0
	for sb in subs:
		var k: String = sb[0]
		var tb := TabBtn.new()
		tb.text_ = sb[1]; tb.active = agents_sub == k
		var tw := UI.font("cond").get_string_size(str(sb[1]), HORIZONTAL_ALIGNMENT_LEFT, -1, 18).x + 26.0
		tb.position = Vector2(sx - 13.0, 62); tb.size = Vector2(tw, 52)
		tb.pressed.connect(func():
			if agents_sub == k: return
			agents_sub = k
			show_tab("AGENTS"))
		page.add_child(tb)
		sx += tw + 8.0
	if agents_sub == "MASTERY":
		stage.visible = false
		var mp := MasteryPage.new()
		mp.agent = fav_agent; mp.right = grid_x - 28.0
		page.add_child(mp)
		return
	var y := 112.0 if short else 128.0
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
		var ad := UI.label(UI.ab_desc(ab), "medium", 14, UI.TEXT3)
		ad.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		ad.position = Vector2(92, y + 19); ad.size = Vector2(col_w - 44, 0)
		ad.max_lines_visible = 2
		page.add_child(ad)
		y += step

# ------------------------------------------------------------------ mensagens
var profile_t := 0.0   # quando chegou o perfil (o tempo até aos desafios novos conta a partir daí)
static var prof_at := 0.0   # o mesmo, para quem não tem o menu à mão (passe, missões semanais)

## segundos desde que chegou o perfil (os «endsIn» do servidor contam a partir daí)
static func profile_age() -> float: return Time.get_ticks_msec() / 1000.0 - prof_at

func _on_msg(m: Dictionary) -> void:
	if m.has("profile"): profile_t = Time.get_ticks_msec() / 1000.0; prof_at = profile_t
	match m.get("t", ""):
		"welcome", "profile", "name", "purchase", "equip", "seen", "chroma", "level", "identity", "pass": _profile()
		"store":
			store_data = m; store_t = Time.get_ticks_msec() / 1000.0
		"invite":   # um amigo convidou-me para o grupo dele
			_show_invite(str(m.get("from", "")), str(m.get("code", "")))
		"friend_added":
			Menu.toast(self, "%s#%s added you as a friend" % [str(m.get("name", "")), str(m.get("tag", ""))])
		"party":
			if m.has("code"): party = m if m.code != null else {}
			if m.has("error") and not (party_panel and is_instance_valid(party_panel)): Menu.toast(self, str(m.error))
		"queue":
			match str(m.get("state", "")):
				"found": queue_state = "found"
				"idle":
					queue_state = "idle"
					if m.has("why"): Menu.toast(self, str(m.why))
				"searching":
					if queue_state == "idle": queue_state = "searching"; queue_t = 0.0
					if m.has("waited") and absf(queue_t - float(m.waited)) > 2.0: queue_t = float(m.waited)

## segundos que faltam para os desafios novos (o servidor manda quanto faltava quando enviou o perfil)
func daily_left() -> float:
	var dl = Net.profile.get("daily")
	if not (dl is Dictionary): return 0.0
	return maxf(0.0, float(dl.get("endsIn", 0)) - (Time.get_ticks_msec() / 1000.0 - profile_t))

static func short_time(s: float) -> String:
	s = maxf(0.0, s)
	var d := int(s) / 86400
	var h := (int(s) % 86400) / 3600
	var m := (int(s) % 3600) / 60
	if d > 0: return "%dD %02dH" % [d, h]
	if h > 0: return "%dH %02dM" % [h, m]
	return "%dM" % maxi(1, m)

## faixas na diagonal recortadas por um polígono (fundo animado dos cartões e botões)
static func stripes(ci: CanvasItem, clip: PackedVector2Array, sz: Vector2, off: float, n: int, w: float, col: Color) -> void:
	for k in n:
		var x := fposmod(off + k * (sz.x + sz.y) / n, sz.x + sz.y) - sz.y
		var band := PackedVector2Array([Vector2(x, sz.y), Vector2(x + w, sz.y), Vector2(x + w + sz.y * 0.6, 0), Vector2(x + sz.y * 0.6, 0)])
		for poly in Geometry2D.intersect_polygons(band, clip): ci.draw_colored_polygon(poly, col)

## lista de desafios/missões (linhas com losango, texto, XP, barra e contagem) com título e texto à direita no topo
static func draw_missions(ci: CanvasItem, list: Array, title: String, right: String, max_row := 92.0, right_col := UI.TEXT3) -> void:
	var fc := UI.font("cond")
	var fb := UI.font("body")
	var sz: Vector2 = (ci as Control).size
	if title != "": ci.draw_string(fc, Vector2(2, 12), title, HORIZONTAL_ALIGNMENT_LEFT, -1, 13, UI.TEXT3)
	if right != "": ci.draw_string(UI.font("condsp"), Vector2(0, 12), right, HORIZONTAL_ALIGNMENT_RIGHT, sz.x, 13, right_col)
	if list.is_empty(): return
	var y := 26.0
	var rh := minf(max_row, (sz.y - y) / list.size())
	for c in list:
		var r := Rect2(0, y, sz.x, rh - 6.0)
		var ok := bool(c.get("done", false))
		ci.draw_colored_polygon(UI.chamfer_points(r, 8, [true, false, true, false]), Color(UI.ALLY, 0.09) if ok else Color(1, 1, 1, 0.045))
		var mid := r.position.y + r.size.y * 0.5 - 1.0
		var dc := Vector2(15, mid - 5)
		var dia := PackedVector2Array([dc + Vector2(0, -6), dc + Vector2(6, 0), dc + Vector2(0, 6), dc + Vector2(-6, 0)])
		if ok: ci.draw_colored_polygon(dia, UI.ALLY)
		else:
			var o := dia.duplicate(); o.append(dia[0])
			ci.draw_polyline(o, UI.TEXT3, 1.5, true)
		var xp_t := "DONE" if ok else "+%s XP" % UI.money(int(c.get("xp", 0)))
		var xw := fc.get_string_size(xp_t, HORIZONTAL_ALIGNMENT_LEFT, -1, 14).x
		ci.draw_string(fc, Vector2(0, mid), xp_t, HORIZONTAL_ALIGNMENT_RIGHT, sz.x - 12, 14, UI.ALLY if ok else UI.GOLD)
		var txt := str(c.get("text", ""))
		var tw := sz.x - 32 - xw - 20
		ci.draw_string(fb, Vector2(30, mid), txt, HORIZONTAL_ALIGNMENT_LEFT, tw, UI.fit_size(fb, txt, tw, 15, 12), UI.TEXT2 if ok else UI.TEXT)
		var goal := maxi(1, int(c.get("goal", 1)))
		var prog := mini(goal, int(c.get("prog", 0)))
		var cnt := "%s / %s" % [UI.money(prog), UI.money(goal)]
		var cw := fc.get_string_size(cnt, HORIZONTAL_ALIGNMENT_LEFT, -1, 13).x
		var by := mid + 11.0
		var bw := sz.x - 30 - cw - 24
		ci.draw_rect(Rect2(30, by, bw, 4), Color(1, 1, 1, 0.08))
		ci.draw_rect(Rect2(30, by, bw * float(prog) / goal, 4), UI.ALLY if ok else UI.TEXT)
		ci.draw_string(fc, Vector2(0, by + 5), cnt, HORIZONTAL_ALIGNMENT_RIGHT, sz.x - 12, 13, UI.TEXT3)
		y += rh

## aviso curto em baixo ao meio (equipar, trancado...)
static func toast(at: Control, text: String) -> void:
	var vs := at.get_viewport_rect().size
	var l := Toast.make(text)
	l.position = Vector2(vs.x / 2.0 - l.size.x / 2.0, vs.y - 74)
	l.center_x = vs.x / 2.0
	l.z_index = 5
	at.add_child(l)
	l.play()

## cartão de jogador e título (por cima de tudo, fecha com CLOSE)
func open_identity() -> void:
	if identity and is_instance_valid(identity): return
	identity = IdentityPanel.new()
	add_child(identity)
	identity.closed.connect(func(): if cur == "PLAY": show_tab("PLAY"))

## x do toque/clique dentro do controlo
static func tap_x(e: InputEvent) -> float:
	if e is InputEventMouseButton: return (e as InputEventMouseButton).position.x
	if e is InputEventScreenTouch: return (e as InputEventScreenTouch).position.x
	return 0.0

# ==================================================================== componentes
class Logo extends Control:
	# marca própria: escudo meio creme meio teal com o T recortado e a gema coral no topo (arte gerada, logo.png)
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_IGNORE
	func _draw() -> void:
		UI.draw_icon_at(self, "logo", Vector2(14, 14), 34.0)
		draw_string(UI.font("display"), Vector2(36, 32), "TURF", HORIZONTAL_ALIGNMENT_LEFT, -1, 30, UI.TEXT)

class TabBtn extends Control:
	signal pressed
	var text_ := ""
	var active := false
	var fs := 18
	var own_line := true   # os da barra de topo não desenham o traço: é o TabLine que desliza entre eles
	var dot := false       # há itens novos neste separador
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_STOP
	func _gui_input(e: InputEvent) -> void:
		if UI.tap_up(e): pressed.emit()
	func _draw() -> void:
		draw_string(UI.font("cond"), Vector2(0, 40), text_, HORIZONTAL_ALIGNMENT_CENTER, size.x, fs, UI.TEXT if active else UI.TEXT2)
		if active and own_line: draw_rect(Rect2(size.x / 2.0 - 18, size.y - 3, 36, 3), UI.ALLY)
		if dot:
			var tw := UI.font("cond").get_string_size(text_, HORIZONTAL_ALIGNMENT_LEFT, -1, fs).x
			CollectionScreen.draw_new_dot(self, Vector2(size.x / 2.0 + tw / 2.0 + 5.0, 22), 4.0)


## separador PLAY: placa vermelha; enquanto procura, mostra o tempo e um X (cancelar) em todos os ecrãs
class PlayTab extends Control:
	signal pressed
	signal cancel
	var menu: Menu
	var active := false
	var t := 0.0
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_STOP
	func _gui_input(e: InputEvent) -> void:
		if UI.tap_up(e):
			if menu and menu.queue_state == "searching" and Menu.tap_x(e) >= size.x - 74.0: cancel.emit()
			else: pressed.emit()
	func _process(d: float) -> void:
		t += d
		queue_redraw()
	func _draw() -> void:
		var p := PackedVector2Array([Vector2(0, 0), Vector2(size.x, 0), Vector2(size.x - 22, size.y), Vector2(22, size.y)])
		var st: String = menu.queue_state if menu else "idle"
		if st == "idle":
			draw_colored_polygon(p, UI.ENEMY)
			# brilho diagonal que passa de 4 em 4 segundos
			var u := fmod(t, 4.0) / 0.9
			if u < 1.0 and Motion.ambient():
				var x := lerpf(-40.0, size.x + 40.0, u)
				var stripe := PackedVector2Array([Vector2(x, 0), Vector2(x + 18, 0), Vector2(x - 4, size.y), Vector2(x - 22, size.y)])
				for poly in Geometry2D.intersect_polygons(stripe, p): draw_colored_polygon(poly, Color(1, 1, 1, 0.18))
			draw_string(UI.font("display"), Vector2(0, 46), "PLAY", HORIZONTAL_ALIGNMENT_CENTER, size.x, 34, UI.INK)
			return
		# a procurar: placa escura com faixas vermelhas a correr, contorno a pulsar, tempo e X
		var pulse := 0.5 + 0.5 * sin(t * 4.0) if Motion.ambient() else 1.0
		draw_colored_polygon(p, Color(0.17, 0.045, 0.075))
		Menu.stripes(self, p, size, Motion.amb_t(t) * 36.0, 4, 10.0, Color(UI.ENEMY, 0.13))
		var outline := p.duplicate(); outline.append(p[0])
		draw_polyline(outline, Color(UI.ENEMY, 0.45 + 0.55 * pulse), 2.0, true)
		if st == "found":
			draw_string(UI.font("display"), Vector2(0, 44), "FOUND", HORIZONTAL_ALIGNMENT_CENTER, size.x, 30, UI.TEXT)
			return
		var s := int(menu.queue_t)
		draw_string(UI.font("display"), Vector2(24, 45), "%d:%02d" % [s / 60, s % 60], HORIZONTAL_ALIGNMENT_CENTER, size.x - 98, 32, UI.TEXT)
		var xb := Rect2(size.x - 70, 14, 36, 36)
		draw_colored_polygon(UI.chamfer_points(xb, 7, [true, false, true, false]), UI.ENEMY)
		var c := xb.get_center()
		draw_line(c + Vector2(-7, -7), c + Vector2(7, 7), UI.INK, 3.0, true)
		draw_line(c + Vector2(7, -7), c + Vector2(-7, 7), UI.INK, 3.0, true)

## fundo do PLAY enquanto procura: escurece para vermelho e faixas largas na diagonal a passar devagar
class HubBack extends Control:
	var menu: Menu
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_IGNORE
	func _process(_d: float) -> void: queue_redraw()
	func _draw() -> void:
		var a := menu.search_a
		if a <= 0.01: return
		var r := Rect2(0, 64, size.x, size.y - 64)
		draw_rect(r, Color(0.13, 0.025, 0.05, 0.75 * a))
		var clip := PackedVector2Array([r.position, Vector2(r.end.x, r.position.y), r.end, Vector2(r.position.x, r.end.y)])
		Menu.stripes(self, clip, size, Motion.amb_t(menu._t) * 22.0, 5, 120.0, Color(UI.ENEMY, 0.06 * a))
		Menu.stripes(self, clip, size, Motion.amb_t(menu._t) * 22.0 + 140.0, 5, 3.0, Color(UI.ENEMY, 0.22 * a))

## modo (2 colunas): nome e regra curta; o escolhido com fundo teal; trancados enquanto procura
class ModeChip extends Control:
	signal pressed
	var menu: Menu
	var key := ""
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_STOP
	func _gui_input(e: InputEvent) -> void:
		if UI.tap_up(e): pressed.emit()
	func _process(_d: float) -> void: queue_redraw()
	func _draw() -> void:
		var sel := menu.mode == key
		var locked := menu.queue_state != "idle" and not sel
		var info := Menu.mode_info(key)
		var pts := UI.chamfer_points(Rect2(Vector2.ZERO, size), 10, [true, false, true, false])
		# o fundo teal e o traço do escolhido são do ModeHighlight, que desliza de chip para chip
		draw_colored_polygon(pts, Color(1, 1, 1, 0.025 if locked else 0.055))
		# símbolo do modo à direita (arte gerada, mode_<modo>.png)
		var ic := minf(size.y * 0.58, 34.0)
		UI.draw_icon_at(self, UI.mode_icon(key), Vector2(size.x - ic / 2.0 - 9.0, size.y * 0.5 + 1.0), ic, Color(1, 1, 1, 0.35 if locked else (1.0 if sel else 0.7)))
		if key == Menu.mode_of_day():
			var dc := Vector2(size.x - 12, 12)
			draw_colored_polygon(PackedVector2Array([dc + Vector2(0, -4), dc + Vector2(4, 0), dc + Vector2(0, 4), dc + Vector2(-4, 0)]), Color(UI.GOLD, 0.4 if locked else 0.9))
		var fd := UI.font("display")
		var fs := UI.fit_size(fd, str(info[0]), size.x - 30 - ic, 22 if size.y >= 56 else 20, 14)
		var tc := UI.TEXT if sel else (UI.TEXT3 if locked else UI.TEXT2)
		draw_string(fd, Vector2(12, size.y * 0.5 + 3), str(info[0]), HORIZONTAL_ALIGNMENT_LEFT, size.x - 24 - ic, fs, tc)
		var fc := UI.font("cond")
		var sub := str(info[1]).to_upper()
		draw_string(fc, Vector2(12, size.y - 10), sub, HORIZONTAL_ALIGNMENT_LEFT, size.x - 18 - ic, UI.fit_size(fc, sub, size.x - 22 - ic, 13, 12), UI.TEXT2 if sel else Color(UI.TEXT3, 0.6 if locked else 1.0))

## desafios do dia e missões semanais (como no Valorant): DAILY | WEEKLY no cabeçalho (tocar troca), linhas com texto,
## XP, barra e contagem; o cabeçalho diz quando mudam
class DailyPanel extends Control:
	var menu: Menu
	var weekly := false
	var _acc := 0.0
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_STOP
	func _gui_input(e: InputEvent) -> void:
		if UI.tap_up(e) and (e is InputEventMouseButton or e is InputEventScreenTouch):
			var p: Vector2 = e.position
			if p.y < 26.0:
				weekly = p.x > _split
				Sfx.play("select", -10.0)
				queue_redraw()
	var _split := 120.0
	func _process(d: float) -> void:
		_acc += d
		if _acc > 0.25: _acc = 0.0; queue_redraw()
	func _draw() -> void:
		var fc := UI.font("cond")
		var dw := fc.get_string_size("DAILY", HORIZONTAL_ALIGNMENT_LEFT, -1, 14).x
		_split = dw + 16.0
		draw_string(fc, Vector2(2, 13), "DAILY", HORIZONTAL_ALIGNMENT_LEFT, -1, 14, UI.TEXT3 if weekly else UI.TEXT)
		draw_string(fc, Vector2(dw + 22, 13), "WEEKLY", HORIZONTAL_ALIGNMENT_LEFT, -1, 14, UI.TEXT if weekly else UI.TEXT3)
		var ww := fc.get_string_size("WEEKLY", HORIZONTAL_ALIGNMENT_LEFT, -1, 14).x
		draw_rect(Rect2(dw + 22 if weekly else 2.0, 18, ww if weekly else dw, 2), UI.ALLY)
		var prac := menu.mode in ["practice", "range", "custom"]
		var src = Net.profile.get("weekly" if weekly else "daily")
		if not (src is Dictionary) or (src.get("list", []) as Array).is_empty():
			draw_string(fc, Vector2(2, 44), "Connect to get your challenges", HORIZONTAL_ALIGNMENT_LEFT, size.x, 14, UI.TEXT3)
			return
		var left := float(src.get("endsIn", 0)) - Menu.profile_age()
		var done := 0
		for c in src.list: if c.get("done", false): done += 1
		var right := "NOT IN PRACTICE" if prac else ("ALL DONE  ·  NEW IN " if done == src.list.size() else "NEW IN ") + Menu.short_time(left)
		Menu.draw_missions(self, src.list, "", right, 92.0, UI.ENEMY if prac else UI.TEXT3)

## cartões de novidades à direita: pacote em destaque (abre a loja nele), o que há de novo, modo do dia
class NewsTile extends Control:
	signal pressed
	var menu: Menu
	var kind := ""
	var _down := false
	var _tex: Texture2D
	var _tex_id := ""
	func _ready() -> void:
		mouse_filter = Control.MOUSE_FILTER_STOP
		pivot_offset = size / 2.0
	func _gui_input(e: InputEvent) -> void:
		# o toque (som e encolher) vem do Motion.press_fx ligado a todos os controlos com «pressed»
		if UI.tap_down(e): _down = true
		elif UI.tap_up(e) and _down:
			_down = false
			pressed.emit()
	func _process(_d: float) -> void: queue_redraw()
	func _draw() -> void:
		var pts := UI.chamfer_points(Rect2(Vector2.ZERO, size), 14, [true, false, true, false])
		draw_colored_polygon(pts, Color(0.055, 0.07, 0.095, 0.94))
		match kind:
			"bundle": _bundle(pts)
			"news": _whatsnew()
			"mode": _mode(pts)
		var o := pts.duplicate(); o.append(pts[0])
		draw_polyline(o, Color(1, 1, 1, 0.1), 1.0, true)
	func _bundle(pts: PackedVector2Array) -> void:
		var fc := UI.font("cond")
		var fd := UI.font("display")
		var b := menu.hub_bundle()
		if b.is_empty():
			draw_string(fc, Vector2(18, 26), "FEATURED BUNDLE", HORIZONTAL_ALIGNMENT_LEFT, -1, 13, UI.TEXT3)
			draw_string(fc, Vector2(18, size.y - 18), "Loading store…" if Net.state == "online" else "Store opens when online", HORIZONTAL_ALIGNMENT_LEFT, size.x - 36, 14, UI.TEXT3)
			return
		var col: Dictionary = Data.collections[str(b.col)]
		var tc := Data.tier_color(str(col.get("tier", "")))
		# luz da cor do escalão a vir da direita, por trás da arma
		for poly in Geometry2D.intersect_polygons(pts, PackedVector2Array([Vector2(0, 0), Vector2(size.x, 0), size, Vector2(0, size.y)])):
			var cs := PackedColorArray()
			for v in poly: cs.append(Color(tc, 0.05 + 0.3 * (v.x / size.x) * (1.0 - 0.6 * v.y / size.y)))
			draw_polygon(poly, cs)
		Menu.stripes(self, pts, size, menu._t * 10.0, 2, 26.0, Color(1, 1, 1, 0.035))
		# a arma do pacote (a mais cara que não é faca)
		var best := {}
		for it in b.get("items", []):
			if str(it.weapon) != "edge" and (best.is_empty() or int(it.price) > int(best.price)): best = it
		if best.is_empty() and not (b.get("items", []) as Array).is_empty(): best = b.items[0]
		if not best.is_empty():
			if _tex_id != str(best.id):
				_tex_id = str(best.id)
				_tex = Icons.get_icon(str(best.weapon), str(best.id), false, Vector2i(360, 135))
			var iw := size.x * 0.82
			var ih := minf(iw * 135.0 / 360.0, size.y * 0.5)
			iw = ih * 360.0 / 135.0
			if _tex: draw_texture_rect(_tex, Rect2(size.x - iw - 8, 8, iw, ih), false)
		var yb := size.y - 14.0
		var owned: Array = menu.store_data.get("owned", [])
		var price := StoreScreen.bundle_price(b, owned)
		var left := float(b.get("endsIn", 0)) - (Time.get_ticks_msec() / 1000.0 - menu.store_t)
		var info := "ENDS IN " + Menu.short_time(left) + "   ·   " + ("OWNED" if price <= 0 else "\uE000 " + UI.money(price))
		draw_string(fc, Vector2(18, yb), info, HORIZONTAL_ALIGNMENT_LEFT, size.x - 50, 13, UI.TEXT2)
		var nm := str(col.get("name", b.col)).to_upper()
		draw_string(fd, Vector2(18, yb - 22), nm, HORIZONTAL_ALIGNMENT_LEFT, size.x - 50, UI.fit_size(fd, nm, size.x - 50, 30 if size.y > 160 else 24, 16), UI.TEXT)
		draw_string(UI.font("condsp"), Vector2(18, yb - (58 if size.y > 160 else 50)), "FEATURED BUNDLE", HORIZONTAL_ALIGNMENT_LEFT, -1, 13, tc.lerp(UI.TEXT, 0.25))
		_chevron()
	func _whatsnew() -> void:
		var fc := UI.font("cond")
		var fd := UI.font("display")
		var fb := UI.font("body")
		var nw := Menu.news()
		draw_string(fc, Vector2(18, 26), "WHAT'S NEW", HORIZONTAL_ALIGNMENT_LEFT, -1, 13, UI.ALLY)
		var ver := str(ProjectSettings.get_setting("application/config/version", "dev"))
		draw_string(UI.font("condsp"), Vector2(0, 26), "BUILD " + ver.to_upper(), HORIZONTAL_ALIGNMENT_RIGHT, size.x - 16, 13, UI.TEXT3)
		var title := str(nw.get("title", "")).to_upper()
		var big := size.y > 160
		draw_string(fd, Vector2(18, 58 if big else 54), title, HORIZONTAL_ALIGNMENT_LEFT, size.x - 36, UI.fit_size(fd, title, size.x - 36, 26 if big else 22, 14), UI.TEXT)
		var y := 86.0 if big else 76.0
		var step := 24.0 if big else 20.0
		for line in nw.get("items", []):
			if y > size.y - 6: break
			var t := str(line)
			draw_rect(Rect2(18, y - 8, 4, 4), UI.ALLY)
			draw_string(fb, Vector2(30, y), t, HORIZONTAL_ALIGNMENT_LEFT, size.x - 46, UI.fit_size(fb, t, size.x - 46, 14, 12), UI.TEXT2)
			y += step
	func _mode(pts: PackedVector2Array) -> void:
		var fc := UI.font("cond")
		var fd := UI.font("display")
		var k := Menu.mode_of_day()
		var info := Menu.mode_info(k)
		Menu.stripes(self, pts, size, menu._t * 14.0, 3, 16.0, Color(UI.GOLD, 0.045))
		var mh := minf(size.y * 0.42, size.x * 0.3)
		UI.draw_icon_at(self, UI.mode_icon(k), Vector2(size.x - mh * 0.5 - 18.0, size.y - mh * 0.5 - 24.0), mh, Color(1, 1, 1, 0.45))
		draw_string(fc, Vector2(18, 26), "MODE OF THE DAY", HORIZONTAL_ALIGNMENT_LEFT, -1, 13, UI.GOLD)
		var big := size.y > 160
		draw_string(fd, Vector2(18, 70 if big else 62), str(info[0]), HORIZONTAL_ALIGNMENT_LEFT, size.x - 36, UI.fit_size(fd, str(info[0]), size.x - 36, 38 if big else 30, 16), UI.TEXT)
		var sub := str(info[2]).to_upper()
		draw_string(fc, Vector2(18, 96 if big else 84), sub, HORIZONTAL_ALIGNMENT_LEFT, size.x - 36, UI.fit_size(fc, sub, size.x - 36, 13, 12), UI.TEXT2)
		var sel := menu.mode == k
		var foot := "SELECTED" if sel else ("FINISH YOUR SEARCH FIRST" if menu.queue_state != "idle" else "TAP TO PICK IT")
		draw_string(fc, Vector2(18, size.y - 14), foot, HORIZONTAL_ALIGNMENT_LEFT, -1, 13, UI.ALLY if sel else UI.TEXT3)
		if not sel and menu.queue_state == "idle": _chevron()
	func _chevron() -> void:
		var c := Vector2(size.x - 22, size.y - 19)
		draw_polyline(PackedVector2Array([c + Vector2(-4, -6), c + Vector2(2, 0), c + Vector2(-4, 6)]), UI.TEXT2, 2.0, true)

## cartão do líder (tu), por baixo do agente em 3D: cor do agente a descer, faixas a passar e o nome do agente
class LeadArt extends Control:
	var agent := ""
	var menu: Menu
	var t := 0.0
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_IGNORE
	func _process(d: float) -> void:
		t += d
		queue_redraw()
	func _draw() -> void:
		var ag: Dictionary = Data.agent_by_key.get(agent, {})
		var col := Color(str(ag.get("color", "#2fe6c8")))
		var pts := UI.chamfer_points(Rect2(Vector2.ZERO, size), 16, [true, false, true, false])
		draw_colored_polygon(pts, Color(0.04, 0.05, 0.07, 0.95))
		# o cartão de jogador equipado por trás do agente (escurecido para o agente em 3D se ler à frente)
		var card := Mastery.card_tex(str(Net.profile.get("card", "turf")))
		if card: Mastery.draw_cover(self, card, Rect2(Vector2(1, 1), size - Vector2(2, 2)), 0.5, 0.0, Color(0.7, 0.7, 0.74))
		for poly in Geometry2D.intersect_polygons(pts, PackedVector2Array([Vector2(0, 0), Vector2(size.x, 0), size, Vector2(0, size.y)])):
			var cs := PackedColorArray()
			for v in poly: cs.append(Color(col, 0.62 * (1.0 - v.y / size.y) + 0.05) if not card else Color(0.03, 0.04, 0.06, clampf((v.y / size.y - 0.45) / 0.4, 0.0, 0.92)))
			draw_polygon(poly, cs)
		Menu.stripes(self, pts, size, t * 14.0, 3, 10.0, Color(1, 1, 1, 0.04))
		if card:
			# cartão por trás: só o nome do agente em cima (o cartão já tem a arte dele)
			var o0 := pts.duplicate(); o0.append(pts[0])
			draw_string(UI.font("cond"), Vector2(14, 26), str(ag.get("name", "")).to_upper(), HORIZONTAL_ALIGNMENT_LEFT, -1, 15, Color(1, 1, 1, 0.9))
			draw_polyline(o0, Color(col, 0.5), 1.0, true)
			return
		# nome do agente grande e esbatido atrás dele (de lado, a toda a altura)
		var fd := UI.font("display")
		var nm := str(ag.get("name", "")).to_upper()
		var vfs := UI.fit_size(fd, nm, size.y * 0.62, int(size.x * 0.4), 20)
		# rodado 90°: as letras crescem para a direita da linha de base, por isso a linha fica à altura das letras da borda
		draw_set_transform(Vector2(size.x - 12 - vfs * 0.8, 44), PI / 2.0)
		draw_string(fd, Vector2(0, 0), nm, HORIZONTAL_ALIGNMENT_LEFT, size.y * 0.62, vfs, Color(1, 1, 1, 0.08))
		draw_set_transform(Vector2.ZERO)
		draw_string(UI.font("cond"), Vector2(14, 26), nm, HORIZONTAL_ALIGNMENT_LEFT, -1, 15, Color(1, 1, 1, 0.9))
		var o := pts.duplicate(); o.append(pts[0])
		draw_polyline(o, Color(col, 0.5), 1.0, true)

## placa do líder à frente dos pés do agente: nome, título, tag, nível com barra de XP e rank; tocar abre o cartão e título
class LeadPlate extends Control:
	signal pressed
	var agent := ""
	var menu: Menu
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_STOP
	func _gui_input(e: InputEvent) -> void:
		if UI.tap_up(e): pressed.emit()
	func _process(_d: float) -> void: queue_redraw()
	func _draw() -> void:
		var ag: Dictionary = Data.agent_by_key.get(agent, {})
		var col := Color(str(ag.get("color", "#2fe6c8")))
		var p := Net.profile
		var h := size.y
		var pts := UI.chamfer_points(Rect2(Vector2.ZERO, size), 16, [false, false, true, false])
		draw_colored_polygon(pts, Color(0.035, 0.045, 0.065, 0.97))
		draw_rect(Rect2(0, 0, size.x, 2), col)
		var fc := UI.font("cond")
		var fd := UI.font("display")
		var k := h / 118.0
		var lead_text := "PARTY LEADER"
		if menu and menu.party.get("members", []).size() > 1 and int(menu.party.get("me", 0)) != int(menu.party.get("leader", 0)): lead_text = "IN A PARTY"
		draw_string(UI.font("condsp"), Vector2(14, 24 * k), lead_text, HORIZONTAL_ALIGNMENT_LEFT, -1, 13, col)
		var rk: Dictionary = p.get("rank", {}) if p.get("rank") is Dictionary else {}
		if not rk.is_empty():
			var rn := str(rk.get("name", "")).to_upper()
			draw_string(fc, Vector2(0, 24 * k), rn, HORIZONTAL_ALIGNMENT_RIGHT, size.x - 40, 13, UI.GOLD)
		var nm := str(p.get("name", "Agent"))
		draw_string(fd, Vector2(14, 58 * k), nm, HORIZONTAL_ALIGNMENT_LEFT, size.x - 28, UI.fit_size(fd, nm, size.x - 28, 30, 16), UI.TEXT)
		var lv := int(p.get("level", 1))
		var tt := Mastery.title_text(str(p.get("title", "")))
		var sub := ("%s   ·   LV %d" % [tt.to_upper(), lv]) if tt != "" else ("#%s   ·   LV %d" % [str(p.get("tag", "")), lv])
		draw_string(fc, Vector2(14, 80 * k), sub, HORIZONTAL_ALIGNMENT_LEFT, size.x - 90, 14, UI.GOLD if tt != "" else UI.TEXT3)
		# lápis: o cartão e o título mudam-se aqui
		var pc := Vector2(size.x - 22, 24 * k - 5)
		draw_line(pc + Vector2(-5, 5), pc + Vector2(4, -4), UI.TEXT2, 2.0, true)
		draw_line(pc + Vector2(-6, 6), pc + Vector2(-5, 5), UI.TEXT2, 2.0, true)
		if not rk.is_empty(): draw_string(fc, Vector2(0, 80 * k), "%d RR" % int(rk.get("rr", 0)), HORIZONTAL_ALIGNMENT_RIGHT, size.x - 14, 13, UI.TEXT2)
		var need := 2000 + lv * 250
		var by := h - 16.0
		draw_rect(Rect2(14, by, size.x - 28, 3), Color(1, 1, 1, 0.1))
		draw_rect(Rect2(14, by, (size.x - 28) * clampf(float(p.get("xp", 0)) / need, 0.0, 1.0), 3), UI.ALLY)

## lugar livre da party: contorno com «+»; enquanto procura, uma linha vermelha a varrer e «SEARCHING»
class OpenSlot extends Control:
	var menu: Menu
	var slot_i := 0
	var t := 0.0
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_STOP
	func _gui_input(e: InputEvent) -> void:
		if UI.tap_up(e) and menu: menu.open_party()
	func _process(d: float) -> void:
		t += d
		queue_redraw()
	## colega do grupo neste lugar: placa com o nome, o nível e o título (e LEADER se for ele a pôr na fila)
	func _member() -> Dictionary:
		var others := menu.party_others()
		var k := Menu.slot_rank(slot_i, int(Data.cfg.match.teamSize))
		return others[k] if k >= 0 and k < others.size() else {}
	func _draw() -> void:
		var pts := UI.chamfer_points(Rect2(Vector2.ZERO, size), 14, [true, false, true, false])
		var mm := _member()
		if not mm.is_empty():
			draw_colored_polygon(pts, Color(0.035, 0.045, 0.065, 0.94))
			var ol := pts.duplicate(); ol.append(pts[0])
			draw_polyline(ol, Color(UI.ALLY, 0.55), 1.5, true)
			var fcm := UI.font("cond"); var fdm := UI.font("display")
			var nm := str(mm.get("name", "Agent"))
			var cy := size.y * 0.5
			if mm.get("leader", false): draw_string(UI.font("condsp"), Vector2(0, cy - 40), "PARTY LEADER", HORIZONTAL_ALIGNMENT_CENTER, size.x, 13, UI.ALLY)
			draw_string(fdm, Vector2(8, cy), nm, HORIZONTAL_ALIGNMENT_CENTER, size.x - 16, UI.fit_size(fdm, nm, size.x - 16, 24, 12), UI.TEXT)
			var tt := Mastery.title_text(str(mm.get("title", "")))
			draw_string(fcm, Vector2(0, cy + 24), (tt.to_upper() + "  ·  " if tt != "" else "") + "LV %d" % int(mm.get("level", 1)), HORIZONTAL_ALIGNMENT_CENTER, size.x, 13, UI.GOLD if tt != "" else UI.TEXT3)
			return
		var searching := menu.queue_state != "idle"
		var a := 0.06 + 0.03 * sin(t * 2.0 + slot_i)
		draw_colored_polygon(pts, Color(1, 1, 1, a * 0.6))
		var o := pts.duplicate(); o.append(pts[0])
		draw_polyline(o, Color(UI.ENEMY, 0.35) if searching else Color(1, 1, 1, 0.14), 1.0, true)
		var c := size / 2.0
		var fc := UI.font("cond")
		if searching:
			var y := fposmod(t * 140.0 + slot_i * 90.0, size.y + 60.0) - 30.0
			for poly in Geometry2D.intersect_polygons(PackedVector2Array([Vector2(0, y - 26), Vector2(size.x, y - 26), Vector2(size.x, y), Vector2(0, y)]), pts):
				var cs := PackedColorArray()
				for v in poly: cs.append(Color(UI.ENEMY, 0.16 * clampf(1.0 - (y - v.y) / 26.0, 0.0, 1.0)))
				draw_polygon(poly, cs)
			var dots := ".".repeat(int(t * 2.5 + slot_i) % 4)
			draw_string(fc, Vector2(0, c.y + 5), "SEARCHING" + dots, HORIZONTAL_ALIGNMENT_CENTER, size.x, 14, Color(UI.ENEMY, 0.9))
			return
		draw_line(c + Vector2(-13, 0), c + Vector2(13, 0), Color(1, 1, 1, 0.35), 2.0, true)
		draw_line(c + Vector2(0, -13), c + Vector2(0, 13), Color(1, 1, 1, 0.35), 2.0, true)
		draw_string(fc, Vector2(0, c.y + 42), "OPEN SLOT", HORIZONTAL_ALIGNMENT_CENTER, size.x, 14, UI.TEXT3)

## FIND MATCH: vermelho com o modo por baixo; a procurar vira tempo + X (cancelar), escuro com contorno vermelho
class FindBtn extends Control:
	var menu: Menu
	var t := 0.0
	var _down := false
	var _st := ""
	var _flash := 0.0      # clarão ao mudar de estado (procurar / encontrada)
	func _ready() -> void:
		mouse_filter = Control.MOUSE_FILTER_STOP
		pivot_offset = size / 2.0
		Motion.press_fx(self, "tap", -7.0)
		_st = menu.queue_state
	func _process(d: float) -> void:
		t += d
		if menu.queue_state != _st:
			_st = menu.queue_state
			_flash = 1.0
			if _st == "found":
				Sfx.play("found", -5.0)
				Motion.pop(self, 1.07, 0.34)
		_flash = maxf(0.0, _flash - d * 3.5)
		queue_redraw()
	func _gui_input(e: InputEvent) -> void:
		if UI.tap_down(e): _down = true
		elif UI.tap_up(e) and _down:
			_down = false
			if menu.queue_state == "idle": menu.start_queue()
			elif menu.queue_state == "searching" and Menu.tap_x(e) >= size.x - size.y - 12.0: menu.cancel_queue()
	func _draw() -> void:
		var r := Rect2(Vector2.ZERO, size)
		var pts := UI.chamfer_points(r, 14, [true, false, true, false])
		var fd := UI.font("display")
		var fc := UI.font("cond")
		var info := Menu.mode_info(menu.mode)
		match menu.queue_state:
			"idle":
				var on := Net.state == "online"
				draw_colored_polygon(pts, UI.ENEMY if on else Color(1, 1, 1, 0.06))
				if on and Motion.ambient():
					var u := fmod(t, 4.0) / 0.9
					if u < 1.0:
						var x := lerpf(-60.0, size.x + 60.0, u)
						for poly in Geometry2D.intersect_polygons(PackedVector2Array([Vector2(x, 0), Vector2(x + 26, 0), Vector2(x - 4, size.y), Vector2(x - 30, size.y)]), pts):
							draw_colored_polygon(poly, Color(1, 1, 1, 0.18))
				draw_string(fd, Vector2(0, size.y * 0.5 + 6), (("START GAME" if menu.mode == "custom" else "FIND MATCH") if on else "OFFLINE"), HORIZONTAL_ALIGNMENT_CENTER, size.x, 30, UI.INK if on else UI.TEXT3)
				var sub := str(info[0]) + "   ·   " + Data.map_pool().to_upper() if menu.mode not in ["practice", "range"] else str(info[0])
				draw_string(UI.font("condsp"), Vector2(0, size.y - 9), sub, HORIZONTAL_ALIGNMENT_CENTER, size.x, 13, UI.INK if on else UI.TEXT3)
			"found":
				draw_colored_polygon(pts, UI.ENEMY.lerp(Color.WHITE, 0.5 * _flash))
				draw_string(fd, Vector2(0, size.y * 0.5 + 12), "MATCH FOUND", HORIZONTAL_ALIGNMENT_CENTER, size.x, 32, UI.INK)
			_:
				var pulse := 0.5 + 0.5 * sin(t * 4.0) if Motion.ambient() else 1.0
				draw_colored_polygon(pts, Color(0.14, 0.035, 0.06, 0.97).lerp(UI.ENEMY, 0.6 * _flash))
				Menu.stripes(self, pts, size, Motion.amb_t(t) * 40.0, 5, 12.0, Color(UI.ENEMY, 0.1))
				var o := pts.duplicate(); o.append(pts[0])
				draw_polyline(o, Color(UI.ENEMY, 0.45 + 0.55 * pulse), 2.0, true)
				var xw := size.y
				var s := int(menu.queue_t)
				draw_string(fd, Vector2(0, size.y * 0.5 + 8), "%d:%02d" % [s / 60, s % 60], HORIZONTAL_ALIGNMENT_CENTER, size.x - xw, 34, UI.TEXT)
				draw_string(UI.font("condsp"), Vector2(0, size.y - 9), "SEARCHING  ·  " + str(info[0]), HORIZONTAL_ALIGNMENT_CENTER, size.x - xw, 13, UI.ENEMY)
				var xb := Rect2(size.x - xw, 0, xw, size.y)
				draw_colored_polygon(UI.chamfer_points(xb, 14, [false, false, true, false]), UI.ENEMY)
				var c := xb.get_center()
				draw_line(c + Vector2(-9, -9), c + Vector2(9, 9), UI.INK, 3.5, true)
				draw_line(c + Vector2(9, -9), c + Vector2(-9, 9), UI.INK, 3.5, true)

## realce do modo escolhido: o fundo teal e o traço deslizam do chip antigo para o novo (220 ms, ease-out),
## em vez de cada chip acender sozinho
class ModeHighlight extends Control:
	var menu: Menu
	var rects := {}
	var r := Rect2()
	var _from := Rect2()
	var _to := Rect2()
	func _ready() -> void:
		mouse_filter = Control.MOUSE_FILTER_IGNORE
		modulate.a = 0.0
		Motion.tw(self, "in").tween_property(self, "modulate:a", 1.0, 0.25).set_delay(0.12)
	func go(k: String, instant := false) -> void:
		if not rects.has(k): return
		_to = rects[k]
		if instant or Motion.reduced() or r.size == Vector2.ZERO:
			r = _to; queue_redraw(); return
		_from = r
		Motion.tw(self, "move").tween_method(_step, 0.0, 1.0, 0.22).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_CUBIC)
	func _step(k: float) -> void:
		r = Rect2(_from.position.lerp(_to.position, k), _from.size.lerp(_to.size, k))
		queue_redraw()
	func _draw() -> void:
		if r.size == Vector2.ZERO: return
		draw_colored_polygon(UI.chamfer_points(r, 10, [true, false, true, false]), Color(UI.ALLY, 0.17))
		draw_rect(Rect2(r.position.x, r.end.y - 3, r.size.x - 8, 3), UI.ALLY)

## traço teal por baixo do separador ativo da barra de topo: desliza para o novo e estica a meio do caminho
class TabLine extends Control:
	var menu: Menu
	var x := -1.0
	var w := 36.0
	var a := 1.0
	var _x0 := 0.0
	var _x1 := 0.0
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_IGNORE
	func _target(t: String) -> Control:
		if t == "PLAY": return menu.play_tab
		return menu.bar.get_node_or_null("tab_" + t)
	func go(t: String) -> void:
		var c := _target(t)
		if c == null:
			Motion.tw(self, "a").tween_property(self, "a", 0.0, 0.12)
			return
		var cx := c.position.x + c.size.x / 2.0
		Motion.tw(self, "a").tween_property(self, "a", 1.0, 0.12)
		if x < 0.0 or Motion.reduced():
			x = cx; queue_redraw(); return
		_x0 = x; _x1 = cx
		Motion.tw(self, "move").tween_method(_step, 0.0, 1.0, 0.28).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_CUBIC)
	func _step(k: float) -> void:
		x = lerpf(_x0, _x1, k)
		w = 36.0 + absf(_x1 - _x0) * 0.22 * sin(PI * k)
		queue_redraw()
	func _process(_d: float) -> void:
		if a < 1.0: queue_redraw()
	func _draw() -> void:
		if x < 0.0 or a <= 0.01: return
		draw_rect(Rect2(x - w / 2.0, 61, w, 3), Color(UI.ALLY, a))
