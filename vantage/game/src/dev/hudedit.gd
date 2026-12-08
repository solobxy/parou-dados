extends Control
## Teste do editor de botões: abre o editor, arrasta o disparo, aumenta-o, guarda e confirma que
## os controlos do jogo usam a nova posição e tamanho (também noutra proporção de ecrã). Grava capturas.
## Uso: xvfb-run -a godot --path game --resolution 1600x720 -- --dev=hudedit --out=/pasta
func _touch(idx: int, p: Vector2, on: bool) -> void:
	var e := InputEventScreenTouch.new(); e.index = idx; e.position = get_viewport().get_final_transform() * p; e.pressed = on
	Input.parse_input_event(e)
	await get_tree().process_frame

func _drag(idx: int, p: Vector2) -> void:
	var e := InputEventScreenDrag.new(); e.index = idx; e.position = get_viewport().get_final_transform() * p
	Input.parse_input_event(e)
	await get_tree().process_frame

func _ready() -> void:
	var out := "user://shots"
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--out="): out = a.substr(6)
	DirAccess.make_dir_recursive_absolute(out)
	Settings.set_v("layout", {})
	var vs := get_viewport().get_visible_rect().size
	var ed := HudEditor.new()
	get_tree().root.add_child.call_deferred(ed)
	await get_tree().create_timer(0.5).timeout
	var tc := ed.tc
	print("HUDEDIT default overlaps: %s" % [tc.overlaps()])
	var c0: Vector2 = tc.btns.fire.c
	var r0: float = tc.btns.fire.r
	await _touch(0, c0, true)
	assert(tc.sel == "fire")
	var target := Vector2(vs.x * 0.7, vs.y * 0.55)
	for i in 10: await _drag(0, c0.lerp(target, (i + 1) / 10.0))
	await _touch(0, target, false)
	ed.tc.scale_sel(1.1); ed.tc.scale_sel(1.1)
	ed._refresh()
	await get_tree().create_timer(0.3).timeout
	get_viewport().get_texture().get_image().save_png(out + "/hudedit_%dx%d.png" % [int(vs.x), int(vs.y)])
	# arrastar para fora do ecrã: fica preso dentro
	await _touch(0, target, true)
	await _drag(0, Vector2(vs.x + 300, -200))
	await _touch(0, Vector2(vs.x + 300, -200), false)
	var cb: Vector2 = tc.btns.fire.c
	var inside: bool = cb.x + tc.btns.fire.r <= vs.x and cb.y - tc.btns.fire.r >= 0
	await _touch(0, cb, true); await _drag(0, target); await _touch(0, target, false)
	ed._save()
	await get_tree().process_frame
	var lay: Dictionary = Settings.get_v("layout")
	var game := TouchControls.new()
	add_child(game)
	await get_tree().process_frame
	var ok_pos: bool = game.btns.fire.c.distance_to(target) < 2.0
	var ok_r: bool = absf(game.btns.fire.r - r0 * 1.21) < 0.6
	print("HUDEDIT fire moved %s -> %s, size %.0f -> %.0f, kept on screen %s, saved %d buttons" % [c0, game.btns.fire.c, r0, game.btns.fire.r, inside, lay.size()])
	# outra proporção (tablet 4:3): a posição relativa mantém-se e nada sai do ecrã
	get_window().size = Vector2i(1024, 768)
	await get_tree().create_timer(0.3).timeout
	var vs2 := get_viewport().get_visible_rect().size
	var off := 0
	for k in game.btns:
		var b: Dictionary = game.btns[k]
		var h: Vector2 = b.rect / 2.0 if b.has("rect") else Vector2(b.r, b.r)
		if b.c.x - h.x < 0 or b.c.y - h.y < 0 or b.c.x + h.x > vs2.x or b.c.y + h.y > vs2.y: off += 1
	var rel_ok: bool = absf(game.btns.fire.c.x / vs2.x - 0.7) < 0.01
	print("HUDEDIT tablet %s: fire at %.2f of width, buttons off screen %d" % [vs2, game.btns.fire.c.x / vs2.x, off])
	Settings.set_v("layout", {})
	print("HUDEDIT OK" if ok_pos and ok_r and inside and rel_ok and off == 0 else "HUDEDIT FAIL")
	get_tree().quit()
