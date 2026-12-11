class_name Pings
extends Control
## Marcações da equipa (pings), para combinar sem microfone. Tocar no botão PING marca o que está na mira
## (um inimigo à vista, ou o sítio para onde se olha); segurar abre a roda de mensagens rápidas e arrastar
## escolhe uma (largar no centro cancela). As marcações aparecem no mundo (por cima das paredes, presas à
## borda do ecrã se estiverem fora), no minimapa e numa linha de texto com o nome do sítio.
const Tris := preload("res://src/ui/tris.gd")

const KINDS := {
	"enemy": {"label": "ENEMY", "line": "Enemy spotted", "col": Color("ff4655"), "snd": "ping_enemy", "life": 3.5},
	"look": {"label": "HERE", "line": "Watch here", "col": Color("ffd166"), "snd": "ping_loc", "life": 4.0},
	"goa": {"label": "A", "line": "Going A", "col": Color("7cffd8"), "snd": "ping_loc", "life": 5.0},
	"gob": {"label": "B", "line": "Going B", "col": Color("7cffd8"), "snd": "ping_loc", "life": 5.0},
	"goc": {"label": "C", "line": "Going C", "col": Color("7cffd8"), "snd": "ping_loc", "life": 5.0},
	"help": {"label": "HELP", "line": "Need help", "col": Color("ff9f43"), "snd": "ping_enemy", "life": 5.0},
	"rotate": {"label": "ROTATE", "line": "Rotate", "col": Color("7cffd8"), "snd": "ping_loc", "life": 4.0},
	"wait": {"label": "WAIT", "line": "Wait for me", "col": Color("ffd166"), "snd": "ping_loc", "life": 4.0},
	"nice": {"label": "NICE", "line": "Nice one!", "col": Color("7cffd8"), "snd": "ping_loc", "life": 2.5},
}
## símbolo de cada marcação (arte gerada, assets/icons/ui/ping_*.png; brancos, levam a cor da marcação)
const ICON := {"enemy": "ping_enemy", "look": "ping_look", "goa": "ping_go", "gob": "ping_go", "goc": "ping_go",
	"help": "ping_help", "rotate": "ping_rotate", "wait": "ping_wait", "nice": "ping_nice"}
## roda: 8 direções a começar em cima, no sentido dos ponteiros
const WHEEL := ["enemy", "goa", "rotate", "nice", "wait", "help", "gob", "look"]
## mapas de três sites: «Going C» em baixo à direita no lugar do NICE (a roda fica com 8 direções)
const WHEEL3 := ["enemy", "goa", "rotate", "goc", "wait", "help", "gob", "look"]
static func wheel() -> Array:
	return WHEEL3 if (Data.map.meta.get("sites", {}) as Dictionary).has("C") else WHEEL
const WHEEL_R := 118.0

var view
var list: Array = []          # {kind, pos, name, t, life, from}
var wheel_on := false
var wheel_c := Vector2.ZERO
var wheel_sel := -1
var _last_send := -10.0

func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE

## mensagem do servidor: marcação de um colega (ou a minha, devolvida)
func add(m: Dictionary) -> void:
	if OS.get_cmdline_user_args().has("--pingtest"): print("PINGRECV ", m)
	var k := str(m.get("kind", "look"))
	if not KINDS.has(k): return
	var pos := Vector3(float(m.get("x", 0)), float(m.get("y", 0)), float(m.get("z", 0)))
	# a mesma pessoa só tem uma marcação de cada vez
	for i in range(list.size() - 1, -1, -1):
		if int(list[i].from) == int(m.get("from", -1)): list.remove_at(i)
	var k2: Dictionary = KINDS[k]
	list.append({"kind": k, "pos": pos, "name": str(m.get("name", "")), "t": 0.0, "life": float(k2.life), "from": int(m.get("from", -1))})
	Sfx.play(str(k2.snd), -6.0 if k == "enemy" else -9.0)
	if view and "voice" in view and view.voice: view.voice.ping(int(m.get("from", -1)), k)
	if view and view.hud:
		var where := callout(pos) if k in ["enemy", "look", "help"] else ""
		view.hud.toast("%s: %s%s" % [str(m.get("name", "")).replace(" (bot)", ""), str(k2.line), (" · " + where) if where != "" else ""])

## nome do sítio mais perto (callouts do mapa). Em cima de uma altura (adro, cais, passadiços) diz o nome dela; os nomes
## das alturas não contam para quem está no chão ao lado ou por baixo.
static func callout(p: Vector3) -> String:
	var skip := {}
	for h in Data.map.meta.get("heights", []):
		var b: Array = h.box
		skip[str(h.id)] = true
		if p.x >= b[0] and p.x <= b[3] and p.z >= b[2] and p.z <= b[5] and p.y >= float(b[4]) - 0.6 and p.y <= float(b[4]) + 2.5:
			return str(h.id)
	var best := ""
	var bd := 1e9
	for c in Data.map.meta.get("callouts", []):
		if skip.has(str(c[0])): continue
		var d := Vector2(float(c[1]) - p.x, float(c[2]) - p.z).length()
		if d < bd: bd = d; best = str(c[0])
	return best

## marcação rápida (toque curto): inimigo perto da mira e à vista, senão o sítio para onde se olha
func quick() -> void:
	var cam: Camera3D = view.cam
	if cam == null: return
	var o := cam.global_position
	var dir := -cam.global_transform.basis.z
	var best = null
	var best_a := deg_to_rad(4.0)
	for pid in view.remotes:
		var rp = view.remotes[pid]
		if rp.mate or not rp.alive or not rp.visible: continue
		var tp: Vector3 = rp.global_position + Vector3(0, 1.2, 0)
		var a := dir.angle_to(tp - o)
		if a < best_a and Data.world.clear(o.x, o.y, o.z, tp.x, tp.y, tp.z):
			best_a = a; best = tp
	if best != null:
		send("enemy", best)
		return
	var d := Data.world.ray(o.x, o.y, o.z, dir.x, dir.y, dir.z, 80.0)
	if d == INF or d > 80.0: d = 25.0
	send("look", o + dir * maxf(0.5, d - 0.15))

func send(kind: String, pos := Vector3.INF) -> void:
	var now := Time.get_ticks_msec() / 1000.0
	if now - _last_send < 0.35: return
	_last_send = now
	if pos == Vector3.INF:
		match kind:
			"goa", "gob", "goc":
				var r: Array = Data.map.meta.sites[{"goa": "A", "gob": "B", "goc": "C"}[kind]]
				pos = Vector3((r[0] + r[2]) / 2.0, 0.6, (r[1] + r[3]) / 2.0)
			_: pos = view.cur_pos + Vector3(0, 1.0, 0) if view.alive else view.cam.global_position
	if OS.get_cmdline_user_args().has("--pingtest"): print("PINGSEND ", kind, " ", pos)
	Net.send_json({"t": "mark", "kind": kind, "x": pos.x, "y": pos.y, "z": pos.z})

# ------------------------------------------------------------------ roda
func open_wheel(c: Vector2) -> void:
	var s := get_viewport_rect().size
	wheel_c = Vector2(clampf(c.x, WHEEL_R + 30, s.x - WHEEL_R - 30), clampf(c.y, WHEEL_R + 30, s.y - WHEEL_R - 30))
	wheel_on = true
	wheel_sel = -1
	Sfx.play("open", -14.0)
	queue_redraw()

func wheel_drag(p: Vector2) -> void:
	var v := p - wheel_c
	var sel := -1
	if v.length() > 34.0:
		var a := fposmod(atan2(v.x, -v.y) + PI / 8.0, TAU)
		sel = int(a / (TAU / 8.0)) % 8
	if sel != wheel_sel:
		wheel_sel = sel
		if sel >= 0: Sfx.play("hover", -14.0)
	queue_redraw()

func close_wheel() -> void:
	if wheel_on and wheel_sel >= 0:
		var k: String = wheel()[wheel_sel]
		if k == "enemy": quick()
		else: send(k)
	wheel_on = false
	queue_redraw()

func _process(d: float) -> void:
	for i in range(list.size() - 1, -1, -1):
		list[i].t += d
		if list[i].t >= list[i].life: list.remove_at(i)
	if not list.is_empty() or wheel_on: queue_redraw()

func _draw() -> void:
	if view == null or view.cam == null: return
	var cam: Camera3D = view.cam
	var s := get_viewport_rect().size
	var f := UI.font("cond")
	# por lotes: as formas de todas as marcas numa draw call e os textos agrupados (contornos, depois letras);
	# antes cada marca eram ~10 draw calls (3 polígonos, o anel com antialiasing = 3, 4 textos a trocar de textura)
	var tb := Tris.new()
	var txt_o := []
	var txt_f := []
	var icons := []     # [ícone, centro, altura, cor]
	var placed := []    # marcas presas à borda já postas: as seguintes afastam-se para os textos não se taparem
	for e in list:
		var k: Dictionary = KINDS[e.kind]
		var col: Color = k.col
		var u: float = e.t / e.life
		var a := clampf((1.0 - u) * 4.0, 0.0, 1.0) * clampf(e.t * 8.0, 0.0, 1.0)
		var wp: Vector3 = e.pos
		var behind := cam.is_position_behind(wp)
		var sp := cam.unproject_position(wp)
		if not sp.is_finite():
			# mesmo no plano da câmara a projeção dá infinito/NaN (e o polígono falhava): a direção pelo espaço da câmara
			var lp := cam.global_transform.affine_inverse() * wp
			sp = s / 2.0 + Vector2(lp.x, -lp.y).normalized() * s.length()
			behind = false
		var margin := 46.0
		var off := behind or sp.x < margin or sp.x > s.x - margin or sp.y < margin or sp.y > s.y - margin
		if behind: sp = s - sp
		if off:
			# preso à borda, com uma seta para o lado certo
			var c := s / 2.0
			var v := sp - c
			if v.length() < 1.0: v = Vector2(0, -1)
			var t := minf((s.x / 2.0 - margin) / maxf(0.001, absf(v.x)), (s.y / 2.0 - margin) / maxf(0.001, absf(v.y)))
			sp = c + v * t
			# duas marcas no mesmo sítio da borda: desliza ao longo da borda até haver espaço
			var side := absf(sp.x - margin) < 1.0 or absf(sp.x - (s.x - margin)) < 1.0
			for _i in 6:
				var hit := false
				for q in placed:
					if absf(q.x - sp.x) < 150.0 and absf(q.y - sp.y) < 52.0: hit = true; break
				if not hit: break
				if side: sp.y = sp.y + 52.0 if sp.y + 52.0 < s.y - margin else sp.y - 52.0 * 2.0
				else: sp.x = sp.x + 150.0 if sp.x + 150.0 < s.x - margin else sp.x - 300.0
			placed.append(sp)
			var dn := v.normalized()
			var tip := sp + dn * 22.0
			tb.poly(PackedVector2Array([tip, sp + dn.rotated(2.5) * 10.0, sp + dn.rotated(-2.5) * 10.0]), Color(col, 0.9 * a))
		# símbolo da marcação na cor dela, a pulsar ao aparecer (desenhado depois das formas)
		var pop := 1.0 + 0.35 * maxf(0.0, 1.0 - e.t * 5.0)
		var r := 11.0 * pop
		icons.append([str(ICON.get(e.kind, "ping_pin")), sp, r * 2.4, Color(col.lerp(Color.WHITE, 0.2), 0.97 * a)])
		if e.kind == "enemy":
			tb.arc(sp, r + 6.0 + 10.0 * fmod(e.t * 1.6, 1.0), 0, TAU, 32, Color(col, 0.6 * a * (1.0 - fmod(e.t * 1.6, 1.0))), 2.0, true)
		var dist: float = view.cur_pos.distance_to(wp) if view.alive else cam.global_position.distance_to(wp)
		var txt := "%s  %dm" % [k.label, int(round(dist))]
		var nm: String = str(e.name).replace(" (bot)", "")
		var tx := clampf(sp.x - 70.0, 4.0, s.x - 144.0)    # o texto nunca sai do ecrã (junto à borda ficava cortado)
		var dx := tx - (sp.x - 70.0)
		sp.x += dx
		txt_o.append([sp + Vector2(-70, -r - 10), txt, 15, 4, Color(0, 0, 0, 0.7 * a)])
		txt_f.append([sp + Vector2(-70, -r - 10), txt, 15, Color(col, a)])
		txt_o.append([sp + Vector2(-70, r + 16), nm, 12, 3, Color(0, 0, 0, 0.6 * a)])
		txt_f.append([sp + Vector2(-70, r + 16), nm, 12, Color(1, 1, 1, 0.8 * a)])
	tb.flush(self)
	for ic in icons: UI.draw_icon_at(self, ic[0], ic[1], ic[2], ic[3])
	txt_o.sort_custom(func(x, y): return x[2] < y[2])
	txt_f.sort_custom(func(x, y): return x[2] < y[2])
	for o in txt_o: draw_string_outline(f, o[0], o[1], HORIZONTAL_ALIGNMENT_CENTER, 140, o[2], o[3], o[4])
	for o in txt_f: draw_string(f, o[0], o[1], HORIZONTAL_ALIGNMENT_CENTER, 140, o[2], o[3])
	if wheel_on: _draw_wheel(f)

func _draw_wheel(f: Font) -> void:
	var c := wheel_c
	draw_circle(c, WHEEL_R + 46.0, Color(0.03, 0.04, 0.06, 0.55))
	draw_arc(c, WHEEL_R + 46.0, 0, TAU, 64, Color(1, 1, 1, 0.15), 2.0, true)
	draw_circle(c, 30.0, Color(0.03, 0.04, 0.06, 0.8))
	draw_string(f, c + Vector2(-30, 5), "CANCEL" if wheel_sel < 0 else "", HORIZONTAL_ALIGNMENT_CENTER, 60, 11, Color(1, 1, 1, 0.5))
	for i in 8:
		var k: Dictionary = KINDS[wheel()[i]]
		var a := i * TAU / 8.0
		var p := c + Vector2(sin(a), -cos(a)) * WHEEL_R
		var on := i == wheel_sel
		var col: Color = k.col
		draw_circle(p, 34.0 if on else 30.0, Color(col, 0.28) if on else Color(0.05, 0.06, 0.08, 0.8))
		draw_arc(p, 34.0 if on else 30.0, 0, TAU, 40, Color(col, 0.95 if on else 0.4), 3.0 if on else 1.5, true)
		UI.draw_icon_at(self, str(ICON.get(wheel()[i], "ping_pin")), p + Vector2(0, -7), 30.0 if on else 26.0, Color(col.lerp(Color.WHITE, 0.35), 1.0 if on else 0.85))
		draw_string_outline(f, p + Vector2(-40, 21), str(k.label), HORIZONTAL_ALIGNMENT_CENTER, 80, 13 if on else 12, 3, Color(0, 0, 0, 0.7))
		draw_string(f, p + Vector2(-40, 21), str(k.label), HORIZONTAL_ALIGNMENT_CENTER, 80, 13 if on else 12, Color(1, 1, 1, 1.0 if on else 0.8))
	if wheel_sel >= 0:
		var k2: Dictionary = KINDS[wheel()[wheel_sel]]
		draw_string_outline(f, c + Vector2(-120, WHEEL_R + 76), str(k2.line), HORIZONTAL_ALIGNMENT_CENTER, 240, 18, 4, Color(0, 0, 0, 0.7))
		draw_string(f, c + Vector2(-120, WHEEL_R + 76), str(k2.line), HORIZONTAL_ALIGNMENT_CENTER, 240, 18, Color(k2.col, 1.0))
