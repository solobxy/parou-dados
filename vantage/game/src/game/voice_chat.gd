class_name VoiceChat
extends Node
## Chat de voz da equipa (como no Valorant): segurar TALK (ou V no teclado) e falar; só os colegas ouvem.
## O microfone passa por um bus próprio com AudioEffectCapture (bus calado: não se ouve a si próprio). A voz vai a
## 8 kHz mono em µ-law (8 kB/s por quem fala), em blocos de 0,1 s pela ligação do jogo; o servidor só reencaminha
## para a equipa. Cada colega tem o seu leitor (AudioStreamGenerator) e o seu nome aparece em SPEAKING.

const RATE := 8000
const CHUNK_S := 0.1
const MAX_CHUNK := 1200     # bytes por bloco (o servidor corta acima disto)

var view: Node
var talking := false
var _bus := -1
var _cap: AudioEffectCapture
var _mic: AudioStreamPlayer
var _acc := PackedByteArray()
var _acc_t := 0.0
var _phase := 0.0           # posição fracionária na reamostragem para 8 kHz
var _players := {}          # pid -> [AudioStreamPlayer, playback, última vez que falou]
var _label: Label
var _asked := false

func _ready() -> void:
	_label = Label.new()
	_label.add_theme_font_override("font", UI.font("cond"))
	_label.add_theme_font_size_override("font_size", 16)
	_label.add_theme_color_override("font_color", UI.ALLY)
	_label.position = Vector2(14, 236)
	_label.size = Vector2(260, 60)
	_label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	if view and view.hud: view.hud.add_child(_label)

func enabled() -> bool:
	return int(Settings.get_v("voice_chat", 1)) == 1

## liga o microfone na primeira vez que se carrega em TALK (no Android pede a autorização nessa altura)
func _setup_mic() -> bool:
	if _cap != null: return true
	if OS.get_name() == "Android" and not _asked:
		_asked = true
		OS.request_permissions()
	if not ProjectSettings.get_setting("audio/driver/enable_input", false): return false
	_bus = AudioServer.bus_count
	AudioServer.add_bus(_bus)
	AudioServer.set_bus_name(_bus, "VoiceMic")
	_cap = AudioEffectCapture.new()
	_cap.buffer_length = 0.5
	AudioServer.add_bus_effect(_bus, _cap)
	AudioServer.set_bus_volume_db(_bus, -80.0)    # o efeito de captura vem antes do volume: grava, mas não se ouve
	_mic = AudioStreamPlayer.new()
	_mic.stream = AudioStreamMicrophone.new()
	_mic.bus = "VoiceMic"
	add_child(_mic)
	_mic.play()
	return true

func talk(on: bool) -> void:
	if on and (not enabled() or not _setup_mic()): return
	talking = on
	if not on: _flush()
	elif _cap: _cap.clear_buffer()

func _process(d: float) -> void:
	if talking and _cap:
		var n := _cap.get_frames_available()
		if n > 0:
			var buf := _cap.get_buffer(n)
			var step := AudioServer.get_mix_rate() / float(RATE)
			var i := _phase
			while i < buf.size():
				var f: Vector2 = buf[int(i)]
				_acc.append(lin2ulaw(clampf((f.x + f.y) * 0.5 * 1.6, -1.0, 1.0)))
				i += step
			_phase = i - buf.size()
		_acc_t += d
		if _acc_t >= CHUNK_S or _acc.size() >= MAX_CHUNK - 8: _flush()
	# nomes de quem está a falar (até 0,4 s depois do último bloco)
	var now := Time.get_ticks_msec() / 1000.0
	var names := []
	for pid in _players:
		if now - float(_players[pid][2]) < 0.4: names.append(str(view.roster.get(pid, {}).get("name", "?")) if view else "?")
	if talking: names.push_front("YOU")
	if _label: _label.text = ("SPEAKING  " + ", ".join(names)) if not names.is_empty() else ""

func _flush() -> void:
	_acc_t = 0.0
	if _acc.is_empty(): return
	Net.send_json({"t": "vc", "d": Marshalls.raw_to_base64(_acc.slice(0, MAX_CHUNK))})
	_acc = PackedByteArray()

## jogadores silenciados na tabela (voz e texto), só nesta partida, como no Valorant
static var muted := {}

## bloco de voz de um colega
func receive(pid: int, b64: String) -> void:
	if not enabled() or muted.has(pid): return
	var raw := Marshalls.base64_to_raw(b64)
	if raw.is_empty(): return
	if not _players.has(pid):
		var p := AudioStreamPlayer.new()
		var g := AudioStreamGenerator.new()
		g.mix_rate = RATE
		g.buffer_length = 0.6
		p.stream = g
		p.volume_db = linear_to_db(clampf(float(Settings.get_v("vol_vchat", 1.0)), 0.05, 1.0)) + 2.0
		add_child(p)
		p.play()
		_players[pid] = [p, p.get_stream_playback(), 0.0]
	var pb: AudioStreamGeneratorPlayback = _players[pid][1]
	_players[pid][2] = Time.get_ticks_msec() / 1000.0
	var room := pb.get_frames_available()
	for k in mini(raw.size(), room):
		var v := ulaw2lin(raw[k])
		pb.push_frame(Vector2(v, v))

# ---- µ-law (G.711): 8 bits por amostra, boa voz com pouco tráfego ----
static func lin2ulaw(x: float) -> int:
	var s := int(clampf(x, -1.0, 1.0) * 32635.0)
	var sign := 0x80 if s < 0 else 0
	if s < 0: s = -s
	s += 0x84
	var exp := 7
	var mask := 0x4000
	while exp > 0 and (s & mask) == 0:
		exp -= 1
		mask >>= 1
	var mant := (s >> (exp + 3)) & 0x0F
	return (~(sign | (exp << 4) | mant)) & 0xFF

static func ulaw2lin(u: int) -> float:
	u = ~u & 0xFF
	var sign := u & 0x80
	var exp := (u >> 4) & 0x07
	var mant := u & 0x0F
	var s := ((mant << 3) + 0x84) << exp
	s -= 0x84
	return float(-s if sign != 0 else s) / 32768.0
