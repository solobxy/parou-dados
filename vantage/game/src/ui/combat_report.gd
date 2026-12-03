class_name CombatReport
extends Control
## Relatório de combate ao morrer: quem matou, com que arma e com quanta vida ficou, e por cada inimigo com
## quem houve troca de tiros nesta ronda o dano dado e levado e os acertos por zona (cabeça/corpo/pernas).
## Fica 9 s e desaparece; volta a esconder-se quando a ronda recomeça.

var view
var data: Dictionary = {}
var t := 0.0
const LIFE := 9.0
const W := 340.0

func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	visible = false

func show_report(m: Dictionary) -> void:
	data = m
	t = 0.0
	visible = true
	var n: int = (m.get("rows", []) as Array).size()
	size = Vector2(W, 74.0 + 52.0 * n)
	queue_redraw()

func hide_report() -> void:
	visible = false
	data = {}

func _process(d: float) -> void:
	if not visible: return
	t += d
	if t > LIFE or (view and view.alive): hide_report()
	queue_redraw()

func _draw() -> void:
	if data.is_empty(): return
	var a := clampf((LIFE - t) / 0.6, 0.0, 1.0) * clampf(t / 0.18, 0.0, 1.0)
	var f := UI.font("cond")
	var r := Rect2(Vector2.ZERO, size)
	draw_colored_polygon(UI.chamfer_points(r, 10, [true, false, true, false]), Color(0.03, 0.04, 0.06, 0.82 * a))
	draw_rect(Rect2(0, 0, 3, size.y), Color(UI.ENEMY, 0.9 * a))
	var killer := str(data.get("killerName", "")).replace(" (bot)", "")
	var wid := int(data.get("wid", -1))
	draw_string(f, Vector2(14, 22), "COMBAT REPORT", HORIZONTAL_ALIGNMENT_LEFT, -1, 13, Color(1, 1, 1, 0.5 * a))
	draw_string(f, Vector2(W - 200, 22), "HITS  HEAD·BODY·LEGS", HORIZONTAL_ALIGNMENT_RIGHT, 186, 11, Color(1, 1, 1, 0.38 * a))
	var head := "KILLED BY  " + killer if killer != "" else "YOU DIED"
	draw_string(f, Vector2(14, 48), head, HORIZONTAL_ALIGNMENT_LEFT, W - 120, 22, Color(UI.ENEMY, a))
	if wid >= 0 and wid != 255:
		var tex := Icons.get_icon(Data.weapon(wid).key)
		if tex: draw_texture_rect(tex, Rect2(W - 110, 26, 76, 28), false, Color(1, 1, 1, 0.85 * a))
	elif wid == 255:
		draw_string(f, Vector2(W - 120, 48), "ABILITY", HORIZONTAL_ALIGNMENT_RIGHT, 106, 15, Color(1, 1, 1, 0.7 * a))
	if bool(data.get("hs", false)):
		draw_string(f, Vector2(W - 120, 66), "HEADSHOT", HORIZONTAL_ALIGNMENT_RIGHT, 106, 12, Color(UI.GOLD, a))
	var y := 70.0
	for row in data.get("rows", []):
		var nm := str(row.get("name", "")).replace(" (bot)", "")
		var is_k := int(row.get("pid", -1)) == int(data.get("killer", 0))
		draw_rect(Rect2(10, y, W - 20, 46), Color(1, 1, 1, (0.07 if is_k else 0.04) * a))
		draw_string(f, Vector2(18, y + 20), nm, HORIZONTAL_ALIGNMENT_LEFT, 130, 17, Color(1, 1, 1, 0.95 * a))
		var st := ""
		if bool(row.get("alive", false)):
			st = "%d HP" % int(row.get("hp", 0))
			if int(row.get("armor", 0)) > 0: st += "  +%d" % int(row.get("armor", 0))
		else: st = "DEAD"
		draw_string(f, Vector2(18, y + 39), st, HORIZONTAL_ALIGNMENT_LEFT, 130, 13, Color(UI.ENEMY if st != "DEAD" else Color(1, 1, 1, 0.45), a))
		# dano dado (verde) e levado (vermelho), com acertos cabeça/corpo/pernas
		var hd: Array = row.get("hitsDealt", [0, 0, 0])
		var ht: Array = row.get("hitsTaken", [0, 0, 0])
		_col(f, Vector2(150, y), "DEALT", int(row.get("dealt", 0)), hd, Color(UI.ALLY, a), a)
		_col(f, Vector2(244, y), "TAKEN", int(row.get("taken", 0)), ht, Color(UI.ENEMY, a), a)
		y += 52.0

## coluna: rótulo, número grande e acertos «c/c/p»
func _col(f: Font, p: Vector2, lab: String, v: int, hits: Array, col: Color, a: float) -> void:
	draw_string(f, p + Vector2(0, 14), lab, HORIZONTAL_ALIGNMENT_LEFT, -1, 11, Color(1, 1, 1, 0.45 * a))
	draw_string(f, p + Vector2(0, 38), str(v), HORIZONTAL_ALIGNMENT_LEFT, -1, 22, col)
	var hs := "%d·%d·%d" % [int(hits[0]), int(hits[1]), int(hits[2])]
	draw_string(f, p + Vector2(42, 37), hs, HORIZONTAL_ALIGNMENT_LEFT, -1, 12, Color(1, 1, 1, 0.55 * a))
