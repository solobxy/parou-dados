class_name MatchFound
extends Control
## «MATCH FOUND» em ecrã cheio antes da escolha de agente, como no Valorant:
## letras vermelhas enormes, a contagem por baixo, e depois desaparece para a seleção.

const DUR := 2.2
var t := 0.0
var map_name := ""
var mode_name := ""

func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_STOP
	Sfx.play("confirm", -4.0)

func _process(d: float) -> void:
	t += d
	if t > DUR: modulate.a = maxf(0.0, 1.0 - (t - DUR) / 0.3)
	if t > DUR + 0.3: queue_free()
	queue_redraw()

func _draw() -> void:
	var vs := get_viewport_rect().size
	draw_rect(Rect2(Vector2.ZERO, vs), Color(0.03, 0.035, 0.05, 1.0))
	# faixas diagonais vermelhas a passar devagar (o fundo da fila no Valorant)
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
