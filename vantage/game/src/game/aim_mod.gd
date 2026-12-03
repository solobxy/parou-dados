class_name AimMod
extends SkeletonModifier3D
## Dobra o tronco para cima/baixo conforme o jogador aponta e roda-o para a mira quando as pernas vão para
## outro lado (andar de lado ou para trás), repartido pela coluna.

var pitch := 0.0
var yaw := 0.0
const BONES := ["Spine", "Chest", "UpperChest"]
var _ids: Array[int] = []

func _process_modification() -> void:
	var sk := get_skeleton()
	if sk == null: return
	if _ids.is_empty():
		for b in BONES: _ids.append(sk.find_bone(b))
	var per := -pitch / float(_ids.size()) * 0.85
	var per_y := yaw / float(_ids.size())
	for i in _ids:
		if i < 0: continue
		var g := sk.get_bone_global_pose(i)
		g.basis = Basis(Vector3.UP, per_y) * Basis(Vector3.RIGHT, per) * g.basis
		sk.set_bone_global_pose(i, g)
