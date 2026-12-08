extends Node
## Verificação da manga do modelo do agente na 1.ª pessoa: em repouso, a ponta da manga tem de chegar ao pulso
## (sem vazio entre a manga e a mão). Uso: godot --headless --path game -- --dev=slcheck
func _ready() -> void:
	var fails := 0
	for ag in Data.agents:
		var f := FPArmsModel.new(ag.look)
		add_child(f)
		var sk := f.skel
		var sl: MeshInstance3D = f.sleeve
		if sl == null: print("SL ", ag.key, " sem manga"); continue
		var a: Array = sl.mesh.surface_get_arrays(0)
		var V: PackedVector3Array = a[Mesh.ARRAY_VERTEX]; var B: PackedInt32Array = a[Mesh.ARRAY_BONES]; var W: PackedFloat32Array = a[Mesh.ARRAY_WEIGHTS]
		var used := {}
		for i in (a[Mesh.ARRAY_INDEX] as PackedInt32Array): used[i] = true
		var per := B.size() / V.size()
		var skin := sl.skin
		for side in ["Right", "Left"]:
			var hand := sk.get_bone_global_rest(sk.find_bone(side + "Hand")).origin
			var elbow := sk.get_bone_global_rest(sk.find_bone(side + "LowerArm")).origin
			var far := -9.0; var rad := 0.0; var n := 0
			for v in used:
				var p := Vector3.ZERO
				for j in per:
					var w := W[v * per + j]
					if w <= 0.0: continue
					var bi := sk.find_bone(skin.get_bind_name(B[v * per + j]))
					p += (sk.get_bone_global_rest(bi) * skin.get_bind_pose(B[v * per + j]) * V[v]) * w
				var ax := (hand - elbow).normalized()
				var t := (p - elbow).dot(ax) / elbow.distance_to(hand)
				if t < 0.5 or t > 1.3: continue
				var r := ((p - elbow) - ax * (p - elbow).dot(ax)).length()
				if r > 0.12: continue
				n += 1
				if t > far: far = t; rad = r
			print("SL %-8s %-5s pontos %4d  ponta da manga a %.0f%% do antebraço (100%% = pulso), raio %.1f cm" % [ag.key, side, n, far * 100.0, rad * 100.0])
			if far < 0.97 or far > 1.06: fails += 1
		f.queue_free()
	print("SLEEVE OK" if fails == 0 else "SLEEVE: %d braços com a manga curta" % fails)
	get_tree().quit()
