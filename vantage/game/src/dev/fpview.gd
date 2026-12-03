extends Node3D
## Vista da 1.ª pessoa com cada arma (como o jogador a vê), lado a lado com o ícone da mesma arma e o modelo
## do menu, para confirmar que é a mesma arma e que as mãos pegam nela.
func _ready() -> void:
	var lv := Level.new(); add_child(lv); lv.build(Data.map, 1)
	var cam := Camera3D.new(); cam.fov = 103; cam.keep_aspect = Camera3D.KEEP_WIDTH
	add_child(cam); cam.current = true
	cam.position = Vector3(44.8, 1.62, 12.5); cam.look_at(Vector3(20, 1.5, 6), Vector3.UP)
	var arms := ViewArms.new({})
	cam.add_child(arms)
	var ui := CanvasLayer.new(); add_child(ui)
	var icon := TextureRect.new(); icon.position = Vector2(20, 20); icon.size = Vector2(300, 110)
	icon.expand_mode = TextureRect.EXPAND_IGNORE_SIZE; icon.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT
	ui.add_child(icon)
	var lab := Label.new(); lab.position = Vector2(20, 132); lab.add_theme_font_size_override("font_size", 28); ui.add_child(lab)
	var keys := ["pulse", "jackal", "hornet", "bruiser", "vanguard", "phase", "kestrel", "anvil", "edge"]
	for k in keys:
		arms.key = k
		icon.texture = Icons.get_icon(k)
		lab.text = k.to_upper()
		await get_tree().create_timer(1.4).timeout
		await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png("/home/claude/shots/fp_%s.png" % k)
	print("FP FIM")
	get_tree().quit()
