extends Node
## Teste da assistência de mira (sem servidor): travão por cima do inimigo, seguir quem faz ADAD, e nada através
## de paredes, fumos, cego ou desligada. Uso: godot --headless --path game -- --dev=assist

class FakeHud:
	var blind := false
	func is_blind() -> bool: return blind

class FakeView:
	extends Node
	var hud := FakeHud.new()
	var remotes := {}
	var abil: AbilitiesView
	var phase := "live"
	var yaw := 0.0
	var pitch := 0.0
	var buttons := 0
	var move := Vector2.ZERO
	var st := Sim.State.new()   # estado real (inv, slot, zoom): o aim_assist lê a arma na mão
	func is_mate(pid: int) -> bool: return pid == 9

var bad := 0
func ok(c: bool, msg: String) -> void:
	print(("ok    " if c else "FALHA ") + msg)
	if not c: bad += 1

func _ready() -> void:
	# o sítio aberto deste teste é no LUMEN antigo; com a planta nova do LUMEN há paredes lá, por isso usa-se o LOTA
	Data.use_map("LOTA")
	var v := FakeView.new(); add_child(v)
	v.abil = AbilitiesView.new(); v.add_child(v.abil)
	v.st.inv[0] = int(Data.weapon_by_key["vanguard"].id); v.st.slot = 0   # espingarda com ADS na mão
	# jogador remoto falso: só precisa de posição, «alive» e «duck»
	var R := GDScript.new(); R.source_code = "extends Node3D\nvar alive := true\nvar duck := 0.0\n"; R.reload()
	var enemy: Node3D = R.new(); add_child(enemy)
	var mate: Node3D = R.new(); add_child(mate)
	v.remotes = {2: enemy, 9: mate}
	Settings.set_v("aim_assist", 1)
	var A := AimAssist.new()
	# sítio aberto do mapa (o mesmo do teste das habilidades): olhar para +x
	var eye := Vector3(-63.5, 1.62, -11.3)
	v.yaw = atan2(-1.0, 0.0)   # direção +x
	mate.global_position = Vector3(-55.5, 0, -11.3)
	# 1) inimigo a 10 m, 1° ao lado: travão
	enemy.global_position = Vector3(-53.5, 0, -11.3 + tan(deg_to_rad(1.0)) * 10.0)
	A.update(v, eye, 1.0 / 60.0)
	ok(A.friction < 0.8, "travão por cima do inimigo (sensibilidade x%.2f)" % A.friction)
	# 2) 12° ao lado: fora da bolha
	enemy.global_position = Vector3(-53.5, 0, -11.3 + tan(deg_to_rad(12.0)) * 10.0)
	A.update(v, eye, 1.0 / 60.0)
	ok(is_equal_approx(A.friction, 1.0), "sem efeito a 12° do inimigo")
	# 3) ADAD: o inimigo anda 5 m/s para o lado; a mira segue parte, para o lado certo, só quando o jogador aponta
	enemy.global_position = Vector3(-53.5, 0, -11.3)
	A.update(v, eye, 1.0 / 60.0)
	A.touched()
	var follow := 0.0
	var yaw0: float = v.yaw
	for i in 10:
		enemy.global_position.z += 5.0 / 60.0
		var c: Vector2 = A.update(v, eye, 1.0 / 60.0)
		follow += c.x
		# a mira anda com a correção, como no jogo (antes ficava parada e o puxar somava-se sem limite)
		v.yaw = wrapf(v.yaw + c.x, -PI, PI); v.pitch += c.y
	follow = wrapf(v.yaw - yaw0, -PI, PI)
	var target_move := atan2(-10.0, -(5.0 * 10.0 / 60.0)) - atan2(-10.0, 0.0)
	ok(signf(follow) == signf(wrapf(atan2(-(10.0), -(enemy.global_position.z + 11.3)) - atan2(-10.0, 0.0), -PI, PI)) and absf(follow) > 0.0, "segue o ADAD para o lado certo (%.4f rad)" % follow)
	ok(absf(follow) < absf(target_move) * 1.05, "segue sem passar o alvo (%.0f%% do movimento do alvo)" % (absf(follow) / absf(target_move) * 100.0))
	# sem mexer na mira, parado e sem disparar: não segue
	A.look_t = 9.0
	enemy.global_position.z += 5.0 / 60.0
	var c2: Vector2 = A.update(v, eye, 1.0 / 60.0)
	ok(c2 == Vector2.ZERO, "não mexe na mira se o jogador não está a apontar")
	# 4) colega à frente: nada
	enemy.global_position = Vector3(-30.0, 0, 40.0)
	A.update(v, eye, 1.0 / 60.0)
	ok(is_equal_approx(A.friction, 1.0), "colegas não ativam a assistência")
	# 5) fumo entre os dois
	enemy.global_position = Vector3(-53.5, 0, -11.3)
	v.abil.ents = {1: {"vk": AbilitiesView.VK_SMOKE, "pos": Vector3(-58.5, 1.5, -11.3), "r": 4.0, "wait": 0.0, "a": 0.0, "b": 0.0}}
	A.update(v, eye, 1.0 / 60.0)
	ok(is_equal_approx(A.friction, 1.0), "nada através de fumo")
	v.abil.ents = {}
	# 6) cego e desligada
	v.hud.blind = true; A.update(v, eye, 1.0 / 60.0); ok(is_equal_approx(A.friction, 1.0), "nada quando está cego"); v.hud.blind = false
	Settings.set_v("aim_assist", 0); A.update(v, eye, 1.0 / 60.0); ok(is_equal_approx(A.friction, 1.0), "desligada nas definições"); Settings.set_v("aim_assist", 1)
	# 7) parede entre os dois (sítio com parede a 2–3 m do teste das habilidades)
	# a parede deste ponto só existe no LUMEN novo (em LOTA este ponto está aberto)
	Data.use_map("LUMEN")
	var eye2 := Vector3(-60.0, 1.62, 0.0)
	v.yaw = atan2(0.0, -1.0)   # direção +z
	enemy.global_position = Vector3(-60.0, 0, 5.7)
	A.update(v, eye2, 1.0 / 60.0)
	ok(is_equal_approx(A.friction, 1.0), "nada através de paredes")
	Data.use_map("LOTA")
	# 8) puxar (aim lock): inimigo parado 3° ao lado, a disparar — a mira chega ao peito dele em ~0,4 s
	Settings.set_v("aim_assist", 2)
	var A2 := AimAssist.new()
	v.yaw = atan2(-1.0, 0.0); v.pitch = 0.0
	var tgt := Vector3(-53.5, 0, -11.3 + tan(deg_to_rad(3.0)) * 10.0)
	enemy.global_position = tgt
	v.buttons = Sim.FIRE
	for i in 24:
		var c: Vector2 = A2.update(v, eye, 1.0 / 60.0)
		v.yaw = wrapf(v.yaw + c.x, -PI, PI); v.pitch += c.y
	var aimp := tgt + Vector3(0, 1.32, 0) - eye
	var fwd := Vector3(-sin(v.yaw) * cos(v.pitch), sin(v.pitch), -cos(v.yaw) * cos(v.pitch))
	var err := rad_to_deg(fwd.angle_to(aimp))
	var err_head := rad_to_deg(fwd.angle_to(tgt + Vector3(0, AimAssist.HEAD_Y, 0) - eye))
	ok(err_head < 0.8 and A2.on_head, "a disparar com a mira à altura da cabeça, prende-se à cabeça (fica a %.2f° da cabeça, %.2f° do peito)" % [err_head, err])
	v.buttons = 0
	# 9) encaixe ao entrar em ADS: inimigo a 8° (fora da bolha normal a 10 m), forte → encaixa em 0,2 s
	var A3 := AimAssist.new()
	v.yaw = atan2(-1.0, 0.0); v.pitch = 0.0
	tgt = Vector3(-53.5, 0, -11.3 + tan(deg_to_rad(8.0)) * 10.0)
	enemy.global_position = tgt
	A3.update(v, eye, 1.0 / 60.0)
	v.st.zoom = 1
	for i in 12:
		var c: Vector2 = A3.update(v, eye, 1.0 / 60.0)
		v.yaw = wrapf(v.yaw + c.x, -PI, PI); v.pitch += c.y
	aimp = tgt + Vector3(0, 1.32, 0) - eye
	fwd = Vector3(-sin(v.yaw) * cos(v.pitch), sin(v.pitch), -cos(v.yaw) * cos(v.pitch))
	err = rad_to_deg(fwd.angle_to(aimp))
	ok(err < 2.0, "ao fazer ADS encaixa no inimigo próximo (fica a %.2f°)" % err)
	v.st.zoom = 0
	# 10) não puxa para um inimigo a 20° ao lado nem quando ninguém aponta
	var A4 := AimAssist.new()
	v.yaw = atan2(-1.0, 0.0); v.pitch = 0.0
	enemy.global_position = Vector3(-53.5, 0, -11.3 + tan(deg_to_rad(20.0)) * 10.0)
	v.buttons = Sim.FIRE
	var tot := Vector2.ZERO
	for i in 30: tot += A4.update(v, eye, 1.0 / 60.0)
	ok(tot.length() < 1e-6, "não puxa para um inimigo a 20° da mira")
	v.buttons = 0
	# 11) disparo inteligente: mira no peito do inimigo -> on_body_t cresce; mira 20° ao lado -> fica a 0
	var A5 := AimAssist.new()
	var e5 := Vector3(-53.5, 0, -11.3)
	enemy.global_position = e5
	var to := e5 + Vector3(0, 1.2, 0) - eye
	v.yaw = atan2(-to.x, -to.z); v.pitch = atan2(to.y, Vector2(to.x, to.z).length())
	for i in 6: A5.update(v, eye, 1.0 / 60.0)
	ok(A5.on_body_t >= AimAssist.SMART_DELAY, "disparo inteligente: mira em cima do inimigo (%.2f s)" % A5.on_body_t)
	v.yaw += deg_to_rad(20.0)
	A5.update(v, eye, 1.0 / 60.0)
	ok(A5.on_body_t == 0.0, "disparo inteligente: mira ao lado não dispara")
	v.yaw -= deg_to_rad(20.0); v.pitch += deg_to_rad(25.0)
	A5.update(v, eye, 1.0 / 60.0)
	ok(A5.on_body_t == 0.0, "disparo inteligente: mira por cima da cabeça não dispara")
	# 12) a andar sem mexer na mira: a mira é puxada para o peito, mas devagar (magnetismo ao andar)
	var A6 := AimAssist.new()
	v.yaw = atan2(-1.0, 0.0); v.pitch = 0.0
	tgt = Vector3(-53.5, 0, -11.3 + tan(deg_to_rad(3.0)) * 10.0)
	enemy.global_position = tgt
	A6.update(v, eye, 1.0 / 60.0)
	A6.look_t = 9.0
	v.move = Vector2(0, 1)
	var first := 0.0
	for i in 12:
		var c: Vector2 = A6.update(v, eye, 1.0 / 60.0)
		if i == 0: first = absf(c.x)
		v.yaw = wrapf(v.yaw + c.x, -PI, PI); v.pitch += c.y
	aimp = tgt + Vector3(0, 1.32, 0) - eye
	fwd = Vector3(-sin(v.yaw) * cos(v.pitch), sin(v.pitch), -cos(v.yaw) * cos(v.pitch))
	err = rad_to_deg(fwd.angle_to(aimp))
	ok(err < 2.6 and err > 0.3 and first < deg_to_rad(0.6), "a andar, a mira desliza para o inimigo sem saltar (fica a %.2f°, 1.º frame %.3f°)" % [err, rad_to_deg(first)])
	v.move = Vector2.ZERO
	# 13) em ADS a bolha é maior: inimigo a 11° (fora da bolha normal a 10 m, ~10,2°) ativa a assistência só em ADS
	var A7 := AimAssist.new()
	v.yaw = atan2(-1.0, 0.0); v.pitch = 0.0
	enemy.global_position = Vector3(-53.5, 0, -11.3 + tan(deg_to_rad(11.0)) * 10.0)
	for i in 20: A7.update(v, eye, 1.0 / 60.0)   # deixa passar o encaixe inicial
	ok(is_equal_approx(A7.friction, 1.0), "à anca, inimigo a 11° fica fora da bolha")
	v.st.zoom = 1
	for i in 20: A7.update(v, eye, 1.0 / 60.0)
	ok(A7.friction < 1.0, "em ADS a bolha cresce e apanha o inimigo a 11° (sensibilidade x%.2f)" % A7.friction)
	v.st.zoom = 0
	# 14) travão forte bem notório por cima do inimigo (nível forte)
	var A8 := AimAssist.new()
	enemy.global_position = Vector3(-53.5, 0, -11.3 + tan(deg_to_rad(1.0)) * 10.0)
	A8.update(v, eye, 1.0 / 60.0)
	ok(A8.friction <= 0.3, "nível forte: travão forte por cima do inimigo (sensibilidade x%.2f)" % A8.friction)
	# 15) cabeça ou peito: a 40 m, mira perto da cabeça → escolhe a cabeça; mira perto do peito → escolhe o peito
	Settings.set_v("aim_assist", 2)
	var A9 := AimAssist.new()
	# linha longa e aberta do LOTA (z = 54, a olhar para -x); a linha do teste a 10 m tem obstáculos a partir dos 20 m
	var eye_l := Vector3(6.0, 1.62, 54.0)
	var far := Vector3(-34.0, 0, 54.0)   # 40 m à frente
	enemy.global_position = far
	var look_at := func(pt: Vector3) -> void:
		var w: Vector3 = pt - eye_l
		v.yaw = atan2(-w.x, -w.z); v.pitch = atan2(w.y, Vector2(w.x, w.z).length())
	look_at.call(far + Vector3(0.25, AimAssist.HEAD_Y + 0.03, 0))
	A9.update(v, eye_l, 1.0 / 60.0)
	ok(A9.on_head and A9.friction < 1.0, "a 40 m, mira perto da cabeça: aponta à cabeça")
	# a disparar, a mira sobe/desce para a cabeça e não para o peito
	v.buttons = Sim.FIRE
	for i in 30:
		var c: Vector2 = A9.update(v, eye_l, 1.0 / 60.0)
		v.yaw = wrapf(v.yaw + c.x, -PI, PI); v.pitch += c.y
	fwd = Vector3(-sin(v.yaw) * cos(v.pitch), sin(v.pitch), -cos(v.yaw) * cos(v.pitch))
	var eh := rad_to_deg(fwd.angle_to(far + Vector3(0, AimAssist.HEAD_Y, 0) - eye_l))
	var ec := rad_to_deg(fwd.angle_to(far + Vector3(0, 1.32, 0) - eye_l))
	ok(eh < 0.3 and eh < ec, "a 40 m, a disparar, a mira vai para a cabeça (%.2f° da cabeça, %.2f° do peito)" % [eh, ec])
	v.buttons = 0
	var A10 := AimAssist.new()
	look_at.call(far + Vector3(0.25, 1.25, 0))
	A10.update(v, eye_l, 1.0 / 60.0)
	ok(not A10.on_head and A10.friction < 1.0, "a 40 m, mira perto do peito: aponta ao peito")
	v.buttons = Sim.FIRE
	for i in 30:
		var c: Vector2 = A10.update(v, eye_l, 1.0 / 60.0)
		v.yaw = wrapf(v.yaw + c.x, -PI, PI); v.pitch += c.y
	fwd = Vector3(-sin(v.yaw) * cos(v.pitch), sin(v.pitch), -cos(v.yaw) * cos(v.pitch))
	eh = rad_to_deg(fwd.angle_to(far + Vector3(0, AimAssist.HEAD_Y, 0) - eye_l))
	ec = rad_to_deg(fwd.angle_to(far + Vector3(0, 1.32, 0) - eye_l))
	ok(ec < 0.3 and ec < eh, "a 40 m, a disparar, a mira vai para o peito (%.2f° do peito, %.2f° da cabeça)" % [ec, eh])
	v.buttons = 0
	# 16) histerese: a partir do peito, a mira exatamente a meio entre cabeça e peito (um pouco acima) não troca logo
	var A11 := AimAssist.new()
	look_at.call(far + Vector3(0, 1.25, 0))
	A11.update(v, eye_l, 1.0 / 60.0)
	var mid_y := (1.32 + AimAssist.HEAD_Y) * 0.5
	look_at.call(far + Vector3(0, mid_y + 0.03, 0))
	A11.update(v, eye_l, 1.0 / 60.0)
	var stayed := not A11.on_head
	look_at.call(far + Vector3(0, AimAssist.HEAD_Y + 0.05, 0))
	A11.update(v, eye_l, 1.0 / 60.0)
	ok(stayed and A11.on_head, "histerese: a meio fica no peito, perto da cabeça passa para a cabeça")
	# 17) desligada: não escolhe nada
	Settings.set_v("aim_assist", 0)
	look_at.call(far + Vector3(0, AimAssist.HEAD_Y, 0))
	A11.update(v, eye_l, 1.0 / 60.0)
	ok(not A11.on_head and is_equal_approx(A11.friction, 1.0), "desligada: nada, nem para a cabeça")
	Settings.set_v("aim_assist", 2)
	print("ASSIST ", "OK" if bad == 0 else "FALHA %d" % bad)
	get_tree().quit()
