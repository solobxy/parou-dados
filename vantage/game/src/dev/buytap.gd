extends Control
## Teste: no menu de compra, cada toque compra logo ao descer o dedo (dois toques rápidos = duas compras), mesmo que o
## menu refaça as cartas entre os toques (o que acontece a cada resposta do servidor).
## godot --headless --path game -- --dev=buytap
func _ready() -> void:
	var buys := [0]   # lista: as lambdas do GDScript copiam inteiros
	for i in 2:
		var card := BuyMenu.AbilCard.new()
		var ag: Dictionary = Data.agents[0]
		card.ab = ag.abilities.c
		card.buyable = true
		card.size = Vector2(200, 100)
		add_child(card)
		card.pressed.connect(func(): buys[0] += 1)
		# o 1.º dedo chega como rato emulado (índice 0); os outros dedos como toques
		var t := InputEventMouseButton.new()
		t.button_index = MOUSE_BUTTON_LEFT; t.pressed = true; t.position = Vector2(50, 50)
		card._gui_input(t)
		# o servidor respondeu: o menu troca a carta antes de o dedo subir
		card.queue_free()
		await get_tree().process_frame
	print("BUYTAP " + ("OK" if buys[0] == 2 else "FALHOU (%d compras)" % buys[0]))
	get_tree().quit()
