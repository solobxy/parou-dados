class_name SpraysView
extends Node3D
## Sprays na partida (como no Valorant): o servidor escolhe o sítio e manda a todos; aqui ficam como um quadrado com a
## imagem do spray encostado à parede/chão (iluminado como a parede, por cima das marcas de bala). Saem todos no início
## da ronda. Definições › Show other players' sprays: desligado, só se veem os meus (como o filtro do Valorant).

var view                       # MatchView
var items: Array = []          # [{s: dados do servidor, node: MeshInstance3D}]
var used := 0                  # sprays que eu usei nesta ronda
static var _mats := {}

func _ready() -> void:
	Settings.changed.connect(_on_setting)

func _exit_tree() -> void:
	if Settings.changed.is_connected(_on_setting): Settings.changed.disconnect(_on_setting)

func _on_setting(k: String) -> void:
	if k == "show_sprays":
		for it in items: (it.node as Node3D).visible = _visible_for(int(it.s.get("pid", 0)))

func _visible_for(pid: int) -> bool:
	return view == null or pid == view.me or bool(Settings.get_v("show_sprays", true))

## spray novo (fresh: com som e a aparecer) ou um que já lá estava (entrar a meio)
func add(s: Dictionary, fresh := true) -> void:
	var id := str(s.get("id", ""))
	var tex := Cosmetics.spray_tex(id)
	if tex == null: return
	var n := Vector3(float(s.n[0]), float(s.n[1]), float(s.n[2]))
	var u := Vector3(float(s.u[0]), float(s.u[1]), float(s.u[2]))
	var r := u.cross(n)
	var size := float(s.get("s", 1.0))
	var pos := Vector3(float(s.x), float(s.y), float(s.z)) + n * (0.009 + 0.0007 * (items.size() % 6))
	var mi := MeshInstance3D.new()
	var q := QuadMesh.new()
	q.size = Vector2(size, size)
	mi.mesh = q
	mi.material_override = _mat(id)
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(mi)
	mi.global_transform = Transform3D(Basis(r, u, n), pos)
	mi.visible = _visible_for(int(s.get("pid", 0)))
	items.append({"s": s, "node": mi})
	if OS.get_cmdline_user_args().has("--spraylog"): print("SPRAY ADD %s pid=%d at=%s n=%s size=%.2f" % [id, int(s.get("pid", 0)), pos, n, size])
	if view != null and int(s.get("pid", 0)) == view.me: used += 1
	if fresh:
		# aparece como tinta a sair da lata: cresce um pouco e ganha cor em 0,3 s
		mi.scale = Vector3(0.82, 0.82, 1.0)
		mi.transparency = 1.0
		var tw := mi.create_tween().set_parallel()
		tw.tween_property(mi, "scale", Vector3.ONE, 0.3).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_CUBIC)
		tw.tween_property(mi, "transparency", 0.0, 0.25)
		if mi.visible: Sfx.play_at(self, pos, "spray", -4.0, 28.0)

func set_list(list: Array) -> void:
	clear()
	for s in list: if s is Dictionary: add(s, false)

func clear() -> void:
	for it in items: (it.node as Node).queue_free()
	items.clear()
	used = 0

static func _mat(id: String) -> StandardMaterial3D:
	if _mats.has(id): return _mats[id]
	var m := StandardMaterial3D.new()
	m.albedo_texture = Cosmetics.spray_tex(id)
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.roughness = 0.95
	m.specular_mode = BaseMaterial3D.SPECULAR_DISABLED
	m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
	m.render_priority = 1
	_mats[id] = m
	return m
