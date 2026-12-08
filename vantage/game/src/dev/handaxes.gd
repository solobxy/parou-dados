extends Node3D
## Onde ficam pulso, nós dos dedos e polegar da mão direita no espaço da arma (frente = -z, cima = +y, direita = +x)
func _ready():
	var cam := Camera3D.new(); add_child(cam)
	var va := ViewArms.new(Data.agent_by_key["kairo"].look); cam.add_child(va); va.set_process(false)
	var sk := va.av.skel
	var posed := {}
	sk.skeleton_updated.connect(func(): for i in sk.get_bone_count(): posed[sk.get_bone_name(i)] = sk.global_transform * sk.get_bone_global_pose(i).origin)
	for k in ["vanguard", "pulse"]:
		va.key = k; va._set_item(); va._swap = 0.0
		for i in 3:
			va._place_item(); sk.advance(0.0); await get_tree().process_frame
		var inv := va.item.global_transform.affine_inverse()
		var s := va.spec(k)
		print("AXES %s grip(model)=%s axis=%s" % [k, s.r[0], s.r[1]])
		var vinv := va.global_transform.affine_inverse()
		print("   VIEW grip %s  L %s  muzzle %s  stock z %s  reach %.3f  holder scale %.3f" % [(va._holder() * (s.r[0] as Vector3)).snapped(Vector3.ONE * 0.001), (va._holder() * (s.l[0] as Vector3)).snapped(Vector3.ONE * 0.001) if s.has("l") else "-", (va._holder() * (s.get("muzzle", Vector3(0,0,-0.6)) as Vector3)).snapped(Vector3.ONE * 0.001), (va._holder() * Vector3(0,0,0.45)).z, va._reach_len, va._holder().basis.get_scale().x])
		for b in ["RightUpperArm", "RightLowerArm", "RightHand", "RightMiddleProximal"]:
			print("   VIEW %-18s %s" % [b, (vinv * posed[b]).snapped(Vector3.ONE * 0.001)])
		for b in ["RightHand", "RightIndexProximal", "RightLittleProximal", "RightMiddleDistal", "RightThumbDistal", "RightLowerArm"]:
			if posed.has(b): print("   %-20s %s" % [b, (inv * posed[b]).snapped(Vector3.ONE * 0.001)])
	get_tree().quit()
