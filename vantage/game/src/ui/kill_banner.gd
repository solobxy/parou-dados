class_name KillBanner
extends Control
## Emblema de kill do TURF (arte gerada com o Meshy, assets/icons/ui/kill_*.png): o "T" da marca dentro de um escudo
## angular. Cada kill na ronda junta lâminas à volta (1, 2, 3...), o ACE fica dourado com coroa de raios.
## Headshot: mira a atravessar o escudo e etiqueta própria. Entrada com impacto (escala com ressalto,
## clarão, onda de choque) e saída suave.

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
	var white := Color(1, 1, 1, a)
	# halo suave por trás
	var hr := s * (3.2 if ace else 2.4)
	draw_texture_rect(_glow, Rect2(c - Vector2(hr, hr), Vector2(hr, hr) * 2.0), false, Color(accent, 0.35 * a))
	# onda de choque
	if t < 0.45:
		var k := t / 0.45
		var r := s * (1.2 + 2.2 * (1.0 - pow(1.0 - k, 3)))
		draw_arc(c, r, 0, TAU, 48, Color(accent, 0.8 * (1.0 - k)), 3.0 * (1.0 - k) + 1.0, true)
	# emblema (arte gerada, assets/icons/ui/kill_<n>.png): escudo com o T; 2-4 kills juntam lâminas, o ACE é dourado
	# com coroa de raios. As de 1-4 são prateadas e levam a cor da equipa/skin; células iguais = escudo do mesmo tamanho
	var key := "kill_ace" if ace else "kill_%d" % clampi(count, 1, 4)
	var eh := s * 2.0 / 0.678         # o escudo ocupa 67,8 % da altura da imagem
	UI.draw_icon_at(self, key, c, eh, white if ace else Color(accent.lerp(Color.WHITE, 0.35), a))
	# headshot: mira a atravessar o escudo
	if head:
		UI.draw_icon_at(self, "kill_hs", c, s * 3.1 / 0.775, Color(1, 1, 1, 0.9 * a))     # anel por fora do escudo
	# clarão branco na entrada
	if t < 0.14:
		var fl := 1.0 - t / 0.14
		UI.draw_icon_at(self, key, c, eh, Color(2.0, 2.0, 2.0, 0.7 * fl * a))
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
