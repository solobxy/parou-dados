class_name CombatReport
extends Control
## Relatório de combate ao morrer, como no Valorant:
## 1) cartão de quem matou: agente (cor e nome), nome do jogador, vida com que ficou, arma e nome da skin que usou;
## 2) dano que dei e que levei desse jogador nesta ronda;
## 3) boneco com os meus acertos nele por zona (cabeça/corpo/pernas).
## Por baixo, em linhas curtas, os outros inimigos com quem houve troca de tiros. Fica 9 s e desaparece; volta a
## esconder-se quando volto à vida (ronda nova, renascer).

var view
var data: Dictionary = {}
var t := 0.0
var demo := false               # teste (--open=report): fica à vista mesmo vivo
var _gun: Texture2D             # ícone da arma com as cores da skin (se tiver)
var _gun_sil: Texture2D         # silhueta branca (sem skin, ou enquanto o ícone a cores não está pronto)
const LIFE := 9.0
const W := 372.0
const CARD_Y := 30.0
const CARD_H := 106.0
const DMG_H := 118.0
const ROW_H := 28.0
const MAX_ROWS := 3

func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	visible = false

func show_report(m: Dictionary) -> void:
	data = m
	t = 0.0
	visible = true
	_gun = null
	_gun_sil = null
	var wid := int(m.get("wid", -1))
	if wid >= 0 and wid != 255:
		var key := str(Data.weapon(wid).key)
		var sk := _skin()
		# o ícone é feito fora do _draw (a 1.ª carga de uma textura dentro do _draw desenha um quadrado branco)
		_gun_sil = Icons.get_icon(key)
		if sk != "": _gun = Icons.get_icon(key, sk, false)
	size = Vector2(W, _height())
	queue_redraw()

func hide_report() -> void:
	visible = false
	data = {}
	demo = false

func _process(d: float) -> void:
	if not visible: return
	t += d
	# como no Valorant: fica no fim da ronda e na fase de compra seguinte (para ver o que correu mal enquanto se compra);
	# some quando a ronda começa a sério (ou ao fim de LIFE s se já estiver numa ronda a decorrer)
	var keep: bool = view != null and str(view.phase) in ["end", "buy"]
	if not demo and not keep and (t > LIFE or (view and view.alive)): hide_report()
	# por baixo do menu de compra não se vê: some enquanto o menu está aberto
	modulate.a = 0.0 if (view and view.hud and view.hud.buy and view.hud.buy.visible) else 1.0
	queue_redraw()

# ------------------------------------------------------------------ dados
func _skin() -> String:
	var sk := str(data.get("skin", ""))
	return WeaponModels.norm(sk)   # com variante de cor: a arma aparece com as cores da variante

func _killer_row() -> Dictionary:
	var k := int(data.get("killer", 0))
	for row in data.get("rows", []):
		if int(row.get("pid", -1)) == k and k > 0: return row
	return {}

func _others() -> Array:
	var k := int(data.get("killer", 0))
	var out := []
	for row in data.get("rows", []):
		if int(row.get("pid", -1)) != k: out.append(row)
	return out.slice(0, MAX_ROWS)

func _killer_agent() -> Dictionary:
	var key := str(data.get("agent", ""))
	if key == "" or key == "<null>": key = str(_killer_row().get("agent", ""))
	if (key == "" or key == "<null>") and view: key = str(view.roster.get(int(data.get("killer", 0)), {}).get("agent", ""))
	return Data.agent_by_key.get(key, {})

func _height() -> float:
	var h := CARD_Y + CARD_H + 8.0
	if not _killer_row().is_empty(): h += DMG_H
	var n := _others().size()
	if n > 0: h += 24.0 + ROW_H * n
	return h + 4.0

# ------------------------------------------------------------------ desenho
func _draw() -> void:
	if data.is_empty(): return
	var a := clampf((LIFE - t) / 0.6, 0.0, 1.0) if not demo else 1.0
	a *= clampf(t / 0.18, 0.0, 1.0)
	var slide := (1.0 - ease(clampf(t / 0.22, 0.0, 1.0), 0.4)) * -18.0
	draw_set_transform(Vector2(slide, 0))
	var fc := UI.font("cond")
	var fx := UI.font("condx")
	var fd := UI.font("display")
	var fb := UI.font("bold")
	var r := Rect2(Vector2.ZERO, size)
	draw_colored_polygon(UI.chamfer_points(r, 10, [true, false, true, false]), Color(0.03, 0.04, 0.06, 0.9 * a))
	draw_rect(Rect2(0, 10, 3, size.y - 20), Color(UI.ENEMY, 0.9 * a))
	_txt(fx, Vector2(14, 21), "COMBAT REPORT", 13, Color(1, 1, 1, 0.55 * a), -1, HORIZONTAL_ALIGNMENT_LEFT, 1.6)
	if bool(data.get("hs", false)):
		var hw := 92.0
		var hr := Rect2(W - 14 - hw, 7, hw, 18)
		draw_rect(hr, Color(UI.GOLD, 0.16 * a))
		var hi := UI.icon("high-shot")
		if hi: draw_texture_rect(hi, Rect2(hr.position + Vector2(5, 2), Vector2(14, 14)), false, Color(UI.GOLD, a))
		_txt(fx, Vector2(hr.position.x + 23, 21), "HEADSHOT", 12, Color(UI.GOLD, a), -1, HORIZONTAL_ALIGNMENT_LEFT, 1.2)
	_card(fc, fx, fd, fb, a)
	var y := CARD_Y + CARD_H + 8.0
	var kr := _killer_row()
	if not kr.is_empty():
		_damage(kr, y, fc, fx, fd, a)
		y += DMG_H
	var others := _others()
	if not others.is_empty(): _rows(others, y, fc, fx, fb, a)
	draw_set_transform(Vector2.ZERO)

## cartão de quem matou: cor do agente, inicial, nome do agente e do jogador, vida que ficou, arma e skin
func _card(fc: Font, fx: Font, fd: Font, fb: Font, a: float) -> void:
	var k := int(data.get("killer", 0))
	var wid := int(data.get("wid", -1))
	var ag := _killer_agent()
	var col: Color = Color(str(ag.get("color", "#5d6877"))) if not ag.is_empty() else Color(0.36, 0.4, 0.47)
	var cr := Rect2(8, CARD_Y, W - 16, CARD_H)
	draw_rect(cr, Color(col, 0.13 * a))
	draw_rect(Rect2(cr.position, Vector2(4, cr.size.y)), Color(col, a))
	# insígnia do agente (inicial, como os ícones da barra de cima) ou caveira (spike / sem assassino)
	var br := Rect2(20, CARD_Y + 12, 56, 56)
	draw_colored_polygon(UI.chamfer_points(br, 8, [true, false, true, false]), Color(col, 0.95 * a))
	if not ag.is_empty():
		_txt(fd, Vector2(br.position.x, br.position.y + 44), str(ag.get("name", "?")).substr(0, 1), 38, Color(0.05, 0.05, 0.06, a), br.size.x, HORIZONTAL_ALIGNMENT_CENTER)
	else:
		var sk := UI.icon("skull-crossed-bones")
		if sk: draw_texture_rect(sk, br.grow(-10), false, Color(0.05, 0.05, 0.06, a))
	var x := 90.0
	var name_w := W - x - 86.0
	if k > 0:
		var who := str(data.get("killerName", "")).replace(" (bot)", "")
		_txt(fx, Vector2(x, CARD_Y + 27), str(ag.get("name", "")).to_upper(), 15, Color(col.lightened(0.15), a), name_w, HORIZONTAL_ALIGNMENT_LEFT, 1.4)
		_txt(fb, Vector2(x, CARD_Y + 58), who, UI.fit_size(fb, who, name_w, 26, 16), Color(UI.TEXT, a), name_w)
	else:
		_txt(fx, Vector2(x, CARD_Y + 27), "ELIMINATED", 15, Color(UI.ENEMY, a), name_w, HORIZONTAL_ALIGNMENT_LEFT, 1.4)
		_txt(fb, Vector2(x, CARD_Y + 58), "SPIKE" if wid < 0 else "YOU DIED", 26, Color(UI.TEXT, a), name_w)
	# vida com que o assassino ficou (como o Valorant mostra no relatório)
	var kr := _killer_row()
	if not kr.is_empty():
		var rx := W - 22.0
		_txt(fx, Vector2(rx - 70, CARD_Y + 25), "HP LEFT", 12, Color(1, 1, 1, 0.5 * a), 70, HORIZONTAL_ALIGNMENT_RIGHT, 1.2)
		if bool(kr.get("alive", false)):
			var hp := int(kr.get("hp", 0))
			var hc := UI.ENEMY if hp <= 30 else UI.TEXT
			_txt(fd, Vector2(rx - 70, CARD_Y + 60), str(hp), 32, Color(hc, a), 70, HORIZONTAL_ALIGNMENT_RIGHT)
			if int(kr.get("armor", 0)) > 0:
				_txt(fc, Vector2(rx - 70, CARD_Y + 73), "+%d SHIELD" % int(kr.get("armor", 0)), 12, Color(1, 1, 1, 0.55 * a), 70, HORIZONTAL_ALIGNMENT_RIGHT)
		else:
			_txt(fd, Vector2(rx - 70, CARD_Y + 58), "DEAD", 22, Color(1, 1, 1, 0.45 * a), 70, HORIZONTAL_ALIGNMENT_RIGHT)
	# arma e skin
	var ly := CARD_Y + 76.0
	if k <= 0 and wid < 0: return   # spike: o título já diz tudo
	draw_line(Vector2(x, ly), Vector2(W - 22, ly), Color(1, 1, 1, 0.08 * a), 1.0)
	if wid == 255:
		_txt(fx, Vector2(x, ly + 22), "ABILITY", 16, Color(1, 1, 1, 0.75 * a), -1, HORIZONTAL_ALIGNMENT_LEFT, 1.2)
	elif wid >= 0:
		var gr := Rect2(x - 4, ly + 2, 82, 28)
		var sk := _skin()
		if _gun and _gun.get_width() > 0: draw_texture_rect(_gun, _fit(_gun, gr), false, Color(1, 1, 1, a))
		elif _gun_sil and _gun_sil.get_width() > 0: draw_texture_rect(_gun_sil, _fit(_gun_sil, gr), false, Color(1, 1, 1, 0.9 * a))
		var w := Data.weapon(wid)
		var nm := str(w.get("name", "")).to_upper()
		var nc := Color(1, 1, 1, 0.7 * a)
		if sk != "":
			var c: Dictionary = Data.collections.get(sk.split(":")[0], {})
			nm = (str(c.get("name", "")) + " " + Data.skin_weapon_name(sk)).to_upper()
			nc = Color(Data.tier_color(str(c.get("tier", "select"))).lightened(0.1), a)
		var tw := W - 22.0 - (x + 88.0)
		_txt(fx, Vector2(x + 88, ly + 22), nm, UI.fit_size(fx, nm, tw, 16, 12), nc, tw, HORIZONTAL_ALIGNMENT_LEFT, 0.6)
	else:
		_txt(fx, Vector2(x, ly + 22), "SPIKE", 16, Color(1, 1, 1, 0.75 * a), -1, HORIZONTAL_ALIGNMENT_LEFT, 1.2)

## dano dado e levado com quem me matou, e o boneco com os meus acertos nele (cabeça/corpo/pernas)
func _damage(kr: Dictionary, y: float, fc: Font, fx: Font, fd: Font, a: float) -> void:
	var hd: Array = kr.get("hitsDealt", [0, 0, 0])
	var ht: Array = kr.get("hitsTaken", [0, 0, 0])
	_stat(Vector2(18, y), "DEALT", int(kr.get("dealt", 0)), _sum(hd), UI.ALLY, fc, fx, fd, a)
	_stat(Vector2(106, y), "TAKEN", int(kr.get("taken", 0)), _sum(ht), UI.ENEMY, fc, fx, fd, a)
	draw_line(Vector2(194, y + 8), Vector2(194, y + DMG_H - 10), Color(1, 1, 1, 0.08 * a), 1.0)
	_txt(fx, Vector2(206, y + 15), "YOUR HITS", 12, Color(1, 1, 1, 0.5 * a), -1, HORIZONTAL_ALIGNMENT_LEFT, 1.2)
	_figure(Vector2(236, y + 22), hd, fc, fx, fd, a)

func _stat(p: Vector2, lab: String, v: int, hits: int, col: Color, fc: Font, fx: Font, fd: Font, a: float) -> void:
	_txt(fx, p + Vector2(0, 15), lab, 12, Color(1, 1, 1, 0.5 * a), -1, HORIZONTAL_ALIGNMENT_LEFT, 1.2)
	_txt(fd, p + Vector2(0, 62), str(v), 44, Color(col, a))
	_txt(fc, p + Vector2(0, 84), "%d HIT%s" % [hits, "" if hits == 1 else "S"], 13, Color(1, 1, 1, 0.55 * a))

## boneco (topo ao centro em c, 88 px de altura): cada zona acende conforme a parte dos acertos que lá caiu,
## com o número ao lado
func _figure(c: Vector2, hits: Array, fc: Font, fx: Font, fd: Font, a: float) -> void:
	var n := [int(hits[0]) if hits.size() > 0 else 0, int(hits[1]) if hits.size() > 1 else 0, int(hits[2]) if hits.size() > 2 else 0]
	var tot := maxi(1, n[0] + n[1] + n[2])
	var fill := func(i: int) -> Color:
		if n[i] <= 0: return Color(1, 1, 1, 0.12 * a)
		return Color(UI.TEXT, (0.45 + 0.55 * float(n[i]) / tot) * a)
	var s := 0.85
	var P := func(pts: Array) -> PackedVector2Array:
		var o := PackedVector2Array()
		for q in pts: o.append(c + (q as Vector2) * s)
		return o
	# cabeça
	draw_circle(c + Vector2(0, 10) * s, 9.0 * s, fill.call(0))
	# corpo: tronco e braços (no Valorant os braços contam como corpo)
	var cb: Color = fill.call(1)
	draw_colored_polygon(P.call([Vector2(-16, 23), Vector2(16, 23), Vector2(12, 60), Vector2(-12, 60)]), cb)
	draw_colored_polygon(P.call([Vector2(-18, 24), Vector2(-13, 25), Vector2(-19, 56), Vector2(-25, 54)]), cb)
	draw_colored_polygon(P.call([Vector2(18, 24), Vector2(13, 25), Vector2(19, 56), Vector2(25, 54)]), cb)
	# pernas
	var cl: Color = fill.call(2)
	draw_colored_polygon(P.call([Vector2(-12, 62), Vector2(-1, 62), Vector2(-3, 103), Vector2(-11, 103)]), cl)
	draw_colored_polygon(P.call([Vector2(12, 62), Vector2(1, 62), Vector2(3, 103), Vector2(11, 103)]), cl)
	# números com traço até à zona
	var lab := ["HEAD", "BODY", "LEGS"]
	var ys := [10.0, 40.0, 84.0]
	var nx := c.x + 44.0
	for i in 3:
		var yy: float = c.y + ys[i] * s
		var on: bool = n[i] > 0
		var x0: float = c.x + (11.0 if i == 0 else (23.0 if i == 1 else 13.0)) * s
		draw_line(Vector2(x0, yy), Vector2(nx - 6, yy), Color(1, 1, 1, (0.3 if on else 0.12) * a), 1.0)
		_txt(fd, Vector2(nx, yy + 8), str(n[i]), 22, Color(UI.TEXT, a) if on else Color(1, 1, 1, 0.35 * a), 26, HORIZONTAL_ALIGNMENT_CENTER)
		_txt(fx, Vector2(nx + 28, yy + 5), lab[i], 13, Color(1, 1, 1, (0.7 if on else 0.35) * a), -1, HORIZONTAL_ALIGNMENT_LEFT, 1.0)

## outros inimigos com quem houve troca de tiros: nome, vida, dano dado e levado
func _rows(rows: Array, y: float, fc: Font, fx: Font, fb: Font, a: float) -> void:
	draw_line(Vector2(14, y), Vector2(W - 14, y), Color(1, 1, 1, 0.08 * a), 1.0)
	_txt(fx, Vector2(18, y + 17), "OTHERS", 12, Color(1, 1, 1, 0.45 * a), -1, HORIZONTAL_ALIGNMENT_LEFT, 1.2)
	_txt(fx, Vector2(W - 150, y + 17), "DEALT", 12, Color(1, 1, 1, 0.45 * a), 60, HORIZONTAL_ALIGNMENT_RIGHT, 1.2)
	_txt(fx, Vector2(W - 78, y + 17), "TAKEN", 12, Color(1, 1, 1, 0.45 * a), 60, HORIZONTAL_ALIGNMENT_RIGHT, 1.2)
	y += 24.0
	for row in rows:
		var alive := bool(row.get("alive", false))
		var ag: Dictionary = Data.agent_by_key.get(str(row.get("agent", "")), {})
		var col: Color = Color(str(ag.get("color", "#5d6877")))
		draw_rect(Rect2(14, y + 3, W - 28, ROW_H - 4), Color(1, 1, 1, 0.04 * a))
		draw_rect(Rect2(14, y + 3, 3, ROW_H - 4), Color(col, (0.9 if alive else 0.4) * a))
		var nm := str(row.get("name", "")).replace(" (bot)", "")
		_txt(fb, Vector2(24, y + 21), nm, UI.fit_size(fb, nm, 126, 16, 12), Color(1, 1, 1, (0.92 if alive else 0.5) * a), 128)
		var st := "%d HP" % int(row.get("hp", 0)) if alive else "DEAD"
		_txt(fc, Vector2(156, y + 20), st, 13, Color(UI.ENEMY, a) if alive else Color(1, 1, 1, 0.4 * a))
		_txt(fx, Vector2(W - 150, y + 21), str(int(row.get("dealt", 0))), 17, Color(UI.ALLY, a), 60, HORIZONTAL_ALIGNMENT_RIGHT)
		_txt(fx, Vector2(W - 78, y + 21), str(int(row.get("taken", 0))), 17, Color(UI.ENEMY, a), 60, HORIZONTAL_ALIGNMENT_RIGHT)
		y += ROW_H

# ------------------------------------------------------------------ apoio
func _sum(h: Array) -> int:
	var s := 0
	for v in h: s += int(v)
	return s

## texto com espaçamento entre letras opcional (rótulos em maiúsculas como no resto do HUD)
func _txt(f: Font, p: Vector2, s: String, sz: int, col: Color, w := -1.0, al := HORIZONTAL_ALIGNMENT_LEFT, spacing := 0.0) -> void:
	if spacing <= 0.0:
		draw_string(f, p, s, al, w, sz, col, TextServer.JUSTIFICATION_NONE)
		return
	# letra a letra com espaço extra (draw_string não tem espaçamento)
	var total := 0.0
	for ch in s: total += f.get_string_size(ch, HORIZONTAL_ALIGNMENT_LEFT, -1, sz).x + spacing
	total -= spacing
	var x := p.x
	if w > 0.0 and al == HORIZONTAL_ALIGNMENT_RIGHT: x = p.x + w - total
	elif w > 0.0 and al == HORIZONTAL_ALIGNMENT_CENTER: x = p.x + (w - total) / 2.0
	for ch in s:
		draw_string(f, Vector2(x, p.y), ch, HORIZONTAL_ALIGNMENT_LEFT, -1, sz, col)
		x += f.get_string_size(ch, HORIZONTAL_ALIGNMENT_LEFT, -1, sz).x + spacing

## retângulo com a proporção da textura, centrado à esquerda dentro de r
func _fit(tex: Texture2D, r: Rect2) -> Rect2:
	var ts := Vector2(tex.get_width(), tex.get_height())
	var k := minf(r.size.x / ts.x, r.size.y / ts.y)
	var sz := ts * k
	return Rect2(r.position + Vector2(0, (r.size.y - sz.y) / 2.0), sz)

## teste (--open=report): relatório com um inimigo real da partida como assassino, com skin, para a captura
func show_demo() -> void:
	var enemies := []
	if view:
		for pid in view.roster:
			if not view.is_mate(int(pid)) and int(pid) != view.me: enemies.append(int(pid))
	var k: int = enemies[0] if enemies.size() > 0 else 6
	var nm := str(view.roster.get(k, {}).get("name", "Kestrel")) if view else "Kestrel"
	var ag := str(view.roster.get(k, {}).get("agent", "")) if view else ""
	if ag == "" or ag == "<null>": ag = str(Data.agents[1].key)
	var wkey := "vanguard"
	var sk := ""
	for c in Data.skins.collections:
		if (c.get("weapons", []) as Array).has(wkey): sk = "%s:%s" % [c.key, wkey]; break
	var rows := [{"pid": k, "name": nm, "agent": ag, "dealt": 98, "taken": 150, "hitsDealt": [1, 3, 1], "hitsTaken": [1, 1, 0], "alive": true, "hp": 27, "armor": 0}]
	var i := 1
	for e in enemies.slice(1, 3):
		var r: Dictionary = view.roster.get(e, {})
		rows.append({"pid": e, "name": str(r.get("name", "?")), "agent": str(r.get("agent", "")), "dealt": [100, 21][i - 1], "taken": [0, 34][i - 1],
			"hitsDealt": [[1, 1, 0], [0, 1, 0]][i - 1], "hitsTaken": [0, 0, 0], "alive": i == 2, "hp": 66 if i == 2 else 0, "armor": 0})
		i += 1
	show_report({"t": "report", "killer": k, "killerName": nm, "agent": ag, "wid": int(Data.weapon_by_key[wkey].id), "skin": sk, "hs": true, "rows": rows})
	demo = true
