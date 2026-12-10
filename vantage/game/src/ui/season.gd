class_name Season
extends RefCounted
## Passe de temporada (data/season.json, o mesmo ficheiro que o servidor lê): contas dos escalões, nomes dos prémios,
## estado do jogador (Net.profile.pass) e o desenho da pré-visualização de cada prémio (cartão, spray, buddy, skin,
## título, Radianite, Prism). Os prémios são dados pelo servidor ao chegar ao escalão; aqui só se mostra.

static var _d := {}

static func data() -> Dictionary:
	if _d.is_empty():
		var j = JSON.parse_string(FileAccess.get_file_as_string("res://data/season.json"))
		_d = j if j is Dictionary else {"id": "", "name": "", "tiers": [], "cards": {}, "titles": {}, "tierXp": {"first": 2000, "step": 750}}
	return _d

static func tiers() -> Array: return data().tiers
static func max_tier() -> int: return tiers().size()
static func cost(n: int) -> int: return 0 if n <= 1 else int(data().tierXp.first) + int(data().tierXp.step) * (n - 2)

## estado do jogador: {tier, xp, inTier, need, active, endsIn, ...} (vazio se o servidor ainda não mandou)
static func mine() -> Dictionary:
	var p = Net.profile.get("pass")
	return p if p is Dictionary else {}

static func my_tier() -> int: return int(mine().get("tier", 1))

static func is_item(kind: String, id: String) -> bool:
	var d := data()
	return (kind == "card" and (d.cards as Dictionary).has(id)) or (kind == "title" and (d.titles as Dictionary).has(id))

static func item_tier(kind: String, id: String) -> int:
	for r in tiers(): if str(r.kind) == kind and str(r.get("id", "")) == id: return int(r.tier)
	return 0

## nome a mostrar de um prémio do trilho
static func reward_name(r: Dictionary) -> String:
	var id := str(r.get("id", ""))
	match str(r.kind):
		"card": return str(data().cards.get(id, id))
		"title": return str(data().titles.get(id, id))
		"spray": return str(Cosmetics.spray(id).get("name", id))
		"buddy": return str(Cosmetics.buddy(id).get("name", id))
		"skin":
			var p := id.split(":")
			var col: Dictionary = Data.collections.get(p[0], {})
			var w: Dictionary = Data.weapon_by_key.get(p[1] if p.size() > 1 else "", {})
			return "%s %s" % [str(col.get("name", p[0])), str(w.get("name", ""))]
		"rad": return "%d Radianite" % int(r.get("amount", 0))
		"prism": return "\uE000 %s Prism" % UI.money(int(r.get("amount", 0)))
	return id

static func kind_name(kind: String) -> String:
	return {"card": "PLAYER CARD", "title": "TITLE", "spray": "SPRAY", "buddy": "GUN BUDDY", "skin": "WEAPON SKIN", "rad": "RADIANITE", "prism": "PRISM"}.get(kind, kind.to_upper())

## pré-visualização do prémio dentro de r (got = já ganho; senão fica esbatido)
static func draw_reward(ci: CanvasItem, rw: Dictionary, r: Rect2, got: bool) -> void:
	var a := 1.0 if got else 0.55
	var id := str(rw.get("id", ""))
	match str(rw.kind):
		"card":
			Mastery.draw_cover(ci, Mastery.card_tex(id), r, 0.5, 0.4, Color(1, 1, 1, a))
		"spray", "buddy":
			var t := Cosmetics.spray_tex(id) if rw.kind == "spray" else Cosmetics.buddy_tex(id)
			if t:
				var s := minf(r.size.x, r.size.y) * 0.86
				ci.draw_texture_rect(t, Rect2(r.get_center() - Vector2(s, s) / 2.0, Vector2(s, s)), false, Color(1, 1, 1, a))
		"skin":
			var p := id.split(":")
			var t := Icons.get_icon(p[1] if p.size() > 1 else "", id, false, Vector2i(360, 135))
			if t:
				var w := r.size.x * 0.94
				var h := w * 135.0 / 360.0
				ci.draw_texture_rect(t, Rect2(r.get_center() - Vector2(w, h) / 2.0, Vector2(w, h)), false, Color(1, 1, 1, a))
		"title":
			var fd := UI.font("display")
			var txt := reward_name(rw).to_upper()
			var fs := UI.fit_size(fd, txt, r.size.x - 12, 22, 11)
			UI.draw_icon_at(ci, "title", r.get_center() - Vector2(0, r.size.y * 0.22), minf(r.size.x, r.size.y) * 0.3, Color(1, 1, 1, 0.9 * a))
			ci.draw_multiline_string(fd, Vector2(r.position.x + 6, r.get_center().y + r.size.y * 0.06), txt, HORIZONTAL_ALIGNMENT_CENTER, r.size.x - 12, fs, 3, Color(UI.TEXT, a))
		"rad":
			CollectionScreen.draw_rad_icon(ci, r.get_center() - Vector2(0, 10), minf(r.size.x, r.size.y) * 0.18, Color(1, 1, 1, a))
			ci.draw_string(UI.font("display"), Vector2(r.position.x, r.get_center().y + 34), str(int(rw.get("amount", 0))), HORIZONTAL_ALIGNMENT_CENTER, r.size.x, 26, Color(CollectionScreen.RAD_COL, a))
		"prism":
			UI.draw_icon_at(ci, "prism", r.get_center() - Vector2(0, 10), minf(r.size.x, r.size.y) * 0.4, Color(1, 1, 1, a))
			ci.draw_string(UI.font("display"), Vector2(r.position.x, r.get_center().y + 34), UI.money(int(rw.get("amount", 0))), HORIZONTAL_ALIGNMENT_CENTER, r.size.x, 26, Color(UI.TEXT, a))
