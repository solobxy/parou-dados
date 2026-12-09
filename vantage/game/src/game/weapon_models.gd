class_name WeaponModels
extends RefCounted
## Modelos das armas (assets/weapons/<key>.glb, feitos por tools/weapons_build.py) com o acabamento da skin.
## Cada arma tem 5 zonas (materiais body/accent/metal/grip/glow) e os pontos muzzle, grip_r, grip_l, eject.

const ZONES := ["body", "accent", "metal", "grip", "glow", "tile", "trim"]   # "tile" e "trim": zonas extra de modelos de skin próprios
const PATTERNS := {"solid": 0, "bands": 1, "metal": 2, "veins": 3, "carbon": 4, "organic": 5, "noir": 6}
## acabamento de origem: cinzento médio com peças claras (lê-se bem na mão e ao longe; o preto quase puro de antes
## parecia um bloco escuro sem forma)
const STANDARD := {"pattern": "solid", "body": "#4d535b", "accent": "#aeb4ba", "metal": "#6b7077", "grip": "#24262a",
	"glow": "#9fb3c8", "glow2": "#9fb3c8", "metallic": 0.3, "rough": 0.5, "emit": 0.12, "anim": 0.0}

static var _scenes := {}
static var _mats := {}
static var _shader: Shader

## Uma skin que já não existe nos dados (v25.1 tirou quase todas) conta como sem skin: aspeto de origem, nunca um acabamento a meio.
## Uma variante de cor que já não existe volta à variante de origem da skin.
static func norm(skin_id: String) -> String:
	if skin_id == "": return ""
	if Data.skin_valid(skin_id): return skin_id
	var b := Data.skin_base(skin_id)
	return b if b != skin_id and Data.skin_valid(b) else ""

## acabamento da skin; com variante de cor, as cores de brilho da variante e a própria variante em "variant".
## lv = nível da skin (como no Valorant): abaixo do nível do brilho ("glow", o 2) as luzes do modelo ficam apagadas.
static func finish_of(skin_id: String, lv := 99) -> Dictionary:
	skin_id = norm(skin_id)
	if skin_id == "": return STANDARD
	var c: Dictionary = Data.collections.get(skin_id.split(":")[0], {})
	if c.is_empty(): return STANDARD
	var f: Dictionary = c.get("finish", STANDARD)
	var v := Data.skin_variant(skin_id)
	if not v.is_empty():
		f = f.duplicate()
		for k in ["glow", "glow2", "emit"]: if v.has(k): f[k] = v[k]
		if not v.has("glow2") and v.has("glow"): f["glow2"] = v.glow
		f["variant"] = v
	if dim(skin_id, lv):
		# nível 1: o mesmo modelo e acabamento, sem luz própria (as tiras de luz ficam escuras, da cor apagada)
		f = f.duplicate()
		for k in ["glow", "glow2"]: f[k] = "#" + Color(str(f.get(k, STANDARD[k]))).darkened(0.8).to_html(false)
		f["emit"] = 0.0; f["anim"] = 0.0
		f["dim"] = true
	return f

## a skin está num nível sem brilho? (só as skins com efeitos, Premium+, têm níveis)
static func dim(skin_id: String, lv: int) -> bool:
	if skin_id == "" or lv >= Data.fx_level("glow"): return false
	return Data.skin_has_fx(skin_id.split(":")[0])

## chave das caches de materiais: a mesma skin no nível sem brilho tem materiais à parte
static func _lk(skin_id: String, lv: int) -> String:
	return skin_id + ("|d" if dim(skin_id, lv) else "")

## parâmetros da troca de cor de uma variante (os mesmos no shader cozido e nas cores das zonas)
static func _chroma_params(v: Dictionary) -> Dictionary:
	var t := Color(str(v.get("tint", "#ffffff")))
	return {"k": 1.0 if v.has("tint") else 0.0, "h": t.h, "from": Color(str(v.from)).h if v.has("from") else -1.0,
		"w": float(v.get("hue_w", 0.12)), "sat": float(v.get("sat", 1.0)), "val": float(v.get("val", 1.0)),
		"wash": Color(str(v.get("wash", "#808080"))), "wash_k": float(v.get("wash_k", 0.85 if v.has("wash") else 0.0)), "nval": float(v.get("nval", 1.0))}

## a mesma conta do shader (skin_baked.gdshader, chroma) para uma cor só: zonas de modelos sem texturas cozidas
static func recolor(c: Color, v: Dictionary) -> Color:
	if v.is_empty(): return c
	var p := _chroma_params(v)
	var colored := smoothstep(0.12, 0.32, c.s) * smoothstep(0.03, 0.10, c.v)
	if float(p.from) >= 0.0:
		var d := absf(fposmod(c.h - float(p.from) + 0.5, 1.0) - 0.5)
		colored *= 1.0 - smoothstep(float(p.w) * 0.5, float(p.w), d)
	var nc := Color.from_hsv(float(p.h), clampf(c.s * float(p.sat), 0.0, 1.0), clampf(c.v * float(p.val), 0.0, 1.0))
	var out := c.lerp(nc, colored * float(p.k))
	var nv := lerpf(1.0, float(p.nval), 1.0 - colored)
	out = Color(out.r * nv, out.g * nv, out.b * nv)
	var w: Color = p.wash
	var ov := Color(_ov(out.r, w.r), _ov(out.g, w.g), _ov(out.b, w.b))
	return out.lerp(ov, float(p.wash_k) * (1.0 - colored))

static func _ov(b: float, o: float) -> float:
	return 2.0 * b * o if b < 0.5 else 1.0 - 2.0 * (1.0 - b) * (1.0 - o)

## forma da faca de uma skin (coleções com "knife": butterfly / karambit); "" = faca tática de origem
static func knife_form(skin_id: String) -> String:
	skin_id = norm(skin_id)
	if skin_id == "": return ""
	return str(Data.collections.get(skin_id.split(":")[0], {}).get("knife", ""))

## ficheiro do modelo: a faca muda de forma com a skin; as armas só nas coleções com modelo próprio ("models")
static func model_key(key: String, skin_id := "") -> String:
	skin_id = norm(skin_id)
	if skin_id != "":
		var m: Dictionary = Data.collections.get(skin_id.split(":")[0], {}).get("models", {})
		if m.has(key): return str(m[key])
	if key == "edge":
		var f := knife_form(skin_id)
		if f != "": return "knife_" + f
	return key

static func tracer_color(skin_id: String, lv := 99) -> Color:
	skin_id = norm(skin_id)
	if skin_id == "" or (lv < Data.fx_level("tracer") and Data.skin_has_fx(skin_id.split(":")[0])): return Color(1.0, 0.93, 0.75)
	var v := Data.skin_variant(skin_id)
	if v.has("tracer"): return Color(str(v.tracer))
	if v.has("glow"): return Color(str(v.glow))
	var c: Dictionary = Data.collections.get(skin_id.split(":")[0], {})
	return Color(c.get("tracer", "#fff0c0"))

## cor do clarão da boca da skin (nível 2+, como o traçante); alfa 0 = clarão normal
static func flash_color(skin_id: String, lv := 99) -> Color:
	skin_id = norm(skin_id)
	if skin_id == "": return Color(0, 0, 0, 0)
	var col := skin_id.split(":")[0]
	if not Data.skin_fx_at(col, lv, "flash"): return Color(0, 0, 0, 0)
	var v := Data.skin_variant(skin_id)
	var c: Dictionary = Data.collections.get(col, {})
	var s := str(v.get("tracer", v.get("glow", c.get("flash", c.get("tracer", "")))))
	return Color(s) if s != "" else Color(0, 0, 0, 0)

static func material(skin_id: String, zone: int, lv := 99) -> ShaderMaterial:
	skin_id = norm(skin_id)
	var key := "%s|%d" % [_lk(skin_id, lv), zone]
	if _mats.has(key): return _mats[key]
	if _shader == null: _shader = load("res://assets/shaders/skin.gdshader")
	var f := finish_of(skin_id, lv)
	var m := ShaderMaterial.new()
	if zone == 5: zone = 0   # "tile" num acabamento normal: pinta-se como o corpo
	if zone == 6: zone = 1   # molduras num acabamento normal: cor de detalhe
	m.shader = _shader
	m.set_shader_parameter("zone", zone)
	m.set_shader_parameter("pattern", PATTERNS.get(f.get("pattern", "solid"), 0))
	var vv: Dictionary = f.get("variant", {})
	for k in ["body", "accent", "metal", "grip", "glow", "glow2"]:
		var cc := Color(f.get(k, STANDARD[k]))
		if not k.begins_with("glow"): cc = recolor(cc, vv)
		m.set_shader_parameter(k, cc)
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

## Instancia a arma com a skin (no nível lv: abaixo do 2 sem luzes). Devolve um Node3D com metadados: muzzle, grip_r, grip_l, eject, mag (nós).
static func make(key: String, skin_id := "", lv := 99) -> Node3D:
	skin_id = norm(skin_id)
	var mk := model_key(key, skin_id)
	if not _scenes.has(mk):
		var path := "res://assets/weapons/%s.glb" % mk
		_scenes[mk] = load(path) if ResourceLoader.exists(path) else null
	var ps: PackedScene = _scenes[mk]
	if ps == null: return Node3D.new()
	var n: Node3D = ps.instantiate()
	n.name = key
	apply_skin(n, skin_id, mk, lv)
	n.set_meta("form", mk)
	for p in ["muzzle", "grip_r", "grip_l", "eject", "scope", "mag", "gun", "safe", "assy", "bite", "ring_c", "slide", "bolt", "trigger", "cyl", "slide_end", "bolt_end"]:
		var c := n.find_child(p, true, false)
		if c: n.set_meta(p, c)
	return n

static func apply_skin(n: Node, skin_id: String, mk := "", lv := 99) -> void:
	skin_id = norm(skin_id)
	if mk == "": mk = str(n.get_meta("form", ""))
	var bk := baked_material(skin_id, mk, lv)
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
			mi.set_surface_override_material(s, material_on(skin_id, z, mk, lv))
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF

## Acabamento cozido (coleção com "baked": true no finish): material único com albedo/ORM/normal do modelo
## (assets/weapons/<modelo>_a.png, _orm.png, _n.png), ou null se a skin/modelo não tiver.
## Armas de ORIGEM feitas no Meshy (tools/meshy_weapon_bake.py): sem skin, o modelo de origem usa as suas próprias
## texturas cozidas, sem luz própria. Com uma skin, o modelo de origem fica com o shader de zonas da skin (as texturas
## cozidas de uma coleção são só as dos modelos próprios dela, em "models").
const DEFAULT_BAKED := {"baked": true, "glow": "#000000", "glow2": "#000000", "emit": 0.0, "anim": 0.0, "cc": 0.0, "rough_k": 1.45}
static func baked_material(skin_id: String, mk: String, lv := 99) -> ShaderMaterial:
	if mk == "": return null
	skin_id = norm(skin_id)
	var f := finish_of(skin_id, lv)
	if skin_id == "": f = DEFAULT_BAKED
	elif Data.weapon_by_key.has(mk): return null
	if not bool(f.get("baked", false)): return null
	var key := "%s|baked|%s" % [_lk(skin_id, lv), mk]
	if _mats.has(key): return _mats[key]
	var pa := "res://assets/weapons/%s_a.png" % mk
	if not ResourceLoader.exists(pa): return null
	var m := ShaderMaterial.new()
	m.shader = load("res://assets/shaders/skin_baked.gdshader")
	m.set_shader_parameter("alb", load(pa))
	m.set_shader_parameter("orm", load("res://assets/weapons/%s_orm.png" % mk))
	m.set_shader_parameter("nrm", load("res://assets/weapons/%s_n.png" % mk))
	for k in ["glow", "glow2"]: m.set_shader_parameter(k, Color(f.get(k, STANDARD[k])) if not f.has("dim") else Color.BLACK)
	m.set_shader_parameter("emit", float(f.get("emit", 1.0)))
	m.set_shader_parameter("anim", float(f.get("anim", 1.0)))
	m.set_shader_parameter("cc_k", float(f.get("cc", 1.0)))
	m.set_shader_parameter("rough_k", float(f.get("rough_k", 1.0)))
	if f.has("variant"):
		var p := _chroma_params(f.variant)
		m.set_shader_parameter("tint_k", p.k); m.set_shader_parameter("tint_h", p.h)
		m.set_shader_parameter("from_h", p.from); m.set_shader_parameter("hue_w", p.w)
		m.set_shader_parameter("t_sat", p.sat); m.set_shader_parameter("t_val", p.val)
		var wc: Color = p.wash
		m.set_shader_parameter("wash", Vector3(wc.r, wc.g, wc.b)); m.set_shader_parameter("wash_k", p.wash_k); m.set_shader_parameter("n_val", p.nval)
	_mats[key] = m
	return m

## Material da zona para um modelo concreto: com o mapa de normais cozido desse modelo (tools/weapons_smooth.py),
## se existir. Um material por skin, zona e modelo (os mapas são de cada modelo).
static var _nmaps := {}
static func material_on(skin_id: String, zone: int, mk: String, lv := 99) -> Material:
	skin_id = norm(skin_id)
	var base := material(skin_id, zone, lv)
	if mk == "": return base
	if not _nmaps.has(mk):
		var p := "res://assets/weapons/%s_n.png" % mk
		_nmaps[mk] = load(p) if ResourceLoader.exists(p) else null
	if _nmaps[mk] == null or not (base is ShaderMaterial): return base
	var key := "%s|%d|%s" % [_lk(skin_id, lv), zone, mk]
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
