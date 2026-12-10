extends Node3D
## Gun buddies na 1.ª pessoa: cada arma com uma buddy, parada (a pender) e logo a seguir a uma viragem rápida da
## câmara (a balançar). Grava /tmp/buddyview_<arma>_<rest|swing>.png e uma folha com todas (/tmp/buddyview.png).
## Uso: xvfb-run -a godot --path . --rendering-method mobile --resolution 1280x720 -- --dev=buddyview [--bv=pulse:dog_tag,...]
var PAIRS := [["pulse", "dog_tag"], ["verdict", "temple_bell"], ["hornet", "cherry_bomb"], ["vanguard", "honey_jar"], ["phase", "flask"], ["longbow", "lighthouse"], ["bruiser", "snake_eyes"], ["titan", "mini_spike"]]

func _ready() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--bv="):
			PAIRS = []
			for p in a.substr(5).split(","): PAIRS.append(p.split(":"))
	var lv := Level.new(); add_child(lv); lv.build(Data.map, 1)
	var cam := Camera3D.new(); cam.fov = 80; cam.keep_aspect = Camera3D.KEEP_WIDTH; cam.near = 0.02
	add_child(cam); cam.current = true
	cam.position = Vector3(44.8, 1.62, 12.5); cam.look_at(Vector3(20, 1.5, 6), Vector3.UP)
	var base := cam.transform
	var arms := ViewArms.new({})
	cam.add_child(arms)
	var shots := []
	for pr in PAIRS:
		var k: String = pr[0]
		cam.transform = base
		arms.key = k
		var t0 := Time.get_ticks_msec()
		while (arms.shown != k or arms.item == null) and Time.get_ticks_msec() - t0 < 20000: await get_tree().process_frame
		var b := GunBuddy.attach(arms.item, pr[1], true)
		for i in 30: await get_tree().process_frame
		await RenderingServer.frame_post_draw
		var f1 := "/tmp/buddyview_%s_rest.png" % k
		get_viewport().get_texture().get_image().save_png(f1)
		# viragem rápida para a esquerda: a buddy balança para o lado de fora
		for i in 4:
			cam.rotate_y(0.06)
			await get_tree().process_frame
		await RenderingServer.frame_post_draw
		var f2 := "/tmp/buddyview_%s_swing.png" % k
		get_viewport().get_texture().get_image().save_png(f2)
		print("BV %s %s at=%s ang=%.2f" % [k, pr[1], b.position if b else Vector3.ZERO, (b.swing.basis.y.angle_to(Vector3.UP)) if b else -1.0])
		shots.append([f1, f2])
	# folha: 2 colunas (parada, a balançar) por arma, a metade do tamanho
	var W := 640; var H := 360
	var sheet := Image.create(W * 2, H * shots.size(), false, Image.FORMAT_RGB8)
	for i in shots.size():
		for j in 2:
			var im := Image.load_from_file(shots[i][j])
			im.convert(Image.FORMAT_RGB8); im.resize(W, H)
			sheet.blit_rect(im, Rect2i(0, 0, W, H), Vector2i(j * W, i * H))
	sheet.save_png("/tmp/buddyview.png")
	print("BUDDYVIEW OK %d" % shots.size())
	get_tree().quit()
