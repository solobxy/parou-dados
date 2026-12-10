class_name SettingsScreen
extends Control
## Definições: controlo, mira (com pré-visualização ao vivo), vídeo, áudio e conta. Tudo grava no momento.

const TABS := ["CONTROLS", "CROSSHAIR", "VIEWMODEL", "VIDEO", "AUDIO", "ACCOUNT"]
const VM_KEYS := ["fov", "vm_fov", "vm_scale", "vm_x", "vm_y", "vm_z", "vm_rx", "vm_ry", "vm_rz"]

## o separador VIEWMODEL pede o jogo à vista por trás (só o painel à esquerda fica opaco)
signal see_through(on: bool)
const XH_COLORS := ["#7cffd8", "#ffffff", "#f5f06a", "#ff4fd8", "#55ff6a", "#ff5468", "#5ac8ff"]
## chaves da mira (perfis, códigos para partilhar)
const XH_KEYS := ["xh_color", "xh_outline", "xh_dot", "xh_len", "xh_thick", "xh_gap", "xh_dynamic", "xh_alpha", "xh_vlen", "xh_dot_thick", "xh_dot_alpha", "xh_outline_alpha", "xh_outer", "xh_olen", "xh_othick", "xh_ogap", "xh_oalpha", "xh_fade"]
## miras prontas (como os «大神方案» do Valorant Mobile e os perfis do Valorant): nomes nossos
const XH_PRESETS := {
	"DEFAULT": {"xh_color": "#7cffd8", "xh_dot": false, "xh_len": 6.0, "xh_thick": 2.0, "xh_gap": 3.0, "xh_outer": false, "xh_dynamic": true, "xh_vlen": -1.0},
	"DOT": {"xh_color": "#ffffff", "xh_dot": true, "xh_dot_thick": 3.0, "xh_len": 0.0, "xh_outer": false, "xh_dynamic": false},
	"TIGHT": {"xh_color": "#55ff6a", "xh_dot": false, "xh_len": 4.0, "xh_thick": 2.0, "xh_gap": 1.0, "xh_outer": false, "xh_dynamic": false, "xh_vlen": -1.0},
	"T-SHAPE": {"xh_color": "#5ac8ff", "xh_dot": false, "xh_len": 5.0, "xh_thick": 2.0, "xh_gap": 2.0, "xh_outer": false, "xh_dynamic": false, "xh_vlen": 0.0},
	"CLASSIC": {"xh_color": "#7cffd8", "xh_dot": true, "xh_len": 6.0, "xh_thick": 2.0, "xh_gap": 3.0, "xh_outer": true, "xh_olen": 2.0, "xh_ogap": 10.0, "xh_dynamic": true, "xh_vlen": -1.0},
}

## código da mira para partilhar: «TURF-XH:» + base64 do JSON das chaves
static func xh_code() -> String:
	var d := {}
	for k in XH_KEYS: d[k] = Settings.get_v(k)
	return "TURF-XH:" + Marshalls.utf8_to_base64(JSON.stringify(d))

## aplica um código; devolve false se não for um código de mira válido
static func xh_apply_code(code: String) -> bool:
	code = code.strip_edges()
	if not code.begins_with("TURF-XH:"): return false
	var txt := Marshalls.base64_to_utf8(code.substr(8))
	var d = JSON.parse_string(txt)
	if not (d is Dictionary): return false
	for k in d: if k in XH_KEYS: Settings.set_v(k, d[k])
	return true

static var last_tab := "CONTROLS"   # volta ao mesmo separador quando os menus se refazem
var tab := "CONTROLS"
var body: VBoxContainer
var preview: XhPreview
var tab_btns := {}
var tab_line: ColorRect      # traço do separador ativo (desliza entre eles)

func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	var vs := get_viewport_rect().size
	var short := vs.y < 640.0
	var head := UI.label("SETTINGS", "display", 40 if short else 48, UI.TEXT)
	head.position = Vector2(60, 76 if short else 84)
	var tabs_y := 128.0 if short else 150.0
	add_child(head)
	var x := 60.0
	for t in TABS:
		var b := Button.new()
		b.text = t
		b.flat = true
		b.focus_mode = Control.FOCUS_NONE
		b.add_theme_font_override("font", UI.font("cond"))
		b.add_theme_font_size_override("font_size", 18)
		b.position = Vector2(x, tabs_y); b.size = Vector2(130, 44)
		b.pressed.connect(func(): _show(t))
		add_child(b)
		tab_btns[t] = b
		x += 136
	tab_line = ColorRect.new()
	tab_line.color = UI.ALLY
	tab_line.mouse_filter = Control.MOUSE_FILTER_IGNORE
	tab_line.size = Vector2(40, 3)
	tab_line.position = Vector2(-100, tabs_y + 41)
	add_child(tab_line)
	var sc := ScrollContainer.new()
	sc.position = Vector2(60, tabs_y + 52); sc.size = Vector2(minf(700.0, vs.x - 470.0), vs.y - tabs_y - 66)
	sc.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	add_child(sc)
	body = VBoxContainer.new()
	body.add_theme_constant_override("separation", 6)
	sc.add_child(body)
	preview = XhPreview.new()
	preview.position = Vector2(vs.x - 390, tabs_y + 52); preview.size = Vector2(330, minf(240.0, vs.y - tabs_y - 80))
	add_child(preview)
	_show(last_tab)

static func vm_text() -> String:
	var parts := PackedStringArray()
	for k in VM_KEYS: parts.append("%s=%s" % [k, str(snappedf(float(Settings.get_v(k)), 0.01))])
	return " ".join(parts)

func _show(t: String) -> void:
	tab = t
	last_tab = t
	for k in tab_btns:
		var b: Button = tab_btns[k]
		var on: bool = k == t
		for st in ["font_color", "font_hover_color", "font_pressed_color"]: b.add_theme_color_override(st, UI.TEXT if on else UI.TEXT2)
		if on and tab_line:
			var tx: float = b.position.x + b.size.x / 2.0 - 20.0
			if tab_line.position.x < 0.0 or Motion.reduced(): tab_line.position.x = tx
			else: Motion.tw(tab_line, "move").tween_property(tab_line, "position:x", tx, 0.24).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_CUBIC)
	if is_inside_tree() and body.get_child_count() > 0: Sfx.play("tab", -9.0)
	for c in body.get_children(): c.queue_free()
	preview.visible = t == "CROSSHAIR"
	see_through.emit(t == "VIEWMODEL")
	match t:
		"CONTROLS":
			_sec("Buttons")
			var eb := W.btn("EDIT BUTTON LAYOUT", Vector2(260, 50), true, func():
				var ed := HudEditor.new()
				get_tree().root.add_child(ed))
			body.add_child(eb)
			body.add_child(_note("Drag any button where your thumbs reach it and change its size. Saved per screen proportion, so it fits any phone or tablet."))
			_sec("Aim")
			body.add_child(W.slider("Look sensitivity", Settings.get_v("sens"), 0.2, 3.0, 0.05, "%.2f", func(v): Settings.set_v("sens", v)))
			body.add_child(W.slider("Aim (ADS) sensitivity", Settings.get_v("sens_ads"), 0.2, 1.5, 0.05, "%.2f", func(v): Settings.set_v("sens_ads", v)))
			body.add_child(W.slider("Scoped sensitivity", Settings.get_v("sens_scope"), 0.2, 1.5, 0.05, "%.2f", func(v): Settings.set_v("sens_scope", v)))
			body.add_child(W.choice("Camera rotation", ["Fixed", "Acceleration"], int(Settings.get_v("sens_accel")), func(i): Settings.set_v("sens_accel", i)))
			body.add_child(W.choice("Gyroscope", ["Off", "Scoped", "Always"], int(Settings.get_v("gyro")), func(i): Settings.set_v("gyro", i)))
			body.add_child(W.slider("Gyro sensitivity", Settings.get_v("gyro_sens"), 0.2, 3.0, 0.05, "%.2f", func(v): Settings.set_v("gyro_sens", v)))
			body.add_child(W.toggle("Invert vertical look", Settings.get_v("invert_y"), func(v): Settings.set_v("invert_y", v)))
			body.add_child(W.choice("Aim assist", ["Off", "Light", "Strong"], int(Settings.get_v("aim_assist")), func(i): Settings.set_v("aim_assist", i)))
			body.add_child(W.choice("Smart firing", ["Off", "Fire", "Aim + fire"], clampi(int(Settings.get_v("smart_fire")), 0, 2), func(i): Settings.set_v("smart_fire", i)))
			body.add_child(W.choice("Show blood", ["Off", "On"], int(Settings.get_v("blood")), func(i): Settings.set_v("blood", i)))
			body.add_child(W.choice("Voice chat", ["Off", "On"], int(Settings.get_v("voice_chat")), func(i): Settings.set_v("voice_chat", i)))
			body.add_child(_note("Slows your aim over an enemy and helps you follow them while you aim. Never pulls through walls or smoke."))
			_sec("Movement and buttons")
			body.add_child(W.slider("Walk threshold", Settings.get_v("walk_threshold"), 0.3, 0.8, 0.01, "%.2f", func(v): Settings.set_v("walk_threshold", v)))
			body.add_child(_note("Below this stick distance you walk silently, like holding Shift."))
			body.add_child(W.toggle("Auto-run lock", Settings.get_v("auto_run"), func(v): Settings.set_v("auto_run", v)))
			body.add_child(_note("Push the stick up into the lock and let go to keep running forward. Touch the stick again to stop."))
			body.add_child(W.choice("Ability casting", ["Two taps", "One tap"], 0 if Settings.get_v("ab_2tap") else 1, func(i): Settings.set_v("ab_2tap", i == 0)))
			body.add_child(_note("Two taps (like Valorant Mobile): tap an ability to pick it, then the fire button uses it; CANCEL or tapping it again puts it away. Dashes and jumps always go off at once. One tap: abilities go off as soon as you tap them."))
			body.add_child(W.toggle("Left fire button", Settings.get_v("left_fire"), func(v): Settings.set_v("left_fire", v)))
			body.add_child(W.slider("Field of view", Settings.get_v("fov"), 70.0, 120.0, 1.0, "%.0f", func(v): Settings.set_v("fov", v)))
		"CROSSHAIR":
			_sec("Profiles")
			var prow := HFlowContainer.new()
			prow.add_theme_constant_override("h_separation", 8); prow.add_theme_constant_override("v_separation", 8)
			for pn in XH_PRESETS:
				var pd: Dictionary = XH_PRESETS[pn]
				prow.add_child(W.btn(pn, Vector2(104, 40), false, func():
					for k in pd: Settings.set_v(k, pd[k])
					_show("CROSSHAIR")))
			body.add_child(prow)
			var crow := HBoxContainer.new(); crow.add_theme_constant_override("separation", 8)
			crow.add_child(W.btn("COPY CODE", Vector2(160, 40), false, func():
				DisplayServer.clipboard_set(xh_code()); Menu.toast(self, "Crosshair code copied")))
			crow.add_child(W.btn("PASTE CODE", Vector2(160, 40), false, func():
				if xh_apply_code(DisplayServer.clipboard_get()): _show("CROSSHAIR"); Menu.toast(self, "Crosshair loaded")
				else: Menu.toast(self, "No crosshair code in the clipboard")))
			body.add_child(crow)
			_sec("Inner lines")
			var cur := XH_COLORS.find(str(Settings.get_v("xh_color")))
			body.add_child(_colors(cur))
			body.add_child(W.slider("Length", Settings.get_v("xh_len"), 0.0, 20.0, 1.0, "%.0f", func(v): Settings.set_v("xh_len", v); preview.queue_redraw()))
			body.add_child(W.slider("Thickness", Settings.get_v("xh_thick"), 1.0, 6.0, 1.0, "%.0f", func(v): Settings.set_v("xh_thick", v); preview.queue_redraw()))
			body.add_child(W.slider("Gap", Settings.get_v("xh_gap"), 0.0, 20.0, 1.0, "%.0f", func(v): Settings.set_v("xh_gap", v); preview.queue_redraw()))
			body.add_child(W.toggle("Outline", Settings.get_v("xh_outline"), func(v): Settings.set_v("xh_outline", v); preview.queue_redraw()))
			body.add_child(W.toggle("Center dot", Settings.get_v("xh_dot"), func(v): Settings.set_v("xh_dot", v); preview.queue_redraw()))
			body.add_child(W.slider("Opacity", Settings.get_v("xh_alpha"), 0.0, 1.0, 0.05, "%.2f", func(v): Settings.set_v("xh_alpha", v); preview.queue_redraw()))
			body.add_child(W.slider("Vertical length (-1 = same)", Settings.get_v("xh_vlen"), -1.0, 20.0, 1.0, "%.0f", func(v): Settings.set_v("xh_vlen", v); preview.queue_redraw()))
			body.add_child(W.toggle("Movement and firing error", Settings.get_v("xh_dynamic"), func(v): Settings.set_v("xh_dynamic", v)))
			body.add_child(_note("Shows your real spread: lines open when moving or spraying."))
			body.add_child(W.toggle("Fade crosshair with firing error", Settings.get_v("xh_fade"), func(v): Settings.set_v("xh_fade", v)))
			_sec("Outer lines")
			body.add_child(W.toggle("Show outer lines", Settings.get_v("xh_outer"), func(v): Settings.set_v("xh_outer", v); preview.queue_redraw()))
			body.add_child(W.slider("Length", Settings.get_v("xh_olen"), 0.0, 20.0, 1.0, "%.0f", func(v): Settings.set_v("xh_olen", v); preview.queue_redraw()))
			body.add_child(W.slider("Thickness", Settings.get_v("xh_othick"), 1.0, 6.0, 1.0, "%.0f", func(v): Settings.set_v("xh_othick", v); preview.queue_redraw()))
			body.add_child(W.slider("Offset", Settings.get_v("xh_ogap"), 0.0, 40.0, 1.0, "%.0f", func(v): Settings.set_v("xh_ogap", v); preview.queue_redraw()))
			body.add_child(W.slider("Opacity", Settings.get_v("xh_oalpha"), 0.0, 1.0, 0.05, "%.2f", func(v): Settings.set_v("xh_oalpha", v); preview.queue_redraw()))
			_sec("Center dot and outline")
			body.add_child(W.slider("Dot thickness", Settings.get_v("xh_dot_thick"), 1.0, 6.0, 1.0, "%.0f", func(v): Settings.set_v("xh_dot_thick", v); preview.queue_redraw()))
			body.add_child(W.slider("Dot opacity", Settings.get_v("xh_dot_alpha"), 0.0, 1.0, 0.05, "%.2f", func(v): Settings.set_v("xh_dot_alpha", v); preview.queue_redraw()))
			body.add_child(W.slider("Outline opacity", Settings.get_v("xh_outline_alpha"), 0.0, 1.0, 0.05, "%.2f", func(v): Settings.set_v("xh_outline_alpha", v); preview.queue_redraw()))
		"VIEWMODEL":
			_sec("Weapon and arms in view")
			body.add_child(_note("The game stays visible on the right: change the weapon with the list at the top right, shoot, reload and inspect while you adjust."))
			body.add_child(W.slider("Field of view (world)", Settings.get_v("fov"), 70.0, 120.0, 1.0, "%.0f", func(v): Settings.set_v("fov", v)))
			body.add_child(W.slider("Weapon field of view", Settings.get_v("vm_fov"), 40.0, 90.0, 1.0, "%.0f", func(v): Settings.set_v("vm_fov", v)))
			body.add_child(W.slider("Size", Settings.get_v("vm_scale"), 0.4, 1.4, 0.01, "%.2f", func(v): Settings.set_v("vm_scale", v)))
			body.add_child(W.slider("Position right / left (cm)", Settings.get_v("vm_x"), -20.0, 20.0, 0.5, "%.1f", func(v): Settings.set_v("vm_x", v)))
			body.add_child(W.slider("Position up / down (cm)", Settings.get_v("vm_y"), -20.0, 20.0, 0.5, "%.1f", func(v): Settings.set_v("vm_y", v)))
			body.add_child(W.slider("Position forward / back (cm)", Settings.get_v("vm_z"), -20.0, 20.0, 0.5, "%.1f", func(v): Settings.set_v("vm_z", v)))
			body.add_child(W.slider("Turn left / right (deg)", Settings.get_v("vm_ry"), -45.0, 45.0, 0.5, "%.1f", func(v): Settings.set_v("vm_ry", v)))
			body.add_child(W.slider("Tilt up / down (deg)", Settings.get_v("vm_rx"), -45.0, 45.0, 0.5, "%.1f", func(v): Settings.set_v("vm_rx", v)))
			body.add_child(W.slider("Roll (deg)", Settings.get_v("vm_rz"), -45.0, 45.0, 0.5, "%.1f", func(v): Settings.set_v("vm_rz", v)))
			var row2 := HBoxContainer.new()
			row2.add_theme_constant_override("separation", 12)
			row2.add_child(W.btn("COPY VALUES", Vector2(190, 50), true, func():
				DisplayServer.clipboard_set(vm_text())
				Sfx.play("open", -8.0)))
			row2.add_child(W.btn("RESET", Vector2(130, 50), false, func():
				for k in VM_KEYS: Settings.set_v(k, Settings.DEFAULTS[k])
				_show("VIEWMODEL")))
			body.add_child(row2)
			var cur := UI.label(vm_text(), "cond", 15, UI.TEXT3)
			cur.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
			cur.custom_minimum_size = Vector2(540, 0)
			body.add_child(cur)
		"VIDEO":
			_sec("Performance")
			# opções que dividem a frequência do ecrã (automático = a frequência); um valor antigo que já não esteja na
			# lista mostra a opção a que é ajustado
			var fps_opts: Array = Settings.fps_options()
			var fps_lbl := ["Auto (%d)" % Settings.screen_hz()]
			for i in range(1, fps_opts.size()): fps_lbl.append(str(fps_opts[i]))
			var fps_cur := int(Settings.get_v("fps"))
			var fps_i := fps_opts.find(fps_cur)
			if fps_i < 0: fps_i = maxi(0, fps_opts.find(Settings.fps_cap(fps_cur))) if fps_cur > 0 and Settings.fps_cap(fps_cur) < Settings.screen_hz() else 0
			body.add_child(W.choice("Frame rate limit", fps_lbl, fps_i, func(i): Settings.set_v("fps", fps_opts[i])))
			body.add_child(W.choice("Graphics quality", ["Low", "Medium", "High"], int(Settings.get_v("quality")), func(i): Settings.set_v("quality", i)))
			body.add_child(W.choice("Anti-aliasing", ["Off", "MSAA 2x", "MSAA 4x"], clampi(int(Settings.get_v("aa")), 0, 2), func(i): Settings.set_v("aa", i)))
			body.add_child(W.choice("Bloom", ["Off", "On"], int(Settings.get_v("bloom")), func(i): Settings.set_v("bloom", i)))
			body.add_child(_note("Turning off anti-aliasing and bloom gives more FPS. Bloom applies from the next match."))
			var rs_opts := [0.0, 1.0, 0.85, 0.7, 0.6]
			body.add_child(W.choice("3D resolution", ["Auto", "100%", "85%", "70%", "60%"], maxi(0, rs_opts.find(float(Settings.get_v("render_scale")))), func(i): Settings.set_v("render_scale", rs_opts[i])))
			body.add_child(_note("Auto picks a sharp resolution your phone can keep smooth. Lower it for more FPS."))
			body.add_child(W.choice("Hit marker", ["Off", "Subtle", "Full"], clampi(int(Settings.get_v("hit_marker")), 0, 2), func(i): Settings.set_v("hit_marker", i)))
			body.add_child(_note("The X on the crosshair when your shot lands. Subtle is small and quick; Off is like Valorant."))
			body.add_child(W.choice("Enemy highlight", ["Red", "Yellow", "Purple", "Off"], clampi(int(Settings.get_v("enemy_hl")), 0, 3), func(i): Settings.set_v("enemy_hl", i); RemotePlayer.outline_mat()))
			body.add_child(_note("Outline on enemies. Yellow or purple help with colour blindness."))
			_sec("Interface")
			body.add_child(W.choice("Minimap", ["Rotate", "Fixed"], 0 if Settings.get_v("mm_rotate") else 1, func(i): Settings.set_v("mm_rotate", i == 0)))
			body.add_child(W.slider("Minimap zoom", Settings.get_v("mm_zoom"), 0.6, 1.8, 0.05, "%.2f", func(v): Settings.set_v("mm_zoom", v)))
			body.add_child(W.toggle("Minimap vision cone", Settings.get_v("mm_cone"), func(v): Settings.set_v("mm_cone", v)))
			body.add_child(_note("Rotate keeps where you look at the top; Fixed keeps north up and turns your arrow."))
			body.add_child(W.toggle("Site markers", Settings.get_v("site_marks"), func(v): Settings.set_v("site_marks", v)))
			body.add_child(_note("Site letters on screen; the nearest one shows its distance in metres."))
			body.add_child(W.toggle("Teammates through walls", Settings.get_v("ally_xray"), func(v): Settings.set_v("ally_xray", v)))
			body.add_child(_note("Teammates behind walls show as a flat teal shape. Applies from the next match."))
			body.add_child(W.toggle("Show other players' sprays", Settings.get_v("show_sprays"), func(v): Settings.set_v("show_sprays", v)))
			body.add_child(_note("Off hides sprays from everyone else. Yours still show."))
			var ui_opts := [0.9, 1.0, 1.12, 1.25]
			var cur_ui := 1
			for i in ui_opts.size(): if absf(float(Settings.get_v("ui_size")) - ui_opts[i]) < 0.01: cur_ui = i
			body.add_child(W.choice("Text and menu size", ["Small", "Normal", "Large", "Extra large"], cur_ui, func(i): Settings.set_v("ui_size", ui_opts[i])))
			body.add_child(W.toggle("Reduce motion", Settings.get_v("reduce_motion"), func(v): Settings.set_v("reduce_motion", v)))
			body.add_child(_note("Menus fade instead of sliding or bouncing, and background effects stop."))
			body.add_child(W.toggle("Battery saver", Settings.get_v("battery_saver"), func(v): Settings.set_v("battery_saver", v)))
			body.add_child(_note("Menus run at 30 FPS and stop moving backgrounds. Matches are not affected."))
			_sec("Overlay")
			body.add_child(W.toggle("Show FPS", Settings.get_v("show_fps"), func(v): Settings.set_v("show_fps", v)))
			body.add_child(W.toggle("Show ping and packet loss", Settings.get_v("show_net"), func(v): Settings.set_v("show_net", v)))
			body.add_child(W.slider("HUD scale", Settings.get_v("hud_scale"), 0.75, 1.25, 0.05, "%.2f", func(v): Settings.set_v("hud_scale", v)))
			body.add_child(W.slider("Button opacity", Settings.get_v("hud_opacity"), 0.3, 1.0, 0.05, "%.2f", func(v): Settings.set_v("hud_opacity", v)))
		"AUDIO":
			_sec("Volume")
			body.add_child(W.slider("Master", Settings.get_v("vol_master"), 0.0, 1.0, 0.05, "%.0f%%", func(v): Settings.set_v("vol_master", v)))
			body.add_child(W.slider("Effects", Settings.get_v("vol_sfx"), 0.0, 1.0, 0.05, "%.0f%%", func(v): Settings.set_v("vol_sfx", v)))
			body.add_child(W.slider("Music", Settings.get_v("vol_music"), 0.0, 1.0, 0.05, "%.0f%%", func(v): Settings.set_v("vol_music", v)))
			body.add_child(W.slider("Voices", Settings.get_v("vol_voice"), 0.0, 1.0, 0.05, "%.0f%%", func(v): Settings.set_v("vol_voice", v)))
			body.add_child(W.slider("Voice chat", Settings.get_v("vol_vchat"), 0.0, 1.0, 0.05, "%.0f%%", func(v): Settings.set_v("vol_vchat", v)))
			body.add_child(W.slider("Interface", Settings.get_v("vol_ui"), 0.0, 1.0, 0.05, "%.0f%%", func(v): Settings.set_v("vol_ui", v); Sfx.play("tap", -6.0)))
			body.add_child(_note("Use headphones: footsteps and shots are positional."))
			_sec("Vibration")
			body.add_child(W.choice("Vibration", ["Off", "Kills", "Kills and hits"], int(Settings.get_v("vibration")), func(i): Settings.set_v("vibration", i)))
		"ACCOUNT":
			_sec("Player name")
			var row := HBoxContainer.new()
			row.add_theme_constant_override("separation", 12)
			var le := UI.text_field("Your name", 16, Vector2(320, 50), 20)
			le.text = str(Net.profile.get("name", ""))
			row.add_child(le)
			var msg := UI.label("", "medium", 15, UI.TEXT3)
			row.add_child(W.btn("SAVE", Vector2(120, 50), false, func():
				var nm := le.text.strip_edges()
				if not RegEx.create_from_string("^[\\p{L}\\p{N} _.-]{3,16}$").search(nm):
					msg.add_theme_color_override("font_color", UI.ENEMY)
					msg.text = "Use 3 to 16 letters, numbers, spaces, dots, dashes or underscores."
					return
				msg.add_theme_color_override("font_color", UI.TEXT3)
				msg.text = "Saving…"
				Net.send_json({"t": "name", "name": nm})
				# resposta do servidor: só diz «guardado» quando o nome foi mesmo aceite
				var on_msg := func(m: Dictionary) -> void:
					if str(m.get("t", "")) != "name" or not is_instance_valid(msg): return
					var ok := bool(m.get("ok", false))
					msg.add_theme_color_override("font_color", UI.ALLY if ok else UI.ENEMY)
					msg.text = "Saved" if ok else "That name can't be used."
				Net.message.connect(on_msg, CONNECT_ONE_SHOT)))
			le.text_submitted.connect(func(_t): (row.get_child(1) as Button).pressed.emit())
			body.add_child(row)
			body.add_child(msg)
			body.add_child(_note("3 to 16 letters, numbers, spaces, dots, dashes or underscores."))
			_sec("About")
			body.add_child(_note("TURF  ·  build %s" % ProjectSettings.get_setting("application/config/version", "dev")))
	# percentagens dos volumes mostram 0-100
	for r in body.get_children():
		if r is HBoxContainer and r.get_child_count() == 3 and r.get_child(2) is Label and str((r.get_child(2) as Label).text).ends_with("%"):
			var s: HSlider = r.get_child(1)
			var l: Label = r.get_child(2)
			l.text = "%d%%" % int(round(s.value * 100))
			s.value_changed.connect(func(x): l.text = "%d%%" % int(round(x * 100)))

func _sec(t: String) -> void:
	var l := UI.caps(t, 14, UI.TEXT3)
	l.custom_minimum_size = Vector2(0, 34)
	l.vertical_alignment = VERTICAL_ALIGNMENT_BOTTOM
	body.add_child(l)

func _note(t: String) -> Label:
	var l := UI.label(t, "medium", 14, UI.TEXT3)
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	l.custom_minimum_size = Vector2(540, 0)
	return l

func _colors(cur: int) -> Control:
	var row := HBoxContainer.new()
	row.custom_minimum_size = Vector2(560, 46)
	row.add_theme_constant_override("separation", 10)
	var l := UI.label("Color", "body", 17, UI.TEXT)
	l.custom_minimum_size = Vector2(226, 0)
	l.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	row.add_child(l)
	for i in XH_COLORS.size():
		var sw := Swatch.new()
		sw.col = Color(XH_COLORS[i]); sw.sel = i == cur
		sw.custom_minimum_size = Vector2(36, 36)
		sw.size_flags_vertical = Control.SIZE_SHRINK_CENTER
		var c: String = XH_COLORS[i]
		sw.pressed.connect(func():
			Settings.set_v("xh_color", c)
			for o in row.get_children(): if o is Swatch: o.sel = o.col == Color(c); o.queue_redraw()
			preview.queue_redraw())
		row.add_child(sw)
	return row

class Swatch extends Control:
	signal pressed
	var col := Color.WHITE
	var sel := false
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_STOP
	func _gui_input(e: InputEvent) -> void:
		if UI.tap_up(e):
			Sfx.play("switch", -10.0); pressed.emit()
	func _draw() -> void:
		draw_rect(Rect2(4, 4, size.x - 8, size.y - 8), col)
		if sel: draw_rect(Rect2(0, 0, size.x, size.y), UI.TEXT, false, 2.0)

## pré-visualização da mira sobre um recorte de parede cinzenta (como em jogo)
class XhPreview extends Control:
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_IGNORE
	func _draw() -> void:
		draw_rect(Rect2(Vector2.ZERO, size), Color(0.42, 0.43, 0.45))
		draw_rect(Rect2(0, size.y * 0.62, size.x, size.y * 0.38), Color(0.33, 0.34, 0.36))
		draw_rect(Rect2(size.x * 0.68, 0, size.x * 0.32, size.y * 0.62), Color(0.5, 0.51, 0.53))
		draw_rect(Rect2(Vector2.ZERO, size), Color(1, 1, 1, 0.12), false, 1.0)
		Crosshair.draw_lines(self, size / 2.0, 2.0, 0.0)
		draw_string(UI.font("cond"), Vector2(12, size.y - 12), "PREVIEW  ·  2×", HORIZONTAL_ALIGNMENT_LEFT, -1, 14, Color(1, 1, 1, 0.6))
