class_name DoorsView
extends Node3D
## Portas mecânicas do mapa (como as do Ascent): persiana de aço ondulado que desce do lintel, com caixa do rolo,
## faixa de aviso amarela, luzes de estado e o interruptor do lado do site. O estado vem do servidor no snapshot;
## a caixa sólida é espelhada na cópia local do mundo para a previsão do movimento bater nela.
## Texturas reais (ambientCG, CC0) e sons gravados (rubberduck/Kenney, CC0).

const ABIL_DYN := 12         # slots dinâmicos 0..11 são das habilidades; as portas usam 12, 13
const USE_R := 1.9           # igual ao servidor (server/doors.mjs)

var view                     # MatchView
var doors: Array = []        # [{def, root, roll, shutter, edge, lights, sw_light, p, shown, flags, hp, solid}]
var _mat_shutter: StandardMaterial3D
var _mat_dark: StandardMaterial3D
var _mat_yellow: StandardMaterial3D

func build(map: Dictionary) -> void:
	var defs: Array = map.meta.get("doors", [])
	_mats()
	for i in defs.size():
		var d: Dictionary = defs[i]
		doors.append(_make(d, i))

func _mats() -> void:
	_mat_shutter = StandardMaterial3D.new()
	_mat_shutter.albedo_texture = load("res://assets/tex/shutter.jpg")
	_mat_shutter.normal_enabled = true
	_mat_shutter.normal_texture = load("res://assets/tex/shutter_n.jpg")
	_mat_shutter.normal_scale = 1.4
	_mat_shutter.albedo_color = Color(0.62, 0.72, 0.74)        # aço com um toque do teal do LUMEN
	_mat_shutter.metallic = 0.3; _mat_shutter.roughness = 0.5
	_mat_shutter.uv1_triplanar = true; _mat_shutter.uv1_scale = Vector3(0.45, 0.45, 0.45)
	_mat_dark = StandardMaterial3D.new()
	_mat_dark.albedo_texture = load("res://assets/tex/metal_teal.jpg")
	_mat_dark.albedo_color = Color(0.2, 0.23, 0.25); _mat_dark.metallic = 0.6; _mat_dark.roughness = 0.5
	_mat_dark.uv1_triplanar = true
	_mat_yellow = StandardMaterial3D.new()
	_mat_yellow.albedo_color = Color(0.95, 0.72, 0.12); _mat_yellow.roughness = 0.55

func _box(size: Vector3, mat: Material, pos: Vector3, parent: Node3D) -> MeshInstance3D:
	var bm := BoxMesh.new(); bm.size = size
	var mi := MeshInstance3D.new(); mi.mesh = bm; mi.material_override = mat; mi.position = pos
	parent.add_child(mi)
	return mi

func _light_mat() -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.albedo_color = Color(0.3, 1.0, 0.55)
	return m

func _make(d: Dictionary, i: int) -> Dictionary:
	var bx: Array = d.box
	var x0 := float(bx[0]); var z0 := float(bx[2]); var x1 := float(bx[3]); var z1 := float(bx[5])
	var h := float(bx[4])
	var along_x := (x1 - x0) >= (z1 - z0)
	var w := (x1 - x0) if along_x else (z1 - z0)
	var th := (z1 - z0) if along_x else (x1 - x0)
	var root := Node3D.new()
	root.position = Vector3((x0 + x1) * 0.5, 0.0, (z0 + z1) * 0.5)
	if not along_x: root.rotation.y = PI * 0.5
	add_child(root)
	# caixa do rolo (por baixo do lintel, dos dois lados) e calhas laterais
	var hb := 0.42
	_box(Vector3(w + 0.3, hb, th + 0.5), _mat_dark, Vector3(0, h - hb * 0.5, 0), root)
	for s in [-1.0, 1.0]:
		_box(Vector3(0.14, h - hb, th + 0.18), _mat_dark, Vector3(s * (w * 0.5 - 0.02), (h - hb) * 0.5, 0), root)
	# luzes de estado nas duas faces da caixa
	var lights := []
	for s in [-1.0, 1.0]:
		var l := _box(Vector3(w * 0.55, 0.07, 0.03), _light_mat(), Vector3(0, h - hb * 0.5, s * (th * 0.5 + 0.26)), root)
		l.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		lights.append(l)
	# persiana: pendurada no rolo; a altura visível = h * p (escala em y com o topo fixo)
	var roll := Node3D.new(); roll.position = Vector3(0, h - hb, 0); root.add_child(roll)
	var sh := _box(Vector3(w - 0.12, 1.0, th * 0.55), _mat_shutter, Vector3(0, -0.5, 0), roll)
	var edge := Node3D.new(); roll.add_child(edge)
	_box(Vector3(w - 0.1, 0.16, th * 0.75), _mat_yellow, Vector3(0, 0.08, 0), edge)
	_box(Vector3(w - 0.1, 0.05, th * 0.8), _mat_dark, Vector3(0, 0.0, 0), edge)
	# interruptor (lado do site): placa escura + botão iluminado
	var sw: Array = d.sw
	var nrm: Array = d.get("n", [0, -1])
	var swn := Node3D.new()
	swn.position = Vector3(float(sw[0]), float(sw[1]), float(sw[2]))
	swn.rotation.y = atan2(float(nrm[0]), float(nrm[1]))
	add_child(swn)
	_box(Vector3(0.34, 0.5, 0.06), _mat_dark, Vector3(0, 0, 0.0), swn)
	var btn := _box(Vector3(0.16, 0.16, 0.05), _light_mat(), Vector3(0, 0.06, 0.04), swn)
	var tag := _box(Vector3(0.26, 0.05, 0.02), _mat_yellow, Vector3(0, -0.17, 0.035), swn)
	tag.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var full_h := h - hb
	var o := {"def": d, "root": root, "roll": roll, "shutter": sh, "edge": edge, "lights": lights, "btn": btn,
		"full": full_h, "p": 0.0, "shown": 0.0, "flags": 0, "hp": 1.0, "solid": false, "k": ABIL_DYN + i, "pos": root.position + Vector3(0, h * 0.5, 0)}
	_apply(o)
	return o

# ------------------------------------------------------------------ rede
func read(b: PackedByteArray, o: int) -> int:
	if o >= b.size(): return o
	var n := b[o]; o += 1
	for i in n:
		var p := b[o] / 255.0; var f := b[o + 1]; var hp := b[o + 2] / 255.0
		o += 3
		if i < doors.size(): _state(doors[i], p, f, hp)
	return o

func _state(d: Dictionary, p: float, f: int, hp: float) -> void:
	var was: int = d.flags
	d.p = p; d.hp = hp
	# começou a mexer-se: motor e estalido do interruptor
	if (f & 4) != (was & 4) and (f & 2) == 0:
		Sfx.play_at(self, d.pos, "door_move", -1.0, 45.0)
		Sfx.play_at(self, Vector3(float(d.def.sw[0]), float(d.def.sw[1]), float(d.def.sw[2])), "metalClick", -4.0, 18.0)
	# partiu-se
	if (f & 2) != 0 and (was & 2) == 0:
		_break(d)
	d.flags = f
	var solid := (f & 1) != 0
	if solid != d.solid:
		d.solid = solid
		var bx: Array = d.def.box
		if solid: Data.world.dyn_set(d.k, float(bx[0]), float(bx[1]), float(bx[2]), float(bx[3]), float(bx[4]), float(bx[5]))
		else: Data.world.dyn_off(d.k)
		if not solid and d.shown > 0.9: Sfx.play_at(self, d.pos, "metalLatch", -3.0, 30.0)

func _break(d: Dictionary) -> void:
	var abil = view.abil if view else null
	if abil:
		for k in 3:
			abil._burst(d.pos + Vector3(randf_range(-1.2, 1.2), randf_range(-1.0, 1.0), 0), abil.tex("dirt_03"), Color(0.75, 0.82, 0.85, 0.95), 3.2, 0.7, false)
		abil._burst(d.pos, abil.tex("spark_05"), Color(1.0, 0.8, 0.4), 2.4, 0.35, true)
	Sfx.play_at(self, d.pos, "abil_wallbreak", 2.0, 50.0)
	Sfx.play_at(self, d.pos, "metalLatch", 0.0, 40.0)

# interruptor ao alcance do jogador (para o botão USAR e a dica no HUD)
func near_switch(pos: Vector3) -> Dictionary:
	for d in doors:
		if (d.flags & 2) != 0: continue
		var sw: Array = d.def.sw
		if Vector3(pos.x, pos.y + 1.0, pos.z).distance_to(Vector3(float(sw[0]), float(sw[1]), float(sw[2]))) < USE_R:
			return d
	return {}

func _process(delta: float) -> void:
	for d in doors:
		# a persiana segue o servidor com suavidade (64 Hz de snapshots, mas sem degraus)
		var target: float = 0.0 if (d.flags & 2) != 0 else float(d.p)
		var cur: float = d.shown
		# ao ritmo da porta (1,4 s de ponta a ponta); se ficou para trás (entrou agora no jogo), apanha depressa
		d.shown = move_toward(cur, target, delta / 1.4 * 1.2) if absf(cur - target) < 0.25 else lerpf(cur, target, minf(1.0, delta * 10.0))
		_apply(d)

func _apply(d: Dictionary) -> void:
	var s: float = d.shown
	var full: float = d.full
	var vis := maxf(0.02, s * full)
	(d.shutter as Node3D).scale = Vector3(1, vis, 1)
	(d.shutter as Node3D).position = Vector3(0, -vis * 0.5, 0)
	(d.shutter as Node3D).visible = s > 0.01 and (d.flags & 2) == 0
	(d.edge as Node3D).position = Vector3(0, -vis, 0)
	(d.edge as Node3D).visible = (d.flags & 2) == 0
	# luzes: verde aberta, âmbar a mexer, vermelho fechada; apagadas se partida
	var c := Color(0.3, 1.0, 0.55)
	if (d.flags & 2) != 0: c = Color(0.12, 0.12, 0.12)
	elif (d.flags & 1) != 0: c = Color(1.0, 0.25, 0.2)
	elif s > 0.02 or (d.flags & 4) != 0: c = Color(1.0, 0.7, 0.2)
	for l in d.lights: ((l as MeshInstance3D).material_override as StandardMaterial3D).albedo_color = c
	((d.btn as MeshInstance3D).material_override as StandardMaterial3D).albedo_color = c

func reset() -> void:
	for d in doors:
		if d.solid: Data.world.dyn_off(d.k)
		d.solid = false; d.p = 0.0; d.shown = 0.0; d.flags = 0; d.hp = 1.0
		_apply(d)
