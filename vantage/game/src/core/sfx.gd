extends Node
## Sons: tiros, recargas, sacar, facas, habilidades de cada agente, skins, spike, confirmações de abate e de acerto e
## sinais de ronda feitos com o ElevenLabs (tools/sfx_eleven.py); passos, impactos, cápsulas e cliques da interface
## continuam gravações reais CC0 (freesound.org, Kenney).
## Jogadores 2D em reserva para o próprio jogador e a interface; 3D para o mundo.

const ALIAS := {
	# gravações reais CC0 (freesound.org, tools/sfx_build.py; Kenney nos sons de interface)
	"step": ["fs_step0", "fs_step1", "fs_step2", "fs_step3", "fs_step4", "fs_step5", "fs_step6", "fs_step7", "fs_step8", "fs_step9", "fs_step10", "fs_step11"],
	# interface: um só conjunto (ElevenLabs, tools/sfx_menufx.py) com o mesmo volume percebido em todos;
	# o volume é o «Interface» das definições (vol_ui), à parte dos efeitos do jogo
	"click": ["uix_tap"], "tap": ["uix_tap"], "select": ["uix_tap"], "hover": ["uix_tick"], "uitick": ["uix_tick"],
	"confirm": ["uix_confirm"], "back": ["uix_back"], "close": ["uix_back"], "open": ["uix_panel"], "panel": ["uix_panel"],
	"error": ["uix_error"], "deny": ["uix_error"], "switch": ["uix_tap"], "tab": ["uix_tab"], "mode": ["uix_mode"],
	"queue": ["uix_queue"], "found": ["uix_found"], "flip": ["uix_flip0", "uix_flip1"], "reveal": ["uix_reveal"],
	"reveal_big": ["uix_reveal_big"], "tierup": ["uix_tierup"], "whoosh": ["uix_whoosh"], "toast": ["uix_toast"],
	"count": ["uix_count"],
	"lock": ["ui_lock"], "purchase": ["uix_purchase"], "victory": ["ui_victory"], "defeat": ["ui_defeat"],
	"max": ["ui_round_win"], "round_lose": ["ui_round_lose"], "bong": ["ui_beep"], "glass": ["ui_defuse"],
	"hit": ["hitmark_body0", "hitmark_body1", "hitmark_body2", "hitmark_body3"], "head": ["hitmark_head0", "hitmark_head1"], "hurt_hit": ["hurt_hit0", "hurt_hit1", "hurt_hit2"], "abil_hit": ["hitmark_abil"], "kill": ["ui_confirmation_002"],
	"reload_out": ["rl_rifle_out"], "reload_in": ["rl_rifle_in"], "equip": ["eq_rifle"], "knife": ["kn_swing0", "kn_swing1"],
	"knife_hit": ["kn_hit0", "kn_hit1"], "drop": ["dropLeather"],
	"reload_out_sidearm": ["rl_pistol_out"], "reload_in_sidearm": ["rl_pistol_in"],
	"reload_out_smg": ["rl_smg_out"], "reload_in_smg": ["rl_smg_in"],
	"reload_out_rifle": ["rl_rifle_out"], "reload_in_rifle": ["rl_rifle_in"],
	"reload_out_heavy": ["rl_heavy_out"], "reload_in_heavy": ["rl_heavy_in"],
	"reload_out_shotgun": ["rl_shotgun_out"], "reload_in_shotgun": ["rl_shotgun_in"],
	"reload_out_sniper": ["rl_sniper_out"], "reload_in_sniper": ["rl_sniper_in"],
	"equip_sidearm": ["eq_pistol"], "equip_melee": ["eq_knife"], "equip_smg": ["eq_rifle"], "equip_rifle": ["eq_rifle"],
	"equip_shotgun": ["eq_shotgun"], "equip_sniper": ["eq_sniper"], "equip_heavy": ["eq_heavy"],
	"casing": ["casing0", "casing1", "casing2", "casing3", "casing4", "casing5", "casing6", "casing7"],
	"impact": ["impact0", "impact1", "impact2", "impact3", "impact4", "impact5"], "flyby": ["flyby0"],
	"bf_flip": ["bf_flip0", "bf_flip1", "bf_flip2", "bf_flip3", "bf_flip4"], "bf_click": ["bf_click0", "bf_click1", "bf_click2"],
	"bf_open": ["bf_open"], "kr_draw": ["kr_draw"],
	"tick": ["clock_tick"], "tock": ["clock_tock"], "tick_fast": ["clock_fast"], "spike_beep": ["spike_beep"],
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
	# todos os botões e cartões tocáveis dos menus ganham o mesmo toque (som + encolher e voltar com mola), sem ter
	# de o ligar um a um: botões do Godot e os controlos desenhados à mão que têm o sinal «pressed»
	get_tree().node_added.connect(_on_node_added)

## relógio da interface (segue Engine.time_scale, como os tweens): animações por tempo que sobrevivem a refazer o nó
## (virar cartas) usam-no, para os testes poderem abrandar tudo por igual e tirar capturas frame a frame
var clock := 0.0
func _process(d: float) -> void:
	clock += d

func _on_node_added(n: Node) -> void:
	if not (n is Control) or n.has_meta("_press"): return
	if n is BaseButton or (n.get_script() != null and n.has_signal("pressed")):
		Motion.press_fx(n as Control)

func stream(name: String) -> AudioStream:
	var list: Array = ALIAS.get(name, [name])
	var n: String = list[randi() % list.size()]
	if not _cache.has(n):
		var path := ("res://assets/vo/%s.ogg" if n.begins_with("vo_") else "res://assets/sfx/%s.ogg") % n
		_cache[n] = load(path) if ResourceLoader.exists(path) else null
	return _cache[n]

## Camadas extra por arma (só com sons que já existem no jogo): a Operator junta ao tiro dela o estalo e a cauda de dois tiros
## de sniper/rifle, mais graves, para soar a «tiro grande». [nome, dB, tom]
const SHOT_LAYERS := {"longbow": [["shot_kestrel", -4.0, 0.85], ["shot_sentry", -9.0, 0.9]]}

func play_shot_layers(key: String, db := 0.0) -> void:
	for l in SHOT_LAYERS.get(key, []): play(l[0], db + l[1], l[2])

func play_shot_layers_at(world: Node, pos: Vector3, key: String, db := 0.0, max_d := 140.0) -> void:
	for l in SHOT_LAYERS.get(key, []): play_at(world, pos, l[0], db + l[1], max_d)

func vol() -> float:
	return float(Settings.get_v("vol_sfx", 1.0))

## sons da interface: volume próprio (Definições › Audio › Interface)
const UI_NAMES := ["click", "tap", "select", "hover", "uitick", "confirm", "back", "close", "open", "panel", "error", "deny",
	"switch", "tab", "mode", "queue", "found", "flip", "reveal", "reveal_big", "tierup", "whoosh", "toast", "count", "lock",
	"purchase"]
## toques genéricos: se outro som da interface tocou há menos de 0,2 s, este não toca (o toque no botão já soou e a
## ação que ele abre tem o seu próprio som; assim nunca há dois cliques por cima um do outro)
const GENERIC := ["click", "tap", "select"]
var _ui_last := -10.0
var _last_name := {}

func ui_vol() -> float:
	return float(Settings.get_v("vol_ui", 0.8))

var played: Array = []   # só nos testes (dev/reloadsfx.gd): nomes tocados, para confirmar a ordem e o tempo
var log_plays := false

func play(name: String, db := 0.0, pitch := 1.0, jitter := true) -> void:
	var is_ui := name in UI_NAMES
	if is_ui:
		var now := Time.get_ticks_msec() / 1000.0
		if name in GENERIC and now - _ui_last < 0.2: return
		# o mesmo som duas vezes no mesmo instante (números a rolar, várias cartas) soma volume e fica áspero
		if now - float(_last_name.get(name, -10.0)) < 0.035: return
		_ui_last = now
		_last_name[name] = now
	if log_plays: played.append(name)
	var s := stream(name)
	if s == null: return
	var p := _pool[_i]
	_i = (_i + 1) % _pool.size()
	p.stream = s
	p.volume_db = db + linear_to_db(maxf(0.0001, ui_vol() if is_ui else vol()))
	p.pitch_scale = pitch * (randf_range(0.97, 1.03) if jitter else 1.0)
	p.play()

func play_3d(p: AudioStreamPlayer3D, name: String, db := 0.0) -> void:
	var s := stream(name)
	if s == null or p == null: return
	p.stream = s
	# passos atrás de uma parede: mais baixos e abafados (o leitor guarda a regulação normal em setup_3d)
	var occ := p.is_inside_tree() and occluded(p, p.global_position)
	p.attenuation_filter_cutoff_hz = 1400.0 if occ else 6000.0
	p.attenuation_filter_db = -30.0 if occ else -18.0
	if occ: db -= 5.0
	p.volume_db = db + linear_to_db(maxf(0.0001, vol()))
	p.pitch_scale = randf_range(0.94, 1.06)
	p.play()

## distância: todos os sons do mundo caem 12 dB por cada vez que a distância dobra (lei do inverso do quadrado),
## a partir de max_d/7 (no máximo 12 m). Ex.: tiro: -12 dB a 24 m, -24 dB a 48 m, -36 dB a 96 m;
## passos (34 m): -12 dB a 10 m, -24 dB a 20 m. Por perto nunca passa de +3 dB. Ao longe também fica mais abafado.
static func setup_3d(p: AudioStreamPlayer3D, max_d: float) -> void:
	p.attenuation_model = AudioStreamPlayer3D.ATTENUATION_INVERSE_SQUARE_DISTANCE
	p.unit_size = clampf(max_d / 7.0, 1.5, 12.0)
	p.max_distance = max_d
	p.max_db = 3.0
	p.attenuation_filter_cutoff_hz = 6000.0
	p.attenuation_filter_db = -18.0
	p.panning_strength = 1.0

## som num ponto do mundo (tiros dos outros, impactos)
func play_at(world: Node, pos: Vector3, name: String, db := 0.0, max_d := 90.0, pitch := 0.0) -> void:
	var s := stream(name)
	if s == null: return
	# 24 vozes 3D: enquanto não há 24 cria uma nova (antes reaproveitava a anterior e cortava um som ainda a tocar)
	var p: AudioStreamPlayer3D
	var idx := _pool3.size()
	if idx < 24:
		p = AudioStreamPlayer3D.new()
		world.add_child(p)
		_pool3.append(p)
		_j = 0
	else:
		idx = _j
		p = _pool3[idx]
		_j = (_j + 1) % 24
	if not is_instance_valid(p) or not p.is_inside_tree():
		p = AudioStreamPlayer3D.new()
		world.add_child(p)
		_pool3[idx] = p
	setup_3d(p, max_d)
	p.global_position = pos
	p.stream = s
	# atrás de uma parede: mais baixo e abafado (continua a ouvir-se a direção)
	if occluded(world, pos):
		db -= 5.0
		p.attenuation_filter_cutoff_hz = 1400.0
		p.attenuation_filter_db = -30.0
	p.volume_db = db + linear_to_db(maxf(0.0001, vol()))
	p.pitch_scale = pitch if pitch > 0.0 else randf_range(0.96, 1.04)
	p.play()

## há parede entre quem ouve (câmara) e o som? (raio no mundo da simulação, o mesmo das balas)
func occluded(world: Node, pos: Vector3) -> bool:
	if Data.world == null or world == null or world.get_viewport() == null: return false
	var cam := world.get_viewport().get_camera_3d()
	if cam == null: return false
	var o := cam.global_position
	var d := pos - o
	var dist := d.length()
	if dist < 1.5: return false
	d /= dist
	return Data.world.ray(o.x, o.y, o.z, d.x, d.y, d.z, dist) < dist - 0.6

func clear_world() -> void:
	for p in _pool3:
		if is_instance_valid(p): p.queue_free()
	_pool3.clear()
	_j = 0
