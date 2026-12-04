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
	var st := {"zoom": 0}
	func is_mate(pid: int) -> bool: return pid == 9

var bad := 0
func ok(c: bool, msg: String) -> void:
	print(("ok    " if c else "FALHA ") + msg)
	if not c: bad += 1

func _ready() -> void:
	var v := FakeView.new(); add_child(v)
	v.abil = AbilitiesView.new(); v.add_child(v.abil)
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
	for i in 10:
		enemy.global_position.z += 5.0 / 60.0
		var c: Vector2 = A.update(v, eye, 1.0 / 60.0)
		follow += c.x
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
	var eye2 := Vector3(-52.5, 1.62, -18.3)
	v.yaw = atan2(0.0, -1.0)   # direção +z
	enemy.global_position = Vector3(-52.5, 0, -12.6)
	A.update(v, eye2, 1.0 / 60.0)
	ok(is_equal_approx(A.friction, 1.0), "nada através de paredes")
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
	ok(err < 0.8, "a disparar, a mira prende-se ao inimigo (fica a %.2f° do peito)" % err)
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
	print("ASSIST ", "OK" if bad == 0 else "FALHA %d" % bad)
	get_tree().quit()
