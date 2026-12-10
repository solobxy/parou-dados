class_name UI
extends RefCounted
## Identidade visual: tinta escura, branco-osso, teal (aliados/marca) e coral (inimigos/atacar).
## Tipografia: Anton (títulos e números grandes), Barlow (texto), Barlow Condensed (rótulos pequenos em maiúsculas).

const INK := Color("0b0e14")
const PANEL := Color("111723")
const PANEL2 := Color("182131")
const LINE := Color(0.925, 0.91, 0.882, 0.12)
const TEXT := Color("ece8e1")
const TEXT2 := Color("9aa4b2")
const TEXT3 := Color("8590a0")   # era 5d6877 (3,4:1 sobre o fundo); agora 5,9:1 no fundo e ≥ 4,9:1 nos painéis
const ALLY := Color("2fe6c8")
const ENEMY := Color("ff5468")
const GOLD := Color("f5c451")
const CHAMFER := 10.0

static var _fonts := {}

## Toques e cliques. No telemóvel o 1.º dedo chega como rato emulado (emulate_mouse_from_touch, para os controlos do
## Godot como caixas de texto, deslizadores e listas funcionarem ao toque); os outros dedos chegam só como toque.
## Assim um toque nunca conta duas vezes e um 2.º dedo (com o polegar no joystick) também carrega nos botões.
static func tap_down(e: InputEvent) -> bool:
	return (e is InputEventMouseButton and e.button_index == MOUSE_BUTTON_LEFT and e.pressed) or (e is InputEventScreenTouch and e.index > 0 and e.pressed)

static func tap_up(e: InputEvent) -> bool:
	return (e is InputEventMouseButton and e.button_index == MOUSE_BUTTON_LEFT and not e.pressed) or (e is InputEventScreenTouch and e.index > 0 and not e.pressed)

static func is_tap(e: InputEvent) -> bool:
	return tap_down(e) or tap_up(e)

## Caixa de texto pronta para telemóvel: abre o teclado ao tocar (e ao ganhar foco), seleciona tudo para escrever
## por cima de uma sugestão, e diz ao teclado quantas letras cabem.
static func text_field(placeholder: String, max_len: int, size: Vector2, font_size := 22) -> LineEdit:
	var le := LineEdit.new()
	le.placeholder_text = placeholder
	le.max_length = max_len
	le.custom_minimum_size = size
	le.select_all_on_focus = true
	le.virtual_keyboard_enabled = true
	le.virtual_keyboard_type = LineEdit.KEYBOARD_TYPE_DEFAULT
	le.add_theme_font_override("font", font("cond"))
	le.add_theme_font_size_override("font_size", font_size)
	le.add_theme_color_override("font_placeholder_color", TEXT3)
	le.add_theme_stylebox_override("normal", box(Color(1, 1, 1, 0.05), Color(1, 1, 1, 0.2), 1))
	le.add_theme_stylebox_override("focus", box(Color(1, 1, 1, 0.07), ALLY, 1))
	for st in ["normal", "focus"]:
		(le.get_theme_stylebox(st) as StyleBoxFlat).content_margin_left = 16
		(le.get_theme_stylebox(st) as StyleBoxFlat).content_margin_right = 16
	le.gui_input.connect(func(e: InputEvent):
		if tap_up(e) or (e is InputEventScreenTouch and not e.pressed):
			if not le.has_focus(): le.grab_focus()
			show_keyboard(le))
	le.focus_entered.connect(func(): show_keyboard(le))
	return le

static func show_keyboard(le: LineEdit) -> void:
	if not le.editable or not DisplayServer.has_feature(DisplayServer.FEATURE_VIRTUAL_KEYBOARD): return
	DisplayServer.virtual_keyboard_show(le.text, le.get_global_rect(), DisplayServer.KEYBOARD_TYPE_DEFAULT, le.max_length, le.caret_column, le.caret_column)

## maior tamanho de letra (até size) com que o texto cabe em max_w
static func fit_size(f: Font, text: String, max_w: float, size: int, min_size := 10) -> int:
	var fs := size
	while fs > min_size and f.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, fs).x > max_w: fs -= 1
	return fs

## altura do teclado do telemóvel em unidades do ecrã do jogo (0 sem teclado)
static func keyboard_height(vp: Viewport) -> float:
	if not DisplayServer.has_feature(DisplayServer.FEATURE_VIRTUAL_KEYBOARD): return 0.0
	var kh := DisplayServer.virtual_keyboard_get_height()
	if kh <= 0: return 0.0
	var win := DisplayServer.window_get_size()
	return float(kh) * vp.get_visible_rect().size.y / maxf(1.0, float(win.y))

static func font(k: String) -> Font:
	if _fonts.has(k): return _fonts[k]
	# rótulos pequenos em maiúsculas desenhados à mão: a condensada com 1 px entre letras (~8 % a 13 px), como o caps()
	if k == "condsp":
		var fv := FontVariation.new()
		fv.base_font = font("cond")
		fv.spacing_glyph = 1
		_fonts[k] = fv
		return fv
	# como o Valorant: títulos/números numa condensada alta (Tungsten -> Antonio), texto numa DIN (DIN Next -> Sofia Sans);
	# sem itálicos (o Valorant não os usa); as chaves antigas "condi"/"condx" ficam a apontar para a versão direita
	var path := {"display": "Antonio-Bold.ttf", "body": "SofiaSansSemiCondensed-SemiBold.ttf", "bold": "SofiaSansSemiCondensed-Bold.ttf",
		"medium": "SofiaSansSemiCondensed-Medium.ttf", "cond": "SofiaSansCondensed-SemiBold.ttf", "condi": "SofiaSansCondensed-SemiBold.ttf",
		"condx": "SofiaSansCondensed-Bold.ttf"}.get(k, "SofiaSansSemiCondensed-SemiBold.ttf")
	var f: FontFile = load("res://assets/fonts/" + path)
	_fonts[k] = f
	return f

static func label(text: String, f := "body", size := 18, col := TEXT, align := HORIZONTAL_ALIGNMENT_LEFT) -> Label:
	var l := Label.new()
	l.text = text
	l.add_theme_font_override("font", font(f))
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", col)
	l.horizontal_alignment = align
	l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return l

## rótulo pequeno em maiúsculas com espaçamento (5-12 % do tamanho)
static func caps(text: String, size := 13, col := TEXT2) -> Label:
	var l := label(text.to_upper(), "cond", size, col)
	var fv := FontVariation.new()
	fv.base_font = font("cond")
	fv.spacing_glyph = int(round(size * 0.12))
	l.add_theme_font_override("font", fv)
	return l

static func box(bg: Color, border := Color(0, 0, 0, 0), bw := 0, radius := 0) -> StyleBoxFlat:
	var s := StyleBoxFlat.new()
	s.bg_color = bg
	s.border_color = border
	s.set_border_width_all(bw)
	s.set_corner_radius_all(radius)
	s.anti_aliasing = true
	return s

## polígono com cantos chanfrados (a assinatura visual: corte a 45° em cantos opostos)
static func chamfer_points(r: Rect2, c := CHAMFER, corners := [true, false, true, false]) -> PackedVector2Array:
	var p := PackedVector2Array()
	var a := r.position
	var b := r.end
	if corners[0]: p.append(Vector2(a.x + c, a.y))
	else: p.append(a)
	if corners[1]: p.append(Vector2(b.x - c, a.y)); p.append(Vector2(b.x, a.y + c))
	else: p.append(Vector2(b.x, a.y))
	if corners[2]: p.append(Vector2(b.x, b.y - c)); p.append(Vector2(b.x - c, b.y))
	else: p.append(b)
	if corners[3]: p.append(Vector2(a.x + c, b.y)); p.append(Vector2(a.x, b.y - c))
	else: p.append(Vector2(a.x, b.y))
	if corners[0]: p.append(Vector2(a.x, a.y + c))
	return p

static func team_color(is_mate: bool) -> Color:
	return ALLY if is_mate else ENEMY

static var _icons := {}

## ícones carregados uma vez; carregar uma textura pela 1.ª vez dentro de _draw() desenha um quadrado branco
## nesse frame, por isso warm_icons() corre no arranque
static func icon(name: String) -> Texture2D:
	if _icons.has(name): return _icons[name]
	var p := "res://assets/icons/%s.svg" % name
	_icons[name] = load(p) if ResourceLoader.exists(p) else null
	return _icons[name]

static func warm_icons() -> void:
	for f in DirAccess.get_files_at("res://assets/icons"):
		var n := f.trim_suffix(".import")
		if n.ends_with(".svg"): icon(n.trim_suffix(".svg"))

static func role_icon(role: String) -> String:
	return {"duelist": "sprint", "controller": "smoking-orb", "initiator": "radar-sweep", "sentinel": "checked-shield"}.get(role, "cog")

static func ability_icon(key: String) -> String:
	return {"flare": "flash-grenade", "dash": "sprint", "smoke": "smoking-orb", "recon": "radar-sweep", "mend": "health-normal", "slow": "snail"}.get(key, "high-shot")

## 1st, 2nd, 3rd, 4th… 11th, 12th, 13th, 21st (lugares no Deathmatch)
static func ordinal(n: int) -> String:
	var suf := "th"
	if n % 100 < 11 or n % 100 > 13:
		match n % 10:
			1: suf = "st"
			2: suf = "nd"
			3: suf = "rd"
	return str(n) + suf

static func money(v: int) -> String:
	var s := str(v)
	if v >= 1000: s = "%d,%03d" % [v / 1000, v % 1000]
	return s

static func time_left(secs: float) -> String:
	secs = maxf(0.0, secs)
	return "%d:%02d" % [int(secs) / 60, int(secs) % 60]

## texto de uma habilidade com a recarga da assinatura (Valorant: «recarrega a cada 40 s» / «2 abates»)
static func ab_desc(a: Dictionary) -> String:
	var t := str(a.get("desc", ""))
	if a.has("recharge"): t += " Recharges every %d s." % int(a.recharge)
	elif a.has("rechargeKills"): t += " Recharges after %d kills." % int(a.rechargeKills)
	return t

