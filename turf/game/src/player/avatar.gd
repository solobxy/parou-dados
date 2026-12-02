class_name Avatar
extends Node3D
## A character body: Kenney model, skin texture (outfit), retargeted Quaternius animations, held item.
## Used for remote players, NPCs and (arms only) the first-person view model.

const HEIGHT := 1.78
static var _lib: AnimationLibrary
static var _scene: PackedScene
static var _scale := 0.0
static var _skins := {}

var model: Node3D
var skel: Skeleton3D
var mesh: MeshInstance3D
var anim: AnimationPlayer
var hand: BoneAttachment3D
var held_node: Node3D
var held_key := ""
var cur := ""
var skin := ""

static func lib(sk: Skeleton3D = null) -> AnimationLibrary:
	if _lib == null:
		var src: AnimationLibrary = load("res://assets/anims/lib.res")
		_lib = src
		if sk: _lib = _fix_hips(src, sk)
	return _lib

## The retargeted clips move Hips as if it were the root, but in the Kenney rig Hips hangs under HipsCtrl:
## shift the Hips position track by HipsCtrl's rest offset so feet land on the ground.
static func _fix_hips(src: AnimationLibrary, sk: Skeleton3D) -> AnimationLibrary:
	var hi := sk.find_bone("Hips")
	var par := sk.get_bone_parent(hi)
	if hi < 0 or par < 0: return src
	var off: Vector3 = sk.get_bone_global_rest(par).origin / maxf(0.0001, sk.motion_scale)
	var out := AnimationLibrary.new()
	for n in src.get_animation_list():
		var an: Animation = src.get_animation(n).duplicate(true)
		for t in an.get_track_count():
			if an.track_get_type(t) == Animation.TYPE_POSITION_3D and str(an.track_get_path(t)).ends_with(":Hips"):
				for k in an.track_get_key_count(t):
					an.track_set_key_value(t, k, (an.track_get_key_value(t, k) as Vector3) - off)
		out.add_animation(n, an)
	return out

func _init(skin_name := "humanMaleA") -> void:
	if _scene == null: _scene = load("res://assets/chars/character.fbx")
	model = _scene.instantiate()
	add_child(model)
	skel = model.find_child("GeneralSkeleton", true, false)
	mesh = model.find_child("characterMedium", true, false)
	anim = AnimationPlayer.new()
	add_child(anim)
	anim.root_node = anim.get_path_to(model)
	anim.add_animation_library("", lib(skel))
	anim.playback_default_blend_time = 0.18
	if _scale == 0.0: _scale = _measure()
	model.scale = Vector3.ONE * _scale
	set_skin(skin_name)
	hand = BoneAttachment3D.new()
	hand.bone_name = "RightHand"
	skel.add_child(hand)

func _measure() -> float:
	# head bone height in the rest pose -> scale so the eyes sit at ~1.65 m
	var i := skel.find_bone("Head")
	var acc := Transform3D.IDENTITY
	var n: Node = skel
	while n != model and n is Node3D:
		acc = (n as Node3D).transform * acc
		n = n.get_parent()
	var y := (acc * skel.get_bone_global_rest(i)).origin.y
	return 1.58 / maxf(0.01, y)

func set_skin(s: String) -> void:
	if s == skin: return
	skin = s
	if not _skins.has(s):
		var m := StandardMaterial3D.new()
		var path := "res://assets/chars/%s.png" % s
		m.albedo_texture = load(path if ResourceLoader.exists(path) else "res://assets/chars/humanMaleA.png")
		m.roughness = 0.85
		m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
		_skins[s] = m
	mesh.material_override = _skins[s]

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
	var n := Props.held(k)
	if n == null: return
	held_node = n
	hand.add_child(n)
	# attachment space is in model scale: undo it so props keep metric size
	n.scale = n.scale / _scale
	n.position = n.position / _scale
