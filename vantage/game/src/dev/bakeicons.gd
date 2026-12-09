extends Node
## Grava as silhuetas brancas das armas (256×96) em assets/icons/weapons/<arma>.png, para o HUD, o menu de compra
## e o kill feed não esperarem pelo render 3D (num telemóvel fraco ou no llvmpipe eram segundos de ícones em branco).
## Uso: xvfb-run -a godot --path . -- --dev=bakeicons   (depois: godot --headless --path . --import)
func _ready() -> void:
	await get_tree().process_frame
	var jobs := {}
	for w in Data.weapons:
		if w == null: continue
		var k := str(w.key)
		if k == "" or jobs.has(k): continue
		jobs[k] = Icons.render_now(k)
	while not Icons.idle(): await get_tree().process_frame
	await get_tree().process_frame
	var dir := ProjectSettings.globalize_path("res://assets/icons/weapons")
	var n := 0
	for k in jobs:
		var img: Image = (jobs[k] as ImageTexture).get_image()
		if img == null or img.get_used_rect().size.x < 8: print("BAKE FALHOU ", k); continue
		img.save_png("%s/%s.png" % [dir, k]); n += 1
	print("BAKE OK %d" % n)
	get_tree().quit(0 if n == jobs.size() else 1)
