class_name CrouchLift
extends SkeletonModifier3D
## Agachamento menos fundo nos outros jogadores: aproxima a anca e as pernas da pose de pé, para a cabeça ficar à
## altura dos olhos de quem está agachado (config.json eyeCrouch) e dentro da hitbox da cabeça. Sem isto a
## animação ajoelhava tanto que a cabeça visível ficava 25 cm abaixo da hitbox: acertar na cabeça contava corpo.

const BONES := ["Hips", "LeftUpperLeg", "RightUpperLeg", "LeftLowerLeg", "RightLowerLeg", "LeftFoot", "RightFoot"]
static var lift := 0.31
var amount := 0.0
var _ref := {}      # osso -> [posição, rotação] da pose de pé

func setup(idle: Animation, sk: Skeleton3D) -> void:
	if idle == null: return
	for t in idle.get_track_count():
		var bn := str(idle.track_get_path(t)).get_slice(":", 1)
		if not bn in BONES: continue
		var i := sk.find_bone(bn)
		if i < 0: continue
		if not _ref.has(i): _ref[i] = [sk.get_bone_pose_position(i), sk.get_bone_pose_rotation(i)]
		match idle.track_get_type(t):
			Animation.TYPE_POSITION_3D: _ref[i][0] = idle.position_track_interpolate(t, 0.0)
			Animation.TYPE_ROTATION_3D: _ref[i][1] = idle.rotation_track_interpolate(t, 0.0)

func _process_modification() -> void:
	if amount <= 0.001 or _ref.is_empty(): return
	var sk := get_skeleton()
	if sk == null: return
	var k := lift * clampf(amount, 0.0, 1.0)
	for i in _ref:
		sk.set_bone_pose_position(i, sk.get_bone_pose_position(i).lerp(_ref[i][0], k))
		sk.set_bone_pose_rotation(i, sk.get_bone_pose_rotation(i).slerp(_ref[i][1], k))
