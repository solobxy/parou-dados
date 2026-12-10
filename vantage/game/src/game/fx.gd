class_name Fx
extends Node3D
## Efeitos de tiro com texturas reais (Kenney Particle Pack, CC0): clarão da boca, traçante, faíscas,
## poeira, marca de bala e impacto no corpo. Tudo em reservas fixas (zero alocações durante o jogo).

const TEX := "res://assets/fx/%s.png"

var _tracers: Array[MeshInstance3D] = []
var _tr_life: Array[float] = []
var _trails: Array[MeshInstance3D] = []  # rasto do traçante: fica no ar ~0,4 s a desvanecer (lê-se de onde vêm os tiros)
var _trail_life: Array[float] = []
var _trail_mats: Array[StandardMaterial3D] = []   # um material por rasto (o alfa muda por rasto)
var _trail_tex: Texture2D
const TRAIL_S := 0.4
const MARK_SIZE := 0.25                  # quadrado da marca: buraco ~8 cm, rebordo claro ~15 cm, pó até ~22 cm
var _marks: Array[MeshInstance3D] = []
var _mark_life: Array[float] = []
var _mi := 0
var _sparks: Array[CPUParticles3D] = []
var _dust: Array[CPUParticles3D] = []
var _si := 0
var _body: Array[CPUParticles3D] = []
var _blood: Array[CPUParticles3D] = []   # gotas de sangue (com gravidade)
var _bsplat: Array[MeshInstance3D] = []  # manchas de sangue na parede/chão atrás do alvo
var _bsplat_life: Array[float] = []
var _bsi := 0
var _bi := 0
var _pops: Array[MeshInstance3D] = []     # clarão curto no ponto de impacto
var _pop_life: Array[float] = []
var _pi := 0
var _flashes: Array[Node3D] = []
# cápsulas que saltam da janela de ejeção (as minhas armas): 8 em reserva, ~0,5 s cada, com gravidade e a rodar
var _shells: Array[MeshInstance3D] = []
var _shell_v: Array[Vector3] = []
var _shell_w: Array[Vector3] = []
var _shell_life: Array[float] = []
var _shell_g := 9.8
var _shell_i := 0
var _flash_life: Array[float] = []
var _flash_mats: Array[StandardMaterial3D] = []
var _flash_tint := {}      # cor da skin (html) -> chamas com essa cor (feitas na 1.ª vez que a skin dispara)
var _tr_mats := {}
var _tr_tex: Texture2D
var _kills: Array[Dictionary] = []      # efeito de abate das skins (3 em reserva)
var _ki := 0

## Assinatura de cada coleção no abate: textura das partículas, quantas, velocidade, gravidade, subida.
const KILL_STYLE := {
	"kfx_fire":    {"tex": "flame_02", "n": 24, "v": 1.6, "g": -2.2, "size": 0.42, "life": 0.9, "spin": 0.0},
	"kfx_crystal": {"tex": "star_06", "n": 26, "v": 3.4, "g": 2.6, "size": 0.26, "life": 1.0, "spin": 4.0},
	"kfx_ice":     {"tex": "star_07", "n": 20, "v": 2.6, "g": 3.2, "size": 0.24, "life": 1.1, "spin": 2.0},
	"kfx_elec":    {"tex": "spark_05_rotated", "n": 18, "v": 6.5, "g": 0.0, "size": 0.32, "life": 0.4, "spin": 0.0},
	"kfx_gleam":   {"tex": "star_07", "n": 9, "v": 0.9, "g": -0.4, "size": 0.46, "life": 1.2, "spin": 1.5},
	"kfx_dust":    {"tex": "spark_06", "n": 18, "v": 3.0, "g": -2.6, "size": 0.26, "life": 0.7, "spin": 0.5},
	"kfx_petal":   {"tex": "circle_05", "n": 30, "v": 1.4, "g": -0.5, "size": 0.16, "life": 1.6, "spin": 3.0},
	"kfx_bubble":  {"tex": "circle_03", "n": 22, "v": 0.9, "g": 1.8, "size": 0.18, "life": 1.3, "spin": 0.0},
	"":            {"tex": "light_01", "n": 14, "v": 1.2, "g": -1.4, "size": 0.22, "life": 0.8, "spin": 0.0},
}

static func tex(n: String) -> Texture2D:
	return load(TEX % n)

static func _mat(t: Texture2D, add: bool, col := Color.WHITE, billboard := BaseMaterial3D.BILLBOARD_DISABLED) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	if add: m.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	m.albedo_texture = t
	m.albedo_color = col
	m.vertex_color_use_as_albedo = true
	m.billboard_mode = billboard
	m.cull_mode = BaseMaterial3D.CULL_DISABLED
	m.disable_receive_shadows = true
	return m

func _ready() -> void:
	_tr_tex = tex("trace_01")
	var tq := QuadMesh.new()
	tq.size = Vector2(1, 1)
	for i in 24:
		var m := MeshInstance3D.new()
		m.mesh = tq
		m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		m.visible = false
		add_child(m)
		_tracers.append(m); _tr_life.append(0.0)
	_trail_tex = tex("tracer_trail")
	for i in 24:
		var m := MeshInstance3D.new()
		m.mesh = tq
		m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		m.visible = false
		m.material_override = _mat(_trail_tex, true, Color(1, 1, 1, 0.55))
		_trail_mats.append(m.material_override)
		add_child(m)
		_trails.append(m); _trail_life.append(0.0)
	# marcas de bala (tools/bullet_hole_tex.py): buraco escuro com rebordo claro, iluminadas como a parede (num canto
	# escuro não brilham); ficam a ronda toda (limpas em clear_marks no início da ronda) e a reserva recicla a mais antiga
	var q := QuadMesh.new()
	q.size = Vector2(MARK_SIZE, MARK_SIZE)
	var mmats := []
	for i in 3:
		var mm := StandardMaterial3D.new()
		mm.albedo_texture = tex("bullet_hole_%d" % (i + 1))
		mm.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		mm.roughness = 0.95
		mm.cull_mode = BaseMaterial3D.CULL_BACK
		mmats.append(mm)
	for i in 72:
		var m := MeshInstance3D.new()
		m.mesh = q
		m.material_override = mmats[i % 3]
		m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		m.visible = false
		add_child(m)
		_marks.append(m); _mark_life.append(0.0)
	var pq := QuadMesh.new()
	pq.size = Vector2(0.34, 0.34)
	var pm := _mat(tex("star_06"), true, Color(1.0, 0.85, 0.6), BaseMaterial3D.BILLBOARD_ENABLED)
	for i in 8:
		var m := MeshInstance3D.new()
		m.mesh = pq
		m.material_override = pm
		m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		m.visible = false
		add_child(m)
		_pops.append(m); _pop_life.append(0.0)
	for i in 8:
		_sparks.append(_burst(tex("spark_05_rotated"), true, Color(1.0, 0.82, 0.5), 8, 0.18, 7.0, 0.08, true, 9.0))
		_dust.append(_burst(tex("smoke_05"), false, Color(0.66, 0.63, 0.58, 0.6), 4, 0.55, 0.9, 0.28, false, 0.0))
	for i in 8:
		_body.append(_burst(tex("smoke_04"), false, Color(0.62, 0.06, 0.05, 0.85), 7, 0.35, 1.8, 0.14, false, 2.0))
		_blood.append(_burst(tex("blood_drop"), false, Color(0.75, 0.08, 0.06, 1.0), 14, 0.55, 4.5, 0.05, false, 9.0))
	# manchas de sangue: ficam 10 s e somem devagar (como no Valorant: Definições › Mostrar sangue)
	var bq := QuadMesh.new()
	bq.size = Vector2(1, 1)
	var bmats := []
	for i in 3: bmats.append(_mat(tex("blood_splat_%d" % (i + 1)), false, Color(1, 1, 1, 0.95)))
	for i in 16:
		var m := MeshInstance3D.new()
		m.mesh = bq
		m.material_override = (bmats[i % 3] as StandardMaterial3D).duplicate()
		m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		m.visible = false
		add_child(m)
		_bsplat.append(m); _bsplat_life.append(0.0)
	# clarão da boca do cano: chama (os desenhos da Kenney apontam para cima) virada para a frente do cano,
	# um núcleo em estrela virado para a câmara e uma luz curta. 4 chamas diferentes ao calhas.
	var fq := QuadMesh.new()
	fq.size = Vector2(1, 1)
	for n in ["muzzle_01", "muzzle_02", "muzzle_03", "muzzle_05"]:
		_flash_mats.append(_mat(tex(n), true, Color(1.0, 0.84, 0.55)))
	var cq := QuadMesh.new()
	cq.size = Vector2(0.17, 0.17)
	var cm := _mat(tex("star_06"), true, Color(1.0, 0.9, 0.7), BaseMaterial3D.BILLBOARD_ENABLED)
	for i in 8:
		var nd := Node3D.new()
		var mi := MeshInstance3D.new()
		mi.name = "q"
		mi.mesh = fq
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		nd.add_child(mi)
		var core := MeshInstance3D.new()
		core.name = "c"
		core.mesh = cq
		core.material_override = cm
		core.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		nd.add_child(core)
		var l := OmniLight3D.new()
		l.name = "l"
		l.light_color = Color(1.0, 0.72, 0.42); l.light_energy = 1.6; l.omni_range = 3.5
		l.shadow_enabled = false
		nd.add_child(l)
		nd.visible = false
		add_child(nd)
		_flashes.append(nd); _flash_life.append(0.0)

	for i in 3:
		var kroot := Node3D.new()
		kroot.visible = false
		add_child(kroot)
		var kp := CPUParticles3D.new()
		kp.emitting = false; kp.one_shot = true; kp.explosiveness = 0.85; kp.randomness = 0.5
		kp.local_coords = false
		kp.direction = Vector3.UP; kp.spread = 70.0
		kp.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
		kp.emission_box_extents = Vector3(0.22, 0.7, 0.22)
		kp.damping_min = 0.6; kp.damping_max = 1.6
		kp.angle_min = 0.0; kp.angle_max = 360.0
		var ksc := Curve.new(); ksc.add_point(Vector2(0, 0.4)); ksc.add_point(Vector2(0.25, 1.0)); ksc.add_point(Vector2(1, 0.2))
		kp.scale_amount_curve = ksc
		var kq := QuadMesh.new()
		var kmat := _mat(null, true, Color.WHITE, BaseMaterial3D.BILLBOARD_PARTICLES)
		kq.material = kmat
		kp.mesh = kq
		kroot.add_child(kp)
		var kr := MeshInstance3D.new()
		var krq := QuadMesh.new(); krq.size = Vector2(1, 1); krq.orientation = PlaneMesh.FACE_Y
		kr.mesh = krq
		kr.material_override = _mat(tex("circle_05"), true)
		kr.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		kroot.add_child(kr)
		var kl := OmniLight3D.new()
		kl.omni_range = 2.6; kl.shadow_enabled = false; kl.light_energy = 0.0
		kroot.add_child(kl)
		_kills.append({"root": kroot, "p": kp, "mat": kmat, "mesh": kq, "ring": kr, "light": kl, "t": -1.0, "big": false, "full": true, "col": Color.WHITE})

## Efeito de abate da skin (visível para todos, como os efeitos das skins de topo): partículas com a
## assinatura da coleção a subir do corpo, um anel no chão e um pulso de luz. O último abate da ronda
## (ou um ace) sai maior. Intensidade em Definições: 2 completo, 1 reduzido (sem luz nem anel), 0 nada.
func kill_burst(feet: Vector3, kfx: String, col: Color, col2: Color, big := false) -> void:
	var lvl := int(Settings.get_v("skin_fx"))
	if lvl <= 0: return
	var st: Dictionary = KILL_STYLE.get(kfx, KILL_STYLE[""])
	var k := _kills[_ki]
	_ki = (_ki + 1) % _kills.size()
	var root: Node3D = k.root
	root.visible = true
	root.global_position = feet
	var p: CPUParticles3D = k.p
	p.position = Vector3(0, 0.95, 0)
	var mul := (1.6 if big else 1.0) * (1.0 if lvl >= 2 else 0.55)
	p.amount = maxi(4, int(float(st.n) * mul))
	p.lifetime = float(st.life) * (1.35 if big else 1.0)
	p.initial_velocity_min = float(st.v) * 0.4
	p.initial_velocity_max = float(st.v) * (1.25 if big else 1.0)
	p.gravity = Vector3(0, -float(st.g), 0)
	p.angular_velocity_min = -float(st.spin) * 60.0
	p.angular_velocity_max = float(st.spin) * 60.0
	(k.mesh as QuadMesh).size = Vector2.ONE * float(st.size) * (1.25 if big else 1.0)
	var mat: StandardMaterial3D = k.mat
	mat.albedo_texture = tex(str(st.tex))
	var g := Gradient.new()
	g.set_color(0, Color(col.r, col.g, col.b, 1.0))
	g.add_point(0.55, Color(col2.r, col2.g, col2.b, 0.85))
	g.set_color(g.get_point_count() - 1, Color(col2.r, col2.g, col2.b, 0.0))
	p.color_ramp = g
	p.restart()
	k.t = 0.0
	k.big = big
	k.col = col
	k["full"] = lvl >= 2
	var ring: MeshInstance3D = k.ring
	ring.visible = false    # o anel agora é o do shader (Vfx.ring), mais vivo
	ring.position = Vector3(0, 0.04, 0)
	(ring.material_override as StandardMaterial3D).albedo_color = Color(col.r, col.g, col.b, 0.0)
	(k.light as OmniLight3D).light_color = col
	# assinatura com shaders (só no completo): onda da cor da coleção, pilar de luz e anel no chão;
	# cristal e gelo com células, fogo com chamas a nascer do corpo
	if lvl >= 2:
		var pat := 0.9 if kfx in ["kfx_crystal", "kfx_ice"] else 0.3
		Vfx.wave(self, feet + Vector3(0, 0.9, 0), 2.4 if big else 1.5, Color(col, 0.9), 0.55 if big else 0.45, pat)
		Vfx.flash_beam(self, feet, feet + Vector3(0, 7.0 if big else 3.2, 0), 0.5 if big else 0.28, col2.lerp(col, 0.4), 0.8 if big else 0.55, 1.3, 0.35)
		Vfx.ring(self, feet, 2.8 if big else 1.8, col, 0.7, 0.08)
		if kfx == "kfx_fire":
			for i in (6 if big else 4):
				var a := i * TAU / (6.0 if big else 4.0)
				var f := Vfx.flame({"col_hot": Color(1.0, 0.9, 0.55), "col_mid": col.lightened(0.1), "col_out": col2.darkened(0.2), "glow": 1.2, "speed": 2.4, "fade": 1.0})
				add_child(f)
				f.global_position = feet + Vector3(cos(a), 0, sin(a)) * 0.45
				f.scale = Vector3(0.2, 0.2, 1)
				var tw := f.create_tween()
				tw.tween_property(f, "scale", Vector3(0.9, 1.6 if big else 1.2, 1), 0.25).set_ease(Tween.EASE_OUT)
				tw.tween_method(func(v): (f.material_override as ShaderMaterial).set_shader_parameter("fade", v), 1.0, 0.0, 0.6)
				tw.tween_callback(f.queue_free)

func _kill_tick(d: float) -> void:
	for k in _kills:
		if k.t < 0.0: continue
		k.t += d
		var dur := 1.6 if k.big else 1.1
		var u: float = k.t / dur
		var ring: MeshInstance3D = k.ring
		var rs: float = (0.4 + 2.2 * (1.0 - pow(1.0 - minf(1.0, u * 1.6), 3.0))) * (1.5 if k.big else 1.0)
		ring.scale = Vector3(rs, 1, rs)
		var c: Color = k.col
		(ring.material_override as StandardMaterial3D).albedo_color = Color(c.r, c.g, c.b, 0.75 * maxf(0.0, 1.0 - u * 1.4))
		var l: OmniLight3D = k.light
		l.position = Vector3(0, 0.55, 0)
		l.light_energy = (1.3 if k.big else 0.7) * maxf(0.0, 1.0 - u * 2.2) if k["full"] else 0.0
		if u >= 1.0:
			k.t = -1.0
			(k.root as Node3D).visible = false
			l.light_energy = 0.0

func _burst(t: Texture2D, add: bool, col: Color, n: int, life: float, speed: float, size: float, streak: bool, grav: float) -> CPUParticles3D:
	var p := CPUParticles3D.new()
	p.emitting = false
	p.one_shot = true
	p.amount = n
	p.lifetime = life
	p.explosiveness = 1.0
	p.randomness = 0.4
	p.local_coords = false
	p.direction = Vector3(0, 0, 1)
	p.spread = 50.0 if streak else 35.0
	p.initial_velocity_min = speed * 0.45
	p.initial_velocity_max = speed
	p.gravity = Vector3(0, -grav, 0)
	p.damping_min = 0.0 if streak else 1.5
	p.damping_max = 0.0 if streak else 2.5
	p.scale_amount_min = 0.6
	p.scale_amount_max = 1.0
	if not streak:
		var sc := Curve.new(); sc.add_point(Vector2(0, 0.5)); sc.add_point(Vector2(1, 1.4))
		p.scale_amount_curve = sc
		p.angle_min = 0.0; p.angle_max = 360.0
	var g := Gradient.new()
	g.set_color(0, Color(1, 1, 1, 1)); g.set_color(1, Color(1, 1, 1, 0))
	p.color_ramp = g
	if streak: p.particle_flag_align_y = true
	var m := QuadMesh.new()
	m.size = Vector2(size * (0.35 if streak else 1.0), size * (1.6 if streak else 1.0))
	var mat := _mat(t, add, col, BaseMaterial3D.BILLBOARD_PARTICLES if not streak else BaseMaterial3D.BILLBOARD_DISABLED)
	if streak: mat.billboard_mode = BaseMaterial3D.BILLBOARD_FIXED_Y
	m.material = mat
	p.mesh = m
	add_child(p)
	return p

func _tracer_mat(c: Color) -> StandardMaterial3D:
	var k := c.to_html()
	if _tr_mats.has(k): return _tr_mats[k]
	var m := _mat(_tr_tex, true, Color(c.r, c.g, c.b, 0.9))
	_tr_mats[k] = m
	return m

## traçante de a até b: um risco de luz que corre em ~70 ms e deixa um rasto fino que desvanece em TRAIL_S
func tracer(a: Vector3, b: Vector3, col := Color(1.0, 0.93, 0.75), width := 0.012) -> void:
	var d := b - a
	var L := d.length()
	if L < 0.5: return
	var ti := 0
	var oldest := 1e9
	for i in _trails.size():
		if _trail_life[i] <= 0.0: ti = i; break
		if _trail_life[i] < oldest: oldest = _trail_life[i]; ti = i
	var tm := _trails[ti]
	var ts := a + d.normalized() * minf(1.2, L * 0.1)
	tm.set_meta("a", ts); tm.set_meta("b", b); tm.set_meta("w", width * 7.0); tm.set_meta("col", col)
	_trail_life[ti] = TRAIL_S + 0.07
	_place_trail(tm, _trail_life[ti])
	var best := 0
	for i in _tracers.size():
		if _tr_life[i] <= 0.0: best = i; break
	var m := _tracers[best]
	var seg := minf(L * 0.55, 6.0)
	var start := a + d.normalized() * minf(1.2, L * 0.1)
	# o desenho do traço (trace_01) tem um núcleo de ~3 % da largura: o quadrado tem de ser largo para se ver
	m.set_meta("a", start); m.set_meta("b", b); m.set_meta("seg", seg); m.set_meta("w", width * 36.0)
	m.material_override = _tracer_mat(col)
	m.visible = true
	_tr_life[best] = 1.0
	_place_tracer(m, 0.0)

func _place_tracer(m: MeshInstance3D, u: float) -> void:
	var a: Vector3 = m.get_meta("a")
	var b: Vector3 = m.get_meta("b")
	var seg: float = m.get_meta("seg")
	var w: float = m.get_meta("w")
	var dir := (b - a).normalized()
	var L := (b - a).length()
	var head := a + dir * minf(L, (L + seg) * u + seg * 0.5)
	var mid := head - dir * seg * 0.5
	# quadrado esticado ao longo do tiro, virado para a câmara (o desenho do traço é vertical: eixo Y)
	var cam := get_viewport().get_camera_3d()
	var to_cam := (cam.global_position - mid).normalized() if cam else Vector3.UP
	var x := dir.cross(to_cam)
	if x.length() < 0.001: x = dir.cross(Vector3.UP)
	x = x.normalized()
	var z := x.cross(dir).normalized()
	m.global_transform = Transform3D(Basis(x * w, dir * seg, z), mid)

## rasto: do início do tiro até à cabeça do traçante (que corre em 70 ms) e depois o tiro inteiro, a desvanecer
func _place_trail(m: MeshInstance3D, life: float) -> void:
	var a: Vector3 = m.get_meta("a")
	var b: Vector3 = m.get_meta("b")
	var w: float = m.get_meta("w")
	var age := TRAIL_S + 0.07 - life
	var L := (b - a).length()
	var dir := (b - a) / maxf(L, 1e-4)
	var reach := minf(L, L * age / 0.07)
	if reach < 0.05: m.visible = false; return
	m.visible = true
	var mid := a + dir * reach * 0.5
	var cam := get_viewport().get_camera_3d()
	var to_cam := (cam.global_position - mid).normalized() if cam else Vector3.UP
	var x := dir.cross(to_cam)
	if x.length() < 0.001: x = dir.cross(Vector3.UP)
	x = x.normalized()
	var z := x.cross(dir).normalized()
	m.global_transform = Transform3D(Basis(x * w, dir * reach, z), mid)
	# desvanece com uma curva (forte no início, cauda longa)
	var u := clampf((age - 0.07) / TRAIL_S, 0.0, 1.0)
	var c: Color = m.get_meta("col")
	(m.material_override as StandardMaterial3D).albedo_color = Color(c.r, c.g, c.b, 0.55 * pow(1.0 - u, 1.6))

## limpa as marcas de bala (ronda nova)
func clear_marks() -> void:
	for i in _marks.size():
		_mark_life[i] = 0.0
		_marks[i].visible = false
	for i in _bsplat.size():
		_bsplat_life[i] = 0.0
		_bsplat[i].visible = false

func impact(p: Vector3, n: Vector3, surface := 1) -> void:
	var up := Vector3.UP if absf(n.dot(Vector3.UP)) < 0.95 else Vector3.RIGHT
	if surface == 1:
		var m := _marks[_mi]
		_mark_life[_mi] = 1.0     # fica até clear_marks (a reserva recicla a mais antiga)
		_mi = (_mi + 1) % _marks.size()
		m.visible = true
		m.global_position = p + n * (0.003 + 0.0004 * float(_mi % 8))   # profundidades diferentes: marcas sobrepostas não piscam
		m.look_at(m.global_position - n, up)
		m.rotate_object_local(Vector3.FORWARD, randf() * TAU)
		m.scale = Vector3.ONE * randf_range(0.88, 1.15)
		var s := _sparks[_si]
		var du := _dust[_si]
		_si = (_si + 1) % _sparks.size()
		for e in [s, du]:
			e.global_position = p + n * 0.02
			e.look_at(p + n, up)
			e.restart()
		var pop := _pops[_pi]
		_pop_life[_pi] = 0.05
		_pi = (_pi + 1) % _pops.size()
		pop.global_position = p + n * 0.03
		pop.scale = Vector3.ONE * randf_range(0.7, 1.1)
		pop.visible = true
	else:
		var b := _body[_bi]
		_bi = (_bi + 1) % _body.size()
		b.global_position = p
		b.look_at(p + n, up)
		b.restart()

## Acerto no corpo com sangue: jorro de gotas para trás do alvo (no sentido do tiro), névoa vermelha e uma
## mancha na parede ou no chão atrás dele (até 2,5 m). Na cabeça é maior. Sem sangue nas definições: só a névoa.
func blood(p: Vector3, dir: Vector3, head := false) -> void:
	dir = dir.normalized() if dir.length_squared() > 1e-6 else Vector3.DOWN
	var up := Vector3.UP if absf(dir.dot(Vector3.UP)) < 0.95 else Vector3.RIGHT
	var b := _body[_bi]
	var dr := _blood[_bi]
	_bi = (_bi + 1) % _body.size()
	b.global_position = p
	b.look_at(p - dir, up)
	b.restart()
	if int(Settings.get_v("blood")) == 0: return
	dr.global_position = p
	dr.look_at(p + dir, up)
	dr.amount = 22 if head else 14
	dr.restart()
	# mancha: atrás do alvo no sentido do tiro; se não houver parede perto, no chão por baixo
	var w := Data.world
	var t := w.ray(p.x, p.y, p.z, dir.x, dir.y, dir.z, 2.5)
	var at := Vector3.ZERO; var n := Vector3.UP
	if t != INF:
		at = p + dir * t
		match w.hit_axis:
			0: n = Vector3(-signf(dir.x), 0, 0)
			1: n = Vector3(0, -signf(dir.y), 0)
			_: n = Vector3(0, 0, -signf(dir.z))
	else:
		var tf := w.ray(p.x, p.y, p.z, 0.0, -1.0, 0.0, 3.0)
		if tf == INF: return
		at = Vector3(p.x, p.y - tf, p.z) + Vector3(dir.x, 0, dir.z) * 0.4
	var m := _bsplat[_bsi]
	_bsplat_life[_bsi] = 10.0
	_bsi = (_bsi + 1) % _bsplat.size()
	m.visible = true
	m.global_position = at + n * (0.006 + randf() * 0.004)
	var u2 := Vector3.UP if absf(n.dot(Vector3.UP)) < 0.95 else Vector3.RIGHT
	m.look_at(m.global_position - n, u2)
	m.rotate_object_local(Vector3.FORWARD, randf() * TAU)
	m.scale = Vector3.ONE * (randf_range(0.55, 0.75) if head else randf_range(0.35, 0.5))
	(m.material_override as StandardMaterial3D).albedo_color.a = 0.95

## tint = cor da skin (nível 2+, alfa > 0): a chama e a luz puxam para essa cor; alfa 0 = clarão normal
## cápsula vazia a saltar para a direita e para cima (k = escala da vista da arma, para ficar do tamanho certo)
func shell(p: Vector3, right: Vector3, up: Vector3, back: Vector3, k := 1.0) -> void:
	if _shells.is_empty():
		var m := StandardMaterial3D.new()
		m.albedo_color = Color(0.86, 0.66, 0.3); m.metallic = 0.9; m.roughness = 0.32
		var cm := CylinderMesh.new(); cm.top_radius = 0.008; cm.bottom_radius = 0.008; cm.height = 0.032; cm.radial_segments = 8; cm.rings = 0
		cm.material = m
		for i in 8:
			var mi := MeshInstance3D.new(); mi.mesh = cm; mi.visible = false
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			add_child(mi)
			_shells.append(mi); _shell_v.append(Vector3.ZERO); _shell_w.append(Vector3.ZERO); _shell_life.append(0.0)
	var i := _shell_i
	_shell_i = (_shell_i + 1) % _shells.size()
	var s := _shells[i]
	s.visible = true
	s.global_transform = Transform3D(Basis(right, randf_range(0, TAU)).scaled(Vector3.ONE * k), p)
	_shell_v[i] = (right * randf_range(1.3, 1.9) + up * randf_range(1.0, 1.6) + back * randf_range(0.1, 0.5)) * k
	_shell_w[i] = Vector3(randf_range(-25, 25), randf_range(-8, 8), randf_range(14, 30))
	_shell_life[i] = 0.55
	_shell_g = 9.8 * k

func flash(p: Vector3, dir := Vector3.ZERO, tint := Color(0, 0, 0, 0)) -> void:
	for i in _flashes.size():
		if _flash_life[i] <= 0.0:
			var f := _flashes[i]
			f.global_transform = Transform3D(Basis(), p)
			f.visible = true
			var q: MeshInstance3D = f.get_node("q")
			var mats := _flash_mats
			if tint.a > 0.0:
				var tk := tint.to_html(false)
				if not _flash_tint.has(tk):
					var arr: Array[StandardMaterial3D] = []
					for m0 in _flash_mats:
						var m1: StandardMaterial3D = m0.duplicate()
						m1.albedo_color = Color(1.0, 0.84, 0.55).lerp(tint, 0.75)
						arr.append(m1)
					_flash_tint[tk] = arr
				mats = _flash_tint[tk]
			q.material_override = mats[randi() % mats.size()]
			(f.get_node("l") as OmniLight3D).light_color = Color(1.0, 0.72, 0.42).lerp(tint, 0.6) if tint.a > 0.0 else Color(1.0, 0.72, 0.42)
			var cam := get_viewport().get_camera_3d()
			if dir == Vector3.ZERO and cam: dir = -cam.global_transform.basis.z
			dir = dir.normalized()
			# a chama nasce na boca e estende-se para a frente; o plano fica virado para a câmara
			var to_cam := (cam.global_position - p).normalized() if cam else Vector3.UP
			var x := dir.cross(to_cam)
			if x.length() < 0.01: x = dir.cross(Vector3.UP)
			x = x.normalized()
			var z := x.cross(dir).normalized()
			var L := randf_range(0.26, 0.36) * 0.7   # 30% mais pequeno (o clarão do Valorant é uma estrela pequena)
			var W := L * randf_range(0.55, 0.75)
			q.global_transform = Transform3D(Basis(x * W, dir * L, z), p + dir * L * 0.42)
			(f.get_node("c") as Node3D).scale = Vector3.ONE * randf_range(0.85, 1.2)
			_flash_life[i] = 0.04
			return

func _process(d: float) -> void:
	_kill_tick(d)
	for i in _shells.size():
		if _shell_life[i] > 0.0:
			_shell_life[i] -= d
			if _shell_life[i] <= 0.0: _shells[i].visible = false; continue
			_shell_v[i].y -= _shell_g * d
			var t := _shells[i].global_transform
			t.origin += _shell_v[i] * d
			t.basis = t.basis.rotated(t.basis.x.normalized(), _shell_w[i].x * d).rotated(t.basis.z.normalized(), _shell_w[i].z * d)
			_shells[i].global_transform = t
	for i in _tracers.size():
		if _tr_life[i] > 0.0:
			_tr_life[i] -= d / 0.07
			if _tr_life[i] <= 0.0: _tracers[i].visible = false
			else: _place_tracer(_tracers[i], 1.0 - _tr_life[i])
	for i in _trails.size():
		if _trail_life[i] > 0.0:
			_trail_life[i] -= d
			if _trail_life[i] <= 0.0: _trails[i].visible = false
			else: _place_trail(_trails[i], _trail_life[i])
	for i in _flashes.size():
		if _flash_life[i] > 0.0:
			_flash_life[i] -= d
			if _flash_life[i] <= 0.0: _flashes[i].visible = false
	for i in _pops.size():
		if _pop_life[i] > 0.0:
			_pop_life[i] -= d
			if _pop_life[i] <= 0.0: _pops[i].visible = false
	for i in _bsplat.size():
		if _bsplat_life[i] > 0.0:
			_bsplat_life[i] -= d
			if _bsplat_life[i] < 3.0:
				(_bsplat[i].material_override as StandardMaterial3D).albedo_color.a = 0.95 * maxf(0.0, _bsplat_life[i] / 3.0)
			if _bsplat_life[i] <= 0.0: _bsplat[i].visible = false
