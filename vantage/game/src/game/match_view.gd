class_name MatchView
extends Node3D
## Partida no cliente: previsão do próprio jogador (mesma simulação do servidor, 128 Hz), reconciliação,
## interpolação dos outros, tiros com efeitos imediatos, eventos do servidor (dano, mortes, spike) e HUD.

signal finished(result: Dictionary)

const IN_SEND := 4                       # entradas por pacote (redundância contra perdas)

var info: Dictionary
var me := 0
var team := 0
var atk := 0
var phase := "select"
var phase_end := 0
var round_n := 0
var score := [0, 0]
var roster := {}                         # pid -> {name, team, agent, bot, k, d, a, ...}
var econ := {}
var carrier := 0
var spike := {"state": 255, "carrier": 0, "pos": Vector3.ZERO, "prog": 0.0, "user": 0}

# previsão
var T := 128.0
var DT := 1.0 / 128.0
var st := Sim.State.new()
var ctx := Sim.Ctx.new()
var hist := {}
var client_tick := 0
var started := false
var acc := 0.0
var last_ack := 0
var alive := true
var hp := 100
var armor := 0
var prev_pos := Vector3.ZERO
var cur_pos := Vector3.ZERO
var prev_duck := 0.0
var cur_duck := 0.0
var vis_err := Vector3.ZERO
var resyncs := 0          # vezes que o relógio do cliente foi acertado com o do servidor
var _last_us := 0
var recon_n := 0          # correções da previsão (o servidor discordou do cliente)
var recon_big := 0        # correções de mais de 5 cm (sentem-se como «puxões»)
var recon_max := 0.0
var _netstats := OS.get_cmdline_user_args().has("--netstats")
var _gone := false
var _face_mates := OS.get_cmdline_user_args().has("--face-mates")
var _ns_t := 0.0
var buffered := 0
var dil := 1.0
var resim := false

# tempo do servidor
var snap_tick := 0
var snap_time := 0.0
var srv_est := 0.0
var interp := 5.0                        # ticks de atraso da interpolação dos outros (adaptativo, ver _clock_sample)
# relógio do servidor FILTRADO (antes: reancorado à chegada de cada snapshot, o que fazia tremer os outros jogadores e
# mexia 1–2 ticks no «lag» enviado para a compensação). server_tick_now() = _now()·T + _clk_off.
# _clk_off segue o MÁXIMO das amostras (tick − chegada·T) do último segundo, ou seja, o snapshot que chegou com menos
# atraso; muda no máximo +0,1 / −0,05 tick por snapshot (nunca anda para trás) e só salta se errar mais de 16 ticks.
var _clk_off := 0.0
var _clk_ok := false
var _clk_win: Array = []                 # [chegada (s), amostra] do último segundo
var _late_win: Array = []                # atraso de cada snapshot face ao relógio (ticks), últimos 128
var _late_n := 0
var clock_steps := 0                     # saltos do relógio (arranque, mudança de rede)
var late95 := 0.0                        # percentil 95 do atraso dos snapshots (ticks)
var interp_target := 5.0
const INTERP_MIN := 2.5                  # ticks (≈20 ms): um snapshot (2 ticks) + folga
const INTERP_MAX := 8.0                  # 62,5 ms: cobre a rede má testada (60±15 ms, 3 % perda: 7,5–8,5) com a extrapolação de 4 ticks
const EXTRAP_MAX := 4.0                  # ticks (≈31 ms, dois snapshots) de extrapolação antes de parar
var extrap_n := 0                        # vezes que um jogador foi extrapolado (estatística)
# acertos previstos (hit markers e faíscas logo no tiro; o servidor continua a decidir o dano)
var _view_at := 0.0                      # tick (do servidor) em que os outros estavam na vista quando este tick foi feito
var _pred := {}                          # pid da vítima -> Array de [tempo (s), cabeça]
var pred_n := 0                          # tiros com acerto previsto
var pred_ok := 0                         # confirmados pelo servidor
var pred_bad := 0                        # previstos e não confirmados (falso positivo)
var pred_miss := 0                       # dano do servidor sem previsão (falso negativo)

# outros jogadores
var remotes := {}
var rbuf := {}                           # pid -> Array de [tick, pos, yaw, pitch, duck, flags, wid, hp, armor]
var seen_ev := {}

# entrada
var yaw := 0.0
var pitch := 0.0
var move := Vector2.ZERO
var buttons := 0
var tap := 0          # botões carregados desde o último tick (um toque rápido nunca se perde)
var slot_req := 0
var walk_lock := false
var look_kick := Vector2.ZERO            # coice visual da câmara (não muda a pontaria)
# recuo na vista (como no Valorant): a câmara e a mira sobem com a rajada para o centro do ecrã ficar onde as balas
# vão (a simulação soma o recuo à direção da bala, ver Sim.recoil_deg). Só visual: o yaw/pitch enviado ao servidor
# continua a ser a pontaria «crua», por isso a simulação e a paridade não mudam. (yaw, pitch) em radianos.
var recoil_view := Vector2.ZERO
var _rc_last := Vector2.ZERO             # recuo (yaw, pitch) do último tiro próprio
var _rc_spray := 0.0                     # st.spray logo a seguir a esse tiro (a recuperação segue a da simulação)
var _rc_wid := -1
var shake_amt := 0.0                     # tremor de explosões (só visual)
var spectate := 0
var _wipe_for := -1
var _wipe_hold := 0.0
const SpecWipeDelay := 0.15   # a câmara troca debaixo da cortina
var _spec_shown := -1          # jogador que está a ser visto pelos olhos (corpo escondido, braços dele na vista)
var _spec_reload := false
var _spec_prev := Vector3.ZERO
var round_kills := 0
var abil: AbilitiesView
var voice: AgentVoice
var orbs: OrbsView
var drops: DropsView
var _spike_user := 0
var _my_step := 0.0
var assist := AimAssist.new()
var voice_chat: VoiceChat
var doors: DoorsView
var ab_n := {"c": 0, "q": 0, "e": 0, "x": 0}
## assinatura a recarregar: segundos (relógio local em ms em que fica pronta) ou abates que faltam
var rech_at := 0
var rech_kills := 0
var ult_pts := 0
var ult_ready := false
var x_active := 0
var mate_ammo := {}         # pid -> [carregador, reserva] dos colegas (para o espectador)
var revealed := {}           # pid -> true (inimigo revelado por habilidade)
var earned = null            # explicação do dinheiro da ronda anterior (servidor, mensagem econ do início da ronda)
var death_marks: Array = []  # colegas mortos nesta ronda: [{pid, pos, t}] (ícone no chão e no minimapa)

# câmara da própria morte (como no Valorant): ~2,5 s a ver o próprio corpo a cair e quem matou, escurece e passa ao colega
const DEATHCAM_S := 2.5
const DEATHCAM_FADE := 0.25
var _dc_t := -1.0            # segundos desde a morte (−1: sem câmara da morte)
var _dc_eye := Vector3.ZERO
var _dc_yaw := 0.0
var _dc_pitch := 0.0
var _dc_killer := 0
var _dc_kpos := Vector3.INF  # última posição conhecida de quem me matou (dano)
var _dc_body: RemotePlayer
var _dc_wid := -1
var _dc_hips := Vector3.INF

# nós
var level: Level
var cam: Camera3D
var arms: ViewArms
var fx: Fx
var sprays: SpraysView                   # sprays desta ronda (de todos)
var hud: Hud
var audio_listener: AudioListener3D
var _last_slot := -1
var _last_conc := 0
var _rshots := {}          # pid -> tiros ouvidos (camada da skin de 2 em 2 nas automáticas)
var _last_reload := 0
var _shot_sfx := {}
var _land_prev := true

func setup(m: Dictionary) -> void:
	info = m
	T = float(Data.cfg.tick); DT = 1.0 / T
	me = int(m.you); team = int(m.team); atk = int(m.atk)
	phase = m.phase; phase_end = int(m.phase_end if m.has("phase_end") else m.phaseEnd)
	round_n = int(m.round); score = m.score
	if phase == "select": Music.play("queue")
	else: Music.stop(1.0)
	for p in m.players: roster[int(p.pid)] = p
	ctx.world = Data.world; ctx.cfg = Data.cfg; ctx.weapons = Data.weapons; ctx.seed = int(m.seed); ctx.pid = me
	srv_est = float(m.tick)
	snap_tick = int(m.tick); snap_time = _now()

func _ready() -> void:
	level = Level.new()
	add_child(level)
	# o mapa monta-se depois da escolha de agentes, por trás do ecrã VS (fase "load"): MATCH FOUND, o cartão do mapa e a
	# escolha ficam fluidos. A entrar a meio (religar), monta-se já.
	if phase != "select": _build_level()
	cam = Camera3D.new()
	cam.near = 0.02
	cam.far = 220.0
	cam.keep_aspect = Camera3D.KEEP_WIDTH
	cam.fov = float(Settings.get_v("fov", 103.0))
	add_child(cam)
	cam.current = true
	var look := _my_look()
	arms = ViewArms.new(look)
	arms.skins = _skins_of(me)
	arms.levels = _levels_of(me)
	cam.add_child(arms)
	fx = Fx.new()
	add_child(fx)
	sprays = SpraysView.new()
	sprays.view = self
	add_child(sprays)
	if info.get("sprays") is Array: sprays.set_list(info.sprays)   # entrar a meio da ronda: os que já lá estão
	# gun buddy na arma da 1.ª pessoa (segue a arma que está na mão)
	var bf := GunBuddy.Follow.new()
	bf.view = self
	arms.add_child(bf)
	abil = AbilitiesView.new()
	abil.view = self
	add_child(abil)
	voice = AgentVoice.new()
	voice.view = self
	add_child(voice)
	orbs = OrbsView.new()
	orbs.view = self
	add_child(orbs)
	drops = DropsView.new()
	drops.view = self
	add_child(drops)
	if info.has("orbs"): orbs.set_list(info.orbs)
	if info.has("drops"): drops.set_list(info.drops)
	doors = DoorsView.new()
	doors.view = self
	add_child(doors)
	doors.build(Data.map)
	hud = Hud.new()
	hud.view = self
	add_child(hud)
	voice_chat = VoiceChat.new()
	voice_chat.view = self
	add_child(voice_chat)
	Net.snapshot.connect(_on_snapshot)
	Net.message.connect(_on_msg)
	# ligação perdida a meio (o servidor dá a partida a um bot ou fecha-a): voltar ao menu com aviso, em vez de ficar
	# preso na escolha de agente ou num jogo parado
	Net.status_changed.connect(_on_net_status)
	level.set_barriers(Data.map, phase == "buy")
	hud.on_phase()
	if phase == "load": _show_vs()

var _level_built := false
var vs_screen: VsScreen

func _build_level() -> void:
	if _level_built: return
	_level_built = true
	level.build(Data.map, int(Settings.get_v("quality", 1)))

## ecrã VS por cima de tudo (menos o MATCH FOUND) enquanto dura a fase "load"; o mapa monta-se 2 frames depois de ele
## aparecer (a montagem prende o jogo uns instantes e assim já se vê o VS)
func _show_vs() -> void:
	if vs_screen == null:
		var top := CanvasLayer.new()
		top.layer = 45
		add_child(top)
		vs_screen = VsScreen.new()
		vs_screen.view = self
		top.add_child(vs_screen)
		vs_screen.tree_exited.connect(top.queue_free)
	if not _level_built:
		await get_tree().process_frame
		await get_tree().process_frame
		_build_level()

func _exit_tree() -> void:
	if Net.snapshot.is_connected(_on_snapshot): Net.snapshot.disconnect(_on_snapshot)
	if Net.message.is_connected(_on_msg): Net.message.disconnect(_on_msg)
	Sfx.clear_world()
	# o mundo local é partilhado entre jogos: tirar paredes e portas que tenham ficado ligadas
	for k in SimWorld.DYN: Data.world.dyn_off(k)

func _now() -> float: return Time.get_ticks_usec() / 1000000.0

func _my_look() -> Dictionary:
	var r: Dictionary = roster.get(me, {})
	var a: Dictionary = Data.agent_by_key.get(r.get("agent", ""), Data.agents[0])
	return a.look

func _skins_of(pid: int) -> Dictionary:
	var r: Dictionary = roster.get(pid, {})
	var out := {}
	var sk = r.get("skins", {})
	if sk is Dictionary:
		# só skins que ainda existem nos dados: ids antigos (v25.1 tirou quase todas as skins) ficam de fora, aspeto de origem
		# (variante de cor que já não existe: fica a skin na variante de origem)
		for k in sk:
			var n := WeaponModels.norm(str(sk[k]))
			if n != "": out[k] = n
	return out

## nível de cada skin de `pid` (arma -> 1..4), o que o dono escolheu mostrar (como no Valorant): todos veem os mesmos
## efeitos. Sem "lv" no roster (dados de teste) fica vazio = nível máximo.
func _levels_of(pid: int) -> Dictionary:
	var lv = roster.get(pid, {}).get("lv", null)
	if not (lv is Dictionary): return {}
	var out := {}
	for k in _skins_of(pid): out[k] = clampi(int(lv.get(k, 1)), 1, Data.level_max())
	return out

func _lv(pid: int, wkey: String) -> int:
	var lv = roster.get(pid, {}).get("lv", null)
	if not (lv is Dictionary): return Data.level_max()
	return clampi(int(lv.get(wkey, 1)), 1, Data.level_max())

## buddy de cada arma de `pid` (arma -> buddy), como o dono equipou
func buddies_of(pid: int) -> Dictionary:
	var b = roster.get(pid, {}).get("bud", {})
	return b if b is Dictionary else {}

## colega: a mesma equipa; no Deathmatch (todos contra todos) só eu
func is_mate(pid: int) -> bool:
	if dm(): return pid == me
	return int(roster.get(pid, {}).get("team", -1)) == team

## Deathmatch: todos contra todos (o servidor manda info.dm); p.team só arruma, não diz quem é colega
func dm() -> bool: return bool(info.get("dm", false))

## Deathmatch: [os meus abates, os do melhor dos outros]
func dm_scores() -> Array:
	var mine := 0; var best := 0
	for pid in roster:
		var k := int(roster[pid].get("k", 0))
		if int(pid) == me: mine = k
		else: best = maxi(best, k)
	return [mine, best]

## Deathmatch: o meu lugar pela tabela de abates (como o servidor: abates, depois menos mortes)
func dm_place(pid: int = -1) -> int:
	if pid < 0: pid = me
	var r: Dictionary = roster.get(pid, {})
	var k := int(r.get("k", 0)); var d := int(r.get("d", 0))
	var n := 1
	for q in roster:
		if int(q) == pid: continue
		var o: Dictionary = roster[q]
		var ok := int(o.get("k", 0)); var od := int(o.get("d", 0))
		if ok > k or (ok == k and (od < d or (od == d and int(q) < pid))): n += 1
	return n

func side() -> String: return "atk" if team == atk else "def"

## segundos que ainda faltam para poder comprar depois de as barreiras caírem (como no Valorant)
func buy_grace_left() -> float:
	if phase != "live": return 0.0
	var R: Dictionary = Data.cfg.rounds
	var since := float(phase_end) - float(R.roundS) * T
	return maxf(0.0, float(R.get("buyGraceS", 0.0)) - (server_tick_now() - since) / T)

func in_buy_zone() -> bool:
	if dm(): return true   # Deathmatch: escolhe-se a arma onde se nasce
	var r: Array = Data.map.meta.buy[side()]
	return cur_pos.x >= float(r[0]) and cur_pos.x <= float(r[2]) and cur_pos.z >= float(r[1]) and cur_pos.z <= float(r[3])

## combate em equipa (TDM): sem spike nem rondas, renasce-se (info.tdm vem do servidor: kills, respawnS, buyS)
func tdm() -> bool: return info.get("tdm") != null

## regras de rondas desta partida (Swiftplay: primeiro a 5): toWin e half do servidor, senão as do config
func rounds() -> Dictionary:
	var r: Dictionary = Data.cfg.rounds.duplicate()
	if info.get("rounds") is Dictionary: r.merge(info.rounds, true)
	return r

var _spawned_at := -1e9   # TDM: hora local em que renasci (a loja fica aberta tdm.buyS segundos)

## pode abrir a loja: fase de compras, ou os primeiros segundos da ronda sem ter saído da zona de compra
func can_buy() -> bool:
	if not alive or bool(info.get("rush", false)) or info.get("esc") is Dictionary: return false   # Spike Rush e Escalada: armas dadas, não se compra
	if tdm() and phase == "live": return _now() - _spawned_at < float(info.tdm.get("buyS", 8.0))
	return phase == "buy" or (buy_grace_left() > 0.0 and in_buy_zone())

func server_tick_now() -> float:
	if _clk_ok: return _now() * T + _clk_off
	return float(snap_tick) + (_now() - snap_time) * T

## uma amostra do relógio por snapshot (ver _clk_off) e, de 8 em 8, o alvo da interpolação adaptativa:
## espaçamento dos snapshots + percentil 95 do atraso deles + meio tick, +2 ticks com perdas acima de 2 %.
func _clock_sample(tick: float) -> void:
	var now := _now()
	var smp := tick - now * T
	if not _clk_ok or absf(smp - _clk_off) > 16.0:
		_clk_off = smp
		_clk_ok = true
		_clk_win.clear(); _late_win.clear()
		clock_steps += 1
	_clk_win.append([now, smp])
	while _clk_win.size() > 1 and now - float(_clk_win[0][0]) > 1.0: _clk_win.pop_front()
	var best := -INF
	for e in _clk_win: best = maxf(best, float(e[1]))
	_clk_off += clampf(best - _clk_off, -0.05, 0.1)
	_late_win.append(maxf(0.0, _clk_off - smp))
	while _late_win.size() > 128: _late_win.pop_front()
	_late_n += 1
	if _late_n % 8 == 0 and _late_win.size() >= 16:
		var arr := _late_win.duplicate()
		arr.sort()
		late95 = float(arr[int(0.95 * float(arr.size() - 1))])
		var tgt := float(Data.cfg.snapshotEvery) + late95 + 0.5 + (2.0 if Net.loss > 0.02 else 0.0)
		interp_target = clampf(tgt, INTERP_MIN, INTERP_MAX)

# ------------------------------------------------------------------------------------------ ciclo
## tick em que as entradas deste momento devem ir marcadas para chegarem a tempo ao servidor: o tick que o servidor
## tem agora (estimado pelo último snapshot) + ida e volta + uma pequena reserva para a variação da rede
func _want_tick() -> float:
	var target := 2.0 + ceilf(Net.jitter / 2.0 / (1000.0 / T))
	return server_tick_now() + Net.rtt / (1000.0 / T) + target

## volta a acertar o relógio do cliente com o do servidor. Antes não havia: depois de morrer o cliente parava de
## contar e, na ronda seguinte, ficava dezenas de segundos atrás — todas as entradas chegavam tarde, eram
## deitadas fora e o jogador não se mexia (só a mira, que é local).
func _resync(want: float) -> void:
	var t := int(round(want))
	if t < client_tick:
		for k in hist.keys():
			if k > t: hist.erase(k)
	client_tick = t
	acc = 0.0
	dil = 1.0
	resyncs += 1

func _process(d: float) -> void:
	# tempo real entre frames (o delta do Godot é cortado quando um frame demora muito, e esse tempo perdia-se)
	var now_us := Time.get_ticks_usec()
	var real_d := d if _last_us == 0 else clampf(float(now_us - _last_us) / 1000000.0, 0.0, 0.5)
	_last_us = now_us
	# capturas de teste (--face-mates): na fase de compra, virar para o colega mais perto (etiquetas por cima deles)
	if _face_mates and phase == "buy" and alive and cam:
		var best := 1e9; var to := Vector3.ZERO
		for pid in remotes:
			var rp: RemotePlayer = remotes[pid]
			if rp.mate and rp.alive:
				var dv := rp.global_position - cam.global_position
				if dv.length() > 2.0 and dv.length() < best: best = dv.length(); to = dv
		if best < 1e8: yaw = atan2(-to.x, -to.z); pitch = -0.05
	var playing := phase in ["buy", "live", "planted", "end"]
	if started and playing and alive:
		# muito atrás (entradas a chegar tarde) ou muito à frente (atraso a mais): acerta de uma vez
		var lead := float(client_tick) - _want_tick()
		if lead < -12.0 or lead > 64.0: _resync(_want_tick())
		# dilatação do tempo: manter 2-4 entradas à espera no servidor
		# (medido: com folga de +3 ficavam 5–6 à espera numa rede boa, ≈40 ms; com +1 ficam 3–4)
		var target := 2.0 + ceilf(Net.jitter / 2.0 / (1000.0 / T))
		if buffered < target: dil = lerpf(dil, 1.06, 0.2)
		elif buffered > target + 1: dil = lerpf(dil, 0.97, 0.2)   # cada entrada a mais à espera é +7,8 ms de atraso
		else: dil = lerpf(dil, 1.0, 0.2)
		acc += real_d * dil
		var n := 0
		while acc >= DT and n < 24:
			_tick()
			acc -= DT
			n += 1
		if n >= 24: acc = 0.0
	_render(d)
	hud.update_frame(d)
	if _netstats:
		_ns_t += d
		if _ns_t >= 10.0:
			_ns_t = 0.0
			print("NETSTATS rtt=%.0f jitter=%.0f recon=%d big=%d max=%.3f buffered=%d dil=%.2f resyncs=%d fps=%d phase=%s music=%s interp=%.2f tgt=%.2f late95=%.2f clk_steps=%d extrap=%d pred=%d ok=%d bad=%d miss=%d" % [Net.rtt, Net.jitter, recon_n, recon_big, recon_max, buffered, dil, resyncs, Engine.get_frames_per_second(), phase, Music.cur, interp, interp_target, late95, clock_steps, extrap_n, pred_n, pred_ok, pred_bad, pred_miss])

var _smart_ads_t := 0.0
var _smart_zoomed := false
var _smart_lost := 0.0

func _tick() -> void:
	client_tick += 1
	var cmd := Sim.Cmd.new()
	var b := buttons | tap
	tap = 0
	# disparo inteligente (definições): com a mira em cima de um inimigo, dispara sozinho; nunca com snipers sem mira
	# (o primeiro tiro sem ADS desperdiça-se) nem com armas brancas
	# Definições › Smart firing: 1 = dispara; 2 = entra na mira (ADS) e dispara, e sai da mira quando já não há alvo
	# (como os modos «com zoom» do disparo inteligente do Valorant Mobile)
	var sf := int(Settings.get_v("smart_fire", 1))
	# só com o jogador parado (sem joystick nem corrida automática): a andar nunca dispara sozinho
	var on_t := sf >= 1 and alive and phase in ["live", "planted"] and assist.on_body_t >= AimAssist.SMART_DELAY and move == Vector2.ZERO
	if on_t:
		var w := Data.weapon(st.inv[st.slot])
		var cls := str(w.get("cls", ""))
		var can_ads := sf == 2 and w.has("ads") and cls != "shotgun" and cls != "melee"
		if can_ads and int(st.zoom) == 0 and _smart_ads_t <= 0.0:
			b |= Sim.ALT; _smart_zoomed = true; _smart_ads_t = 0.35
		elif cls != "melee" and not (cls == "sniper" and int(st.zoom) == 0) and not w.get("ability", false): b |= Sim.FIRE
		_smart_lost = 0.0
	elif _smart_zoomed:
		_smart_lost += 1.0 / T
		if _smart_lost > 0.6 and int(st.zoom) > 0 and _smart_ads_t <= 0.0: b |= Sim.ALT; _smart_zoomed = false; _smart_ads_t = 0.35
		elif int(st.zoom) == 0: _smart_zoomed = false
	_smart_ads_t = maxf(0.0, _smart_ads_t - 1.0 / T)
	if walk_lock: b |= Sim.WALK
	cmd.set_from(move, yaw, pitch, b, slot_req)
	slot_req = 0
	cmd.tick = client_tick
	cmd.lag = clampf(float(client_tick) - (server_tick_now() - interp), 0.0, 4000.0)
	# o mesmo instante que o servidor vai usar para recuar os alvos (match.mjs resolveShot): tick − lag, com os limites dele
	var max_rew := float(roundi(float(Data.cfg.maxRewindMs) / 1000.0 * T))
	_view_at = float(client_tick) - round(cmd.lag * 16.0) / 16.0
	if last_ack > 0: _view_at = maxf(_view_at, float(last_ack) - 14.0)
	_view_at = clampf(_view_at, float(client_tick) - max_rew, float(client_tick))
	ctx.events = []
	ctx.confine = Data.map.meta.buy[side()] if phase == "buy" else null
	if phase == "end": cmd.btn &= ~Sim.USE
	prev_pos = cur_pos; prev_duck = cur_duck
	Sim.step(st, cmd, ctx)
	cur_pos = Vector3(st.x, st.y, st.z); cur_duck = st.duck
	hist[client_tick] = [cmd, st.copy()]
	# na fase de compras também se dispara (com som e marcas), só não faz dano
	for ev in ctx.events: _own_shot(ev)
	_send_inputs()
	# sons e animações a partir do estado
	# arma na mão: sempre a do slot atual (no início da partida e ao comprar outra arma no mesmo slot também)
	var wkey: String = Data.weapon(st.inv[st.slot]).key
	if st.slot != _last_slot or wkey != arms.key:
		if st.slot != _last_slot or arms.key != "":
			Sfx.play("equip_" + str(Data.weapon(st.inv[st.slot]).cls), -5.0)
			# skin: o som próprio de sacar a arma (por cima do mecânico)
			var sc := _skin_col(me, wkey)
			if Data.skin_fx_at(sc, _lv(me, wkey), "equip"): Sfx.play("skin_%s_equip" % sc, -7.0, 1.0, false)
		_last_slot = st.slot
		arms.key = wkey
	if st.reload_t > 0 and _last_reload == 0:
		# duração real da recarga (Outlaw com 1 bala, Bucky/Marshal parciais são mais curtas que reloadS)
		# os sons (carregador fora, dentro, ferrolho) tocam presos à animação, em ViewArms._reload_sfx
		arms.reload(float(st.reload_t) / float(Data.cfg.tick))
	_last_reload = st.reload_t
	# atordoado (Tecton): zumbido nos ouvidos ao ser apanhado
	if st.conc_t > 0 and _last_conc == 0: Sfx.play("abil_stun", -3.0, 1.0, false)
	_last_conc = st.conc_t
	if st.ground and not _land_prev: Sfx.play("step", -2.0, 0.85)
	_land_prev = st.ground
	# os meus passos: a correr ouvem-se (mais baixos do que os dos outros); a andar devagar ou agachado não
	var hv := Vector2(st.vx, st.vz).length()
	var quiet := (buttons & Sim.WALK) != 0 or st.crouch
	if alive and st.ground and hv > 0.5 and not quiet:
		_my_step += hv / T
		if _my_step > RemotePlayer.STEP_M:
			_my_step = 0.0
			Sfx.play("step", -9.0, 1.0)
	elif not st.ground or hv < 0.3:
		_my_step = RemotePlayer.STEP_M * 0.6

func _send_inputs() -> void:
	var list := []
	for t in range(client_tick - IN_SEND + 1, client_tick + 1):
		if hist.has(t): list.append(hist[t][0])
	var b := PackedByteArray()
	b.resize(6 + list.size() * 15)
	b[0] = Net.T_INPUT
	b.encode_u32(1, last_ack)
	b[5] = list.size()
	var o := 6
	for c in list:
		b.encode_u32(o, c.tick); b.encode_s8(o + 4, c.qmx); b.encode_s8(o + 5, c.qmz)
		b.encode_u16(o + 6, c.qyaw); b.encode_s16(o + 8, c.qpitch); b.encode_u16(o + 10, c.btn); b[o + 12] = c.slot
		b.encode_u16(o + 13, clampi(int(round(c.lag * 16.0)), 0, 65535))
		o += 15
	Net.send_realtime(b)

# ------------------------------------------------------------------------------------------ tiros próprios
func _own_shot(ev: Dictionary) -> void:
	if resim: return
	var w := Data.weapon(int(ev.wid))
	var skin: String = arms.skins.get(w.key, "")
	var col := WeaponModels.tracer_color(skin, arms.lv_of(w.key))
	var o := Vector3(ev.ox, ev.oy, ev.oz)
	var mz := arms.muzzle()
	var k := 0
	# acerto previsto: os mesmos alvos, caixas e penetração que o servidor vai testar (ver _predict_ray)
	var predict: bool = w.cls != "melee" and phase in ["live", "planted"]
	var targets := _pred_targets() if predict else []
	var hit_vic := {}                        # pid -> cabeça
	var dlist: Array = ev.dirs
	if ev.has("split"):
		# Bucky (botão direito): o cartucho só abre em chumbos a ev.split m (igual ao servidor, match.mjs)
		var c: Vector3 = ev.cdir
		var sd := float(ev.split)
		var ht := Data.world.ray(o.x, o.y, o.z, c.x, c.y, c.z, sd)
		if not targets.is_empty():
			var ph0: Array = _predict_ray(o, c, w, targets)
			if not ph0.is_empty() and float(ph0[0]) < ht: ht = float(ph0[0])
		if ht < sd:
			dlist = []
			for _i in (ev.dirs as Array).size(): dlist.append(c)
		else: o = o + c * sd
	for dv in dlist:
		var dir: Vector3 = dv
		var maxd: float = float(w.get("range", 200.0)) if w.cls == "melee" else 200.0
		var t := Data.world.ray(o.x, o.y, o.z, dir.x, dir.y, dir.z, maxd)
		var nrm := surface_normal(o, o + dir * t) if t != INF else Vector3.UP
		var end := o + dir * (t if t != INF else maxd)
		var ph: Array = _predict_ray(o, dir, w, targets) if not targets.is_empty() else []
		if not ph.is_empty():
			end = o + dir * float(ph[0])
			hit_vic[ph[1]] = bool(hit_vic.get(ph[1], false)) or ph[2] == "head"
		if w.cls != "melee":
			# o traçador pára no corpo quando acerta (antes atravessava os inimigos)
			if k < 6: fx.tracer(mz, end, col, 0.010 if w.get("pellets", 1) > 1 else 0.013)
			if not ph.is_empty():
				fx.blood(end, dir, ph[2] == "head")
			elif t != INF:
				fx.impact(end, nrm, 1)
				if k < 2: Sfx.play_at(self, end, "impact", -8.0, 35.0)
		k += 1
	if not hit_vic.is_empty():
		var head := false
		var now := _now()
		for v in hit_vic:
			head = head or bool(hit_vic[v])
			if not _pred.has(v): _pred[v] = []
			(_pred[v] as Array).append([now, bool(hit_vic[v])])
		pred_n += 1
		hud.hit_marker(head, false, 0)
		Sfx.play("head" if head else "hit", -3.0 if head else -6.0)
	if w.cls == "melee":
		arms.swing(0.45)
		Sfx.play("knife", -2.0)
		return
	arms.recoil(vm_kick(w))
	# recuo desta bala (o mesmo que a simulação somou à direção): a vista vai para lá (ver _render)
	# o recuo que a simulação usou nesta bala (com trocas laterais e multiplicadores a correr/agachado/ADS)
	var rc := Vector2(float(ev.up), float(ev.side)) if ev.has("up") else Sim.recoil_deg(w, int(ev.n))
	_rc_last = Vector2(deg_to_rad(rc.y), deg_to_rad(rc.x))
	_rc_spray = maxf(st.spray, 0.001)
	_rc_wid = int(ev.wid)
	# coice rápido por tiro por cima do recuo (pequeno e curto, para a vista não se afastar das balas)
	var pk := deg_to_rad(clampf(0.1 + 0.3 * float(w.recoil.climb), 0.15, 1.0))
	look_kick += Vector2(pk * 0.12 * (1.0 if int(ev.n) % 2 == 0 else -1.0), pk)
	if not w.get("silenced", false): fx.flash(mz, -cam.global_transform.basis.z, WeaponModels.flash_color(str(arms.skins.get(w.key, "")), arms.lv_of(w.key)))
	# cápsula vazia a saltar para a direita (todas as armas de fogo)
	if w.cls != "melee" and Settings.get_v("shells", 1): fx.shell(arms.eject_point(), cam.global_transform.basis.x, cam.global_transform.basis.y, cam.global_transform.basis.z, arms.view_scale())
	Sfx.play(_shot_name(me, w), -1.0 if not w.get("silenced", false) else -6.0)
	Sfx.play_shot_layers(str(w.key))
	_skin_layer(me, w, int(ev.n), Vector3.INF)
	# cápsula a cair no chão um pouco depois (nas automáticas nem sempre, para não virar chuva)
	if w.cls != "shotgun" and (not w.get("auto", false) or randf() < 0.4):
		var cp := cam.global_position + cam.global_transform.basis * Vector3(0.35, -1.4, 0.2)
		get_tree().create_timer(randf_range(0.35, 0.55)).timeout.connect(func(): Sfx.play_at(self, cp, "casing", -12.0, 15.0))
	hud.on_fire(w)

const ENEMY_TRACER := Color(1.0, 0.48, 0.3)

## normal da superfície onde o tiro de `from` acabou em `end` (as caixas do mundo estão alinhadas com os eixos):
## as marcas de bala ficam encostadas à parede/chão, mesmo com tiros de lado (antes as dos outros viravam-se para o atirador)
static func surface_normal(from: Vector3, end: Vector3) -> Vector3:
	var dir := end - from
	if dir.length_squared() < 1e-8: return Vector3.UP
	dir = dir.normalized()
	var o := end - dir * 0.25
	var W: SimWorld = Data.world
	if W.ray(o.x, o.y, o.z, dir.x, dir.y, dir.z, 0.6) == INF: return -dir
	match W.hit_axis:
		0: return Vector3(-signf(dir.x), 0, 0)
		1: return Vector3(0, -signf(dir.y), 0)
		_: return Vector3(0, 0, -signf(dir.z))

# ------------------------------------------------------------------------------------------ snapshots
func _on_snapshot(b: PackedByteArray) -> void:
	var tick := b.decode_u32(1)
	if tick < snap_tick: return
	var ack := b.decode_u32(5)
	buffered = b.decode_s8(9)
	var has_self := b[10] == 1
	snap_tick = tick; snap_time = _now()
	_clock_sample(float(tick))
	var o := 11
	if has_self:
		var s := Sim.State.new()
		o = _read_self(b, o, s)
		if not alive:
			_end_spectate()
			_reset_deathcam()
			alive = true
			# voltou a nascer: o relógio parou enquanto estava morto
			if started: _resync(_want_tick())
			arms.visible = true
		if not started and phase in ["buy", "live", "planted", "end"]:
			started = true
			client_tick = int(tick) + int(ceil(Net.rtt / 2.0 / (1000.0 / T))) + 4
			_adopt(s)
			hist.clear()
			last_ack = ack
		elif started and ack > last_ack:
			last_ack = ack
			if hist.has(ack):
				var mine: Sim.State = hist[ack][1]
				var err := Vector3(mine.x - s.x, mine.y - s.y, mine.z - s.z).length()
				if err > 1e-4 or mine.slot != s.slot or mine.ammo[mine.slot] != s.ammo[s.slot] or mine.inv != s.inv or mine.reload_t != s.reload_t or mine.can_use != s.can_use or mine.mv_n != s.mv_n or mine.slow_t != s.slow_t or mine.conc_t != s.conc_t or mine.mv_btn != s.mv_btn:
					_reconcile(ack, s, err)
			else:
				_adopt(s)
			for t in hist.keys():
				if t < ack - 8: hist.erase(t)
	else:
		if alive and started:
			alive = false
			arms.visible = false
			_start_deathcam()
			hud.on_death()
	# outros
	var n := b[o]; o += 1
	for i in n:
		var pid := b[o]
		var pos := Vector3(b.decode_float(o + 1), b.decode_float(o + 5), b.decode_float(o + 9))
		var y := b.decode_u16(o + 13) / 65536.0 * TAU
		var p := b.decode_s16(o + 15) / 32767.0 * (PI / 2.0)
		var duck := b[o + 17] / 255.0
		var flags := b[o + 18]
		revealed[pid] = (flags & 128) != 0
		var wid := b[o + 19]
		var rhp := b[o + 20]
		var rar := b[o + 21]
		var ram := b[o + 22]; var rres := b[o + 23]     # munição (só colegas; 255 = não se sabe)
		o += 24
		if not rbuf.has(pid): rbuf[pid] = []
		var arr: Array = rbuf[pid]
		arr.append([int(tick), pos, y, p, duck, flags, wid, rhp, rar])
		mate_ammo[pid] = [ram, rres]
		while arr.size() > 40: arr.pop_front()
		if not remotes.has(pid): _make_remote(pid)
	# spike
	var sst := b[o]
	if sst != 255:
		spike.state = sst; spike.carrier = b[o + 1]
		spike.pos = Vector3(b.decode_float(o + 2), b.decode_float(o + 6), b.decode_float(o + 10))
		spike.prog = b.decode_u16(o + 14) / 65535.0
		spike.user = b[o + 16]
		if spike.user != _spike_user:
			_spike_user = spike.user
			if spike.user != 0 and spike.prog < 0.25:
				var upos: Vector3 = cur_pos if spike.user == me else (remotes[spike.user].global_position if remotes.has(spike.user) else spike.pos)
				voice.spike_use(spike.user, sst != 2, upos)
				# colega a plantar / a desarmar: placa por baixo do relógio (como no Valorant)
				if spike.user != me and is_mate(spike.user): hud.event_plate("ALLY PLANTING" if sst != 2 else "ALLY DEFUSING", UI.ALLY)
		o += 17
	else:
		o += 1
	# entidades das habilidades
	o = abil.read(b, o)
	# portas do mapa
	o = doors.read(b, o)
	# eventos
	var ne := b[o]; o += 1
	for i in ne:
		var eid := b.decode_u16(o)
		var et := b[o + 2]
		o += 3
		match et:
			1:
				var pid := b[o]; var wid := b[o + 1]
				var org := Vector3(b.decode_float(o + 2), b.decode_float(o + 6), b.decode_float(o + 10))
				var np := b[o + 14]
				var ends := []
				for k in np:
					var q := o + 15 + k * 13
					ends.append([Vector3(b.decode_float(q), b.decode_float(q + 4), b.decode_float(q + 8)), b[q + 12]])
				o += 15 + np * 13
				if not seen_ev.has(eid): _remote_shot(pid, wid, org, ends)
			2:
				var att := b[o]; var vic := b[o + 1]; var dmg := b[o + 2]; var zone := b[o + 3]; var killed := b[o + 4]
				var ax := b.decode_float(o + 5); var az := b.decode_float(o + 9)
				o += 13
				if not seen_ev.has(eid): _damage_event(att, vic, dmg, zone, killed == 1, Vector3(ax, 0, az))
			4:
				var kind := b[o]; var owner := b[o + 1]
				var at := Vector3(b.decode_float(o + 2), b.decode_float(o + 6), b.decode_float(o + 10))
				var arg := b[o + 14]
				var ex := Vector3.INF
				if b[o + 15] == 1:
					ex = Vector3(b.decode_float(o + 16), b.decode_float(o + 20), b.decode_float(o + 24))
					o += 28
				else:
					o += 16
				if not seen_ev.has(eid): abil.fx(kind, owner, at, arg, ex)
			5:
				var who := b[o]; var secs := b[o + 1] / 20.0; var by := b[o + 2]
				o += 3
				if not seen_ev.has(eid) and who == me and alive: hud.blind(secs)
			_:
				o = b.size()
		seen_ev[eid] = tick
	if seen_ev.size() > 400:
		for k in seen_ev.keys():
			if tick - seen_ev[k] > 256: seen_ev.erase(k)

func _read_self(b: PackedByteArray, o: int, s: Sim.State) -> int:
	s.x = b.decode_float(o); s.y = b.decode_float(o + 4); s.z = b.decode_float(o + 8)
	s.vx = b.decode_float(o + 12); s.vy = b.decode_float(o + 16); s.vz = b.decode_float(o + 20)
	o += 24
	var f := b[o]; o += 1
	s.ground = (f & 1) != 0; s.crouch = (f & 2) != 0; s.can_use = (f & 8) != 0; s.lock = (f & 16) != 0
	s.duck = b.decode_float(o); o += 4
	s.prev_btn = b.decode_u16(o); o += 2
	s.slot = b[o]; o += 1
	s.inv = PackedInt32Array([b.decode_s8(o), b.decode_s8(o + 1), b.decode_s8(o + 2)]); o += 3
	s.ammo = PackedInt32Array([b[o], b[o + 1], 0]); o += 2
	s.res = PackedInt32Array([b.decode_u16(o), b.decode_u16(o + 2), 0]); o += 4
	s.equip_t = b.decode_u16(o); s.reload_t = b.decode_u16(o + 2); s.jump_t = b.decode_u16(o + 4); s.land_t = b.decode_u16(o + 6); s.tag_t = b.decode_u16(o + 8); o += 10
	s.tag_mul = b.decode_float(o); s.fire_t = b.decode_float(o + 4); s.spray = b.decode_float(o + 8); s.shots = b.decode_u32(o + 12); o += 16
	s.zoom = b[o]; s.burst = b[o + 1]; s.spin = b.decode_float(o + 2); o += 6
	s.mv_btn = PackedInt32Array([b.decode_u16(o), b.decode_u16(o + 4)]); s.mv_kind = PackedInt32Array([b[o + 2], b[o + 6]]); s.mv_n = PackedInt32Array([b[o + 3], b[o + 7]]); o += 8
	s.dash_t = b[o]; s.dash_x = b.decode_float(o + 1); s.dash_z = b.decode_float(o + 5); s.slow_t = b.decode_u16(o + 9); s.slow_mul = b.decode_float(o + 11); s.conc_t = b.decode_u16(o + 15); o += 17
	hp = b[o]; armor = b[o + 1]; o += 2
	return o

func _adopt(s: Sim.State) -> void:
	st = s
	cur_pos = Vector3(s.x, s.y, s.z); prev_pos = cur_pos
	cur_duck = s.duck; prev_duck = s.duck
	vis_err = Vector3.ZERO

func _reconcile(ack: int, s: Sim.State, err: float) -> void:
	var before := cur_pos
	if err < 2.0:
		recon_n += 1
		if err > 0.05: recon_big += 1
		recon_max = maxf(recon_max, err)
	st = s.copy()
	resim = true
	for t in range(ack + 1, client_tick + 1):
		if not hist.has(t): continue
		var cmd: Sim.Cmd = hist[t][0]
		ctx.events = []
		Sim.step(st, cmd, ctx)
		hist[t][1] = st.copy()
	resim = false
	cur_pos = Vector3(st.x, st.y, st.z)
	prev_pos = cur_pos
	# erro pequeno: suaviza; teletransporte (início de ronda): salta
	if err < 2.0: vis_err += before - cur_pos
	else: vis_err = Vector3.ZERO
	if hist.has(ack): hist[ack][1] = s

# ------------------------------------------------------------------------------------------ outros jogadores
func _make_remote(pid: int) -> void:
	var r: Dictionary = roster.get(pid, {})
	var ag: Dictionary = Data.agent_by_key.get(r.get("agent", ""), Data.agents[pid % Data.agents.size()])
	var rp := RemotePlayer.new()
	add_child(rp)
	rp.setup(pid, int(r.get("team", 0)), is_mate(pid), ag.look, str(r.get("name", "?")), _skins_of(pid), _levels_of(pid))
	rp.buddies = buddies_of(pid)
	remotes[pid] = rp

func _remote_state(pid: int, at: float, extrap := true) -> Array:
	var arr: Array = rbuf.get(pid, [])
	if arr.is_empty(): return []
	if at <= arr[0][0]: return arr[0]
	for i in range(arr.size() - 1):
		var a: Array = arr[i]
		var c: Array = arr[i + 1]
		if at >= a[0] and at <= c[0]:
			var f: float = (at - a[0]) / maxf(1.0, float(c[0] - a[0]))
			if (c[1] - a[1]).length() > 4.0: return c
			return [at, a[1].lerp(c[1], f), lerp_angle(a[2], c[2], f), lerpf(a[3], c[3], f), lerpf(a[4], c[4], f), c[5], c[6], c[7], c[8]]
	# depois do último snapshot (atrasado ou perdido): segue a velocidade dos dois últimos por até EXTRAP_MAX ticks e
	# depois espera, em vez de congelar logo e dar um salto quando o próximo chega. O ângulo e o agachar ficam.
	var last: Array = arr[arr.size() - 1]
	if extrap and arr.size() >= 2 and at > float(last[0]):
		var prv: Array = arr[arr.size() - 2]
		var dt := float(last[0] - prv[0])
		var dp: Vector3 = last[1] - prv[1]
		if dt > 0.0 and dt <= 6.0 and dp.length() < 4.0:
			var ex := minf(at - float(last[0]), EXTRAP_MAX)
			extrap_n += 1
			return [float(last[0]) + ex, last[1] + dp / dt * ex, last[2], last[3], last[4], last[5], last[6], last[7], last[8]]
	return last

func _remote_shot(pid: int, wid: int, org: Vector3, ends: Array) -> void:
	if pid == me: return
	var w := Data.weapon(wid)
	var rp: RemotePlayer = remotes.get(pid)
	var from := org
	if pid == _spec_shown and not alive:
		from = arms.muzzle()
		if w.cls == "melee": arms.swing(0.45)
		else: arms.recoil(vm_kick(w))
	elif rp: from = rp.muzzle_pos(); rp.shoot_fx()
	var col := WeaponModels.tracer_color(_skins_of(pid).get(w.key, ""), _lv(pid, w.key))
	# tiros inimigos puxados para quente (laranja-avermelhado): lê-se logo de onde vem o fogo
	if not is_mate(pid): col = col.lerp(ENEMY_TRACER, 0.6)
	var flew := false
	for e in ends:
		var end: Vector3 = e[0]
		if w.cls != "melee":
			fx.tracer(from, end, col)
			if e[1] == 1:
				fx.impact(end, surface_normal(from, end), 1)
				if end.distance_to(cam.global_position) < 30.0: Sfx.play_at(self, end, "impact", -10.0, 30.0)
			# bala inimiga a passar perto da cabeça: estalo da bala (só uma vez por tiro)
			if not flew and not is_mate(pid) and pid != _spec_shown:
				var c := cam.global_position
				var q := Geometry3D.get_closest_point_to_segment(c, from, end)
				if q.distance_to(c) < 2.2 and q.distance_to(from) > 4.0:
					Sfx.play_at(self, q, "flyby", -2.0, 10.0)
					flew = true
	if w.cls != "melee" and not w.get("silenced", false): fx.flash(from, ((ends[0][0] as Vector3) - from) if not ends.is_empty() else Vector3.ZERO, WeaponModels.flash_color(str(_skins_of(pid).get(w.key, "")), _lv(pid, w.key)))
	var dist := from.distance_to(cam.global_position)
	var near := dist < 25.0
	if w.cls == "melee":
		Sfx.play_at(self, from, "knife", -4.0, 20.0)   # golpe de faca dos outros (antes procurava um tiro que não existe)
		return
	# silenciadas ouvem-se menos longe (a Phantom, como no Valorant, ouve-se bem mais longe do que a Ghost)
	var sil: bool = w.get("silenced", false)
	Sfx.play_at(self, from, _shot_name(pid, w) if near else ("shot_" + w.key + "_far"), (-4.0 if sil else 2.0), float(w.get("quietRange", 40.0)) if sil else 140.0)
	if near: Sfx.play_shot_layers_at(self, from, str(w.key), 2.0)
	if near: _skin_layer(pid, w, _rshots.get(pid, 0), from)
	_rshots[pid] = int(_rshots.get(pid, 0)) + 1

func _damage_event(att: int, vic: int, dmg: int, zone: int, killed: bool, apos: Vector3) -> void:
	var predicted := false
	# morreu quem levava a spike (estado 0 = levada): placa para as duas equipas
	if killed and int(spike.state) == 0 and int(spike.carrier) == vic and vic != 0:
		hud.event_plate("SPIKE CARRIER KILLED", UI.ALLY if not (is_mate(vic) or vic == me) else UI.ENEMY)
	if att == me and vic != me:
		# já mostrado no tiro (acerto previsto)? então o servidor só confirma: sem segundo marcador nem som, a não ser
		# que seja a kill ou que tenha sido na cabeça e a previsão dissesse corpo
		var q: Array = _pred.get(vic, [])
		var was_head := false
		if not q.is_empty():
			predicted = true
			was_head = bool(q[0][1])
			q.pop_front()
			pred_ok += 1
		elif Data.weapon(st.inv[st.slot]).cls != "melee":
			pred_miss += 1
		var head := zone == 1
		if not predicted or killed or (head and not was_head):
			hud.hit_marker(head, killed, dmg)
		# o som da kill vem do emblema (mensagem "kill"); aqui só o acerto
		if Data.weapon(st.inv[st.slot]).cls == "melee": Sfx.play("knife_hit", -2.0)
		if not killed and (not predicted or (head and not was_head)): Sfx.play("head" if head else "hit", -3.0 if head else -6.0)
		if not predicted or killed or (head and not was_head): Settings.buzz(2, 25 if head else 12)
	if vic == me:
		hud.damage_from(apos, dmg)
		if not killed: Sfx.play("hurt_hit", -3.0, randf_range(0.94, 1.06))   # o impacto da bala em mim (sem voz)
		Settings.buzz(2, 60 if killed else clampi(18 + dmg / 2, 20, 55))
		_dc_kpos = Vector3(apos.x, cur_pos.y + 1.2, apos.z)
		if killed: _dc_killer = att
	var rp: RemotePlayer = remotes.get(vic)
	if rp and not predicted:
		var hp := rp.global_position + Vector3(0, 1.62 if zone == 1 else 1.15, 0)
		fx.blood(hp, hp - apos, zone == 1)

## inimigos vivos como o servidor os vai ver ao recuar para _view_at: [pid, caixas (cabeça, corpo, pernas)].
## Quem não aparece nos snapshots há mais de 8 ticks fica de fora (não está à vista, a previsão seria às cegas).
func _pred_targets() -> Array:
	var out := []
	var H: Dictionary = Data.cfg.hitbox
	var C: Dictionary = Data.cfg.move
	for pid in remotes:
		if is_mate(pid) or not remotes[pid].alive: continue
		var arr: Array = rbuf.get(pid, [])
		if arr.is_empty() or float(arr[arr.size() - 1][0]) < _view_at - 8.0: continue
		var s := _remote_state(pid, _view_at)   # o mesmo que estava desenhado (incl. extrapolação)
		if s.is_empty(): continue
		var p: Vector3 = s[1]
		var sc := 1.0 + (float(C.crouchH) / float(C.standH) - 1.0) * float(s[4])
		var boxes := []
		for z in ["head", "body", "legs"]:
			var h: Array = H[z]
			boxes.append([z, p.x - float(h[2]), p.y + float(h[0]) * sc, p.z - float(h[2]), p.x + float(h[2]), p.y + float(h[1]) * sc, p.z + float(h[2])])
		out.append([pid, boxes])
	return out

## um raio do tiro como no servidor (match.mjs resolveShot): paredes com penetração por espessura, e a caixa de
## jogador mais próxima. Devolve [distância, pid, zona] ou [] se não acerta em ninguém.
func _predict_ray(o: Vector3, d: Vector3, w: Dictionary, targets: Array) -> Array:
	var W: SimWorld = Data.world
	var rng := 200.0
	var wall_t := W.ray(o.x, o.y, o.z, d.x, d.y, d.z, rng)
	var dyn := wall_t < rng and W.hit_box >= W.ns
	var pen: Array = Data.pen.get(str(w.get("pen", "none")), [0, 0])
	var thick := 0.0
	while wall_t < rng and float(pen[0]) > 0.0 and not dyn:
		var oo := W.hit_box * 6
		var t_exit := INF
		for kk in 3:
			var dk := d[kk]
			if absf(dk) < 1e-9: continue
			var okk := o[kk] + dk * wall_t
			var lim: float = W.b[oo + 3 + kk] if dk > 0.0 else W.b[oo + kk]
			t_exit = minf(t_exit, (lim - okk) / dk)
		thick += t_exit
		if thick > float(pen[0]): break
		var t0 := wall_t + t_exit + 0.01
		var q := o + d * t0
		var t2 := W.ray(q.x, q.y, q.z, d.x, d.y, d.z, rng - t0)
		wall_t = INF if t2 == INF else t0 + t2
	var best := minf(wall_t, rng)
	var hit := []
	for tg in targets:
		for bx in tg[1]:
			var t := SimWorld.ray_aabb(o.x, o.y, o.z, d.x, d.y, d.z, bx[1], bx[2], bx[3], bx[4], bx[5], bx[6], best)
			if t >= 0.0 and t < best:
				best = t
				hit = [t, tg[0], bx[0]]
	return hit

# ------------------------------------------------------------------------------------------ desenhar
func _render(d: float) -> void:
	var alpha := clampf(acc / DT, 0.0, 1.0)
	vis_err = vis_err.lerp(Vector3.ZERO, minf(1.0, d * 14.0))
	look_kick = look_kick.lerp(Vector2.ZERO, 1.0 - exp(-16.0 * d))
	_update_recoil_view(d)
	# interpolação adaptativa: sobe depressa (4 ticks/s) quando a rede piora, desce devagar (0,5 ticks/s)
	interp = move_toward(interp, interp_target, (4.0 if interp_target > interp else 0.5) * d)
	_prune_pred()
	var at := server_tick_now() - interp
	for pid in remotes:
		var s := _remote_state(pid, at)
		if s.is_empty(): continue
		remotes[pid].apply(s[1], s[2], s[3], s[4], s[5], s[6], d)
		if cam != null: remotes[pid].xray_los(cam.global_position)
	var C: Dictionary = Data.cfg.move
	if alive and started:
		var p := prev_pos.lerp(cur_pos, alpha) + vis_err
		var duck := lerpf(prev_duck, cur_duck, alpha)
		var eye := float(C.eyeStand) + (float(C.eyeCrouch) - float(C.eyeStand)) * duck
		cam.global_position = p + Vector3(0, eye, 0)
		# assistência de mira (ecrã tátil): segue parte do movimento do inimigo que está na mira
		var ac := assist.update(self, cam.global_position, d)
		if ac != Vector2.ZERO:
			yaw = wrapf(yaw + ac.x, -PI, PI)
			pitch = clampf(pitch + ac.y, deg_to_rad(-88.0), deg_to_rad(88.0))
		shake_amt = move_toward(shake_amt, 0.0, d * 2.5)
		var tt := Time.get_ticks_msec() / 1000.0
		var sh := Vector2(sin(tt * 47.0), cos(tt * 39.0)) * shake_amt * 0.02
		# atordoado: a vista ondula (o atordoamento também abre a dispersão, na simulação)
		if st.conc_t > 0: sh += Vector2(sin(tt * 2.3), sin(tt * 1.7)) * 0.025 * minf(1.0, st.conc_t / 64.0)
		var vp := clampf(pitch + recoil_view.y + look_kick.y + sh.y, deg_to_rad(-89.5), deg_to_rad(89.5))
		cam.rotation = Vector3(vp, yaw + recoil_view.x + look_kick.x + sh.x, sh.x * 0.5)
		arms.aim_kick = recoil_view
		arms.hv = Vector2(st.vx, st.vz).length()
		arms.crouching = st.crouch
		var w := Data.weapon(st.inv[st.slot])
		# lunetas também sobem a arma (como no Valorant: a arma vem ao centro em ~0,13 s e só então entra a vista da
		# luneta e o zoom); ao sair, a arma reaparece ao centro e volta à anca
		var scope_w: bool = w.has("ads") and w.ads.get("scope", false)
		arms.ads = st.zoom > 0 and w.has("ads") and (scope_w or arms.sight(w.key) != null)
		var scoped_in := scope_w and st.zoom > 0 and scope_view()
		var zf := 1.0
		if st.zoom > 0 and w.has("ads") and (scoped_in or not scope_w): zf = float(w.ads.get("zoom2", w.ads.zoom)) if st.zoom == 2 else float(w.ads.zoom)
		var want_fov := float(Settings.get_v("fov", 103.0))
		want_fov = rad_to_deg(2.0 * atan(tan(deg_to_rad(want_fov) / 2.0) / zf))
		# a vista da luneta entra de uma vez (já com o zoom), como no Valorant; nas outras o FOV acompanha a arma
		cam.fov = want_fov if (scope_w and (scoped_in or cam.fov < want_fov)) else lerpf(cam.fov, want_fov, minf(1.0, d * 18.0))
		arms.visible = not scoped_in
	elif not alive:
		if _dc_t >= 0.0: _deathcam(d)
		else: _spectate_cam(at, d)
	elif not started:
		# antes da primeira ronda: vista sobre o spawn
		var sp: Array = Data.map.meta.spawns[side()][0]
		cam.global_position = Vector3(sp[0], 1.62, sp[2])
		cam.rotation = Vector3(-0.05, float(sp[3]), 0)

## Vista da luneta ligada: só quando a arma já chegou ao olho (ViewArms.SCOPE_SHOW); antes vê-se a arma a subir
func scope_view() -> bool:
	return arms != null and arms.ads_k >= ViewArms.SCOPE_SHOW

## acertos previstos que o servidor não confirmou a tempo (2× ping + 0,25 s): contam como falso positivo
func _prune_pred() -> void:
	if _pred.is_empty(): return
	var now := _now()
	var win := 0.25 + 2.0 * maxf(Net.rtt, 30.0) / 1000.0
	for v in _pred.keys():
		var q: Array = _pred[v]
		while not q.is_empty() and now - float(q[0][0]) > win:
			q.pop_front()
			pred_bad += 1
		if q.is_empty(): _pred.erase(v)

## força do coice da arma na vista (0,4 pistolas leves … 1,25 snipers), pelo recuo por tiro da arma
static func vm_kick(w: Dictionary) -> float:
	var r = w.get("recoil", {})
	return clampf(0.35 + 0.35 * float(r.get("climb", 0.5)), 0.4, 1.25)

## recuo na vista: vai depressa para o recuo do último tiro (coice seco) e volta ao centro à mesma velocidade a que a
## simulação recupera (st.spray a descer até 0), com um pouco de suavização. Trocar de arma ou morrer zera.
func _update_recoil_view(d: float) -> void:
	var tgt := Vector2.ZERO
	if alive and started and _rc_wid >= 0 and st.spray > 0.0 and int(st.inv[st.slot]) == _rc_wid:
		tgt = _rc_last * clampf(st.spray / _rc_spray, 0.0, 1.0)
	if not alive:
		recoil_view = Vector2.ZERO
		return
	var rate := 40.0 if tgt.length_squared() > recoil_view.length_squared() else 20.0
	recoil_view = recoil_view.lerp(tgt, 1.0 - exp(-rate * d))

## espectador sempre na 1.ª pessoa (como no Valorant): câmara nos olhos do colega, para onde ele aponta,
## com a arma dele na mão, recargas e tiros a sair da arma da vista
func _spectate_cam(at: float, d: float) -> void:
	var ids := []
	for pid in remotes:
		if is_mate(pid) and remotes[pid].alive: ids.append(pid)
	if ids.is_empty():
		for pid in remotes:
			if remotes[pid].alive: ids.append(pid)
	if ids.is_empty():
		_end_spectate()
		return
	if not ids.has(spectate): spectate = ids[0]
	var s := _remote_state(spectate, at)
	if s.is_empty(): return
	if _spec_shown != spectate:
		# trocar de colega (NEXT ou o que estavas a ver morreu): a cortina na cor da equipa tapa a troca, como no Valorant
		if hud and _spec_shown >= 0 and _wipe_for != spectate:
			_wipe_for = spectate
			hud.spec_wipe(UI.ALLY)
			_wipe_hold = SpecWipeDelay
		if _wipe_hold > 0.0:
			_wipe_hold -= d
			return
		_end_spectate()
		_spec_shown = spectate
		remotes[spectate].fp_hide = true
		remotes[spectate].visible = false
		_spec_prev = s[1]
		arms.skins = _skins_of(spectate)
		arms.levels = _levels_of(spectate)
		arms.key = ""
		arms.visible = true
		hud.on_spectate(remotes[spectate].tag.text if remotes[spectate].tag else "")
	var C: Dictionary = Data.cfg.move
	var eye := float(C.eyeStand) + (float(C.eyeCrouch) - float(C.eyeStand)) * float(s[4])
	cam.global_position = s[1] + Vector3(0, eye, 0)
	cam.rotation = Vector3(float(s[3]), float(s[2]), 0)
	var flags := int(s[5])
	var w := Data.weapon(int(s[6]))
	if arms.key != w.key: arms.key = w.key
	var scoped := (flags & 16) != 0
	var zf := 1.0
	if scoped and w.has("ads"): zf = float(w.ads.zoom)
	var want_fov := rad_to_deg(2.0 * atan(tan(deg_to_rad(float(Settings.get_v("fov", 103.0))) / 2.0) / zf))
	cam.fov = lerpf(cam.fov, want_fov, minf(1.0, d * 18.0))
	arms.visible = not (scoped and w.has("ads") and w.ads.get("scope", false))
	var vel: Vector3 = (s[1] - _spec_prev) / maxf(d, 0.001)
	_spec_prev = s[1]
	arms.hv = Vector2(vel.x, vel.z).length() if vel.length() < 20.0 else 0.0
	arms.crouching = float(s[4]) > 0.5
	var rl := (flags & 32) != 0
	# o snapshot só traz o bit «a recarregar» (sem reload_t nem munição dos outros): o espectador vê a duração cheia
	if rl and not _spec_reload: arms.reload(float(w.get("reloadS", 2.0)))
	_spec_reload = rl

## Morri: o corpo (um RemotePlayer com o meu aspeto) cai onde eu estava; a câmara sai dos olhos para trás e para
## cima e vira-se para quem me matou (ver _deathcam).
func _start_deathcam() -> void:
	_stop_deathcam()
	_dc_t = 0.0
	_dc_hips = Vector3.INF
	_dc_eye = cam.global_position
	_dc_yaw = yaw; _dc_pitch = pitch
	_dc_wid = int(st.inv[st.slot])
	var body := RemotePlayer.new()
	add_child(body)
	body.setup(me, team, true, _my_look(), "", _skins_of(me))
	body.apply(cur_pos, yaw, 0.0, cur_duck, 3, _dc_wid, 0.0)    # vivo (para nascer com a arma) …
	body.apply(cur_pos, yaw, 0.0, cur_duck, 2, _dc_wid, 0.0)    # … e logo a morrer: anima «death»
	_dc_body = body

## voltei a nascer / ronda nova: esquece quem me matou (a próxima morte pode ser pela spike, sem assassino)
func _reset_deathcam() -> void:
	_stop_deathcam()
	_dc_killer = 0
	_dc_kpos = Vector3.INF

func _stop_deathcam() -> void:
	_dc_t = -1.0
	if _dc_body and is_instance_valid(_dc_body): _dc_body.queue_free()
	_dc_body = null
	if hud: hud.death_fade(-1.0)

## posição (peito) de quem me matou: a dele agora se estiver vivo e à vista, senão a do último dano que me deu
func _killer_pos() -> Vector3:
	if _dc_killer != 0 and _dc_killer != me and remotes.has(_dc_killer) and remotes[_dc_killer].alive:
		return (remotes[_dc_killer] as Node3D).global_position + Vector3(0, 1.2, 0)
	return _dc_kpos

## 0–0,7 s: a câmara sai dos olhos para trás do corpo (do lado oposto ao assassino) e para cima (~1 m acima dos
## olhos), a seguir o corpo a cair e com quem matou mais à frente; depois afasta-se devagar. Aos 2,25 s escurece (0,25 s) e aos 2,5 s passa ao colega com uma cortina.
func _deathcam(d: float) -> void:
	_dc_t += d
	var C: Dictionary = Data.cfg.move
	var feet := cur_pos
	var kp := _killer_pos()
	var has_k := kp != Vector3.INF and Vector2(kp.x - feet.x, kp.z - feet.z).length() > 0.8
	var fwd := Vector3(-sin(_dc_yaw), 0, -cos(_dc_yaw))
	var flat := Vector3(kp.x - feet.x, 0, kp.z - feet.z).normalized() if has_k else fwd
	var away := -flat
	var side := flat.cross(Vector3.UP).normalized()
	var k := clampf(_dc_t / 0.7, 0.0, 1.0)
	k = 1.0 - pow(1.0 - k, 3.0)
	var drift := maxf(0.0, _dc_t - 0.7) * 0.18
	# atrás e ao lado (o corpo cai para trás: assim fica à vista, de lado, com quem matou mais à frente)
	# o corpo cai para trás uns 2 m: a câmara segue a anca (suavizada) para ele ficar sempre à vista
	var hips := feet + Vector3(0, 0.9, 0)
	if _dc_body and is_instance_valid(_dc_body): hips = _dc_body.body_center()
	_dc_hips = hips if _dc_hips == Vector3.INF else _dc_hips.lerp(hips, minf(1.0, d * 8.0))
	var base := Vector3(_dc_hips.x, feet.y, _dc_hips.z)
	var want := base + Vector3(0, float(C.eyeStand) + 0.6 + drift * 0.5, 0) + away * (2.6 + drift) + side * 0.7
	# sem atravessar paredes: pára 0,3 m antes do que estiver entre os olhos e o sítio da câmara
	var dv := want - _dc_eye
	var L := dv.length()
	if L > 0.01:
		var t := Data.world.ray(_dc_eye.x, _dc_eye.y, _dc_eye.z, dv.x / L, dv.y / L, dv.z / L, L + 0.3)
		if t != INF: want = _dc_eye + dv / L * maxf(0.0, t - 0.3)
	var pos := _dc_eye.lerp(want, k)
	var look0 := _dc_eye + Basis.from_euler(Vector3(_dc_pitch, _dc_yaw, 0)) * Vector3(0, 0, -6)
	var body := _dc_hips + Vector3(0, -0.2, 0)
	var look1 := body.lerp(kp, 0.15) if has_k else body + fwd * 1.2
	var look := look0.lerp(look1, k)
	cam.global_position = pos
	if (look - pos).length() > 0.05: cam.look_at(look, Vector3.UP)
	cam.fov = lerpf(cam.fov, float(Settings.get_v("fov", 103.0)), minf(1.0, d * 10.0))
	if _dc_body and is_instance_valid(_dc_body): _dc_body.apply(cur_pos, _dc_yaw, 0.0, cur_duck, 2, _dc_wid, d)
	hud.death_fade(clampf((_dc_t - (DEATHCAM_S - DEATHCAM_FADE)) / DEATHCAM_FADE, 0.0, 1.0))
	if _dc_t >= DEATHCAM_S:
		_stop_deathcam()
		hud.spec_wipe(UI.ALLY)

## estado (interpolado) de quem está a ser visto, ou [] se não estiver a ver ninguém
## vida de um colega (ou a minha) para a barra por baixo do retrato na barra de cima; -1 = não se sabe
func mate_hp(pid: int) -> int:
	if pid == me: return hp if alive else 0
	var arr: Array = rbuf.get(pid, [])
	if arr.is_empty(): return -1
	var v := int((arr[arr.size() - 1] as Array)[7])
	return -1 if v == 255 else v

func spec_state() -> Array:
	if alive or _spec_shown < 0: return []
	var s := _remote_state(_spec_shown, server_tick_now() - interp)
	return s if s.size() >= 9 else []

func _end_spectate() -> void:
	if _spec_shown >= 0 and remotes.has(_spec_shown):
		remotes[_spec_shown].fp_hide = false
		if remotes[_spec_shown].alive: remotes[_spec_shown].visible = true
	if _spec_shown >= 0:
		arms.skins = _skins_of(me)
		arms.levels = _levels_of(me)
		arms.key = ""
	_spec_shown = -1
	_spec_reload = false

func next_spectate() -> void:
	var ids := []
	for pid in remotes:
		if remotes[pid].alive and (is_mate(pid) or ids.is_empty()): ids.append(pid)
	if ids.is_empty(): return
	var i := ids.find(spectate)
	spectate = ids[(i + 1) % ids.size()]

# ------------------------------------------------------------------------------------------ mensagens
func _on_msg(m: Dictionary) -> void:
	match m.get("t", ""):
		"phase":
			var old := phase
			phase = m.phase; phase_end = int(m.phaseEnd); round_n = int(m.round); score = m.score; atk = int(m.atk)
			level.set_barriers(Data.map, phase == "buy")
			# a música de espera continua na escolha de agentes; cala-se quando a partida começa a sério
			if phase == "select": Music.play("queue")
			elif old == "select" or Music.cur == "queue": Music.stop(2.0)
			if phase == "load": _show_vs()
			elif phase != "select":
				if vs_screen and is_instance_valid(vs_screen): vs_screen.leave()
				_build_level()
			# TDM e Deathmatch: quando a ronda começa o servidor volta a abrir a compra por tdm.buyS (como a renascer)
			if phase == "live" and old == "buy" and tdm(): _spawned_at = _now()
			if phase == "buy" and old != "buy":
				arms.cancel_reload()
				voice.round_announce(round_n, score, int(rounds().toWin))
				voice.round_start()
				# início da partida (e da segunda metade): toque de abertura
				if old == "select" or round_n == 1 or round_n == int(rounds().half) + 1: Music.sting("match_start", -2.0)
			hud.on_phase()
		"abil":
			_abil_msg(m)
		"ult":
			ult_ready = bool(m.get("ready", false))
			if ult_ready: hud.toast("ULTIMATE READY"); Sfx.play("ult_ready", -3.0, 1.0, false); voice.ult_ready()
		"revive":
			for p in m.get("players", []): roster[int(p.pid)] = p
			hud.on_roster()
		"econ":
			econ = m
			_abil_msg(m)
			if m.get("reset", false):
				round_kills = 0
				_spawned_at = _now()
				yaw = float(m.get("spawnYaw", yaw)); pitch = 0.0
				carrier = int(m.get("carrier", 0))
				# ronda nova: se estava a ver um colega, voltar às próprias skins (senão ficavam as dele / as de origem)
				_end_spectate()
				_reset_deathcam()
				alive = true
				arms.visible = true
				_last_slot = -1
				# ronda nova: marcas de bala e ícones dos colegas mortos saem; explicação do dinheiro da ronda anterior
				fx.clear_marks()
				death_marks.clear()
				earned = m.get("earned")
				hud.on_earned()
			hud.on_econ()
		"agents":
			for p in m.players: roster[int(p.pid)] = p
			hud.on_roster()
			if arms: arms.set_skin(_my_look())
		"kill":
			for p in m.get("players", []): roster[int(p.pid)] = p
			hud.on_kill(m)
			_skin_kill_fx(m)
			if int(m.k) == me and int(m.v) != me and not is_mate(int(m.v)):
				round_kills += 1
				var enemies := 0
				for pid in roster: if not is_mate(int(pid)) and int(pid) != me: enemies += 1
				# modos em que se renasce (TDM, Deathmatch, escalada): a série conta abates desde a última morte e não
				# há ACE (a equipa inimiga renasce); passa dos 4 com banners próprios (5, 6, 7…)
				if tdm(): enemies = 99
				var wk := str(Data.weapon(int(m.get("wid", 0))).key)
				var sk := str(_skins_of(me).get(wk, ""))
				# emblema com a cor e os sons da skin: só no nível do emblema (4), como no Valorant
				if sk.contains(":") and not Data.skin_fx_at(sk.split(":")[0], _lv(me, wk), "banner"): sk = ""
				hud.kill_banner(round_kills, maxi(1, enemies), bool(m.get("hs", false)), _kill_color(sk), sk.split(":")[0] if sk.contains(":") else "", tdm())
				voice.my_kill(round_kills, maxi(1, enemies))
				Settings.buzz(1, 45)
			# fala de quem morreu (no sítio onde caiu) e, se fiquei sozinho, a fala de clutch
			var vpid := int(m.get("v", -1))
			# corpo a cair para longe de quem o matou (RemotePlayer.hit_dir)
			if remotes.has(vpid):
				var kp := int(m.get("k", -1))
				var kpos = cur_pos if kp == me else ((remotes[kp] as Node3D).global_position if remotes.has(kp) else null)
				if kpos != null:
					var hd: Vector3 = (remotes[vpid] as Node3D).global_position - (kpos as Vector3)
					hd.y = 0.0
					if hd.length_squared() > 0.01: (remotes[vpid] as RemotePlayer).hit_dir = hd.normalized()
			if vpid == me:
				if tdm(): round_kills = 0   # renasce-se: a série recomeça
				voice.died(vpid, cur_pos)
				_dc_killer = int(m.get("k", 0))
			elif remotes.has(vpid):
				voice.died(vpid, (remotes[vpid] as Node3D).global_position)
				# colega morto: ícone no chão onde caiu, para a equipa, até ao fim da ronda (no TDM renasce-se: não)
				if is_mate(vpid) and not tdm(): death_marks.append({"pid": vpid, "pos": (remotes[vpid] as Node3D).global_position, "t": 0.0})
			voice.check_clutch()
		"tdm":
			score = m.score
		"esc":   # escalada: níveis e abates das equipas
			if info.get("esc") is Dictionary:
				info.esc.lv = m.lv; info.esc.k = m.k
			hud.on_esc(m)
		"round":
			score = m.score
			for p in m.get("players", []): roster[int(p.pid)] = p
			hud.on_round(m)
		"spike":
			hud.on_spike(m)
			match str(m.get("state", "")):
				"planted": voice.announce("plant", 0.6)
				"defused": voice.announce("defuse", 0.5)
			if str(m.get("state", "")) == "exploded":
				var sp := Vector3(float(m.get("x", spike.pos.x)), float(m.get("y", spike.pos.y)), float(m.get("z", spike.pos.z)))
				Sfx.play_at(self, sp + Vector3(0, 1, 0), "spike_explode", 10.0, 400.0)
				shake(clampf(1.0 - cam.global_position.distance_to(sp) / 60.0, 0.25, 1.0))
		"buy":
			if not m.get("ok", false): hud.toast(str(m.get("why", "Can't buy that")))
			else: Sfx.play("confirm", -6.0)
		"request", "buyfor":
			if not m.get("ok", false): hud.toast(str(m.get("why", "Can't do that")))
			else: Sfx.play("confirm", -6.0)
		"gift":
			var w: Dictionary = Data.weapon_by_key.get(str(m.get("item", "")), {})
			hud.toast("%s bought you a %s" % [str(roster.get(int(m.get("from", 0)), {}).get("name", "A teammate")), str(w.get("name", "weapon"))])
			Sfx.play("confirm", -4.0)
		"vote":
			hud.on_vote(m)
		"revealed":   # uma habilidade inimiga revelou-me (como «REVEALED» no Valorant)
			if alive: hud.event_plate("YOU'VE BEEN REVEALED", UI.ENEMY); Sfx.play("ping_enemy", -10.0)
		"status":   # efeito de uma habilidade inimiga em mim: placa (e vista curta nos pirilampos da Tala)
			if alive:
				var what := str(m.get("what", ""))
				var txt: String = {"suppressed": "SUPPRESSED", "detained": "DETAINED", "vulnerable": "VULNERABLE", "frozen": "FROZEN",
					"nearsight": "NEARSIGHTED", "held": "CAUGHT", "snared": "SNARED"}.get(what, what.to_upper())
				hud.event_plate(txt, UI.ENEMY); Sfx.play("ping_enemy", -10.0)
				if what == "nearsight": hud.nearsight(float(m.get("s", 3.0)))
		"rech":   # a assinatura recarrega: por tempo (left, s) ou por abates (kills que faltam)
			if m.has("left"): rech_at = Time.get_ticks_msec() + int(float(m.left) * 1000.0) if float(m.left) > 0.0 else 0
			if m.has("kills"): rech_kills = int(m.kills)
		"abhit":   # o meu tiro acertou numa habilidade que se parte (barreira, farol): tique próprio + marcador pequeno
			Sfx.play("abil_hit", -4.0, randf_range(0.97, 1.03))
			hud.hit_marker(false, false, 0)
		"notice":
			hud.notice(str(m.get("text", "")), str(m.get("sub", "")))
		"mark":
			hud.pings.add(m)
		"spray":   # spray de alguém (ok) ou o meu recusado (porquê)
			if m.get("ok", false): sprays.add(m)
			else:
				if OS.get_cmdline_user_args().has("--spraylog"): print("SPRAY NO ", m)
				hud.toast(str(m.get("why", "Can't spray here")))
				Sfx.play("deny", -8.0)
		"sprays":   # ronda nova (lista vazia) ou a lista toda
			sprays.set_list(m.get("list", []))
		"orbs":
			orbs.set_list(m.get("list", []))
		"drops":   # armas no chão
			drops.set_list(m.get("list", []))
		"pickup":
			drops.picked(int(m.get("wid", 0)))
		"orbtake":
			orbs.take(int(m.get("pid", 0)), Vector3(float(m.get("x", 0)), float(m.get("y", 0)), float(m.get("z", 0))), bool(m.get("heal", false)))
		"report":
			hud.report.show_report(m)
		"reported":   # resposta à denúncia feita na tabela
			hud.toast("Report sent. Thank you." if m.get("ok", false) else str(m.get("why", "Can't report this player")))
		"vc":
			if voice_chat and is_mate(int(m.get("from", 0))): voice_chat.receive(int(m.from), str(m.get("d", "")))
		"chat":
			hud.chat(m)
		"over":
			_gone = true
			if not m.get("aborted", false) and m.has("winner"): voice.match_over(int(m.get("first", 0)) == me if bool(m.get("dm", false)) else int(m.winner) == team)
			finished.emit(m)
		"left":
			_gone = true
			finished.emit({"aborted": true})

func _on_net_status(st: String) -> void:
	if st == "offline" and not _gone:
		_gone = true
		finished.emit({"aborted": true, "why": "Connection to the server was lost."})

## cor do emblema de kill: a da coleção da skin da arma (se tiver), senão branco
## Efeito de abate da skin de quem matou, no corpo de quem morreu (todos veem, como nas skins de topo).
## O último inimigo da ronda sai maior. Sem skin ou com faca de ataque normal não há nada.
func _skin_kill_fx(m: Dictionary) -> void:
	var k := int(m.get("k", -1)); var v := int(m.get("v", -1))
	var wid := int(m.get("wid", -1))
	if k <= 0 or k == v or wid < 0 or wid == 255: return
	var w := Data.weapon(wid)
	var sid := str(_skins_of(k).get(str(w.get("key", "")), ""))
	if sid == "" or not sid.contains(":"): return
	var c: Dictionary = Data.collections.get(sid.split(":")[0], {})
	# só no nível do efeito de abate (4) que o assassino escolheu mostrar
	if c.is_empty() or not Data.skin_fx_at(sid.split(":")[0], _lv(k, str(w.get("key", ""))), "kill"): return
	var feet := Vector3.ZERO
	if v == me: feet = cur_pos
	elif remotes.has(v): feet = (remotes[v] as Node3D).global_position
	else: return
	var f: Dictionary = WeaponModels.finish_of(sid)   # com variante de cor: o brilho da variante
	var col := Color(str(f.get("glow", c.get("tracer", "#ffffff"))))
	var col2 := Color(str(f.get("glow2", f.get("glow", "#ffffff"))))
	var left := 0
	for pid in roster:
		if int(pid) != v and not _same_team(int(pid), k) and bool(roster[pid].get("alive", true)): left += 1
	var big := left == 0
	fx.kill_burst(feet, str(c.get("kfx", "")), col, col2, big)
	if int(Settings.get_v("skin_fx")) > 0:
		Sfx.play_at(self, feet + Vector3(0, 1, 0), "skin_%s_kill" % sid.split(":")[0], -1.0 if big else -5.0, 45.0)

## coleção da skin que `pid` tem nesta arma ("" sem skin)
func _skin_col(pid: int, wkey: String) -> String:
	var sid := str(_skins_of(pid).get(wkey, ""))
	return sid.split(":")[0] if sid.contains(":") else ""

## Tiro da arma com skin Premium+ que traz som próprio (shot_<coleção>), como no Valorant; senão o da arma.
## Ao longe ouve-se sempre o da arma (o eco distante não muda com a skin).
func _shot_name(pid: int, w: Dictionary) -> String:
	var sc := _skin_col(pid, str(w.key))
	if Data.skin_fx_at(sc, _lv(pid, str(w.key)), "sound") and int(Settings.get_v("skin_fx")) > 0 and Sfx.stream("shot_" + sc) != null: return "shot_" + sc
	return "shot_" + str(w.key)

## camada da skin por baixo do tiro (brilho, fogo, água...): nas automáticas só de 2 em 2 tiros, para não encher
func _skin_layer(pid: int, w: Dictionary, n: int, at: Vector3) -> void:
	if w.cls == "melee" or int(Settings.get_v("skin_fx")) <= 0: return
	var sc := _skin_col(pid, str(w.key))
	if not Data.skin_fx_at(sc, _lv(pid, str(w.key)), "sound"): return
	var auto: bool = w.get("auto", false)
	if auto and n % 2 == 1: return
	var db := -13.0 if auto else -10.0
	if at == Vector3.INF: Sfx.play("skin_%s_layer" % sc, db)
	else: Sfx.play_at(self, at, "skin_%s_layer" % sc, db - 2.0, 25.0)

func _same_team(a: int, b: int) -> bool:
	if dm(): return a == b   # Deathmatch: cada um por si
	return int(roster.get(a, {}).get("team", -1)) == int(roster.get(b, {}).get("team", -2))

func _kill_color(skin_id: String) -> Color:
	if skin_id == "" or not skin_id.contains(":"): return Color("ece8e1")
	var c: Dictionary = Data.collections.get(skin_id.split(":")[0], {})
	if c.is_empty(): return Color("ece8e1")
	var f: Dictionary = WeaponModels.finish_of(skin_id)
	return Color(str(f.get("glow", c.get("tracer", "#ece8e1"))))

func _abil_msg(m: Dictionary) -> void:
	if m.has("charges"):
		for k in m.charges: ab_n[k] = int(m.charges[k])
	if m.has("ult"): ult_pts = int(m.ult)
	if m.has("ultReady"): ult_ready = bool(m.ultReady)
	if m.has("active"): x_active = int(m.active.get("x", 0))
	elif m.get("t", "") == "econ" and m.get("reset", false): x_active = 0
	hud.on_abil()

## cargas atuais de um lugar (as de movimento vêm da previsão, as outras do servidor)
func charges(slot: String) -> int:
	var btn: int = {"c": Sim.AB1, "q": Sim.AB2, "e": Sim.AB3, "x": Sim.ULT}[slot]
	for k in 2:
		if st.mv_btn[k] == btn: return st.mv_n[k]
	if slot == "x": return x_active if x_active > 0 else (1 if ult_ready else 0)
	return int(ab_n.get(slot, 0))

func my_agent() -> Dictionary:
	return Data.agent_by_key.get(str(roster.get(me, {}).get("agent", "")), {})

func shake(k: float) -> void:
	shake_amt = maxf(shake_amt, k)
