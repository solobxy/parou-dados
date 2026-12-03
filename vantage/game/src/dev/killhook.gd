extends Node3D
## Teste do efeito de abate da skin pelo caminho real da mensagem "kill" (sem servidor).
func _ready() -> void:
	var fx := Fx.new(); add_child(fx)
	var mv = load("res://src/game/match_view.gd").new()
	mv.fx = fx; mv.me = 1; mv.team = 0
	var vic := Node3D.new(); add_child(vic); vic.global_position = Vector3(3, 0, 2)
	mv.remotes = {2: vic, 3: vic}
	mv.roster = {1: {"pid": 1, "team": 0, "alive": true, "skins": {"edge": "obsidian:edge", "pulse": "aurora:pulse"}},
		2: {"pid": 2, "team": 1, "alive": false}, 3: {"pid": 3, "team": 1, "alive": true}}
	var pulse := int(Data.weapon_by_key["pulse"].id); var edge := int(Data.weapon_by_key["edge"].id)
	for m in [{"k": 1, "v": 2, "wid": pulse}, {"k": 1, "v": 2, "wid": edge}, {"k": 0, "v": 2, "wid": -1}, {"k": 1, "v": 2, "wid": 255}, {"k": 3, "v": 2, "wid": pulse}]:
		var before := fx._ki
		mv._skin_kill_fx(m)
		print("case ", m, " fired=", fx._ki != before)
	mv.roster[3].alive = false
	var b2 := fx._ki
	mv._skin_kill_fx({"k": 1, "v": 3, "wid": edge})
	print("final fired=", fx._ki != b2)
	var lit := 0
	for k in fx._kills: if k.t >= 0.0: lit += 1
	print("KILLHOOK ", "OK" if lit == 3 else "FAIL", " ", lit, " big=", fx._kills[(fx._ki + 2) % 3].big)
	mv.free()
	get_tree().quit()
