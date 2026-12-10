class_name OrbsView
extends Node3D
## Orbes de ult (como no Valorant): dois por ronda em sítios neutros. Segurar USAR em cima durante orbS segundos
## dá +1 ponto de ult a quem o apanhar (o servidor decide). Aqui só se desenham, mostra-se o progresso e toca o som.

var view: Node3D
var list: Array = []          # [[x, y, z, up]]
var _nodes: Array = []        # um Node3D por orbe
var _t := 0.0
var _near_prev := false
var hold_t := 0.0             # quanto tempo já seguro USAR em cima de um orbe (previsão local, só para a barra)

func set_list(l: Array) -> void:
	list = l
	for n in _nodes: (n as Node3D).queue_free()
	_nodes.clear()
	for o in list:
		var n := _make(o.size() > 4 and int(o[4]) == 1)
		add_child(n)
		n.position = Vector3(float(o[0]), float(o[1]) + 0.9, float(o[2]))
		n.visible = int(o[3]) == 1
		_nodes.append(n)

## heal = orbe de recuperação do TDM (verde, apanha-se ao passar); senão orbe de ult (verde-água, segurar USAR)
func _make(heal := false) -> Node3D:
	var root := Node3D.new()
	var core := MeshInstance3D.new()
	core.mesh = Vfx.sphere(true)
	core.scale = Vector3.ONE * 0.32
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.albedo_color = Color(0.78, 1.0, 0.6) if heal else Color(0.75, 1.0, 0.95)
	m.emission_enabled = true
	m.emission = Color(0.45, 1.0, 0.3) if heal else Color(0.4, 1.0, 0.85)
	m.emission_energy_multiplier = 2.5
	core.material_override = m
	core.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	root.add_child(core)
	var glow := MeshInstance3D.new()
	glow.mesh = Vfx.sphere(true)
	glow.scale = Vector3.ONE * 0.62
	var g := StandardMaterial3D.new()
	g.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	g.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	g.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	g.albedo_color = Color(0.35, 0.95, 0.25, 0.28) if heal else Color(0.25, 0.9, 0.75, 0.28)
	g.cull_mode = BaseMaterial3D.CULL_FRONT
	glow.material_override = g
	glow.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	root.add_child(glow)
	# anel no chão para se ver de longe onde está
	var ring := MeshInstance3D.new()
	var tm := TorusMesh.new(); tm.inner_radius = 0.9; tm.outer_radius = 1.0; tm.rings = 24; tm.ring_segments = 4
	ring.mesh = tm
	ring.position = Vector3(0, -0.86, 0)
	ring.scale = Vector3(1, 0.15, 1)
	ring.material_override = g
	ring.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	root.add_child(ring)
	return root

func take(pid: int, at: Vector3, heal := false) -> void:
	Sfx.play_at(view, at + Vector3(0, 1, 0), "max", -4.0, 30.0)
	if view and pid == view.me:
		view.hud.toast("RECOVERY  ·  healing over 6 s" if heal else "ULT ORB  +1")
		Sfx.play("confirm", -4.0)

## orbe a menos de 1,2 m de mim (para o botão USAR aparecer e a barra encher)
func near(p: Vector3) -> bool:
	for o in list:
		if int(o[3]) == 1 and not (o.size() > 4 and int(o[4]) == 1) and Vector2(p.x - float(o[0]), p.z - float(o[2])).length() < 1.2 and absf(p.y - float(o[1])) < 1.6: return true
	return false

func _process(d: float) -> void:
	_t += d
	for k in _nodes.size():
		var n: Node3D = _nodes[k]
		if not n.visible: continue
		n.get_child(0).position.y = sin(_t * 2.2 + k) * 0.08
		n.get_child(1).position.y = n.get_child(0).position.y
		n.rotation.y = _t * 0.8
	if view == null: return
	var nr := near(view.cur_pos)
	if nr != _near_prev:
		_near_prev = nr
		if view.hud and view.hud.touch: view.hud.touch.refresh()   # botão USAR aparece em cima do orbe
	var holding: bool = view.alive and (int(view.buttons) & Sim.USE) != 0 and not view.st.can_use and near(view.cur_pos) and view.phase in ["live", "planted"]
	hold_t = hold_t + d if holding else 0.0
