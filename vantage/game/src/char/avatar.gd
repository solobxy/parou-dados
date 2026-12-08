class_name Avatar
extends Node3D
## A character body: Quaternius Universal Base Character + clothing from CharKit (one skinned mesh),
## retargeted Quaternius animations, held item. Used for remote players, NPCs, clerks, drivers, previews
## and (arms only) the first-person view model.
## Accepts a full look (see CharKit) or a legacy skin name (deterministic look for NPCs).

const HEIGHT := 1.78
static var _lib: AnimationLibrary

var model: Node3D
var skel: Skeleton3D
var mesh: MeshInstance3D
var anim: AnimationPlayer
var hand: BoneAttachment3D
var held_node: Node3D
var held_key := ""
var cur := ""
var skin = ""          # the look this avatar shows (Dictionary) or the legacy name it came from
var look := {}
var sex := ""
var crew_col := Color(0, 0, 0, 0)
var _key := ""
var lod := true
var sync := false        # build the mesh right away (first-person arms, previews); otherwise on a worker thread

static func lib() -> AnimationLibrary:
	if _lib == null: _lib = load("res://assets/anims/lib.res")
	return _lib

func _init(look_or_skin = "humanMaleA", crew := Color(0, 0, 0, 0), with_lod := true, now := false) -> void:
	lod = with_lod
	sync = now
	crew_col = crew
	anim = AnimationPlayer.new()
	add_child(anim)
	anim.playback_default_blend_time = 0.18
	set_look(look_or_skin)

func _make_body(s: String) -> void:
	if model:
		if held_node and held_node.get_parent(): held_node.get_parent().remove_child(held_node)
		model.queue_free()
		remove_child(model)
	sex = s
	model = CharKit.instance_skeleton(s)
	_arm_rest = {}
	add_child(model)
	skel = model.find_child("GeneralSkeleton", true, false)
	mesh = MeshInstance3D.new()
	mesh.name = "body"
	skel.add_child(mesh)
	mesh.skin = CharKit.skin_of(s)
	mesh.skeleton = mesh.get_path_to(skel)
	anim.root_node = anim.get_path_to(model)
	if anim.has_animation_library(""): anim.remove_animation_library("")
	anim.add_animation_library("", lib())
	hand = BoneAttachment3D.new()
	hand.bone_name = "RightHand"
	skel.add_child(hand)
	if held_node: _attach_held()
	if cur != "" and anim.has_animation(cur): anim.play(cur)

## Shows a look (Dictionary) or a legacy skin name. Cheap when nothing changed.
func set_look(look_or_skin, crew := Color(0, 0, 0, 0)) -> void:
	if crew.a > 0.0: crew_col = crew
	var l := CharKit.normalize(look_or_skin)
	var col := crew_col if crew_col.a > 0.0 else Color(0.85, 0.2, 0.2)
	var k := CharKit.key_of(l, col, lod)
	if k == _key: return
	_key = k
	skin = look_or_skin
	look = l
	var s: String = l.get("b", "m")
	if s != "m" and s != "f": s = "m"
	if model == null or s != sex: _make_body(s)
	var mdl := str(l.get("mdl", ""))
	var cm := CharKit.agent_model(mdl)
	if not cm.is_empty():
		mesh.mesh = cm.mesh; mesh.skin = CharKit.agent_skin(mdl, sex); mesh.material_override = cm.mat
		_fit_arms(CharKit.arm_fit(mdl))
		return
	_fit_arms({})
	mesh.skin = CharKit.skin_of(sex); mesh.material_override = null
	if sync or CharKit.is_cached(l, col, lod):
		mesh.mesh = CharKit.build(l, col, lod)
		return
	# static callback with a weak reference: the avatar may be freed before its mesh is ready
	CharKit.build_async(l, col, lod, Avatar._apply_mesh.bind(weakref(self), k))

## Desce o ombro (e com ele o cotovelo, a mão e os dedos) para dentro do braço da malha do agente, o mesmo desvio que
## CharKit.agent_skin pôs nos binds: em repouso nada mexe, mas o braço passa a rodar em volta do eixo certo.
## As animações só têm posição na anca, por isso o repouso e a pose do braço ficam com este valor.
var _arm_rest := {}      # osso -> repouso original (o esqueleto é deste avatar)
func _fit_arms(fit: Dictionary) -> void:
	if skel == null: return
	for side in ["r", "l"]:
		var b := skel.find_bone(("Right" if side == "r" else "Left") + "UpperArm")
		if b < 0: continue
		if not _arm_rest.has(b): _arm_rest[b] = skel.get_bone_rest(b)
		var r: Transform3D = _arm_rest[b]
		var t := r
		if fit.has(side):
			var par := skel.get_bone_parent(b)
			var P := skel.get_bone_global_rest(par) if par >= 0 else Transform3D()
			var sk0 := CharKit.skin_of(sex)
			var M := Transform3D()      # espaço da malha -> espaço do esqueleto (quase identidade)
			for i in sk0.get_bind_count():
				if sk0.get_bind_name(i) == skel.get_bone_name(b): M = (P * r) * sk0.get_bind_pose(i); break
			t.origin += P.basis.inverse() * (M.basis * (fit[side] as Vector3))
		skel.set_bone_rest(b, t)
		skel.set_bone_pose_position(b, t.origin)

static func _apply_mesh(m: ArrayMesh, wr: WeakRef, want: String) -> void:
	var a = wr.get_ref()
	if a != null and a._key == want and is_instance_valid(a.mesh): a.mesh.mesh = m

func set_skin(s) -> void:
	set_look(s)

func set_crew_color(c: Color) -> void:
	if c.is_equal_approx(crew_col): return
	crew_col = c
	_key = ""
	set_look(skin)

func play(a: String, speed := 1.0, blend := -1.0) -> void:
	if a == cur and anim.is_playing():
		anim.speed_scale = speed
		return
	if not anim.has_animation(a): return
	cur = a
	anim.play(a, blend, speed)

func one_shot(a: String, then := "idle", speed := 1.0) -> void:
	if not anim.has_animation(a): return
	cur = a
	anim.play(a, 0.1, speed)
	var len := anim.get_animation(a).length / maxf(0.01, speed)
	get_tree().create_timer(len * 0.95).timeout.connect(func():
		if cur == a: play(then))

## Puts an item model in the right hand (or clears it).
func hold(k: String) -> void:
	if k == held_key: return
	held_key = k
	if held_node: held_node.queue_free()
	held_node = null
	if k == "": return
	var n := WeaponModels.held(k)
	if n == null: return
	held_node = n
	# attachment space is in model scale: undo it so props keep metric size
	n.scale = n.scale / CharKit.SCALE
	n.position = n.position / CharKit.SCALE
	_attach_held()

func _attach_held() -> void:
	hand.add_child(held_node)
