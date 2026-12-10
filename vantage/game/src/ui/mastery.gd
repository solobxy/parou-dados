class_name Mastery
extends RefCounted
## Mestria por agente (data/mastery.json, o mesmo ficheiro que o servidor lê): níveis 1–10, trilho de prémios por
## agente (cartões de jogador e títulos), texturas dos cartões (alto e largo) e dos retratos, e o emblema do nível.

static var _d := {}
static var _tex := {}

static func data() -> Dictionary:
	if _d.is_empty():
		var j = JSON.parse_string(FileAccess.get_file_as_string("res://data/mastery.json"))
		_d = j if j is Dictionary else {"need": [0], "track": [], "agents": {}, "default_cards": {}, "default_titles": {}, "xp": {}}
	return _d

static func max_level() -> int: return (data().need as Array).size()

static func level_of(xp: int) -> int:
	var need: Array = data().need
	var lv := 1
	for i in range(1, need.size()):
		if xp >= int(need[i]): lv = i + 1
	return lv

## [nível, XP dentro do nível, XP que o nível pede] (no máximo: [10, 0, 0])
static func progress(xp: int) -> Array:
	var need: Array = data().need
	var lv := level_of(xp)
	if lv >= need.size(): return [lv, 0, 0]
	return [lv, xp - int(need[lv - 1]), int(need[lv]) - int(need[lv - 1])]

## prémios do trilho de um agente: [{lv, kind: "card"|"title", id}]
static func rewards(agent: String) -> Array:
	var out := []
	if not (data().agents as Dictionary).has(agent): return out
	for t in data().track:
		var kind := str(t.kind)
		out.append({"lv": int(t.lv), "kind": kind, "id": "%s_%s%d" % [agent, "" if kind == "card" else "t", int(t.n)]})
	return out

## nome de um cartão ou texto de um título ("" se não existir)
static func item_name(kind: String, id: String) -> String:
	var d := data()
	var defs: Dictionary = d.default_cards if kind == "card" else d.default_titles
	if defs.has(id): return str(defs[id])
	if Season.is_item(kind, id): return str((Season.data().cards if kind == "card" else Season.data().titles)[id])
	var parts := id.split("_")
	if parts.size() != 2 or not (d.agents as Dictionary).has(parts[0]): return ""
	var n := int(parts[1].trim_prefix("t")) - 1
	var arr: Array = d.agents[parts[0]].cards if kind == "card" else d.agents[parts[0]].titles
	return str(arr[n]) if n >= 0 and n < arr.size() else ""

static func title_text(id: String) -> String: return item_name("title", id) if id != "" else ""

## agente a que pertence um prémio ("" nos padrão)
static func item_agent(id: String) -> String:
	var a := id.split("_")[0]
	return a if (data().agents as Dictionary).has(a) and not (data().default_cards as Dictionary).has(id) else ""

## mestria do próprio jogador (perfil): {xp, lv}
static func mine(agent: String) -> Dictionary:
	var m = Net.profile.get("mastery")
	if m is Dictionary and m.has(agent) and m[agent] is Dictionary: return m[agent]
	return {"xp": 0, "lv": 1}

static func my_level(agent: String) -> int: return int(mine(agent).get("lv", 1))

## o jogador tem este cartão/título? (os padrão são de todos; os do trilho pedem o nível de mestria)
static func owned(kind: String, id: String) -> bool:
	var d := data()
	if kind == "card" and (d.default_cards as Dictionary).has(id): return true
	if kind == "title" and (d.default_titles as Dictionary).has(id): return true
	if Season.is_item(kind, id): return (Net.profile.get("idents", []) as Array).has(kind + ":" + id)   # ganhos no passe
	var a := item_agent(id)
	if a == "": return false
	for r in rewards(a):
		if r.id == id and r.kind == kind: return my_level(a) >= int(r.lv)
	return false

## todos os cartões/títulos por ordem: padrão primeiro, depois os de cada agente pelo trilho
static func all_items(kind: String) -> Array:
	var d := data()
	var out := []
	for id in (d.default_cards if kind == "card" else d.default_titles): out.append(id)
	for ag in Data.agents:
		for r in rewards(str(ag.key)):
			if r.kind == kind: out.append(r.id)
	# os do passe de temporada no fim
	for id in (Season.data().cards if kind == "card" else Season.data().titles): out.append(str(id))
	return out

## arte do cartão: alto (320x640) ou largo (720x120); desconhecido -> o padrão
static func card_tex(id: String, wide := false) -> Texture2D:
	if id == "": id = "turf"
	var k := id + ("_w" if wide else "")
	if _tex.has(k): return _tex[k]
	var p := "res://assets/ui/cards/%s.jpg" % k
	var t: Texture2D = load(p) if ResourceLoader.exists(p) else null
	if t == null and id != "turf": return card_tex("turf", wide)
	_tex[k] = t
	return t

## retrato 2D do agente (da cintura para cima, fundo transparente; --dev=portraits)
static func portrait(agent: String) -> Texture2D:
	var k := "p_" + agent
	if _tex.has(k): return _tex[k]
	var p := "res://assets/ui/agents/%s.png" % agent
	var t: Texture2D = load(p) if ResourceLoader.exists(p) else null
	_tex[k] = t
	return t

## arte do mapa (vista aérea própria) para o cartão antes da escolha de agentes
static func map_tex(map_name: String) -> Texture2D:
	var k := "m_" + map_name.to_lower()
	if _tex.has(k): return _tex[k]
	var p := "res://assets/ui/maps/%s.jpg" % map_name.to_lower()
	var t: Texture2D = load(p) if ResourceLoader.exists(p) else null
	_tex[k] = t
	return t

## desenha a textura a cobrir o retângulo (corta o que sobra, como «cover» em CSS); fx/fy = onde fica o centro do corte
static func draw_cover(ci: CanvasItem, tex: Texture2D, r: Rect2, fx := 0.5, fy := 0.5, mod := Color.WHITE) -> void:
	if tex == null: return
	var ts := tex.get_size()
	var k := maxf(r.size.x / ts.x, r.size.y / ts.y)
	var src := Vector2(r.size.x / k, r.size.y / k)
	var off := Vector2((ts.x - src.x) * fx, (ts.y - src.y) * fy)
	ci.draw_texture_rect_region(tex, r, Rect2(off, src), mod)

## emblema pequeno do rank (o mesmo escudo do passo RANK do fim da partida): cor do escalão e divisas da divisão
static func draw_rank(ci: CanvasItem, c: Vector2, s: float, r: int) -> void:
	var tc := ResultScreen.RankStep.tier_col(r)
	var h := s * 0.5
	var w := s * 0.42
	var outer := PackedVector2Array([c + Vector2(0, -h), c + Vector2(w, -h * 0.55), c + Vector2(w, h * 0.3), c + Vector2(0, h), c + Vector2(-w, h * 0.3), c + Vector2(-w, -h * 0.55)])
	ci.draw_colored_polygon(outer, tc.darkened(0.35))
	var inner := PackedVector2Array()
	for v in outer: inner.append(c + (v - c) * 0.78)
	ci.draw_colored_polygon(inner, tc.lerp(Color.WHITE, 0.1).darkened(0.15))
	var o := outer.duplicate(); o.append(outer[0])
	ci.draw_polyline(o, tc.lightened(0.35), maxf(1.0, s * 0.05), true)
	if r >= 24:
		var st := PackedVector2Array()
		for k in 10:
			var ang := -PI / 2.0 + k * PI / 5.0
			st.append(c + Vector2(cos(ang), sin(ang)) * (s * (0.2 if k % 2 == 0 else 0.09)))
		ci.draw_colored_polygon(st, Color.WHITE)
		return
	var div := r % 3 + 1
	for k in div:
		var yy := c.y + h * 0.18 - k * s * 0.13 + (div - 1) * s * 0.065
		var cw := s * 0.2
		ci.draw_colored_polygon(PackedVector2Array([Vector2(c.x - cw, yy), Vector2(c.x, yy - cw * 0.55), Vector2(c.x + cw, yy), Vector2(c.x + cw, yy + s * 0.05), Vector2(c.x, yy - cw * 0.55 + s * 0.05), Vector2(c.x - cw, yy + s * 0.05)]), Color(1, 1, 1, 0.92))

## retrato em busto (cabeça e ombros) do retrato 640x800: a parte de cima, ao centro
static func draw_bust(ci: CanvasItem, agent: String, r: Rect2, mod := Color.WHITE, flip := false) -> void:
	var t := portrait(agent)
	if t == null: return
	var ts := t.get_size()
	var src := Rect2(ts.x * 0.16, ts.y * 0.1, ts.x * 0.68, ts.y * 0.54)
	# mesma proporção do destino (corta dos lados ou de baixo)
	var ar := r.size.x / r.size.y
	if src.size.x / src.size.y > ar: src = Rect2(src.position.x + (src.size.x - src.size.y * ar) / 2.0, src.position.y, src.size.y * ar, src.size.y)
	else: src.size.y = src.size.x / ar
	if flip:
		ci.draw_set_transform(Vector2(r.end.x, r.position.y), 0.0, Vector2(-1, 1))
		ci.draw_texture_rect_region(t, Rect2(Vector2.ZERO, r.size), src, mod)
		ci.draw_set_transform(Vector2.ZERO)
	else: ci.draw_texture_rect_region(t, r, src, mod)

## emblema do nível de mestria: losango na cor do agente com o número (dourado no 10)
static func draw_badge(ci: CanvasItem, c: Vector2, s: float, lv: int, col: Color) -> void:
	var top := lv >= max_level()
	var fill := UI.GOLD if top else col
	var pts := PackedVector2Array([c + Vector2(0, -s), c + Vector2(s, 0), c + Vector2(0, s), c + Vector2(-s, 0)])
	ci.draw_colored_polygon(pts, Color(0.03, 0.04, 0.06, 0.92))
	var o := pts.duplicate(); o.append(pts[0])
	ci.draw_polyline(o, fill, maxf(1.5, s * 0.12), true)
	var inner := PackedVector2Array()
	for p in pts: inner.append(c + (p - c) * 0.62)
	ci.draw_colored_polygon(inner, Color(fill, 0.22 if not top else 0.35))
	var f := UI.font("display")
	var fs := int(s * 1.0)
	var t := str(lv)
	var tw := f.get_string_size(t, HORIZONTAL_ALIGNMENT_LEFT, -1, fs).x
	ci.draw_string(f, Vector2(c.x - tw / 2.0, c.y + fs * 0.36), t, HORIZONTAL_ALIGNMENT_LEFT, -1, fs, UI.TEXT)
