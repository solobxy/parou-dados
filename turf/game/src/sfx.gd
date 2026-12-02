extends Node
## Sound helper: 2D UI sounds from a small pool, 3D one-shots at a position, loops.

var _pool: Array[AudioStreamPlayer] = []
var _cache := {}

func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	for i in 8:
		var p := AudioStreamPlayer.new()
		p.bus = "Master"
		add_child(p)
		_pool.append(p)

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
			p.volume_db = vol + linear_to_db(maxf(0.01, Game.settings.sfx))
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
	p.volume_db = vol + linear_to_db(maxf(0.01, Game.settings.sfx))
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
