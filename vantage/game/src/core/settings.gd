extends Node
## Definições do jogador (gravadas em user://settings.cfg).

signal changed(key: String)

const DEFAULTS := {
	"name": "",
	"sens": 1.0,            # sensibilidade da câmara (toque)
	"sens_scope": 0.6,      # multiplicador com mira telescópica
	"gyro": 0,              # 0 desligado, 1 só com mira, 2 sempre
	"gyro_sens": 1.0,
	"invert_y": false,
	"fps": 0,               # 0 = máximo do ecrã, ou 60/90/120
	"quality": 1,           # 0 baixo, 1 médio, 2 alto
	"render_scale": 1.0,
	"fov": 103.0,
	"left_fire": true,      # botão de disparo também do lado esquerdo
	"walk_threshold": 0.55, # abaixo disto o joystick anda em silêncio
	"vol_master": 0.9,
	"vol_sfx": 1.0,
	"vol_music": 0.5,
	"show_fps": true,
	"show_net": true,
	"xh_color": "#7cffd8",
	"xh_outline": true,
	"xh_dot": false,
	"xh_len": 6.0,
	"xh_thick": 2.0,
	"xh_gap": 3.0,
	"xh_dynamic": true,
	"hud_scale": 1.0,
	"hud_opacity": 0.85,
	"layout": {},           # posições/tamanhos dos botões táteis (editor de HUD)
}

var _v := {}
var _cfg := ConfigFile.new()

func _init() -> void:
	_v = DEFAULTS.duplicate(true)
	if _cfg.load("user://settings.cfg") == OK:
		for k in _cfg.get_section_keys("s"): _v[k] = _cfg.get_value("s", k)

func get_v(k: String, def = null):
	return _v.get(k, DEFAULTS.get(k, def))

func set_v(k: String, v) -> void:
	_v[k] = v
	_cfg.set_value("s", k, v)
	_cfg.save("user://settings.cfg")
	changed.emit(k)
	apply()

func _ready() -> void:
	apply()

func apply() -> void:
	var fps: int = int(get_v("fps"))
	Engine.max_fps = fps
	AudioServer.set_bus_volume_db(0, linear_to_db(maxf(0.0001, float(get_v("vol_master")))))
