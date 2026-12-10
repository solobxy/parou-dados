class_name TouchControls
extends Control
## Controlos táteis (multitoque): joystick flutuante à esquerda, olhar com o dedo à direita, disparo à direita
## (que também roda a câmara enquanto se dispara) e à esquerda, saltar, agachar, recarregar, inspecionar, apontar,
## usar (plantar/desarmar), andar em silêncio, armas, compras, tabela e definições.
## Também aceita teclado e rato (para testes no PC) e um modo automático (--autoplay) para capturas.

var view: MatchView
var hud: Hud
var btns := {}               # id -> {c: Vector2 (centro), r: raio, label, icon, toggle, held, visible}
var touches := {}            # índice -> {kind: "joy"|"look"|"btn", id, start, last}
var joy_center := Vector2.ZERO
var joy_vec := Vector2.ZERO
var joy_active := false
var joy_idx := -1
var mouse_look := false
var keys := {}
var autoplay := false
var _ap_t := 0.0
const JOY_R := 72.0
## corrida automática (Valorant Mobile «持续移动»): joystick empurrado até ao cadeado por cima e largado
var run_lock := false
var _lock_hot := false
var _lock_in := 0.0              # segundos com o polegar em cima do cadeado: só arma depois de LOCK_DWELL (um empurrão
const LOCK_DWELL := 0.3          # forte para a frente a largar já não deixa a personagem a correr sozinha)
var _lock_near := false
var _joy_origin := Vector2.ZERO   # onde o polegar pousou (o centro do joystick segue o dedo, o cadeado não)
func _lock_pos() -> Vector2: return _joy_origin + Vector2(0, -JOY_R * 1.9)
## editor de disposição (Definições > Controls > Edit button layout): arrastar e redimensionar cada botão
var edit := false
var sel := ""
var ui_rects: Array = []     # zonas da barra do editor (os toques aí vão para os botões da barra)
var _edit_idx := -1
var _edit_off := Vector2.ZERO
signal selected(id: String)
const NAMES := {"fire": "Fire", "fire_l": "Left fire", "jump": "Jump", "crouch": "Crouch", "reload": "Reload",
	"ads": "Aim / scope", "use": "Plant / defuse", "ab_c": "Ability C", "ab_q": "Ability Q", "ab_e": "Ability E",
	"ab_x": "Ultimate", "walk": "Walk", "slot1": "Primary", "slot2": "Sidearm", "slot3": "Knife", "ab_cancel": "Cancel ability", "buy": "Buy",
	"board": "Scoreboard", "menu": "Settings", "ping": "Ping", "inspect": "Inspect", "talk": "Voice (hold)", "spray": "Spray (hold: wheel)"}

func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	autoplay = "--autoplay" in OS.get_cmdline_user_args() and not "--still" in OS.get_cmdline_user_args()   # --still: entra sozinho mas fica parado (capturas)
	get_viewport().size_changed.connect(_layout)
	Settings.changed.connect(func(k: String): if k in ["layout", "hud_scale"] and not edit: _layout())
	_layout()

func _layout(use_saved := true) -> void:
	var s := get_viewport_rect().size
	var W := s.x
	var H := s.y
	btns = {
		"fire": {"c": Vector2(W - 150, H - 190), "r": 64.0, "label": "", "icon": "bullets", "main": true},
		"fire_l": {"c": Vector2(168, H - 410), "r": 44.0, "label": "", "icon": "bullets"},
		"jump": {"c": Vector2(W - 70, H - 330), "r": 40.0, "label": "JUMP"},
		"crouch": {"c": Vector2(W - 300, H - 70), "r": 36.0, "label": "CROUCH"},
		"reload": {"c": Vector2(W - 70, H - 432), "r": 32.0, "label": "RELOAD"},
		"ads": {"c": Vector2(W - 310, H - 200), "r": 36.0, "label": "ADS"},
		"use": {"c": Vector2(W / 2.0 + 230, H - 250), "r": 48.0, "label": "PLANT"},
		# habilidades em arco por cima do disparo (C, Q, E e a ultimate maior)
		"ab_c": {"c": Vector2(W - 410, H - 300), "r": 30.0, "ab": "c"},
		"ab_q": {"c": Vector2(W - 320, H - 336), "r": 30.0, "ab": "q"},
		"ab_e": {"c": Vector2(W - 228, H - 368), "r": 30.0, "ab": "e"},
		"ab_x": {"c": Vector2(W - 156, H - 440), "r": 34.0, "ab": "x"},
		# 2 toques (Valorant Mobile): CANCELAR a vermelho junto ao disparo, só com uma habilidade escolhida
		"ab_cancel": {"c": Vector2(W - 165, H - 300), "r": 28.0, "label": "CANCEL"},
		"walk": {"c": Vector2(150, H - 300), "r": 30.0, "label": "WALK", "toggle": true},
		"slot1": {"c": Vector2(W - 120, 104), "r": 30.0, "rect": Vector2(190, 44), "slot": 1},
		"slot2": {"c": Vector2(W - 120, 154), "r": 30.0, "rect": Vector2(190, 44), "slot": 2},
		"slot3": {"c": Vector2(W - 120, 204), "r": 30.0, "rect": Vector2(190, 44), "slot": 3},
		"buy": {"c": Vector2(272, 38), "r": 26.0, "rect": Vector2(96, 44), "label": "BUY", "icon": "shopping-cart"},
		"board": {"c": Vector2(272, 92), "r": 26.0, "rect": Vector2(96, 44), "label": "SCORE"},
		"menu": {"c": Vector2(272, 146), "r": 26.0, "rect": Vector2(96, 44), "label": "", "icon": "cog"},
		# marcações da equipa: tocar marca o que está na mira, segurar abre a roda de mensagens
		"ping": {"c": Vector2(272, 200), "r": 26.0, "rect": Vector2(96, 44), "label": "PING", "icon": "radar-sweep"},
		# chat de voz da equipa: segurar para falar
		"talk": {"c": Vector2(272, 254), "r": 26.0, "rect": Vector2(96, 44), "label": "TALK"},
		# spray (como no Valorant): tocar usa o primeiro, segurar abre a roda dos 4
		"spray": {"c": Vector2(272, 308), "r": 26.0, "rect": Vector2(96, 44), "label": "SPRAY"},
		# inspeção: à esquerda da lista de armas e por baixo do 3.º lugar, junto do recarregar
		# sem sobrepor slots, recarregar ou habilidades (16:9, 19.5:9, 20:9 e tablets)
		"inspect": {"c": Vector2(W - 300, 278), "r": 32.0, "label": "INSPECT"},
	}
	# tamanho dos botões (Definições > HUD scale)
	var hs := clampf(float(Settings.get_v("hud_scale", 1.0)), 0.75, 1.25)
	for k in btns:
		if not btns[k].has("rect"): btns[k].r *= hs
		btns[k].r0 = btns[k].r
		if btns[k].has("rect"): btns[k].rect0 = btns[k].rect
	apply_layout(Settings.get_v("layout", {}) if use_saved else {})

## posições guardadas em fração do ecrã (servem em qualquer tamanho) e escala de cada botão
func apply_layout(lay: Dictionary) -> void:
	var vs := get_viewport_rect().size
	for k in lay:
		if btns.has(k):
			var o: Array = lay[k]
			if o.size() < 2: continue
			var b: Dictionary = btns[k]
			var sc := clampf(float(o[2]) if o.size() > 2 else 1.0, 0.6, 1.8)
			b.r = float(b.r0) * sc
			if b.has("rect"): b.rect = (b.rect0 as Vector2) * sc
			b.c = _clamp_in(Vector2(float(o[0]) * vs.x, float(o[1]) * vs.y), b)
	refresh()

func _half(b: Dictionary) -> Vector2:
	return (b.rect as Vector2) / 2.0 if b.has("rect") else Vector2(b.r, b.r)

## nenhum botão sai do ecrã (nem fica atrás do entalhe): margem de 8 px
func _clamp_in(c: Vector2, b: Dictionary) -> Vector2:
	var vs := get_viewport_rect().size
	var h := _half(b) + Vector2(8, 8)
	return Vector2(clampf(c.x, h.x, maxf(h.x, vs.x - h.x)), clampf(c.y, h.y, maxf(h.y, vs.y - h.y)))

func layout_dict() -> Dictionary:
	var vs := get_viewport_rect().size
	var out := {}
	for k in btns:
		var b: Dictionary = btns[k]
		out[k] = [snappedf(b.c.x / vs.x, 0.0001), snappedf(b.c.y / vs.y, 0.0001), snappedf(float(b.r) / float(b.r0), 0.01)]
	return out

func scale_sel(f: float) -> void:
	if sel == "" or not btns.has(sel): return
	var b: Dictionary = btns[sel]
	var sc := clampf(float(b.r) / float(b.r0) * f, 0.6, 1.8)
	b.r = float(b.r0) * sc
	if b.has("rect"): b.rect = (b.rect0 as Vector2) * sc
	b.c = _clamp_in(b.c, b)
	queue_redraw()

func sel_scale() -> float:
	return float(btns[sel].r) / float(btns[sel].r0) if btns.has(sel) else 1.0

## botões que se sobrepõem (o editor avisa a vermelho; um toque nunca deve cair em dois)
func overlaps() -> Array:
	var out := []
	var ks := btns.keys()
	for i in ks.size():
		for j in range(i + 1, ks.size()):
			var a: Dictionary = btns[ks[i]]; var b: Dictionary = btns[ks[j]]
			if Rect2(a.c - _half(a), _half(a) * 2.0).intersects(Rect2(b.c - _half(b), _half(b) * 2.0).grow(-2.0)):
				if not out.has(ks[i]): out.append(ks[i])
				if not out.has(ks[j]): out.append(ks[j])
	return out

func _edit_input(e: InputEvent) -> void:
	if e is InputEventScreenTouch:
		for r in ui_rects:
			if (r as Rect2).has_point(e.position): return
		if e.pressed:
			if _edit_idx != -1: return
			var id := _hit(e.position)
			sel = id
			if id != "":
				_edit_idx = e.index
				_edit_off = btns[id].c - e.position
			selected.emit(sel)
		elif e.index == _edit_idx:
			_edit_idx = -1
		get_viewport().set_input_as_handled()
		queue_redraw()
	elif e is InputEventScreenDrag and e.index == _edit_idx and btns.has(sel):
		btns[sel].c = _clamp_in(e.position + _edit_off, btns[sel])
		get_viewport().set_input_as_handled()
		queue_redraw()

## arma no chão debaixo de mim que só se apanha trocando (o lugar dela já está ocupado): -1 se não houver
func _swap_wid() -> int:
	if view == null or view.drops == null: return -1
	var d: Dictionary = view.drops.near(view.cur_pos)
	if d.is_empty(): return -1
	var w := Data.weapon(int(d.wid))
	var s := 1 if w.cls == "sidearm" else 0
	return int(d.wid) if view.st.inv[s] >= 0 and view.st.inv[s] != int(d.wid) else -1

func _door_near() -> bool:
	return view != null and view.doors != null and not view.doors.near_switch(view.cur_pos).is_empty()

func refresh() -> void:
	queue_redraw()

func _vis(id: String) -> bool:
	if edit: return true
	if view == null: return false
	var alive := view.alive and view.started and view.phase in ["buy", "live", "planted", "end"]
	var st := view.st
	match id:
		"use": return alive and (st.can_use or _door_near() or (view.orbs != null and view.orbs.near(view.cur_pos)) or _swap_wid() >= 0)
		"ads":
			var w := Data.weapon(st.inv[st.slot])
			return alive and (w.has("ads") or w.has("alt"))
		"fire_l": return alive and bool(Settings.get_v("left_fire", true))
		"buy": return alive and view.can_buy()
		"board", "menu": return true
		"ping": return view.started and view.phase in ["buy", "live", "planted", "end"]
		"spray": return alive
		"slot1": return alive and st.inv[0] >= 0
		"slot2", "slot3": return alive
		"ab_c", "ab_q", "ab_e", "ab_x": return alive and not view.my_agent().is_empty() and not (view.info.get("esc") is Dictionary) and not view.dm()   # escalada e Deathmatch: sem habilidades
		"talk": return alive and not view.dm()   # Deathmatch: não há equipa a quem falar
		"ab_cancel": return alive and armed != ""
	return alive

func _hit(p: Vector2) -> String:
	var best := ""
	var bd := 1e9
	for id in btns:
		if not _vis(id): continue
		var b: Dictionary = btns[id]
		var inside := false
		if b.has("rect"):
			inside = Rect2(b.c - b.rect / 2.0, b.rect).grow(6).has_point(p)
		else:
			inside = p.distance_to(b.c) <= b.r * 1.18
		if inside and p.distance_to(b.c) < bd:
			bd = p.distance_to(b.c); best = id
	return best

# ------------------------------------------------------------------ toque
func _input(e: InputEvent) -> void:
	if edit:
		_edit_input(e)
		return
	if view == null: return
	# o ecrã de definições bloqueia o toque, excepto no separador VIEWMODEL: aí o lado direito
	# (armas, disparo, recarregar, inspecionar) continua jogável; o painel esquerdo fica para as sliders
	var block := hud.buy.visible or hud.board.visible or hud.select.visible or (hud.opts != null and not hud.vm_see)
	if block:
		if e is InputEventScreenTouch and not e.pressed: _release(e.index)
		return
	if e is InputEventScreenTouch:
		# o painel de votação recebe os seus toques (SIM / NÃO)
		if e.pressed and hud.vote_p != null and hud.vote_p.get_global_rect().has_point(e.position): return
		if hud.vm_see and e.position.x < hud.vm_side:
			if not e.pressed: _release(e.index)
			return
		if e.pressed: _press(e.index, e.position)
		else: _release(e.index)
		get_viewport().set_input_as_handled()
	elif e is InputEventScreenDrag:
		_drag(e.index, e.position, e.relative)
		get_viewport().set_input_as_handled()
	elif e is InputEventMouseMotion and mouse_look:
		_look(e.relative * 0.6)
	elif e is InputEventMouseButton and e.pressed and not mouse_look and not DisplayServer.is_touchscreen_available():
		if _hit(e.position) == "":
			Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
			mouse_look = true
	elif e is InputEventKey:
		keys[e.keycode] = e.pressed
		if e.pressed and not e.echo:
			match e.keycode:
				KEY_ESCAPE:
					Input.mouse_mode = Input.MOUSE_MODE_VISIBLE; mouse_look = false
				KEY_1: view.slot_req = 1
				KEY_2: view.slot_req = 2
				KEY_3: view.slot_req = 3
				KEY_B: if view.can_buy(): hud.buy.open()
				KEY_TAB: hud.board.toggle()
				KEY_I: if view.alive and view.arms: view.arms.inspect()
				KEY_Z: hud.pings.quick()
				KEY_T: if view.alive: hud.spray_wheel.quick()

func _press(idx: int, p: Vector2) -> void:
	# toque novo com um índice que ainda estava registado (o «soltar» perdeu-se: gesto do sistema, notificação, palma):
	# larga o antigo primeiro. Sem isto o joystick ficava preso com o último vetor e a personagem andava sozinha.
	if touches.has(idx) or idx == joy_idx: _release(idx)
	var id := _hit(p)
	var W := get_viewport_rect().size.x
	if id != "":
		touches[idx] = {"kind": "btn", "id": id, "last": p, "t0": Time.get_ticks_msec()}
		_btn_down(id)
		Sfx.play("tap", -16.0)
		queue_redraw()
		return
	if p.x < W * 0.42 and not joy_active:
		run_lock = false; _lock_hot = false; _lock_near = false; _lock_in = 0.0; _joy_origin = p
		joy_active = true; joy_idx = idx
		joy_center = p; joy_vec = Vector2.ZERO
		touches[idx] = {"kind": "joy", "last": p}
	else:
		touches[idx] = {"kind": "look", "last": p}
	queue_redraw()

func _drag(idx: int, p: Vector2, rel: Vector2) -> void:
	if not touches.has(idx): return
	var t: Dictionary = touches[idx]
	match t.kind:
		"joy":
			var v := p - joy_center
			if v.length() > JOY_R * 1.6: joy_center = p - v.normalized() * JOY_R * 1.6
			joy_vec = (p - joy_center) / JOY_R
			if joy_vec.length() > 1.0: joy_vec = joy_vec.normalized()
			_lock_near = bool(Settings.get_v("auto_run", true)) and p.distance_to(_lock_pos()) < JOY_R * 0.55
			if not _lock_near: _lock_in = 0.0; _lock_hot = false
		"look":
			_look(rel)
		"btn":
			if t.id == "fire": _look(rel)
			elif t.id == "ping" and hud.pings.wheel_on: hud.pings.wheel_drag(p)
			elif t.id == "spray" and hud.spray_wheel.on: hud.spray_wheel.drag(p)
	t.last = p
	queue_redraw()

func _release(idx: int) -> void:
	if not touches.has(idx): return
	var t: Dictionary = touches[idx]
	if t.kind == "joy" or idx == joy_idx:
		if _lock_hot and t.kind == "joy": run_lock = true; Sfx.play("tap", -12.0)
		_joy_reset()
	elif t.kind == "btn":
		if t.id == "ping":
			if hud.pings.wheel_on: hud.pings.close_wheel()
			else: hud.pings.quick()
		if t.id == "spray":
			if hud.spray_wheel.on: hud.spray_wheel.close()
			else: hud.spray_wheel.quick()
		_btn_up(t.id)
	touches.erase(idx)
	queue_redraw()

func _joy_reset() -> void:
	_lock_hot = false; _lock_near = false; _lock_in = 0.0
	joy_active = false; joy_vec = Vector2.ZERO
	if joy_idx >= 0 and touches.has(joy_idx) and touches[joy_idx].kind == "joy": touches.erase(joy_idx)
	joy_idx = -1

## todos os dedos «levantados» (a app perdeu o foco, foi para segundo plano, ou um teste): nada fica carregado
func release_all() -> void:
	for k in touches.keys(): _release(k)
	_joy_reset()
	run_lock = false

func _notification(what: int) -> void:
	if what in [NOTIFICATION_APPLICATION_FOCUS_OUT, NOTIFICATION_APPLICATION_PAUSED, NOTIFICATION_WM_WINDOW_FOCUS_OUT]:
		release_all()

func _btn_down(id: String) -> void:
	match id:
		"fire", "fire_l":
			if armed != "": _cast_armed()
			else: view.buttons |= Sim.FIRE; view.tap |= Sim.FIRE
		"ab_cancel": armed = ""
		"jump": view.buttons |= Sim.JUMP; view.tap |= Sim.JUMP
		"crouch": view.buttons |= Sim.CROUCH
		"reload": view.buttons |= Sim.RELOAD; view.tap |= Sim.RELOAD
		"ads": view.buttons |= Sim.ALT
		"use": view.buttons |= Sim.USE; view.tap |= Sim.USE
		"ab_c": _ab_down("c")
		"ab_q": _ab_down("q")
		"ab_e": _ab_down("e")
		"ab_x": _ab_down("x")
		"walk": view.walk_lock = not view.walk_lock
		"slot1": view.slot_req = 1; armed = ""
		"slot2": view.slot_req = 2; armed = ""
		"slot3": view.slot_req = 3; armed = ""
		"buy": hud.buy.open()
		"board": hud.board.toggle()
		"menu": hud.open_settings()
		"inspect":
			if view.alive and view.arms: view.arms.inspect()
		"talk":
			if view.voice_chat: view.voice_chat.talk(true)

func _btn_up(id: String) -> void:
	match id:
		"fire", "fire_l":
			var other := false
			for k in touches:
				if touches[k].kind == "btn" and touches[k].id in ["fire", "fire_l"] and touches[k].id != id: other = true
			if not other: view.buttons &= ~Sim.FIRE
			# disparo que usou a habilidade escolhida: larga o botão dela (se não estiver seguro no próprio botão)
			for pr in [["ab_c", Sim.AB1], ["ab_q", Sim.AB2], ["ab_e", Sim.AB3], ["ab_x", Sim.ULT]]:
				if not _held(pr[0]): view.buttons &= ~pr[1]
		"jump": view.buttons &= ~Sim.JUMP
		"crouch": view.buttons &= ~Sim.CROUCH
		"reload": view.buttons &= ~Sim.RELOAD
		"ads": view.buttons &= ~Sim.ALT
		"use": view.buttons &= ~Sim.USE
		"ab_c": view.buttons &= ~Sim.AB1
		"ab_q": view.buttons &= ~Sim.AB2
		"ab_e": view.buttons &= ~Sim.AB3
		"ab_x": view.buttons &= ~Sim.ULT
		"talk":
			if view.voice_chat: view.voice_chat.talk(false)

# ------------------------------------------------------------------ habilidades em 2 toques (Valorant Mobile)
## habilidade escolhida à espera do disparo ("" = nenhuma): o disparo passa a usá-la e aparece o CANCELAR
var armed := ""
const AB_BIT := {"c": Sim.AB1, "q": Sim.AB2, "e": Sim.AB3, "x": Sim.ULT}
const INSTANT_KINDS := ["dash", "updraft", "boost"]   # movimento: sai logo, como no Valorant (e a previsão do cliente conta com isso)
const MULTI_ULTS := ["knives", "beams"]                # ultimates com várias cargas: ficam escolhidas até acabarem

func _ab_kind(slot: String) -> String:
	var ag := view.my_agent()
	return "" if ag.is_empty() else str(ag.abilities[slot].get("kind", ""))

func _ab_down(slot: String) -> void:
	var bit: int = AB_BIT[slot]
	var two: bool = Settings.get_v("ab_2tap", true)
	if not two or _ab_kind(slot) in INSTANT_KINDS or view.phase not in ["live", "planted"]:
		armed = ""
		view.buttons |= bit; view.tap |= bit
		return
	if armed == slot: armed = ""; return     # tocar outra vez guarda a habilidade
	if view.charges(slot) <= 0: return       # sem cargas: nada para escolher
	armed = slot

func _cast_armed() -> void:
	var slot := armed
	var bit: int = AB_BIT[slot]
	view.buttons |= bit; view.tap |= bit
	if not (slot == "x" and _ab_kind(slot) in MULTI_ULTS): armed = ""

func _armed_check() -> void:
	if armed == "": return
	if not view.alive or view.phase not in ["live", "planted"] or view.charges(armed) <= 0 or not Settings.get_v("ab_2tap", true): armed = ""

func _look(rel: Vector2) -> void:
	var sens := float(Settings.get_v("sens", 1.0))
	var st := view.st
	var w := Data.weapon(st.inv[st.slot])
	if st.zoom > 0 and w.has("ads"):
		var z := float(w.ads.get("zoom2", w.ads.zoom)) if st.zoom == 2 else float(w.ads.zoom)
		# mira de ferro/ponto (zoom baixo) e telescópio com sensibilidades separadas, como no Valorant Mobile
		sens *= float(Settings.get_v("sens_scope", 0.6)) / z if z > 1.4 else float(Settings.get_v("sens_ads", 0.8))
	var k := deg_to_rad(0.16) * sens
	# modo de rotação: fixo (por defeito) ou com aceleração (deslizes rápidos rodam mais)
	if int(Settings.get_v("sens_accel", 0)) == 1:
		k *= 1.0 + 0.7 * clampf((rel.length() - 6.0) / 30.0, 0.0, 1.0)
	# assistência de mira: abranda por cima de um inimigo
	if view.assist != null:
		k *= view.assist.friction
		if rel.length_squared() > 0.25: view.assist.touched()
	var inv := -1.0 if bool(Settings.get_v("invert_y", false)) else 1.0
	view.yaw = wrapf(view.yaw - rel.x * k, -PI, PI)
	view.pitch = clampf(view.pitch - rel.y * k * inv, deg_to_rad(-88.0), deg_to_rad(88.0))
	if view.arms: view.arms.look_delta(Vector2(rel.x, rel.y) * k)

# ------------------------------------------------------------------ teclado, giroscópio, automático
func _process(d: float) -> void:
	if view == null: return
	_armed_check()
	# joystick sem o toque que o segura (perdido): solta-o
	if joy_active and (not touches.has(joy_idx) or touches[joy_idx].kind != "joy"): _joy_reset()
	# cadeado da corrida automática: o polegar tem de ficar lá LOCK_DWELL segundos
	if joy_active and _lock_near:
		_lock_in += d
		if _lock_in >= LOCK_DWELL and not _lock_hot: _lock_hot = true; Sfx.play("tap", -18.0)
	var mv := joy_vec
	var kb := Vector2(float(keys.get(KEY_D, false)) - float(keys.get(KEY_A, false)), float(keys.get(KEY_W, false)) - float(keys.get(KEY_S, false)))
	if kb != Vector2.ZERO: mv = kb.normalized()
	var walk := false
	if joy_active and joy_vec.length() < float(Settings.get_v("walk_threshold", 0.55)): walk = joy_vec.length() > 0.12
	if keys.get(KEY_SHIFT, false): walk = true
	if mv.length() < 0.12: mv = Vector2.ZERO
	view.move = Vector2(mv.x, mv.y) if mv != Vector2.ZERO else Vector2.ZERO
	# mx positivo = direita, mz positivo = frente (o joystick tem y para baixo)
	if joy_active and kb == Vector2.ZERO: view.move = Vector2(mv.x, -mv.y)
	if run_lock and (not view.alive or kb != Vector2.ZERO or view.phase not in ["live", "planted"]): run_lock = false
	if run_lock and not joy_active: view.move = Vector2(0, 1)
	var b := view.buttons
	b = (b & ~Sim.WALK) | (Sim.WALK if walk else 0)
	if keys.get(KEY_SPACE, false): b |= Sim.JUMP
	elif not _held("jump"): b &= ~Sim.JUMP
	if keys.get(KEY_CTRL, false): b |= Sim.CROUCH
	elif not _held("crouch"): b &= ~Sim.CROUCH
	if keys.get(KEY_R, false): b |= Sim.RELOAD
	elif not _held("reload"): b &= ~Sim.RELOAD
	# V (teclado): segurar para falar com a equipa
	if view.voice_chat and keys.get(KEY_V, false) != view.voice_chat.talking and not _held("talk"): view.voice_chat.talk(keys.get(KEY_V, false))
	if keys.get(KEY_F, false): b |= Sim.USE
	elif not _held("use"): b &= ~Sim.USE
	for pair in [[KEY_C, Sim.AB1, "ab_c"], [KEY_Q, Sim.AB2, "ab_q"], [KEY_E, Sim.AB3, "ab_e"], [KEY_X, Sim.ULT, "ab_x"]]:
		if keys.get(pair[0], false): b |= pair[1]
		elif not _held(pair[2]): b &= ~pair[1]
	if mouse_look:
		if Input.is_mouse_button_pressed(MOUSE_BUTTON_LEFT): b |= Sim.FIRE
		elif not _held("fire") and not _held("fire_l"): b &= ~Sim.FIRE
		if Input.is_mouse_button_pressed(MOUSE_BUTTON_RIGHT): b |= Sim.ALT
		elif not _held("ads"): b &= ~Sim.ALT
	view.buttons = b
	# PING seguro mais de 0,25 s abre a roda (por cima do botão)
	for k in touches:
		var tt: Dictionary = touches[k]
		if tt.kind == "btn" and tt.id == "ping" and not hud.pings.wheel_on and Time.get_ticks_msec() - int(tt.get("t0", 0)) > 250:
			hud.pings.open_wheel(btns.ping.c + Vector2(150, 110))
			hud.pings.wheel_drag(tt.last)
		# SPRAY seguro mais de 0,25 s abre a roda dos sprays à volta do dedo (largar sem arrastar cancela)
		if tt.kind == "btn" and tt.id == "spray" and not hud.spray_wheel.on and Time.get_ticks_msec() - int(tt.get("t0", 0)) > 250:
			hud.spray_wheel.open(tt.last)
			hud.spray_wheel.drag(tt.last)
	# giroscópio (opcional)
	var gm := int(Settings.get_v("gyro", 0))
	if gm > 0 and view.alive:
		var w := Data.weapon(view.st.inv[view.st.slot])
		if gm == 2 or (view.st.zoom > 0 and w.has("ads")):
			var g := Input.get_gyroscope()
			var gs := float(Settings.get_v("gyro_sens", 1.0))
			view.yaw += g.x * d * gs
			if view.assist != null and absf(g.x) + absf(g.y) > 0.15: view.assist.touched()
			view.pitch = clampf(view.pitch + g.y * d * gs, deg_to_rad(-88.0), deg_to_rad(88.0))
	if autoplay: _autoplay(d)
	if Engine.get_frames_drawn() % 6 == 0: queue_redraw()

func _held(id: String) -> bool:
	for k in touches:
		if touches[k].kind == "btn" and touches[k].id == id: return true
	return false

var _pt := -1.0
var _ab_k := -1
var _autoabil := "--autoabil" in OS.get_cmdline_user_args()
func _autoplay(d: float) -> void:
	_ap_t += d
	# --pingtest: marca o que está na mira, depois abre a roda e escolhe «Going A» (para capturas)
	if "--pingtest" in OS.get_cmdline_user_args() and view.alive and view.phase == "live":
		if _pt < 0.0: _pt = 0.0
		var p0 := _pt
		_pt += d
		if p0 < 1.0 and _pt >= 1.0: hud.pings.quick()
		if p0 < 3.0 and _pt >= 3.0: hud.pings.open_wheel(btns.ping.c + Vector2(150, 110))
		if _pt >= 3.0 and _pt < 4.5: hud.pings.wheel_drag(hud.pings.wheel_c + Vector2(80, -80))
		if p0 < 4.5 and _pt >= 4.5: hud.pings.close_wheel()
		return
	var ph := int(_ap_t / 2.5) % 4
	view.move = [Vector2(0, 1), Vector2(1, 0), Vector2(0, -1), Vector2(-1, 0)][ph] * (1.0 if fmod(_ap_t, 2.5) < 1.6 else 0.0)
	view.yaw += d * 0.35
	if fmod(_ap_t, 2.5) > 1.9 and fmod(_ap_t, 2.5) < 2.3: view.buttons |= Sim.FIRE
	else: view.buttons &= ~Sim.FIRE
	# --autoabil (testes): a cada 4 s usa a habilidade seguinte (C, Q, E, X), para cada agente passar pelas suas
	if _autoabil and view.alive and view.phase in ["live", "planted"]:
		var k := int(_ap_t / 4.0)
		if k != _ab_k:
			_ab_k = k
			var bit: int = [Sim.AB1, Sim.AB2, Sim.AB3, Sim.ULT][k % 4]
			view.tap |= bit
			print("AUTOABIL %s n=%d" % [["c", "q", "e", "x"][k % 4], view.charges(["c", "q", "e", "x"][k % 4])])

# ------------------------------------------------------------------ desenho
## Desenho em lotes (draw calls): todas as formas de cor lisa dos botões num só array de triângulos (Tris), depois os
## ícones agrupados por textura e os textos agrupados por tamanho. Antes cada círculo era 1 draw call e cada anel
## (draw_arc com antialiasing) 3: os botões sozinhos davam ~75 draw calls por frame. Os botões não se sobrepõem, por
## isso desenhar primeiro todas as formas e depois os ícones e textos dá a mesma imagem.
const Tris := preload("res://src/ui/tris.gd")
const Layers := preload("res://src/ui/layers.gd")
var _solid := Tris.new()
var _joy := Tris.new()
var _shape_cache := {}       # [tipo, centro, raio, ...] -> Tris (posições dos botões só mudam com a disposição)
var _icons: Array = []       # [textura, Rect2, cor, rotação, centro]
var _texts: Array = []       # [fonte, posição, texto, alinhamento, largura, tamanho, cor]

func _cached(key: Array) -> Object:
	var t = _shape_cache.get(key)
	if t != null: return t
	if _shape_cache.size() > 600: _shape_cache.clear()
	t = Tris.new()
	match key[0]:
		0: t.circle(key[1], key[2], key[3])
		1: t.arc(key[1], key[2], key[3], key[4], key[5], key[6], key[7], true)
		2: t.poly(UI.chamfer_points(key[1], 8, [true, false, true, false]), key[2])
	_shape_cache[key] = t
	return t

func _circle(c: Vector2, r: float, col: Color) -> void: _solid.append(_cached([0, c, r, col]))
func _ring(c: Vector2, r: float, a0: float, a1: float, n: int, col: Color, w: float) -> void: _solid.append(_cached([1, c, r, a0, a1, n, col, w]))
func _icon(t: Texture2D, r: Rect2, col: Color, rot := 0.0, at := Vector2.ZERO) -> void: if t: _icons.append([t, r, col, rot, at])
func _text(f: Font, p: Vector2, s: String, al: int, w: float, fs: int, col: Color) -> void: _texts.append([f, p, s, al, w, fs, col])

func _flush_extras() -> void:
	# ícones por textura (cada troca de textura parte o lote), depois textos por fonte e tamanho
	# silhuetas das armas (lugares 1-3, faca no disparo): do atlas comum, um só lote
	for it in _icons:
		var reg = Layers.WeaponAtlas.find(it[0])
		if reg != null: it[0] = reg[0]; it.append(reg[1])
		else: it.append(Rect2())
	_icons.sort_custom(func(a, b): return a[0].get_instance_id() < b[0].get_instance_id())
	for it in _icons:
		if it[3] != 0.0: draw_set_transform(it[4], it[3], Vector2.ONE)
		if it[5].size != Vector2.ZERO: draw_texture_rect_region(it[0], it[1], it[5], it[2])
		else: draw_texture_rect(it[0], it[1], false, it[2])
		if it[3] != 0.0: draw_set_transform(Vector2.ZERO, 0.0, Vector2.ONE)
	_texts.sort_custom(func(a, b): return a[5] < b[5] if a[0] == b[0] else a[0].get_instance_id() < b[0].get_instance_id())
	for t in _texts: draw_string(t[0], t[1], t[2], t[3], t[4], t[5], t[6])
	_icons.clear(); _texts.clear()

func _draw() -> void:
	if edit:
		_draw_edit()
		return
	if view == null: return
	var op := float(Settings.get_v("hud_opacity", 0.85))
	var f := UI.font("cond")
	_solid.clear()
	for id in btns:
		if not _vis(id): continue
		var b: Dictionary = btns[id]
		var held: bool = _held(id) or (id == "walk" and view.walk_lock)
		if b.has("rect"):
			_draw_rect_btn(id, b, held, op)
			continue
		if b.has("ab"):
			_draw_ab(b, held, op)
			continue
		var c: Vector2 = b.c
		var r: float = b.r
		if id == "ab_cancel":
			_circle(c, r, Color(UI.ENEMY, (0.55 if not held else 0.8) * op))
			_ring(c, r, 0, TAU, 40, Color(1, 1, 1, 0.75 * op), 2.0)
			_text(f, c + Vector2(-r - 10, 5), "CANCEL", HORIZONTAL_ALIGNMENT_CENTER, r * 2.0 + 20, 13, Color(1, 1, 1, 0.95 * op))
			continue
		_circle(c, r, Color(0.05, 0.06, 0.08, (0.55 if not held else 0.7) * op))
		_ring(c, r, 0, TAU, 48, Color(1, 1, 1, (0.28 if not held else 0.9) * op), 2.0 if not held else 3.0)
		if b.get("main", false):
			_ring(c, r - 9, 0, TAU, 48, Color(UI.ALLY, 0.35 * op), 1.0)
		var label: String = b.get("label", "")
		if id == "use":
			if not view.st.can_use and _door_near():
				label = "OPEN" if (int(view.doors.near_switch(view.cur_pos).get("flags", 0)) & 4) != 0 else "CLOSE"
			elif not view.st.can_use and _swap_wid() >= 0: label = "SWAP"
			else: label = "DEFUSE" if view.phase == "planted" else "PLANT"
		if id == "ads":
			var w := Data.weapon(view.st.inv[view.st.slot])
			label = "SCOPE" if (w.has("ads") and w.ads.get("scope", false)) else (("HEAVY" if w.cls == "melee" else "ALT") if w.has("alt") else "ADS")
		var icn: String = b.get("icon", "")
		# disparo com a faca na mão: a silhueta da faca em vez das balas (como no Valorant Mobile)
		# habilidade escolhida: o disparo mostra-a (anel na cor do agente), como no Valorant Mobile
		if id in ["fire", "fire_l"] and armed != "" and not view.my_agent().is_empty():
			var ag := view.my_agent()
			_ring(c, r - 4, 0, TAU, 48, Color(Color(str(ag.color)), 0.95 * op), 3.0)
			var at := UI.icon("ab_" + str(ag.abilities[armed].key))
			if at: _icon(at, Rect2(c - Vector2(r, r) * 0.55, Vector2(r, r) * 1.1), Color(1, 1, 1, 0.95 * op))
			icn = ""
		elif id in ["fire", "fire_l"]:
			var fw := Data.weapon(view.st.inv[view.st.slot])
			if fw.cls == "melee":
				var kt := Icons.get_icon(fw.key)
				if kt:
					var kw := r * 1.3
					var kh := kw * float(kt.get_height()) / maxf(1.0, float(kt.get_width()))
					_icon(kt, Rect2(Vector2(-kw, -kh) / 2.0, Vector2(kw, kh)), Color(1, 1, 1, 0.9 * op), -0.6, c)
					icn = ""
		if icn != "":
			var t := UI.icon(icn)
			if t:
				var s := r * 0.9
				_icon(t, Rect2(c - Vector2(s, s) / 2.0, Vector2(s, s)), Color(1, 1, 1, 0.9 * op))
		if label != "":
			var fs := 17 if r > 36 else 15
			_text(f, c + Vector2(-r, fs * 0.36), label, HORIZONTAL_ALIGNMENT_CENTER, r * 2.0, fs, Color(1, 1, 1, 0.92 * op))
	_solid.flush(self)
	_flush_extras()
	# nome da habilidade escolhida por baixo da mira (como no Valorant Mobile: sabe-se o que o disparo vai fazer)
	if armed != "" and not view.my_agent().is_empty():
		var ab: Dictionary = view.my_agent().abilities[armed]
		var vc := get_viewport_rect().size / 2.0
		draw_string(UI.font("cond"), vc + Vector2(-160, 74), str(ab.get("name", armed)).to_upper(), HORIZONTAL_ALIGNMENT_CENTER, 320, 18, Color(1, 1, 1, 0.9 * op))
		draw_string(UI.font("cond"), vc + Vector2(-160, 94), "FIRE TO USE", HORIZONTAL_ALIGNMENT_CENTER, 320, 13, Color(1, 1, 1, 0.55 * op))
	# joystick (por cima dos botões, como antes: lote próprio)
	_joy.clear()
	if joy_active:
		_joy.circle(joy_center, JOY_R, Color(0.05, 0.06, 0.08, 0.35 * op))
		_joy.arc(joy_center, JOY_R, 0, TAU, 64, Color(1, 1, 1, 0.3 * op), 2.0, true)
		var wt := float(Settings.get_v("walk_threshold", 0.55))
		_joy.arc(joy_center, JOY_R * wt, 0, TAU, 48, Color(1, 1, 1, 0.12 * op), 1.0, true)
		var kp := joy_center + joy_vec * JOY_R
		_joy.circle(kp, 30.0, Color(1, 1, 1, 0.22 * op))
		_joy.arc(kp, 30.0, 0, TAU, 32, Color(1, 1, 1, 0.75 * op), 2.0, true)
		# cadeado da corrida automática: aparece quando o polegar sobe; acende por cima dele
		if bool(Settings.get_v("auto_run", true)) and joy_vec.y < -0.6:
			var lp := _lock_pos()
			_joy.circle(lp, 30.0, Color(UI.ALLY, 0.35 * op) if _lock_hot else Color(0.05, 0.06, 0.08, 0.5 * op))
			_joy.arc(lp, 30.0, 0, TAU, 32, Color(1, 1, 1, (0.95 if _lock_hot else 0.4) * op), 2.0, true)
			# a encher enquanto o polegar espera em cima (LOCK_DWELL)
			if _lock_near and not _lock_hot and _lock_in > 0.0:
				_joy.arc(lp, 34.0, -PI / 2.0, -PI / 2.0 + TAU * clampf(_lock_in / LOCK_DWELL, 0.0, 1.0), 32, Color(UI.ALLY, 0.9 * op), 3.0, true)
			_joy.flush(self)
			var it := UI.icon("sprint")
			if it: draw_texture_rect(it, Rect2(lp - Vector2(15, 15), Vector2(30, 30)), false, Color(1, 1, 1, 0.9 * op))
		_joy.flush(self)
	elif run_lock:
		var H := get_viewport_rect().size.y
		var hint := Vector2(190, H - 170)
		_joy.append(_cached([1, hint, JOY_R, 0.0, TAU, 64, Color(UI.ALLY, 0.5 * op), 2.0]))
		_joy.flush(self)
		var it := UI.icon("sprint")
		if it: draw_texture_rect(it, Rect2(hint - Vector2(18, 18), Vector2(36, 36)), false, Color(1, 1, 1, 0.9 * op))
		draw_string(UI.font("cond"), hint + Vector2(-60, JOY_R + 20), "AUTO-RUN", HORIZONTAL_ALIGNMENT_CENTER, 120, 15, Color(1, 1, 1, 0.85 * op))
	else:
		var H := get_viewport_rect().size.y
		var hint := Vector2(190, H - 170)
		_joy.append(_cached([1, hint, JOY_R, 0.0, TAU, 64, Color(1, 1, 1, 0.12 * op), 2.0]))
		_joy.append(_cached([0, hint, 28.0, Color(1, 1, 1, 0.08 * op)]))
		_joy.flush(self)

func _draw_rect_btn(id: String, b: Dictionary, held: bool, op: float) -> void:
	var r := Rect2(b.c - b.rect / 2.0, b.rect)
	var active := false
	if b.has("slot"): active = view.st.slot == int(b.slot) - 1
	var bg := Color(0.05, 0.06, 0.08, (0.62 if not (held or active) else 0.72) * op)
	_solid.append(_cached([2, r, bg]))
	if active: _solid.rect(Rect2(r.position.x, r.end.y - 2, r.size.x, 2), UI.ALLY)
	if b.has("slot"):
		var s := int(b.slot) - 1
		var wid := view.st.inv[s]
		if wid >= 0:
			var w := Data.weapon(wid)
			var t := Icons.get_icon(w.key)
			_icon(t, Rect2(r.position + Vector2(10, 4), Vector2(r.size.x - 50, r.size.y - 8)), Color(1, 1, 1, (0.95 if active else 0.55) * op))
			_text(UI.font("cond"), r.position + Vector2(r.size.x - 30, 28), str(s + 1), HORIZONTAL_ALIGNMENT_CENTER, 24, 16, Color(1, 1, 1, 0.6 * op))
		return
	var icn: String = b.get("icon", "")
	var lab: String = b.get("label", "")
	if icn != "" and UI.icon(icn):
		var s := 22.0
		var x := r.position.x + (14.0 if lab != "" else (r.size.x - s) / 2.0)
		_icon(UI.icon(icn), Rect2(Vector2(x, r.position.y + (r.size.y - s) / 2.0), Vector2(s, s)), Color(1, 1, 1, 0.9 * op))
	if lab != "":
		var x0 := r.position.x + (40.0 if icn != "" else 0.0)
		var w0 := r.size.x - (44.0 if icn != "" else 0.0)
		_text(UI.font("cond"), Vector2(x0, r.position.y + 28), lab, HORIZONTAL_ALIGNMENT_CENTER, w0, 15, Color(1, 1, 1, 0.92 * op))

## botão de habilidade: ícone, cargas (pontos por baixo), anel de pontos da ultimate, brilho quando pronta
func _draw_ab(b: Dictionary, held: bool, op: float) -> void:
	var slot: String = b.ab
	held = held or armed == slot     # escolhida (2 toques): fica acesa
	var ag := view.my_agent()
	if ag.is_empty(): return
	var a: Dictionary = ag.abilities[slot]
	var c: Vector2 = b.c
	var r: float = b.r
	var n := view.charges(slot)
	var ready := n > 0
	var col := Color(str(ag.color))
	_circle(c, r, Color(0.05, 0.06, 0.08, (0.62 if not held else 0.7) * op))
	if armed == slot: _circle(c, r - 2.0, Color(col, 0.38 * op))
	if slot == "x":
		var pts := int(a.get("pts", 7))
		var cur := pts if view.ult_ready or view.x_active > 0 else view.ult_pts
		# anel em segmentos, um por ponto
		for i in pts:
			var a0 := -PI / 2.0 + i * TAU / pts + 0.06
			var a1 := -PI / 2.0 + (i + 1) * TAU / pts - 0.06
			_ring(c, r + 5.0, a0, a1, 8, Color(col, 0.95 * op) if i < cur else Color(1, 1, 1, 0.18 * op), 3.0)
		if ready:
			# brilho a pulsar (em 24 passos: a geometria fica em cache e não se nota a diferença)
			var pulse := roundf((0.5 + 0.5 * sin(Time.get_ticks_msec() / 220.0)) * 24.0) / 24.0
			_circle(c, r - 2.0, Color(col, (0.16 + 0.14 * pulse) * op))
	_ring(c, r, 0, TAU, 40, Color(col if ready else Color(1, 1, 1), (0.85 if ready else 0.22) * op), 2.0 if not held else 3.0)
	var t := UI.icon("ab_" + str(a.key))
	if t:
		var s := r * 1.15
		_icon(t, Rect2(c - Vector2(s, s) / 2.0, Vector2(s, s)), Color(1, 1, 1, (0.95 if ready else 0.3) * op))
	# cargas: pontos por baixo (até ao máximo)
	if slot != "x" or view.x_active > 0:
		var mx := int(a.charges)
		for i in mx:
			var px := c + Vector2((i - (mx - 1) / 2.0) * 9.0, r + 9.0)
			_circle(px, 3.0, Color(col, 0.95 * op) if i < n else Color(1, 1, 1, 0.22 * op))
	# assinatura a recarregar (como no Valorant Mobile): segundos que faltam por cima do ícone e arco a encher; por abates, «2 KILLS»
	if slot == "e" and n < int(a.charges):
		var left := (view.rech_at - Time.get_ticks_msec()) / 1000.0
		if a.has("recharge") and left > 0.0:
			var fr := 1.0 - left / float(a.recharge)
			_solid.arc(c, r - 3.0, -PI / 2.0, -PI / 2.0 + TAU * fr, 40, Color(col, 0.9 * op), 3.0, true)
			_text(UI.font("cond"), c + Vector2(-r, r * 0.3), str(ceili(left)), HORIZONTAL_ALIGNMENT_CENTER, r * 2.0, int(r * 0.95), Color(1, 1, 1, 0.95 * op))
		elif a.has("rechargeKills"):
			var k := view.rech_kills if view.rech_kills > 0 else int(a.rechargeKills)
			_text(UI.font("cond"), c + Vector2(-r - 20, r + 26), "%d KILL%s" % [k, "" if k == 1 else "S"], HORIZONTAL_ALIGNMENT_CENTER, r * 2.0 + 40, 13, Color(1, 1, 1, 0.8 * op))
	var key: String = {"c": "C", "q": "Q", "e": "E", "x": "X"}[slot]
	if not DisplayServer.is_touchscreen_available():
		_text(UI.font("cond"), c + Vector2(-r, -r - 4), key, HORIZONTAL_ALIGNMENT_LEFT, -1, 16, Color(1, 1, 1, 0.65 * op))

## modo editor: todos os botões à vista com o nome; o escolhido a verde, sobrepostos a vermelho
func _draw_edit() -> void:
	var vs := get_viewport_rect().size
	var f := UI.font("cond")
	# zona do joystick (metade esquerda) e da câmara, para se perceber onde ficam
	draw_rect(Rect2(0, 0, vs.x * 0.42, vs.y), Color(1, 1, 1, 0.03))
	draw_string(f, Vector2(24, vs.y - 24), "MOVE STICK AREA", HORIZONTAL_ALIGNMENT_LEFT, -1, 14, Color(1, 1, 1, 0.35))
	draw_arc(Vector2(190, vs.y - 170), JOY_R, 0, TAU, 64, Color(1, 1, 1, 0.2), 2.0, true)
	var bad := overlaps()
	for id in btns:
		var b: Dictionary = btns[id]
		var on: bool = id == sel
		var ring := UI.ALLY if on else (UI.ENEMY if bad.has(id) else Color(1, 1, 1, 0.45))
		var c: Vector2 = b.c
		var label: String = b.get("label", "")
		if b.has("ab"): label = str(b.ab).to_upper()
		if b.has("slot"): label = ["PRIMARY", "SIDEARM", "KNIFE"][int(b.slot) - 1]
		if b.has("rect"):
			var r := Rect2(c - b.rect / 2.0, b.rect)
			draw_colored_polygon(UI.chamfer_points(r, 8, [true, false, true, false]), Color(0.05, 0.06, 0.08, 0.75))
			draw_rect(r, ring, false, 3.0 if on else 1.5)
			if label == "" and b.has("icon") and UI.icon(str(b.icon)):
				draw_texture_rect(UI.icon(str(b.icon)), Rect2(c - Vector2(11, 11), Vector2(22, 22)), false)
			draw_string(f, Vector2(r.position.x, c.y + 6), label, HORIZONTAL_ALIGNMENT_CENTER, r.size.x, 15, Color(1, 1, 1, 0.95))
			continue
		var rr: float = b.r
		draw_circle(c, rr, Color(0.05, 0.06, 0.08, 0.75))
		draw_arc(c, rr, 0, TAU, 48, ring, 3.0 if on else 1.5, true)
		var icn: String = b.get("icon", "")
		if label == "" and icn != "" and UI.icon(icn):
			var sz := rr * 0.9
			draw_texture_rect(UI.icon(icn), Rect2(c - Vector2(sz, sz) / 2.0, Vector2(sz, sz)), false)
		else:
			var fs := 17 if rr > 36 else 15
			draw_string(f, c + Vector2(-rr, fs * 0.36), label, HORIZONTAL_ALIGNMENT_CENTER, rr * 2.0, fs, Color(1, 1, 1, 0.95))

## teste (--open=autorun): o polegar no joystick sobe até ao cadeado e larga, como um toque real
func demo_lock() -> void:
	var H := get_viewport_rect().size.y
	var p0 := Vector2(190, H - 170)
	_press(9, p0)
	for i in 6: _drag(9, p0 + Vector2(0, -JOY_R * 0.4 * (i + 1)), Vector2(0, -JOY_R * 0.4))
	_drag(9, p0 + Vector2(0, -JOY_R * 1.9), Vector2.ZERO)
	await get_tree().create_timer(LOCK_DWELL + 0.15).timeout   # fica em cima do cadeado até armar
	_release(9)

