class_name DropsView
extends Node3D
## Armas no chão (como no Valorant): quem morre larga a arma; o servidor decide quem apanha (passar por cima com o lugar
## vazio, ou USAR em cima para trocar). Aqui desenha-se cada arma deitada no chão, a rodar devagar com um brilho por baixo.

var view: Node3D
var list: Array = []          # [[id, wid, x, y, z, yaw]]
var _nodes := {}              # id -> Node3D
var _t := 0.0
var _near_prev := false

## comprimento da arma no chão por classe (os modelos vêm a escalas diferentes)
const LEN := {"sidearm": 0.3, "smg": 0.62, "rifle": 0.9, "shotgun": 0.95, "sniper": 1.15, "heavy": 1.05}

func set_list(l: Array) -> void:
	list = l
	var keep := {}
	for d in list:
		var id := int(d[0])
		keep[id] = true
		if _nodes.has(id): continue
		var n := _make(int(d[1]))
		add_child(n)
		n.position = Vector3(float(d[2]), float(d[3]) + 0.06, float(d[4]))
		n.rotation.y = float(d[5])
		_nodes[id] = n
	for id in _nodes.keys():
		if not keep.has(id):
			(_nodes[id] as Node3D).queue_free()
			_nodes.erase(id)

func _make(wid: int) -> Node3D:
	var w := Data.weapon(wid)
	var root := Node3D.new()
	var gun := WeaponModels.make(str(w.key))
	root.add_child(gun)
	# escala pelo maior lado do modelo; deitada de lado (o cano para +X), apoiada no chão
	var bb := AABB(); var first := true
	for mi in gun.find_children("*", "MeshInstance3D", true, false):
		var a: AABB = (mi as MeshInstance3D).get_aabb()
		a = (mi as MeshInstance3D).transform * a if mi.get_parent() == gun else a
		bb = a if first else bb.merge(a); first = false
	var big := maxf(bb.size.x, maxf(bb.size.y, bb.size.z))
	if big > 0.001: gun.scale = Vector3.ONE * float(LEN.get(str(w.cls), 0.8)) / big
	gun.rotation = Vector3(0, 0, PI / 2.0)
	gun.position = -bb.get_center() * gun.scale.x
	for mi in gun.find_children("*", "MeshInstance3D", true, false): (mi as MeshInstance3D).cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
	# brilho no chão para se ver de longe (como o contorno das armas largadas no Valorant)
	var ring := MeshInstance3D.new()
	var q := QuadMesh.new(); q.size = Vector2(1.0, 1.0); q.orientation = PlaneMesh.FACE_Y
	ring.mesh = q
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	m.albedo_texture = _glow_tex()
	m.albedo_color = Color(1.0, 0.85, 0.5, 0.35)
	ring.material_override = m
	ring.position = Vector3(0, -0.04, 0)
	ring.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	root.add_child(ring)
	return root

static var _gt: Texture2D
static func _glow_tex() -> Texture2D:
	if _gt: return _gt
	var g := Gradient.new()
	g.set_color(0, Color(1, 1, 1, 1)); g.set_color(1, Color(1, 1, 1, 0))
	var t := GradientTexture2D.new()
	t.gradient = g; t.fill = GradientTexture2D.FILL_RADIAL; t.fill_from = Vector2(0.5, 0.5); t.fill_to = Vector2(0.5, 0.0)
	t.width = 64; t.height = 64
	_gt = t
	return _gt

## arma no chão a menos de 1,25 m (para o botão USAR mostrar TROCAR)
func near(p: Vector3) -> Dictionary:
	for d in list:
		if Vector2(p.x - float(d[2]), p.z - float(d[4])).length() < 1.25 and absf(p.y - float(d[3])) < 1.6: return {"wid": int(d[1])}
	return {}

func picked(wid: int) -> void:
	Sfx.play("confirm", -6.0)
	if view and view.hud: view.hud.toast("PICKED UP  " + str(Data.weapon(wid).get("name", "")).to_upper())

func _process(d: float) -> void:
	_t += d
	if view == null: return
	var nr := not near(view.cur_pos).is_empty()
	if nr != _near_prev:
		_near_prev = nr
		if view.hud and view.hud.touch: view.hud.touch.refresh()
