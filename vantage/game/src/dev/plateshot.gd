extends Node
## Captura da placa «… DESTROYED» (sem partida): Hud vazio + util_destroyed
func _ready() -> void:
	var h := Hud.new()
	add_child(h)
	await get_tree().process_frame
	h.util_destroyed("RAMPART")
	await get_tree().create_timer(0.6).timeout
	get_viewport().get_texture().get_image().save_png("/tmp/plate.png")
	print("PLATESHOT OK")
	get_tree().quit()
