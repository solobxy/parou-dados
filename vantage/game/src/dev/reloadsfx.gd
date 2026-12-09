extends Node3D
## Teste: os sons da recarga tocam presos à animação (fora, dentro, ferrolho), com os da skin quando existem.
## godot --headless --path game -- --dev=reloadsfx
func _ready() -> void:
	var ok := true
	var arms := ViewArms.new(CharKit.default_look("m") if ClassDB.class_exists("CharKit") else {})
	add_child(arms)
	for jb in [["vanguard", {}], ["pulse", {"pulse": "abyss:pulse"}], ["verdict", {}]]:
		arms.skins = jb[1]; arms.key = jb[0]
		for i in 5: await get_tree().process_frame
		Sfx.played.clear(); Sfx.log_plays = true
		arms.reload(1.0)
		var t := 0.0
		var marks := []
		while t < 1.2:
			await get_tree().process_frame
			t += get_process_delta_time()
			for n in Sfx.played: marks.append([n, snappedf(t, 0.01)])
			Sfx.played.clear()
		Sfx.log_plays = false
		print("RL ", jb[0], " ", marks)
		var names := marks.map(func(m): return m[0])
		if names.size() != 3: ok = false; print("  esperava 3 sons")
		if names.size() == 3 and not (float(marks[0][1]) < float(marks[1][1]) and float(marks[1][1]) < float(marks[2][1])): ok = false
	print("RELOADSFX " + ("OK" if ok else "FALHOU"))
	get_tree().quit()
