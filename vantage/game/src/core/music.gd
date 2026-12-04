extends Node
## Música do jogo: menu, espera (à procura de partida e na escolha de agentes) e vitória. Dois leitores para
## passar de uma faixa para a outra com fade; volume em Definições › Áudio › Music.

const TRACKS := {
	"menu": "res://assets/music/music_menu.ogg",
	"queue": "res://assets/music/music_queue.ogg",
	"victory": "res://assets/music/music_victory.ogg",
}
var _p: Array[AudioStreamPlayer] = []
var _i := 0
var cur := ""
var _tw: Tween

func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	for k in 2:
		var p := AudioStreamPlayer.new()
		p.volume_db = -80.0
		add_child(p)
		_p.append(p)

func _vol_db() -> float:
	return linear_to_db(maxf(0.0001, float(Settings.get_v("vol_music", 0.5))))

## toca uma faixa (em ciclo, a não ser a da vitória) com passagem suave da anterior
func play(name: String, fade := 1.2) -> void:
	if name == cur or not TRACKS.has(name): return
	cur = name
	var st: AudioStream = load(TRACKS[name])
	if st is AudioStreamOggVorbis: (st as AudioStreamOggVorbis).loop = name != "victory"
	var old := _p[_i]
	_i = 1 - _i
	var nw := _p[_i]
	nw.stream = st
	nw.volume_db = -40.0
	nw.play()
	if _tw: _tw.kill()
	_tw = create_tween().set_parallel(true)
	_tw.tween_property(nw, "volume_db", _vol_db(), fade).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_OUT)
	if old.playing: _tw.tween_property(old, "volume_db", -60.0, fade).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN)
	_tw.chain().tween_callback(func(): if old != _p[_i]: old.stop())

func stop(fade := 1.5) -> void:
	if cur == "": return
	cur = ""
	var p := _p[_i]
	if _tw: _tw.kill()
	_tw = create_tween()
	_tw.tween_property(p, "volume_db", -60.0, fade).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN)
	_tw.tween_callback(p.stop)

## o volume mexido nas definições aplica-se logo (só ao leitor que está a tocar, fora dos fades)
func _process(_d: float) -> void:
	if cur != "" and (_tw == null or not _tw.is_running()):
		_p[_i].volume_db = _vol_db()
