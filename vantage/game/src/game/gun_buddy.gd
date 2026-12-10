class_name GunBuddy
extends Node3D
## Gun buddy (como no Valorant): um berloque pendurado no lado esquerdo da arma, com uma corrente curta, a balançar
## com uma mola simples quando a arma se mexe (andar, virar, disparar, recarregar).
## Modelos low-poly feitos aqui (primitivas do Godot), arte própria do TURF. O ponto onde se prende vem de
## data/buddy_points.json (medido na malha de cada modelo de arma por --dev=buddypoints).
## Uso: GunBuddy.attach(arma, "dog_tag", fp) — fp = arma da 1.ª pessoa (camada 2, sem sombra).

const CHAIN := 0.030        # comprimento da corrente até ao topo do berloque (m, à escala da arma)
# Física: pêndulo esférico amortecido, com a direção da corrente no espaço do mundo (a gravidade puxa sempre para baixo,
# esteja a arma como estiver). A inércia vem da aceleração da argola no mundo, filtrada e limitada: o balanço da arma,
# a viragem da câmara e o coice dos tiros empurram-na, mas os saltos de um frame (o viewmodel recolocado, frames lentos)
# não a fazem esvoaçar. Os números são «físicos» (não dependem da escala da arma da 1.ª pessoa) e o passo é fixo.
const LP := 0.11            # comprimento equivalente do pêndulo (m): período ~0,67 s, balança devagar como as do Valorant
const GRAV := 9.8
const DAMP := 3.6           # amortecimento da velocidade angular (1/s): ~2 balanços visíveis e para
const INERTIA := 0.45       # quanto da aceleração da argola chega ao berloque
const ACC_MAX := 14.0       # aceleração máxima considerada (m/s²): tiros e viragens bruscas não a atiram por cima da arma
const ACC_TAU := 0.05       # filtro da aceleração (s)
const W_MAX := 9.0          # velocidade angular máxima (rad/s)
const MAXA := 1.25          # ângulo máximo em relação à vertical da arma (rad): nunca dá a volta por cima
const SUB := 1.0 / 120.0    # passo da física

var id := ""
var fp := false
var size := 1.0             # tamanho (as do Valorant são maiores do que seriam a sério: lêem-se na 1.ª pessoa)
var swing: Node3D           # roda à volta do ponto de prisão (a corrente e o berloque)
var _n := Vector3.DOWN      # direção da corrente (mundo, unitária)
var _w := Vector3.ZERO      # velocidade da ponta unitária (mundo, tangente a _n)
var _pa := Vector3.ZERO     # argola no frame anterior (mundo)
var _va := Vector3.ZERO     # velocidade filtrada da argola
var _acc := Vector3.ZERO    # aceleração filtrada da argola
var _init_done := false
var dbg_ang := 0.0          # (testes) ângulo à vertical do mundo e velocidade angular deste frame
var dbg_w := 0.0
var kick := Vector3.ZERO    # empurrão a aplicar no próximo frame (pré-visualização: ao equipar)

static var _mats := {}

## prende a buddy `bid` à arma `gun` (modelo de WeaponModels.make); tira a que lá estiver. Devolve o nó (ou null).
static func attach(gun: Node3D, bid: String, first_person := false) -> GunBuddy:
	if gun == null: return null
	for c in gun.get_children(): if c is GunBuddy: c.queue_free()
	if bid == "" or Cosmetics.buddy(bid).is_empty(): return null
	var form := str(gun.get_meta("form", gun.name))
	var at = Cosmetics.buddy_point(form)
	if at == null: at = _fallback_point(gun)
	var b := GunBuddy.new()
	b.id = bid; b.fp = first_person
	b.size = 1.6 if first_person else 1.35
	b.name = "buddy"
	gun.add_child(b)
	b.position = at
	return b

## sem ponto medido (modelo novo): lado esquerdo da caixa da arma, um pouco à frente do meio
static func _fallback_point(gun: Node3D) -> Vector3:
	var bb := AABB(); var first := true
	for mi in gun.find_children("*", "MeshInstance3D", true, false):
		var a: AABB = (mi as MeshInstance3D).transform * (mi as MeshInstance3D).get_aabb()
		bb = a if first else bb.merge(a); first = false
	return Vector3(bb.position.x - 0.003, bb.position.y + bb.size.y * 0.55, bb.get_center().z + bb.size.z * 0.08)

func _ready() -> void:
	# argola presa à arma
	var ring := _mi(_torus(0.0035, 0.0055), _mat("steel"), Vector3.ZERO, Vector3(0, 0, 90), Vector3.ONE * size)
	add_child(ring)
	swing = Node3D.new()
	add_child(swing)
	_links(swing)
	var charm := build(id)
	charm.position = Vector3(0, -CHAIN, 0)
	swing.add_child(charm)
	for mi in find_children("*", "GeometryInstance3D", true, false):
		(mi as GeometryInstance3D).cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		if fp: (mi as VisualInstance3D).layers = 2

func _process(d: float) -> void:
	if swing == null or not is_inside_tree(): return
	var gb := global_basis
	var a := global_position
	if d <= 0.0: return
	if not _init_done or a.distance_to(_pa) > 2.0:
		# primeiro frame ou teletransporte (renascer, trocar de arma): começa parada a pender
		_init_done = true
		_pa = a; _va = Vector3.ZERO; _acc = Vector3.ZERO
		_n = Vector3.DOWN; _w = Vector3.ZERO
	d = minf(d, 0.1)   # um frame muito lento não vira um empurrão enorme
	# velocidade e aceleração da argola no mundo, filtradas (o ruído de frame a frame não chega ao berloque)
	var va_raw := (a - _pa) / d
	var va_prev := _va
	_va = _va.lerp(va_raw, 1.0 - exp(-d / 0.03))
	var acc_raw := (_va - va_prev) / d
	_acc = _acc.lerp(acc_raw, 1.0 - exp(-d / ACC_TAU))
	if _acc.length() > ACC_MAX: _acc = _acc.normalized() * ACC_MAX
	_pa = a
	# campo efetivo: gravidade menos a aceleração da argola (referencial da argola)
	var f := Vector3(0, -GRAV, 0) - _acc * INERTIA
	if kick != Vector3.ZERO:
		_w += kick * 6.0; kick = Vector3.ZERO
	var n := clampi(ceili(d / SUB), 1, 12)
	var h := d / n
	for k in n:
		var ft := f - _n * f.dot(_n)
		_w += ft / LP * h
		_w *= exp(-DAMP * h)
		_w -= _n * _w.dot(_n)
		if _w.length() > W_MAX: _w = _w.normalized() * W_MAX
		_n = (_n + _w * h).normalized()
	# limites no espaço da arma (a escala da 1.ª pessoa não é igual nos 3 eixos: a direção passa pela base certa)
	var inv := gb.inverse()
	var dl := (inv * _n).normalized()
	var hit := false
	# nunca entra na arma: fica do lado esquerdo (x < 0 no espaço da arma)
	if dl.x > -0.06:
		dl.x = -0.06; dl = dl.normalized(); hit = true
	var ang := dl.angle_to(Vector3.DOWN)
	if ang > MAXA:
		var ax := Vector3.DOWN.cross(dl)
		dl = Vector3.DOWN.rotated(ax.normalized(), MAXA) if ax.length_squared() > 1e-8 else Vector3.DOWN
		hit = true
	if hit:
		var nn := (gb * dl).normalized()
		# bate na arma (ou no limite): fica encostada e perde a velocidade que a levava para lá
		var push := nn - _n
		_n = nn
		_w -= _n * _w.dot(_n)
		if push.length_squared() > 1e-10 and _w.dot(push) < 0.0: _w -= push.normalized() * _w.dot(push.normalized())
		_w *= 0.7
	dbg_ang = _n.angle_to(Vector3.DOWN)
	dbg_w = _w.length()
	var y := -dl
	var z := Vector3(-1, 0, 0)          # a cara do berloque para o lado esquerdo da arma
	var x := y.cross(z)
	if x.length_squared() < 1e-6: x = Vector3(0, 0, 1)
	x = x.normalized()
	z = x.cross(y).normalized()
	swing.basis = Basis(x, y, z).scaled(Vector3.ONE * size)

## empurrão (pré-visualização ao equipar, e para testes)
func nudge(v: Vector3) -> void:
	kick += v

# ==================================================================== modelos
static func _mat(k: String) -> StandardMaterial3D:
	if _mats.has(k): return _mats[k]
	var m := StandardMaterial3D.new()
	var spec: Array = {
		"steel": [Color("c9ced6"), 0.9, 0.28], "dark": [Color("2b2e35"), 0.6, 0.35], "ink": [Color("15171c"), 0.2, 0.5],
		"mint": [Color("7cffd8"), 0.1, 0.4], "red": [Color("ff4655"), 0.1, 0.4], "white": [Color("f4f2ec"), 0.0, 0.45],
		"bronze": [Color("b4783a"), 0.85, 0.32], "gold": [Color("e7b54a"), 0.9, 0.25], "wood": [Color("6b4426"), 0.0, 0.7],
		"amber": [Color("f0a020"), 0.0, 0.25], "cork": [Color("b08a5a"), 0.0, 0.8], "pink": [Color("ff4fa3"), 0.1, 0.35],
		"cream": [Color("ece3c8"), 0.0, 0.5], "black": [Color("1d1f24"), 0.3, 0.18], "brown": [Color("4a2f1a"), 0.1, 0.6],
	}.get(k, [Color.WHITE, 0.0, 0.5])
	m.albedo_color = spec[0]; m.metallic = spec[1]; m.roughness = spec[2]
	match k:
		"glass":
			m.albedo_color = Color(0.85, 0.95, 1.0, 0.28); m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
			m.metallic = 0.0; m.roughness = 0.05; m.cull_mode = BaseMaterial3D.CULL_DISABLED
		"honey":
			m.albedo_color = Color("f2a516"); m.emission_enabled = true; m.emission = Color("ff9a10"); m.emission_energy_multiplier = 0.35; m.roughness = 0.15
		"toxic":
			m.albedo_color = Color("5fd17a"); m.emission_enabled = true; m.emission = Color("5fd17a"); m.emission_energy_multiplier = 1.4
		"glow_red":
			m.albedo_color = Color("ff3044"); m.emission_enabled = true; m.emission = Color("ff3044"); m.emission_energy_multiplier = 2.2
		"lamp":
			m.albedo_color = Color("fff1b0"); m.emission_enabled = true; m.emission = Color("ffd75a"); m.emission_energy_multiplier = 2.6
		"spark":
			m.albedo_color = Color("ffe27a"); m.emission_enabled = true; m.emission = Color("ffcf3a"); m.emission_energy_multiplier = 3.0
			m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_mats[k] = m
	return m

static func _mi(mesh: Mesh, mat: Material, pos := Vector3.ZERO, rot := Vector3.ZERO, sc := Vector3.ONE) -> MeshInstance3D:
	var m := MeshInstance3D.new()
	m.mesh = mesh
	m.material_override = mat
	m.position = pos
	m.rotation_degrees = rot
	m.scale = sc
	return m

static func _box(x: float, y: float, z: float) -> BoxMesh:
	var b := BoxMesh.new(); b.size = Vector3(x, y, z); return b
static func _cyl(rt: float, rb: float, h: float, seg := 12) -> CylinderMesh:
	var c := CylinderMesh.new(); c.top_radius = rt; c.bottom_radius = rb; c.height = h; c.radial_segments = seg; c.rings = 1; return c
static func _sph(r: float, seg := 12, rings := 7) -> SphereMesh:
	var s := SphereMesh.new(); s.radius = r; s.height = r * 2.0; s.radial_segments = seg; s.rings = rings; return s
static func _torus(ri: float, ro: float, rings := 14, seg := 6) -> TorusMesh:
	var t := TorusMesh.new(); t.inner_radius = ri; t.outer_radius = ro; t.rings = rings; t.ring_segments = seg; return t
## cilindro de a até b (no plano XY do berloque), raio r
static func _seg(a: Vector2, b: Vector2, r: float, mat: Material) -> MeshInstance3D:
	var d := b - a
	var m := _mi(_cyl(r, r, d.length(), 8), mat, Vector3((a.x + b.x) / 2.0, (a.y + b.y) / 2.0, 0))
	m.rotation = Vector3(0, 0, atan2(-d.x, d.y))
	return m

## corrente: 3 elos ovais alternados (um de lado, o seguinte de frente), encaixados uns nos outros
static func _links(parent: Node3D) -> void:
	for i in 3:
		var side := i % 2 == 0
		var l := _mi(_torus(0.0021, 0.0034, 10, 5), _mat("steel"), Vector3(0, -0.0068 - i * 0.0074, 0),
			Vector3(0, 0, 90) if side else Vector3(90, 0, 0), Vector3(1.5, 1, 1) if side else Vector3(1, 1, 1.5))
		parent.add_child(l)

## berloque `bid`: origem no topo (onde a corrente prende), pendurado para -Y, cara para +Z; ~3,5 cm de altura
static func build(bid: String) -> Node3D:
	var n := Node3D.new()
	n.name = bid
	var add := func(m: MeshInstance3D): n.add_child(m)
	match bid:
		"dog_tag":
			# chapa de aço com a marca da casa (o T verde-água e o ponto vermelho) em relevo
			add.call(_mi(_torus(0.0016, 0.0028, 10, 5), _mat("steel"), Vector3(0, -0.004, 0), Vector3(90, 0, 0)))
			add.call(_mi(_box(0.022, 0.026, 0.0026), _mat("steel"), Vector3(0, -0.024, 0)))
			add.call(_mi(_cyl(0.011, 0.011, 0.0026, 16), _mat("steel"), Vector3(0, -0.037, 0), Vector3(90, 0, 0)))
			add.call(_mi(_cyl(0.011, 0.011, 0.0026, 16), _mat("steel"), Vector3(0, -0.011, 0), Vector3(90, 0, 0)))
			add.call(_mi(_box(0.013, 0.0032, 0.0012), _mat("mint"), Vector3(0, -0.017, 0.0016)))
			add.call(_mi(_box(0.0034, 0.013, 0.0012), _mat("mint"), Vector3(0, -0.0245, 0.0016)))
			add.call(_mi(_cyl(0.0022, 0.0022, 0.0012, 10), _mat("red"), Vector3(0, -0.036, 0.0016), Vector3(90, 0, 0)))
		"mini_spike":
			# espigão de bolso: corpo hexagonal escuro, faixa vermelha acesa, três pontas em cima
			add.call(_mi(_torus(0.0016, 0.0028, 10, 5), _mat("steel"), Vector3(0, -0.002, 0), Vector3(90, 0, 0)))
			add.call(_mi(_cyl(0.004, 0.006, 0.004, 6), _mat("dark"), Vector3(0, -0.006, 0)))
			add.call(_mi(_cyl(0.0105, 0.0105, 0.024, 6), _mat("dark"), Vector3(0, -0.020, 0)))
			add.call(_mi(_cyl(0.0108, 0.0108, 0.0045, 6), _mat("glow_red"), Vector3(0, -0.017, 0)))
			add.call(_mi(_cyl(0.008, 0.0105, 0.004, 6), _mat("steel"), Vector3(0, -0.034, 0)))
			for k in 3:
				var a := TAU * k / 3.0
				add.call(_mi(_cyl(0.0, 0.0022, 0.009, 6), _mat("steel"), Vector3(cos(a) * 0.0065, -0.0105, sin(a) * 0.0065), Vector3(0, 0, 0)))
			add.call(_mi(_sph(0.0032, 8, 4), _mat("glow_red"), Vector3(0, -0.020, 0.0095)))
		"snake_eyes":
			# dado vermelho com os dois uns virados para fora (e os outros pontos à volta)
			add.call(_mi(_torus(0.0016, 0.0028, 10, 5), _mat("steel"), Vector3(0, -0.002, 0), Vector3(90, 0, 0)))
			var cube := Node3D.new(); cube.position = Vector3(0, -0.019, 0); cube.rotation_degrees = Vector3(0, 0, 0)
			n.add_child(cube)
			cube.add_child(_mi(_box(0.024, 0.024, 0.024), _mat("red")))
			var pip := _cyl(0.0026, 0.0026, 0.0012, 10)
			var w := _mat("white")
			cube.add_child(_mi(pip, w, Vector3(0, 0, 0.0122), Vector3(90, 0, 0)))
			cube.add_child(_mi(pip, w, Vector3(0, 0, -0.0122), Vector3(90, 0, 0)))
			for p in [Vector2(-0.006, -0.006), Vector2(0.006, 0.006)]:
				cube.add_child(_mi(pip, w, Vector3(0.0122, p.x, p.y), Vector3(0, 0, 90)))
			for p in [Vector2(-0.006, -0.006), Vector2(0, 0), Vector2(0.006, 0.006)]:
				cube.add_child(_mi(pip, w, Vector3(-0.0122, p.x, p.y), Vector3(0, 0, 90)))
			for p in [Vector2(-0.006, -0.006), Vector2(0.006, 0.006), Vector2(-0.006, 0.006), Vector2(0.006, -0.006)]:
				cube.add_child(_mi(pip, w, Vector3(p.x, -0.0122, p.y)))
		"honey_jar":
			# frasco de mel com pano atado por cima (cordel vermelho), mel a brilhar e um rótulo hexagonal
			add.call(_mi(_torus(0.0016, 0.0028, 10, 5), _mat("steel"), Vector3(0, -0.002, 0), Vector3(90, 0, 0)))
			add.call(_mi(_cyl(0.0098, 0.0112, 0.0042, 14), _mat("cream"), Vector3(0, -0.0068, 0)))
			add.call(_mi(_torus(0.0086, 0.0099, 16, 5), _mat("red"), Vector3(0, -0.0095, 0)))
			add.call(_mi(_cyl(0.0088, 0.0088, 0.003, 14), _mat("glass"), Vector3(0, -0.0105, 0)))
			add.call(_mi(_cyl(0.0108, 0.0104, 0.021, 14), _mat("glass"), Vector3(0, -0.0225, 0)))
			add.call(_mi(_cyl(0.0098, 0.0094, 0.0175, 14), _mat("honey"), Vector3(0, -0.0245, 0)))
			add.call(_mi(_cyl(0.0058, 0.0058, 0.0012, 6), _mat("amber"), Vector3(0, -0.0225, 0.0106), Vector3(90, 0, 0)))
			add.call(_mi(_cyl(0.0040, 0.0040, 0.0014, 6), _mat("brown"), Vector3(0, -0.0225, 0.0110), Vector3(90, 0, 0)))
		"temple_bell":
			# sino de bronze com cordão vermelho e borla
			add.call(_mi(_torus(0.0016, 0.0028, 10, 5), _mat("bronze"), Vector3(0, -0.002, 0), Vector3(90, 0, 0)))
			add.call(_mi(_sph(0.0075, 12, 6), _mat("bronze"), Vector3(0, -0.009, 0), Vector3.ZERO, Vector3(1, 0.6, 1)))
			add.call(_mi(_cyl(0.0078, 0.0125, 0.017, 14), _mat("bronze"), Vector3(0, -0.0175, 0)))
			add.call(_mi(_torus(0.0115, 0.0145, 16, 6), _mat("bronze"), Vector3(0, -0.026, 0)))
			add.call(_mi(_torus(0.0082, 0.0098, 14, 5), _mat("gold"), Vector3(0, -0.0145, 0)))
			add.call(_mi(_sph(0.004, 8, 5), _mat("dark"), Vector3(0, -0.026, 0)))
			add.call(_mi(_cyl(0.0012, 0.0012, 0.012, 6), _mat("red"), Vector3(0, -0.032, 0)))
			add.call(_mi(_cyl(0.0015, 0.0042, 0.010, 8), _mat("red"), Vector3(0, -0.041, 0)))
		"lighthouse":
			# farolim às riscas, varanda, lanterna acesa e telhado vermelho
			add.call(_mi(_torus(0.0016, 0.0028, 10, 5), _mat("steel"), Vector3(0, -0.002, 0), Vector3(90, 0, 0)))
			add.call(_mi(_cyl(0.0, 0.0072, 0.006, 10), _mat("red"), Vector3(0, -0.006, 0)))
			add.call(_mi(_cyl(0.0052, 0.0052, 0.006, 10), _mat("lamp"), Vector3(0, -0.012, 0)))
			add.call(_mi(_cyl(0.0085, 0.0085, 0.0018, 12), _mat("dark"), Vector3(0, -0.0158, 0)))
			var ys := [-0.0205, -0.0275, -0.0345]
			for i in 3:
				var r0 := 0.0058 + i * 0.0016
				add.call(_mi(_cyl(r0, r0 + 0.0016, 0.0072, 12), _mat("red" if i % 2 == 0 else "white"), Vector3(0, ys[i], 0)))
			add.call(_mi(_cyl(0.0106, 0.0112, 0.003, 12), _mat("dark"), Vector3(0, -0.0396, 0)))
		"flask":
			# balão de laboratório com líquido verde aceso e rolha
			add.call(_mi(_torus(0.0016, 0.0028, 10, 5), _mat("steel"), Vector3(0, -0.002, 0), Vector3(90, 0, 0)))
			add.call(_mi(_cyl(0.0036, 0.0036, 0.005, 10), _mat("cork"), Vector3(0, -0.0065, 0)))
			add.call(_mi(_cyl(0.0034, 0.0038, 0.011, 10), _mat("glass"), Vector3(0, -0.013, 0)))
			add.call(_mi(_sph(0.0118, 14, 8), _mat("glass"), Vector3(0, -0.028, 0)))
			add.call(_mi(_sph(0.0104, 14, 8), _mat("toxic"), Vector3(0, -0.0305, 0), Vector3.ZERO, Vector3(1, 0.72, 1)))
			add.call(_mi(_sph(0.0018, 6, 4), _mat("toxic"), Vector3(0.002, -0.017, 0.001)))
		"cherry_bomb":
			# bomba redonda preta com faixa rosa e o rastilho sempre aceso
			add.call(_mi(_torus(0.0016, 0.0028, 10, 5), _mat("steel"), Vector3(0, -0.002, 0), Vector3(90, 0, 0)))
			add.call(_mi(_cyl(0.0045, 0.0052, 0.005, 10), _mat("dark"), Vector3(0, -0.0065, 0)))
			add.call(_mi(_sph(0.0125, 14, 8), _mat("black"), Vector3(0, -0.020, 0)))
			add.call(_mi(_torus(0.0118, 0.0134, 18, 6), _mat("pink"), Vector3(0, -0.020, 0), Vector3(90, 0, 0)))
			add.call(_mi(_cyl(0.0009, 0.0009, 0.008, 6), _mat("brown"), Vector3(0.006, -0.0045, 0.0), Vector3(0, 0, -50)))
			add.call(_mi(_sph(0.0026, 8, 4), _mat("spark"), Vector3(0.0095, -0.0015, 0.0)))
			add.call(_mi(_sph(0.0022, 8, 4), _mat("white"), Vector3(-0.004, -0.015, 0.0098)))
		"s1_buoy":
			# (passe, temporada 1) boia do porto: esfera vermelha com faixa branca, mastro curto com sino e quilha escura
			add.call(_mi(_torus(0.0016, 0.0028, 10, 5), _mat("steel"), Vector3(0, -0.002, 0), Vector3(90, 0, 0)))
			add.call(_mi(_sph(0.0030, 8, 5), _mat("bronze"), Vector3(0, -0.0062, 0), Vector3.ZERO, Vector3(1, 0.8, 1)))
			add.call(_mi(_cyl(0.0026, 0.0046, 0.0042, 10), _mat("bronze"), Vector3(0, -0.0088, 0)))
			add.call(_mi(_cyl(0.0012, 0.0012, 0.006, 6), _mat("dark"), Vector3(0, -0.0135, 0)))
			add.call(_mi(_sph(0.0118, 16, 9), _mat("red"), Vector3(0, -0.0255, 0)))
			add.call(_mi(_cyl(0.0121, 0.0121, 0.0062, 18), _mat("white"), Vector3(0, -0.0255, 0)))
			add.call(_mi(_torus(0.0112, 0.0126, 18, 5), _mat("dark"), Vector3(0, -0.0222, 0)))
			add.call(_mi(_cyl(0.0034, 0.0014, 0.0062, 8), _mat("dark"), Vector3(0, -0.0392, 0)))
		"s1_anchor":
			# (passe, temporada 1) âncora de aço com argola, cepo, braços em arco com patas e uma volta de corda
			var steel := _mat("steel")
			add.call(_mi(_torus(0.0022, 0.0036, 12, 5), steel, Vector3(0, -0.0045, 0), Vector3(90, 0, 0)))
			add.call(_mi(_cyl(0.0016, 0.0016, 0.030, 8), steel, Vector3(0, -0.0225, 0)))
			add.call(_mi(_cyl(0.0013, 0.0013, 0.019, 8), steel, Vector3(0, -0.0105, 0), Vector3(0, 0, 90)))
			for s in [-1.0, 1.0]:
				add.call(_mi(_sph(0.0019, 8, 5), steel, Vector3(s * 0.0095, -0.0105, 0)))
				# braço em arco (2 bocados: quase deitado junto à coroa, depois a subir) e a pata na ponta
				var p0 := Vector2(0, -0.0376)
				var p1 := Vector2(s * 0.0078, -0.0352)
				var p2 := Vector2(s * 0.0128, -0.0282)
				add.call(_seg(p0, p1, 0.0015, steel))
				add.call(_seg(p1, p2, 0.0014, steel))
				var fl := _seg(p2, p2 + (p2 - p1).normalized() * 0.0072, 0.0, steel)
				fl.mesh = _cyl(0.0, 0.0034, 0.0072, 3)
				fl.scale = Vector3(1, 1, 0.55)
				add.call(fl)
			add.call(_mi(_sph(0.0024, 8, 5), steel, Vector3(0, -0.0378, 0)))
			add.call(_mi(_torus(0.0019, 0.0033, 12, 5), _mat("cork"), Vector3(0, -0.019, 0), Vector3(14, 0, 8)))
			add.call(_mi(_torus(0.0019, 0.0033, 12, 5), _mat("cork"), Vector3(0, -0.0215, 0), Vector3(-12, 0, -6)))
		_:
			add.call(_mi(_sph(0.01), _mat("mint"), Vector3(0, -0.012, 0)))
	return n

## a buddy sozinha (argola, corrente e berloque), parada, para ícones e montras
static func showcase(bid: String) -> Node3D:
	var n := Node3D.new()
	n.add_child(_mi(_torus(0.0035, 0.0055), _mat("steel"), Vector3.ZERO, Vector3(0, 0, 90)))
	_links(n)
	var c := build(bid)
	c.position = Vector3(0, -CHAIN, 0)
	n.add_child(c)
	return n

## luz de estúdio (chave quente, recorte frio e céu para os reflexos dos metais) num SubViewport com mundo próprio
static func lights(vp: Node) -> void:
	var k := DirectionalLight3D.new(); k.rotation_degrees = Vector3(-30, 35, 0); k.light_energy = 1.6; vp.add_child(k)
	var r := DirectionalLight3D.new(); r.rotation_degrees = Vector3(-15, 200, 0); r.light_energy = 1.1; r.light_color = Color(0.65, 0.85, 1.0); vp.add_child(r)
	var env := WorldEnvironment.new()
	var e := Environment.new()
	e.background_mode = Environment.BG_CLEAR_COLOR
	e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	e.ambient_light_color = Color(0.55, 0.6, 0.7); e.ambient_light_energy = 0.75
	var sky := Sky.new(); var skm := ProceduralSkyMaterial.new()
	skm.sky_top_color = Color(0.55, 0.62, 0.75); skm.sky_horizon_color = Color(0.85, 0.85, 0.88)
	skm.ground_bottom_color = Color(0.18, 0.18, 0.2); skm.ground_horizon_color = Color(0.6, 0.6, 0.62)
	sky.sky_material = skm; e.sky = sky
	e.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	e.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	e.glow_enabled = true; e.glow_intensity = 0.4
	env.environment = e
	vp.add_child(env)

## 1.ª pessoa: segue a arma na mão (ViewArms.item) e põe-lhe a buddy de quem se está a ver (eu, ou o colega espectado).
## Fica como filho dos braços; o ViewArms não precisa de saber dela.
class Follow extends Node:
	var view                 # MatchView
	var _item: Node3D = null
	var _id := ""
	func _process(_d: float) -> void:
		if view == null or view.arms == null: return
		var arms = view.arms
		var item: Node3D = arms.item
		var pid: int = view._spec_shown if view._spec_shown >= 0 else view.me
		var want := str(view.buddies_of(pid).get(str(arms.shown), "")) if item != null else ""
		if item == _item and want == _id: return
		_item = item; _id = want
		if item != null and is_instance_valid(item): GunBuddy.attach(item, want, true)
