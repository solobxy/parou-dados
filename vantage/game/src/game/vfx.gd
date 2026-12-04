class_name Vfx
extends RefCounted
## Peças dos efeitos das habilidades e das skins, feitas com shaders (assets/shaders/vfx, ver CREDITS) e um ruído
## próprio (assets/fx/vfx_noise.png). Cada função devolve um nó pronto; as de um instante animam-se e apagam-se sozinhas.
## Pensado para telemóveis fracos: poucas camadas transparentes, sem textura de profundidade nem do ecrã.

const DIR := "res://assets/shaders/vfx/%s.gdshader"
static var _sh := {}
static var _noise: Texture2D
static var _quad: QuadMesh
static var _quad_up: QuadMesh
static var _quad2: QuadMesh
static var _sphere: SphereMesh
static var _sphere_lo: SphereMesh
static var _cyl: CylinderMesh

static func noise() -> Texture2D:
	if _noise == null: _noise = load("res://assets/fx/vfx_noise.png")
	return _noise

static func mat(name: String, params := {}) -> ShaderMaterial:
	if not _sh.has(name): _sh[name] = load(DIR % name)
	var m := ShaderMaterial.new()
	m.shader = _sh[name]
	m.set_shader_parameter("noise_tex", noise())
	for k in params: m.set_shader_parameter(k, params[k])
	return m

static func quad() -> QuadMesh:
	if _quad == null: _quad = QuadMesh.new(); _quad.size = Vector2(1, 1)
	return _quad

## quadrado de 2x2 (zonas no chão: a escala é o raio)
static func quad2() -> QuadMesh:
	if _quad2 == null: _quad2 = QuadMesh.new(); _quad2.size = Vector2(2, 2)
	return _quad2

## cartão com a base na origem (chamas)
static func quad_up() -> QuadMesh:
	if _quad_up == null: _quad_up = QuadMesh.new(); _quad_up.size = Vector2(1, 1); _quad_up.center_offset = Vector3(0, 0.5, 0)
	return _quad_up

static func sphere(lo := false) -> SphereMesh:
	if lo:
		if _sphere_lo == null: _sphere_lo = SphereMesh.new(); _sphere_lo.radial_segments = 16; _sphere_lo.rings = 8
		return _sphere_lo
	if _sphere == null: _sphere = SphereMesh.new(); _sphere.radial_segments = 32; _sphere.rings = 16
	return _sphere

static func cylinder() -> CylinderMesh:
	if _cyl == null:
		_cyl = CylinderMesh.new(); _cyl.top_radius = 1.0; _cyl.bottom_radius = 1.0; _cyl.height = 1.0
		_cyl.radial_segments = 16; _cyl.rings = 1; _cyl.cap_top = false; _cyl.cap_bottom = false
	return _cyl

static func mesh(m: Mesh, mt: Material, nm := "") -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	mi.mesh = m
	mi.material_override = mt
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	if nm != "": mi.name = nm
	return mi

# ------------------------------------------------------------------ peças que ficam
## zona no chão (disco de raio 1: escalar pelo raio). add = brilho (energia), senão tinta (líquidos, fumo).
static func ground(add: bool, p: Dictionary, nm := "disc") -> MeshInstance3D:
	var g := mesh(quad2(), mat("vfx_ground_add" if add else "vfx_ground_mix", p), nm)
	g.rotation_degrees.x = -90.0
	return g

## parede: duas camadas um pouco afastadas para ter volume
static func wall(fire: bool, p: Dictionary) -> Node3D:
	var root := Node3D.new(); root.name = "wall"
	for i in 2:
		var q := dict_merge(p, {"seed": float(i) * 3.7})
		var l := mesh(quad(), mat("vfx_wall_fire" if fire else "vfx_wall_gas", q), "l%d" % i)
		l.position.z = (float(i) - 0.5) * 0.35
		root.add_child(l)
	return root

## coloca a parede entre a e b, com altura h (nó criado por wall())
static func place_wall(w: Node3D, a: Vector3, b: Vector3, h: float) -> void:
	var d := b - a
	var L := maxf(d.length(), 0.05)
	w.global_position = (a + b) * 0.5 + Vector3(0, h * 0.5, 0)
	if d.length() > 0.01: w.look_at(w.global_position + d.cross(Vector3.UP), Vector3.UP)
	for c in w.get_children(): (c as Node3D).scale = Vector3(L, h, 1)

static func flame(p: Dictionary, nm := "") -> MeshInstance3D:
	return mesh(quad_up(), mat("vfx_flame", p), nm)

static func beam(color: Color, nm := "beam", glow := 2.0) -> MeshInstance3D:
	return mesh(cylinder(), mat("vfx_beam", {"color": color, "glow": glow}), nm)

## estica um feixe (cilindro de altura 1) de a até b com raio r
static func place_beam(b: Node3D, a: Vector3, e: Vector3, r: float) -> void:
	var d := e - a
	var L := maxf(d.length(), 0.01)
	var y := d / L
	var x := y.cross(Vector3.UP if absf(y.y) < 0.95 else Vector3.RIGHT).normalized()
	var z := x.cross(y)
	b.global_transform = Transform3D(Basis(x * r, y * L, z * r), (a + e) * 0.5)

static func shield(p: Dictionary, nm := "shield", lo := false) -> MeshInstance3D:
	return mesh(sphere(lo), mat("vfx_shield", p), nm)

static func dict_merge(a: Dictionary, b: Dictionary) -> Dictionary:
	var o := a.duplicate()
	for k in b: o[k] = b[k]
	return o

# ------------------------------------------------------------------ de um instante
static func _free_after(n: Node, t: float) -> void:
	n.get_tree().create_timer(t).timeout.connect(n.queue_free)

## explosão: bola de fogo que vira fumo, onda de choque, anel no chão e poeira
## pal: [quente, fogo, fumo]
static func explosion(parent: Node3D, at: Vector3, r: float, pal: Array, big := false) -> void:
	var root := Node3D.new(); parent.add_child(root); root.global_position = at
	var seed := randf() * 10.0
	var b := mesh(sphere(), mat("vfx_burst", {"col_hot": pal[0], "col_fire": pal[1], "col_smoke": pal[2], "seed": seed, "prog": 0.0}))
	root.add_child(b); b.position.y = r * 0.25; b.scale = Vector3.ONE * r * 0.15
	var tw := b.create_tween().set_parallel(true)
	tw.tween_property(b, "scale", Vector3.ONE * r * 0.62, 0.22).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_EXPO)
	tw.tween_property(b, "position:y", r * 0.55, 1.1).set_ease(Tween.EASE_OUT)
	tw.tween_method(func(v): (b.material_override as ShaderMaterial).set_shader_parameter("prog", v), 0.0, 1.0, 1.05 if big else 0.85).set_ease(Tween.EASE_IN).set_trans(Tween.TRANS_SINE)
	# onda de choque (casca que cresce e se desfaz)
	var sh := shield({"color": Color(pal[0], 0.9), "edge_power": 2.5, "edge": 1.6, "center": 0.0, "pattern": 0.3, "scan": 0.0, "erode": 0.0}, "wave", true)
	root.add_child(sh); sh.scale = Vector3.ONE * r * 0.2
	var tw2 := sh.create_tween().set_parallel(true)
	tw2.tween_property(sh, "scale", Vector3.ONE * r * 1.25, 0.35).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_CUBIC)
	tw2.tween_method(func(v): (sh.material_override as ShaderMaterial).set_shader_parameter("erode", v), 0.0, 1.0, 0.35)
	# anel no chão e marca queimada
	var g := ground(true, {"col_in": Color(pal[1], 1.0), "col_rim": pal[0], "inner": 0.0, "rim_w": 0.12, "glow": 1.6, "fade": 1.0})
	root.add_child(g); g.position.y = 0.06; g.scale = Vector3(r * 0.3, r * 0.3, 1)
	var tw3 := g.create_tween().set_parallel(true)
	tw3.tween_property(g, "scale", Vector3(r * 1.4, r * 1.4, 1), 0.4).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_CUBIC)
	tw3.tween_method(func(v): (g.material_override as ShaderMaterial).set_shader_parameter("fade", v), 1.0, 0.0, 0.45)
	# poeira/fumo que fica a subir (nasce quando o fogo começa a apagar)
	root.get_tree().create_timer(0.16).timeout.connect(func():
		if not is_instance_valid(root): return
		for k in (6 if big else 4):
			var a := k * TAU / (6.0 if big else 4.0) + randf() * 0.5
			puff(root, at + Vector3(cos(a) * r * 0.3, r * 0.25, sin(a) * r * 0.3), r * 0.6, pal[2].lightened(0.15), pal[2], 1.3 + randf() * 0.4, Vector3(cos(a) * 0.9, 1.3, sin(a) * 0.9)))
	_free_after(root, 2.0)

## nuvem curta (poeira, fumo)
static func puff(parent: Node3D, at: Vector3, size: float, c1: Color, c2: Color, life: float, vel := Vector3(0, 0.8, 0)) -> void:
	var q := mesh(quad(), mat("vfx_smoke_puff", {"color": Color(c1, 0.85), "color2": Color(c2, 0.85), "seed": randf() * 10.0, "prog": 0.0}))
	parent.add_child(q); q.global_position = at; q.scale = Vector3.ONE * size * 0.5
	var tw := q.create_tween().set_parallel(true)
	tw.tween_property(q, "scale", Vector3.ONE * size * 1.3, life).set_ease(Tween.EASE_OUT)
	tw.tween_property(q, "global_position", at + vel * life, life).set_ease(Tween.EASE_OUT)
	tw.tween_method(func(v): (q.material_override as ShaderMaterial).set_shader_parameter("prog", v), 0.0, 1.0, life)
	tw.chain().tween_callback(q.queue_free)

## onda (casca de esfera) que cresce: revelação, clarão, reviver
static func wave(parent: Node3D, at: Vector3, r: float, col: Color, life: float, pattern := 0.6) -> void:
	var sh := shield({"color": col, "edge_power": 3.0, "edge": 1.5, "center": 0.02, "pattern": pattern, "scan": 0.0, "erode": 0.0}, "wave", true)
	parent.add_child(sh); sh.global_position = at; sh.scale = Vector3.ONE * 0.2
	var tw := sh.create_tween().set_parallel(true)
	tw.tween_property(sh, "scale", Vector3.ONE * r, life).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_CUBIC)
	tw.tween_method(func(v): (sh.material_override as ShaderMaterial).set_shader_parameter("erode", v), 0.0, 1.0, life).set_ease(Tween.EASE_IN)
	tw.chain().tween_callback(sh.queue_free)

## anel no chão que cresce
static func ring(parent: Node3D, at: Vector3, r: float, col: Color, life: float, w := 0.1) -> void:
	var g := ground(true, {"col_in": col, "col_rim": col.lightened(0.3), "inner": 0.0, "rim_w": w, "glow": 1.6})
	parent.add_child(g); g.global_position = at + Vector3(0, 0.06, 0); g.scale = Vector3(0.3, 0.3, 1)
	var tw := g.create_tween().set_parallel(true)
	tw.tween_property(g, "scale", Vector3(r, r, 1), life).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_CUBIC)
	tw.tween_method(func(v): (g.material_override as ShaderMaterial).set_shader_parameter("fade", v), 1.0, 0.0, life).set_ease(Tween.EASE_IN)
	tw.chain().tween_callback(g.queue_free)

## feixe de um instante entre a e b (alarga e afina)
static func flash_beam(parent: Node3D, a: Vector3, b: Vector3, r: float, col: Color, life: float, glow := 2.2, white := 1.0) -> void:
	var bm := beam(col, "fb", glow)
	(bm.material_override as ShaderMaterial).set_shader_parameter("core_white", white)
	parent.add_child(bm)
	place_beam(bm, a, b, r * 0.2)
	var tw := bm.create_tween()
	tw.tween_method(func(v): place_beam(bm, a, b, r * v), 0.2, 1.0, life * 0.2).set_ease(Tween.EASE_OUT)
	tw.tween_method(func(v):
		place_beam(bm, a, b, r * v)
		(bm.material_override as ShaderMaterial).set_shader_parameter("fade", v), 1.0, 0.0, life * 0.8).set_ease(Tween.EASE_IN)
	tw.tween_callback(bm.queue_free)
