class_name UIKit
extends RefCounted
## TURF interface kit: tokens, theme and small builders. Visual language taken from the reference
## screenshots: dark translucent panels, slanted cards with a coloured foot, italic condensed titles,
## orange primary / blue secondary buttons, key-chip prompts.

const INK := Color("0e1015")
const SURF := Color("171a21")
const SURF2 := Color("20242d")
const LINE := Color("2d323d")
const TXT := Color("f2f2ee")
const TXT2 := Color("a3a8b3")
const ORANGE := Color("f29a2e")
const BLUE := Color("2e9bf2")
const GOOD := Color("3dd68c")
const BAD := Color("e5484d")
const WARN := Color("f2c94c")
const POLICE := Color("4c8dff")
const MONEY := Color("9be38f")
const CAT_COL := {"seed": Color("6fbf4a"), "drug": Color("3fa36b"), "furniture": Color("8a7bd1"), "melee": Color("d07a3a"),
	"gun": Color("c94a4a"), "ammo": Color("a0703a"), "food": Color("e0b24a"), "tool": Color("4aa3c9"), "supply": Color("6f8fa6"),
	"valuable": Color("e0c35a"), "job": Color("9a9a9a"), "misc": Color("8a8a8a"), "blueprint": Color("4f8fd6")}
## Crew colours (index sent by the server)
const CREW := [Color("e5484d"), Color("f29a2e"), Color("f2c94c"), Color("3dd68c"), Color("2ec9c2"), Color("2e9bf2"), Color("9b6bf2"), Color("f26bb5")]

static var _theme: Theme
static var f_title: Font
static var f_head: Font
static var f_label: Font
static var f_body: Font
static var f_bold: Font
static var _icons := {}

static func fonts() -> void:
	if f_title: return
	f_title = load("res://assets/fonts/BarlowCondensed-ExtraBoldItalic.ttf")
	f_head = load("res://assets/fonts/BarlowCondensed-BoldItalic.ttf")
	f_label = load("res://assets/fonts/BarlowCondensed-SemiBold.ttf")
	f_body = load("res://assets/fonts/Barlow-Medium.ttf")
	f_bold = load("res://assets/fonts/Barlow-SemiBold.ttf")

static func theme() -> Theme:
	if _theme: return _theme
	fonts()
	var t := Theme.new()
	t.default_font = f_body
	t.default_font_size = 22
	t.set_color("font_color", "Label", TXT)
	var flat := func(c: Color, r := 6, border := Color(0, 0, 0, 0), bw := 0) -> StyleBoxFlat:
		var s := StyleBoxFlat.new()
		s.bg_color = c
		s.set_corner_radius_all(r)
		s.border_color = border
		s.set_border_width_all(bw)
		s.content_margin_left = 18
		s.content_margin_right = 18
		s.content_margin_top = 10
		s.content_margin_bottom = 10
		s.anti_aliasing = true
		return s
	t.set_stylebox("normal", "Button", flat.call(SURF2, 4))
	t.set_stylebox("hover", "Button", flat.call(SURF2.lightened(0.08), 4))
	t.set_stylebox("pressed", "Button", flat.call(SURF2.darkened(0.15), 4))
	t.set_stylebox("disabled", "Button", flat.call(SURF.darkened(0.1), 4))
	t.set_stylebox("focus", "Button", flat.call(Color(0, 0, 0, 0), 4, ORANGE, 2))
	t.set_font("font", "Button", f_label)
	t.set_font_size("font_size", "Button", 24)
	t.set_color("font_color", "Button", TXT)
	t.set_color("font_disabled_color", "Button", TXT2.darkened(0.3))
	t.set_stylebox("panel", "PanelContainer", flat.call(Color(INK, 0.92), 6))
	var le := flat.call(SURF, 4, LINE, 2)
	t.set_stylebox("normal", "LineEdit", le)
	t.set_stylebox("focus", "LineEdit", flat.call(SURF, 4, ORANGE, 2))
	t.set_font("font", "LineEdit", f_bold)
	t.set_font_size("font_size", "LineEdit", 26)
	var sb := StyleBoxFlat.new()
	sb.bg_color = Color(1, 1, 1, 0.18)
	sb.set_corner_radius_all(3)
	t.set_stylebox("grabber", "VScrollBar", sb)
	t.set_stylebox("grabber_highlight", "VScrollBar", sb)
	t.set_stylebox("grabber_pressed", "VScrollBar", sb)
	var sc := StyleBoxEmpty.new()
	t.set_stylebox("scroll", "VScrollBar", sc)
	_theme = t
	return t

static func icon(name: String) -> Texture2D:
	if _icons.has(name): return _icons[name]
	var p := "res://assets/icons/%s.svg" % name
	var tex: Texture2D = load(p) if ResourceLoader.exists(p) else null
	_icons[name] = tex
	return tex

const ITEM_ICON := {"copper_wire": "metal-bar", "broken_phone": "smartphone", "phone": "smartphone", "lockpick": "lock-picking", "watering_can": "watering-can", "baggies": "swap-bag",
	"fertilizer": "chips-bag", "seed_og": "plant-seed", "seed_haze": "plant-seed", "seed_ghost": "plant-seed",
	"bud_og": "hemp", "bud_haze": "hemp", "bud_ghost": "hemp", "bag_og": "joint", "bag_haze": "joint", "bag_ghost": "joint",
	"pot": "plant-seed", "grow_lamp": "light-bulb", "miner_1": "server-rack", "miner_2": "server-rack", "miner_3": "server-rack",
	"safe_small": "padlock", "chair": "toolbox", "plant_deco": "hemp", "bat": "baseball-bat", "knife": "knife-fork",
	"crowbar": "crowbar", "machete": "machete", "baton": "police-badge", "pistol": "pistol-gun", "revolver": "pistol-gun",
	"smg": "pistol-gun", "police_pistol": "pistol-gun", "ammo_9": "ammo-box", "ammo_357": "ammo-box", "burger": "hamburger",
	"coffee": "coffee-cup", "soda": "coffee-cup", "chips": "chips-bag", "bandage": "medicine-pills", "watch": "pocket-watch",
	"necklace": "necklace", "laptop": "laptop", "package": "cardboard-box-closed", "fists": "fist",
	"hammer": "claw-hammer", "golf_club": "golf-flag", "fire_axe": "war-axe", "pipe": "lead-pipe", "knuckles": "brass-knuckles",
	"switchblade": "switchblade", "sledgehammer": "warhammer", "katana": "katana", "zip_gun": "pistol-gun", "sawn_off": "sawed-off-shotgun",
	"shells": "shotgun-rounds", "scrap_metal": "cog", "charcoal": "thrown-charcoal", "spring_kit": "spring", "gunpowder": "powder",
	"bp_zip": "scroll-unfurled", "bp_katana": "scroll-unfurled", "bp_sawnoff": "scroll-unfurled", "workbench": "anvil"}

static func item_icon(k: String) -> Texture2D:
	return icon(ITEM_ICON.get(k, "cardboard-box-closed"))

static func label(text: String, size := 22, col := TXT, font: Font = null) -> Label:
	fonts()
	var l := Label.new()
	l.text = text
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", col)
	l.add_theme_font_override("font", font if font else f_body)
	return l

## Wrapped paragraph.
static func para(text: String, size := 22, col := TXT2, width := 1150) -> Label:
	var l := label(text, size, col)
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	l.custom_minimum_size.x = width
	l.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	return l

static func title(text: String, size := 64) -> Label:
	fonts()
	var l := label(text.to_upper(), size, TXT, f_title)
	return l

static func head(text: String, size := 30, col := TXT) -> Label:
	fonts()
	return label(text.to_upper(), size, col, f_head)

static func tag(text: String, size := 18, col := TXT2) -> Label:
	fonts()
	var l := label(text.to_upper(), size, col, f_label)
	return l

## Orange (primary) or blue (secondary) action button, slanted like the reference.
static func button(text: String, kind := "primary", cb: Callable = Callable(), min_w := 0) -> Button:
	fonts()
	var b := Button.new()
	b.text = text.to_upper()
	b.custom_minimum_size = Vector2(min_w, 64)
	b.focus_mode = Control.FOCUS_NONE
	b.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	var c := ORANGE if kind == "primary" else (BLUE if kind == "secondary" else (BAD if kind == "danger" else SURF2))
	var fc := Color("1b1206") if kind == "primary" else TXT
	for st in ["normal", "hover", "pressed", "disabled"]:
		var s := StyleBoxFlat.new()
		s.bg_color = c if st == "normal" else (c.lightened(0.1) if st == "hover" else (c.darkened(0.15) if st == "pressed" else c.darkened(0.55)))
		s.skew = Vector2(0.18, 0)
		s.set_corner_radius_all(2)
		s.content_margin_left = 26
		s.content_margin_right = 26
		s.content_margin_top = 8
		s.content_margin_bottom = 8
		s.anti_aliasing = true
		b.add_theme_stylebox_override(st, s)
	b.add_theme_font_override("font", f_head)
	b.add_theme_font_size_override("font_size", 26)
	b.add_theme_color_override("font_color", fc)
	b.add_theme_color_override("font_hover_color", fc)
	b.add_theme_color_override("font_pressed_color", fc)
	b.add_theme_color_override("font_disabled_color", fc.darkened(0.4) if kind == "primary" else TXT2.darkened(0.4))
	if cb.is_valid():
		b.pressed.connect(func():
			Sfx.click()
			cb.call())
	UIW.press_anim(b)
	return b

## A colour chip to pick a skin tone, hair colour or paint. Selected = white ring; locked = dimmed with a dot.
static func swatch(col: Color, selected: bool, cb: Callable, sz := 56, col2 := Color(0, 0, 0, 0), locked := false) -> Button:
	var b := Button.new()
	b.custom_minimum_size = Vector2(sz, sz)
	b.focus_mode = Control.FOCUS_NONE
	for st in ["normal", "hover", "pressed", "disabled"]:
		var s := StyleBoxFlat.new()
		s.bg_color = col.darkened(0.45) if locked else col
		s.set_corner_radius_all(sz / 2)
		s.set_border_width_all(4 if selected else 2)
		s.border_color = TXT if selected else (col2 if col2.a > 0.0 else col.darkened(0.3))
		s.anti_aliasing = true
		b.add_theme_stylebox_override(st, s)
	if locked:
		b.text = "•"
		b.add_theme_color_override("font_color", TXT2)
	b.pressed.connect(func():
		Sfx.click()
		cb.call())
	return b

static func panel_style(alpha := 0.92, radius := 6) -> StyleBoxFlat:
	var s := StyleBoxFlat.new()
	s.bg_color = Color(INK, alpha)
	s.set_corner_radius_all(radius)
	s.content_margin_left = 24
	s.content_margin_right = 24
	s.content_margin_top = 20
	s.content_margin_bottom = 20
	s.shadow_color = Color(0, 0, 0, 0.35)
	s.shadow_size = 18
	return s

static func hbox(sep := 12) -> HBoxContainer:
	var h := HBoxContainer.new()
	h.add_theme_constant_override("separation", sep)
	return h

static func vbox(sep := 12) -> VBoxContainer:
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", sep)
	return v

static func icon_rect(tex: Texture2D, sz := 40, col := TXT) -> TextureRect:
	var r := TextureRect.new()
	r.texture = tex
	r.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	r.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	r.custom_minimum_size = Vector2(sz, sz)
	r.modulate = col
	r.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return r

## Slanted card like the hero gallery: icon on top, name, coloured foot strip with a value.
static func card(name: String, foot: String, col: Color, tex: Texture2D, cb: Callable, w := 190, h := 220, disabled := false) -> Control:
	fonts()
	var card := Button.new()
	card.custom_minimum_size = Vector2(w, h)
	card.focus_mode = Control.FOCUS_NONE
	card.clip_contents = false
	for st in ["normal", "hover", "pressed", "disabled"]:
		var s := StyleBoxFlat.new()
		s.bg_color = Color("e9e9e4") if st != "pressed" else Color("d5d5cf")
		if st == "hover": s.bg_color = Color("f7f7f2")
		if disabled: s.bg_color = Color("6c6f76")
		s.skew = Vector2(0.16, 0)
		s.set_corner_radius_all(2)
		s.border_width_bottom = 34
		s.border_color = col if not disabled else col.darkened(0.5)
		s.anti_aliasing = true
		card.add_theme_stylebox_override(st, s)
	var v := vbox(2)
	v.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	v.offset_top = 14
	v.offset_bottom = -2
	v.mouse_filter = Control.MOUSE_FILTER_IGNORE
	card.add_child(v)
	var ic := icon_rect(tex, int(h * 0.36), Color("23262d") if not disabled else Color("3a3d44"))
	ic.size_flags_vertical = Control.SIZE_EXPAND_FILL
	v.add_child(ic)
	var nl := label(name.to_upper(), 24, Color("23262d"), f_head)
	nl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	nl.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	nl.custom_minimum_size.x = w - 20
	nl.mouse_filter = Control.MOUSE_FILTER_IGNORE
	v.add_child(nl)
	var fl := label(foot, 22, Color.WHITE, f_label)
	fl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	fl.custom_minimum_size.y = 34
	fl.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	fl.mouse_filter = Control.MOUSE_FILTER_IGNORE
	v.add_child(fl)
	if cb.is_valid():
		card.pressed.connect(func():
			Sfx.click()
			cb.call())
	card.disabled = disabled
	UIW.press_anim(card)
	return card

## Little key chip used in prompts ("ENTER  CHAT").
static func keychip(key: String, text: String) -> Control:
	fonts()
	var h := hbox(10)
	var k := PanelContainer.new()
	var s := StyleBoxFlat.new()
	s.bg_color = Color(0, 0, 0, 0.0)
	s.border_color = Color(1, 1, 1, 0.55)
	s.set_border_width_all(2)
	s.set_corner_radius_all(3)
	s.content_margin_left = 8
	s.content_margin_right = 8
	s.content_margin_top = 1
	s.content_margin_bottom = 1
	k.add_theme_stylebox_override("panel", s)
	k.add_child(label(key.to_upper(), 16, TXT, f_label))
	h.add_child(k)
	h.add_child(label(text.to_upper(), 22, TXT, f_head))
	return h
