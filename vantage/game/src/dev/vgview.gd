extends Node3D
## Vanguard (modelo do Meshy) na 1.ª pessoa e em volta: anca, ADS (zoom da arma), inspeção, recarga e 4 ângulos 3/4.
## Uso: xvfb-run godot --path game -- --dev=vgview --out=/pasta --tag=new [--key=vanguard]
func _ready() -> void:
	var out := "user://shots"; var tag := "new"; var key := "vanguard"
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--out="): out = a.substr(6)
		if a.begins_with("--tag="): tag = a.substr(6)
		if a.begins_with("--key="): key = a.substr(6)
	DirAccess.make_dir_recursive_absolute(out)
	var lv := Level.new(); add_child(lv); lv.build(Data.map, 1)
	var cam := Camera3D.new(); cam.fov = float(Settings.get_v("fov")); cam.keep_aspect = Camera3D.KEEP_WIDTH
	add_child(cam); cam.current = true
	cam.position = Vector3(44.8, 1.62, 12.5); cam.look_at(Vector3(20, 1.5, 6), Vector3.UP)
	var arms := ViewArms.new(Data.agents[0].look)
	cam.add_child(arms)
	arms.key = "pulse"
	await get_tree().create_timer(0.8).timeout
	arms.key = key
	var save := func(nm: String) -> void:
		await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png("%s/%s_%s.png" % [out, tag, nm])
	await get_tree().create_timer(1.6).timeout
	await save.call("hip")
	var w: Dictionary = Data.weapon_by_key[key]
	var zf := float(w.ads.zoom) if w.has("ads") else 1.0
	cam.fov = rad_to_deg(2.0 * atan(tan(deg_to_rad(float(Settings.get_v("fov"))) / 2.0) / zf))
	await get_tree().create_timer(0.4).timeout
	await save.call("ads")
	cam.fov = float(Settings.get_v("fov"))
	arms.inspect()
	await get_tree().create_timer(1.0).timeout
	await save.call("inspect")
	await get_tree().create_timer(2.5).timeout
	arms.reload(2.5)
	await get_tree().create_timer(1.0).timeout
	await save.call("reload")
	await get_tree().create_timer(1.2).timeout
	await save.call("rack")   # fim da recarga: ferrolho / corrediça puxados (modelos com peças)
	await get_tree().create_timer(1.0).timeout
	arms.recoil(1.0)
	await get_tree().process_frame
	await save.call("fire")
	# 3/4 em volta: a arma sozinha, à frente de uma câmara própria
	arms.visible = false
	var gun := WeaponModels.make(key)
	var stand := Node3D.new(); add_child(stand)
	var at := Vector3(40.0, 25.0, 10.0)   # no ar, com o céu atrás (sem paredes)
	stand.position = at
	stand.add_child(gun)
	var aabb := AABB()
	for mi in gun.find_children("*", "MeshInstance3D", true, false):
		var bb: AABB = (mi as MeshInstance3D).transform * (mi as MeshInstance3D).get_aabb()
		aabb = bb if aabb.size == Vector3.ZERO else aabb.merge(bb)
	gun.position = -aabb.get_center()
	var tc := Camera3D.new(); tc.fov = 30; add_child(tc)
	var dist := maxf(aabb.size.z, aabb.size.y * 1.6) * 1.45 + 0.2
	tc.position = at + Vector3(dist, dist * 0.16, 0.0); tc.look_at(at, Vector3.UP); tc.current = true
	var key_l := OmniLight3D.new(); key_l.position = at + Vector3(1.2, 1.0, 0.8); key_l.omni_range = 5; key_l.light_energy = 1.5; add_child(key_l)
	var fill := OmniLight3D.new(); fill.position = at + Vector3(1.0, -0.2, -1.2); fill.omni_range = 5; fill.light_energy = 0.7; add_child(fill)
	var i := 0
	for yaw in [0.0, 35.0, 145.0, 180.0]:
		stand.rotation_degrees = Vector3(0, yaw, 0)
		await get_tree().create_timer(0.3).timeout
		await save.call("turn%d" % i)
		i += 1
	print("VGVIEW FIM ", aabb)
	get_tree().quit()
