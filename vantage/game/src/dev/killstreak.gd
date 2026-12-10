extends Control
## Captura dos banners de série nos modos em que se renasce (Deathmatch/TDM/escalada): abates 1 a 10 seguidos
## (5+ com banner próprio a escalar) e, na última célula, o ACE de um modo por rondas. /tmp/killstreak.png
func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	var bg := ColorRect.new(); bg.color = Color(0.36, 0.37, 0.39); bg.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT); add_child(bg)
	var labels := []
	for i in 12:
		var k := KillBanner.new()
		k.position = Vector2((i % 6) * 213, (i / 6) * 360); k.size = Vector2(355, 560); k.scale = Vector2(0.6, 0.6)
		add_child(k)
		if i < 11: k.show_kill(i + 1, 99, i == 6, Color("ece8e1"), "", true)
		else: k.show_kill(5, 5, false, Color("ece8e1"))
		k.t = 0.7
		k.set_process(false)
		k.queue_redraw()
		labels.append(k.label + (" / " + k.sub if k.sub != "" else ""))
	print("KS ", labels)
	await get_tree().create_timer(1.0).timeout
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png("/tmp/killstreak.png")
	print("KILLSTREAK OK")
	get_tree().quit()
