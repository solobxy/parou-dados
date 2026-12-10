class_name SprayWheel
extends Control
## Roda dos sprays (como no Valorant): segurar SPRAY abre a roda com os 4 sprays equipados (cima, direita, baixo,
## esquerda); arrastar o dedo para um e largar usa-o; largar no centro cancela. Um toque rápido usa o primeiro.
## O servidor valida (vivo, 1 por ronda, parede a menos de 5 m) e responde só se falhar.

const R := 112.0              # distância do centro a cada lugar
const CELL := 46.0            # meio lado do quadrado de cada spray

var view                      # MatchView
var on := false
var c := Vector2.ZERO
var sel := -1
var t := 0.0                  # tempo desde que abriu (entrada suave)
var _last := -10.0

func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE

## lugar de cada um dos 4 sprays: cima, direita, baixo, esquerda
static func dir(i: int) -> Vector2:
	return [Vector2(0, -1), Vector2(1, 0), Vector2(0, 1), Vector2(-1, 0)][i]

func open(at: Vector2) -> void:
	var s := get_viewport_rect().size
	c = Vector2(clampf(at.x, R + CELL + 20, s.x - R - CELL - 20), clampf(at.y, R + CELL + 20, s.y - R - CELL - 60))
	on = true; sel = -1; t = 0.0
	Sfx.play("open", -14.0)
	queue_redraw()

func drag(p: Vector2) -> void:
	var v := p - c
	var s := -1
	if v.length() > 40.0:
		var a := fposmod(atan2(v.x, -v.y) + PI / 4.0, TAU)
		s = int(a / (TAU / 4.0)) % 4
		if Cosmetics.wheel()[s] == "": s = -1
	if s != sel:
		sel = s
		if s >= 0: Sfx.play("hover", -14.0)
	queue_redraw()

func close() -> void:
	if on and sel >= 0: send(sel)
	on = false
	queue_redraw()

## toque rápido: o primeiro spray da roda
func quick() -> void:
	var w := Cosmetics.wheel()
	if OS.get_cmdline_user_args().has("--spraylog"): print("SPRAY QUICK wheel=", w, " used=", view.sprays.used if view and view.sprays else -1)
	for i in w.size():
		if str(w[i]) != "":
			send(i)
			return
	if view and view.hud: view.hud.toast("No sprays equipped · Collection › Sprays")

func send(i: int) -> void:
	var now := Time.get_ticks_msec() / 1000.0
	if now - _last < 0.4: return
	_last = now
	if view and view.sprays and view.sprays.used >= int(Cosmetics.rules().get("perRound", 1)):
		view.hud.toast("No sprays left this life" if view.tdm() else "No sprays left this round")
		Sfx.play("deny", -8.0)
		return
	# vai a mira deste momento (o servidor aceita-a se estiver perto da que tem de mim)
	if OS.get_cmdline_user_args().has("--spraylog"): print("SPRAY SEND ", i)
	Net.send_json({"t": "spray", "i": i, "yaw": view.yaw if view else 0.0, "pitch": view.pitch if view else 0.0})

func _process(d: float) -> void:
	if on:
		t += d
		queue_redraw()

func _draw() -> void:
	if not on: return
	var f := UI.font("cond")
	var k := clampf(t / 0.12, 0.0, 1.0)
	var e := 1.0 - pow(1.0 - k, 3.0)
	var rr := R * (0.82 + 0.18 * e)
	draw_circle(c, rr + CELL + 26.0, Color(0.03, 0.04, 0.06, 0.62 * e))
	draw_arc(c, rr + CELL + 26.0, 0, TAU, 72, Color(1, 1, 1, 0.14 * e), 2.0, true)
	var w := Cosmetics.wheel()
	for i in 4:
		var p := c + dir(i) * rr
		var id := str(w[i])
		var hot := i == sel
		var h := CELL * (1.12 if hot else 1.0)
		var rect := Rect2(p - Vector2(h, h), Vector2(h, h) * 2.0)
		var pts := UI.chamfer_points(rect, 10.0)
		draw_colored_polygon(pts, Color(UI.ALLY, 0.22 * e) if hot else Color(0.06, 0.07, 0.09, 0.85 * e))
		var line := pts.duplicate(); line.append(pts[0])
		draw_polyline(line, Color(UI.ALLY, 0.95 * e) if hot else Color(1, 1, 1, 0.22 * e), 3.0 if hot else 1.5, true)
		if id == "":
			draw_string(f, p + Vector2(-40, 5), "EMPTY", HORIZONTAL_ALIGNMENT_CENTER, 80, 13, Color(1, 1, 1, 0.35 * e))
			continue
		var tex := Cosmetics.spray_tex(id)
		if tex: draw_texture_rect(tex, rect.grow(-6.0), false, Color(1, 1, 1, e))
	# centro: cancelar / nome do escolhido; por baixo, quantos ainda há nesta ronda
	draw_circle(c, 32.0, Color(0.03, 0.04, 0.06, 0.85 * e))
	draw_string(f, c + Vector2(-34, 5), "CANCEL" if sel < 0 else "", HORIZONTAL_ALIGNMENT_CENTER, 68, 12, Color(1, 1, 1, 0.55 * e))
	if sel >= 0:
		var nm := str(Cosmetics.spray(str(w[sel])).get("name", "")).to_upper()
		draw_string_outline(f, c + Vector2(-150, R + CELL + 58), nm, HORIZONTAL_ALIGNMENT_CENTER, 300, 20, 4, Color(0, 0, 0, 0.7 * e))
		draw_string(f, c + Vector2(-150, R + CELL + 58), nm, HORIZONTAL_ALIGNMENT_CENTER, 300, 20, Color(UI.ALLY, e))
	var left := maxi(0, int(Cosmetics.rules().get("perRound", 1)) - (view.sprays.used if view and view.sprays else 0))
	var note := ("%d SPRAY LEFT" % left if left == 1 else "%d SPRAYS LEFT" % left) if left > 0 else "NO SPRAYS LEFT"
	draw_string(f, c + Vector2(-150, -R - CELL - 34), note, HORIZONTAL_ALIGNMENT_CENTER, 300, 13, Color(1, 1, 1, 0.6 * e))
