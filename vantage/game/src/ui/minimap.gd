class_name Minimap
extends Control
## Minimapa (vista de cima do mapa real, desenhada a partir das caixas) que roda com o jogador.
## Mostra o próprio jogador, os colegas e a spike; os inimigos nunca aparecem (sem informação grátis).

var view: MatchView
var tex: ImageTexture
var scale_px := 3.0        # pixels por metro na textura
const ZOOM := 1.6          # pixels por metro no ecrã (vezes o zoom das definições)
var _origin := Vector2.ZERO

func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	clip_contents = true
	_bake()

func _bake() -> void:
	var b: Array = Data.map.meta.bounds
	_origin = Vector2(b[0], b[1])
	var w := int((b[2] - b[0]) * scale_px)
	var h := int((b[3] - b[1]) * scale_px)
	var img := Image.create(w, h, false, Image.FORMAT_RGBA8)
	img.fill(Color(0, 0, 0, 0))
	var floors := []
	var objs := []
	# só nos mapas com água (LOTA, ADEGA) é que o que fica abaixo de -0,5 m está debaixo de água; na SALINA o fundo da
	# cratera (-2,8 m) é chão e desenha-se mais escuro (chão baixo)
	var wet: bool = Data.map.meta.has("sea")
	for bx in Data.map.boxes:
		var m := int(bx[6])
		if float(bx[1]) > 2.0: continue     # suspensas (telhado da Lota, lança do guindaste): passa-se por baixo
		if m == 1 or (wet and float(bx[4]) < -0.5): continue   # paredes e alicerces debaixo de água (LOTA) não são chão
		# chão: lajes ao nível 0 e também chãos elevados (cais do KILN: laje de material de chão a 1,2 m)
		if float(bx[4]) <= 0.01 or (m in Level.FLOORS and float(bx[1]) <= -0.99): floors.append(bx)
		elif m != 1: objs.append(bx)
	for bx in floors:
		var c := Color(0.36, 0.38, 0.42, 0.92)
		if int(bx[6]) in [5, 6, 14]: c = Color(0.48, 0.44, 0.36, 0.92)   # chão dos sites (14: site C)
		if float(bx[4]) < -1.0: c = c.darkened(0.3)   # chão baixo (fundo da cratera da SALINA)
		img.fill_rect(_r(bx), c)
	for bx in objs:
		img.fill_rect(_r(bx), Color(0.58, 0.6, 0.64, 0.95))
	tex = ImageTexture.create_from_image(img)

func _r(bx: Array) -> Rect2i:
	var x0 := int((float(bx[0]) - _origin.x) * scale_px)
	var z0 := int((float(bx[2]) - _origin.y) * scale_px)
	var x1 := int((float(bx[3]) - _origin.x) * scale_px)
	var z1 := int((float(bx[5]) - _origin.y) * scale_px)
	return Rect2i(x0, z0, maxi(1, x1 - x0), maxi(1, z1 - z0))

func _process(_d: float) -> void:
	queue_redraw()

## Desenho em 5 draw calls por frame (fundo, mapa, aro, nomes dos sítios, marcas); antes eram ~16 a 20 (cada círculo,
## polígono e o aro com antialiasing — 3 — eram draw calls à parte). Mesma geometria, mesma ordem.
const Tris := preload("res://src/ui/tris.gd")
var _bg := Tris.new()
var _ring := Tris.new()
var _marks := Tris.new()
var _ring_key := Vector2(-1, -1)
var _fixed := Tris.new()       # campo de visão e seta (fixos no centro)

func _draw() -> void:
	if view == null: return
	var c := size / 2.0
	var me := view.cam.global_position if view.cam else Vector3.ZERO
	var look := view.yaw if view.alive else view.cam.rotation.y
	# Rotate (como no Valorant, por omissão): o mapa roda e a frente fica para cima; Fixed: o mapa fica e roda a seta
	var rot: bool = Settings.get_v("mm_rotate")
	var yaw := look if rot else 0.0
	var zoom := ZOOM * clampf(float(Settings.get_v("mm_zoom")), 0.4, 2.5)
	# redondo (como nos táticos em telemóvel): fundo escuro num círculo e o mapa recortado no mesmo círculo,
	# a rodar para a frente do jogador ficar para cima
	var k := zoom / scale_px
	var rad := minf(size.x, size.y) / 2.0 - 2.0
	var pts := PackedVector2Array(); var uvs := PackedVector2Array(); var cols := PackedColorArray()
	var tsz := Vector2(tex.get_width(), tex.get_height())
	for i in 48:
		var a := TAU * i / 48.0
		var sp := c + Vector2(cos(a), sin(a)) * rad
		pts.append(sp)
		# do ecrã para a textura: desfazer a rotação e a escala à volta do centro (o jogador)
		var tp := ((sp - c).rotated(-yaw) / k) + (Vector2(me.x, me.z) - _origin) * scale_px
		uvs.append(tp / tsz)
		cols.append(Color.WHITE)
	var cone: bool = Settings.get_v("mm_cone")
	var key := Vector2(rad + (0.0 if cone else 10000.0), c.x + c.y * 4096.0)
	if _ring_key != key:
		_ring_key = key
		_bg.clear(); _bg.poly(pts, Color(0.03, 0.04, 0.06, 0.62))
		_ring.clear(); _ring.arc(c, rad, 0.0, TAU, 64, Color(1, 1, 1, 0.22), 1.5, true)
		_fixed.clear()
		_arrow(_fixed, c, 0.0, cone)
	_bg.flush(self, true)
	draw_polygon(pts, cols, uvs, tex)
	_ring.flush(self, true)
	draw_set_transform(c, yaw, Vector2(k, k))
	# sites
	var f := UI.font("display")
	for s in Data.map.meta.sites:
		var r: Array = Data.map.meta.sites[s]
		var p := (Vector2((r[0] + r[2]) / 2.0, (r[1] + r[3]) / 2.0) - Vector2(me.x, me.z)) * scale_px
		if (p.rotated(yaw) * k).length() > rad - 10.0: continue     # fora do círculo
		draw_set_transform(c + p.rotated(yaw) * k, 0.0, Vector2.ONE)
		draw_string(f, Vector2(-10, 10), s, HORIZONTAL_ALIGNMENT_CENTER, 20, 22, Color(1, 1, 1, 0.55))
	draw_set_transform(Vector2.ZERO, 0.0, Vector2.ONE)
	var t := _marks
	t.clear()
	# colegas (círculos pequenos: 16 lados chegam, a diferença para os 64 do motor é < 0,1 px)
	for pid in view.remotes:
		var rp: RemotePlayer = view.remotes[pid]
		if not rp.mate or not rp.alive: continue
		var p := (Vector2(rp.position.x, rp.position.z) - Vector2(me.x, me.z)).rotated(yaw) * zoom + c
		if p.distance_to(c) <= rad - 3.0:
			t.circle(p, 5.0, Color(0, 0, 0, 0.6), false, 16)
			t.circle(p, 4.0, UI.ALLY, false, 16)
	# colegas mortos nesta ronda: ícone de colega caído (retrato do agente na moldura vermelha, Hud.DeathMarks.draw_mark)
	# onde caíram; se ficam fora do círculo, o ícone encosta ao rebordo para se ver a direção
	var fallen := []
	for dm in view.death_marks:
		var dp := (Vector2(dm.pos.x, dm.pos.z) - Vector2(me.x, me.z)).rotated(yaw) * zoom + c
		var lim := rad - 11.0
		if dp.distance_to(c) > lim: dp = c + (dp - c).normalized() * lim
		fallen.append([dp, str(view.roster.get(int(dm.pid), {}).get("agent", "")), float(dm.t)])
	# spike
	var s := view.spike
	if s.state == 1 or s.state == 2:
		var p := (Vector2(s.pos.x, s.pos.z) - Vector2(me.x, me.z)).rotated(yaw) * zoom + c
		t.circle(p, 6.0, Color(0, 0, 0, 0.6), false, 16)
		t.circle(p, 4.5, UI.ENEMY if s.state == 2 else UI.GOLD, false, 16)
	# marcações da equipa
	if view.hud and view.hud.pings:
		for e in view.hud.pings.list:
			var col: Color = Pings.KINDS[e.kind].col
			var pp := (Vector2(e.pos.x, e.pos.z) - Vector2(me.x, me.z)).rotated(yaw) * zoom + c
			if pp.distance_to(c) > rad - 8.0: pp = c + (pp - c).normalized() * (rad - 8.0)   # no rebordo do círculo
			var r := 7.0 + 2.0 * absf(sin(e.t * 6.0))
			t.poly(PackedVector2Array([pp + Vector2(0, -r), pp + Vector2(r, 0), pp + Vector2(0, r), pp + Vector2(-r, 0)]), Color(0, 0, 0, 0.6))
			t.poly(PackedVector2Array([pp + Vector2(0, -r + 2), pp + Vector2(r - 2, 0), pp + Vector2(0, r - 2), pp + Vector2(-r + 2, 0)]), col)
	# eu: seta com o campo de visão (no Fixed roda com o olhar: para cima é -yaw)
	if rot: t.append(_fixed)
	else: _arrow(t, c, -look, cone)
	t.flush(self)
	for fm in fallen:
		var ft: float = fm[2]
		var pulse := 0.96 + 0.04 * sin(ft * 3.2)
		Hud.DeathMarks.draw_mark(self, fm[0], 24.0 * pulse * clampf(ft / 0.2, 0.3, 1.0), fm[1], 0.95)

func _arrow(t, c: Vector2, ang: float, cone: bool) -> void:
	var R := func(v: Vector2) -> Vector2: return c + v.rotated(ang)
	if cone: t.poly(PackedVector2Array([c, R.call(Vector2(-38, -60)), R.call(Vector2(38, -60))]), Color(1, 1, 1, 0.07))
	t.poly(PackedVector2Array([R.call(Vector2(0, -8)), R.call(Vector2(6, 6)), R.call(Vector2(0, 3)), R.call(Vector2(-6, 6))]), UI.GOLD)
