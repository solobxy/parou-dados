extends Node
## Definições do jogador (gravadas em user://settings.cfg).

signal changed(key: String)

const DEFAULTS := {
	"name": "",
	"sens": 1.0,            # sensibilidade da câmara (toque)
	"sens_scope": 0.6,      # multiplicador com mira telescópica
	"sens_ads": 0.8,        # multiplicador com mira de ferro/ponto (zoom baixo)
	"sens_accel": 0,        # modo de rotação: 0 fixo, 1 com aceleração
	"gyro": 0,              # 0 desligado, 1 só com mira, 2 sempre
	"gyro_sens": 1.0,
	"invert_y": false,
	"aim_assist": 2,        # assistência de mira no toque: 0 desligada, 1 leve, 2 forte (por defeito)
	"voice_chat": 1,        # chat de voz da equipa (ouvir e TALK)
	"shells": 1,            # cápsulas vazias a saltar da arma (as minhas)
	"blood": 1,             # sangue nos acertos (gotas e manchas na parede); 0 = só a névoa
	"smart_fire": 1,
	"site_marks": true,
	"mm_rotate": true,      # minimapa a rodar com o jogador (Valorant: Rotate / Fixed)
	"mm_zoom": 1.0,         # zoom do minimapa (1 = 1,6 px por metro)
	"mm_cone": true,        # cone de visão no minimapa
	"show_sprays": true,    # sprays dos outros jogadores (desligado: só os meus, como o filtro do Valorant)
	"ally_xray": true,      # colegas tapados por paredes em silhueta verde-água (Valorant Mobile)     # letras dos sites no ecrã com a distância ao mais perto (Valorant Mobile)
	"hit_marker": 1,        # marcador de acerto na mira: 0 desligado (como no Valorant), 1 subtil (por defeito), 2 completo        # disparo inteligente (Valorant Mobile): 1 = dispara sozinho com a mira em cima de um inimigo
	"fps": 0,               # 0 = automático (a frequência do ecrã: 60/90/120…), ou um limite que é sempre ajustado a um divisor
	                        # exato da frequência do ecrã (ver fps_cap). Antes era 90 fixo: num ecrã de 60 ou 120 Hz 90 não divide
	                        # a frequência e os frames ficavam com durações desiguais (tremor).
	"quality": 1,           # 0 baixo, 1 médio, 2 alto
	"aa": 1,                # anti-aliasing: 0 desligado, 1 MSAA 2x, 2 MSAA 4x (o Baixo desliga sempre)
	"bloom": 1,             # brilho (bloom) à volta das luzes fortes
	"render_scale": 0.0,    # 0 = automático (pela resolução do ecrã)
	"ui_size": 1.0,         # tamanho da interface por cima do automático (0,85 a 1,2)
	"fov": 80.0,
	# posição da arma e dos braços na 1.ª pessoa (separador VIEWMODEL das definições): cm, graus, escala, FOV vertical da arma
	"vm_fov": 90.0, "vm_scale": 0.8, "vm_x": 1.5, "vm_y": 1.0, "vm_z": 0.5, "vm_rx": 2.5, "vm_ry": 0.0, "vm_rz": 0.0,   # escolhidos pelo Dinis (05/12/2026)
	"ab_2tap": true,        # habilidades em 2 toques como no Valorant Mobile (escolher, depois disparar); false = 1 toque
	"left_fire": true,      # botão de disparo também do lado esquerdo
	"auto_run": true,       # empurrar o joystick até ao cadeado por cima e largar: continua a andar para a frente
	"walk_threshold": 0.55, # abaixo disto o joystick anda em silêncio
	"vol_master": 0.9,
	"vol_sfx": 1.0,
	"vol_music": 0.5,
	"vol_voice": 1.0,       # falas dos agentes
	"vol_vchat": 1.0,       # chat de voz da equipa (à parte das falas, como no Valorant)
	"vol_ui": 0.8,          # sons da interface (toques, separadores, loja), à parte dos efeitos do jogo
	"reduce_motion": false, # menos movimento: entradas só com fade, sem deslizar nem saltar, sem animações contínuas
	"battery_saver": false, # poupança de bateria: menus a 30 FPS e sem animações contínuas de fundo
	"vibration": 1,         # 0 desligada, 1 abates, 2 abates e acertos (dar e levar)
	"enemy_hl": 0,          # contorno dos inimigos: 0 vermelho, 1 amarelo, 2 roxo, 3 sem contorno
	"skin_fx": 2,           # efeitos das skins: fixo em 2 (completo); sem opção nas definições
	"show_fps": true,
	"show_net": true,
	"xh_color": "#7cffd8",
	"xh_outline": true,
	"xh_dot": false,
	"xh_len": 6.0,
	"xh_thick": 2.0,
	"xh_gap": 3.0,
	"xh_dynamic": true,
	# mira ao estilo do Valorant: opacidade das linhas, comprimento vertical à parte, linhas de fora, ponto, contorno
	"xh_alpha": 1.0,
	"xh_vlen": -1.0,        # -1 = igual ao horizontal
	"xh_dot_thick": 2.0,
	"xh_dot_alpha": 1.0,
	"xh_outline_alpha": 0.75,
	"xh_outer": false,
	"xh_olen": 2.0,
	"xh_othick": 2.0,
	"xh_ogap": 10.0,
	"xh_oalpha": 0.35,
	"xh_fade": false,       # as linhas desvanecem com o erro de disparo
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
	# 04/12/2026: a assistência de mira passou a forte por defeito (quem tinha a leve antiga sobe uma vez)
	if not _v.has("aa_v2"):
		if int(_v.get("aim_assist", 2)) == 1: _v["aim_assist"] = 2
		_v["aa_v2"] = true
		_cfg.set_value("s", "aim_assist", _v["aim_assist"]); _cfg.set_value("s", "aa_v2", true)
		_cfg.save("user://settings.cfg")
	# 06/12/2026: o limite de FPS passou a seguir o ecrã. Quem tinha o 90 antigo por defeito passa a automático (uma vez).
	if not _v.has("fps_v2"):
		if int(_v.get("fps", 0)) == 90: _v["fps"] = 0
		_v["fps_v2"] = true
		_cfg.set_value("s", "fps", _v["fps"]); _cfg.set_value("s", "fps_v2", true)
		_cfg.save("user://settings.cfg")
	# 07/12/2026: os efeitos das skins ficam sempre no máximo (já não há opção); quem tinha desligado ou reduzido sobe uma vez
	if not _v.has("skin_fx_v2"):
		_v["skin_fx"] = 2
		_v["skin_fx_v2"] = true
		_cfg.set_value("s", "skin_fx", 2); _cfg.set_value("s", "skin_fx_v2", true)
		_cfg.save("user://settings.cfg")

func get_v(k: String, def = null):
	if k == "skin_fx": return 2
	return _v.get(k, DEFAULTS.get(k, def))

func set_v(k: String, v) -> void:
	_v[k] = v
	_cfg.set_value("s", k, v)
	_cfg.save("user://settings.cfg")
	changed.emit(k)
	apply()

func _ready() -> void:
	apply()
	# a frequência do ecrã pode mudar depois do arranque (telemóveis com 60/120 Hz adaptativos, outro monitor):
	# verifica de 2 em 2 s e volta a aplicar o limite se mudou
	var tm := Timer.new()
	tm.wait_time = 2.0
	tm.autostart = true
	tm.timeout.connect(func():
		if screen_hz() != _applied_hz: apply())
	add_child(tm)

## frequência do ecrã atual em Hz (arredondada: 59,94 → 60); 60 se o sistema não souber (headless, alguns Android)
func screen_hz() -> int:
	var r := DisplayServer.screen_get_refresh_rate()
	if r < 20.0: return 60
	return int(round(r))

## limite de FPS efetivo para um pedido (0 = automático): sempre a frequência do ecrã ou uma fração inteira dela
## (120 Hz → 120/60/40/30, 90 Hz → 90/45/30, 60 Hz → 60/30). Um limite que não divide a frequência (90 num ecrã de
## 60 ou 120 Hz) faz frames com durações desiguais, que se veem como tremor.
func fps_cap(req: int) -> int:
	var hz := screen_hz()
	if req <= 0 or req >= hz: return hz
	var k := int(ceil(float(hz) / float(req) - 0.001))
	return maxi(1, int(round(float(hz) / float(k))))

## opções do limite de FPS para as definições: automático + frações inteiras do ecrã até 30 FPS
func fps_options() -> Array:
	var hz := screen_hz()
	var out := [0]
	for k in range(2, 5):
		var f := int(round(float(hz) / float(k)))
		if hz % k == 0 and f >= 30: out.append(f)
	return out

var _applied_hz := 0

## Escala da interface pelo tamanho FÍSICO do ecrã: num telemóvel 1600x720 unidades ficam minúsculas (letras de
## 1 mm). Queremos ~7,6 unidades por milímetro (texto de 13 ≈ 1,7 mm, números do HUD bem maiores).
func auto_ui_factor() -> float:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--ui-scale="): return float(a.substr(11))
	if not DisplayServer.is_touchscreen_available(): return 1.0
	var scr := DisplayServer.screen_get_size()
	var dpi := float(DisplayServer.screen_get_dpi())
	if dpi < 60.0 or scr.x <= 0: return 1.0
	var w := float(maxi(scr.x, scr.y)); var h := float(mini(scr.x, scr.y))
	var s := minf(w / 1600.0, h / 720.0)           # píxeis por unidade (stretch expand)
	var units_per_mm := (dpi / 25.4) / s
	return clampf(units_per_mm / 7.6, 1.0, 1.5)

## na partida o HUD fica na grelha de 1600x720 para que foi desenhado (botões grandes ao polegar, sem se
## sobreporem); os textos pequenos do HUD têm tamanho próprio. "hud_scale" muda o tamanho dos botões.
var in_match := false

func ui_factor() -> float:
	return auto_ui_factor() * clampf(float(get_v("ui_size")), 0.8, 1.25)

## resolução 3D: automática nos telemóveis (~900 linhas, com FSR a afinar), ou a escolhida nas definições
func render_scale() -> float:
	var r := float(get_v("render_scale"))
	if r > 0.0: return clampf(r, 0.5, 1.0)
	if not DisplayServer.is_touchscreen_available(): return 1.0
	var scr := DisplayServer.screen_get_size()
	return clampf(900.0 / float(maxi(1, mini(scr.x, scr.y))), 0.6, 1.0)

func apply() -> void:
	var fps: int = int(get_v("fps"))
	# nos menus chega até 60 (poupa bateria e calor); na partida, o que o jogador escolheu. Sempre um divisor do ecrã.
	var hz := screen_hz()
	_applied_hz = hz
	var menu_fps := 30 if bool(get_v("battery_saver")) else (60 if fps <= 0 or fps > 60 else fps)
	var cap := fps_cap(fps) if in_match else fps_cap(menu_fps)
	# com V-Sync (e o Swappy no Android) ligado, um limite igual à frequência fica a cargo do V-Sync: o limitador do
	# Godot (que dorme no CPU) a lutar com o V-Sync faz perder vsyncs de vez em quando. Abaixo da frequência
	# (ex.: 60 num ecrã de 120 Hz) usa o limitador, que no Android também passa o intervalo exato ao Swappy.
	var vsync := DisplayServer.window_get_vsync_mode() != DisplayServer.VSYNC_DISABLED
	Engine.max_fps = 0 if (vsync and cap >= hz) else cap
	if is_inside_tree():
		var root := get_tree().root
		root.content_scale_factor = 1.0 if in_match else ui_factor()
		var rs := render_scale()
		root.scaling_3d_scale = rs
		# FSR só existe no Forward+; no Mobile (o do telemóvel) o motor recusava o pedido com um aviso. Lá fica bilinear.
		var fsr_ok := RenderingServer.get_current_rendering_method() == "forward_plus"
		root.scaling_3d_mode = Viewport.SCALING_3D_MODE_FSR if (rs < 0.99 and fsr_ok) else Viewport.SCALING_3D_MODE_BILINEAR
		root.fsr_sharpness = 0.35
		# MSAA 2x no Médio e Alto (barato nos GPUs de telemóvel, que resolvem no próprio tile); desligado no Baixo
		var aa := int(get_v("aa"))
		root.msaa_3d = Viewport.MSAA_DISABLED if int(get_v("quality")) <= 0 or aa <= 0 else (Viewport.MSAA_4X if aa >= 2 else Viewport.MSAA_2X)
	AudioServer.set_bus_volume_db(0, linear_to_db(maxf(0.0001, float(get_v("vol_master")))))

## vibração do telemóvel (Definições › Vibração): nível mínimo que o acontecimento precisa e duração em ms
func buzz(level: int, ms: int) -> void:
	if int(get_v("vibration", 1)) >= level and OS.has_feature("mobile"): Input.vibrate_handheld(ms)

