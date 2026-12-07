class_name WeaponModels
extends RefCounted
## Modelos das armas (assets/weapons/<key>.glb, feitos por tools/weapons_build.py) com o acabamento da skin.
## Cada arma tem 5 zonas (materiais body/accent/metal/grip/glow) e os pontos muzzle, grip_r, grip_l, eject.

const ZONES := ["body", "accent", "metal", "grip", "glow", "tile", "trim"]   # "tile": azulejos; "trim": molduras em relevo (modelos de skin próprios)
const PATTERNS := {"solid": 0, "bands": 1, "metal": 2, "veins": 3, "carbon": 4, "organic": 5, "noir": 6}
## acabamentos com shader próprio (o padrão "ceramic" usa skin_ceramic: vidrado, azulejos, montar e faixa de luz)
const SHADERS := {"ceramic": "res://assets/shaders/skin_ceramic.gdshader"}
## acabamento de origem: cinzento médio com peças claras (lê-se bem na mão e ao longe; o preto quase puro de antes
## parecia um bloco escuro sem forma)
const STANDARD := {"pattern": "solid", "body": "#4d535b", "accent": "#aeb4ba", "metal": "#6b7077", "grip": "#24262a",
	"glow": "#9fb3c8", "glow2": "#9fb3c8", "metallic": 0.3, "rough": 0.5, "emit": 0.12, "anim": 0.0}

static var _scenes := {}
static var _mats := {}
static var _shader: Shader
static var _shaders := {}

static func finish_of(skin_id: String) -> Dictionary:
	if skin_id == "" or not skin_id.contains(":"): return STANDARD
	var c: Dictionary = Data.collections.get(skin_id.split(":")[0], {})
	return c.get("finish", STANDARD) if not c.is_empty() else STANDARD

## forma da faca de uma skin (coleções com "knife": butterfly / karambit); "" = faca tática de origem
static func knife_form(skin_id: String) -> String:
	if skin_id == "" or not skin_id.contains(":"): return ""
	return str(Data.collections.get(skin_id.split(":")[0], {}).get("knife", ""))

## ficheiro do modelo: a faca muda de forma com a skin; as armas só nas coleções com modelo próprio ("models")
static func model_key(key: String, skin_id := "") -> String:
	if skin_id.contains(":"):
		var m: Dictionary = Data.collections.get(skin_id.split(":")[0], {}).get("models", {})
		if m.has(key): return str(m[key])
	if key == "edge":
		var f := knife_form(skin_id)
		if f != "": return "knife_" + f
	return key

static func tracer_color(skin_id: String) -> Color:
	if skin_id == "" or not skin_id.contains(":"): return Color(1.0, 0.93, 0.75)
	var c: Dictionary = Data.collections.get(skin_id.split(":")[0], {})
	return Color(c.get("tracer", "#fff0c0"))

static func material(skin_id: String, zone: int) -> ShaderMaterial:
	var key := "%s|%d" % [skin_id, zone]
	if _mats.has(key): return _mats[key]
	if _shader == null: _shader = load("res://assets/shaders/skin.gdshader")
	var f := finish_of(skin_id)
	var m := ShaderMaterial.new()
	var pat := str(f.get("pattern", "solid"))
	if SHADERS.has(pat):
		if not _shaders.has(pat): _shaders[pat] = load(SHADERS[pat])
		m.shader = _shaders[pat]
		m.set_shader_parameter("zone", zone)
		for k in ["body", "accent", "metal", "grip", "glow", "glow2"]:
			m.set_shader_parameter(k, Color(f.get(k, STANDARD[k])))
		m.set_shader_parameter("emit", float(f.get("emit", 1.0)))
		m.set_shader_parameter("anim", float(f.get("anim", 1.0)))
		m.set_shader_parameter("tile_size", float(f.get("tile", 0.034)))
		m.set_shader_parameter("dip", float(f.get("dip", -9.0)))
		if f.has("tex"): m.set_shader_parameter("tex_a", load("res://assets/skins/%s.png" % f.tex))
		if f.has("tex2"): m.set_shader_parameter("tex_b", load("res://assets/skins/%s.png" % f.tex2))
		_mats[key] = m
		return m
	if zone == 5: zone = 0   # azulejos num acabamento normal: pintam-se como o corpo
	if zone == 6: zone = 1   # molduras num acabamento normal: cor de detalhe
	m.shader = _shader
	m.set_shader_parameter("zone", zone)
	m.set_shader_parameter("pattern", PATTERNS.get(f.get("pattern", "solid"), 0))
	for k in ["body", "accent", "metal", "grip", "glow", "glow2"]:
		m.set_shader_parameter(k, Color(f.get(k, STANDARD[k])))
	m.set_shader_parameter("metallic_v", float(f.get("metallic", 0.4)))
	m.set_shader_parameter("rough_v", float(f.get("rough", 0.4)))
	m.set_shader_parameter("emit", float(f.get("emit", 0.0)))
	m.set_shader_parameter("anim", float(f.get("anim", 0.0)))
	if f.has("tex"):
		m.set_shader_parameter("tex_a", load("res://assets/skins/%s.jpg" % f.tex))
		m.set_shader_parameter("tex_b", load("res://assets/skins/%s.jpg" % f.get("tex2", f.tex)))
		m.set_shader_parameter("tscale", float(f.get("tscale", 4.0)))
		m.set_shader_parameter("vein_cut", float(f.get("cut", 0.62)))
	_mats[key] = m
	return m

## Instancia a arma com a skin. Devolve um Node3D com metadados: muzzle, grip_r, grip_l, eject, mag (nós).
static func make(key: String, skin_id := "") -> Node3D:
	var mk := model_key(key, skin_id)
	if not _scenes.has(mk):
		var path := "res://assets/weapons/%s.glb" % mk
		_scenes[mk] = load(path) if ResourceLoader.exists(path) else null
	var ps: PackedScene = _scenes[mk]
	if ps == null: return Node3D.new()
	var n: Node3D = ps.instantiate()
	n.name = key
	apply_skin(n, skin_id, mk)
	n.set_meta("form", mk)
	for p in ["muzzle", "grip_r", "grip_l", "eject", "scope", "mag", "gun", "safe", "assy", "bite", "ring_c", "slide", "bolt", "trigger", "cyl", "slide_end", "bolt_end"]:
		var c := n.find_child(p, true, false)
		if c: n.set_meta(p, c)
	return n

static func apply_skin(n: Node, skin_id: String, mk := "") -> void:
	if mk == "": mk = str(n.get_meta("form", ""))
	var bk := baked_material(skin_id, mk)
	for mi in n.find_children("*", "MeshInstance3D", true, false):
		var mesh: Mesh = mi.mesh
		if bk != null:   # modelo com texturas próprias: um só material para todas as superfícies
			for s in mesh.get_surface_count(): mi.set_surface_override_material(s, bk)
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			continue
		for s in mesh.get_surface_count():
			var mat := mesh.surface_get_material(s)
			var nm := mat.resource_name if mat else ""
			var z := ZONES.find(nm)
			if z < 0: z = 0
			mi.set_surface_override_material(s, material_on(skin_id, z, mk))
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF

## Acabamento cozido (coleção com "baked": true no finish): material único com albedo/ORM/normal do modelo
## (assets/weapons/<modelo>_a.png, _orm.png, _n.png), ou null se a skin/modelo não tiver.
## Armas de ORIGEM feitas no Meshy (tools/meshy_weapon_bake.py): sem skin, o modelo de origem usa as suas próprias
## texturas cozidas, sem luz própria. Com uma skin, o modelo de origem fica com o shader de zonas da skin (as texturas
## cozidas de uma coleção são só as dos modelos próprios dela, em "models").
const DEFAULT_BAKED := {"baked": true, "glow": "#000000", "glow2": "#000000", "emit": 0.0, "anim": 0.0, "cc": 0.0, "rough_k": 1.45}
static func baked_material(skin_id: String, mk: String) -> ShaderMaterial:
	if mk == "": return null
	var f := finish_of(skin_id)
	if not skin_id.contains(":"): f = DEFAULT_BAKED
	elif Data.weapon_by_key.has(mk): return null
	if not bool(f.get("baked", false)): return null
	var key := "%s|baked|%s" % [skin_id, mk]
	if _mats.has(key): return _mats[key]
	var pa := "res://assets/weapons/%s_a.png" % mk
	if not ResourceLoader.exists(pa): return null
	var m := ShaderMaterial.new()
	m.shader = load("res://assets/shaders/skin_baked.gdshader")
	m.set_shader_parameter("alb", load(pa))
	m.set_shader_parameter("orm", load("res://assets/weapons/%s_orm.png" % mk))
	m.set_shader_parameter("nrm", load("res://assets/weapons/%s_n.png" % mk))
	for k in ["glow", "glow2"]: m.set_shader_parameter(k, Color(f.get(k, STANDARD[k])))
	m.set_shader_parameter("emit", float(f.get("emit", 1.0)))
	m.set_shader_parameter("anim", float(f.get("anim", 1.0)))
	m.set_shader_parameter("cc_k", float(f.get("cc", 1.0)))
	m.set_shader_parameter("rough_k", float(f.get("rough_k", 1.0)))
	_mats[key] = m
	return m

## Material da zona para um modelo concreto: com o mapa de normais cozido desse modelo (tools/weapons_smooth.py),
## se existir. Um material por skin, zona e modelo (os mapas são de cada modelo).
static var _nmaps := {}
static func material_on(skin_id: String, zone: int, mk: String) -> Material:
	var base := material(skin_id, zone)
	if mk == "": return base
	if not _nmaps.has(mk):
		var p := "res://assets/weapons/%s_n.png" % mk
		_nmaps[mk] = load(p) if ResourceLoader.exists(p) else null
	if _nmaps[mk] == null or not (base is ShaderMaterial): return base
	var key := "%s|%d|%s" % [skin_id, zone, mk]
	if not _mats.has(key):
		var m: ShaderMaterial = (base as ShaderMaterial).duplicate()
		m.set_shader_parameter("nmap", _nmaps[mk])
		m.set_shader_parameter("nmap_k", 1.0)
		_mats[key] = m
	return _mats[key]

## Arma para a mão de uma personagem (terceira pessoa).
static func held(key: String) -> Node3D:
	var n := make(key)
	for mi in n.find_children("*", "MeshInstance3D", true, false): mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
	return n
