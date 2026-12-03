extends Node
## Teste como num telemóvel: só eventos de toque (nada de rato real). Escreve o nome no primeiro arranque, confirma,
## e toca nos separadores e nos modos do menu. Falha se um toque não fizer nada ou contar duas vezes.
## Uso: godot -- --touchtest --server=ws://127.0.0.1:PORTA/ws (com um perfil novo, --key=...)
var fails := 0
var main: Node

func ok(c: bool, msg: String) -> void:
	print(("ok    " if c else "FALHA ") + msg)
	if not c: fails += 1

func tap(p: Vector2, index := 0) -> void:
	# coordenadas da interface -> píxeis do ecrã (como chegam os toques reais; difere com a escala da interface)
	p = get_viewport().get_final_transform() * p
	var t := InputEventScreenTouch.new(); t.index = index; t.position = p; t.pressed = true
	Input.parse_input_event(t)
	await get_tree().process_frame
	await get_tree().process_frame
	var r := InputEventScreenTouch.new(); r.index = index; r.position = p; r.pressed = false
	Input.parse_input_event(r)
	await get_tree().process_frame
	await get_tree().process_frame

func type_text(s: String) -> void:
	for ch in s:
		var k := InputEventKey.new(); k.pressed = true; k.unicode = ch.unicode_at(0); k.keycode = KEY_NONE
		Input.parse_input_event(k)
		await get_tree().process_frame
		var u := k.duplicate(); u.pressed = false
		Input.parse_input_event(u)
		await get_tree().process_frame

func center(c: Control) -> Vector2:
	return c.get_global_rect().get_center()

func _ready() -> void:
	main = get_parent()
	get_tree().create_timer(60.0).timeout.connect(func(): print("TOUCHTEST TIMEOUT"); get_tree().quit(2))
	ok(Input.emulate_mouse_from_touch, "toques também chegam como rato (caixas de texto, deslizadores, listas)")
	var w0 := Time.get_ticks_msec()
	while main.name_box == null:
		await get_tree().process_frame
		if Time.get_ticks_msec() - w0 > 8000: print("   à espera: perfil ", Net.profile.get("name", "?"), " ws ", Net.ws.get_ready_state()); w0 = Time.get_ticks_msec()
	await get_tree().create_timer(0.5).timeout
	var le: LineEdit = main.name_box.find_child("name", true, false)
	var err: Label = main.name_box.find_child("err", true, false)
	ok(le != null and le.text.length() >= 3, "caixa do nome com sugestão (%s)" % (le.text if le else "-"))
	le.release_focus()
	await get_tree().process_frame
	await tap(center(le))
	ok(le.has_focus(), "tocar na caixa do nome dá-lhe o foco (e abre o teclado)")
	await type_text("Dinis")
	ok(le.text == "Dinis", "escrever substitui a sugestão: «%s»" % le.text)
	# nome inválido: avisa logo, sem ir ao servidor
	le.text = "ab"
	var confirm: Button = null
	for b in main.name_box.find_children("*", "Button", true, false): confirm = b
	await tap(center(confirm))
	ok(err.text != "", "nome curto mostra o aviso")
	le.text = "Dinis"; le.text_changed.emit(le.text)
	var sent := [0]
	var cb := func(m: Dictionary): if str(m.get("t", "")) == "name": sent[0] += 1
	Net.message.connect(cb)
	await tap(center(confirm))
	await get_tree().create_timer(1.5).timeout
	ok(sent[0] == 1, "CONFIRM com um toque recebe uma resposta (%d)" % sent[0])
	ok(main.name_box == null and str(Net.profile.get("name", "")) == "Dinis", "nome aceite: %s" % Net.profile.get("name", "?"))
	# menu: separadores e modos com um toque cada
	await get_tree().create_timer(0.6).timeout
	var menu: Node = main.menu
	ok(menu != null, "menu aberto")
	var pressed := {}
	for c in menu.find_children("*", "Control", true, false):
		if c.has_signal("pressed") and c.get_class() == "Control":
			var key := str(c.get_path())
			pressed[key] = 0
			c.pressed.connect(func(): pressed[key] += 1)
	var tabs := menu.find_children("*", "Control", true, false).filter(func(c): return c.has_signal("pressed") and c.get_class() == "Control" and c.is_visible_in_tree() and c.get_global_rect().size.x > 30)
	ok(tabs.size() > 0, "%d botões próprios visíveis" % tabs.size())
	var once := 0
	var tried := 0
	for i in 4:
		# os separadores reconstroem a página: voltar a procurar depois de cada toque
		var vis := menu.find_children("*", "Control", true, false).filter(func(c): return is_instance_valid(c) and c.has_signal("pressed") and c.get_class() == "Control" and c.is_visible_in_tree() and c.get_global_rect().size.x > 30 and pressed.has(str(c.get_path())))
		if i >= vis.size(): break
		var c: Control = vis[i]
		var key := str(c.get_path())
		var hits := [0]
		var cb2 := func(): hits[0] += 1
		c.pressed.connect(cb2)
		await tap(center(c))
		await get_tree().create_timer(0.4).timeout
		tried += 1
		if hits[0] == 1: once += 1
		else: print("   ", key.get_file(), " contou ", hits[0])
		if is_instance_valid(c): c.pressed.disconnect(cb2)
	ok(tried > 0 and once == tried, "cada toque conta exatamente uma vez (%d/%d)" % [once, tried])
	# um 2.º dedo (com o polegar noutro sítio) também carrega
	var vis2 := menu.find_children("*", "Control", true, false).filter(func(c): return c.has_signal("pressed") and c.get_class() == "Control" and c.is_visible_in_tree() and c.get_global_rect().size.x > 30)
	var c2: Control = vis2[0]
	var h2 := [0]
	c2.pressed.connect(func(): h2[0] += 1)
	var hold := InputEventScreenTouch.new(); hold.index = 0; hold.position = Vector2(30, 700); hold.pressed = true
	Input.parse_input_event(hold)
	await tap(center(c2), 1)
	var rel := hold.duplicate(); rel.pressed = false; Input.parse_input_event(rel)
	await get_tree().create_timer(0.3).timeout
	ok(h2[0] == 1, "toque com o 2.º dedo conta uma vez (%d)" % h2[0])
	print("TOUCHTEST ", "OK" if fails == 0 else "%d FALHAS" % fails)
	get_tree().quit(0 if fails == 0 else 1)
