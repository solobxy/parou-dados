extends Node3D
## Capturas do mapa sem servidor: vários pontos de vista (spawns, sites, mid) à altura dos olhos.
func _ready() -> void:
	var lv := Level.new()
	add_child(lv)
	lv.build(Data.map, 2)
	# portas e paredes de tábuas (ADEGA) como começam a ronda
	var dv := DoorsView.new()
	add_child(dv)
	dv.build(Data.map)
	var cam := Camera3D.new()
	cam.fov = 103; cam.keep_aspect = Camera3D.KEEP_WIDTH; cam.far = 220
	add_child(cam)
	cam.current = true
	var m: Dictionary = Data.map.meta
	var views := []
	for k in ["atk", "def"]:
		var b: Array = m.buy[k]
		views.append([Vector3((b[0] + b[2]) / 2.0, 1.62, (b[1] + b[3]) / 2.0), k])
	for k in m.sites:
		var r: Array = m.sites[k]
		views.append([Vector3((r[0] + r[2]) / 2.0, 1.62, (r[1] + r[3]) / 2.0), "site" + k])
	views.append([Vector3(0, 1.62, 0), "mid"])
	# --look=x,y,z,tx,ty,tz[;...]: só estes pontos de vista (posição e alvo)
	var looks := {}
	var out := "/home/claude/shots/map_"
	# --callouts: uma vista por callout (à altura dos olhos, em cima do chão que lá houver), virada para a direção mais
	# aberta; --dirs=N: N vistas por callout (à volta, de 360/N em 360/N graus). Escolher o mapa com --map=KILN.
	var by_call := false
	var dirs := 1
	for a in OS.get_cmdline_user_args():
		if a == "--callouts": by_call = true
		if a.begins_with("--dirs="): dirs = maxi(1, int(a.substr(7)))
	if by_call:
		views.clear()
		var W: SimWorld = Data.world
		for c in m.get("callouts", []):
			var x := float(c[1]); var z := float(c[2])
			var hit := W.ray(x, 4.6, z, 0, -1, 0, 9.0)
			var fy := 0.0 if hit > 9.0 else 4.6 - hit
			var eye := Vector3(x, fy + 1.62, z)
			var best_a := 0.0; var best_d := -1.0
			for k in 16:
				var ang := TAU * k / 16.0
				var d := W.ray(eye.x, eye.y, eye.z, sin(ang), 0, cos(ang), 120.0)
				if d > best_d: best_d = d; best_a = ang
			for k in dirs:
				var ang := best_a + TAU * k / dirs
				var nm := str(c[0]).to_lower().replace(" ", "_") + ("" if dirs == 1 else "_%d" % k)
				views.append([eye, nm])
				looks[views.size() - 1] = eye + Vector3(sin(ang), -0.08, cos(ang)) * 10.0
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--out="): out = a.substr(6)   # prefixo dos ficheiros (pasta + início do nome)
		if a.begins_with("--fov="): cam.fov = float(a.substr(6))   # vistas aéreas (arte do cartão do mapa)
		if a.begins_with("--look="):
			views.clear()
			for q in a.substr(7).split(";"):
				var f := q.split_floats(",")
				views.append([Vector3(f[0], f[1], f[2]), "look%d" % views.size()])
				looks[views.size() - 1] = Vector3(f[3], f[4], f[5])
	var i := 0
	for v in views:
		cam.position = v[0]
		# olhar para o centro do mapa (ou para o lado, se for o centro)
		var tgt: Vector3 = looks.get(i, Vector3(0, 1.4, 0) if v[0].length() > 5.0 else Vector3(20, 1.4, 5))
		cam.look_at(tgt, Vector3.UP)
		await get_tree().create_timer(1.5).timeout
		await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png(out + "%d_%s.png" % [i, v[1]])
		i += 1
	print("SHOTS ", i)
	get_tree().quit()
