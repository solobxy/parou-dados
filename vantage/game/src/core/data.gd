extends Node
## Dados do jogo (os mesmos ficheiros JSON que o servidor usa) e o mundo de colisão.

var FILES := ["config.json", "weapons.json", "", "agents.json", "skins.json"]

var cfg: Dictionary
var weapons: Array = []          # por id
var weapon_by_key := {}
var map: Dictionary
var agents: Array = []
var agent_by_key := {}
var skins: Dictionary
var collections := {}
var world: SimWorld
var hash := ""
var pen := {}

func _init() -> void:
	var raw := PackedByteArray()
	var parsed := {}
	var c0 = JSON.parse_string(FileAccess.get_file_as_string("res://data/config.json"))
	FILES[2] = c0.map
	for f in FILES:
		var bytes := FileAccess.get_file_as_bytes("res://data/" + f)
		raw.append_array(bytes)
		parsed[f] = JSON.parse_string(bytes.get_string_from_utf8())
	var hc := HashingContext.new()
	hc.start(HashingContext.HASH_SHA256)
	hc.update(raw)
	hash = hc.finish().hex_encode().substr(0, 16)
	cfg = parsed["config.json"]
	for w in parsed["weapons.json"].list:
		w.id = int(w.id)
		while weapons.size() <= w.id: weapons.append(null)
		weapons[w.id] = w
		weapon_by_key[w.key] = w
	map = parsed[FILES[2]]
	pen = parsed["weapons.json"].pen
	agents = parsed["agents.json"].list
	for a in agents:
		agent_by_key[a.key] = a
		# modelo próprio do agente (Meshy): assets/chars/<key>.glb. Só no cliente e depois do hash, para não mudar a impressão dos dados.
		if not a.look.has("mdl") and ResourceLoader.exists("res://assets/chars/%s.glb" % a.key): a.look["mdl"] = a.key
	skins = parsed["skins.json"]
	for c in skins.collections: collections[c.key] = c
	world = SimWorld.new(map)

func weapon(id: int) -> Dictionary:
	if id < 0 or id >= weapons.size() or weapons[id] == null: return weapons[0]
	return weapons[id]

## a skin (id "coleção:arma") ainda existe nos dados? Ids de skins removidas (v25.1 tirou todas) que venham do servidor ou
## de um perfil antigo ficam de fora: a arma volta ao aspeto de origem.
## Com variante de cor: "coleção:arma:variante" (só se a variante existir na coleção).
func skin_valid(skin_id: String) -> bool:
	var p := skin_id.split(":")
	if p.size() < 2 or p.size() > 3 or not collections.has(p[0]): return false
	if p.size() == 3 and variant_def(p[0], p[2]).is_empty(): return false
	return (collections[p[0]].get("weapons", []) as Array).has(p[1])

## "coleção:arma" de um id com ou sem variante
func skin_base(skin_id: String) -> String:
	var p := skin_id.split(":")
	return skin_id if p.size() < 3 else p[0] + ":" + p[1]

## variantes de cor (chromas) de uma coleção, como no Valorant: [{id, name, tint, glow, cost, ...}] (skins Premium+)
func variants_of(col: String) -> Array:
	return collections.get(col, {}).get("variants", [])

func variant_def(col: String, vid: String) -> Dictionary:
	for v in variants_of(col): if str(v.id) == vid: return v
	return {}

## variante de um id de skin ({} na variante de origem ou se não existir)
func skin_variant(skin_id: String) -> Dictionary:
	var p := skin_id.split(":")
	return variant_def(p[0], p[2]) if p.size() == 3 else {}

## preço de uma skin (id "coleção:arma")
func skin_price(skin_id: String) -> int:
	var p := skin_id.split(":")
	var c: Dictionary = collections.get(p[0], {})
	if c.is_empty(): return 0
	var t: Dictionary = skins.tiers[c.tier]
	return int(t.knife if p[1] == "edge" else t.price)

## nome da arma de uma skin: a faca chama-se pela forma (Butterfly, Karambit) quando a coleção a muda
func skin_weapon_name(skin_id: String) -> String:
	var p := skin_id.split(":")
	if p.size() < 2: return ""
	if p[1] == "edge":
		var f := str(collections.get(p[0], {}).get("knife", ""))
		if f != "": return f.capitalize()
		return "Knife"   # faca com a forma de origem: "Voidglass Knife", como no Valorant
	return str(weapon_by_key.get(p[1], {}).get("name", p[1]))

## Como no Valorant: Select e Deluxe mudam só o aspeto; som próprio, camada do tiro e efeito de abate são de Premium para cima.
func skin_has_fx(col: String) -> bool:
	return not ["", "select", "deluxe"].has(str(collections.get(col, {}).get("tier", "")))

## Níveis das skins (como no Valorant): skins.json "levels" = [{lv, name, desc, cost, fx}]. Só as skins com efeitos
## (Premium+) têm níveis; o 1 vem com a compra. fx diz o que cada nível liga (glow, tracer, flash, sound, flourish, equip, kill, banner).
func level_defs() -> Array:
	return skins.get("levels", [])

func level_max() -> int:
	var m := 1
	for l in level_defs(): m = maxi(m, int(l.lv))
	return m

func level_def(lv: int) -> Dictionary:
	for l in level_defs(): if int(l.lv) == lv: return l
	return {}

## nível a partir do qual um efeito (fx) aparece; um efeito que não esteja em nenhum nível aparece sempre
func fx_level(what: String) -> int:
	for l in level_defs(): if (l.get("fx", []) as Array).has(what): return int(l.lv)
	return 1

func skin_has_levels(col: String) -> bool:
	return skin_has_fx(col) and level_max() > 1

## o efeito `what` da skin da coleção `col` vê-se no nível `lv`? (Select/Deluxe nunca têm efeitos)
func skin_fx_at(col: String, lv: int, what: String) -> bool:
	return skin_has_fx(col) and lv >= fx_level(what)

func tier_color(tier: String) -> Color:
	return Color(skins.tiers[tier].color)

## Cores da moldura ao apontar (ads_frame da coleção: a no topo, b em baixo). Sem skin ou sem o campo: cinzento claro.
func ads_frame_colors(skin_id: String) -> Array:
	var def_a := Color(0.90, 0.92, 0.94)
	var def_b := Color(0.76, 0.78, 0.82)
	var col := ""
	if skin_valid(skin_id):
		col = skin_id.split(":")[0]
	elif collections.has(skin_id):
		col = skin_id   # só a coleção (capturas de teste)
	var f: Dictionary = collections.get(col, {}).get("ads_frame", {})
	if f.is_empty():
		return [def_a, def_b]
	return [CharKit._hex(str(f.get("a", "")), def_a), CharKit._hex(str(f.get("b", "")), def_b)]
