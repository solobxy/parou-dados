class_name ResultScreen
extends Control
## Fim de partida em passos (o jogador avança com NEXT ou toca nos separadores; PLAY AGAIN em todos):
##  1. MVP: VITÓRIA/DERROTA enorme atrás, os agentes da tua equipa em 3D à frente, o MVP mais à frente e destacado,
##     pontuação e K/D/A por baixo de cada um;
##  2. PROGRESSO: barra de XP que enche (e sobe de nível), XP por partes, moedas e os desafios do dia;
##  3. RANK (só no competitivo): emblema, barra de RR a andar, PROMOTED/DEMOTED;
##  4. TABELA: as duas equipas (ACS, K/D/A, dano, HS%...).
## Cada passo avança sozinho ao fim de algum tempo, a não ser que o jogador toque no ecrã; o último volta ao menu
## ao fim de AUTO_BACK s (CONTINUE n).

signal done

var res := {}
var start_step := ""       # teste: abre logo neste passo (mvp, progress, rank, board)

const AUTO_BACK := 20.0
const STEP_AUTO := {"mvp": 9.0, "progress": 10.0, "rank": 8.0}
const STEP_NAMES := {"mvp": "MVP", "progress": "PROGRESS", "rank": "RANK", "board": "SCOREBOARD"}
var again := false
var _left := AUTO_BACK
var _gone := false
var steps: Array = []
var step := 0
var page: Control
var tabs: Control
var next_b: Button
var won := false
var dm := false      # Deathmatch: todos contra todos; o resultado é o lugar (1.º = vitória)
var place := 0
var drawn := false   # empate no prolongamento do Competitivo
var my_team := 0
var col := UI.ALLY
var rw := {}
var _auto := 0.0           # tempo até avançar sozinho neste passo
var _held := false         # o jogador tocou: este passo não avança sozinho

func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	var bg := ColorRect.new()
	bg.color = UI.INK
	bg.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(bg)
	var vs := get_viewport_rect().size
	if res.get("aborted", false):
		var t := UI.label("MATCH ENDED", "display", 72, UI.TEXT, HORIZONTAL_ALIGNMENT_CENTER)
		t.position = Vector2(0, vs.y * 0.3); t.size = Vector2(vs.x, 90)
		add_child(t)
		var s := UI.label(str(res.get("why", "The match was closed before the end.")), "medium", 18, UI.TEXT3, HORIZONTAL_ALIGNMENT_CENTER)
		s.position = Vector2(0, vs.y * 0.3 + 96); s.size = Vector2(vs.x, 30)
		add_child(s)
		_buttons(vs, true)
		steps = ["board"]
		return
	my_team = int(res.get("team", 0))
	won = int(res.get("winner", -1)) == my_team
	dm = bool(res.get("dm", false))
	if dm:
		for q in res.get("players", []): if int(q.pid) == int(res.get("you", -1)): place = int(q.get("place", 0))
		won = place == 1
	drawn = bool(res.get("draw", false))
	col = UI.TEXT2 if drawn else (UI.ALLY if won else UI.ENEMY)
	rw = res.get("reward", {}) if res.get("reward") is Dictionary else {}
	var glow := Glow.new()
	glow.col = col
	glow.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(glow)
	steps = ["mvp"]
	if not rw.is_empty(): steps.append("progress")
	if rw.get("rr") is Dictionary: steps.append("rank")
	steps.append("board")
	page = Control.new()
	page.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	page.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(page)
	_header(vs)
	_buttons(vs, false)
	if res.get("profile") != null: Net.profile = res.profile
	# vitória: música própria (o toque curto fica só para a derrota)
	Music.play("victory" if won else "defeat", 0.4)
	show_step(maxi(0, steps.find(start_step)))

## Deathmatch: «1ST PLACE», «4TH PLACE»…
func place_word() -> String:
	return ("%s PLACE" % UI.ordinal(maxi(1, place))).to_upper()

## canto de cima: resultado em pequeno; ao centro, os passos (tocar salta para esse passo)
func _header(vs: Vector2) -> void:
	var sc: Array = res.get("score", [0, 0])
	var h := Header.new()
	h.won = won; h.col = col; h.drawn = drawn
	h.score = "%d  —  %d" % [int(sc[my_team]), int(sc[1 - my_team])]
	if dm:
		h.word = place_word()
		var mk := 0
		for q in res.get("players", []): if int(q.pid) == int(res.get("you", -1)): mk = int(q.get("k", 0))
		h.score = "%d KILLS" % mk
	h.sub = (str(Data.map.meta.name) + "  ·  " + str(Menu.mode_info(str(res.get("mode", "unrated")))[0])).to_upper()
	h.position = Vector2(28, 14); h.size = Vector2(minf(360.0, vs.x * 0.28), 56)
	add_child(h)
	tabs = StepTabs.new()
	tabs.screen = self
	var tw := minf(vs.x - 2.0 * (h.size.x + 40.0), 150.0 * steps.size())
	tabs.position = Vector2((vs.x - tw) / 2.0, 18); tabs.size = Vector2(tw, 44)
	add_child(tabs)

func _buttons(vs: Vector2, aborted: bool) -> void:
	var by := vs.y - (66.0 if vs.y < 640.0 else 80.0)
	var bh := 54.0 if vs.y < 640.0 else 60.0
	next_b = W.btn("CONTINUE", Vector2(300, bh), aborted, func():
		if _gone: return
		if step >= steps.size() - 1: _finish(false)
		else: show_step(step + 1))
	next_b.position = Vector2((vs.x - 300) / 2.0 + (0.0 if aborted else 160.0), by)
	add_child(next_b)
	if not aborted:
		var pa := W.btn("PLAY AGAIN", Vector2(300, bh), true, func(): _finish(true))
		pa.position = Vector2((vs.x - 300) / 2.0 - 160.0, by)
		add_child(pa)
		var bar := AutoBar.new()
		bar.screen = self
		bar.position = Vector2(0, bh - 3); bar.size = Vector2(300, 3)
		next_b.add_child(bar)

func show_step(i: int) -> void:
	step = clampi(i, 0, steps.size() - 1)
	for c in page.get_children(): c.queue_free()
	var vs := get_viewport_rect().size
	var k: String = steps[step]
	_held = false
	_auto = STEP_AUTO.get(k, 0.0)
	if k == "board": _left = AUTO_BACK
	var p := Control.new()
	p.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	p.mouse_filter = Control.MOUSE_FILTER_IGNORE
	page.add_child(p)
	match k:
		"mvp": _mvp(p, vs)
		"progress": _progress(p, vs)
		"rank": _rank(p, vs)
		"board": _board(p, vs)
	p.modulate.a = 0.0
	var tw := p.create_tween()
	tw.tween_property(p, "modulate:a", 1.0, 0.22).set_ease(Tween.EASE_OUT)
	if tabs: tabs.queue_redraw()
	_next_text()

func _next_text() -> void:
	if next_b == null: return
	if step >= steps.size() - 1: next_b.text = "CONTINUE  %d" % maxi(0, int(ceil(_left)))
	else: next_b.text = "NEXT  ·  " + str(STEP_NAMES[steps[step + 1]])

func _input(e: InputEvent) -> void:
	# tocar no ecrã (fora dos botões também) pára o avanço automático deste passo
	if UI.tap_down(e) and not _held and step < steps.size() - 1:
		_held = true

func _finish(play_again: bool) -> void:
	if _gone: return
	_gone = true
	again = play_again
	done.emit()

func _process(d: float) -> void:
	if _gone or next_b == null: return
	if step >= steps.size() - 1:
		_left -= d
		_next_text()
		if _left <= 0.0: _finish(false)
	elif not _held and _auto > 0.0:
		_auto -= d
		if _auto <= 0.0: show_step(step + 1)

## fração do tempo de avanço automático que já passou (barra fina no botão NEXT)
func auto_frac() -> float:
	if _gone: return 0.0
	if step >= steps.size() - 1: return 1.0 - _left / AUTO_BACK
	if _held: return 0.0
	var tot: float = STEP_AUTO.get(steps[step], 0.0)
	return 0.0 if tot <= 0.0 else 1.0 - _auto / tot

# ------------------------------------------------------------------ 1. MVP
func _mvp(p: Control, vs: Vector2) -> void:
	var short := vs.y < 640.0
	var players: Array = res.get("players", [])
	var all := players.duplicate()
	all.sort_custom(func(a, b): return int(a.get("acs", 0)) > int(b.get("acs", 0)))
	var mates := all.filter(func(q): return int(q.get("team", -1)) == my_team)
	var match_mvp := int(all[0].pid) if not all.is_empty() else -1
	# Deathmatch: pódio com os 3 primeiros (o 1.º ao meio, como o MVP) e eu ao lado se não estiver lá
	if dm:
		all.sort_custom(func(a, b): return int(a.get("place", 99)) < int(b.get("place", 99)))
		mates = all.slice(0, 3)
		for q in all: if int(q.pid) == int(res.get("you", -1)) and not mates.has(q): mates.append(q)
		if not all.is_empty(): match_mvp = int(all[0].pid)
	if mates.is_empty(): return
	var n := mates.size()
	# ordem no ecrã: o MVP da equipa ao meio, os outros alternam esquerda/direita por pontuação
	var mid := (n - 1) / 2
	var slots := [mid]
	var k := 1
	while slots.size() < n:
		if mid - k >= 0: slots.append(mid - k)
		if slots.size() < n and mid + k < n: slots.append(mid + k)
		k += 1
	var order := []
	order.resize(n)
	for i in n: order[slots[i]] = mates[i]
	# palavra enorme atrás
	var word := "DRAW" if drawn else ("VICTORY" if won else "DEFEAT")
	if dm: word = place_word()
	var fd := UI.font("display")
	var wfs := UI.fit_size(fd, word, vs.x * 0.86, int(vs.y * (0.34 if short else 0.38)), 60)
	var big := UI.label(word, "display", wfs, Color(col, 0.92), HORIZONTAL_ALIGNMENT_CENTER)
	big.position = Vector2(0, vs.y * 0.075); big.size = Vector2(vs.x, wfs * 1.2)
	p.add_child(big)
	big.modulate.a = 0.0
	big.pivot_offset = Vector2(vs.x / 2.0, wfs * 0.6)
	big.scale = Vector2(1.08, 1.08)
	var bt := big.create_tween().set_parallel()
	bt.tween_property(big, "modulate:a", 1.0, 0.35)
	bt.tween_property(big, "scale", Vector2.ONE, 0.5).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_CUBIC)
	# cartões
	var by := vs.y - (66.0 if short else 80.0)
	var card_h := clampf(vs.y * 0.3, 150.0, 220.0)
	var gap := 14.0
	var cw := minf(232.0, (vs.x - 100.0 - gap * (n - 1)) / n)
	var card_top := by - 14.0 - card_h
	var x0 := (vs.x - (cw * n + gap * (n - 1))) / 2.0
	var centers := []
	var cards := []
	for i in n:
		var q: Dictionary = order[i]
		var c := MvpCard.new()
		c.data = q
		c.me = int(q.pid) == int(res.get("you", -1))
		c.mvp = i == mid
		c.match_mvp = int(q.pid) == match_mvp
		c.place = int(q.get("place", 0)) if dm else 0
		var lift := 18.0 if c.mvp else 0.0
		c.position = Vector2(x0 + i * (cw + gap), card_top - lift); c.size = Vector2(cw, card_h + lift)
		cards.append(c)
		centers.append(c.position.x + cw / 2.0)
	# agentes em 3D por cima dos cartões (os pés escondem-se atrás deles)
	var head_px := vs.y * (0.13 if short else 0.14)
	var feet_px := card_top + 26.0
	p.add_child(_lineup(order, centers, mid, Rect2(0, 0, vs.x, feet_px + 40.0), head_px, feet_px))
	for i in n:
		var c: MvpCard = cards[i]
		p.add_child(c)
		c.modulate.a = 0.0
		var y1 := c.position.y
		c.position.y += 24
		var tw := c.create_tween().set_parallel()
		tw.tween_interval(0.25 + 0.08 * absi(i - mid))
		tw.chain().tween_property(c, "modulate:a", 1.0, 0.25)
		tw.parallel().tween_property(c, "position:y", y1, 0.35).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_CUBIC)

## palco 3D com os agentes da equipa alinhados com os cartões (câmara calculada: x do cartão -> x no mundo)
func _lineup(order: Array, centers: Array, mid: int, r: Rect2, head_px: float, feet_px: float) -> Control:
	var sv := SubViewportContainer.new()
	sv.stretch = true
	sv.mouse_filter = Control.MOUSE_FILTER_IGNORE
	sv.position = r.position; sv.size = r.size
	var vp := SubViewport.new()
	vp.own_world_3d = true
	vp.transparent_bg = true
	vp.msaa_3d = Viewport.MSAA_2X
	sv.add_child(vp)
	var cam := Camera3D.new()
	cam.fov = 24
	var tall := 1.72
	var ppm := (feet_px - head_px) / tall
	var vh := r.size.y / ppm
	var dist := vh / (2.0 * tan(deg_to_rad(cam.fov) / 2.0))
	cam.position = Vector3(0, (feet_px - r.position.y) / ppm - vh / 2.0, dist)
	vp.add_child(cam)
	var env := WorldEnvironment.new()
	var e := Environment.new()
	e.background_mode = Environment.BG_CLEAR_COLOR
	e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	e.ambient_light_color = Color(0.45, 0.5, 0.62); e.ambient_light_energy = 0.75
	e.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	env.environment = e
	vp.add_child(env)
	var key := DirectionalLight3D.new(); key.rotation_degrees = Vector3(-22, 24, 0); key.light_energy = 1.6; key.light_color = Color(1.0, 0.96, 0.9)
	vp.add_child(key)
	var back := DirectionalLight3D.new(); back.rotation_degrees = Vector3(-15, 160, 0); back.light_energy = 0.9; back.light_color = col.lerp(Color.WHITE, 0.3)
	vp.add_child(back)
	for i in order.size():
		var q: Dictionary = order[i]
		var ag: Dictionary = Data.agent_by_key.get(str(q.get("agent", "")), Data.agents[i % Data.agents.size()])
		var av := Avatar.new(ag.look, Color(0, 0, 0, 0), false, true)
		vp.add_child(av)
		var head_y := 1.606 if av.sex == "m" else 1.556
		av.scale = Vector3.ONE * (RemotePlayer.HEAD_Y / (head_y * CharKit.SCALE))
		var wx: float = (float(centers[i]) - r.size.x / 2.0) / ppm
		var z := 0.35 if i == mid else 0.0
		# o MVP fica um pouco à frente: corrige o x para continuar por cima do cartão
		wx *= (dist - z) / dist
		av.position = Vector3(wx, 0, z)
		av.rotation_degrees = Vector3(0, -rad_to_deg(atan2(wx, dist)) * 0.6 + (-10.0 if i == mid else (8.0 if i < mid else -8.0)), 0)
		av.play("fold_arms" if i == mid or (won and i % 2 == 0) else "idle")
		av.anim.seek(fmod(i * 0.77, 1.5), true)
		if i == mid:
			var spot := SpotLight3D.new()
			spot.light_energy = 7.0; spot.spot_range = 7.0; spot.spot_angle = 24.0
			spot.light_color = UI.GOLD.lerp(Color.WHITE, 0.55)
			vp.add_child(spot)
			spot.look_at_from_position(Vector3(wx, 3.6, z + 1.4), Vector3(wx, 1.0, z))
		# entram a subir ligeiramente, do meio para fora
		av.position.y = -0.1
		var tw := av.create_tween()
		tw.tween_interval(0.12 * absi(i - mid))
		tw.tween_property(av, "position:y", 0.0, 0.4).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_CUBIC)
	return sv

# ------------------------------------------------------------------ 2. PROGRESSO
func _progress(p: Control, vs: Vector2) -> void:
	var short := vs.y < 640.0
	var top := 96.0 if short else 118.0
	var bottom := vs.y - (84.0 if short else 104.0)
	var lw := minf(vs.x * 0.5, 760.0)
	var lx := maxf(40.0, vs.x * 0.06)
	var xb := XpBlock.new()
	xb.rw = rw
	xb.position = Vector2(lx, top); xb.size = Vector2(lw, 120.0 if short else 140.0)
	p.add_child(xb)
	# XP por partes e moedas, a aparecer uma a uma
	var parts: Array = rw.get("parts", []) if rw.get("parts") is Array else []
	if parts.is_empty(): parts = [["Match XP", int(rw.get("xp", 0))]]
	var rows := []
	for q in parts: rows.append([str(q[0]).to_upper(), "+%s XP" % UI.money(int(q[1])), UI.TEXT])
	rows.append(["PRISM", "+◆ %s" % UI.money(int(rw.get("prism", 0))), UI.TEXT])
	if int(rw.get("rad", 0)) > 0: rows.append(["RADIANITE", "+%d" % int(rw.rad), CollectionScreen.RAD_COL])
	# mestria do agente usado (e o prémio novo, se subiu de nível); a Prática não conta
	var ms = rw.get("mastery")
	if ms is Dictionary and Data.agent_by_key.has(str(ms.get("agent", ""))):
		var ag: Dictionary = Data.agent_by_key[str(ms.agent)]
		var up := int(ms.get("lv", 1)) > int(ms.get("lv0", 1))
		rows.append(["%s MASTERY%s" % [str(ag.name), ("  ·  LEVEL %d" % int(ms.lv)) if up else ""], "+%s XP" % UI.money(int(ms.get("gain", 0))), Color(str(ag.color))])
		for nr in ms.get("rewards", []):
			var kind := str(nr.get("kind", ""))
			rows.append(["NEW " + ("PLAYER CARD" if kind == "card" else "TITLE"), Mastery.item_name(kind, str(nr.get("id", ""))).to_upper(), UI.GOLD])
	elif rw.get("dailyOff", false): rows.append(["AGENT MASTERY", "NOT IN PRACTICE", UI.TEXT3])
	# passe de temporada: barra que enche de escalão em escalão e os prémios dados agora
	var y := xb.position.y + xb.size.y + (14.0 if short else 26.0)
	var pa = rw.get("pass")
	if pa is Dictionary:
		var pb := PassBlock.new()
		pb.pa = pa
		pb.position = Vector2(lx, y - 8.0); pb.size = Vector2(lw, 50)
		p.add_child(pb)
		y += 68.0
		for g in pa.get("rewards", []):
			rows.append(["SEASON PASS  ·  TIER %d" % int(g.get("tier", 0)), Season.reward_name(g).to_upper(), UI.GOLD])
	elif rw.get("dailyOff", false): rows.append(["SEASON PASS", "NOT IN PRACTICE", UI.TEXT3])
	var rh := clampf((bottom - y) / rows.size(), 26.0, 46.0)
	var lbl := UI.caps("Earned this match", 13, UI.TEXT3)
	lbl.position = Vector2(lx, y - 20)
	p.add_child(lbl)
	for i in rows.size():
		var row := EarnRow.new()
		row.label = rows[i][0]; row.value = rows[i][1]; row.vcol = rows[i][2]
		row.position = Vector2(lx, y + i * rh); row.size = Vector2(minf(lw, 460.0), rh - 4.0)
		p.add_child(row)
		row.modulate.a = 0.0
		var tw := row.create_tween()
		tw.tween_interval(0.35 + 0.22 * i)
		tw.tween_callback(func(): Sfx.play("tap", -12.0))
		tw.tween_property(row, "modulate:a", 1.0, 0.18)
	# desafios do dia à direita
	var rx := lx + lw + maxf(40.0, vs.x * 0.04)
	var dp := DailyResult.new()
	dp.rw = rw
	dp.position = Vector2(rx, top); dp.size = Vector2(vs.x - rx - lx, bottom - top + 20.0)
	p.add_child(dp)

# ------------------------------------------------------------------ 3. RANK
func _rank(p: Control, vs: Vector2) -> void:
	var rk := RankStep.new()
	rk.rr = rw.get("rr", {})
	rk.position = Vector2(0, 70); rk.size = Vector2(vs.x, vs.y - 70.0 - (80.0 if vs.y < 640.0 else 96.0))
	p.add_child(rk)

# ------------------------------------------------------------------ 4. TABELA
func _board(p: Control, vs: Vector2) -> void:
	var short := vs.y < 640.0
	var players: Array = res.get("players", [])
	players = players.duplicate()
	players.sort_custom(func(a, b): return int(a.get("acs", 0)) > int(b.get("acs", 0)))
	var tw := minf(1040.0, vs.x - 100.0)
	var tx := (vs.x - tw) / 2.0
	var y := 82.0 if short else 96.0
	var bottom := vs.y - (78.0 if short else 96.0)
	var row_h := clampf((bottom - y - 30.0 - 10.0) / maxf(1.0, players.size()) - 3.0, 26.0, 44.0)
	var hdr := Row.new()
	hdr.header = true
	hdr.dm = dm
	hdr.position = Vector2(tx, y); hdr.size = Vector2(tw, 26)
	p.add_child(hdr)
	y += 30
	var y0 := y
	var mvp_pid := int(players[0].pid) if not players.is_empty() else -1
	# Deathmatch: uma só lista pelo lugar; só eu a verde
	if dm: players.sort_custom(func(a, b): return int(a.get("place", 99)) < int(b.get("place", 99)))
	for t in ([-1] if dm else [my_team, 1 - my_team]):
		for q in players:
			if not dm and int(q.team) != t: continue
			var r := Row.new()
			r.data = q; r.mate = (int(q.pid) == int(res.get("you", -1))) if dm else t == my_team; r.place = int(q.get("place", 0)) if dm else 0; r.dm = dm; r.me = int(q.pid) == int(res.get("you", -1)); r.mvp = int(q.pid) == mvp_pid
			r.position = Vector2(tx, y); r.size = Vector2(tw, row_h)
			p.add_child(r)
			r.modulate.a = 0.0
			var tn := r.create_tween()
			tn.tween_interval(0.1 + 0.035 * ((y - y0) / (row_h + 3.0)))
			tn.tween_property(r, "modulate:a", 1.0, 0.2)
			y += row_h + 3.0
		y += 10

# ==================================================================== componentes
class Glow extends Control:
	var col := Color.WHITE
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_IGNORE
	func _draw() -> void:
		var w := size.x
		var g := PackedColorArray([Color(col, 0.0), Color(col, 0.0), Color(col, 0.16), Color(col, 0.16)])
		draw_polygon(PackedVector2Array([Vector2(0, 260), Vector2(w, 260), Vector2(w, 0), Vector2(0, 0)]), g)

class Header extends Control:
	var word := ""       # Deathmatch: o lugar em vez de VICTORY/DEFEAT
	var won := false
	var drawn := false
	var col := Color.WHITE
	var score := ""
	var sub := ""
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_IGNORE
	func _draw() -> void:
		var fd := UI.font("display")
		var w := word if word != "" else ("DRAW" if drawn else ("VICTORY" if won else "DEFEAT"))
		draw_string(fd, Vector2(0, 30), w, HORIZONTAL_ALIGNMENT_LEFT, -1, 30, col)
		var ww := fd.get_string_size(w, HORIZONTAL_ALIGNMENT_LEFT, -1, 30).x
		draw_string(fd, Vector2(ww + 16, 30), score, HORIZONTAL_ALIGNMENT_LEFT, -1, 26, UI.TEXT)
		draw_string(UI.font("cond"), Vector2(1, 50), sub, HORIZONTAL_ALIGNMENT_LEFT, size.x, 13, UI.TEXT3)

## separadores dos passos: número + nome; o atual sublinhado; os que ficaram para trás a cinzento; toque salta
class StepTabs extends Control:
	var screen: ResultScreen
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_STOP
	func _gui_input(e: InputEvent) -> void:
		if UI.tap_up(e):
			var n := screen.steps.size()
			var i := clampi(int(Menu.tap_x(e) / (size.x / n)), 0, n - 1)
			if i != screen.step:
				Sfx.play("select", -8.0)
				screen.show_step(i)
	func _draw() -> void:
		var n := screen.steps.size()
		var w := size.x / n
		var fc := UI.font("cond")
		for i in n:
			var on := i == screen.step
			var past := i < screen.step
			var x := i * w
			var label := "%d  %s" % [i + 1, str(ResultScreen.STEP_NAMES[screen.steps[i]])]
			draw_string(fc, Vector2(x, 26), label, HORIZONTAL_ALIGNMENT_CENTER, w, 16, UI.TEXT if on else (UI.TEXT2 if past else UI.TEXT3))
			if on: draw_rect(Rect2(x + w / 2.0 - 22, size.y - 6, 44, 3), screen.col)
			if i < n - 1:
				var cx := x + w
				draw_polyline(PackedVector2Array([Vector2(cx - 3, 15), Vector2(cx + 1, 20), Vector2(cx - 3, 25)]), Color(UI.TEXT3, 0.6), 1.5, true)

## barra fina no fundo do botão NEXT: quanto falta para avançar sozinho
class AutoBar extends Control:
	var screen: ResultScreen
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_IGNORE
	func _process(_d: float) -> void: queue_redraw()
	func _draw() -> void:
		var f := screen.auto_frac()
		if f > 0.0: draw_rect(Rect2(0, 0, size.x * clampf(f, 0.0, 1.0), size.y), Color(UI.TEXT, 0.5))

## cartão de um colega no passo MVP: agente, nome, pontuação grande e K / D / A; o MVP com placa dourada
class MvpCard extends Control:
	var data := {}
	var me := false
	var mvp := false
	var match_mvp := false
	var place := 0       # Deathmatch: lugar (a placa diz 1ST PLACE / 2ND…)
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_IGNORE
	func _draw() -> void:
		var ag: Dictionary = Data.agent_by_key.get(str(data.get("agent", "")), {})
		var ac := Color(str(ag.get("color", "#9aa4b2")))
		var r := Rect2(Vector2.ZERO, size)
		var pts := UI.chamfer_points(r, 14, [true, false, true, false])
		draw_colored_polygon(pts, Color(0.05, 0.06, 0.085, 0.95) if not mvp else Color(0.09, 0.08, 0.05, 0.96))
		if mvp:
			var cs := PackedColorArray()
			for v in pts: cs.append(Color(UI.GOLD, 0.16 * (1.0 - v.y / size.y)))
			draw_polygon(pts, cs)
		var o := pts.duplicate(); o.append(pts[0])
		draw_polyline(o, Color(UI.GOLD, 0.8) if mvp else (Color(UI.ALLY, 0.7) if me else Color(1, 1, 1, 0.1)), 2.0 if (mvp or me) else 1.0, true)
		draw_rect(Rect2(14, 0, size.x - 28, 3), UI.GOLD if mvp else ac)
		var fc := UI.font("cond")
		var fd := UI.font("display")
		var fb := UI.font("body")
		var w := size.x
		var y := 30.0 if not mvp else 48.0
		if mvp:
			var plate := ("%s PLACE" % UI.ordinal(place).to_upper()) if place > 0 else ("MATCH MVP" if match_mvp else "TEAM MVP")
			var pw := fd.get_string_size(plate, HORIZONTAL_ALIGNMENT_LEFT, -1, 20).x + 28
			var pr := Rect2((w - pw) / 2.0, -14, pw, 30)
			draw_colored_polygon(UI.chamfer_points(pr, 8, [true, false, true, false]), UI.GOLD)
			draw_string(fd, Vector2(pr.position.x, pr.position.y + 23), plate, HORIZONTAL_ALIGNMENT_CENTER, pw, 20, UI.INK)
		draw_string(fc, Vector2(0, y), str(ag.get("name", "?")).to_upper(), HORIZONTAL_ALIGNMENT_CENTER, w, 13, ac)
		var nm := str(data.get("name", "")).replace(" (bot)", "")
		draw_string(fb, Vector2(8, y + 24), nm, HORIZONTAL_ALIGNMENT_CENTER, w - 16, UI.fit_size(fb, nm, w - 16, 18, 12), UI.TEXT if me else UI.TEXT2)
		# de baixo para cima, para caber em cartões baixos (telemóvel): K/D/A, pontuação e os rótulos se houver espaço
		var hh := size.y - (18.0 if mvp else 0.0)
		var k := clampf(hh / 220.0, 0.7, 1.0)
		var yb := size.y - 14.0
		var kl := yb - 24.0 * k - 6.0
		var sb := kl - 16.0
		var sl := sb - 44.0 * k * 0.78 - 6.0
		# cartões altos: o bloco sobe para o meio do espaço que sobra por baixo do nome
		var free_top := y + 30.0
		var lift := maxf(0.0, (sl - 12.0 - free_top) / 2.0)
		yb -= lift; kl -= lift; sb -= lift; sl -= lift
		var kda := "%d / %d / %d" % [int(data.get("k", 0)), int(data.get("d", 0)), int(data.get("a", 0))]
		draw_string(fd, Vector2(0, yb), kda, HORIZONTAL_ALIGNMENT_CENTER, w, int(24 * k), UI.TEXT)
		draw_string(UI.font("condsp"), Vector2(0, kl), "K / D / A", HORIZONTAL_ALIGNMENT_CENTER, w, 13, UI.TEXT3)
		draw_string(fd, Vector2(0, sb), str(int(data.get("acs", 0))), HORIZONTAL_ALIGNMENT_CENTER, w, int(44 * k), UI.GOLD if mvp else UI.TEXT)
		if sl - 11.0 > free_top: draw_string(UI.font("condsp"), Vector2(0, sl), "SCORE", HORIZONTAL_ALIGNMENT_CENTER, w, 13, UI.TEXT3)
		if me: draw_string(UI.font("condsp"), Vector2(0, y), "YOU", HORIZONTAL_ALIGNMENT_RIGHT, w - 14, 13, UI.ALLY)

## nível da conta: emblema com o número, barra de XP que enche (passa de nível se for o caso) e o XP ganho
class XpBlock extends Control:
	var rw := {}
	var t := 0.0
	var _lvl := 1
	var _in := 0.0       # XP dentro do nível que está a ser mostrado
	var _flash := 0.0
	var _l0 := 1
	var _x0 := 0.0
	var _gain := 0.0
	const DELAY := 0.5
	const DUR := 2.4
	func _ready() -> void:
		mouse_filter = Control.MOUSE_FILTER_IGNORE
		_gain = float(rw.get("xp", 0))
		if rw.has("level0"):
			_l0 = int(rw.level0); _x0 = float(rw.get("xp0", 0))
		else:
			# servidor antigo: só o nível final; a barra enche dentro dele
			_l0 = int(Net.profile.get("level", 1)); _x0 = maxf(0.0, float(Net.profile.get("xp", 0)) - _gain)
		_lvl = _l0; _in = _x0
	static func need(l: int) -> float: return 2000.0 + l * 250.0
	func _process(d: float) -> void:
		t += d
		_flash = maxf(0.0, _flash - d * 1.6)
		var e := clampf((t - DELAY) / DUR, 0.0, 1.0)
		e = 1.0 - pow(1.0 - e, 3.0)
		var tot := _x0 + _gain * e
		var l := _l0
		while tot >= need(l) and l < _l0 + 50:
			tot -= need(l); l += 1
		if l > _lvl:
			_flash = 1.0
			Sfx.play("tierup", -4.0)
		elif e < 1.0 and int(tot / 400.0) != int(_in / 400.0): Sfx.play("count", -14.0, 1.0 + 0.25 * e, false)
		_lvl = l; _in = tot
		queue_redraw()
	func _draw() -> void:
		var fd := UI.font("display")
		var fc := UI.font("cond")
		var h := size.y
		var bs := minf(h * 0.72, 104.0)
		# emblema do nível
		var br := Rect2(0, (h - bs) / 2.0 - 8.0, bs, bs)
		var pts := UI.chamfer_points(br, 14, [true, false, true, false])
		draw_colored_polygon(pts, Color(UI.ALLY, 0.14 + 0.4 * _flash))
		var o := pts.duplicate(); o.append(pts[0])
		draw_polyline(o, UI.ALLY, 2.0, true)
		draw_string(UI.font("condsp"), Vector2(br.position.x, br.position.y + 22), "LEVEL", HORIZONTAL_ALIGNMENT_CENTER, bs, 13, UI.TEXT2)
		draw_string(fd, Vector2(br.position.x, br.end.y - 16), str(_lvl), HORIZONTAL_ALIGNMENT_CENTER, bs, int(bs * 0.48), UI.TEXT)
		# barra
		var x := bs + 26.0
		var w := size.x - x
		var nd := need(_lvl)
		draw_string(fc, Vector2(x, br.position.y + 16), "ACCOUNT LEVEL", HORIZONTAL_ALIGNMENT_LEFT, -1, 13, UI.TEXT3)
		draw_string(fd, Vector2(x, br.position.y + 16), "+%s XP" % UI.money(int(_gain)), HORIZONTAL_ALIGNMENT_RIGHT, w, 30, UI.GOLD)
		var by := br.position.y + bs * 0.52
		draw_rect(Rect2(x, by, w, 14), Color(1, 1, 1, 0.08))
		# o que já tinha (claro) e o que ganhou agora (teal) no nível inicial; nos níveis seguintes é tudo ganho
		var before := _x0 if _lvl == _l0 else 0.0
		draw_rect(Rect2(x, by, w * clampf(before / nd, 0.0, 1.0), 14), Color(UI.TEXT, 0.55))
		draw_rect(Rect2(x + w * clampf(before / nd, 0.0, 1.0), by, w * clampf((_in - before) / nd, 0.0, 1.0), 14), UI.ALLY)
		if _flash > 0.0: draw_rect(Rect2(x, by - 3, w, 20), Color(1, 1, 1, 0.25 * _flash))
		draw_string(fc, Vector2(x, by + 36), "%s / %s XP" % [UI.money(int(_in)), UI.money(int(nd))], HORIZONTAL_ALIGNMENT_LEFT, -1, 15, UI.TEXT2)
		if _lvl > _l0:
			var a := 0.6 + 0.4 * sin(t * 6.0)
			draw_string(fd, Vector2(x, by + 38), "LEVEL UP", HORIZONTAL_ALIGNMENT_RIGHT, w, 22, Color(UI.ALLY, a))
		else:
			draw_string(fc, Vector2(x, by + 36), "%s XP TO LEVEL %d" % [UI.money(int(nd - _in)), _lvl + 1], HORIZONTAL_ALIGNMENT_RIGHT, w, 14, UI.TEXT3)

## passe de temporada no fim da partida: barra do escalão que enche do antes ao depois (passa de escalão com brilho)
class PassBlock extends Control:
	var pa := {}
	var t := 0.0
	var _tier := 1
	var _flash := 0.0
	func _ready() -> void:
		mouse_filter = Control.MOUSE_FILTER_IGNORE
		_tier = int(pa.get("tier0", 1))
	func _process(d: float) -> void:
		t += d
		_flash = maxf(0.0, _flash - d * 1.6)
		queue_redraw()
	func _draw() -> void:
		var fc := UI.font("cond")
		var fd := UI.font("display")
		var e := clampf((t - 1.0) / 2.4, 0.0, 1.0)
		e = 1.0 - pow(1.0 - e, 3.0)
		var xp := lerpf(float(pa.get("xp0", 0)), float(pa.get("xp", 0)), e)
		# escalão e XP dentro dele (mesmas contas do servidor)
		var tier := 1
		var acc := 0.0
		var mx := Season.max_tier()
		while tier < mx and xp >= acc + Season.cost(tier + 1):
			acc += Season.cost(tier + 1)
			tier += 1
		if tier > _tier:
			_tier = tier
			_flash = 1.0
			Sfx.play("tierup", -5.0)
		var need := float(Season.cost(tier + 1)) if tier < mx else 1.0
		var k := clampf((xp - acc) / need, 0.0, 1.0) if tier < mx else 1.0
		Mastery.draw_badge(self, Vector2(20, 24), 18, tier, UI.GOLD)
		var x := 50.0
		var w := size.x - x
		draw_string(fc, Vector2(x, 14), str(Season.data().get("short", "SEASON")) + "  ·  SEASON PASS", HORIZONTAL_ALIGNMENT_LEFT, -1, 13, UI.GOLD)
		draw_string(fd, Vector2(x, 16), "+%s XP" % UI.money(int(pa.get("gain", 0))), HORIZONTAL_ALIGNMENT_RIGHT, w, 18, UI.GOLD)
		draw_rect(Rect2(x, 24, w, 8), Color(1, 1, 1, 0.08))
		draw_rect(Rect2(x, 24, w * k, 8), UI.GOLD)
		if _flash > 0.0: draw_rect(Rect2(x, 21, w, 14), Color(1, 1, 1, 0.3 * _flash))
		var up := tier > int(pa.get("tier0", 1))
		var txt := ("TIER %d  ·  %s / %s XP" % [tier, UI.money(int(xp - acc)), UI.money(int(need))]) if tier < mx else "TIER %d  ·  ALL REWARDS EARNED" % tier
		if up: txt = "TIER UP  ·  " + txt
		draw_string(fc, Vector2(x, 48), txt, HORIZONTAL_ALIGNMENT_LEFT, -1, 13, UI.TEXT if up else UI.TEXT2)

class EarnRow extends Control:
	var label := ""
	var value := ""
	var vcol := UI.TEXT
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_IGNORE
	func _draw() -> void:
		var fc := UI.font("cond")
		var cy := size.y / 2.0 + 6.0
		draw_rect(Rect2(0, size.y - 1, size.x, 1), Color(1, 1, 1, 0.07))
		draw_string(fc, Vector2(0, cy), label, HORIZONTAL_ALIGNMENT_LEFT, -1, 15, UI.TEXT2)
		draw_string(UI.font("display"), Vector2(0, cy + 2), value, HORIZONTAL_ALIGNMENT_RIGHT, size.x, 20, vcol)

## desafios do dia no fim da partida: a barra anda do antes para o depois; os que acabaram agora ganham carimbo
class DailyResult extends Control:
	var rw := {}
	var t := 0.0
	var _rung := {}
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_IGNORE
	func _process(d: float) -> void:
		t += d
		queue_redraw()
	func _draw() -> void:
		var fc := UI.font("cond")
		var fb := UI.font("body")
		var fd := UI.font("display")
		draw_string(fc, Vector2(0, 12), "DAILY & WEEKLY", HORIZONTAL_ALIGNMENT_LEFT, -1, 13, UI.TEXT3)
		if rw.get("dailyOff", false):
			draw_string(fb, Vector2(0, 48), "Challenges and missions don't count in Practice.", HORIZONTAL_ALIGNMENT_LEFT, size.x, 16, UI.TEXT2)
			return
		var list: Array = (rw.get("daily", []) if rw.get("daily") is Array else []) + (rw.get("weekly", []) if rw.get("weekly") is Array else [])
		if list.is_empty():
			draw_string(fb, Vector2(0, 48), "No challenges today.", HORIZONTAL_ALIGNMENT_LEFT, size.x, 16, UI.TEXT3)
			return
		var dx := int(rw.get("dailyXp", 0)) + int(rw.get("weeklyXp", 0))
		if dx > 0: draw_string(fc, Vector2(0, 12), "+%s XP" % UI.money(dx), HORIZONTAL_ALIGNMENT_RIGHT, size.x, 14, UI.GOLD)
		var y := 24.0
		var rh := minf(84.0, (size.y - y) / list.size())
		var nd := (rw.get("daily", []) as Array).size() if rw.get("daily") is Array else 0
		for i in list.size():
			var c: Dictionary = list[i]
			var r := Rect2(0, y, size.x, rh - 8.0)
			var goal := maxf(1.0, float(c.get("goal", 1)))
			var b0 := float(c.get("before", c.get("prog", 0)))
			var b1 := float(c.get("prog", 0))
			# cada linha anima depois da anterior
			var e := clampf((t - 0.8 - i * 0.35) / 0.9, 0.0, 1.0)
			e = 1.0 - pow(1.0 - e, 3.0)
			var cur := lerpf(b0, b1, e)
			var fresh := bool(c.get("now", false))
			var ok := bool(c.get("done", false)) and (not fresh or e >= 1.0)
			if fresh and e >= 1.0 and not _rung.has(i):
				_rung[i] = true
				Sfx.play("confirm", -6.0)
			draw_colored_polygon(UI.chamfer_points(r, 10, [true, false, true, false]), Color(UI.ALLY, 0.1) if ok else Color(1, 1, 1, 0.045))
			var mid := r.position.y + r.size.y * 0.5 - 2.0
			var txt := str(c.get("text", ""))
			var xp_t := "+%s XP" % UI.money(int(c.get("xp", 0)))
			var xw := fc.get_string_size(xp_t, HORIZONTAL_ALIGNMENT_LEFT, -1, 15).x
			draw_string(fb, Vector2(16, mid), txt, HORIZONTAL_ALIGNMENT_LEFT, size.x - xw - 48, UI.fit_size(fb, txt, size.x - xw - 48, 17, 12), UI.TEXT)
			draw_string(fc, Vector2(0, mid), xp_t, HORIZONTAL_ALIGNMENT_RIGHT, size.x - 16, 15, UI.ALLY if ok else UI.GOLD)
			if i >= nd: draw_string(UI.font("condsp"), Vector2(16, r.position.y + 14), "WEEKLY", HORIZONTAL_ALIGNMENT_LEFT, -1, 13, UI.ALLY)
			var cnt := "%s / %s" % [UI.money(int(round(cur))), UI.money(int(goal))]
			var cw := fc.get_string_size(cnt, HORIZONTAL_ALIGNMENT_LEFT, -1, 14).x
			var bw := size.x - 32 - cw - 16
			var by := mid + 12.0
			draw_rect(Rect2(16, by, bw, 5), Color(1, 1, 1, 0.08))
			draw_rect(Rect2(16, by, bw * b0 / goal, 5), Color(UI.TEXT, 0.45))
			draw_rect(Rect2(16 + bw * b0 / goal, by, bw * maxf(0.0, cur - b0) / goal, 5), UI.ALLY)
			draw_string(fc, Vector2(0, by + 6), cnt, HORIZONTAL_ALIGNMENT_RIGHT, size.x - 16, 14, UI.TEXT2)
			# carimbo «COMPLETED» quando acaba agora
			if fresh and e >= 1.0:
				var a := clampf((t - 0.8 - i * 0.35 - 0.9) / 0.2, 0.0, 1.0)
				var st := "COMPLETED"
				var sw := fd.get_string_size(st, HORIZONTAL_ALIGNMENT_LEFT, -1, 18).x + 20
				var sr := Rect2(size.x - 16 - xw - 16 - sw, r.position.y + 6, sw, 24)
				draw_colored_polygon(UI.chamfer_points(sr, 6, [true, false, true, false]), Color(UI.GOLD, 0.92 * a))
				draw_string(fd, Vector2(sr.position.x, sr.position.y + 19), st, HORIZONTAL_ALIGNMENT_CENTER, sw, 18, Color(UI.INK, a))
			y += rh

## rank do competitivo: emblema próprio (escudo com a cor do escalão e marcas da divisão), barra de RR que anda
## do valor de antes ao novo; a subir de divisão enche até 100 e muda o emblema com PROMOTED (a descer, DEMOTED)
class RankStep extends Control:
	var rr := {}
	var t := 0.0
	var _r := 0
	var _val := 0.0
	var _splash := 0.0
	var _phase := 0        # 0 = primeira parte da barra, 1 = depois da mudança de divisão
	var _sound := false
	const TIER_COL := ["8d8f94", "b07a4a", "c4ccd6", "f5c451", "39c7b8", "c58cf5", "3fd68a", "ff5468", "fff2b8"]
	func _ready() -> void:
		mouse_filter = Control.MOUSE_FILTER_IGNORE
		var fr: Dictionary = rr.get("from", {}) if rr.get("from") is Dictionary else {}
		_r = int(fr.get("r", rr.get("r", 6)))
		_val = float(fr.get("rr", maxi(0, int(rr.get("rr", 0)) - int(rr.get("delta", 0)))))
	static func tier_col(r: int) -> Color: return Color(TIER_COL[clampi(r / 3, 0, TIER_COL.size() - 1)])
	static func rname(r: int) -> String:
		const N := ["Iron", "Bronze", "Silver", "Gold", "Platinum", "Diamond", "Ascendant", "Immortal"]
		return "Radiant" if r >= 24 else "%s %d" % [N[r / 3], r % 3 + 1]
	func _process(d: float) -> void:
		t += d
		_splash = maxf(0.0, _splash - d * 0.5)
		var fr: Dictionary = rr.get("from", {}) if rr.get("from") is Dictionary else {}
		var v0 := float(fr.get("rr", _val))
		var v1 := float(rr.get("rr", 0))
		var up := bool(rr.get("up", false))
		var down := bool(rr.get("down", false))
		var e := clampf((t - 0.6) / 1.4, 0.0, 1.0)
		e = 1.0 - pow(1.0 - e, 3.0)
		if up or down:
			var edge := 100.0 if up else 0.0
			if t < 2.0:
				_val = lerpf(v0, edge, e)
			else:
				if _phase == 0:
					_phase = 1; _splash = 1.0; _r = int(rr.get("r", _r))
					Sfx.play("lock" if up else "round_lose", -2.0)
				var e2 := clampf((t - 2.5) / 1.0, 0.0, 1.0)
				e2 = 1.0 - pow(1.0 - e2, 3.0)
				_val = lerpf(100.0 - edge, v1, e2)
		else:
			_val = lerpf(v0, v1, e)
			if e >= 1.0 and not _sound:
				_sound = true
				Sfx.play("confirm" if int(rr.get("delta", 0)) >= 0 else "deny", -6.0)
		queue_redraw()
	func _draw() -> void:
		var fd := UI.font("display")
		var fc := UI.font("cond")
		var cx := size.x / 2.0
		var es := minf(size.y * 0.42, 190.0)
		var pop := 1.0 + 0.18 * _splash
		# tudo ao meio da altura: emblema, nome, barra
		var block := es * 1.1 + 40.0 + 26.0 + 44.0
		var ec := Vector2(cx, maxf(0.0, (size.y - block) / 2.0) + es * 0.55)
		_emblem(ec, es * pop, _r)
		var ny := ec.y + es * 0.62 + 52.0
		draw_string(fd, Vector2(0, ny), rname(_r).to_upper(), HORIZONTAL_ALIGNMENT_CENTER, size.x, 46, tier_col(_r).lerp(UI.TEXT, 0.25))
		var d := int(rr.get("delta", 0))
		var dcol := UI.ALLY if d >= 0 else UI.ENEMY
		var bw := minf(560.0, size.x * 0.5)
		var by := ny + 26.0
		draw_rect(Rect2(cx - bw / 2.0, by, bw, 12), Color(1, 1, 1, 0.08))
		draw_rect(Rect2(cx - bw / 2.0, by, bw * clampf(_val / 100.0, 0.0, 1.0), 12), tier_col(_r))
		draw_string(fc, Vector2(cx - bw / 2.0, by + 34), "%d / 100 RR" % int(round(_val)), HORIZONTAL_ALIGNMENT_LEFT, -1, 16, UI.TEXT2)
		draw_string(fd, Vector2(cx - bw / 2.0, by + 38), "%s%d RR" % ["+" if d >= 0 else "−", absi(d)], HORIZONTAL_ALIGNMENT_RIGHT, bw, 30, dcol)
		# fita por cima da ponta de baixo do emblema: PROMOTED (dourada) ou DEMOTED (vermelha); fica depois do salto
		if _phase == 1:
			var up := bool(rr.get("up", false))
			var word := "PROMOTED" if up else "DEMOTED"
			var a := clampf((1.0 - _splash) * 4.0, 0.0, 1.0)
			var pw := fd.get_string_size(word, HORIZONTAL_ALIGNMENT_LEFT, -1, 30).x + 44.0
			var pr := Rect2(cx - pw / 2.0, ec.y + es * pop * 0.5 - 30.0, pw, 42)
			draw_colored_polygon(UI.chamfer_points(pr, 10, [true, false, true, false]), Color(UI.GOLD if up else UI.ENEMY, a))
			draw_string(fd, Vector2(pr.position.x, pr.position.y + 33), word, HORIZONTAL_ALIGNMENT_CENTER, pw, 30, Color(UI.INK, a))
	## escudo de 6 lados com a cor do escalão, faixa interior escura e 1-3 divisas da divisão (Radiante: estrela)
	func _emblem(c: Vector2, s: float, r: int) -> void:
		var tc := tier_col(r)
		var h := s * 0.5
		var w := s * 0.42
		var outer := PackedVector2Array([c + Vector2(0, -h), c + Vector2(w, -h * 0.55), c + Vector2(w, h * 0.3), c + Vector2(0, h), c + Vector2(-w, h * 0.3), c + Vector2(-w, -h * 0.55)])
		draw_colored_polygon(outer, tc.darkened(0.35))
		var inner := PackedVector2Array()
		for v in outer: inner.append(c + (v - c) * 0.78)
		var cs := PackedColorArray()
		for v in inner: cs.append(tc.lerp(Color.WHITE, 0.15).darkened(0.1 + 0.4 * (v.y - c.y + h) / (2.0 * h)))
		draw_polygon(inner, cs)
		var o := outer.duplicate(); o.append(outer[0])
		draw_polyline(o, tc.lightened(0.35), 3.0, true)
		if r >= 24:
			var st := PackedVector2Array()
			for k in 10:
				var ang := -PI / 2.0 + k * PI / 5.0
				st.append(c + Vector2(cos(ang), sin(ang)) * (s * (0.2 if k % 2 == 0 else 0.09)))
			draw_colored_polygon(st, Color.WHITE)
			return
		# divisas (1 a 3) empilhadas ao centro
		var div := r % 3 + 1
		for k in div:
			var yy := c.y + h * 0.18 - k * s * 0.13 + (div - 1) * s * 0.065
			var cw := s * 0.2
			var ch := PackedVector2Array([Vector2(c.x - cw, yy), Vector2(c.x, yy - cw * 0.55), Vector2(c.x + cw, yy), Vector2(c.x + cw, yy + s * 0.05), Vector2(c.x, yy - cw * 0.55 + s * 0.05), Vector2(c.x - cw, yy + s * 0.05)])
			draw_colored_polygon(ch, Color(1, 1, 1, 0.92))

class Row extends Control:
	var data := {}
	var place := 0       # Deathmatch: lugar à frente do agente
	var dm := false      # Deathmatch: sem FB, TR nem P/D (não há rondas, trocas nem spike)
	var header := false
	var mate := true
	var me := false
	var mvp := false
	const COLS := [["", 0.0], ["ACS", 0.40], ["K", 0.48], ["D", 0.53], ["A", 0.58], ["DMG", 0.64], ["HS%", 0.72], ["FB", 0.79], ["TR", 0.85], ["P/D", 0.91]]
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_IGNORE
	func _draw() -> void:
		var f := UI.font("cond")
		if header:
			for c in (COLS.slice(0, 7) if dm else COLS): if c[0] != "": draw_string(f, Vector2(size.x * c[1], 18), c[0], HORIZONTAL_ALIGNMENT_LEFT, -1, 15, UI.TEXT3)
			return
		var c := UI.ALLY if mate else UI.ENEMY
		draw_rect(Rect2(Vector2.ZERO, size), Color(c, 0.13 if me else 0.07))
		draw_rect(Rect2(0, 0, 3, size.y), c)
		var ag: Dictionary = Data.agent_by_key.get(str(data.get("agent", "")), {})
		var x := 14.0
		if place > 0:
			draw_string(f, Vector2(x, size.y / 2.0 + 7), UI.ordinal(place).to_upper(), HORIZONTAL_ALIGNMENT_LEFT, 40, 17, UI.GOLD if place == 1 else UI.TEXT2)
			x += 42
		if not ag.is_empty():
			draw_string(f, Vector2(x, size.y / 2.0 + 6), str(ag.name).to_upper(), HORIZONTAL_ALIGNMENT_LEFT, 110, 16, Color(ag.color))
		x += 110
		draw_string(f, Vector2(x, size.y / 2.0 + 7), str(data.get("name", "")), HORIZONTAL_ALIGNMENT_LEFT, size.x * 0.40 - x - 60, 18, UI.TEXT if me else UI.TEXT2)
		if mvp: draw_string(f, Vector2(size.x * 0.40 - 54, size.y / 2.0 + 6), "MVP", HORIZONTAL_ALIGNMENT_LEFT, -1, 16, UI.GOLD)
		var hits := int(data.get("hs", 0)) + int(data.get("bodyHits", 0)) + int(data.get("legs", 0))
		var hs := 100.0 * float(data.get("hs", 0)) / maxf(1.0, float(hits))
		var vals := [str(int(data.get("acs", 0))), str(int(data.get("k", 0))), str(int(data.get("d", 0))), str(int(data.get("a", 0))), str(int(data.get("dmg", 0))), "%d%%" % int(hs), str(int(data.get("fb", 0))), str(int(data.get("tr", 0))), "%d/%d" % [int(data.get("plants", 0)), int(data.get("defuses", 0))]]
		for i in (6 if dm else vals.size()):
			draw_string(f, Vector2(size.x * COLS[i + 1][1], size.y / 2.0 + 7), vals[i], HORIZONTAL_ALIGNMENT_LEFT, -1, 18, UI.TEXT)
