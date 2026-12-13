class_name Hud
extends CanvasLayer
## HUD da partida: placar e tempo, minimapa, kill feed, vida/escudo, munição, habilidades, mira dinâmica,
## marcadores de acerto, indicador de dano, avisos de ronda, progresso da spike, controlos táteis,
## loja de compra e tabela de pontuação.

const Tris := preload("res://src/ui/tris.gd")
var _can_buy_prev := false
var view: MatchView
var root: Control
var touch: TouchControls
var xh: Crosshair
var top: Control
var t_timer: Label
var t_round: Label
var t_ally: Label
var t_enemy: Label
var t_phase: Label
var chips: TeamChips          # retratos das duas equipas ao lado do placar (um só nó: 3 draw calls para os 10)
var spike_icon: TextureRect
var hp_l: Label
var ar_l: Label
var hp_bar: ColorRect
var ammo_l: Label
var res_l: Label
var wname_l: Label
var credits_l: Label
var feed: KillFeed
var net_l: Label
var banner: Control
var banner_t: Label
var banner_s: Label
var banner_line: ColorRect
var banner_bg: Panel
var toast_l: Label
var spec_box: Control
var spec_pic: TextureRect
var spec_l: Label
var prog: Control
var prog_bar: ColorRect
var prog_l: Label
var prog_ic: TextureRect     # bomba (plantar) ou kit (desarmar) à esquerda da barra
var dmg_ind: DamageIndicator
var dev_hp := -1   # testes (--open=hurt): vida mostrada fixa
var dmg_vig: DamageVignette
var hitm: HitMarker
var kills: KillBanner
var minimap: Minimap
var where_l: Label
var _where_t := 0.0
var buy: BuyMenu
var board: Scoreboard
var select: AgentSelect
var dmarks: DeathMarks
var hpbox: Control
var ammobox: Control
var econ_l: EconLine
var fade: ScreenFade
var blind_rect: ColorRect
var smoke_rect: ColorRect
var marks: RevealMarks
var pings: Pings
var spray_wheel: SprayWheel
var report: CombatReport
var _blind_t := 0.0
var near_rect: TextureRect      # vista curta (pirilampos da Tala): escuro à volta, só o centro se vê
var _near_t := 0.0
var _near_full := 0.0
var _blind_full := 0.0
var _toast_t := 0.0
var _banner_t := 0.0
var _banner_in := 1.0
const BANNER_Y := 150.0
const BANNER_SCALE := 0.6
var _banner_k := 1.0
var _fps_t := 0.0

func _ready() -> void:
	layer = 10
	root = Control.new()
	root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(root)
	# dano: brilho vermelho na margem do ecrã do lado de quem disparou (DamageIndicator; antes era um flash nas 4 margens)
	dmarks = DeathMarks.new()
	dmarks.view = view; dmarks.hud = self
	dmarks.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	root.add_child(dmarks)
	marks = RevealMarks.new()
	marks.view = view
	marks.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	root.add_child(marks)
	smoke_rect = ColorRect.new()
	smoke_rect.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	smoke_rect.color = Color(0.45, 0.47, 0.5, 0.0)
	smoke_rect.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(smoke_rect)
	var sites := SiteMarks.new()
	sites.view = view; sites.hud = self
	sites.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	root.add_child(sites)
	var plates := Nameplates.new()
	plates.view = view; plates.hud = self
	plates.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	root.add_child(plates)
	xh = Crosshair.new()
	xh.set_anchors_preset(Control.PRESET_CENTER)
	xh.view = view
	root.add_child(xh)
	kills = KillBanner.new()
	kills.anchor_left = 0.5; kills.anchor_right = 0.5; kills.anchor_top = 0.5; kills.anchor_bottom = 0.5
	kills.offset_left = -160; kills.offset_right = 160; kills.offset_top = 70; kills.offset_bottom = 330
	root.add_child(kills)
	hitm = HitMarker.new()
	hitm.set_anchors_preset(Control.PRESET_CENTER)
	root.add_child(hitm)
	dmg_ind = DamageIndicator.new()
	dmg_ind.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	dmg_ind.view = view
	root.add_child(dmg_ind)
	dmg_vig = DamageVignette.new()
	dmg_vig.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	dmg_vig.hud = self
	root.add_child(dmg_vig)
	_build_top()
	_build_bottom()
	_build_feed()
	minimap = Minimap.new()
	minimap.view = view
	minimap.position = Vector2(14, 14)
	minimap.size = Vector2(196, 196)
	root.add_child(minimap)
	# nome do sítio onde estou (como o Valorant mostra junto ao minimapa: "A Main")
	where_l = UI.label("", "condx", 17, UI.TEXT)
	where_l.position = Vector2(2, 198); where_l.size = Vector2(196, 22)
	where_l.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.75))
	where_l.add_theme_constant_override("outline_size", 4)
	where_l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(where_l)
	_build_banner()
	_build_spec()
	report = CombatReport.new()
	report.view = view
	report.position = Vector2(14, 236)
	root.add_child(report)
	touch = TouchControls.new()
	# antes da MatchView no mesmo frame (o Godot corre o pai antes dos filhos): o joystick, os botões seguros e o
	# giroscópio entram no tick deste frame e não no seguinte (−1 frame de atraso). A Net corre ainda antes (−100).
	touch.process_priority = -10
	touch.view = view
	touch.hud = self
	touch.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	root.add_child(touch)
	pings = Pings.new()
	pings.view = view
	pings.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	root.add_child(pings)
	spray_wheel = SprayWheel.new()
	spray_wheel.view = view
	spray_wheel.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	root.add_child(spray_wheel)
	buy = BuyMenu.new()
	buy.view = view
	buy.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	buy.visible = false
	root.add_child(buy)
	board = Scoreboard.new()
	board.view = view
	board.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	board.visible = false
	root.add_child(board)
	select = AgentSelect.new()
	select.view = view
	select.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	select.visible = false
	root.add_child(select)
	# câmara da morte: escurecer e cortina para o colega (por cima do jogo, por baixo dos menus)
	fade = ScreenFade.new()
	fade.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	root.add_child(fade)
	root.move_child(fade, touch.get_index())

# ------------------------------------------------------------------ construção
func _build_top() -> void:
	top = Control.new()
	top.set_anchors_preset(Control.PRESET_CENTER_TOP)
	top.position = Vector2(-210, 10)
	top.size = Vector2(420, 74)
	top.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(top)
	var bg := ScoreBack.new()
	bg.size = top.size
	top.add_child(bg)
	t_ally = UI.label("0", "display", 34, UI.ALLY, HORIZONTAL_ALIGNMENT_CENTER)
	t_ally.position = Vector2(108, 4); t_ally.size = Vector2(56, 44)
	top.add_child(t_ally)
	t_enemy = UI.label("0", "display", 34, UI.ENEMY, HORIZONTAL_ALIGNMENT_CENTER)
	t_enemy.position = Vector2(256, 4); t_enemy.size = Vector2(56, 44)
	top.add_child(t_enemy)
	t_timer = UI.label("1:40", "display", 30, UI.TEXT, HORIZONTAL_ALIGNMENT_CENTER)
	t_timer.position = Vector2(166, 6); t_timer.size = Vector2(88, 40)
	top.add_child(t_timer)
	spike_icon = TextureRect.new()
	spike_icon.texture = UI.icon("spike")
	spike_icon.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	spike_icon.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	spike_icon.position = Vector2(188, 6); spike_icon.size = Vector2(44, 40)
	spike_icon.modulate = Color.WHITE
	spike_icon.visible = false
	top.add_child(spike_icon)
	# a ronda por baixo do placar, com fundo próprio (sobre paredes claras ficava ilegível)
	var rb := ColorRect.new()
	rb.color = Color(0.03, 0.04, 0.06, 0.72)
	rb.position = Vector2(160, 50); rb.size = Vector2(100, 22)
	top.add_child(rb)
	t_round = UI.caps("Round 1", 16, UI.TEXT)
	t_round.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	t_round.position = Vector2(140, 50); t_round.size = Vector2(140, 20)
	top.add_child(t_round)
	# colegas à esquerda (encostados ao placar: 5 retratos de 32 px + 4×3 terminam sempre antes de x=104), inimigos à direita
	chips = TeamChips.new()
	chips.view = view
	chips.size = top.size
	top.add_child(chips)
	t_phase = UI.caps("", 17, UI.GOLD)
	t_phase.set_anchors_preset(Control.PRESET_CENTER_TOP)
	t_phase.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	t_phase.position = Vector2(-200, 90); t_phase.size = Vector2(400, 22)
	root.add_child(t_phase)
	credits_l = UI.label("", "display", 22, UI.GOLD, HORIZONTAL_ALIGNMENT_CENTER)
	credits_l.set_anchors_preset(Control.PRESET_CENTER_TOP)
	credits_l.position = Vector2(-120, 112); credits_l.size = Vector2(240, 30)
	root.add_child(credits_l)
	# porque é que se ganhou o dinheiro (fase de compra): «+400 2× KILL · +1,900 ROUND LOSS · … = +2,800»
	econ_l = EconLine.new()
	econ_l.set_anchors_preset(Control.PRESET_CENTER_TOP)
	econ_l.position = Vector2(-380, 144); econ_l.size = Vector2(760, 24)
	econ_l.visible = false
	root.add_child(econ_l)
	net_l = UI.label("", "cond", 15, Color(1, 1, 1, 0.55), HORIZONTAL_ALIGNMENT_RIGHT)
	net_l.set_anchors_preset(Control.PRESET_TOP_RIGHT)
	net_l.position = Vector2(-330, 2); net_l.size = Vector2(320, 18)
	root.add_child(net_l)

func _build_bottom() -> void:
	# vida e escudo (centro-esquerda) / munição (centro-direita)
	hpbox = Control.new()
	hpbox.set_anchors_preset(Control.PRESET_CENTER_BOTTOM)
	hpbox.position = Vector2(-330, -78); hpbox.size = Vector2(190, 62)
	hpbox.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(hpbox)
	var hb := ChamferPanel.new(); hb.size = hpbox.size; hb.col = Color(0.04, 0.05, 0.07, 0.62); hpbox.add_child(hb)
	hp_l = UI.label("100", "display", 40, UI.TEXT)
	hp_l.position = Vector2(16, 2); hp_l.size = Vector2(90, 50)
	hpbox.add_child(hp_l)
	var shield := TextureRect.new()
	shield.texture = UI.icon("checked-shield"); shield.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	shield.position = Vector2(110, 14); shield.size = Vector2(20, 20); shield.modulate = UI.TEXT2
	hpbox.add_child(shield)
	ar_l = UI.label("0", "display", 22, UI.TEXT2)
	ar_l.position = Vector2(134, 8); ar_l.size = Vector2(50, 30)
	hpbox.add_child(ar_l)
	hp_bar = ColorRect.new()
	hp_bar.position = Vector2(16, 52); hp_bar.size = Vector2(158, 3); hp_bar.color = UI.TEXT
	hpbox.add_child(hp_bar)
	ammobox = Control.new()
	ammobox.set_anchors_preset(Control.PRESET_CENTER_BOTTOM)
	ammobox.position = Vector2(140, -78); ammobox.size = Vector2(190, 62)
	ammobox.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(ammobox)
	var ab := ChamferPanel.new(); ab.size = ammobox.size; ab.col = Color(0.04, 0.05, 0.07, 0.62); ab.flip = true; ammobox.add_child(ab)
	ammo_l = UI.label("25", "display", 40, UI.TEXT, HORIZONTAL_ALIGNMENT_RIGHT)
	ammo_l.position = Vector2(14, 2); ammo_l.size = Vector2(100, 50)
	ammobox.add_child(ammo_l)
	res_l = UI.label("/ 50", "display", 22, UI.TEXT2)
	res_l.position = Vector2(120, 12); res_l.size = Vector2(70, 30)
	ammobox.add_child(res_l)
	wname_l = UI.caps("", 17, UI.TEXT2)
	wname_l.position = Vector2(14, 44); wname_l.size = Vector2(170, 16)
	wname_l.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	ammobox.add_child(wname_l)

func _build_feed() -> void:
	feed = KillFeed.new()
	feed.set_anchors_preset(Control.PRESET_TOP_RIGHT)
	# à esquerda da coluna das armas (que fica no canto) e por baixo do placar: nunca tapa nada
	feed.position = Vector2(-650, 70); feed.size = Vector2(420, 200)
	feed.alignment = BoxContainer.ALIGNMENT_BEGIN
	feed.add_theme_constant_override("separation", 4)
	feed.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(feed)

## a ver um colega (morto): nome dele e botão para passar ao seguinte
func _build_spec() -> void:
	# como no Valorant: em baixo à esquerda, com o retrato do agente que estás a ver
	spec_box = Control.new()
	spec_box.set_anchors_preset(Control.PRESET_BOTTOM_LEFT)
	spec_box.position = Vector2(24, -350); spec_box.size = Vector2(470, 64)   # por cima do joystick
	spec_box.visible = false
	root.add_child(spec_box)
	var bg := Panel.new()
	bg.add_theme_stylebox_override("panel", UI.box(Color(0.05, 0.06, 0.08, 0.72)))
	bg.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	bg.mouse_filter = Control.MOUSE_FILTER_IGNORE
	spec_box.add_child(bg)
	spec_pic = TextureRect.new()
	spec_pic.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	spec_pic.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	spec_pic.position = Vector2(4, 4); spec_pic.size = Vector2(56, 56)
	spec_box.add_child(spec_pic)
	var cap := UI.caps("Spectating", 14, UI.TEXT3)
	cap.position = Vector2(72, 7)
	spec_box.add_child(cap)
	spec_l = UI.label("", "cond", 24, UI.ALLY)
	spec_l.position = Vector2(72, 24); spec_l.size = Vector2(250, 32)
	spec_l.clip_text = true
	spec_box.add_child(spec_l)
	var nx := Button.new()
	nx.text = "NEXT  ›"
	nx.position = Vector2(330, 10); nx.size = Vector2(128, 44)
	nx.add_theme_font_override("font", UI.font("cond"))
	nx.add_theme_font_size_override("font_size", 20)
	nx.add_theme_stylebox_override("normal", UI.box(Color(1, 1, 1, 0.1), UI.LINE, 1))
	nx.add_theme_stylebox_override("hover", UI.box(Color(1, 1, 1, 0.16), UI.LINE, 1))
	nx.add_theme_stylebox_override("pressed", UI.box(Color(1, 1, 1, 0.24), UI.LINE, 1))
	nx.add_theme_stylebox_override("focus", StyleBoxEmpty.new())
	nx.pressed.connect(func(): view.next_spectate(); Sfx.play("select", -8.0))
	spec_box.add_child(nx)

## Relógio a apertar no fim do tempo (tique-taque de um relógio real, cada vez mais alto e rápido) e o bip da
## spike plantada, que acelera até rebentar (de 1 em 1 s até 10 por segundo).
var _tick_n := -1
var _tock := false
var _beep_at := 0.0
func _countdown(left: float) -> void:
	var ph: String = view.phase
	var now := Time.get_ticks_msec() / 1000.0
	if ph == "planted":
		var full := float(Data.cfg.rounds.get("spikeS", 45.0))
		var u := clampf(left / maxf(1.0, full), 0.0, 1.0)
		var gap := 0.09 + 0.91 * pow(u, 1.5)
		if now >= _beep_at and left > 0.05:
			_beep_at = now + gap
			# som 3D: vem do sítio da spike (direção e distância), como no Valorant; ao longe ouve-se baixo e abafado
			Sfx.play_at(view, view.spike.pos + Vector3(0, 0.3, 0), "spike_beep", 2.0 + 6.0 * (1.0 - u), 90.0, 1.0 + 0.25 * (1.0 - u))
		_tick_n = -1
		return
	# fases com contagem: escolha de agente (últimos 5 s), compras (últimos 10 s, com bipes fortes nos 3 finais),
	# ronda (últimos 10 s; nos 5 finais, meio em meio s)
	var last := 10.0 if ph in ["live", "buy"] else (5.0 if ph == "select" else 0.0)
	if last <= 0.0 or left > last or left <= 0.05:
		_tick_n = -1
		return
	var step := 0.5 if (ph == "live" and left <= 5.0) else 1.0
	var n := int(ceil(left / step))
	if n == _tick_n: return
	if _tick_n < 0 and absf(left - n * step) > 0.15:   # a entrar a meio de um passo: espera pelo próximo
		_tick_n = n
		return
	_tick_n = n
	var k := 1.0 - clampf(left / last, 0.0, 1.0)      # 0 no início da contagem, 1 no fim
	_tock = not _tock
	Sfx.play("tock" if _tock else "tick", -10.0 + 8.0 * k, 1.0 + 0.12 * k, false)
	if left <= 3.0: Sfx.play("tick_fast", -14.0 + 6.0 * k, 1.0, false)
	# compras: 3, 2, 1 com um bipe que se ouve mesmo no altifalante do telemóvel (e o início da ronda em on_phase)
	if ph == "buy" and n <= 3: Sfx.play("bong", -5.0, 0.9 + 0.08 * (3 - n), false)

func on_spectate(_n := "") -> void:
	pass

func _build_banner() -> void:
	banner = Control.new()
	banner.set_anchors_preset(Control.PRESET_CENTER_TOP)
	banner.position = Vector2(-400, BANNER_Y); banner.size = Vector2(800, 120)   # logo por baixo da barra de cima, fora do meio do ecrã
	banner.mouse_filter = Control.MOUSE_FILTER_IGNORE
	banner.modulate.a = 0.0
	root.add_child(banner)
	# fundo da placa de fim de ronda (só nas placas pequenas: sobre paredes claras o texto pequeno precisa de fundo)
	banner_bg = Panel.new()
	banner_bg.mouse_filter = Control.MOUSE_FILTER_IGNORE
	banner_bg.add_theme_stylebox_override("panel", UI.box(Color(0.03, 0.04, 0.06, 0.72)))
	banner_bg.visible = false
	banner.add_child(banner_bg)
	banner_line = ColorRect.new()
	banner_line.position = Vector2(250, 92); banner_line.size = Vector2(300, 2)
	banner.add_child(banner_line)
	banner_t = UI.label("", "display", 64, UI.TEXT, HORIZONTAL_ALIGNMENT_CENTER)
	banner_t.size = Vector2(800, 84)
	banner.add_child(banner_t)
	banner_s = UI.caps("", 18, UI.TEXT2)
	banner_s.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	banner_s.position = Vector2(0, 98); banner_s.size = Vector2(800, 22)
	banner.add_child(banner_s)
	toast_l = UI.label("", "body", 20, UI.TEXT, HORIZONTAL_ALIGNMENT_CENTER)
	toast_l.set_anchors_preset(Control.PRESET_CENTER)
	toast_l.position = Vector2(-300, 74); toast_l.size = Vector2(600, 26)
	toast_l.modulate.a = 0.0
	root.add_child(toast_l)
	prog = Control.new()
	prog.set_anchors_preset(Control.PRESET_CENTER)
	prog.position = Vector2(-160, 70); prog.size = Vector2(320, 40)
	prog.visible = false
	prog.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(prog)
	var pb := ColorRect.new(); pb.color = Color(0, 0, 0, 0.5); pb.size = Vector2(320, 6); pb.position = Vector2(0, 28); prog.add_child(pb)
	prog_bar = ColorRect.new(); prog_bar.color = UI.ALLY; prog_bar.size = Vector2(0, 6); prog_bar.position = Vector2(0, 28); prog.add_child(prog_bar)
	prog_l = UI.caps("Planting", 17, UI.TEXT); prog_l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER; prog_l.size = Vector2(320, 22); prog.add_child(prog_l)
	prog_ic = TextureRect.new(); prog_ic.expand_mode = TextureRect.EXPAND_IGNORE_SIZE; prog_ic.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	prog_ic.position = Vector2(-44, -4); prog_ic.size = Vector2(38, 38); prog.add_child(prog_ic)

func is_blind() -> bool:
	return _blind_t > _blind_full * 0.35

# ------------------------------------------------------------------ atualização
func update_frame(d: float) -> void:
	if view == null: return
	_where_t -= d
	if _where_t <= 0.0 and where_l != null:
		_where_t = 0.3
		where_l.text = Pings.callout(view.cur_pos).to_upper() if view.alive and view.started else ""
		where_l.position = minimap.position + Vector2(2, minimap.size.y * minimap.scale.y + 2)
		where_l.visible = minimap.visible
	# cegueira: branco cheio e depois a desaparecer; fumo: ecrã cinzento quando a câmara está dentro
	if blind_rect != null:
		if _blind_t > 0.0:
			_blind_t -= d
			var ba := 1.0 if _blind_t > _blind_full * 0.35 else clampf(_blind_t / maxf(0.01, _blind_full * 0.35), 0.0, 1.0)
			blind_rect.color.a = ba
		elif blind_rect.color.a > 0.0: blind_rect.color.a = 0.0
	if near_rect != null:
		_near_t = maxf(0.0, _near_t - d)
		near_rect.modulate.a = clampf(_near_t / 0.6, 0.0, 1.0) * clampf((_near_full - _near_t) / 0.25 + 0.2, 0.0, 1.0)
		near_rect.visible = _near_t > 0.0
	if view.cam and view.abil:
		smoke_rect.color.a = 0.92 * view.abil.smoke_at(view.cam.global_position)
	marks.queue_redraw()
	var st := view.st
	var w := Data.weapon(st.inv[st.slot])
	var hp: int = view.hp
	var arm: int = view.armor
	if dev_hp >= 0: hp = dev_hp
	var sp_st: Array = view.spec_state()      # a ver um colega: vida, escudo, arma e munição dele
	if not sp_st.is_empty():
		w = Data.weapon(int(sp_st[6])); hp = int(sp_st[7]); arm = int(sp_st[8])
	# câmara da própria morte (ainda sem ninguém a ver): a barra de baixo esconde-se, como no Valorant
	var dc: bool = not view.alive and view.started and sp_st.is_empty() and view._dc_t >= 0.0
	hpbox.visible = not dc; ammobox.visible = not dc
	hp_l.text = str(hp)
	var hc: Array = hp_colors(hp, Time.get_ticks_msec() / 1000.0)
	_col(hp_l, hc[0])
	ar_l.text = str(arm)
	# escudo regenerativo: número a verde (como no Valorant)
	_col(ar_l, UI.ALLY if (sp_st.is_empty() and str(view.econ.get("armorKind", "")) == "regen") else UI.TEXT2)
	hp_bar.size.x = 158.0 * clampf(hp / 100.0, 0.0, 1.0)
	hp_bar.color = hc[1]
	if not sp_st.is_empty():
		var ma: Array = view.mate_ammo.get(view._spec_shown, [255, 255])
		if w.cls == "melee": ammo_l.text = "—"; res_l.text = ""
		elif int(ma[0]) == 255: ammo_l.text = ""; res_l.text = ""
		else: ammo_l.text = str(int(ma[0])); res_l.text = "/ %d" % int(ma[1])
	elif w.cls == "melee":
		ammo_l.text = "—"; res_l.text = ""
	else:
		ammo_l.text = str(st.ammo[st.slot]); res_l.text = "/ %d" % st.res[st.slot]
		_col(ammo_l, UI.ENEMY if st.ammo[st.slot] <= int(w.mag) / 5 else UI.TEXT)
	wname_l.text = (w.name + ("  ·  " + str(w.ads.zoom) + "x" if sp_st.is_empty() and st.zoom > 0 and w.has("ads") else "")).to_upper()
	# tempo
	var left := (view.phase_end - view.server_tick_now()) / view.T
	if view.phase == "planted":
		t_timer.visible = false; spike_icon.visible = true
		spike_icon.modulate.a = 0.55 + 0.45 * absf(sin(Time.get_ticks_msec() / 1000.0 * (2.0 + 8.0 * (1.0 - clampf(left / 45.0, 0.0, 1.0)))))
	else:
		t_timer.visible = true; spike_icon.visible = false
		t_timer.text = UI.time_left(left)
		_col(t_timer, UI.ENEMY if (left < 10.0 and view.phase == "live") else UI.TEXT)
	_countdown(left)
	var my := view.team
	if view.dm():   # Deathmatch (como no Valorant): os meus abates contra os do melhor dos outros
		var ds: Array = view.dm_scores()
		t_ally.text = str(ds[0]); t_enemy.text = str(ds[1])
	else: t_ally.text = str(int(view.score[my])); t_enemy.text = str(int(view.score[1 - my]))
	# modos sem rondas (como no Valorant): a etiqueta diz o objetivo e não «ROUND 1»
	if bool(view.info.get("range", false)): t_round.text = "THE RANGE"
	elif view.info.get("esc") is Dictionary: t_round.text = "ESCALATION"
	elif view.tdm(): t_round.text = "FIRST TO %d" % int(view.info.tdm.get("kills", 100))
	else: t_round.text = "ROUND %d" % maxi(1, view.round_n)
	var cb: bool = view.can_buy()
	credits_l.visible = cb
	if buy.visible and not cb: buy.close()
	if cb != _can_buy_prev:
		_can_buy_prev = cb
		touch.refresh()   # o botão BUY aparece/desaparece quando acaba a tolerância ou se sai da zona
	credits_l.text = "FREE GUNS" if view.dm() else "\uE001 " + UI.money(int(view.econ.get("credits", 0)))
	# depois da placa «ROUND n» (senão ficam uma em cima da outra); entra a desvanecer
	var ev: bool = cb and view.phase == "buy" and view.earned != null and not buy.visible and _banner_t <= 0.15
	if ev and not econ_l.visible: econ_l.modulate.a = 0.0
	econ_l.visible = ev
	if ev: econ_l.modulate.a = minf(1.0, econ_l.modulate.a + d * 4.0)
	# progresso de plantar / desarmar
	var s := view.spike
	prog.visible = s.user != 0 and s.prog > 0.001 and (s.user == view.me or view.is_mate(s.user))
	if prog.visible:
		prog_bar.size.x = 320.0 * s.prog
		prog_l.text = "DEFUSING" if s.state == 2 else "PLANTING"
		prog_ic.texture = UI.icon("defuser" if s.state == 2 else "spike"); prog_ic.visible = true
		prog_bar.color = UI.ALLY
	elif view.orbs and view.orbs.hold_t > 0.0:
		# orbe de ult: a barra enche enquanto se segura USAR em cima dele
		prog.visible = true
		prog_bar.size.x = 320.0 * clampf(view.orbs.hold_t / float(Data.cfg.rounds.get("orbS", 1.0)), 0.0, 1.0)
		prog_l.text = "CAPTURING ULT ORB"
		prog_ic.visible = false
		prog_bar.color = Color(0.4, 1.0, 0.85)
	# rede e fps
	_fps_t += d
	if _fps_t > 0.5:
		_fps_t = 0.0
		var parts := []
		if Settings.get_v("show_fps", true): parts.append("%d FPS" % Engine.get_frames_per_second())
		if Settings.get_v("show_net", true): parts.append("%d MS  %s  %.0f%% LOSS" % [Net.rtt, "UDP" if Net.using_udp() else "TCP", Net.loss * 100.0])
		net_l.text = "   ".join(parts)
		_rows()
	# espectador
	var sp: int = view._spec_shown
	spec_box.visible = not view.alive and view.started and sp >= 0
	if spec_box.visible:
		var ro: Dictionary = view.roster.get(sp, view.roster.get(str(sp), {}))
		spec_l.text = str(ro.get("name", ""))
		spec_pic.texture = AgentChip.portrait(str(ro.get("agent", "")))
	# avisos
	if _toast_t > 0.0:
		_toast_t -= d
		toast_l.modulate.a = clampf(_toast_t * 3.0, 0.0, 1.0)
	if _banner_t > 0.0:
		_banner_t -= d
		banner.modulate.a = minf(clampf(_banner_t * 2.5, 0.0, 1.0), _banner_in)
	xh.queue_redraw()

## cor do texto só quando muda: add_theme_color_override avisa o Label de que o tema mudou e ele volta a moldar o
## texto (TextServer) e a pedir novo tamanho — fazia-se a cada frame em 4 etiquetas (vida, escudo, munição, relógio)
static func _col(l: Label, c: Color) -> void:
	if l.has_theme_color_override("font_color") and l.get_theme_color("font_color") == c: return
	l.add_theme_color_override("font_color", c)

## ponto projetado utilizável (finito e perto do ecrã): um ponto mesmo à frente da câmara projeta-se para valores
## enormes ou NaN e o polígono do marcador falhava a triangulação («Invalid polygon data» na consola)
static func on_screen(p: Vector2, sz: Vector2) -> bool:
	return p.is_finite() and p.x > -sz.x and p.x < sz.x * 2.0 and p.y > -sz.y and p.y < sz.y * 2.0

func _rows() -> void:
	chips.refresh()

# ------------------------------------------------------------------ eventos
var _last_phase := ""
func on_phase() -> void:
	if view == null: return
	var was := _last_phase
	_last_phase = view.phase
	if was == view.phase: return
	select.visible = view.phase == "select"
	if view.phase == "select": select.refresh()
	match view.phase:
		"buy":
			t_phase.text = "BUY PHASE"
			_clutch_shown = false
			var side_t := "ATTACK" if view.side() == "atk" else "DEFEND"
			var special := round_title(view.round_n, view.score, int(view.rounds().toWin), int(view.rounds().half), bool(view.rounds().get("ot", false)))
			if view.info.get("esc") is Dictionary:
				show_banner("ESCALATION", "3 TEAM KILLS LEVEL EVERYONE UP  ·  A KNIFE KILL WINS", Color("f5c451"), 2.6)
				on_esc()
			elif bool(view.info.get("range", false)):
				show_banner("THE RANGE", "FREE GUNS AND ABILITIES  ·  BUY ANYTIME", Color("f5c451"), 2.6)
			elif view.dm():
				show_banner("DEATHMATCH", "FREE FOR ALL  ·  FIRST TO %d KILLS" % int(view.info.tdm.get("kills", 40)), Color("f5c451"), 2.6)
			elif view.tdm():
				show_banner("TEAM DEATHMATCH", "FIRST TO %d KILLS" % int(view.info.tdm.get("kills", 50)), Color("f5c451"), 2.6)
			elif special != "":
				show_banner(special, "ROUND %d · %s" % [view.round_n, side_t], Color("f5c451"), 2.4)
			else:
				show_banner("ROUND %d" % view.round_n, side_t, UI.ENEMY if view.side() == "atk" else UI.ALLY, 1.9)
			if view.round_n <= 1 or view.econ.get("credits", 0) >= 1000: buy.open()
		"live":
			t_phase.text = ""
			# a loja fica aberta mais uns segundos (como no Valorant); fecha sozinha quando o tempo acaba ou ao sair da zona
			# a ronda começou: barreiras em baixo
			if was == "buy": Sfx.play("round_start", -2.0, 1.0, false)
		"planted":
			t_phase.text = ""
			show_banner("SPIKE PLANTED", "", UI.ENEMY, 1.7)
		_: t_phase.text = ""
	touch.refresh()

func on_econ() -> void:
	if buy.visible: buy.refresh()

func on_roster() -> void:
	if select.visible: select.refresh()

func on_fire(w: Dictionary) -> void:
	xh.kick()

func on_kill(m: Dictionary) -> void:
	var row := KillRow.new()
	row.setup(view, m)
	feed.add_child(row)
	feed.move_child(row, 0)
	# só 5 linhas: a mais antiga sai JÁ da árvore (queue_free sozinho não muda get_child_count até ao fim do frame;
	# o ciclo antigo ficava preso para sempre à 6.ª kill seguida, a encher a fila de apagar ~90 MB/s até o sistema matar o jogo)
	while feed.get_child_count() > 5:
		var old := feed.get_child(feed.get_child_count() - 1)
		feed.remove_child(old)
		old.queue_free()
	if int(m.v) == view.me: show_banner("ELIMINATED", "by " + str(view.roster.get(int(m.k), {}).get("name", "the spike")), UI.ENEMY, 1.3 if view.tdm() else 2.0)   # modos com renascer (1,5 s): a placa sai antes de voltar a jogar
	elif not view.tdm(): _check_clutch()

## Como no Valorant: antes da ronda, "MATCH POINT" / "LAST ROUND BEFORE SWAP" no lugar de "ROUND n"
## ot = Competitivo (prolongamento a 12-12: ganha-se por 2, por isso há MATCH POINT só para quem vai à frente)
static func round_title(round_n: int, score: Array, to_win: int, half: int, ot := false) -> String:
	var s0 := int(score[0]) if score.size() > 0 else 0
	var s1 := int(score[1]) if score.size() > 1 else 0
	if ot and mini(s0, s1) >= to_win - 1:
		return "OVERTIME" if s0 == s1 else "MATCH POINT"
	if s0 == to_win - 1 or s1 == to_win - 1: return "MATCH POINT"   # sem prolongamento: 12-12 decide na ronda seguinte
	if round_n == half: return "LAST ROUND BEFORE SWAP"
	return ""

const END_PLATE_K := 0.6     # placa de fim de ronda (WON/LOST e títulos) 40 % mais pequena do que as outras

## Título especial do fim da ronda para a minha equipa (como no Valorant): ACE (alguém da equipa matou a equipa inimiga
## toda; o nome vai por baixo), FLAWLESS (ganhámos sem ninguém morrer), THRIFTY (ganhámos com equipamento muito mais
## barato). Devolve [título, linha por baixo] ou ["", ""]. Os factos vêm do servidor (Match.roundTitles).
static func round_end_title(t: Dictionary, won: bool, my_team: int, roster: Dictionary) -> Array:
	if t == null or t.is_empty(): return ["", ""]
	var ace := int(t.get("ace", 0))
	if ace != 0:
		var r: Dictionary = roster.get(ace, roster.get(str(ace), {}))
		if int(r.get("team", -1)) == my_team: return ["ACE", str(r.get("name", "")).to_upper()]
	if won and bool(t.get("flawless", false)): return ["FLAWLESS", "ROUND WON"]
	if won and bool(t.get("thrifty", false)): return ["THRIFTY", "ROUND WON"]
	return ["", ""]

## "CLUTCH": fiquei sozinho vivo na equipa contra 2 ou mais (uma vez por ronda)
var _clutch_shown := false
func _check_clutch() -> void:
	if _clutch_shown or view == null or not view.alive or not (view.phase in ["live", "planted"]): return
	var mates := 0
	var foes := 0
	for pid in view.roster:
		var alive := bool(view.roster[pid].get("alive", true))
		if int(pid) == view.me: continue
		if view.remotes.has(pid): alive = view.remotes[pid].alive
		if not alive: continue
		if view.is_mate(int(pid)): mates += 1
		else: foes += 1
	if mates == 0 and foes >= 2:
		_clutch_shown = true
		show_banner("CLUTCH", "1 V %d" % foes, Color("f5c451"), 2.0)

func on_round(m: Dictionary) -> void:
	if m.get("dm") is Dictionary: return _on_dm_end(m)
	var won: bool = int(m.winner) == view.team
	var why := {"elimination": "All enemies eliminated" if won else "Your team was eliminated", "defuse": "Spike defused", "detonation": "Spike detonated", "time": "Time ran out", "surrender": "The enemy team surrendered" if won else "Your team surrendered", "kills": "Kill limit reached"}.get(m.reason, "")
	var tt := round_end_title(m.get("titles", {}), won, view.team, view.roster)
	var head: String = tt[0] if tt[0] != "" else ("ROUND WON" if won else "ROUND LOST")
	var sub: String = ("%s · %s" % [tt[1], why]) if tt[1] != "" else why
	show_banner(head, sub, Color("f5c451") if tt[0] != "" else (UI.ALLY if won else UI.ENEMY), 4.0, END_PLATE_K)
	Sfx.play("max" if won else "round_lose", -2.0)
	# toque musical curto (não na última ronda: aí entra a música de vitória/derrota)
	var tw := int(view.rounds().toWin)
	if int(view.score[0]) < tw and int(view.score[1]) < tw: Music.sting("round_win" if won else "round_lose", -3.0)

## Deathmatch: fim por abates ou tempo; a placa diz o meu lugar (1.º = vitória)
func _on_dm_end(m: Dictionary) -> void:
	var d: Dictionary = m.dm
	var order: Array = d.get("order", [])
	var place := order.find(float(view.me)) + 1
	if place <= 0: place = order.find(view.me) + 1
	if place <= 0: place = view.dm_place()
	var first := int(d.get("first", 0))
	var won := first == view.me
	var fname := str(view.roster.get(first, {}).get("name", "")).to_upper()
	var why := ("%s REACHED %d KILLS" % [fname, int(d.get("k", 0))]) if str(m.get("reason", "")) == "kills" else "TIME RAN OUT"
	show_banner("YOU WIN" if won else "%s PLACE" % UI.ordinal(place).to_upper(), why, Color("f5c451") if won else (UI.ALLY if place <= 3 else UI.ENEMY), 4.0, END_PLATE_K)
	Sfx.play("max" if won else "round_lose", -2.0)

func on_spike(m: Dictionary) -> void:
	match m.state:
		"planted": Sfx.play("spike_planted", -2.0, 1.0, false)
		"defused": Sfx.play("spike_defused", -2.0, 1.0, false)
		"dropped": if view.team == view.atk: toast("Spike dropped")
		"picked": if int(m.get("by", 0)) == view.me: toast("You picked up the spike")

func on_death() -> void:
	buy.close()
	if view.tdm() and view.phase == "live": toast("Respawning in %d s" % int(view.info.tdm.get("respawnS", 3)))
	touch.refresh()

func show_banner(t: String, sub: String, col: Color, secs: float, k := 1.0) -> void:
	_banner_k = k
	# a placa encolhe por inteiro; a linha de baixo fica do mesmo tamanho no ecrã (senão deixava de se ler)
	banner_s.add_theme_font_size_override("font_size", int(round(18.0 / k if k >= 1.0 else 22.0 / k)))
	banner_s.position.y = 98.0 if k >= 1.0 else 90.0
	banner_s.size.y = 22.0 / k
	banner_bg.visible = k < 1.0
	if k < 1.0:
		var tw := maxf(UI.font("display").get_string_size(t, HORIZONTAL_ALIGNMENT_LEFT, -1, 64).x, UI.font("cond").get_string_size(sub.to_upper(), HORIZONTAL_ALIGNMENT_LEFT, -1, int(22.0 / k)).x + sub.length() * 0.12 * 22.0 / k)
		banner_bg.position = Vector2(400.0 - tw * 0.5 - 44.0, 2.0)
		banner_bg.size = Vector2(tw + 88.0, 90.0 + 26.0 / k)
	banner_t.text = t
	banner_t.add_theme_color_override("font_color", col)
	banner_s.text = sub.to_upper()
	banner_line.color = col
	_banner_t = secs
	_banner_in = 0.0
	banner.modulate.a = 0.0
	banner.pivot_offset = Vector2(banner.size.x / 2.0, 0.0)
	banner.scale = Vector2.ONE * BANNER_SCALE * k * 1.18
	banner.position.y = BANNER_Y - 18.0
	var tw := create_tween().set_parallel(true)
	tw.tween_property(banner, "scale", Vector2.ONE * BANNER_SCALE * k, 0.22).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_CUBIC)
	tw.tween_property(banner, "position:y", BANNER_Y, 0.22).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_CUBIC)
	tw.tween_property(self, "_banner_in", 1.0, 0.18)

func notice(t: String, sub := "") -> void:
	show_banner(t, sub, UI.GOLD, 3.0)

## placa vermelha pequena por baixo do relógio: «RAMPART DESTROYED» (Valorant: «HAUNT DESTROYED»)
func util_destroyed(nm: String) -> void:
	event_plate(nm + " DESTROYED", UI.ENEMY)

## placa pequena por baixo do relógio para acontecimentos da ronda («SPIKE CARRIER KILLED», «ALLY PLANTING»…)
var _plate_t := 0.0
func event_plate(text: String, col: Color) -> void:
	var now := Time.get_ticks_msec() / 1000.0
	var off := 0.0
	if now - _plate_t < 2.3: off = 30.0     # duas seguidas: a segunda fica por baixo
	_plate_t = now
	var l := UI.label(text, "condx", 18, UI.TEXT, HORIZONTAL_ALIGNMENT_CENTER)
	var pc := PanelContainer.new()
	pc.set_meta("off", off)
	pc.add_theme_stylebox_override("panel", UI.box(Color(col, 0.85), Color(0, 0, 0, 0), 0))
	pc.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var mc := MarginContainer.new()
	for sd in ["left", "right"]: mc.add_theme_constant_override("margin_" + sd, 14)
	for sd in ["top", "bottom"]: mc.add_theme_constant_override("margin_" + sd, 3)
	mc.add_child(l); pc.add_child(mc)
	root.add_child(pc)
	await get_tree().process_frame
	var vs := get_viewport().get_visible_rect().size
	pc.position = Vector2((vs.x - pc.size.x) / 2.0, 96 + float(pc.get_meta("off", 0.0)))
	var tw := pc.create_tween()
	pc.modulate.a = 0.0
	tw.tween_property(pc, "modulate:a", 1.0, 0.12)
	tw.tween_interval(2.0)
	tw.tween_property(pc, "modulate:a", 0.0, 0.3)
	tw.tween_callback(pc.queue_free)

## Definições durante a partida (botão da roda dentada): as mesmas do menu, por cima do jogo, com VOLTAR e SAIR
var opts: Control
var vm_see := false          # separador VIEWMODEL: o lado direito do ecrã continua jogável
var vm_side := 0.0           # largura do painel esquerdo das sliders
func open_settings() -> void:
	if opts: return
	opts = Control.new()
	opts.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	opts.mouse_filter = Control.MOUSE_FILTER_STOP
	root.add_child(opts)
	var bg := ColorRect.new()
	bg.color = Color(0.03, 0.04, 0.06, 0.96)
	bg.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	opts.add_child(bg)
	var ss := SettingsScreen.new()
	opts.add_child(ss)
	var vs := root.get_viewport_rect().size
	var back := W.btn("RESUME", Vector2(200, 52), true, close_settings)
	back.position = Vector2(vs.x - 236, 22)
	opts.add_child(back)
	var leave := Button.new()
	leave.text = "LEAVE MATCH"
	leave.position = Vector2(vs.x - 236, vs.y - 74); leave.size = Vector2(200, 50)
	leave.add_theme_font_override("font", UI.font("cond"))
	leave.add_theme_font_size_override("font_size", 18)
	leave.add_theme_stylebox_override("normal", UI.box(Color(UI.ENEMY, 0.18), UI.ENEMY, 1))
	leave.add_theme_stylebox_override("pressed", UI.box(Color(UI.ENEMY, 0.35), UI.ENEMY, 1))
	leave.add_theme_stylebox_override("focus", StyleBoxEmpty.new())
	leave.pressed.connect(func(): Net.send_json({"t": "leave"}))
	opts.add_child(leave)
	var ff := W.btn("SURRENDER", Vector2(200, 50), false, func():
		Net.send_json({"t": "ff", "yes": true})
		close_settings())
	ff.position = Vector2(vs.x - 236, vs.y - 134)
	opts.add_child(ff)
	# separador VIEWMODEL: o jogo fica à vista e jogável à direita (só o painel das sliders bloqueia toques)
	var side := ColorRect.new()
	side.color = Color(0.03, 0.04, 0.06, 0.92)
	side.position = Vector2.ZERO; side.size = Vector2(minf(780.0, vs.x * 0.5), vs.y)
	side.visible = false
	opts.add_child(side)
	opts.move_child(side, 1)
	ss.see_through.connect(func(on: bool):
		bg.visible = not on
		side.visible = on
		opts.mouse_filter = Control.MOUSE_FILTER_IGNORE if on else Control.MOUSE_FILTER_STOP
		ss.mouse_filter = Control.MOUSE_FILTER_IGNORE if on else Control.MOUSE_FILTER_STOP
		leave.visible = not on
		ff.visible = not on
		back.position = Vector2(vs.x - 236, 22 if not on else vs.y - 74)
		vm_see = on
		vm_side = side.size.x if on else 0.0)
	if SettingsScreen.last_tab == "VIEWMODEL": ss.see_through.emit(true)
	Sfx.play("open", -8.0)

func close_settings() -> void:
	if opts == null: return
	opts.queue_free(); opts = null
	vm_see = false
	vm_side = 0.0
	touch._layout()          # tamanho e opacidade dos botões podem ter mudado
	Sfx.play("close", -8.0)

var vote_p: VotePanel
## votação para desistir (só a minha equipa a vê): sim / não, quantos faltam e o tempo
func on_vote(m: Dictionary) -> void:
	if m.has("error"):
		toast(str(m.error)); Sfx.play("deny", -8.0); return
	var draw := str(m.get("kind", "")) == "draw"
	if m.get("done", false):
		if vote_p: vote_p.queue_free(); vote_p = null
		if draw: toast("The match ends in a draw" if m.get("passed", false) else "Overtime continues")
		else: toast("Surrender vote passed" if m.get("passed", false) else "Surrender vote failed")
		return
	if vote_p == null:
		vote_p = VotePanel.new()
		vote_p.me = view.me
		vote_p.kind = "draw" if draw else ""
		root.add_child(vote_p)
		Sfx.play("open", -6.0)
	vote_p.set_state(m)

## escalada: linha por baixo do marcador com o nível da equipa e quantos abates faltam; placa ao subir de nível
var esc_l: Label
func on_esc(m: Dictionary = {}) -> void:
	var e = view.info.get("esc")
	if not (e is Dictionary): return
	if esc_l == null:
		esc_l = UI.label("", "cond", 16, Color("f5c451"), HORIZONTAL_ALIGNMENT_CENTER)
		esc_l.position = Vector2(get_viewport().get_visible_rect().size.x / 2.0 - 300, 76); esc_l.size = Vector2(600, 22)
		root.add_child(esc_l)
	var levels: Array = e.levels
	var lv := int(e.lv[view.team]); var k := int(e.k[view.team]); var their := int(e.lv[1 - view.team])
	var wname := str(Data.weapon_by_key.get(str(levels[lv]), {}).get("name", levels[lv])).to_upper()
	var last := lv >= levels.size() - 1
	esc_l.text = "LEVEL %d/%d  ·  %s  ·  %s  ·  ENEMY LEVEL %d" % [lv + 1, levels.size(), wname, "A KNIFE KILL WINS" if last else "%d KILLS TO LEVEL UP" % (int(e.per) - k), their + 1]
	if int(m.get("up", -1)) == view.team:
		show_banner("LEVEL %d" % (lv + 1), wname, Color("f5c451"), 2.0)
		Sfx.play("tierup", -4.0)

func toast(t: String) -> void:
	toast_l.text = t
	if _toast_t <= 0.0 and not Motion.reduced():
		toast_l.position.y = 84.0
		Motion.tw(toast_l, "y").tween_property(toast_l, "position:y", 74.0, 0.2).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_CUBIC)
	_toast_t = 2.2

func chat(m: Dictionary) -> void:
	if VoiceChat.muted.has(int(m.get("from", -1))): return
	toast("%s: %s" % [m.get("name", ""), m.get("text", "")])

func blind(secs: float) -> void:
	if blind_rect == null:
		blind_rect = ColorRect.new()
		blind_rect.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		blind_rect.mouse_filter = Control.MOUSE_FILTER_IGNORE
		blind_rect.color = Color(1, 1, 1, 0)
		root.add_child(blind_rect)
	if secs > _blind_t: _blind_t = secs; _blind_full = secs
	Sfx.play("abil_flash", -2.0, 0.8)

## vista curta: tudo escurece menos um círculo pequeno no centro, durante secs (sai a desvanecer)
func nearsight(secs: float) -> void:
	if near_rect == null:
		var g := Gradient.new()
		g.set_color(0, Color(0.02, 0.0, 0.05, 0.0)); g.set_color(1, Color(0.02, 0.0, 0.05, 0.97))
		g.add_point(0.32, Color(0.02, 0.0, 0.05, 0.55))
		var gt := GradientTexture2D.new()
		gt.gradient = g; gt.fill = GradientTexture2D.FILL_RADIAL; gt.fill_from = Vector2(0.5, 0.5); gt.fill_to = Vector2(0.5, 0.0)
		gt.width = 256; gt.height = 256
		near_rect = TextureRect.new(); near_rect.texture = gt
		near_rect.stretch_mode = TextureRect.STRETCH_SCALE
		near_rect.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		near_rect.mouse_filter = Control.MOUSE_FILTER_IGNORE
		root.add_child(near_rect)
	_near_t = maxf(_near_t, secs); _near_full = _near_t
	near_rect.visible = true

func on_abil() -> void:
	if touch: touch.queue_redraw()

func kill_banner(n: int, enemies: int, hs: bool, col: Color, skin := "", streak := false) -> void:
	kills.show_kill(n, enemies, hs, col, skin, streak)

func hit_marker(head: bool, killed: bool, dmg: int) -> void:
	hitm.show_hit(head, killed, int(Settings.get_v("hit_marker", 1)))

func damage_from(apos: Vector3, dmg: int) -> void:
	dmg_ind.add(apos, dmg)
	dmg_vig.hit(dmg)

## explicação do dinheiro chegou (início da ronda): linha no HUD e no menu de compra
func on_earned() -> void:
	econ_l.items = econ_items(view.earned)
	econ_l.queue_redraw()
	if buy.visible: buy.refresh()

## cores do número e da barra da vida, como no Valorant Mobile (VOD 2953947011, 1:08:55–1:09:00):
## barra branca até 50, vermelha abaixo; o número fica branco até 30 e abaixo disso número e barra
## piscam juntos entre branco e vermelho uma vez por segundo
static func hp_colors(hp: int, t: float) -> Array:
	if hp > 50: return [UI.TEXT, UI.TEXT]
	if hp > 30: return [UI.TEXT, UI.ENEMY]
	if hp <= 0: return [UI.ENEMY, UI.ENEMY]
	var k := 0.5 + 0.5 * cos(TAU * t)     # 1 = vermelho, 0 = branco
	var c := UI.TEXT.lerp(UI.ENEMY, k)
	return [c, c]

## [[valor, texto], …] e o total, a partir do que o servidor mandou (Match.earnAdd). Vazio sem explicação.
static func econ_items(e) -> Array:
	if not (e is Dictionary): return []
	var out := []
	var nk := int(e.get("kills", 0))
	if nk > 0: out.append([int(e.get("kill", 0)), "%d× KILL" % nk if nk > 1 else "KILL"])
	if int(e.get("win", 0)) > 0: out.append([int(e.win), "ROUND WIN"])
	if int(e.get("loss", 0)) > 0: out.append([int(e.loss), "ROUND LOSS"])
	if int(e.get("streak", 0)) > 0: out.append([int(e.streak), "LOSS STREAK"])
	if int(e.get("save", 0)) > 0: out.append([int(e.save), "SURVIVED LOSS"])
	if int(e.get("plant", 0)) > 0: out.append([int(e.plant), "SPIKE PLANT"])
	if out.is_empty(): return []
	out.append([int(e.get("got", 0)), "="])
	return out

## câmara da morte: preto por cima do jogo (0 a 1; −1 limpa tudo)
func death_fade(a: float) -> void:
	if fade: fade.set_fade(a)

## cortina para o colega (0,3 s) na cor da equipa
func spec_wipe(col: Color) -> void:
	if fade: fade.wipe(col)

# ==================================================================== pequenos componentes desenhados
class ScoreBack extends Control:
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_IGNORE
	func _draw() -> void:
		# uma só draw call (antes: polígono + retângulos + linhas = 3)
		var t := Tris.new()
		var r := Rect2(Vector2(104, 0), Vector2(212, 52))
		t.poly(UI.chamfer_points(r, 10, [false, false, true, true]), Color(0.04, 0.05, 0.07, 0.72))
		t.rect(Rect2(104, 0, 64, 3), UI.ALLY)
		t.rect(Rect2(252, 0, 64, 3), UI.ENEMY)
		t.line(Vector2(168, 10), Vector2(168, 42), UI.LINE, 1.0)
		t.line(Vector2(252, 10), Vector2(252, 42), UI.LINE, 1.0)
		t.flush(self)

class ChamferPanel extends Control:
	var col := Color(0, 0, 0, 0.6)
	var flip := false
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_IGNORE
	func _draw() -> void:
		var corners := [true, false, true, false] if not flip else [false, true, false, true]
		draw_colored_polygon(UI.chamfer_points(Rect2(Vector2.ZERO, size), 12, corners), col)

## retratos dos agentes (cache) — usado no kill feed e no espectador
class AgentChip:
	static var _pt := {}
	static func portrait(key: String) -> Texture2D:
		if not _pt.has(key):
			var p := "res://assets/icons/portraits/%s.png" % key
			_pt[key] = load(p) if ResourceLoader.exists(p) else null
		return _pt[key]

## Retratos das duas equipas ao lado do placar, como nos táticos: cor do agente, retrato, barra de vida dos colegas,
## escuro e riscado quando morre. Desenhados por um só nó em 3 draw calls (fundos, retratos de um atlas, barras);
## antes eram 10 nós (~3 draw calls cada) refeitos de raiz a cada 0,5 s.
class TeamChips extends Control:
	const CHIP := Vector2(32, 34)
	const GAP := 3.0
	const ALLY_X1 := 96.0        # a fila dos colegas termina aqui (encostada ao placar)
	const ENEMY_X0 := 324.0
	const ROW_Y := 12.0
	var view: MatchView
	var rows: Array = []         # [[agente, vivo, colega, pid], ...] por ordem de pid
	var _key: Array = []
	var _t := 0.0
	static var _atlas: ImageTexture
	static var _cells := {}      # agente -> Rect2 no atlas (128 px + 2 px de margem repetida à volta)
	func _ready() -> void:
		mouse_filter = Control.MOUSE_FILTER_IGNORE
		if _atlas == null: _build_atlas()
	static func _build_atlas() -> void:
		var imgs := []
		for a in Data.agents:
			var t := AgentChip.portrait(str(a.key))
			if t == null: continue
			var im := t.get_image()
			if im == null: continue
			if im.is_compressed(): im.decompress()
			im.convert(Image.FORMAT_RGBA8)
			imgs.append([str(a.key), im])
		if imgs.is_empty(): return
		var cw := 0; var ch := 0
		for e in imgs: cw = maxi(cw, e[1].get_width()); ch = maxi(ch, e[1].get_height())
		var pad := 2
		var cols := mini(imgs.size(), 4)
		var nrows := ceili(imgs.size() / float(cols))
		var atlas := Image.create(cols * (cw + pad * 2), nrows * (ch + pad * 2), false, Image.FORMAT_RGBA8)
		for i in imgs.size():
			var im: Image = imgs[i][1]
			var o := Vector2i((i % cols) * (cw + pad * 2) + pad, (i / cols) * (ch + pad * 2) + pad)
			var w := im.get_width(); var h := im.get_height()
			atlas.blit_rect(im, Rect2i(0, 0, w, h), o)
			# margem: repete a orla (o filtro bilinear lê 1 texel ao lado, como o «clamp» da textura própria)
			for k in range(1, pad + 1):
				atlas.blit_rect(im, Rect2i(0, 0, w, 1), o + Vector2i(0, -k))
				atlas.blit_rect(im, Rect2i(0, h - 1, w, 1), o + Vector2i(0, h - 1 + k))
				atlas.blit_rect(im, Rect2i(0, 0, 1, h), o + Vector2i(-k, 0))
				atlas.blit_rect(im, Rect2i(w - 1, 0, 1, h), o + Vector2i(w - 1 + k, 0))
			atlas.fill_rect(Rect2i(o - Vector2i(pad, pad), Vector2i(pad, pad)), im.get_pixel(0, 0))
			atlas.fill_rect(Rect2i(o + Vector2i(w, -pad), Vector2i(pad, pad)), im.get_pixel(w - 1, 0))
			atlas.fill_rect(Rect2i(o + Vector2i(-pad, h), Vector2i(pad, pad)), im.get_pixel(0, h - 1))
			atlas.fill_rect(Rect2i(o + Vector2i(w, h), Vector2i(pad, pad)), im.get_pixel(w - 1, h - 1))
			_cells[imgs[i][0]] = Rect2(o, Vector2(w, h))
		_atlas = ImageTexture.create_from_image(atlas)
	## estado das filas (chamado de 0,5 em 0,5 s pelo HUD); só redesenha se mudou alguma coisa
	func refresh() -> void:
		if view == null: return
		var ids := view.roster.keys()
		ids.sort()
		# Deathmatch: eu à esquerda e o melhor dos outros à direita (os números do placar são os abates dos dois)
		if view.dm():
			var best := -1; var bk := -1
			for pid in ids:
				var k := int(view.roster[pid].get("k", 0))
				if int(pid) != view.me and k > bk: bk = k; best = int(pid)
			ids = [view.me] + ([best] if best >= 0 else [])
		rows.clear()
		for pid in ids:
			var r: Dictionary = view.roster.get(pid, {})
			var mate := int(r.get("team", 0)) == view.team if not view.dm() else int(pid) == view.me
			var alive := bool(r.get("alive", true))
			if pid == view.me: alive = view.alive
			elif view.remotes.has(pid): alive = view.remotes[pid].alive
			rows.append([str(r.get("agent", "")), alive, mate, int(pid)])
		_check()
	func _process(d: float) -> void:
		_t += d
		if _t > 0.25: _t = 0.0; _check()   # barras de vida dos colegas
	func _check() -> void:
		var k := []
		for r in rows: k.append([r[0], r[1], r[2], view.mate_hp(r[3]) if r[2] and r[1] else -2])
		k.append(view.team)
		if k != _key: _key = k; queue_redraw()
	## [retângulo do retrato, linha] pela ordem das filas (colegas encostados ao placar, inimigos a seguir)
	func _layout() -> Array:
		var out := []
		var na := 0; var ne := 0
		for r in rows: if r[2]: na += 1
		var xa := ALLY_X1 - (na * CHIP.x + maxf(0, na - 1) * GAP)
		for r in rows:
			var x: float
			if r[2]: x = xa; xa += CHIP.x + GAP
			else: x = ENEMY_X0 + ne * (CHIP.x + GAP); ne += 1
			out.append([Rect2(Vector2(x, ROW_Y), CHIP), r])
		return out
	func _draw() -> void:
		var lay := _layout()
		var t := Tris.new()
		# 1) fundos na cor do agente (morto: escuro e sem cor)
		for e in lay:
			var r: Array = e[1]
			var a: Dictionary = Data.agent_by_key.get(r[0], {})
			var alive: bool = r[1]
			var c: Color = Color(a.get("color", "#888888")) if alive else Color(0.25, 0.27, 0.3)
			var rr := Rect2(e[0].position + Vector2(1, 1), CHIP - Vector2(2, 2))
			t.poly(UI.chamfer_points(rr, 5, [true, false, true, false]), Color(c, 0.75 if alive else 0.45))
		t.flush(self)
		# 2) retratos (todos do mesmo atlas: um só lote); sem retrato, a inicial do agente
		for e in lay:
			var r: Array = e[1]
			var alive: bool = r[1]
			var rr := Rect2(e[0].position + Vector2(1, 1), CHIP - Vector2(2, 2))
			var dst := Rect2(rr.position + Vector2(1, 0), rr.size - Vector2(2, 3))
			var mod := Color(1, 1, 1) if alive else Color(0.35, 0.35, 0.38, 0.8)
			if _atlas and _cells.has(r[0]):
				draw_texture_rect_region(_atlas, dst, _cells[r[0]], mod)
			else:
				var tex := AgentChip.portrait(r[0])
				if tex: draw_texture_rect(tex, dst, false, mod)
				else:
					var a: Dictionary = Data.agent_by_key.get(r[0], {})
					draw_string(UI.font("display"), Vector2(rr.position.x - 1, rr.position.y + 22), str(a.get("name", "?")).substr(0, 1), HORIZONTAL_ALIGNMENT_CENTER, CHIP.x, 18, Color(0.05, 0.05, 0.06) if alive else Color(0.5, 0.5, 0.5))
		# 3) barras de vida dos colegas / traço da cor da equipa, risco de quem morreu
		for e in lay:
			var r: Array = e[1]
			var alive: bool = r[1]
			var rr := Rect2(e[0].position + Vector2(1, 1), CHIP - Vector2(2, 2))
			var col := UI.team_color(r[2])
			var hpv := view.mate_hp(r[3]) if view and r[2] and alive else -1
			if hpv >= 0:
				t.rect(Rect2(rr.position.x, rr.end.y - 3, rr.size.x, 3), Color(0, 0, 0, 0.6))
				t.rect(Rect2(rr.position.x, rr.end.y - 3, rr.size.x * clampf(hpv / 100.0, 0.0, 1.0), 3), Color(0.95, 0.97, 0.95) if hpv > 30 else UI.ENEMY)
			else: t.rect(Rect2(rr.position.x, rr.end.y - 2, rr.size.x, 2), col if alive else Color(0.3, 0.3, 0.3))
			if not alive:
				t.line(rr.position + Vector2(6, 6), rr.end - Vector2(6, 8), Color(1, 1, 1, 0.5), 2.0)
		t.flush(self)

## Kill feed pintado de uma vez (5 linhas em ~5 draw calls em vez de ~12 por linha): as linhas (KillRow) continuam a
## ser HBoxContainers com os mesmos nós, só para o layout ficar exatamente igual; os nós não desenham (texto com
## visible_characters = 0, retratos e ícones sem textura) e o KillFeed pinta tudo por camadas: fundos e marcas de
## tiro na cabeça (uma draw call), retratos e silhuetas das armas (atlas), textos (por fonte).
class KillFeed extends VBoxContainer:
	const Layers := preload("res://src/ui/layers.gd")
	var L := Layers.new()
	var _prev_y := {}   # y de cada linha no último layout (para as outras descerem suavemente quando entra uma nova)
	func _ready() -> void:
		sort_children.connect(_reflow)
		child_order_changed.connect(queue_redraw)
	## linhas que mudaram de sítio (entrou uma nova por cima) deslizam do sítio antigo para o novo em 200 ms
	func _reflow() -> void:
		var seen := {}
		for row in get_children():
			if not (row is KillRow): continue
			var id := row.get_instance_id()
			seen[id] = true
			if _prev_y.has(id) and not Motion.reduced():
				var dy: float = float(_prev_y[id]) - row.position.y + row.y_off
				if absf(dy) > 0.5:
					row.y_off = dy
					Motion.tw(row, "reflow").tween_property(row, "y_off", 0.0, 0.2).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_CUBIC)
			_prev_y[id] = row.position.y
		for id in _prev_y.keys(): if not seen.has(id): _prev_y.erase(id)
		queue_redraw()
	func _draw() -> void:
		L.clear()
		var texts := []
		for row in get_children():
			if not (row is KillRow) or row.is_queued_for_deletion(): continue
			var a: float = row.modulate.a * row.anim_a()
			if a <= 0.0: continue
			var rp: Vector2 = row.position + row.anim_off()
			L.offset = rp
			row.paint_bg(L, a)
			L.offset = Vector2.ZERO
			for c in row.get_children():
				var o: Vector2 = rp + c.position
				if c is HeadshotMark:
					var ht := UI.icon("headshot")
					if ht: L.texture_rect(ht, HeadshotMark.rect_in(o, c.size), Color(1, 1, 1, a))
				elif c is TextureRect and c.has_meta("tex"):
					var tex: Texture2D = c.get_meta("tex")
					var sz: Vector2 = c.size
					var ts := tex.get_size()
					var tw := ts.x * sz.y / ts.y
					var th := sz.y
					if tw > sz.x:
						tw = sz.x; th = ts.y * tw / ts.x
					var m: Color = c.modulate
					m.a *= a
					L.texture_rect(tex, Rect2(o + Vector2((sz.x - tw) / 2.0, (sz.y - th) / 2.0), Vector2(tw, th)), m)
				elif c is Label and c.has_meta("line"):
					var col: Color = c.get_theme_color("font_color")
					col.a *= a
					texts.append([c.get_meta("line"), o, col])
		L.flush(self)
		# textos com o mesmo desenho do Label (TextLine: a mesma moldagem e a linha de base no topo da caixa)
		for t in texts: (t[0] as TextLine).draw(get_canvas_item(), t[1], t[2])

class KillRow extends HBoxContainer:
	var t := 0.0
	var y_off := 0.0        # descida suave quando entra uma linha nova por cima
	const IN_T := 0.26      # entrada: desliza da direita e aparece (ease-out cúbica)
	const OUT_T := 0.45     # saída ao fim de 6 s: desliza para a direita e desvanece (ease-in)
	var mine := false
	var died := false
	var kcol := Color.TRANSPARENT     # cor da equipa de quem matou (metade esquerda) e de quem morreu (direita)
	var vcol := Color.TRANSPARENT
	var mid: Control                  # o ícone da arma: a fronteira entre as duas metades
	func _portrait(v: MatchView, pid: int, col: Color) -> Control:
		var key := str(v.roster.get(pid, {}).get("agent", ""))
		var tr := TextureRect.new()
		var tex := AgentChip.portrait(key)
		tr.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		tr.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		tr.custom_minimum_size = Vector2(30, 30)
		if tex: tr.set_meta("tex", tex)    # pintado pelo KillFeed
		tr.modulate = Color.WHITE if tex else Color(col, 0.0)
		return tr
	## o texto fica no nó (mede o layout) mas é o KillFeed que o desenha
	func _quiet(l: Label) -> Label:
		var tl := TextLine.new()
		tl.add_string(l.text, l.get_theme_font("font"), l.get_theme_font_size("font_size"))
		l.set_meta("line", tl)
		l.visible_characters_behavior = TextServer.VC_CHARS_AFTER_SHAPING   # mede o texto todo, não desenha nada
		l.visible_characters = 0
		return l
	func setup(v: MatchView, m: Dictionary) -> void:
		alignment = BoxContainer.ALIGNMENT_END
		add_theme_constant_override("separation", 8)
		mouse_filter = Control.MOUSE_FILTER_IGNORE
		var k := int(m.k)
		var vv := int(m.v)
		kcol = UI.team_color(v.is_mate(k) or k == v.me) if k > 0 else Color(0.5, 0.5, 0.5)
		vcol = UI.team_color(v.is_mate(vv) or vv == v.me)
		if k > 0:
			add_child(_portrait(v, k, kcol))
			var kn := UI.label(str(v.roster.get(k, {}).get("name", "?")), "bold", 19, UI.TEXT)
			add_child(_quiet(kn))
		var wid := int(m.wid)
		if wid == 255:
			mid = _quiet(UI.caps("ability", 16, UI.TEXT))
			add_child(mid)
		elif wid >= 0:
			var ic := TextureRect.new()
			var wt := Icons.get_icon(Data.weapon(wid).key)
			if wt: ic.set_meta("tex", wt)
			ic.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
			ic.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
			ic.custom_minimum_size = Vector2(72, 28)
			add_child(ic)
			mid = ic
		else:
			mid = _quiet(UI.caps("spike", 16, UI.TEXT))
			add_child(mid)
		if m.get("hs", false):   # tiro na cabeça: marca própria a seguir à arma (cabeça com a mira em cima)
			var hs := HeadshotMark.new()
			hs.custom_minimum_size = Vector2(24, 28)
			add_child(hs)
		var vn := UI.label(str(v.roster.get(vv, {}).get("name", "?")), "bold", 19, UI.TEXT)
		add_child(_quiet(vn))
		add_child(_portrait(v, vv, vcol))
		# as minhas kills com contorno dourado, a minha morte com contorno vermelho
		mine = k == v.me and vv != v.me
		died = vv == v.me
	func _ready() -> void:
		# a fronteira depende da posição do ícone, que só existe depois do layout
		sort_children.connect(func(): if get_parent(): get_parent().queue_redraw())
	## deslocamento da animação (entrada da direita, saída para a direita) e o y da descida
	func anim_off() -> Vector2:
		var x := 0.0
		if not Motion.reduced():
			if t < IN_T: x = 56.0 * pow(1.0 - t / IN_T, 3.0)
			elif t > 6.0: x = 40.0 * pow(clampf((t - 6.0) / OUT_T, 0.0, 1.0), 2.0)
		return Vector2(x, y_off)
	func anim_a() -> float:
		if t < IN_T: return 1.0 - pow(1.0 - t / IN_T, 2.0)
		if t > 6.0: return 1.0 - clampf((t - 6.0) / OUT_T, 0.0, 1.0)
		return 1.0
	func _process(d: float) -> void:
		t += d
		# só pede para redesenhar enquanto mexe (entrada, descida, saída); parado não custa nada
		if (t < IN_T + 0.05 or t > 6.0 or y_off != 0.0) and get_parent(): get_parent().queue_redraw()
		if t > 6.0 + OUT_T + 0.05: queue_free()
	## fundo da linha (pintado pelo KillFeed)
	func paint_bg(L, al: float) -> void:
		# o fundo abraça o conteúdo (a linha estica a toda a largura do feed, alinhada à direita)
		var x0 := 0.0
		if get_child_count() > 0: x0 = (get_child(0) as Control).position.x
		var r := Rect2(Vector2(x0 - 8, -2), Vector2(size.x - x0 + 14, size.y + 4))
		# duas metades com a cor de cada equipa, separadas a meio do ícone da arma (escuras, o texto lê-se por cima)
		var sx := r.position.x + r.size.x * 0.5
		if mid and is_instance_valid(mid): sx = mid.position.x + mid.size.x * 0.5
		# fundo mais escuro (era 0,62 e a cor da equipa 0,32): sobre um céu claro o nome a branco ficava a 3,2:1; agora 5,1:1 no pior caso
		var dark := Color(0.04, 0.05, 0.07, 0.8 * al)
		L.rect(r, dark)
		L.rect(Rect2(r.position, Vector2(sx - r.position.x, r.size.y)), Color(kcol, 0.28 * al))
		L.rect(Rect2(Vector2(sx, r.position.y), Vector2(r.end.x - sx, r.size.y)), Color(vcol, 0.28 * al))
		if mine: L.rect(r, Color(Color("f5c451"), al), false, 2.0)
		elif died: L.rect(r, Color(0.95, 0.25, 0.28, al), false, 2.0)

## dano: vermelho nas 4 margens do ecrã, mais forte nos cantos, que acende ao levar um tiro e apaga em ~0,5 s
## (mais forte com mais dano); com pouca vida fica um vermelho leve e a pulsar nas margens
class DamageVignette extends Control:
	var hud: Hud
	var a := 0.0
	var t := 0.0
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_IGNORE
	func hit(dmg: int) -> void:
		# mais leve e mais curto do que antes: no Valorant Mobile o que diz o dano é a seta e a vida (sem vermelho nas margens);
		# fica um toque vermelho curto nas 4 margens (pedido do Dinis, 10/12)
		a = clampf(maxf(a, 0.0) + 0.16 + dmg / 220.0, 0.0, 0.5)
	var _drawn := false
	func _process(d: float) -> void:
		t += d
		a = move_toward(a, 0.0, d * 2.2)
		# só redesenha enquanto há vermelho (ou para o apagar): sem dano nem pouca vida, nada a fazer
		var on := maxf(a, _low()) > 0.005
		if on or _drawn: queue_redraw()
		_drawn = on
	func _low() -> float:
		if hud == null or hud.view == null or not hud.view.alive: return 0.0
		var hp := int(hud.view.hp)
		return clampf((35.0 - hp) / 35.0, 0.0, 1.0) * (0.16 + 0.07 * sin(t * 5.0))
	func _draw() -> void:
		var k := maxf(a, _low())
		if k <= 0.005: return
		var w := size.x; var h := size.y
		var b := minf(w, h) * 0.2       # largura da margem vermelha
		var red := Color(0.85, 0.05, 0.08, k)
		var clear := Color(0.85, 0.05, 0.08, 0.0)
		# 4 trapézios (de fora para dentro) com o vermelho a desaparecer para o centro; os cantos somam-se e ficam mais fortes
		var t := Tris.new()    # os 4 numa só draw call (eram 4)
		for q in [[Vector2(0, 0), Vector2(w, 0), Vector2(w - b, b), Vector2(b, b)],
				[Vector2(w, h), Vector2(0, h), Vector2(b, h - b), Vector2(w - b, h - b)],
				[Vector2(0, h), Vector2(0, 0), Vector2(b, b), Vector2(b, h - b)],
				[Vector2(w, 0), Vector2(w, h), Vector2(w - b, h - b), Vector2(w - b, b)]]:
			t.quad(q[0], q[1], q[2], q[3], red, red, clear, clear)
		t.flush(self)

## marca de tiro na cabeça do kill feed: cabeça e ombros com um anel de mira (arte gerada, assets/icons/ui/headshot.png)
class HeadshotMark extends Control:
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_IGNORE
	func _draw() -> void:
		if get_parent() is KillRow: return    # pintada pelo KillFeed
		var ht := UI.icon("headshot")
		if ht: draw_texture_rect(ht, rect_in(Vector2.ZERO, size), false)
	## quadrado centrado na caixa (deslocada de o)
	static func rect_in(o: Vector2, sz: Vector2) -> Rect2:
		var d := minf(sz.x, sz.y) + 2.0
		return Rect2(o + (sz - Vector2(d, d)) / 2.0, Vector2(d, d))

## Marcador de acerto (Definições › Hit marker): 0 desligado, 1 subtil (mais pequeno e rápido, ~0,12 s), 2 completo
class HitMarker extends Control:
	var t := 0.0
	var t0 := 0.22
	var head := false
	var kill := false
	var mode := 2
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_IGNORE
	func show_hit(h: bool, k: bool, m := 2) -> void:
		mode = m
		if mode <= 0: return
		if mode == 1: t0 = 0.12 if not k else 0.22
		else: t0 = 0.22 if not k else 0.4
		t = t0
		head = h; kill = k
		queue_redraw()
	func _process(d: float) -> void:
		if t > 0.0:
			t -= d
			queue_redraw()
	func _draw() -> void:
		if t <= 0.0: return
		var c := UI.ENEMY if kill else (UI.GOLD if head else Color(1, 1, 1))
		var u := 1.0 - t / t0                       # 0 no acerto, 1 no fim
		var a: float
		var b: float
		var wdt: float
		if mode == 1:
			c.a = clampf((1.0 - u) * 2.2, 0.0, 0.9)
			a = 6.5 + u * 1.5
			b = a + (7.0 if kill else 4.5)
			wdt = 1.6
		else:
			c.a = clampf(t * 5.0, 0.0, 1.0)
			a = 9.0 + (1.0 - t) * 2.0
			b = a + (9.0 if kill else 6.0)
			wdt = 2.0
		for s in [Vector2(1, 1), Vector2(-1, 1), Vector2(1, -1), Vector2(-1, -1)]:
			draw_line(s * a * 0.7, s * b * 0.7, Color(0, 0, 0, c.a * 0.5), wdt + 2.0)
			draw_line(s * a * 0.7, s * b * 0.7, c, wdt)

## Nomes dos colegas em 2D por cima do fumo (os inimigos nunca aparecem aqui)
class Nameplates extends Control:
	var view: MatchView
	var hud: Hud
	var font: Font = UI.font("bold")
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_IGNORE
	func _process(_d: float) -> void: queue_redraw()
	func _draw() -> void:
		if view == null or view.cam == null or (hud != null and hud.is_blind()): return
		# do mais perto para o mais longe; um nome que tapava outro sobe por cima dele (colegas lado a lado)
		var items := []
		for pid in view.remotes:
			var rp: RemotePlayer = view.remotes[pid]
			if rp == null or not rp.mate or not rp.alive or not rp.visible: continue
			var wp: Vector3 = rp.global_position + Vector3(0, 2.15, 0)
			if view.cam.is_position_behind(wp): continue
			var spp := view.cam.unproject_position(wp)
			if not Hud.on_screen(spp, size): continue
			items.append([view.cam.global_position.distance_to(wp), pid, spp])
		items.sort_custom(func(a, b): return a[0] < b[0])
		var buy: bool = view.phase == "buy"
		var hh := 64.0 if buy else 26.0   # altura do nome (+ etiqueta da compra)
		var placed: Array[Rect2] = []
		# por lotes: contornos de todos os nomes, depois os nomes, depois as etiquetas da compra (fundos, textos, ícones);
		# os nomes nunca se tapam (sobem uns por cima dos outros), por isso fica igual com menos draw calls
		var names := []
		_tags.clear(); _tag_txt.clear(); _tag_ico.clear()
		for it in items:
			var pid: int = it[1]
			var rp: RemotePlayer = view.remotes[pid]
			var sp: Vector2 = it[2]
			var box := Rect2(sp.x - 90.0, sp.y - 22.0, 180.0, hh)
			for _i in 6:
				var hit := false
				for q in placed:
					if q.intersects(box):
						box.position.y = q.position.y - hh - 2.0; hit = true
				if not hit: break
			sp.y = box.position.y + 22.0
			placed.append(box)
			var w := font.get_string_size(rp.tag.text, HORIZONTAL_ALIGNMENT_LEFT, -1, 22).x
			names.append([sp - Vector2(w * 0.5, 0), rp.tag.text])
			if buy: _loadout_tag(pid, sp)
		for n in names: draw_string_outline(font, n[0], n[1], HORIZONTAL_ALIGNMENT_LEFT, -1, 22, 6, Color(0, 0, 0, 0.6))
		for n in names: draw_string(font, n[0], n[1], HORIZONTAL_ALIGNMENT_LEFT, -1, 22, UI.ALLY)
		_tags.flush(self)
		for e in _tag_txt: draw_string(e[0], e[1], e[2], HORIZONTAL_ALIGNMENT_LEFT, -1, 17, UI.GOLD)
		for e in _tag_ico: draw_texture_rect(e[0], e[1], false, Color(1, 1, 1, 0.9))

	var _tags := Tris.new()
	var _tag_txt := []
	var _tag_ico := []

	## fase de compra (como no Valorant): por cima de cada colega, os créditos, o escudo e a arma que comprou
	func _loadout_tag(pid: int, sp: Vector2) -> void:
		var m := {}
		for q in view.econ.get("mates", []):
			if int(q.get("pid", -1)) == pid: m = q
		if m.is_empty(): return
		var cf := UI.font("cond")
		var cr := "\uE001 " + UI.money(int(m.get("credits", 0)))
		var gun: Texture2D = null
		var inv: Array = m.get("inv", [])
		for slot in [0, 1]:   # arma principal; se não tiver, a pistola
			if gun == null and slot < inv.size() and int(inv[slot]) > 0 and int(inv[slot]) < Data.weapons.size():
				var tx := Icons.get_icon(str(Data.weapons[int(inv[slot])].key))
				if tx != null and tx.get_width() > 0: gun = tx
		var sh: Texture2D = UI.icon("checked-shield") if int(m.get("armor", 0)) > 0 else null
		var cw := cf.get_string_size(cr, HORIZONTAL_ALIGNMENT_LEFT, -1, 17).x
		var gw := 64.0 if gun else 0.0
		var w := 10.0 + cw + (24.0 if sh else 0.0) + (gw + 8.0 if gun else 0.0) + 10.0
		var r := Rect2(sp + Vector2(-w * 0.5, 8), Vector2(w, 26))
		_tags.rect(r, Color(0.05, 0.06, 0.08, 0.72))
		_tags.rect(Rect2(r.position, Vector2(2, r.size.y)), UI.ALLY)
		var x := r.position.x + 10.0
		_tag_txt.append([cf, Vector2(x, r.position.y + 19), cr])
		x += cw + 6.0
		if sh:
			_tag_ico.append([sh, Rect2(x, r.position.y + 4, 18, 18)]); x += 24.0
		if gun:
			var gh := 18.0
			var ww := minf(gw, gh * gun.get_width() / maxf(1.0, gun.get_height()))
			_tag_ico.append([gun, Rect2(x, r.position.y + 4, ww, gh)])

## Dano recebido: arco vermelho perto do centro a apontar para quem disparou e, como no Valorant, um brilho vermelho na
## margem do ecrã desse lado (à esquerda, à direita, em cima = à frente, em baixo = atrás); mais forte com mais dano.
class DamageIndicator extends Control:
	var view: MatchView
	var hits: Array = []
	static var _glow: GradientTexture2D
	func _ready() -> void:
		mouse_filter = Control.MOUSE_FILTER_IGNORE
		if _glow == null:
			var g := Gradient.new()
			g.offsets = PackedFloat32Array([0.0, 0.35, 0.7, 1.0])
			g.colors = PackedColorArray([Color(0.9, 0.04, 0.06, 0.75), Color(0.85, 0.03, 0.05, 0.45), Color(0.8, 0.0, 0.03, 0.12), Color(0.8, 0.0, 0.0, 0.0)])
			_glow = GradientTexture2D.new()
			_glow.gradient = g; _glow.fill = GradientTexture2D.FILL_RADIAL
			_glow.fill_from = Vector2(0.5, 0.5); _glow.fill_to = Vector2(1.0, 0.5)
			_glow.width = 128; _glow.height = 128
	const ARC_LIFE := 1.0
	func add(p: Vector3, dmg := 30) -> void:
		hits.append([p, ARC_LIFE, dmg])
	## ponto da margem do ecrã na direção `ang` (0 = em cima, a rodar no sentido dos ponteiros) e se é uma margem lateral
	static func edge_point(sz: Vector2, ang: float) -> Array:
		var c := sz / 2.0
		var v := Vector2(sin(ang), -cos(ang))
		var tx := c.x / maxf(absf(v.x), 1e-4)
		var ty := c.y / maxf(absf(v.y), 1e-4)
		return [c + v * minf(tx, ty), tx < ty]
	func _draw_glow(ang: float, a: float, dmg: int) -> void:
		var ep: Array = edge_point(size, ang)
		var p: Vector2 = ep[0]
		var R := minf(size.x, size.y) * (0.42 + 0.18 * clampf(dmg / 80.0, 0.0, 1.0))
		var half := Vector2(R * 0.75, R * 1.5) if ep[1] else Vector2(R * 1.5, R * 0.75)
		draw_texture_rect(_glow, Rect2(p - half, half * 2.0), false, Color(1, 1, 1, a))
	var hold := false   # testes: a seta fica parada a meio (o llvmpipe corre a 1–6 FPS)
	var _had := false
	func _process(d: float) -> void:
		if hits.is_empty() and not _had: return    # nada a mostrar: nem filtro nem redesenho (era a cada frame)
		for h in hits: h[1] = maxf(h[1] - d, 0.7) if hold else h[1] - d
		hits = hits.filter(func(h): return h[1] > 0.0)
		_had = not hits.is_empty()
		queue_redraw()
	## seta de dano como no Valorant Mobile (VOD 2953947011, 1:06:15 e 1:06:16): arco fino âmbar num anel à volta da mira,
	## com um dente no meio a apontar para fora (para quem disparou); entra em 0,06 s, fica ~0,6 s e desvanece até 1,0 s
	const ARC_COL := Color(1.0, 0.66, 0.2)
	static func arc_alpha(life: float) -> float:
		var age := ARC_LIFE - life
		if age < 0.06: return age / 0.06
		return clampf(life / 0.4, 0.0, 1.0)
	func _draw() -> void:
		if view == null or view.cam == null: return
		if hits.is_empty(): return
		var c := size / 2.0
		# brilhos primeiro (a mesma textura: um lote) e depois os arcos (um lote); ficam em zonas diferentes do ecrã
		var t := Tris.new()
		for h in hits:
			var to: Vector3 = h[0] - view.cam.global_position
			var ang := atan2(to.x, -to.z) + view.yaw
			_draw_glow(ang, clampf(h[1] / 0.9, 0.0, 1.0) * clampf(0.55 + float(h[2]) / 90.0, 0.55, 1.0), int(h[2]))
			var a := arc_alpha(h[1])
			var r := minf(size.x, size.y) * 0.25
			var half := 0.26 + 0.08 * clampf(float(h[2]) / 80.0, 0.0, 1.0)   # mais dano, arco mais largo
			var pts := PackedVector2Array()
			for k in 17:
				var u := ang - half + 2.0 * half * k / 16.0
				pts.append(c + Vector2(sin(u), -cos(u)) * r)
			var dirv := Vector2(sin(ang), -cos(ang))
			var side := Vector2(-dirv.y, dirv.x)
			var tip := c + dirv * (r + 11.0)
			var tri := PackedVector2Array([c + dirv * (r - 1.0) + side * 9.0, tip, c + dirv * (r - 1.0) - side * 9.0])
			t.polyline(pts, Color(0, 0, 0, 0.35 * a), 6.0, true)
			t.polyline(pts, Color(ARC_COL, 0.95 * a), 3.0, true)
			t.tri(tri[0], tri[1], tri[2], Color(ARC_COL, 0.95 * a))
		t.flush(self)

## letras dos sites no mundo, como no Valorant Mobile (VOD 2953947011, 1:03:30 «B 36 m» na compra, 1:06:20 «C 22 m» na ronda):
## letra pequena num anel, sempre por cima de tudo; só o site mais perto mostra a distância em metros por baixo
class SiteMarks extends Control:
	var view: MatchView
	var hud: Hud
	var font: Font = UI.font("display")
	var font2: Font = UI.font("bold")
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_IGNORE
	func _process(_d: float) -> void: queue_redraw()
	## [[letra, centro no chão (Vector3), distância em m]] do mais perto para o mais longe
	static func site_list(sites: Dictionary, me: Vector3) -> Array:
		var out := []
		for k in sites:
			var r: Array = sites[k]
			var p := Vector3((float(r[0]) + float(r[2])) / 2.0, 0.0, (float(r[1]) + float(r[3])) / 2.0)
			out.append([str(k), p, Vector2(p.x - me.x, p.z - me.z).length()])
		out.sort_custom(func(a, b): return a[2] < b[2])
		return out
	func _draw() -> void:
		if view == null or view.cam == null or not view.alive or not view.started: return
		if view.phase not in ["buy", "live", "planted"] or (hud != null and hud.is_blind()): return
		if not Settings.get_v("site_marks", true): return
		var lst := site_list(Data.map.meta.get("sites", {}), view.cur_pos)
		for i in lst.size():
			var it: Array = lst[i]
			if float(it[2]) < 7.0: continue      # já lá estou: a letra no chão chega
			var wp: Vector3 = it[1] + Vector3(0, 1.4, 0)
			if view.cam.is_position_behind(wp): continue
			var sp := view.cam.unproject_position(wp)
			if not Rect2(Vector2(20, 20), size - Vector2(40, 40)).has_point(sp): continue
			var a := 0.75
			draw_circle(sp, 13.0, Color(0, 0, 0, 0.28))
			draw_arc(sp, 13.0, 0.0, TAU, 32, Color(1, 1, 1, 0.55 * a), 1.5, true)
			var lw := font.get_string_size(str(it[0]), HORIZONTAL_ALIGNMENT_LEFT, -1, 17).x
			draw_string(font, sp + Vector2(-lw / 2.0, 6.5), str(it[0]), HORIZONTAL_ALIGNMENT_LEFT, -1, 17, Color(1, 1, 1, a))
			if i == 0:
				var dt := "%d m" % int(round(float(it[2])))
				var dw := font2.get_string_size(dt, HORIZONTAL_ALIGNMENT_LEFT, -1, 16).x
				var at := sp + Vector2(-dw / 2.0, 34)
				draw_string_outline(font2, at, dt, HORIZONTAL_ALIGNMENT_LEFT, -1, 16, 4, Color(0, 0, 0, 0.5))
				draw_string(font2, at, dt, HORIZONTAL_ALIGNMENT_LEFT, -1, 16, Color(1, 1, 1, 0.85))

## inimigos revelados por habilidades: símbolo de inimigo (ping_enemy, arte gerada) a vermelho por cima da cabeça, através das paredes
class RevealMarks extends Control:
	var view
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_IGNORE
	func _draw() -> void:
		if view == null or view.cam == null: return
		for pid in view.revealed:
			if not view.revealed[pid] or view.is_mate(pid) or not view.remotes.has(pid): continue
			var rp = view.remotes[pid]
			var wp: Vector3 = rp.global_position + Vector3(0, 2.05, 0)
			if view.cam.is_position_behind(wp): continue
			var sp: Vector2 = view.cam.unproject_position(wp)
			if not Hud.on_screen(sp, size): continue   # ponto quase no plano da câmara: projeção infinita/NaN
			var s := 9.0 + 3.0 * absf(sin(Time.get_ticks_msec() / 160.0))
			UI.draw_icon_at(self, "ping_enemy", sp, s * 2.6, Color(UI.ENEMY.lerp(Color.WHITE, 0.15), 0.95))


class VotePanel extends PanelContainer:
	var me := 0
	var kind := ""        # "" desistir, "draw" empate no prolongamento
	var info: Label
	var row: HBoxContainer
	var _left := 15.0
	func _ready() -> void:
		var sb := UI.box(Color(0.03, 0.04, 0.06, 0.9), Color(UI.ENEMY, 0.6), 1)
		sb.content_margin_left = 14; sb.content_margin_right = 14; sb.content_margin_top = 10; sb.content_margin_bottom = 10
		add_theme_stylebox_override("panel", sb)
		var col := VBoxContainer.new()
		col.add_theme_constant_override("separation", 8)
		add_child(col)
		col.add_child(UI.label("END IN A DRAW?" if kind == "draw" else "SURRENDER?", "cond", 22, UI.TEXT))
		info = UI.label("", "cond", 16, UI.TEXT2)
		col.add_child(info)
		row = HBoxContainer.new()
		row.add_theme_constant_override("separation", 8)
		col.add_child(row)
		row.add_child(W.btn("YES", Vector2(110, 48), true, func(): _send(true)))
		row.add_child(W.btn("NO", Vector2(110, 48), false, func(): _send(false)))
		# ao centro, por baixo do marcador: é a zona sem botões em todas as proporções
		await get_tree().process_frame
		position = Vector2(round((get_viewport_rect().size.x - size.x) / 2.0), 112)
	func _send(yes: bool) -> void:
		Net.send_json({"t": "draw" if kind == "draw" else "ff", "yes": yes})
		row.visible = false
		Sfx.play("tap", -10.0)
	func set_state(m: Dictionary) -> void:
		_left = float(m.get("left", 15))
		var mine: bool = (m.get("voted", []) as Array).has(me)
		row.visible = not mine
		info.text = "%d of %d said yes · need %d · %ds" % [int(m.yes), int(m.total), int(m.need), int(ceil(_left))]
		info.set_meta("base", "%d of %d said yes · need %d" % [int(m.yes), int(m.total), int(m.need)])
	func _process(d: float) -> void:
		_left = maxf(0.0, _left - d)
		if info.has_meta("base"): info.text = "%s · %ds" % [info.get_meta("base"), int(ceil(_left))]

## Linha da explicação do dinheiro: «+400 2× KILL · +1,900 ROUND LOSS · +500 LOSS STREAK  = +2,800», centrada.
## items = Hud.econ_items(...). Usada no HUD (fase de compra) e no menu de compra.
class EconLine extends Control:
	var items: Array = []
	var fsize := 17
	var center := true
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_IGNORE
	func _parts() -> Array:
		var out := []   # [texto, cor, fonte]
		for i in items.size():
			var it: Array = items[i]
			if str(it[1]) == "=":
				out.append(["   =  +" + UI.money(int(it[0])), UI.GOLD, "display"])
				continue
			if i > 0: out.append(["  ·  ", UI.TEXT3, "cond"])
			out.append(["+" + UI.money(int(it[0])) + " ", UI.GOLD, "cond"])
			out.append([str(it[1]), UI.TEXT, "cond"])
		return out
	func _draw() -> void:
		if items.is_empty(): return
		var parts := _parts()
		var w := 0.0
		for p in parts: w += UI.font(p[2]).get_string_size(p[0], HORIZONTAL_ALIGNMENT_LEFT, -1, fsize).x
		var x := (size.x - w) * 0.5 if center else 0.0
		var y := size.y * 0.5 + fsize * 0.36
		draw_rect(Rect2(x - 12, 0, w + 24, size.y), Color(0.03, 0.04, 0.06, 0.62))
		draw_rect(Rect2(x - 12, 0, 2, size.y), UI.GOLD)
		for p in parts:
			var f: Font = UI.font(p[2])
			draw_string(f, Vector2(x, y), p[0], HORIZONTAL_ALIGNMENT_LEFT, -1, fsize, p[1])
			x += f.get_string_size(p[0], HORIZONTAL_ALIGNMENT_LEFT, -1, fsize).x

## Ecrã a escurecer no fim da câmara da morte e a cortina (0,3 s) que abre para o colega: preto a sair para a direita
## com uma faixa inclinada na cor da equipa e o T do TURF no meio.
class ScreenFade extends Control:
	var a := 0.0
	var wipe_t := -1.0
	var col := UI.ALLY
	const WIPE_S := 0.3
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_IGNORE
	func set_fade(v: float) -> void:
		if v < 0.0:
			a = 0.0
			if wipe_t < 0.0: queue_redraw()
			return
		a = v
		queue_redraw()
	func wipe(c: Color) -> void:
		col = c
		wipe_t = 0.0
		a = 0.0
		queue_redraw()
	func _process(d: float) -> void:
		if wipe_t >= 0.0:
			wipe_t += d
			if wipe_t > WIPE_S: wipe_t = -1.0
			queue_redraw()
	func _draw() -> void:
		if wipe_t >= 0.0:
			var u := wipe_t / WIPE_S
			u = u * u * (3.0 - 2.0 * u)
			var sk := size.y * 0.18                     # inclinação da cortina
			var x := -sk + (size.x + sk * 2.0) * u      # aresta da frente
			var band := size.x * 0.05
			# preto à direita da aresta
			if x + band < size.x + sk - 1.0:
				draw_colored_polygon(PackedVector2Array([Vector2(x + band, 0), Vector2(size.x + sk, 0), Vector2(size.x + sk, size.y), Vector2(x + band - sk, size.y)]), Color(0.01, 0.012, 0.016, 1.0))
			# faixa da equipa
			draw_colored_polygon(PackedVector2Array([Vector2(x, 0), Vector2(x + band, 0), Vector2(x + band - sk, size.y), Vector2(x - sk, size.y)]), col)
			draw_colored_polygon(PackedVector2Array([Vector2(x - band * 0.5, 0), Vector2(x - band * 0.3, 0), Vector2(x - band * 0.3 - sk, size.y), Vector2(x - band * 0.5 - sk, size.y)]), Color(col, 0.5))
			# a marca TURF no preto, enquanto houver preto ao meio
			var f := UI.font("display")
			var fs := int(minf(size.x, size.y) * 0.11)
			var tw := f.get_string_size("TURF", HORIZONTAL_ALIGNMENT_LEFT, -1, fs).x
			if x + band - sk * 0.5 < size.x * 0.5 - tw * 0.5:
				draw_string(f, Vector2(size.x * 0.5 - tw * 0.5, size.y * 0.5 + fs * 0.36), "TURF", HORIZONTAL_ALIGNMENT_LEFT, -1, fs, Color(col, 0.9))
			return
		if a > 0.0: draw_rect(Rect2(Vector2.ZERO, size), Color(0, 0, 0, a))

## Colegas mortos nesta ronda: ícone no sítio onde caíram (visível através das paredes, só para a equipa), como no
## Valorant mas com arte nossa: retrato do agente (assets/icons/portraits) escurecido e avermelhado, dentro da moldura
## de metal level_1 tingida de vermelho. Quando o colega fica fora do ecrã (ou atrás da câmara), o ícone encosta à
## margem do ecrã com a distância em metros, para se saber para onde ir.
class DeathMarks extends Control:
	var view
	var hud
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_IGNORE
	func _process(d: float) -> void:
		if view == null: return
		for m in view.death_marks: m.t = float(m.t) + d
		if not view.death_marks.is_empty(): queue_redraw()
		elif get_meta("drawn", false): set_meta("drawn", false); queue_redraw()
	func _draw() -> void:
		if view == null or view.cam == null or view.death_marks.is_empty(): return
		if hud != null and hud.is_blind(): return
		set_meta("drawn", true)
		var cam: Camera3D = view.cam
		var margin := 40.0
		for m in view.death_marks:
			var wp: Vector3 = (m.pos as Vector3) + Vector3(0, 2.0, 0)   # por cima da cabeça do colega caído
			var behind := cam.is_position_behind(wp)
			var sp: Vector2 = cam.unproject_position(wp) if not behind else size * 0.5
			if not behind and not sp.is_finite(): continue   # ponto quase no plano da câmara: projeção infinita/NaN
			var dist: float = cam.global_position.distance_to(m.pos as Vector3)
			var k := clampf(float(m.t) / 0.25, 0.0, 1.0)
			k = 1.0 + 0.35 * (1.0 - k) * (1.0 - k) - 0.35 * (1.0 - k)   # pequeno salto ao aparecer
			# pulsação lenta e discreta (sem brilho): o ícone respira entre 92% e 100%
			var pulse := 0.96 + 0.04 * sin(float(m.t) * 3.2)
			var agent := str(view.roster.get(int(m.pid), {}).get("agent", ""))
			var inside := not behind and sp.x >= margin and sp.y >= margin and sp.x <= size.x - margin and sp.y <= size.y - margin
			if inside:
				var s := clampf(46.0 - dist * 0.35, 30.0, 46.0) * k * pulse
				var al := clampf(float(m.t) / 0.2, 0.0, 1.0) * clampf(1.15 - dist / 60.0, 0.55, 1.0)
				draw_mark(self, sp, s, agent, al)
				continue
			# fora do ecrã: direção no espaço da câmara (vale também atrás), encostada à margem
			var lp: Vector3 = cam.global_transform.affine_inverse() * wp
			var dir := Vector2(lp.x, -lp.y)
			if dir.length() < 0.001: dir = Vector2(0, 1)
			dir = dir.normalized()
			var half := size * 0.5 - Vector2(margin, margin + 8.0)
			var tx := half.x / maxf(absf(dir.x), 0.0001)
			var ty := half.y / maxf(absf(dir.y), 0.0001)
			var ep := size * 0.5 + dir * minf(tx, ty)
			var al2 := clampf(float(m.t) / 0.2, 0.0, 1.0) * 0.9
			var s2 := 34.0 * k * pulse
			draw_mark(self, ep, s2, agent, al2)
			var f := UI.font("display")
			var txt := "%d m" % int(roundf(dist))
			var tp := ep + Vector2(-30, s2 * 0.5 + 14.0)
			if ep.y > size.y * 0.5 and ep.y > size.y - margin - 20.0: tp.y = ep.y - s2 * 0.5 - 5.0
			draw_string_outline(f, tp, txt, HORIZONTAL_ALIGNMENT_CENTER, 60, 14, 4, Color(0, 0, 0, 0.8 * al2))
			draw_string(f, tp, txt, HORIZONTAL_ALIGNMENT_CENTER, 60, 14, Color(0.96, 0.9, 0.88, al2))

	static var _frame: Texture2D
	## Ícone de colega caído centrado em c, com lado s. Usado no HUD e (mais pequeno) no minimapa.
	static func draw_mark(ci: CanvasItem, c: Vector2, s: float, agent: String, al := 1.0) -> void:
		if _frame == null: _frame = load("res://assets/icons/ui/level_1.png")
		var box := Rect2(c - Vector2(s, s) * 0.5, Vector2(s, s))
		# abertura interior da moldura (~62% do lado)
		var inner := s * 0.64
		var ib := Rect2(c - Vector2(inner, inner) * 0.5, Vector2(inner, inner))
		ci.draw_rect(ib, Color(0.07, 0.06, 0.07, 0.92 * al))
		var pt: Texture2D = AgentChip.portrait(agent)
		# estado de caído: retrato escurecido e avermelhado
		if pt: ci.draw_texture_rect(pt, ib, false, Color(0.85, 0.52, 0.48, al))
		if _frame: ci.draw_texture_rect(_frame, box, false, Color(1.0, 0.42, 0.38, al))
