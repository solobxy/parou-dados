class_name Cosmetics
extends RefCounted
## Acessórios (como no Valorant): sprays e gun buddies. Dados em data/cosmetics.json (o servidor lê o mesmo ficheiro).
## No perfil (Net.profile): cos = ids que o jogador tem ("spray:x", "buddy:x", já com os grátis), sprays = roda de 4
## lugares ('' vazio), buddies = { arma: buddy }. Imagens: assets/cosmetics/sprays/<id>.png e buddies/<id>.png.

static var _d := {}
static var _sp := {}
static var _bd := {}
static var _tex := {}
static var _pts := {}

static func data() -> Dictionary:
	if _d.is_empty():
		_d = JSON.parse_string(FileAccess.get_file_as_string("res://data/cosmetics.json"))
		for s in _d.sprays: _sp[str(s.id)] = s
		for b in _d.buddies: _bd[str(b.id)] = b
		var pt = JSON.parse_string(FileAccess.get_file_as_string("res://data/buddy_points.json")) if FileAccess.file_exists("res://data/buddy_points.json") else null
		if pt is Dictionary: _pts = pt.get("points", {})
	return _d

static func sprays() -> Array: return data().sprays
static func buddies() -> Array: return data().buddies
static func rules() -> Dictionary: return data().spray
static func spray(id: String) -> Dictionary:
	data()
	return _sp.get(id, {})
static func buddy(id: String) -> Dictionary:
	data()
	return _bd.get(id, {})

## imagem de um spray (a mesma no mundo e nos menus)
static func spray_tex(id: String) -> Texture2D:
	var k := "s:" + id
	if not _tex.has(k):
		var p := "res://assets/cosmetics/sprays/%s.png" % id
		_tex[k] = load(p) if ResourceLoader.exists(p) else null
	return _tex[k]

## ícone de uma buddy (render do próprio modelo, feito por --dev=buddyicons)
static func buddy_tex(id: String) -> Texture2D:
	var k := "b:" + id
	if not _tex.has(k):
		var p := "res://assets/cosmetics/buddies/%s.png" % id
		_tex[k] = load(p) if ResourceLoader.exists(p) else null
	return _tex[k]

## ponto onde a buddy se prende (espaço do modelo da arma), medido por --dev=buddypoints a partir da malha de cada modelo
static func buddy_point(form: String) -> Variant:
	data()
	var p = _pts.get(form, null)
	return Vector3(float(p[0]), float(p[1]), float(p[2])) if p is Array and p.size() >= 3 else null

## a arma leva buddy? (todas menos a faca, como no Valorant)
static func buddy_weapon(key: String) -> bool:
	var w: Dictionary = Data.weapon_by_key.get(key, {})
	return not w.is_empty() and str(w.get("cls", "")) not in ["melee", ""] and not w.get("ability", false)

# ---------------------------------------------------------------- perfil
static func owned(full: String) -> bool:
	return (Net.profile.get("cos", []) as Array).has(full)

static func wheel() -> Array:
	var w: Array = Net.profile.get("sprays", [])
	var out := []
	for i in int(rules().slots):
		var id := str(w[i]) if i < w.size() else ""
		out.append(id if id != "" and not spray(id).is_empty() and owned("spray:" + id) else "")
	return out

static func buddy_on(weapon: String) -> String:
	var id := str(Net.profile.get("buddies", {}).get(weapon, ""))
	return id if id != "" and not buddy(id).is_empty() and owned("buddy:" + id) else ""

## armas onde esta buddy está posta
static func weapons_with(id: String) -> Array:
	var out := []
	var b: Dictionary = Net.profile.get("buddies", {})
	for w in b: if str(b[w]) == id: out.append(str(w))
	return out

static func price_text(d: Dictionary) -> String:
	if d.get("pass", "") != "": return "SEASON PASS"   # exclusivo do passe: não se vende
	return "FREE" if d.get("free", false) else "\uE000 " + UI.money(int(d.get("price", 0)))
