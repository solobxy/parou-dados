class_name AgentSelect
extends Control
## Escolha de agente antes da partida (como no Valorant): tempo, escolhas da equipa à esquerda,
## agente em grande ao centro (3D), papel e habilidades à direita, grelha em baixo e LOCK IN.
## Tudo é desenhado numa grelha escalada pelo tamanho físico do ecrã (Settings.ui_factor), para que
## num telemóvel os textos tenham o mesmo tamanho real que nos menus. As habilidades aparecem como
## ícones; tocar num mostra o nome e a descrição (o essencial à vista, o detalhe ao toque).

var view: MatchView
var chosen := ""
var ab_slot := "e"
var box: Control
var stage: TextureRect
var vp: SubViewport
var av: Avatar
var rim: SpotLight3D
var name3d: Label3D
var timer_l: Label
var _was_locked := false

func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_STOP
	visibility_changed.connect(_vis)

func _vis() -> void:
	if vp: vp.render_target_update_mode = SubViewport.UPDATE_ALWAYS if is_visible_in_tree() else SubViewport.UPDATE_DISABLED

func _process(_d: float) -> void:
	if not visible or view == null or timer_l == null or not is_instance_valid(timer_l): return
	var left := (view.phase_end - view.server_tick_now()) / view.T
	var s := maxi(0, int(ceil(left)))
	timer_l.text = str(s)
	timer_l.add_theme_color_override("font_color", UI.ENEMY if s <= 5 else UI.TEXT)

func refresh() -> void:
	if view == null: return
	var mine: Dictionary = view.roster.get(view.me, {})
	if chosen == "": chosen = str(mine.get("agent", "")) if mine.get("agent") else Data.agents[0].key
	var locked := bool(mine.get("locked", false))
	var just_locked := locked and not _was_locked
	_was_locked = locked
	var f := Settings.ui_factor()
	var S := get_viewport_rect().size / f
	if box == null:
		var bg := ColorRect.new()
		bg.color = UI.INK
		bg.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		bg.mouse_filter = Control.MOUSE_FILTER_IGNORE
		add_child(bg)
		box = Control.new()
		box.mouse_filter = Control.MOUSE_FILTER_IGNORE
		add_child(box)
	box.scale = Vector2(f, f)
	box.size = S
	for c in box.get_children():
		if c != stage: c.queue_free()
	var W := S.x; var H := S.y
	var ag: Dictionary = Data.agent_by_key[chosen]
	var col := Color(ag.color)
	# ---- medidas (tudo a partir do espaço real)
	var n := Data.agents.size()
	var lock_h := 52.0
	var lock_y := H - lock_h - 10.0
	# com muitos agentes (20) a grelha passa a 2 filas, como no Valorant
	var grows := 1 if n <= 14 else 2
	var per := int(ceil(float(n) / grows))
	var ts := clampf(minf((W - 56.0 - (per - 1) * 8.0) / per, H * (0.15 if grows == 1 else 0.11)), 52.0, 86.0)
	var gy := lock_y - 10.0 - ts * grows - 6.0 * (grows - 1)
	var lw := clampf(W * 0.2, 200.0, 260.0)
	var rw := clampf(W * 0.3, 300.0, 420.0)
	var rx := W - rw - 24.0
	var top := 104.0
	var st_y := 24.0 + 64.0
	_stage(Rect2(28.0 + lw, st_y, rx - 28.0 - lw, gy - 4.0 - st_y), f)
	# ---- topo
	var cap := UI.caps("Choose your agent", 15, UI.TEXT2)
	cap.position = Vector2(0, 10); cap.size = Vector2(W, 20); cap.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	box.add_child(cap)
	timer_l = UI.label("20", "display", 40, UI.TEXT, HORIZONTAL_ALIGNMENT_CENTER)
	timer_l.position = Vector2(W / 2.0 - 60, 24); timer_l.size = Vector2(120, 44)
	box.add_child(timer_l)
	var map_y := 24.0 + timer_l.get_minimum_size().y - 2.0
	var atk := view.side() == "atk"
	var mapl := UI.caps(str(Data.map.meta.name) + "  ·  " + ("DEATHMATCH" if view.dm() else ("ATTACK" if atk else "DEFEND")), 15, UI.GOLD if view.dm() else (UI.ENEMY if atk else UI.ALLY))
	mapl.position = Vector2(0, map_y); mapl.size = Vector2(W, 20); mapl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	box.add_child(mapl)
	# ---- equipa (esquerda)
	var mates := []
	for pid in view.roster:
		if view.is_mate(int(pid)): mates.append(pid)   # Deathmatch: só eu
	var rh := clampf((gy - 12.0 - top) / maxf(1.0, mates.size()) - 8.0, 40.0, 58.0)
	var y := top
	for pid in mates:
		var r: Dictionary = view.roster[pid]
		var row := TeamRow.new()
		row.position = Vector2(24, y); row.size = Vector2(lw, rh)
		row.name_ = str(r.get("name", "?")); row.agent = Data.agent_by_key.get(str(r.get("agent", "")), {})
		row.locked = bool(r.get("locked", false)); row.me = int(pid) == view.me
		row.ml = int(r.get("ml", 0)); row.title = Mastery.title_text(str(r.get("title", "")))
		box.add_child(row)
		y += rh + 8.0
	# ---- detalhes (direita): papel, nome, (história se couber), habilidades
	var role := UI.caps(str(ag.role), 15, col)
	role.position = Vector2(rx, top)
	box.add_child(role)
	var fd := UI.font("display")
	var nsz := UI.fit_size(fd, str(ag.name), rw, int(clampf(H * 0.1, 44.0, 64.0)))
	var nm := UI.label(str(ag.name), "display", nsz, col)
	nm.position = Vector2(rx - 3, top + 14)
	box.add_child(nm)
	var yy := nm.position.y + nm.get_minimum_size().y + 4.0
	var ib := clampf(H * 0.095, 46.0, 58.0)
	var need := ib + 12.0 + 28.0 + 3.0 * 21.0      # ícones + nome + 3 linhas de descrição
	if gy - 12.0 - yy - need > 80.0:
		var bio := UI.label(str(ag.bio), "medium", 16, UI.TEXT2)
		bio.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		bio.max_lines_visible = 3
		bio.position = Vector2(rx, yy); bio.size = Vector2(rw, 64)
		box.add_child(bio)
		yy += 74.0
	var slots := ["c", "q", "e", "x"]
	if not ab_slot in slots: ab_slot = "e"
	for i in 4:
		var slot: String = slots[i]
		var ab: Dictionary = ag.abilities[slot]
		var b := AbBtn.new()
		b.tex = UI.icon("ab_" + str(ab.key)); b.col = col; b.key = slot.to_upper(); b.sel = slot == ab_slot
		b.position = Vector2(rx + i * (ib + 10.0), yy); b.size = Vector2(ib, ib)
		b.pressed.connect(func():
			if ab_slot == slot: return
			ab_slot = slot
			Sfx.play("select", -10.0)
			refresh())
		box.add_child(b)
	yy += ib + 12.0
	var sab: Dictionary = ag.abilities[ab_slot]
	var an := UI.label(str(sab.name).to_upper(), "cond", 20, UI.TEXT)
	an.position = Vector2(rx, yy - 2)
	box.add_child(an)
	var tag: String = {"c": "C", "q": "Q", "e": "E  ·  SIGNATURE", "x": "X  ·  ULTIMATE"}[ab_slot]
	var kt := UI.caps(tag, 14, UI.TEXT3)
	kt.position = Vector2(rx + an.get_minimum_size().x + 12, yy + 3)
	box.add_child(kt)
	yy += 28.0
	var ad := UI.label(UI.ab_desc(sab), "medium", 16, UI.TEXT2)
	ad.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	ad.max_lines_visible = maxi(2, int((gy - 10.0 - yy) / 21.0))
	ad.position = Vector2(rx, yy); ad.size = Vector2(rw, maxf(42.0, gy - 10.0 - yy))
	box.add_child(ad)
	# ---- grelha de agentes
	var gx := (W - per * ts - (per - 1) * 8.0) / 2.0
	for i in n:
		var a: Dictionary = Data.agents[i]
		var taken := false
		for pid in view.roster:
			var r: Dictionary = view.roster[pid]
			if int(pid) != view.me and int(r.get("team", -1)) == view.team and r.get("agent") == a.key and r.get("locked", false) and not bool(view.info.get("repl", false)) and not view.dm(): taken = true   # Replicação: escolher o mesmo é votar
		var tile := Tile.new()
		tile.position = Vector2(gx + (i % per) * (ts + 8.0), gy + (i / per) * (ts + 6.0)); tile.size = Vector2(ts, ts)
		tile.agent = a; tile.sel = a.key == chosen; tile.taken = taken; tile.dim = locked and a.key != chosen
		tile.ml = Mastery.my_level(str(a.key))
		tile.pressed.connect(func():
			if locked or taken or chosen == a.key: return
			chosen = a.key
			Sfx.play("select", -6.0)
			Net.send_json({"t": "agent", "key": chosen})
			refresh())
		box.add_child(tile)
	var lock := Button.new()
	lock.text = "LOCKED IN" if locked else "LOCK IN"
	lock.disabled = locked
	lock.position = Vector2(W / 2.0 - 140, lock_y); lock.size = Vector2(280, lock_h)
	lock.add_theme_font_override("font", UI.font("display"))
	lock.add_theme_font_size_override("font_size", 28)
	lock.add_theme_color_override("font_color", UI.INK)
	lock.add_theme_color_override("font_disabled_color", UI.TEXT2)
	lock.add_theme_stylebox_override("normal", UI.box(UI.ALLY))
	lock.add_theme_stylebox_override("hover", UI.box(UI.ALLY.lightened(0.1)))
	lock.add_theme_stylebox_override("pressed", UI.box(UI.ALLY.darkened(0.15)))
	lock.add_theme_stylebox_override("disabled", UI.box(Color(1, 1, 1, 0.08), UI.LINE, 1))
	lock.add_theme_stylebox_override("focus", StyleBoxEmpty.new())
	lock.pressed.connect(func():
		Net.send_json({"t": "agent", "key": chosen, "lock": true})
		if view and view.voice: view.voice.say_2d(view.me, "select", -2.0, 0.0, chosen)
		Sfx.play("lock", -2.0))
	lock.set_meta("press_silent", true)   # trancar tem o seu próprio som
	box.add_child(lock)
	_show_agent(ag)
	# trancar (como no Valorant): clarão na cor do agente por cima de tudo, o botão e o agente dão um pulo
	if just_locked:
		Motion.flash(self, Rect2(Vector2.ZERO, get_viewport_rect().size), Color(col, 0.42), 0.5)
		Motion.pop(lock, 1.08, 0.32)
		if stage: Motion.pop(stage, 1.025, 0.4)

## palco 3D: SubViewport próprio mostrado numa TextureRect, renderizado à resolução real do ecrã
## (a grelha está escalada, por isso um SubViewportContainer ficaria esticado e desfocado)
func _stage(r: Rect2, f: float) -> void:
	if stage == null:
		stage = TextureRect.new()
		stage.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		stage.stretch_mode = TextureRect.STRETCH_SCALE
		stage.mouse_filter = Control.MOUSE_FILTER_IGNORE
		box.add_child(stage)
		box.move_child(stage, 0)
		vp = SubViewport.new()
		vp.own_world_3d = true
		vp.transparent_bg = true
		vp.msaa_3d = Viewport.MSAA_2X
		stage.add_child(vp)
		stage.texture = vp.get_texture()
		var cam := Camera3D.new()
		cam.position = Vector3(0, 1.05, 3.2)
		cam.rotation_degrees = Vector3(-3, 0, 0)
		cam.fov = 38
		vp.add_child(cam)
		var env := WorldEnvironment.new()
		var e := Environment.new()
		e.background_mode = Environment.BG_CLEAR_COLOR
		e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
		e.ambient_light_color = Color(0.42, 0.47, 0.6); e.ambient_light_energy = 0.6
		e.tonemap_mode = Environment.TONE_MAPPER_FILMIC
		e.glow_enabled = true; e.glow_intensity = 0.5; e.glow_bloom = 0.0
		env.environment = e
		vp.add_child(env)
		# a mesma luz de estúdio do lobby: principal quente, enchimento frio e contorno na cor do agente
		var key := DirectionalLight3D.new(); key.rotation_degrees = Vector3(-24, 28, 0); key.light_energy = 1.35; key.light_color = Color(1.0, 0.96, 0.9)
		vp.add_child(key)
		var fill := DirectionalLight3D.new(); fill.rotation_degrees = Vector3(-8, -140, 0); fill.light_energy = 0.35; fill.light_color = Color(0.7, 0.8, 1.0)
		vp.add_child(fill)
		rim = SpotLight3D.new(); rim.position = Vector3(-1.4, 2.6, -1.8); rim.light_energy = 6.0; rim.spot_range = 7.0; rim.spot_angle = 42.0
		vp.add_child(rim); rim.look_at(Vector3(0, 1.1, 0))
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
		vp.add_child(pool)
		name3d = Label3D.new()
		name3d.font = UI.font("display")
		name3d.font_size = 512
		name3d.pixel_size = 0.0022
		name3d.modulate = Color(1, 1, 1, 0.06)
		name3d.outline_size = 0
		name3d.shaded = false
		name3d.position = Vector3(0, 1.55, -2.4)
		vp.add_child(name3d)
		_vis()
	stage.position = r.position; stage.size = r.size
	# píxeis reais por unidade da grelha (escala da janela × fator da interface), com teto de ~1000 linhas
	var px := float(DisplayServer.window_get_size().y) / maxf(1.0, get_viewport_rect().size.y) * f
	var k := minf(px, 1000.0 / maxf(1.0, r.size.y))
	vp.size = Vector2i(maxi(64, int(r.size.x * k)), maxi(64, int(r.size.y * k)))

func _show_agent(ag: Dictionary) -> void:
	if av != null and av.get_meta("key", "") == ag.key: return
	if av: av.queue_free()
	av = Avatar.new(ag.look, Color(0, 0, 0, 0), false, true)
	av.set_meta("key", ag.key)
	vp.add_child(av)
	var head_y := 1.606 if av.sex == "m" else 1.556
	av.scale = Vector3.ONE * (RemotePlayer.HEAD_Y / (head_y * CharKit.SCALE))
	av.rotation_degrees = Vector3(0, -16, 0)
	av.play("fold_arms")
	name3d.text = str(ag.name).to_upper()
	rim.light_color = Color(str(ag.get("color", "#7fd8ff"))).lerp(Color.WHITE, 0.25)
	av.position.y = -0.08
	var tw := av.create_tween()
	tw.tween_property(av, "position:y", 0.0, 0.35).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_CUBIC)

class TeamRow extends Control:
	var name_ := ""
	var agent := {}
	var locked := false
	var me := false
	var ml := 0           # mestria do agente que tem escolhido (0: bot / sem perfil)
	var title := ""
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_IGNORE
	func _draw() -> void:
		var c: Color = Color(agent.get("color", "#3a3f48")) if not agent.is_empty() else Color(0.25, 0.27, 0.3)
		draw_colored_polygon(UI.chamfer_points(Rect2(Vector2.ZERO, size), 10, [true, false, true, false]), Color(1, 1, 1, 0.06 if not me else 0.13))
		draw_rect(Rect2(0, 0, 4, size.y), c if locked else Color(c, 0.4))
		var big := 19 if size.y >= 50.0 else 17
		var bw := 0.0
		if ml > 0 and not agent.is_empty():
			var bs := minf(12.0, size.y * 0.24)
			Mastery.draw_badge(self, Vector2(size.x - bs - 8.0, size.y * 0.5), bs, ml, c)
			bw = bs * 2.0 + 8.0
		draw_string(UI.font("bold"), Vector2(16, size.y * 0.47), name_, HORIZONTAL_ALIGNMENT_LEFT, size.x - 24 - bw, big, UI.TEXT)
		var sub: String = str(agent.get("name", "Selecting…")) + ("" if locked else "  ·  picking")
		draw_string(UI.font("cond"), Vector2(16, size.y * 0.47 + big * 0.95), sub.to_upper(), HORIZONTAL_ALIGNMENT_LEFT, size.x - 24 - bw, big - 4, c.lightened(0.15) if locked else UI.TEXT3)

class AbBtn extends Control:
	signal pressed
	var tex: Texture2D
	var col := Color.WHITE
	var key := ""
	var sel := false
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_STOP
	func _gui_input(e: InputEvent) -> void:
		if UI.tap_up(e): pressed.emit()
	func _draw() -> void:
		var pts := UI.chamfer_points(Rect2(Vector2.ZERO, size), 8, [true, false, true, false])
		draw_colored_polygon(pts, Color(col, 0.24 if sel else 0.07))
		if sel: draw_polyline(pts + PackedVector2Array([pts[0]]), col, 2.0)
		if tex: draw_texture_rect(tex, Rect2(size * 0.17, size * 0.66), false, col if sel else Color(UI.TEXT2, 0.8))
		draw_string(UI.font("bold"), Vector2(size.x - 15, size.y - 5), key, HORIZONTAL_ALIGNMENT_LEFT, -1, 13, UI.TEXT if sel else UI.TEXT3)

class Tile extends Control:
	signal pressed
	var agent := {}
	var sel := false
	var taken := false
	var dim := false
	var ml := 0           # o meu nível de mestria com este agente (emblema no canto)
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_STOP
	func _gui_input(e: InputEvent) -> void:
		if UI.tap_up(e): pressed.emit()
	func _draw() -> void:
		var c := Color(agent.color)
		var r := Rect2(Vector2.ZERO, size)
		var off := taken or dim
		draw_colored_polygon(UI.chamfer_points(r, 10, [true, false, true, false]), Color(c, 0.22 if not off else 0.06))
		draw_rect(Rect2(10, size.y - 3, size.x - 10, 3), Color(c, 0.9 if sel else (0.25 if off else 0.5)))
		if sel: draw_polyline(UI.chamfer_points(r, 10, [true, false, true, false]) + PackedVector2Array([Vector2(10, 0)]), UI.TEXT, 2.0)
		var ic := UI.icon(UI.role_icon(str(agent.role)))
		var isz := clampf(size.y * 0.24, 16.0, 22.0)
		if ic: draw_texture_rect(ic, Rect2(Vector2(size.x - isz - 6, 6), Vector2(isz, isz)), false, Color(1, 1, 1, 0.3 if off else 0.65))
		var fd := UI.font("display")
		var fs := UI.fit_size(fd, str(agent.name), size.x - 10, int(clampf(size.y * 0.27, 14, 24)))
		draw_string(fd, Vector2(0, size.y - 13), str(agent.name), HORIZONTAL_ALIGNMENT_CENTER, size.x, fs, Color(UI.TEXT, 0.35 if off else 1.0))
		if taken: draw_string(UI.font("cond"), Vector2(0, size.y * 0.42), "TAKEN", HORIZONTAL_ALIGNMENT_CENTER, size.x, 13, UI.TEXT3)
		if ml > 0:
			var bs := clampf(size.y * 0.15, 8.0, 12.0)
			Mastery.draw_badge(self, Vector2(bs + 6.0, bs + 6.0), bs, ml, c if not off else Color(c, 0.5))
