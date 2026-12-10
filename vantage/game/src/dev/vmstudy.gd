extends Node3D
## Estudo da arma na mão (vista do jogador), fotograma a fotograma, num cenário simples (rápido no llvmpipe):
## cada estado congela a animação num ponto (sacar, inspecionar, apontar) e grava a imagem inteira.
## Uso: xvfb-run -a godot --path . --rendering-method mobile --resolution 1280x720 -- --dev=vmstudy --set=knife [--out=/tmp/vms]
## Conjuntos: knife (faca de base: parada, sacar, inspecionar), skins (facas com skin: sacar e inspecionar),
## guns (inspeção das armas), ads (entrar a apontar: espingarda, SMG, sniper). --keys=a,b muda as armas.
var cam: Camera3D
var va: ViewArms

func _ready() -> void:
	var out := "/tmp/vms"
	var set_name := "knife"
	var keys: Array = []
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--out="): out = a.substr(6)
		if a.begins_with("--set="): set_name = a.substr(6)
		if a.begins_with("--keys="): keys = Array(a.substr(7).split(","))
	DirAccess.make_dir_recursive_absolute(out)
	var env := WorldEnvironment.new()
	var e := Environment.new()
	e.background_mode = Environment.BG_COLOR
	e.background_color = Color(0.55, 0.62, 0.7)
	e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	e.ambient_light_color = Color(0.75, 0.75, 0.78)
	e.ambient_light_energy = 0.9
	env.environment = e
	add_child(env)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-50, -30, 0)
	sun.light_energy = 1.2
	add_child(sun)
	var floor_ := MeshInstance3D.new()
	var pm := PlaneMesh.new(); pm.size = Vector2(60, 60)
	floor_.mesh = pm
	var fm := StandardMaterial3D.new(); fm.albedo_color = Color(0.62, 0.5, 0.38)
	floor_.material_override = fm
	add_child(floor_)
	var box := MeshInstance3D.new()
	var bm := BoxMesh.new(); bm.size = Vector3(2, 1.2, 1.2)
	box.mesh = bm; box.position = Vector3(0.5, 0.6, -7)
	add_child(box)
	cam = Camera3D.new(); cam.fov = float(Settings.get_v("fov")); cam.keep_aspect = Camera3D.KEEP_WIDTH; cam.near = 0.02
	cam.position = Vector3(0, 1.62, 0)
	add_child(cam); cam.current = true
	va = ViewArms.new(Data.agent_by_key["kairo"].look)
	cam.add_child(va)
	va.set_process(false)
	var states: Array = []   # [nome, chave, skin, {campo: valor}]
	match set_name:
		"knife":
			states.append(["idle", "edge", "", {}])
			for u in [0.0, 0.12, 0.25, 0.4, 0.6, 0.85]: states.append(["draw%02d" % int(u * 100), "edge", "", {"_draw_k": u}])
			for u in [0.1, 0.2, 0.35, 0.5, 0.65, 0.8, 0.92]: states.append(["insp%02d" % int(u * 100), "edge", "", {"_inspect": u, "_ivar": 0}])
			states.append(["stab35", "edge", "", {"_swing": 0.35}])
		"lh":
			# mão esquerda de guarda com a faca: candidatos de posição e rotação do antebraço
			for c in [[Vector3(-0.22, -0.3, -0.3), 90.0], [Vector3(-0.28, -0.3, -0.3), 90.0], [Vector3(-0.22, -0.34, -0.26), 90.0],
					[Vector3(-0.3, -0.34, -0.34), 90.0], [Vector3(-0.2, -0.32, -0.36), 90.0], [Vector3(-0.26, -0.28, -0.24), 75.0]]:
				states.append(["lh_%d_%d_%d_r%d" % [int(c[0].x * 100), int(-c[0].y * 100), int(-c[0].z * 100), int(c[1])], "edge", "", {"@lh": c[0], "@roll": c[1]}])
		"kpose":
			# pose da faca no ecrã: candidatos (deslocamento, rotação) somados à VM_POSE atual
			var b: Array = ViewArms.VM_POSE["edge"]
			for c in [[Vector3(0, 0.07, 0), Vector3.ZERO], [Vector3(-0.04, 0.08, 0.0), Vector3(0, 0, 0)], [Vector3(-0.03, 0.07, 0.03), Vector3(0, 0, -10)],
					[Vector3(-0.03, 0.08, 0.0), Vector3(0, 6, -6)], [Vector3(-0.05, 0.1, 0.03), Vector3(5, 0, -8)], [Vector3(0.0, 0.06, -0.04), Vector3(0, 0, -6)]]:
				states.append(["kp_%d_%d_%d_r%d_%d_%d" % [int(c[0].x * 100), int(c[0].y * 100), int(c[0].z * 100), int(c[1].x), int(c[1].y), int(c[1].z)],
					"edge", "", {"@pose": [b[0] + c[0], b[1] + c[1], b[2]]}])
		"scope":
			for c in [[0.3, 1.2, 0.02], [0.4, 1.4, 0.03]]:
				for k in ["kestrel", "longbow"]:
					for u in [0.4, 0.9]:
						states.append(["sc_%s_d%d_s%d_k%d" % [k, int(c[0] * 100), int(c[1] * 10), int(u * 100)], k, "", {"ads_k": u, "@scope": c}])
		"skins":
			var sk: Array = keys if not keys.is_empty() else ["regalia:edge", "redline:edge", "voidglass:edge", "midas:edge", "synth:edge"]
			for s in sk:
				var nm := str(s).split(":")[0]
				states.append(["%s_idle" % nm, "edge", s, {}])
				for u in [0.15, 0.35, 0.55, 0.75]: states.append(["%s_draw%02d" % [nm, int(u * 100)], "edge", s, {"_draw_k": u}])
				for u in [0.3, 0.5]: states.append(["%s_insp%02d" % [nm, int(u * 100)], "edge", s, {"_inspect": u, "_ivar": 0}])
		"guns":
			var gk: Array = keys if not keys.is_empty() else ["pulse", "vanguard", "hornet", "kestrel"]
			for k in gk:
				states.append(["%s_idle" % k, k, "", {}])
				for u in [0.12, 0.25, 0.4, 0.55, 0.7, 0.85]: states.append(["%s_insp%02d" % [k, int(u * 100)], k, "", {"_inspect": u}])
		"ads":
			var ak: Array = keys if not keys.is_empty() else ["vanguard", "hornet", "kestrel", "longbow"]
			for k in ak:
				for u in [0.0, 0.3, 0.6, 1.0]: states.append(["%s_ads%03d" % [k, int(u * 100)], k, "", {"ads_k": u}])
	var i := 0
	for st in states:
		await _pose(st)
		await RenderingServer.frame_post_draw
		await RenderingServer.frame_post_draw
		var im := get_viewport().get_texture().get_image()
		im.resize(im.get_width() / 2, im.get_height() / 2)
		im.save_png("%s/%02d_%s.png" % [out, i, st[0]])
		i += 1
	print("VMSTUDY FIM ", i)
	get_tree().quit()

func _pose(st: Array) -> void:
	var k: String = st[1]
	va.skins = {k: st[2]} if str(st[2]) != "" else {}
	va.key = k
	if (st[3] as Dictionary).has("@pose"):
		ViewArms.POSE_OVERRIDE = {"edge": st[3]["@pose"]}
		ViewArms._spec_cache.clear()
	va._set_item(k)
	va._swap = 0.0
	va._draw_k = -1.0
	va._inspect = -1.0
	va._swing = -1.0
	va.ads_k = 0.0
	var f: Dictionary = st[3]
	for fk in f:
		if fk == "@lh": ViewArms.KNIFE_LH = f[fk]
		elif fk == "@roll": ViewArms.KNIFE_LH_ROLL = f[fk]
		elif fk == "@scope":
			ViewArms.SCOPE_D = f[fk][0]; ViewArms.SCOPE_SCALE = f[fk][1]; ViewArms.SCOPE_DROP = f[fk][2]
		elif fk == "@pose":
			ViewArms.POSE_OVERRIDE = {"edge": f[fk]}
			ViewArms._spec_cache.clear()
		else: va.set(fk, f[fk])
	va.ads = va.ads_k > 0.0
	va._aim_w = 0.0 if va._inspect >= 0.0 else 1.0
	var vp: Array = ViewArms.VM_POSE.get(k, [])
	va._sh_off = vp[2] if vp.size() >= 3 else Vector3.ZERO
	await get_tree().process_frame
	va._vm_fit()
	va._knife_anim(0.0)
	va._mag_update()
	va._parts_update(0.0)
	va.av.model.position = va._av_base + va._sh_off
	va._place_item()
	va.av.skel.advance(0.0)
