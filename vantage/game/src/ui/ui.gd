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
const TEXT3 := Color("5d6877")
const ALLY := Color("2fe6c8")
const ENEMY := Color("ff5468")
const GOLD := Color("f5c451")
const CHAMFER := 10.0

static var _fonts := {}

static func font(k: String) -> Font:
	if _fonts.has(k): return _fonts[k]
	var path := {"display": "Anton-Regular.ttf", "body": "Barlow-SemiBold.ttf", "bold": "Barlow-Bold.ttf", "medium": "Barlow-Medium.ttf",
		"cond": "BarlowCondensed-SemiBold.ttf", "condi": "BarlowCondensed-SemiBoldItalic.ttf", "condx": "BarlowCondensed-ExtraBoldItalic.ttf"}.get(k, "Barlow-SemiBold.ttf")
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

static func money(v: int) -> String:
	var s := str(v)
	if v >= 1000: s = "%d,%03d" % [v / 1000, v % 1000]
	return s

static func time_left(secs: float) -> String:
	secs = maxf(0.0, secs)
	return "%d:%02d" % [int(secs) / 60, int(secs) % 60]
