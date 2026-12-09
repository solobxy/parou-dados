extends Control
## Captura da loja com os dados que o servidor mandaria (sem rede).
## Uso: node -e (storefront → /tmp/store.json) e depois
##   xvfb-run -a godot --path game --rendering-method mobile --resolution 1280x576 -- --dev=storeshot --data=/tmp/store.json --out=/pasta
func _ready() -> void:
	var out := "user://shots"; var src := "/tmp/store.json"
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--out="): out = a.substr(6)
		if a.begins_with("--data="): src = a.substr(7)
	DirAccess.make_dir_recursive_absolute(out)
	var m: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(src))
	var bg := ColorRect.new(); bg.color = Color(0.06, 0.07, 0.09)
	bg.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT); add_child(bg)
	var s := StoreScreen.new()
	add_child(s)
	await get_tree().process_frame
	s._on_msg(m)
	# --open=N: abre a oferta diária N no palco (como ao tocar nela); --owned=N: finge que já a comprou
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--owned="):
			var o: Dictionary = m.daily[int(a.substr(8))]
			m.owned = (m.get("owned", []) as Array) + [o.id]
			s._on_msg(m)
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--open="):
			s.preview = m.daily[int(a.substr(7))]
			s._build()
	await get_tree().create_timer(2.0).timeout
	var vs := get_viewport().get_visible_rect().size
	var tag := ""
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--tag="): tag = "_" + a.substr(6)
	get_viewport().get_texture().get_image().save_png(out + "/store_%dx%d%s.png" % [int(vs.x), int(vs.y), tag])
	print("STORESHOT OK")
	get_tree().quit()
