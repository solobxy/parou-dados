extends Control
## Captura dos emblemas de kill: 1, 2, 3, ACE, com e sem headshot, em dois instantes da animação.
func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	var bg := ColorRect.new(); bg.color = Color(0.36, 0.37, 0.39); bg.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT); add_child(bg)
	var cases := [[1, false, "#ece8e1"], [2, false, "#ece8e1"], [3, true, "#7cf2ff"], [4, false, "#ece8e1"], [1, true, "#ff8ad8"], [2, true, "#ece8e1"], [3, false, "#ffb35c"], [4, true, "#ece8e1"]]
	for i in cases.size():
		var k := KillBanner.new()
		k.position = Vector2((i % 4) * 400, (i / 4) * 360); k.size = Vector2(400, 360)
		add_child(k)
		k.show_kill(cases[i][0], 4, cases[i][1], Color(cases[i][2]))
		k.t = 0.07 if (i == 1 or i == 6) else 0.7
		k.set_process(false)
		k.queue_redraw()
	await get_tree().create_timer(1.0).timeout
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png("/home/claude/shots/killfx.png")
	print("SHOT")
	get_tree().quit()
