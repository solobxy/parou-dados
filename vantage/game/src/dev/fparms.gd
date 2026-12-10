extends Node3D
## Braços da 1.ª pessoa de cada agente (Vandal na mão, parado), para comparar mangas, luvas e pele com o corpo dele.
## Uso: xvfb-run -a godot --path game --rendering-method mobile --resolution 1280x576 -- --dev=fparms --out=/pasta [--key=vanguard]
func _ready() -> void:
	var out := "user://shots"; var key := "vanguard"
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--out="): out = a.substr(6)
		if a.begins_with("--key="): key = a.substr(6)
	DirAccess.make_dir_recursive_absolute(out)
	# --vm=vm_fov:70,vm_x:4 -> experimenta valores do VIEWMODEL só nesta execução (não grava as definições)
	var tag := ""
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--vm="):
			for kv in a.substr(5).split(","):
				var p := kv.split(":")
				Settings._v[p[0]] = float(p[1])
		if a.begins_with("--tag="): tag = a.substr(6)
		if a.begins_with("--armscale="): FPArmsModel.ARM_SCALE = float(a.substr(11))
		if a.begins_with("--depth="): ViewArms.VM_DEPTH = float(a.substr(8))   # arma mais funda (escala real), FOV da arma mais estreito
		# --pose=chave:px,py,pz,rx,ry,rz[,sx,sy,sz] -> experimenta uma pose de VM_POSE (dev/vmpose.gd) sem a gravar
		if a.begins_with("--pose="):
			var kp := a.substr(7).split(":")
			var f := Array(kp[1].split(",")).map(func(x): return float(x))
			var e := [Vector3(f[0], f[1], f[2]), Vector3(f[3], f[4], f[5])]
			if f.size() >= 9: e.append(Vector3(f[6], f[7], f[8]))
			if f.size() >= 12: e.append(Vector3(f[9], f[10], f[11]))
			ViewArms.POSE_OVERRIDE[kp[0]] = e
	var lv := Level.new(); add_child(lv); lv.build(Data.map, 1)
	var cam := Camera3D.new(); cam.fov = float(Settings.get_v("fov")); cam.keep_aspect = Camera3D.KEEP_WIDTH; cam.near = 0.02   # como em jogo (match_view)
	add_child(cam); cam.current = true
	cam.position = Vector3(44.8, 1.62, 12.5); cam.look_at(Vector3(20, 1.5, 6), Vector3.UP)
	var only := []
	for a in OS.get_cmdline_user_args(): if a.begins_with("--only="): only = a.substr(7).split(",")
	for ag in Data.agents:
		if not only.is_empty() and not only.has(ag.key): continue
		var arms := ViewArms.new(ag.look)
		cam.add_child(arms)
		# pose dos ossos já com o IK (fora deste sinal o esqueleto devolve a pose sem os modificadores)
		var posed := {}
		arms.av.skel.skeleton_updated.connect(func():
			for bi in arms.av.skel.get_bone_count(): posed[bi] = arms.av.skel.get_bone_global_pose(bi))
		for a in OS.get_cmdline_user_args(): if a.begins_with("--skin="): arms.skins = {key: a.substr(7)}
		arms.key = key
		if OS.get_cmdline_user_args().has("--nosleeve") and arms.av.sleeve: arms.av.sleeve.visible = false
		await get_tree().create_timer(1.6).timeout
		# --inspect=0.4: congela a inspeção nesse ponto (0..1) para ver se a arma bate na câmara
		for a in OS.get_cmdline_user_args():
			if a == "--ads":
				arms.ads = true
				await get_tree().create_timer(0.8).timeout
			if a.begins_with("--flourish="):
				arms._flourish = float(a.substr(11)); arms._fspeed = 0.0
				await get_tree().create_timer(0.5).timeout
			if a.begins_with("--inspect="):
				arms._inspect = float(a.substr(10)); arms._ispeed = 0.0
				await get_tree().create_timer(0.5).timeout
		await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png("%s/fp_%s_%s%s.png" % [out, ag.key, key, tag])
		if OS.get_cmdline_user_args().has("--wide"):
			# por trás e por cima do jogador: os dois braços inteiros
			var cw := Camera3D.new(); cw.fov = 80; cw.near = 0.005; add_child(cw)
			var cb := cam.global_transform.basis
			# a apontar a arma cresce à volta da mira e os braços com ela (ViewArms._ads_arms): vistas mais afastadas,
			# a olhar para o meio entre as duas pegas, e uma de baixo para ver o cotovelo direito
			var ad := OS.get_cmdline_user_args().has("--ads")
			var views := [[Vector3(0.0, 0.10, 0.16), "back"], [Vector3(0.22, -0.02, -0.12), "side"]]
			if ad: views = [[Vector3(0.04, 0.1, 0.24), "back"], [Vector3(0.3, -0.1, -0.02), "side"], [Vector3(0.12, -0.3, -0.06), "below"]]
			for vv in views:
				cw.global_position = cam.global_position + cb * vv[0]
				cw.look_at(cam.global_position + cb * (Vector3(0.0, -0.14, 0.0) if ad else Vector3(0.03, -0.09, -0.16)), cb.y)
				cw.current = true
				await get_tree().process_frame
				await RenderingServer.frame_post_draw
				get_viewport().get_texture().get_image().save_png("%s/wide_%s_%s_%s.png" % [out, ag.key, key, vv[1]])
			cam.current = true; cw.queue_free()
		var lh := OS.get_cmdline_user_args().has("--lhand")
		if OS.get_cmdline_user_args().has("--hand") or lh:
			# uma mão de perto, de 3 lados (--hand direita, --lhand esquerda)
			var sk: Skeleton3D = arms.av.skel
			var hb := sk.find_bone("LeftHand" if lh else "RightHand")
			var hp := sk.global_transform * (posed.get(hb, sk.get_bone_global_pose(hb)) as Transform3D).origin
			var c2 := Camera3D.new(); c2.fov = 30; c2.near = 0.005; add_child(c2)
			var i := 0
			for off in ([Vector3(-0.06, 0.02, 0.0), Vector3(0.02, 0.03, -0.07), Vector3(0.0, -0.06, 0.02)] if lh else [Vector3(0.06, 0.02, 0.0), Vector3(-0.02, 0.03, -0.07), Vector3(0.0, -0.06, 0.02)]):
				c2.global_position = hp + cam.global_transform.basis * (off * arms.scale.x * 7.0)
				c2.look_at(hp, cam.global_transform.basis.y)
				c2.current = true
				await get_tree().process_frame
				await RenderingServer.frame_post_draw
				get_viewport().get_texture().get_image().save_png("%s/hand_%s_%s%s_%d.png" % [out, ag.key, key, "L" if lh else "R", i]); i += 1
			cam.current = true; c2.queue_free()
		arms.queue_free()
		await get_tree().process_frame
	print("FPARMS OK")
	get_tree().quit()
