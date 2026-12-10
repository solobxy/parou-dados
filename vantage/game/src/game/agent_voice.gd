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

## Narradora do TURF (voz original feita no ElevenLabs, «TURF Announcer»; ficheiros res://assets/vo/vo_ann_<chave>.ogg):
## ronda 1, match point, última ronda, spike plantada/desarmada, 2/3/4 abates, ace e vitória.
## Um só leitor: uma fala nova corta a anterior (nunca duas ao mesmo tempo); as falas dos agentes esperam por ela.
const ANN := ["round1", "matchpoint", "lastround", "plant", "defuse", "2k", "3k", "4k", "ace", "victory", "defeat"]
var _ann_player: AudioStreamPlayer
var _ann_until := 0.0

func announce(key: String, delay := 0.0, db := -1.0) -> void:
	if not key in ANN: return
	if delay > 0.0:
		get_tree().create_timer(delay).timeout.connect(func(): announce(key, 0.0, db))
		return
	var s := Sfx.stream("vo_ann_" + key)
	if s == null or vol() <= 0.001: return
	if _ann_player == null:
		_ann_player = AudioStreamPlayer.new()
		add_child(_ann_player)
	_ann_player.stream = s
	_ann_player.volume_db = db + linear_to_db(maxf(0.0001, vol()))
	_ann_player.play()
	_ann_until = _now() + s.get_length()

## quanto falta para a narradora acabar (para a fala do agente entrar a seguir, não por cima)
func ann_wait() -> float:
	return maxf(0.0, _ann_until - _now())

## início da ronda: ronda 1, match point (uma equipa a uma ronda de ganhar) ou última ronda (as duas)
func round_announce(round_n: int, score: Array, to_win := -1) -> void:
	var tw := to_win if to_win > 0 else int(Data.cfg.rounds.toWin)
	var a := int(score[0]) if score.size() > 0 else 0
	var b := int(score[1]) if score.size() > 1 else 0
	if a == tw - 1 and b == tw - 1: announce("lastround", 0.5)
	elif a == tw - 1 or b == tw - 1: announce("matchpoint", 0.5)
	elif round_n == 1: announce("round1", 0.5)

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
	Sfx.setup_3d(p, max_d)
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
	var ace := round_kills >= enemies and enemies > 1
	var ak := "ace" if ace else ({2: "2k", 3: "3k", 4: "4k"}.get(round_kills, "") as String)
	var after := 0.45
	if ak != "":
		announce(ak, 0.25)
		var st := Sfx.stream("vo_ann_" + ak)
		if st != null: after = 0.25 + st.get_length() + 0.25
	if ace:
		get_tree().create_timer(maxf(0.55, after)).timeout.connect(func(): say_2d(view.me, "ace", -2.0, 0.2))
		return
	if randf() > 0.55: return
	_kill_alt = 1 - _kill_alt
	var key := "kill1" if _kill_alt == 0 else "kill2"
	get_tree().create_timer(maxf(0.45, after)).timeout.connect(func(): say_2d(view.me, key, -4.0, 2.5))

## alguém morreu: o grito sai do sítio onde caiu
func died(pid: int, at: Vector3) -> void:
	if view == null: return
	# gemido de morte na voz do próprio agente (vo_<agente>_dying); sem ele, a fala de morte antiga
	var key := "dying" if stream(agent_of(pid), "dying") != null else "death"
	if pid == view.me: say_2d(pid, key, -3.0, 0.2)
	else: say_at(pid, key, at, -4.0, 26.0, 0.2)

## começo da ronda (fase de compras)
func round_start() -> void:
	clutch_done = false
	if view == null or randf() > 0.6: return
	var key := "round1" if randf() < 0.5 else "round2"
	get_tree().create_timer(2.0).timeout.connect(func(): say_2d(view.me, key, -6.0, 3.0))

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
	var key := "spotted" if kind in ["enemy", "help"] else ("ping" if kind in ["look", "goa", "gob", "goc", "rotate"] else "")
	if key == "": return
	say_2d(pid, key, -5.0 if pid == view.me else -7.0, 2.5)

## fiquei sozinho contra pelo menos um inimigo: uma vez por ronda
func check_clutch() -> void:
	if view == null or clutch_done or not view.alive or view.dm(): return   # Deathmatch: estar sozinho é a regra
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
	if view == null: return
	announce("victory" if won else "defeat", 0.2)
	var k := "victory" if won else "defeat"
	get_tree().create_timer(1.6).timeout.connect(func(): say_2d(view.me, k, -2.0, 0.0))
