extends Node
## Carrega todos os scripts de src/ (com os autoloads ativos) e falha se algum não compilar.
## Uso: godot --headless --path . -- --dev=parsecheck
func _ready() -> void:
	var bad := 0
	var n := 0
	var stack := ["res://src"]
	while not stack.is_empty():
		var d: String = stack.pop_back()
		for sub in DirAccess.get_directories_at(d): stack.append(d + "/" + sub)
		for f in DirAccess.get_files_at(d):
			if not f.ends_with(".gd"): continue
			n += 1
			var s = load(d + "/" + f)
			if s == null or not (s as GDScript).can_instantiate():
				bad += 1
				print("PARSE FALHA ", d + "/" + f)
	print("PARSE OK %d scripts" % n if bad == 0 else "PARSE: %d falhas em %d" % [bad, n])
	get_tree().quit(0 if bad == 0 else 1)
