extends Node
## Teste do chat de voz: µ-law ida e volta (erro pequeno em toda a gama) e um bloco recebido toca no leitor do colega.
var bad := 0
func ok(c: bool, m: String) -> void:
	print(("ok    " if c else "FALHA ") + m)
	if not c: bad += 1
func _ready() -> void:
	var worst := 0.0
	for i in 2001:
		var x := -1.0 + i / 1000.0
		var y := VoiceChat.ulaw2lin(VoiceChat.lin2ulaw(x))
		worst = maxf(worst, absf(y - x) / maxf(0.02, absf(x)))
	ok(worst < 0.08, "µ-law ida e volta (pior erro relativo %.3f)" % worst)
	ok(VoiceChat.lin2ulaw(0.0) == 0xFF and absf(VoiceChat.ulaw2lin(0xFF)) < 0.001, "silêncio fica silêncio")
	var vc := VoiceChat.new(); add_child(vc)
	var raw := PackedByteArray()
	for i in 800: raw.append(VoiceChat.lin2ulaw(0.5 * sin(i * 0.3)))
	vc.receive(7, Marshalls.raw_to_base64(raw))
	ok(vc._players.has(7), "bloco recebido cria o leitor do colega")
	var pb: AudioStreamGeneratorPlayback = vc._players[7][1]
	if AudioServer.get_driver_name() != "Dummy":   # sem placa de som (headless) o leitor não anda
		ok(pb.get_frames_available() < int(0.6 * VoiceChat.RATE), "as amostras entraram no leitor")
	Settings.set_v("voice_chat", 0)
	vc.receive(8, Marshalls.raw_to_base64(raw))
	ok(not vc._players.has(8), "desligado nas definições: não toca")
	Settings.set_v("voice_chat", 1)
	print("VOZ ", "OK" if bad == 0 else "FALHA %d" % bad)
	get_tree().quit()
