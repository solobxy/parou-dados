extends Node
## Sound helper: 2D UI sounds from a small pool, 3D one-shots at a position, loops, and music (two players
## that crossfade; tracks are seamless loops from tools/music_gen.py).

var _pool: Array[AudioStreamPlayer] = []
var _cache := {}

func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	for i in 8:
		var p := AudioStreamPlayer.new()
		p.bus = "SFX"
		add_child(p)
		_pool.append(p)

var _mus: Array[AudioStreamPlayer] = []
var _mus_on := 0
var _mus_name := ""
const MUSIC_DB := -7.0

func music(n: String, fade := 1.6) -> void:
	if n == _mus_name: return
	_mus_name = n
	if _mus.is_empty():
		for i in 2:
			var p := AudioStreamPlayer.new()
			p.bus = "Music"
			p.volume_db = -60.0
			add_child(p)
			_mus.append(p)
	var old := _mus[_mus_on]
	if old.playing:
		var tw := create_tween()
		tw.tween_property(old, "volume_db", -60.0, fade).set_trans(Tween.TRANS_SINE)
		tw.tween_callback(old.stop)
	if n == "": return
	var path := "res://assets/music/%s.ogg" % n
	if not ResourceLoader.exists(path): return
	var st: AudioStream = load(path)
	if st is AudioStreamOggVorbis: (st as AudioStreamOggVorbis).loop = true
	_mus_on = 1 - _mus_on
	var p := _mus[_mus_on]
	p.stream = st
	p.volume_db = -60.0
	p.play()
	create_tween().tween_property(p, "volume_db", MUSIC_DB, fade).set_trans(Tween.TRANS_SINE)

func stream(n: String) -> AudioStream:
	if _cache.has(n): return _cache[n]
	var path := "res://assets/sfx/%s.ogg" % n
	var s: AudioStream = load(path) if ResourceLoader.exists(path) else null
	_cache[n] = s
	return s

func ui(n: String, vol := -6.0, pitch := 1.0) -> void:
	var s := stream(n)
	if s == null: return
	for p in _pool:
		if not p.playing:
			p.stream = s
			p.volume_db = vol
			p.pitch_scale = pitch
			p.play()
			return

## One-shot at a world position (parented to the current scene).
func at(n: String, pos: Vector3, vol := 0.0, pitch := 1.0, range_m := 30.0) -> void:
	var s := stream(n)
	var tree := get_tree()
	if s == null or tree.current_scene == null: return
	var p := AudioStreamPlayer3D.new()
	p.stream = s
	p.volume_db = vol
	p.bus = "SFX"
	p.pitch_scale = pitch
	p.max_distance = range_m
	p.unit_size = range_m / 6.0
	tree.current_scene.add_child(p)
	p.global_position = pos
	p.play()
	p.finished.connect(p.queue_free)

func click() -> void: ui("ui_click_002", -8.0)
func back() -> void: ui("ui_back_002", -8.0)
func good() -> void: ui("ui_confirmation_002", -6.0)
func bad() -> void: ui("ui_error_004", -6.0)
func cash() -> void: ui("handleCoins", -4.0)
