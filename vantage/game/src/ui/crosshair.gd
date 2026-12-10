class_name Crosshair
extends Control
## Mira personalizável (cor, contorno, ponto, comprimento, espessura, intervalo) com erro de movimento/disparo
## opcional, calculado com a mesma dispersão da simulação (o que se vê é a dispersão real).

var view: MatchView
var _kick := 0.0
var _frame_a := 0.0          # 0..1 opacidade da moldura ao apontar
const FRAME_FADE := 0.1      # segundos a entrar / sair
static var FRAME_COL := ""   # dev: força a coleção da moldura (midas, synth, …)

func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE

func kick() -> void:
	_kick = 1.0

func _process(d: float) -> void:
	_kick = move_toward(_kick, 0.0, d * 7.0)
	var want := 1.0 if _wants_frame() else 0.0
	var prev := _frame_a
	_frame_a = move_toward(_frame_a, want, d / FRAME_FADE)
	if not is_equal_approx(_frame_a, prev): queue_redraw()

func _draw() -> void:
	if view == null or not view.alive or not view.started: return
	var st := view.st
	var w := Data.weapon(st.inv[st.slot])
	var scoped: bool = st.zoom > 0 and w.has("ads") and w.ads.get("scope", false) and view.scope_view()
	if scoped:
		_draw_scope()
		return
	if _frame_a > 0.0:
		_draw_ads_frame()
	var err := 0.0
	if bool(Settings.get_v("xh_dynamic", true)) and w.cls != "melee":
		var sp := Sim.spread_deg(st, w, Data.cfg.move)
		var px := tan(deg_to_rad(sp)) / tan(deg_to_rad(view.cam.fov / 2.0)) * (get_viewport_rect().size.x / 2.0) * 0.5
		err = clampf(px, 0.0, 60.0) + _kick * 2.0
	draw_lines(self, Vector2.ZERO, 1.0, err)

## Desenha a mira com as definições (jogo e pré-visualização): linhas de dentro, de fora, ponto e contorno.
## err = píxeis de erro de movimento/disparo (abre as linhas; com xh_fade também as desvanece).
static func draw_lines(ci: CanvasItem, c: Vector2, k: float, err: float) -> void:
	var col := Color(str(Settings.get_v("xh_color", "#7cffd8")))
	var ol := bool(Settings.get_v("xh_outline", true))
	var oc := Color(0, 0, 0, float(Settings.get_v("xh_outline_alpha", 0.75)))
	var fade := 1.0 - (clampf(err / 30.0, 0.0, 1.0) * 0.7 if bool(Settings.get_v("xh_fade", false)) else 0.0)
	var rects := []   # [Rect2, alpha]
	var L := float(Settings.get_v("xh_len", 6.0)) * k
	var VL := float(Settings.get_v("xh_vlen", -1.0))
	VL = L if VL < 0.0 else VL * k
	var th := float(Settings.get_v("xh_thick", 2.0)) * k
	var gap := float(Settings.get_v("xh_gap", 3.0)) * k + err * k
	var ia := float(Settings.get_v("xh_alpha", 1.0)) * fade
	_cross(rects, c, L, VL, th, gap, ia)
	if bool(Settings.get_v("xh_outer", false)):
		var OL := float(Settings.get_v("xh_olen", 2.0)) * k
		_cross(rects, c, OL, OL, float(Settings.get_v("xh_othick", 2.0)) * k, float(Settings.get_v("xh_ogap", 10.0)) * k + err * k * 1.4, float(Settings.get_v("xh_oalpha", 0.35)) * fade)
	if bool(Settings.get_v("xh_dot", false)):
		var dt := float(Settings.get_v("xh_dot_thick", 2.0)) * k
		rects.append([Rect2(c - Vector2(dt, dt) / 2.0, Vector2(dt, dt)), float(Settings.get_v("xh_dot_alpha", 1.0))])
	if ol:
		for r in rects:
			if float(r[1]) > 0.01: ci.draw_rect((r[0] as Rect2).grow(maxf(1.0, k)), Color(oc, oc.a * float(r[1])))
	for r in rects:
		if float(r[1]) > 0.01: ci.draw_rect(r[0], Color(col, float(r[1])))

static func _cross(out: Array, c: Vector2, L: float, VL: float, th: float, gap: float, a: float) -> void:
	if L > 0.0:
		out.append([Rect2(c.x - gap - L, c.y - th / 2.0, L, th), a])
		out.append([Rect2(c.x + gap, c.y - th / 2.0, L, th), a])
	if VL > 0.0:
		out.append([Rect2(c.x - th / 2.0, c.y - gap - VL, th, VL), a])
		out.append([Rect2(c.x - th / 2.0, c.y + gap, th, VL), a])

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

## Moldura só nas armas com mira de ferro (ads.sight). Lunetas e o modo alternativo (Classic, Bucky, faca) ficam de fora.
func _wants_frame() -> bool:
	if view == null or not view.alive or not view.started: return false
	var st := view.st
	if st.zoom <= 0: return false
	var w := Data.weapon(st.inv[st.slot])
	return w.has("ads") and w.ads.has("sight") and not w.ads.get("scope", false)

func _draw_ads_frame() -> void:
	var skin := FRAME_COL
	if skin == "" and view != null and view.arms != null:
		var w := Data.weapon(view.st.inv[view.st.slot])
		skin = str(view.arms.skins.get(w.key, ""))
	var pal: Array = Data.ads_frame_colors(skin)
	draw_ads_frame(self, pal[0], pal[1], _frame_a, get_viewport_rect().size)

## Hexágono deitado (topo e base planos, pontas à esquerda e à direita), linha contínua com um vão no topo. Altura = 20 % do ecrã.
## Gradiente de `ca` (topo) para `cb` (baixo). Desenho 2D da interface, não um efeito gerado.
static func draw_ads_frame(ci: CanvasItem, ca: Color, cb: Color, alpha: float, screen: Vector2) -> void:
	var hh := screen.y * 0.20 * 0.5
	var hw := hh * 1.38
	var pts := PackedVector2Array([
		Vector2(-hw * 0.62, -hh), Vector2(hw * 0.62, -hh), Vector2(hw, 0.0),
		Vector2(hw * 0.62, hh), Vector2(-hw * 0.62, hh), Vector2(-hw, 0.0),
	])
	var th := maxf(2.0, 2.6 * screen.y / 1080.0)
	# linha contínua; só o topo tem um vão ao centro
	_frame_seg(ci, pts[0], pts[1], 0.0, 0.34, ca, cb, alpha, th, hw, hh)
	_frame_seg(ci, pts[0], pts[1], 0.66, 1.0, ca, cb, alpha, th, hw, hh)
	for i in range(1, 6):
		var a: Vector2 = pts[i]
		var b: Vector2 = pts[(i + 1) % 6]
		var n := 6
		for k in n:
			_frame_seg(ci, a, b, float(k) / n, float(k + 1) / n, ca, cb, alpha, th, hw, hh)

## Gradiente na diagonal: canto superior esquerdo `ca` -> canto inferior direito `cb`.
static func _frame_seg(ci: CanvasItem, a: Vector2, b: Vector2, t0: float, t1: float, ca: Color, cb: Color, alpha: float, th: float, hw: float, hh: float) -> void:
	var p0 := a.lerp(b, t0)
	var p1 := a.lerp(b, t1)
	var m := (p0 + p1) * 0.5
	var u := clampf(((m.x / hw) + (m.y / hh)) * 0.25 + 0.5, 0.0, 1.0)
	var col: Color = ca.lerp(cb, u)
	col.a = 0.9 * alpha
	ci.draw_line(p0, p1, col, th, true)

