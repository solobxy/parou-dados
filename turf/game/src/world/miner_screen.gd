class_name MinerScreen
extends Control
## The little terminal shown on a crypto miner: hashrate, mined coins, live price, a scrolling hash log.

# model -> [screen centre, screen size] on the miner model
const SCREEN := {
	"miner_1": [Vector3(0, 0.33, 0.201), Vector2(0.2, 0.12)],
	"miner_2": [Vector3(0, 0.55, 0.251), Vector2(0.26, 0.16)],
	"miner_3": [Vector3(0, 1.32, 0.301), Vector2(0.36, 0.22)],
}
var item: Dictionary
var _lines: Array[String] = []
var _t := 0.0
var _font: Font

func _ready() -> void:
	_font = load("res://assets/fonts/BarlowCondensed-SemiBold.ttf")
	for i in 6: _lines.append(_hash())

func _hash() -> String:
	var h := ""
	for i in 20: h += "0123456789abcdef"[randi() % 16]
	return h

func _process(d: float) -> void:
	_t += d
	if _t > 0.35:
		_t = 0.0
		_lines.pop_front()
		_lines.append(_hash())
		queue_redraw()

func _draw() -> void:
	draw_rect(Rect2(Vector2.ZERO, size), Color(0.02, 0.05, 0.04))
	var d: Dictionary = Game.item(item.get("k", ""))
	var g := Color(0.35, 1.0, 0.55)
	draw_string(_font, Vector2(10, 22), d.get("name", "MINER").to_upper(), HORIZONTAL_ALIGNMENT_LEFT, -1, 18, g)
	draw_string(_font, Vector2(150, 22), "%.1f TH/s" % (float(d.get("hash", 1.0)) * 104.0), HORIZONTAL_ALIGNMENT_LEFT, -1, 16, g.darkened(0.2))
	for i in _lines.size():
		var c := g.darkened(0.55 - i * 0.06)
		draw_string(_font, Vector2(10, 46 + i * 15), "> " + _lines[i], HORIZONTAL_ALIGNMENT_LEFT, -1, 14, c)
	draw_rect(Rect2(0, 132, size.x, 28), Color(0.05, 0.12, 0.08))
	draw_string(_font, Vector2(10, 152), "%.5f BTC" % float(item.get("btc", 0.0)), HORIZONTAL_ALIGNMENT_LEFT, -1, 18, Color(1, 0.85, 0.35))
	draw_string(_font, Vector2(150, 152), "$%d" % Game.btc, HORIZONTAL_ALIGNMENT_LEFT, -1, 16, g)
