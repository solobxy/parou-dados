extends Control
## Teste: as formas desenhadas em lote (src/ui/tris.gd, uma draw call) ficam iguais às do motor (draw_circle, draw_arc
## com e sem antialiasing, draw_line, draw_colored_polygon, draw_rect, gradientes). Desenha a mesma cena das duas
## maneiras, compara as capturas píxel a píxel e conta as draw calls 2D de cada uma.
## xvfb-run -a godot --path . --rendering-method mobile --resolution 1280x720 -- --dev=trischeck
const Tris := preload("res://src/ui/tris.gd")
var mode := 0

func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	var bg := ColorRect.new()
	bg.color = Color(0.32, 0.36, 0.4)
	bg.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(bg)
	var c := Control.new()
	c.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	c.draw.connect(func(): _scene(c))
	add_child(c)
	var imgs := []
	var calls := []
	for m in 2:
		mode = m
		c.queue_redraw()
		for _i in 4: await RenderingServer.frame_post_draw
		calls.append(get_viewport().get_render_info(Viewport.RENDER_INFO_TYPE_CANVAS, Viewport.RENDER_INFO_DRAW_CALLS_IN_FRAME))
		imgs.append(get_viewport().get_texture().get_image())
	var a: Image = imgs[0]; var b: Image = imgs[1]
	var n := 0; var big := 0; var sum := 0.0; var mx := 0.0
	for y in a.get_height():
		for x in a.get_width():
			var d := a.get_pixel(x, y) - b.get_pixel(x, y)
			var e := maxf(maxf(absf(d.r), absf(d.g)), absf(d.b)) * 255.0
			sum += e; mx = maxf(mx, e); n += 1
			if e > 24.0: big += 1
	a.save_png("/tmp/trischeck_engine.png"); b.save_png("/tmp/trischeck_tris.png")
	var ok := big == 0 and mx <= 8.0
	print("TRISCHECK draw calls motor=%d lote=%d | diferença média=%.3f máx=%.0f píxeis>24=%d -> %s" % [calls[0], calls[1], sum / n, mx, big, "OK" if ok else "FALHOU"])
	get_tree().quit(0 if ok else 1)

func _scene(ci: Control) -> void:
	var t := Tris.new()
	var E := mode == 0
	var y := 80.0
	for i in 6:
		var c := Vector2(90 + i * 150, y)
		var r := 20.0 + i * 9.0
		var col := Color(0.05, 0.06, 0.08, 0.55 + i * 0.05)
		var ring := Color(1, 1, 1, 0.28 + 0.1 * i)
		if E:
			ci.draw_circle(c, r, col)
			ci.draw_arc(c, r, 0, TAU, 48, ring, 2.0 + (i % 2), true)
			ci.draw_arc(c, r - 9, 0, TAU, 48, Color(0.3, 0.9, 0.8, 0.35), 1.0, true)
		else:
			t.circle(c, r, col)
			t.arc(c, r, 0, TAU, 48, ring, 2.0 + (i % 2), true)
			t.arc(c, r - 9, 0, TAU, 48, Color(0.3, 0.9, 0.8, 0.35), 1.0, true)
	# segmentos da ultimate, arco a encher, pontos
	var cu := Vector2(200, 260)
	for i in 7:
		var a0 := -PI / 2.0 + i * TAU / 7 + 0.06
		var a1 := -PI / 2.0 + (i + 1) * TAU / 7 - 0.06
		if E: ci.draw_arc(cu, 45.0, a0, a1, 8, Color(1, 0.5, 0.2, 0.95) if i < 4 else Color(1, 1, 1, 0.18), 3.0, true)
		else: t.arc(cu, 45.0, a0, a1, 8, Color(1, 0.5, 0.2, 0.95) if i < 4 else Color(1, 1, 1, 0.18), 3.0, true)
	if E: ci.draw_arc(cu, 30.0, -PI / 2.0, 2.0, 40, Color(0.9, 0.8, 0.2, 0.9), 3.0, true)
	else: t.arc(cu, 30.0, -PI / 2.0, 2.0, 40, Color(0.9, 0.8, 0.2, 0.9), 3.0, true)
	for i in 3:
		if E: ci.draw_circle(cu + Vector2((i - 1) * 9.0, 60), 3.0, Color(0.2, 1, 0.8, 0.95))
		else: t.circle(cu + Vector2((i - 1) * 9.0, 60), 3.0, Color(0.2, 1, 0.8, 0.95))
	# retângulos em posições fracionárias (cartões da loja: posições em % do ecrã)
	for i in 8:
		var fr := Rect2(60.0 + i * 37.3 + i * 0.13, 520.0 + i * 0.37, 30.0 + i * 0.29, 40.0 + i * 0.41)
		if E: ci.draw_rect(fr, Color(0.9, 0.85, 0.8, 0.9))
		else: t.rect(fr, Color(0.9, 0.85, 0.8, 0.9))
	# chanfros, retângulos, linhas, gradiente, polilinha grossa, círculo com antialiasing, contorno de retângulo
	var rr := Rect2(400, 220, 190, 62)
	var cp := UI.chamfer_points(rr, 12, [true, false, true, false])
	var q := [Vector2(700, 200), Vector2(1200, 200), Vector2(1100, 300), Vector2(800, 300)]
	var red := Color(0.85, 0.05, 0.08, 0.7); var clear := Color(0.85, 0.05, 0.08, 0.0)
	var pl := PackedVector2Array([Vector2(400, 400), Vector2(470, 360), Vector2(540, 420), Vector2(600, 380)])
	if E:
		ci.draw_colored_polygon(cp, Color(0.04, 0.05, 0.07, 0.62))
		ci.draw_rect(Rect2(400, 290, 190, 3), Color(0.2, 0.9, 0.7))
		ci.draw_line(Vector2(620, 220), Vector2(620, 290), Color(1, 1, 1, 0.3), 1.0)
		ci.draw_line(Vector2(640, 220), Vector2(690, 290), Color(1, 1, 1, 0.8), 2.0)
		ci.draw_line(Vector2(660, 220), Vector2(700, 260), Color(1, 0.3, 0.3, 1), 1.6, true)
		ci.draw_polygon(PackedVector2Array(q), PackedColorArray([red, red, clear, clear]))
		ci.draw_polyline(pl, Color(1, 0.2, 0.2, 0.85), 6.0, true)
		ci.draw_circle(Vector2(700, 420), 5.6, Color(0.95, 0.94, 0.9), true, -1.0, true)
		ci.draw_rect(Rect2(760, 360, 120, 70), Color(0.95, 0.8, 0.3), false, 2.0)
	else:
		t.poly(cp, Color(0.04, 0.05, 0.07, 0.62))
		t.rect(Rect2(400, 290, 190, 3), Color(0.2, 0.9, 0.7))
		t.line(Vector2(620, 220), Vector2(620, 290), Color(1, 1, 1, 0.3), 1.0)
		t.line(Vector2(640, 220), Vector2(690, 290), Color(1, 1, 1, 0.8), 2.0)
		t.line(Vector2(660, 220), Vector2(700, 260), Color(1, 0.3, 0.3, 1), 1.6, true)
		t.quad(q[0], q[1], q[2], q[3], red, red, clear, clear)
		t.polyline(pl, Color(1, 0.2, 0.2, 0.85), 6.0, true)
		t.circle(Vector2(700, 420), 5.6, Color(0.95, 0.94, 0.9), true)
		var L := preload("res://src/ui/layers.gd").new()
		L.rect(Rect2(760, 360, 120, 70), Color(0.95, 0.8, 0.3), false, 2.0)
		t.append(L.solid)
		t.flush(ci)
