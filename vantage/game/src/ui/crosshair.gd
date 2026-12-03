class_name Crosshair
extends Control
## Mira personalizável (cor, contorno, ponto, comprimento, espessura, intervalo) com erro de movimento/disparo
## opcional, calculado com a mesma dispersão da simulação (o que se vê é a dispersão real).

var view: MatchView
var _kick := 0.0

func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE

func kick() -> void:
	_kick = 1.0

func _process(d: float) -> void:
	_kick = move_toward(_kick, 0.0, d * 7.0)

func _draw() -> void:
	if view == null or not view.alive or not view.started: return
	var st := view.st
	var w := Data.weapon(st.inv[st.slot])
	var scoped: bool = st.zoom > 0 and w.has("ads") and w.ads.get("scope", false)
	if scoped:
		_draw_scope()
		return
	var col := Color(str(Settings.get_v("xh_color", "#7cffd8")))
	var L := float(Settings.get_v("xh_len", 6.0))
	var th := float(Settings.get_v("xh_thick", 2.0))
	var gap := float(Settings.get_v("xh_gap", 3.0))
	if bool(Settings.get_v("xh_dynamic", true)) and w.cls != "melee":
		var sp := Sim.spread_deg(st, w, Data.cfg.move)
		var px := tan(deg_to_rad(sp)) / tan(deg_to_rad(view.cam.fov / 2.0)) * (get_viewport_rect().size.x / 2.0) * 0.5
		gap += clampf(px, 0.0, 60.0) + _kick * 2.0
	var outline := bool(Settings.get_v("xh_outline", true))
	var arms := [Vector2(1, 0), Vector2(-1, 0), Vector2(0, 1), Vector2(0, -1)]
	for a in arms:
		var p0: Vector2 = a * gap
		var p1: Vector2 = a * (gap + L)
		if outline: draw_line(p0 - a, p1 + a, Color(0, 0, 0, 0.75), th + 2.0)
		draw_line(p0, p1, col, th)
	if bool(Settings.get_v("xh_dot", false)):
		if outline: draw_rect(Rect2(Vector2(-th / 2.0 - 1, -th / 2.0 - 1), Vector2(th + 2, th + 2)), Color(0, 0, 0, 0.75))
		draw_rect(Rect2(Vector2(-th / 2.0, -th / 2.0), Vector2(th, th)), col)

func _draw_scope() -> void:
	var vs := get_viewport_rect().size
	var r := vs.y * 0.47
	var dark := Color(0, 0, 0, 0.94)
	# máscara à volta da lente
	draw_rect(Rect2(Vector2(-vs.x / 2.0, -vs.y / 2.0), Vector2(vs.x / 2.0 - r, vs.y)), dark)
	draw_rect(Rect2(Vector2(r, -vs.y / 2.0), Vector2(vs.x / 2.0 - r, vs.y)), dark)
	var pts := PackedVector2Array()
	for i in 49: pts.append(Vector2(cos(i / 48.0 * TAU), sin(i / 48.0 * TAU)) * r)
	for q in 4:
		var poly := PackedVector2Array()
		var a0 := q * PI / 2.0
		var corner := Vector2(cos(a0 + PI / 4.0), sin(a0 + PI / 4.0)) * r * 1.5
		poly.append(corner)
		for i in 13: poly.append(Vector2(cos(a0 + i / 12.0 * PI / 2.0), sin(a0 + i / 12.0 * PI / 2.0)) * r)
		draw_colored_polygon(poly, dark)
	draw_polyline(pts, Color(0, 0, 0, 1), 3.0, true)
	var c := Color(0, 0, 0, 0.9)
	draw_line(Vector2(-r, 0), Vector2(-6, 0), c, 1.5); draw_line(Vector2(6, 0), Vector2(r, 0), c, 1.5)
	draw_line(Vector2(0, -r), Vector2(0, -6), c, 1.5); draw_line(Vector2(0, 6), Vector2(0, r), c, 1.5)
	draw_circle(Vector2.ZERO, 1.6, Color("ff4a4a"))
