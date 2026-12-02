class_name PriceChart
extends Control
## Bitcoin price line (last ~15 minutes from the server).

const K = preload("res://src/ui/kit.gd")

func _process(_d: float) -> void:
	queue_redraw()

func _draw() -> void:
	var h: Array = Game.btc_hist
	draw_rect(Rect2(Vector2.ZERO, size), Color(1, 1, 1, 0.03))
	if h.size() < 2:
		draw_string(K.f_label, Vector2(20, 40), "Waiting for price data…", HORIZONTAL_ALIGNMENT_LEFT, -1, 22, K.TXT2)
		return
	var lo: float = h.min()
	var hi: float = h.max()
	if hi - lo < 1: hi = lo + 1
	var pts := PackedVector2Array()
	for i in h.size():
		var x := 20.0 + (size.x - 140.0) * i / float(h.size() - 1)
		var y := size.y - 30.0 - (size.y - 60.0) * (float(h[i]) - lo) / (hi - lo)
		pts.append(Vector2(x, y))
	var up: bool = h[-1] >= h[0]
	var col := K.GOOD if up else K.BAD
	for i in 4:
		var y := 30.0 + (size.y - 60.0) * i / 3.0
		draw_line(Vector2(20, y), Vector2(size.x - 120, y), Color(1, 1, 1, 0.06))
		draw_string(K.f_label, Vector2(size.x - 110, y + 6), Game.money(hi - (hi - lo) * i / 3.0), HORIZONTAL_ALIGNMENT_LEFT, -1, 16, K.TXT2)
	draw_polyline(pts, col, 3.0, true)
	draw_circle(pts[-1], 5, col)
	draw_string(K.f_head, Vector2(20, 26), "BTC  " + Game.money(h[-1]) + ("  ▲" if up else "  ▼"), HORIZONTAL_ALIGNMENT_LEFT, -1, 26, col)
