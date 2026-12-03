extends Node
## Sons: tiros (gravações reais CC0 da Free Firearm Sound Library), passos, interface.
## Jogadores 2D em reserva para o próprio jogador e a interface; 3D para o mundo.

const ALIAS := {
	"step": ["footstep00", "footstep01", "footstep02", "footstep03", "footstep04"],
	"click": ["ui_click_002"], "tap": ["ui_click_003"], "hover": ["ui_tick_002"], "select": ["ui_select_002"],
	"confirm": ["ui_confirmation_002"], "back": ["ui_back_002"], "open": ["ui_open_002"], "close": ["ui_close_002"],
	"error": ["ui_error_004"], "switch": ["ui_switch_002"], "bong": ["ui_bong_001"], "glass": ["ui_glass_002"], "max": ["ui_maximize_003"],
	"hit": ["ui_tick_002"], "head": ["hit_head"], "kill": ["ui_confirmation_002"],
	"reload_out": ["metalClick"], "reload_in": ["metalLatch"], "equip": ["cloth1", "cloth2"], "knife": ["knifeSlice"],
	"drop": ["dropLeather"],
}

var _cache := {}
var _pool: Array[AudioStreamPlayer] = []
var _pool3: Array[AudioStreamPlayer3D] = []
var _i := 0
var _j := 0

func _ready() -> void:
	for i in 16:
		var p := AudioStreamPlayer.new()
		add_child(p)
		_pool.append(p)

func stream(name: String) -> AudioStream:
	var list: Array = ALIAS.get(name, [name])
	var n: String = list[randi() % list.size()]
	if not _cache.has(n):
		var path := "res://assets/sfx/%s.ogg" % n
		_cache[n] = load(path) if ResourceLoader.exists(path) else null
	return _cache[n]

func vol() -> float:
	return float(Settings.get_v("vol_sfx", 1.0))

func play(name: String, db := 0.0, pitch := 1.0, jitter := true) -> void:
	var s := stream(name)
	if s == null: return
	var p := _pool[_i]
	_i = (_i + 1) % _pool.size()
	p.stream = s
	p.volume_db = db + linear_to_db(maxf(0.0001, vol()))
	p.pitch_scale = pitch * (randf_range(0.97, 1.03) if jitter else 1.0)
	p.play()

func play_3d(p: AudioStreamPlayer3D, name: String, db := 0.0) -> void:
	var s := stream(name)
	if s == null or p == null: return
	p.stream = s
	p.volume_db = db + linear_to_db(maxf(0.0001, vol()))
	p.pitch_scale = randf_range(0.94, 1.06)
	p.play()

## som num ponto do mundo (tiros dos outros, impactos)
func play_at(world: Node, pos: Vector3, name: String, db := 0.0, max_d := 90.0) -> void:
	var s := stream(name)
	if s == null: return
	if _pool3.size() < 24:
		var n := AudioStreamPlayer3D.new()
		n.attenuation_model = AudioStreamPlayer3D.ATTENUATION_INVERSE_DISTANCE
		n.unit_size = 8.0
		world.add_child(n)
		_pool3.append(n)
	var p := _pool3[_j]
	_j = (_j + 1) % 24 if _pool3.size() >= 24 else _pool3.size() - 1
	if not is_instance_valid(p) or not p.is_inside_tree():
		p = AudioStreamPlayer3D.new(); p.unit_size = 8.0
		world.add_child(p)
		_pool3[_j] = p
	p.max_distance = max_d
	p.global_position = pos
	p.stream = s
	p.volume_db = db + linear_to_db(maxf(0.0001, vol()))
	p.pitch_scale = randf_range(0.96, 1.04)
	p.play()

func clear_world() -> void:
	for p in _pool3:
		if is_instance_valid(p): p.queue_free()
	_pool3.clear()
	_j = 0
