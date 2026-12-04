class_name KillBanner
extends Control
## Emblema de kill (desenho próprio do TURF): o "T" da marca dentro de um escudo angular.
## Cada kill na ronda junta lâminas à volta (1, 2, 3...), o ACE fica dourado com coroa de raios.
## Headshot: mira a atravessar o escudo e etiqueta própria. Entrada com impacto (escala com ressalto,
## clarão, onda de choque) e saída suave. Tudo vetorial e nítido em qualquer resolução.

const HOLD := 1.45
const OUT := 0.28

var count := 0           # kills nesta ronda (mostradas)
var ace := false
var head := false
var accent := Color("ece8e1")
var label := ""
var t := 99.0
var _glow: GradientTexture2D

func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	_glow = GradientTexture2D.new()
	_glow.fill = GradientTexture2D.FILL_RADIAL
	_glow.fill_from = Vector2(0.5, 0.5); _glow.fill_to = Vector2(1.0, 0.5)
	var g := Gradient.new()
	g.set_color(0, Color(1, 1, 1, 0.55)); g.set_color(1, Color(1, 1, 1, 0.0))
	_glow.gradient = g
	_glow.width = 128; _glow.height = 128
	visible = false

## n = kills do jogador nesta ronda, enemies = tamanho da equipa inimiga, hs = foi à cabeça
## skin = coleção da skin da arma que matou: as skins com banner próprio têm sons próprios (sobem a cada kill)
func show_kill(n: int, enemies: int, hs: bool, col: Color, skin := "") -> void:
	count = n
	ace = n >= enemies
	head = hs
	accent = Color("f5c451") if ace else col
	label = "ACE" if ace else ["", "", "DOUBLE KILL", "TRIPLE KILL", "QUADRA KILL"][mini(n, 4)]
	t = 0.0
	visible = true
	var lvl := 5 if ace else mini(n, 4)
	if skin != "" and Sfx.stream("kb_%s_%d" % [skin, lvl]) != null:
		Sfx.play("kb_%s_%d" % [skin, lvl], -1.0, 1.0, false)
		# o clique base fica por baixo, mais baixo, para a kill continuar a ler-se igual em todas as skins
		Sfx.play("kill_%d" % lvl, -9.0, 1.0, false)
		if hs: Sfx.play("kb_%s_hs" % skin if Sfx.stream("kb_%s_hs" % skin) != null else "kill_head", -3.0, 1.0, false)
	else:
		Sfx.play("kill_%d" % lvl, -1.0, 1.0, false)
		if hs: Sfx.play("kill_head", -4.0, 1.0, false)

func _process(d: float) -> void:
	if not visible: return
	t += d
	if t > HOLD + OUT:
		visible = false
	queue_redraw()

static func _back(x: float) -> float:
	# ease-out com ressalto (estilo "back")
	var c1 := 1.9
	var c3 := c1 + 1.0
	x = clampf(x, 0.0, 1.0)
	return 1.0 + c3 * pow(x - 1.0, 3) + c1 * pow(x - 1.0, 2)

func _draw() -> void:
	var c := size / 2.0
	var a := 1.0
	if t > HOLD: a = 1.0 - clampf((t - HOLD) / OUT, 0.0, 1.0)
	var pop := 1.5 - 0.5 * _back(t / 0.2)
	if t > HOLD: pop = 1.0 - 0.08 * (t - HOLD) / OUT
	var s := 44.0 * pop            # meia altura do escudo
	var col := Color(accent, a)
	var white := Color(1, 1, 1, a)
	# halo suave por trás
	var hr := s * (3.2 if ace else 2.4)
	draw_texture_rect(_glow, Rect2(c - Vector2(hr, hr), Vector2(hr, hr) * 2.0), false, Color(accent, 0.35 * a))
	# onda de choque
	if t < 0.45:
		var k := t / 0.45
		var r := s * (1.2 + 2.2 * (1.0 - pow(1.0 - k, 3)))
		draw_arc(c, r, 0, TAU, 48, Color(accent, 0.8 * (1.0 - k)), 3.0 * (1.0 - k) + 1.0, true)
	# coroa de raios do ACE (gira devagar)
	if ace:
		for i in 12:
			var ang := t * 0.6 + i * TAU / 12.0
			var r0 := s * 1.9
			var r1 := s * (2.55 if i % 2 == 0 else 2.25)
			var dir := Vector2.from_angle(ang)
			var nrm := dir.orthogonal() * s * 0.07
			_poly([c + dir * r0 + nrm, c + dir * r1, c + dir * r0 - nrm], Color(accent, 0.85 * a))
	# lâminas: 2 = asas, 3 = diagonais de cima, 4 = diagonais de baixo; a mais recente entra a deslizar
	var shown := 4 if ace else count
	for lvl in range(2, shown + 1):
		var newest := lvl == shown and not ace
		var slide := 1.0
		if newest: slide = 1.0 + 0.9 * (1.0 - _back(clampf((t - 0.04) / 0.22, 0.0, 1.0)))
		for side in [-1.0, 1.0]:
			_blade(c, s, lvl, side, slide, col)
	# escudo (hexágono alongado, cortado em baixo) com contorno
	var sh := _shield(c, s)
	_poly(sh, Color(0.06, 0.07, 0.1, 0.92 * a))
	draw_polyline(_closed(sh), col, 3.0, true)
	var inner := _shield(c, s * 0.8)
	draw_polyline(_closed(inner), Color(accent, 0.35 * a), 1.5, true)
	# núcleo: o T da marca (barra com pontas em bisel + haste afilada)
	var bar := [Vector2(-0.5, -0.46), Vector2(0.5, -0.46), Vector2(0.42, -0.26), Vector2(-0.42, -0.26)]
	var stem := [Vector2(-0.11, -0.18), Vector2(0.11, -0.18), Vector2(0.07, 0.44), Vector2(0, 0.54), Vector2(-0.07, 0.44)]
	for shape in [bar, stem]:
		var vp := PackedVector2Array()
		for p in shape: vp.append(c + p * s)
		_poly(vp, col)
	# headshot: mira a atravessar o escudo
	if head:
		var hs_c := Color(1, 1, 1, a)
		var gap := s * 1.12
		var ln := s * 0.5
		for dir in [Vector2.UP, Vector2.DOWN, Vector2.LEFT, Vector2.RIGHT]:
			draw_line(c + dir * gap, c + dir * (gap + ln), hs_c, 3.0, true)
		draw_arc(c, s * 1.12, 0, TAU, 48, Color(1, 1, 1, 0.5 * a), 1.5, true)
	# clarão branco na entrada
	if t < 0.14:
		var fl := 1.0 - t / 0.14
		_poly(sh, Color(1, 1, 1, 0.85 * fl * a))
	# etiquetas
	var f := UI.font("display")
	var y := c.y + 44.0 * (2.7 if ace else (1.75 if head else 1.45)) + 34
	if label != "":
		var lk := clampf((t - 0.08) / 0.18, 0.0, 1.0)
		var sp := 6.0 * (1.0 - lk)
		_label(f, label, y, 30, Color(accent if ace else Color.WHITE, a * lk), sp)
		y += 26
	if head:
		var hk := clampf((t - 0.12) / 0.18, 0.0, 1.0)
		_label(UI.font("cond"), "HEADSHOT", y, 16, Color(1, 1, 1, 0.85 * a * hk), 3.0 * (1.0 - hk) + 2.0)

func _label(f: Font, text: String, y: float, fs: int, col: Color, spacing: float) -> void:
	# texto centrado com espaçamento entre letras (abre ao entrar) e sombra para ler sobre o mapa
	var w := 0.0
	for ch in text: w += f.get_string_size(ch, HORIZONTAL_ALIGNMENT_LEFT, -1, fs).x + spacing
	w -= spacing
	var x := size.x / 2.0 - w / 2.0
	for ch in text:
		draw_string(f, Vector2(x + 1.5, y + 2), ch, HORIZONTAL_ALIGNMENT_LEFT, -1, fs, Color(0, 0, 0, col.a * 0.55))
		draw_string(f, Vector2(x, y), ch, HORIZONTAL_ALIGNMENT_LEFT, -1, fs, col)
		x += f.get_string_size(ch, HORIZONTAL_ALIGNMENT_LEFT, -1, fs).x + spacing

func _shield(c: Vector2, s: float) -> PackedVector2Array:
	return PackedVector2Array([c + Vector2(0, -1.0) * s, c + Vector2(0.78, -0.55) * s, c + Vector2(0.78, 0.38) * s,
		c + Vector2(0.22, 1.0) * s, c + Vector2(-0.22, 1.0) * s, c + Vector2(-0.78, 0.38) * s, c + Vector2(-0.78, -0.55) * s])

func _blade(c: Vector2, s: float, lvl: int, side: float, slide: float, col: Color) -> void:
	# lâminas em forma de seta com entalhe (base, ponta, base, entalhe) e um fio de luz até à ponta
	var pts: Array
	match lvl:
		2: pts = [Vector2(0.86, -0.34), Vector2(2.05, -0.04), Vector2(0.86, 0.26), Vector2(1.12, -0.04)]       # asa
		3: pts = [Vector2(0.5, -0.86), Vector2(1.5, -1.6), Vector2(0.98, -0.6), Vector2(0.9, -0.92)]           # cima
		_: pts = [Vector2(0.5, 0.78), Vector2(1.28, 1.5), Vector2(0.92, 0.5), Vector2(0.86, 0.84)]             # baixo
	var poly := PackedVector2Array()
	for p in pts:
		var q: Vector2 = p * Vector2(side, 1.0)
		poly.append(c + q * s * slide)
	var a := col.a * clampf(2.0 - slide, 0.0, 1.0)
	_poly(PackedVector2Array([poly[0], poly[1], poly[3]]), Color(col, a))
	_poly(PackedVector2Array([poly[3], poly[1], poly[2]]), Color(col.darkened(0.25), a))
	draw_polyline(_closed(poly), Color(col, a), 1.2, true)
	draw_line(poly[3], poly[1], Color(1, 1, 1, 0.55 * a), 1.2, true)

func _poly(p, col: Color) -> void:
	var pp: PackedVector2Array = PackedVector2Array(p) if p is Array else p
	draw_colored_polygon(pp, col)

func _closed(p: PackedVector2Array) -> PackedVector2Array:
	var q := p.duplicate()
	q.append(p[0])
	return q
