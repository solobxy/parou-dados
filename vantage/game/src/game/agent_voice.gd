class_name AgentVoice
extends Node
## Falas dos agentes (vozes originais do TURF, geradas no ElevenLabs; texto em tools/vo_lines.py).
## Como nos FPS táticos: o próprio agente fala ao escolher, ao usar habilidades, ao ter a ult pronta, ao abater,
## ao plantar/desarmar, ao marcar no mapa, no início da ronda, quando fica sozinho e no fim da partida.
## Os outros jogadores ouvem-se no mundo (3D, perto); a ult ouve-se em todo o mapa.
## Ficheiros: res://assets/vo/vo_<agente>_<chave>.ogg

const KEYS := ["select", "c", "q", "e", "x", "ult_ready", "kill1", "kill2", "ace", "round1", "round2",
	"plant", "defuse", "spotted", "ping", "death", "clutch", "victory", "defeat"]

var view: Node3D
var _me_player: AudioStreamPlayer          # falas do próprio jogador: uma de cada vez (a nova corta a anterior)
var _last := {}                             # pid -> segundos da última fala (para não falar por cima de si)
var _kill_alt := 0
var clutch_done := false

func _ready() -> void:
	_me_player = AudioStreamPlayer.new()
	add_child(_me_player)

func vol() -> float:
	return float(Settings.get_v("vol_voice", 1.0))

func agent_of(pid: int) -> String:
	if view == null: return ""
	return str(view.roster.get(pid, {}).get("agent", ""))

func stream(agent: String, key: String) -> AudioStream:
	if agent == "": return null
	return Sfx.stream("vo_%s_%s" % [agent, key])

func _now() -> float:
	return Time.get_ticks_msec() / 1000.0

## o próprio jogador (ou um colega numa comunicação de equipa): sem posição, volume fixo
func say_2d(pid: int, key: String, db := -2.0, cooldown := 1.2, agent := "") -> bool:
	if vol() <= 0.001: return false
	var a := agent if agent != "" else agent_of(pid)
	var s := stream(a, key)
	if s == null: return false
	var t := _now()
	if t - float(_last.get(pid, -99.0)) < cooldown: return false
	_last[pid] = t
	if pid == (view.me if view else -1):
		_me_player.stream = s
		_me_player.volume_db = db + linear_to_db(maxf(0.0001, vol()))
		_me_player.play()
	else:
		var p := AudioStreamPlayer.new()
		p.stream = s
		p.volume_db = db + linear_to_db(maxf(0.0001, vol()))
		add_child(p)
		p.finished.connect(p.queue_free)
		p.play()
	return true

## outro jogador, no mundo: ouve-se perto dele (e atenua com a distância)
func say_at(pid: int, key: String, at: Vector3, db := -2.0, max_d := 30.0, cooldown := 1.2) -> bool:
	if view == null or vol() <= 0.001: return false
	if pid == view.me: return say_2d(pid, key, db, cooldown)
	var s := stream(agent_of(pid), key)
	if s == null: return false
	var t := _now()
	if t - float(_last.get(pid, -99.0)) < cooldown: return false
	_last[pid] = t
	var p := AudioStreamPlayer3D.new()
	p.stream = s
	p.max_distance = max_d
	p.unit_size = 6.0
	p.attenuation_filter_cutoff_hz = 9000.0
	p.volume_db = db + linear_to_db(maxf(0.0001, vol()))
	view.add_child(p)
	p.global_position = at + Vector3(0, 1.5, 0)
	p.finished.connect(p.queue_free)
	p.play()
	return true

# ------------------------------------------------------------------------------------------ momentos
## habilidade lançada (evento CAST do servidor): code 1..4 = c, q, e, x
func cast(owner: int, code: int, at: Vector3) -> void:
	if view == null or code < 1 or code > 4: return
	var key: String = ["c", "q", "e", "x"][code - 1]
	if code == 4:
		# a ult ouve-se em todo o mapa (os inimigos também ficam a saber)
		say_2d(owner, "x", -1.0 if owner == view.me else -5.0, 0.5)
		return
	# as outras nem sempre (senão cansa): 70% para o próprio, 50% para os outros
	if randf() > (0.7 if owner == view.me else 0.5): return
	if owner == view.me: say_2d(owner, key, -4.0, 2.0)
	elif view.is_mate(owner): say_at(owner, key, at, -3.0, 28.0, 2.0)

func ult_ready() -> void:
	if view: say_2d(view.me, "ult_ready", -3.0, 0.5)

## eu abati alguém: ace se foi o último inimigo, senão às vezes uma das duas falas de abate
func my_kill(round_kills: int, enemies: int) -> void:
	if view == null: return
	if round_kills >= enemies and enemies > 1:
		get_tree().create_timer(0.55).timeout.connect(func(): say_2d(view.me, "ace", -2.0, 0.2))
		return
	if randf() > 0.55: return
	_kill_alt = 1 - _kill_alt
	var key := "kill1" if _kill_alt == 0 else "kill2"
	get_tree().create_timer(0.45).timeout.connect(func(): say_2d(view.me, key, -4.0, 2.5))

## alguém morreu: o grito sai do sítio onde caiu
func died(pid: int, at: Vector3) -> void:
	if view == null: return
	if pid == view.me: say_2d(pid, "death", -3.0, 0.2)
	else: say_at(pid, "death", at, -4.0, 26.0, 0.2)

## começo da ronda (fase de compras)
func round_start() -> void:
	clutch_done = false
	if view == null or randf() > 0.6: return
	var key := "round1" if randf() < 0.5 else "round2"
	get_tree().create_timer(1.4).timeout.connect(func(): say_2d(view.me, key, -6.0, 3.0))

## começou a plantar ou a desarmar (eu ou um colega)
func spike_use(pid: int, planting: bool, at: Vector3) -> void:
	if view == null: return
	var key := "plant" if planting else "defuse"
	if pid == view.me: say_2d(pid, key, -3.0, 4.0)
	elif view.is_mate(pid): say_at(pid, key, at, -3.0, 35.0, 4.0)

## marcação no mapa (chega do servidor para mim e para os colegas): fala de quem marcou, como comunicação
func ping(pid: int, kind: String) -> void:
	if view == null or pid <= 0: return
	if not (pid == view.me or view.is_mate(pid)): return
	var key := "spotted" if kind in ["enemy", "help"] else ("ping" if kind in ["look", "goa", "gob", "rotate"] else "")
	if key == "": return
	say_2d(pid, key, -5.0 if pid == view.me else -7.0, 2.5)

## fiquei sozinho contra pelo menos um inimigo: uma vez por ronda
func check_clutch() -> void:
	if view == null or clutch_done or not view.alive: return
	var mates := 0; var enemies := 0
	for pid in view.roster:
		var r: Dictionary = view.roster[pid]
		if int(pid) == view.me: continue
		var al := bool(r.get("alive", true))
		if view.remotes.has(pid): al = view.remotes[pid].alive
		if not al: continue
		if int(r.get("team", -1)) == view.team: mates += 1
		else: enemies += 1
	if mates == 0 and enemies >= 1:
		clutch_done = true
		get_tree().create_timer(0.8).timeout.connect(func(): say_2d(view.me, "clutch", -3.0, 0.5))

func match_over(won: bool) -> void:
	if view: say_2d(view.me, "victory" if won else "defeat", -2.0, 0.0)
