extends Control
## Captura do menu de compra sem partida (vista falsa com dinheiro, inventário e colegas).
## Uso: xvfb-run -a godot --path game --rendering-method mobile --resolution 1600x720 -- --dev=buyshot --out=/pasta
class FakeView:
	var alive := true
	var me := 1
	var econ := {"credits": 5500, "armor": 25, "armorKind": "regen", "regenPool": 30, "minNext": 2450, "bought": ["phase"], "mates": [
		{"pid": 1, "credits": 5500, "armor": 50, "inv": [13, 1, 0]},
		{"pid": 2, "credits": 550, "armor": 25, "inv": [0, 1, 0], "request": "phase"},
		{"pid": 3, "credits": 2300, "armor": 25, "inv": [14, 4, 0]},
		{"pid": 4, "credits": 7300, "armor": 0, "inv": [0, 6, 0]},
		{"pid": 5, "credits": 1200, "armor": 0, "inv": [0, 1, 0]}]}
	var roster := {1: {"name": "Dinis", "agent": "static"}, 2: {"name": "Mafalda", "agent": "kovac"}, 3: {"name": "Hisok4", "agent": "hemlock"}, 4: {"name": "Rui", "agent": "sola"}, 5: {"name": "Tiago", "agent": "static"}}
	var st := {"inv": [13, 1, 0]}
	func my_agent() -> Dictionary: return Data.agent_by_key.get(str(roster[me].agent), Data.agents[0])
	func charges(slot: String) -> int: return {"c": 1, "q": 0, "e": 2, "x": 0}[slot]
	func dm() -> bool: return false     # o menu de compra pergunta se é Deathmatch (armas grátis)
	func tdm() -> bool: return false

func _ready() -> void:
	var out := "user://shots"
	var tag := ""
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--out="): out = a.substr(6)
		if a.begins_with("--tag="): tag = a.substr(6)
	DirAccess.make_dir_recursive_absolute(out)
	size = get_viewport().get_visible_rect().size
	var bg := ColorRect.new(); bg.color = Color(0.35, 0.3, 0.25); bg.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT); add_child(bg)
	var b := BuyMenu.new()
	b.view = FakeView.new()
	add_child(b)
	b.position = Vector2.ZERO; b.size = size
	await get_tree().process_frame
	b.open()
	await get_tree().create_timer(4.0).timeout
	var vs := get_viewport().get_visible_rect().size
	get_viewport().get_texture().get_image().save_png(out + "/buy_%s%dx%d.png" % [tag, int(vs.x), int(vs.y)])
	print("BUYSHOT OK draw calls 2D=%d" % get_viewport().get_render_info(Viewport.RENDER_INFO_TYPE_CANVAS, Viewport.RENDER_INFO_DRAW_CALLS_IN_FRAME))
	get_tree().quit()
