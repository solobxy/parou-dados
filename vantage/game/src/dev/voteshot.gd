extends Control
## Captura do painel de votação para desistir (vista falsa). Uso: --dev=voteshot --out=/pasta
class FakeView:
	var me := 1
func _ready() -> void:
	var out := "user://shots"
	for a in OS.get_cmdline_user_args(): if a.begins_with("--out="): out = a.substr(6)
	DirAccess.make_dir_recursive_absolute(out)
	var bg := ColorRect.new(); bg.color = Color(0.35, 0.3, 0.25); bg.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT); add_child(bg)
	var v := Hud.VotePanel.new()
	v.me = 1
	add_child(v)
	await get_tree().process_frame
	v.set_state({"yes": 1, "total": 3, "need": 3, "left": 15, "voted": [2]})
	await get_tree().create_timer(1.2).timeout
	var vs := get_viewport().get_visible_rect().size
	get_viewport().get_texture().get_image().save_png(out + "/vote_%dx%d.png" % [int(vs.x), int(vs.y)])
	print("VOTESHOT OK")
	get_tree().quit()
