class_name MatchFound
extends Control
## «MATCH FOUND» em ecrã cheio antes da escolha de agente, como no Valorant: letras vermelhas enormes e a contagem;
## depois o cartão do mapa (arte própria: vista aérea do mapa a aproximar-se devagar, nome enorme, modo, sítios da
## spike e a frase do mapa) e só então a escolha de agentes aparece por baixo.

const DUR := 2.2          # MATCH FOUND
const MAP_DUR := 3.6      # cartão do mapa
const FADE := 0.35
var t := 0.0
var map_name := ""
var mode_name := ""
var mode_key := ""
var _map_tex: Texture2D

func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_STOP
	Sfx.play("confirm", -4.0)
	_map_tex = Mastery.map_tex(map_name) if map_name != "" else null

func _process(d: float) -> void:
	var was_map := t >= DUR
	t += minf(d, 0.25)   # um engasgo isolado não salta o cartão do mapa de uma vez
	if not was_map and t >= DUR and map_name != "": Sfx.play("select", -4.0)
	var end := DUR + (MAP_DUR if map_name != "" else 0.0)
	# a escolha acabou antes (todos trancaram): sai já para se ver o ecrã VS
	if t < end and get_tree().get_first_node_in_group("vs_screen") != null: t = end
	if t > end: modulate.a = maxf(0.0, 1.0 - (t - end) / FADE)
	if t > end + FADE: queue_free()
	queue_redraw()

func _draw() -> void:
	if t < DUR or map_name == "": _draw_found()
	else: _draw_map(t - DUR)

func _draw_found() -> void:
	var vs := get_viewport_rect().size
	draw_rect(Rect2(Vector2.ZERO, vs), Color(0.03, 0.035, 0.05, 1.0))
	# faixas diagonais vermelhas a passar devagar (o fundo da fila)
	for k in 7:
		var x := fposmod(k * vs.x / 6.0 + t * 60.0, vs.x * 1.2) - vs.x * 0.1
		draw_colored_polygon(PackedVector2Array([Vector2(x, 0), Vector2(x + 26, 0), Vector2(x - vs.y * 0.35 + 26, vs.y), Vector2(x - vs.y * 0.35, vs.y)]), Color(UI.ENEMY, 0.05))
	var pop := clampf(t / 0.18, 0.0, 1.0)
	var big := UI.fit_size(UI.font("display"), "MATCH FOUND", vs.x * 0.8, int(vs.y * 0.2), 40)
	var fs := int(big * (1.12 - 0.12 * pop))
	var f := UI.font("display")
	var y := vs.y * 0.47
	draw_string(f, Vector2(0, y), "MATCH FOUND", HORIZONTAL_ALIGNMENT_CENTER, vs.x, fs, Color(UI.ENEMY, pop))
	var n := maxi(1, int(ceil(DUR - t)))
	draw_string(f, Vector2(0, y + vs.y * 0.17), str(n), HORIZONTAL_ALIGNMENT_CENTER, vs.x, int(vs.y * 0.13), Color(UI.TEXT, pop))
	var sub := (mode_name + "  ·  " + map_name).to_upper() if map_name != "" else mode_name.to_upper()
	draw_string(UI.font("cond"), Vector2(0, y + vs.y * 0.26), sub, HORIZONTAL_ALIGNMENT_CENTER, vs.x, 20, Color(UI.TEXT2, pop))
	# o cartão do mapa começa a entrar por trás nos últimos 0,25 s (corte limpo, sem flash preto)
	if map_name != "" and t > DUR - 0.25:
		var a := (t - (DUR - 0.25)) / 0.25
		draw_rect(Rect2(Vector2.ZERO, vs), Color(0.03, 0.035, 0.05, a))

func _draw_map(u: float) -> void:
	var vs := get_viewport_rect().size
	var e_in := 1.0 - pow(1.0 - clampf(u / 0.45, 0.0, 1.0), 3.0)
	draw_rect(Rect2(Vector2.ZERO, vs), Color(0.03, 0.035, 0.05, 1.0))
	# arte do mapa a ocupar o ecrã, a aproximar-se devagar (Ken Burns) e a escorregar um pouco para a esquerda
	if _map_tex:
		var z := 1.06 + 0.05 * (u / MAP_DUR)
		var w := vs.x * z
		var h := w * _map_tex.get_size().y / _map_tex.get_size().x
		if h < vs.y * z: h = vs.y * z; w = h * _map_tex.get_size().x / _map_tex.get_size().y
		var pos := Vector2((vs.x - w) * (0.5 + 0.08 * (u / MAP_DUR)), (vs.y - h) * 0.5)
		draw_texture_rect(_map_tex, Rect2(pos, Vector2(w, h)), false, Color(1, 1, 1, e_in))
	# escurecer à esquerda e em baixo para o texto, faixa da cor do modo
	var shade := PackedVector2Array([Vector2(0, 0), Vector2(vs.x * 0.75, 0), Vector2(vs.x * 0.45, vs.y), Vector2(0, vs.y)])
	var cs := PackedColorArray([Color(0.02, 0.025, 0.04, 0.9), Color(0.02, 0.025, 0.04, 0.0), Color(0.02, 0.025, 0.04, 0.0), Color(0.02, 0.025, 0.04, 0.95)])
	draw_polygon(shade, cs)
	draw_polygon(PackedVector2Array([Vector2(0, vs.y * 0.55), Vector2(vs.x, vs.y * 0.55), vs, Vector2(0, vs.y)]),
		PackedColorArray([Color(0.02, 0.025, 0.04, 0.0), Color(0.02, 0.025, 0.04, 0.0), Color(0.02, 0.025, 0.04, 0.85), Color(0.02, 0.025, 0.04, 0.85)]))
	var accent := UI.ENEMY if mode_key == "comp" else UI.ALLY
	var lx := vs.x * 0.065
	var slide := (1.0 - e_in) * 40.0
	var f := UI.font("display")
	var fc := UI.font("cond")
	var nm := map_name.to_upper()
	var fs := UI.fit_size(f, nm, vs.x * 0.6, int(vs.y * 0.3), 40)
	var base_y := vs.y * 0.62
	draw_string(fc, Vector2(lx + slide, base_y - fs * 0.99), "MAP", HORIZONTAL_ALIGNMENT_LEFT, -1, int(maxf(16.0, vs.y * 0.026)), Color(accent, e_in))
	draw_string(f, Vector2(lx - 6 + slide * 0.5, base_y), nm, HORIZONTAL_ALIGNMENT_LEFT, -1, fs, Color(UI.TEXT, e_in))
	var line_w := minf(vs.x * 0.42, f.get_string_size(nm, HORIZONTAL_ALIGNMENT_LEFT, -1, fs).x) * e_in
	draw_rect(Rect2(lx, base_y + vs.y * 0.025, line_w, 3), accent)
	var hook := _hook()
	var sy := base_y + vs.y * 0.075
	var sub_fs := int(maxf(18.0, vs.y * 0.032))
	draw_string(fc, Vector2(lx, sy), (mode_name + "   ·   SPIKE SITES  A  ·  B").to_upper(), HORIZONTAL_ALIGNMENT_LEFT, vs.x * 0.6, sub_fs, Color(UI.TEXT2, e_in))
	if hook != "": draw_string(UI.font("medium"), Vector2(lx, sy + sub_fs * 1.5), hook, HORIZONTAL_ALIGNMENT_LEFT, vs.x * 0.55, int(sub_fs * 0.95), Color(UI.TEXT, 0.85 * e_in))
	# em baixo à direita: barra de carregamento até à escolha de agentes
	var k := clampf(u / MAP_DUR, 0.0, 1.0)
	var bw := minf(320.0, vs.x * 0.22)
	var bx := vs.x - lx - bw
	var by := vs.y - vs.y * 0.08
	draw_string(fc, Vector2(bx, by - 12), "PREPARING AGENT SELECT", HORIZONTAL_ALIGNMENT_LEFT, bw, 15, Color(UI.TEXT2, e_in))
	draw_rect(Rect2(bx, by, bw, 3), Color(1, 1, 1, 0.12))
	draw_rect(Rect2(bx, by, bw * k, 3), accent)

## a frase do mapa (1.ª frase do «hook» dos dados), se houver
func _hook() -> String:
	var m: Dictionary = Data.maps.get(map_name.to_upper(), {})
	var h := str(m.get("meta", {}).get("hook", ""))
	if h == "": return ""
	var i := h.find("?")
	if i < 0: i = h.find(".")
	return h.substr(0, i + 1) if i > 0 else h
