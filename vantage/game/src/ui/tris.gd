extends RefCounted
## Formas de cor lisa (círculos, arcos, linhas grossas, polígonos, retângulos) juntas num só array de triângulos,
## desenhado com UMA draw call (flush). No Godot cada draw_circle/draw_colored_polygon é uma draw call e cada draw_arc
## ou draw_polyline com antialiasing são TRÊS (o traço e as duas franjas); polígonos nunca se juntam no mesmo lote.
## A geometria é a mesma do motor 4.7 (círculo de 64 lados, franja de 1,25 px a desvanecer, esquinas em meia-esquadria,
## traço com antialiasing mais fino para compensar a franja — canvas_item_get_compensated_antialiasing_width),
## por isso o desenho fica igual. Uso: `const Tris := preload("res://src/ui/tris.gd")`, `var t := Tris.new()`,
## t.circle(...), t.arc(...), ..., `t.flush(self)` dentro do _draw (a ordem das formas dentro do lote mantém-se).

const FEATHER := 1.25           # o mesmo FEATHER_SIZE do motor (renderer_canvas_cull.cpp)
const CIRCLE_SEGS := 64         # draw_circle do motor

var pts := PackedVector2Array()
var cols := PackedColorArray()

static var _unit := {}          # n -> PackedVector2Array com n+1 pontos do círculo unitário

static func _ring_pts(n: int) -> PackedVector2Array:
	if not _unit.has(n):
		var u := PackedVector2Array()
		u.resize(n + 1)
		for i in n + 1:
			var a := TAU * i / n
			u[i] = Vector2(cos(a), sin(a))
		_unit[n] = u
	return _unit[n]

## largura do traço com antialiasing como o motor a usa (a franja de fora conta para a largura que se vê)
static func aa_width(w: float) -> float:
	if w <= 0.0: return w
	if w <= FEATHER * 2.0 + 1e-5: return w * 0.5
	if w <= FEATHER * 4.0 + 1e-5: return remap(w, FEATHER * 2.0, FEATHER * 4.0, w * 0.5, w - FEATHER * 0.5)
	return w - FEATHER * 0.5

func clear() -> void:
	pts.clear(); cols.clear()

func is_empty() -> bool:
	return pts.is_empty()

## junta outro lote já feito (partes que não mudam: só cópia nativa)
func append(o) -> void:
	pts.append_array(o.pts); cols.append_array(o.cols)

func _tri(a: Vector2, b: Vector2, c: Vector2, ca: Color, cb: Color, cc: Color) -> void:
	pts.append(a); pts.append(b); pts.append(c)
	cols.append(ca); cols.append(cb); cols.append(cc)

## quadrilátero a-b-c-d (cores por vértice)
func _quad(a: Vector2, b: Vector2, c: Vector2, d: Vector2, ca: Color, cb: Color, cc: Color, cd: Color) -> void:
	_tri(a, b, c, ca, cb, cc)
	_tri(a, c, d, ca, cc, cd)

func rect(r: Rect2, col: Color) -> void:
	var a := r.position; var b := r.end
	_quad(a, Vector2(b.x, a.y), b, Vector2(a.x, b.y), col, col, col, col)

## polígono simples (côncavo ou convexo), como draw_colored_polygon
func poly(p: PackedVector2Array, col: Color) -> void:
	if p.size() < 3: return
	for v in p:
		if not v.is_finite(): return
	var idx := Geometry2D.triangulate_polygon(p)
	for i in idx:
		pts.append(p[i]); cols.append(col)

## quadrilátero com uma cor por canto (gradientes, como draw_polygon com cores)
func quad(a: Vector2, b: Vector2, c: Vector2, d: Vector2, ca: Color, cb: Color, cc: Color, cd: Color) -> void:
	_quad(a, b, c, d, ca, cb, cc, cd)

func tri(a: Vector2, b: Vector2, c: Vector2, col: Color) -> void:
	_tri(a, b, c, col, col, col)

## como draw_circle (64 lados; aa = franja de 1,25 px)
func circle(c: Vector2, r: float, col: Color, aa := false, segs := CIRCLE_SEGS) -> void:
	var u := _ring_pts(segs)
	if aa: r = maxf(0.0, r - FEATHER * 0.25)   # o motor encolhe o disco e acrescenta a franja
	var prev := c + u[0] * r
	for i in segs:
		var nx := c + u[i + 1] * r
		_tri(c, prev, nx, col, col, col)
		prev = nx
	if aa:
		var b := FEATHER * (r if r * 2.0 < 1.0 else 1.0)   # (max_axis*0.5 = r)
		var t := Color(col, 0.0)
		for i in segs:
			var p0 := c + u[i] * r; var p1 := c + u[i + 1] * r
			_quad(p0, c + u[i] * (r + b), c + u[i + 1] * (r + b), p1, col, t, t, col)

## como draw_arc (point_count pontos de a0 a a1, traço de largura w; aa = franjas dos dois lados e nas pontas)
func arc(c: Vector2, r: float, a0: float, a1: float, point_count: int, col: Color, w := -1.0, aa := false) -> void:
	if point_count < 2: return
	var p := PackedVector2Array()
	p.resize(point_count)
	var step := (a1 - a0) / (point_count - 1)
	for i in point_count:
		var a := a0 + step * i
		p[i] = c + Vector2(cos(a), sin(a)) * r
	polyline(p, col, w, aa)

## como draw_polyline (esquinas em meia-esquadria; linha fechada quando o 1.º e o último ponto coincidem)
func polyline(p: PackedVector2Array, col: Color, w := -1.0, aa := false) -> void:
	var n := p.size()
	if n < 2: return
	if aa: w = aa_width(w)
	if w < 0.0: w = 1.0   # linhas finas (primitivas de linha no motor): 1 px
	var loop := p[0].is_equal_approx(p[n - 1])
	var hw := w * 0.5
	var b := FEATHER * (w if w < 1.0 else 1.0)
	var t := Color(col, 0.0)
	var offs := PackedVector2Array()   # deslocamento para o lado "esquerdo" de cada ponto
	offs.resize(n)
	for i in n:
		var dprev := Vector2.ZERO
		var dnext := Vector2.ZERO
		if i > 0: dprev = (p[i] - p[i - 1]).normalized()
		elif loop: dprev = (p[n - 1] - p[n - 2]).normalized()
		if i < n - 1: dnext = (p[i + 1] - p[i]).normalized()
		elif loop: dnext = (p[1] - p[0]).normalized()
		if dprev == Vector2.ZERO: dprev = dnext
		if dnext == Vector2.ZERO: dnext = dprev
		var nrm := (dprev + dnext)
		if nrm.length_squared() < 1e-8: nrm = dprev
		nrm = nrm.normalized().orthogonal()
		var k := nrm.dot(dprev.orthogonal())
		offs[i] = nrm / maxf(k, 0.25)   # meia-esquadria limitada (como o motor)
	for i in n - 1:
		var l0 := p[i] + offs[i] * hw; var r0 := p[i] - offs[i] * hw
		var l1 := p[i + 1] + offs[i + 1] * hw; var r1 := p[i + 1] - offs[i + 1] * hw
		_quad(l0, l1, r1, r0, col, col, col, col)
		if aa:
			_quad(l0, l0 + offs[i] * b, l1 + offs[i + 1] * b, l1, col, t, t, col)
			_quad(r0, r0 - offs[i] * b, r1 - offs[i + 1] * b, r1, col, t, t, col)
	if aa and not loop:
		# pontas: franja para fora ao longo da linha
		for e in [[0, 1], [n - 1, n - 2]]:
			var i: int = e[0]
			var d := (p[i] - p[e[1]]).normalized() * b
			var l := p[i] + offs[i] * hw; var r := p[i] - offs[i] * hw
			_quad(l, l + d, r + d, r, col, t, t, col)
			_quad(l, l + offs[i] * b, l + offs[i] * b + d, l + d, col, t, t, t)
			_quad(r, r - offs[i] * b, r - offs[i] * b + d, r + d, col, t, t, t)

## como draw_line com largura (aa = franjas)
func line(a: Vector2, b: Vector2, col: Color, w := 1.0, aa := false) -> void:
	polyline(PackedVector2Array([a, b]), col, w, aa)

## desenha tudo numa draw call no CanvasItem (chamar dentro do _draw dele) e esvazia o lote
func flush(ci: CanvasItem, keep := false) -> void:
	if not pts.is_empty():
		RenderingServer.canvas_item_add_triangle_array(ci.get_canvas_item(), PackedInt32Array(), pts, cols)
	if not keep: clear()
