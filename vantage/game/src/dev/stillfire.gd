extends Node
## Disparo inteligente e movimento (sem servidor): MatchView com um inimigo à frente, Smart firing ligado.
## 1) parado, sem tocar em nada: dispara sozinho e a personagem não se mexe um centímetro;
## 2) a andar com o joystick: nunca dispara sozinho;
## 3) toque do joystick cujo «soltar» se perdeu (o mesmo índice volta a tocar do lado direito): o joystick solta-se e
##    a personagem para; app perde o foco com o joystick carregado: solta tudo;
## 4) empurrão forte até ao cadeado e largar logo: NÃO fica a correr sozinha; ficar 0,45 s em cima do cadeado: fica.
## Uso: xvfb-run -a godot --path . --rendering-method mobile --resolution 1280x720 -- --dev=stillfire --dev-timeout=300
var mv: MatchView
var bad := 0
func ok(c: bool, msg: String) -> void:
	print(("ok    " if c else "FALHA ") + msg)
	if not c: bad += 1

func _st(pos: Vector3, yaw: float) -> Array:
	return [0, pos, yaw, 0.0, 0.0, 1 | 2, Data.weapon_by_key["vanguard"].id, 100, 50]

func _wait(s: float) -> void:
	var t := 0.0
	while t < s:
		await get_tree().process_frame
		t += get_process_delta_time()

func _ready() -> void:
	Settings.set_v("smart_fire", 1)
	var sp := Vector3(44.77, 0, 12.54)
	var yaw := 1.3251
	mv = MatchView.new()
	mv.setup({"you": 1, "team": 0, "atk": 0, "phase": "live", "phase_end": 999999, "round": 4, "score": [2, 1], "tick": 0, "seed": 7,
		"players": [{"pid": 1, "name": "Dinis", "team": 0, "agent": "kairo"}, {"pid": 2, "name": "Rook", "team": 1, "agent": "bram"}]})
	add_child(mv)
	await get_tree().process_frame
	mv.started = true
	mv.alive = true
	mv.cur_pos = sp; mv.prev_pos = sp
	mv.st.x = sp.x; mv.st.y = sp.y; mv.st.z = sp.z; mv.st.ground = true
	mv.st.inv = PackedInt32Array([Data.weapon_by_key["vanguard"].id, 1, 0]); mv.st.slot = 0
	var fwd0 := Vector3(-sin(yaw), 0, -cos(yaw))
	var rt := Vector3(cos(yaw), 0, -sin(yaw))
	var foe := sp + fwd0 * 5.0 + rt * 1.4     # à frente, fora da caixa de madeira
	yaw = atan2(-(foe - sp).x, -(foe - sp).z)
	var fwd := (foe - sp).normalized()
	mv._make_remote(2)
	mv.rbuf[2] = [_st(foe, yaw + PI)]
	mv.rbuf[2][0][0] = int(mv.server_tick_now())
	mv.hud.buy.close()
	var tc: TouchControls = mv.hud.touch
	tc.autoplay = false
	await _wait(1.0)
	var W := tc.get_viewport_rect().size.x
	var H := tc.get_viewport_rect().size.y
	# 1) parado, a mira no peito do inimigo
	mv.yaw = yaw; mv.pitch = atan2(1.1 - 1.62, (foe - sp).length())
	mv.st.ammo[0] = 25
	var p0 := mv.cur_pos
	await _wait(1.2)
	var shots := 25 - int(mv.st.ammo[0])
	var moved := Vector2(mv.cur_pos.x - p0.x, mv.cur_pos.z - p0.z).length()
	print("STILL shots=%d moved=%.4f m on_body=%.2f" % [shots, moved, mv.assist.on_body_t])
	ok(shots >= 2, "parado com a mira no inimigo: dispara sozinho (%d tiros)" % shots)
	ok(moved < 0.001, "parado a disparar sozinho: não se mexe (%.4f m)" % moved)
	# 2) a andar de lado com o joystick, mira no inimigo: não dispara
	mv.st.ammo[0] = 25
	tc._press(4, Vector2(200, H - 200))
	tc._drag(4, Vector2(200 + 60, H - 200), Vector2(60, 0))
	var shots2 := 0
	var t := 0.0
	while t < 1.0:
		mv.yaw = atan2(-(foe - mv.cur_pos).x, -(foe - mv.cur_pos).z); mv.pitch = atan2(1.1 - 1.62, (mv.cur_pos - foe).length())
		await get_tree().process_frame
		t += get_process_delta_time()
	shots2 = 25 - int(mv.st.ammo[0])
	ok(Vector2(mv.cur_pos.x - p0.x, mv.cur_pos.z - p0.z).length() > 0.5, "joystick: anda")
	ok(shots2 == 0, "a andar com o joystick: não dispara sozinho (%d tiros)" % shots2)
	# 3a) o mesmo índice toca do lado direito sem ter havido «soltar»: o joystick solta-se e para
	tc._press(4, Vector2(W - 400, 300))
	await _wait(0.6)
	var p1 := mv.cur_pos
	await _wait(0.5)
	var drift := Vector2(mv.cur_pos.x - p1.x, mv.cur_pos.z - p1.z).length()
	ok(not tc.joy_active and mv.move == Vector2.ZERO, "toque perdido: joystick solto, sem movimento")
	ok(drift < 0.01, "toque perdido: não anda sozinha (%.3f m)" % drift)
	tc._release(4)
	# 3b) app perde o foco com o joystick carregado
	tc._press(6, Vector2(200, H - 200))
	tc._drag(6, Vector2(200, H - 260), Vector2(0, -60))
	await _wait(0.2)
	tc.notification(Node.NOTIFICATION_APPLICATION_FOCUS_OUT)
	await _wait(0.3)
	ok(not tc.joy_active and mv.move == Vector2.ZERO and tc.touches.is_empty(), "sem foco: tudo solto")
	# 4a) empurrão até ao cadeado e largar logo
	var o := Vector2(200, H - 160)
	tc._press(7, o)
	for i in 6: tc._drag(7, o + Vector2(0, -tc.JOY_R * 0.4 * (i + 1)), Vector2(0, -tc.JOY_R * 0.4))
	tc._drag(7, o + Vector2(0, -tc.JOY_R * 1.9), Vector2.ZERO)
	await get_tree().process_frame
	tc._release(7)
	await _wait(0.4)
	ok(not tc.run_lock, "empurrão rápido até ao cadeado: não fica a correr sozinha")
	# 4b) ficar em cima do cadeado: arma
	await tc.demo_lock()
	await _wait(0.2)
	ok(tc.run_lock and mv.move == Vector2(0, 1), "ficar em cima do cadeado: corrida automática")
	tc.release_all()
	print("STILLFIRE %s (%d falhas)" % ["OK" if bad == 0 else "FAIL", bad])
	get_tree().quit()
