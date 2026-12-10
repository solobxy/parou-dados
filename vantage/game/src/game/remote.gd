class_name RemotePlayer
extends Node3D
## Outro jogador (ou bot): personagem do agente, animações de locomoção, tronco a apontar (pitch),
## e as duas mãos agarradas à arma com o mesmo IK anatómico dos braços em 1.ª pessoa.
## Todas as personagens ficam com a cabeça à mesma altura: as hitboxes são iguais para todos.

const HEAD_Y := 1.56          # altura do osso da cabeça (as hitboxes estão em config.json)

var pid := 0
var team := 0
var mate := false
var av: Avatar
var aim: AimMod
var lift: CrouchLift
var rig: ArmRig
var gun: Node3D
var gun_key := ""
var skins := {}
var buddies := {}           # arma -> gun buddy do dono (vê-se na arma dele)
var levels := {}            # arma -> nível da skin (1..4) que o dono escolheu mostrar; vazio = nível máximo
var yaw := 0.0
var pitch := 0.0
var duck := 0.0
var alive := true
var moving := 0.0
var quiet := false
var ground := true
var scoped := false
var reloading := false
var using := false
var _use_t := 0.0
var tag: Label3D
const STEP_M := 2.4      # metros entre passos a correr (~2,8 passos por segundo)
var _step_acc := 0.0
var _last_pos := Vector3.ZERO
var _dead_t := 0.0
var _kick := 0.0
var steps: AudioStreamPlayer3D
var fp_hide := false        # a ser espectado na 1.ª pessoa: o corpo não se desenha (a câmara está nos olhos dele)
var leg_yaw := 0.0          # pernas viradas para onde anda (de lado/para trás); o tronco e a arma ficam na mira
var _vel := Vector3.ZERO
# corpo depois da morte (como no Valorant): cai, fica ~2 s e desaparece a dissolver (nunca de um frame para o outro)
const BODY_HOLD := 3.0
const BODY_FADE := 0.6
# a animação de morte tem ~0,5 s de cambalear antes de cair: começa já a meio e mais depressa, para o corpo ir ao chão
# em ~0,45 s (como no Valorant). Cai para trás no espaço do modelo; o corpo roda (até 90°) para cair para longe do tiro.
const DEATH_FROM := 0.42
const DEATH_SPEED := 1.4
const FALL_TURN := PI * 0.5
var hit_dir := Vector3.ZERO      # direção do tiro que matou (do atirador para mim, horizontal); posta pela MatchView
var _fall_yaw := 0.0             # rotação extra do corpo a cair (local)
var _look := {}
static var _dissolve_shader: Shader
var _base_mat: Material          # material do corpo antes de dissolver (para voltar ao renascer)
var _dis_mat: ShaderMaterial
var _fading := false

func setup(p: int, t: int, is_mate: bool, look: Dictionary, name_: String, skin_map: Dictionary, lv_map := {}) -> void:
	pid = p; team = t; mate = is_mate; skins = skin_map; levels = lv_map
	_look = look
	av = Avatar.new(look, Color(0, 0, 0, 0), true, false)
	add_child(av)
	av.rotation.y = PI
	var head_y := 1.606 if av.sex == "m" else 1.556
	av.scale = Vector3.ONE * (HEAD_Y / (head_y * CharKit.SCALE))
	lift = CrouchLift.new()
	av.skel.add_child(lift)
	lift.setup(av.anim.get_animation("idle") if av.anim.has_animation("idle") else null, av.skel)
	aim = AimMod.new()
	av.skel.add_child(aim)
	rig = ArmRig.new()
	av.skel.add_child(rig)
	rig.setup(av.skel)
	rig.provider = self
	av.play("idle")
	tag = Label3D.new()
	tag.text = name_
	tag.font = UI.font("bold")
	tag.font_size = 28
	# tamanho fixo no ecrã (~16 px): antes crescia com a proximidade e um colega ao lado tapava meio ecrã
	tag.pixel_size = 0.0009
	tag.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	tag.fixed_size = true
	tag.no_depth_test = true
	tag.modulate = Color("2fe6c8")
	tag.outline_size = 6
	tag.outline_modulate = Color(0, 0, 0, 0.6)
	tag.position = Vector3(0, 2.15, 0)
	tag.visible = false   # o nome dos colegas passa a ser desenhado no HUD (visível através do fumo)
	add_child(tag)
	_apply_outline()
	steps = AudioStreamPlayer3D.new()
	Sfx.setup_3d(steps, 34.0)   # passos a correr ouvem-se até ~30 m, cada vez mais baixos
	steps.bus = "Master"
	add_child(steps)

## contorno dos inimigos (Definições › Enemy highlight): um único material partilhado por todos
static var _outline: ShaderMaterial
const HL_COLORS := [Color("ff3b4e"), Color("ffe135"), Color("c45bff")]
static func outline_mat() -> ShaderMaterial:
	if _outline == null:
		_outline = ShaderMaterial.new()
		_outline.shader = load("res://assets/chars/enemy_outline.gdshader")
	var i := int(Settings.get_v("enemy_hl", 0))
	_outline.set_shader_parameter("color", HL_COLORS[clampi(i, 0, 2)])
	return _outline

## colegas tapados por paredes: silhueta verde-água (Definições › Teammates through walls)
static var _xray: ShaderMaterial
static func xray_mat() -> ShaderMaterial:
	if _xray == null:
		_xray = ShaderMaterial.new()
		_xray.shader = load("res://assets/chars/ally_xray.gdshader")
	return _xray

## silhueta do colega só quando não está à vista: linha de vista da câmara à cabeça, ao peito e à anca. Se algum
## destes pontos se vê, a silhueta sai (o shader ainda só pinta onde há cenário à frente, nunca o próprio corpo).
var _xr_on := true
var _xr_t := 0
func xray_los(eye: Vector3) -> void:
	if not mate or not alive or av == null: return
	_xr_t += 1
	if _xr_t % 3 != 0: return     # a cada 3 frames chega
	var want := bool(Settings.get_v("ally_xray", true))
	if want:
		var p := global_position
		for h in [HEAD_Y - 0.35 * duck, 1.15 - 0.3 * duck, 0.85 - 0.2 * duck]:
			if Data.world.clear(eye.x, eye.y, eye.z, p.x, p.y + h, p.z): want = false; break
	if want == _xr_on: return
	_xr_on = want
	var m: Material = xray_mat() if want else null
	for mi in av.find_children("*", "MeshInstance3D", true, false): (mi as MeshInstance3D).material_overlay = m

func _apply_outline() -> void:
	var on := not mate and int(Settings.get_v("enemy_hl", 0)) < 3
	var m := outline_mat() if on else null
	if mate and Settings.get_v("ally_xray", true) and _xr_on: m = xray_mat()
	for mi in av.find_children("*", "MeshInstance3D", true, false):
		(mi as MeshInstance3D).material_overlay = m

func set_weapon(key: String) -> void:
	if key == gun_key: return
	gun_key = key
	if gun: gun.queue_free()
	gun = WeaponModels.make(key, skins.get(key, ""), int(levels.get(key, Data.level_max())))
	for mi in gun.find_children("*", "MeshInstance3D", true, false): (mi as MeshInstance3D).cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
	av.skel.add_child(gun)
	if buddies.has(key): GunBuddy.attach(gun, str(buddies[key]), false)

## estado interpolado deste frame
func apply(pos: Vector3, y: float, p: float, d: float, flags: int, wid: int, dt: float) -> void:
	var was_alive := alive
	var old_xf := global_transform if is_inside_tree() else transform
	alive = (flags & 1) != 0
	if mate and alive != was_alive:   # corpo de colega sem silhueta através das paredes
		var xm: Material = xray_mat() if (alive and Settings.get_v("ally_xray", true) and _xr_on) else null
		for mi in av.find_children("*", "MeshInstance3D", true, false): (mi as MeshInstance3D).material_overlay = xm
	var was_ground := ground
	var was_reloading := reloading
	ground = (flags & 2) != 0
	quiet = (flags & 8) != 0
	scoped = (flags & 16) != 0
	reloading = (flags & 32) != 0
	using = (flags & 64) != 0
	# sons 3D dos outros (como no Valorant): recarregar e aterrar ouvem-se por perto, plantar/desarmar ouve-se bem
	if alive and was_alive:
		var w := get_parent()
		var at := pos + Vector3(0, 1.0, 0)
		if reloading and not was_reloading and wid >= 0:
			Sfx.play_at(w, at, "reload_out_" + str(Data.weapon(wid).cls), -4.0, 22.0)
		if ground and not was_ground and not quiet: Sfx.play_at(w, pos, "step", 4.0, 34.0, 0.85)
		if using:
			_use_t -= dt
			if _use_t <= 0.0:
				_use_t = 0.55
				Sfx.play_at(w, at, "spike_beep", -6.0, 40.0, 0.7)
		else: _use_t = 0.0
	var v := (pos - _last_pos) / maxf(dt, 1e-4)
	if (pos - _last_pos).length() > 3.0: v = Vector3.ZERO
	_last_pos = pos
	moving = lerpf(moving, Vector2(v.x, v.z).length(), minf(1.0, dt * 12.0))
	_vel = _vel.lerp(Vector3(v.x, 0, v.z), minf(1.0, dt * 10.0))
	position = pos
	yaw = y; pitch = p; duck = d
	if lift: lift.amount = clampf((d - 0.3) / 0.4, 0.0, 1.0)
	rotation.y = yaw
	if wid >= 0: set_weapon(Data.weapon(wid).key)
	if not alive:
		if was_alive:
			_dead_t = 0.0
			av.play("death", DEATH_SPEED, 0.08)
			av.anim.seek(DEATH_FROM, true)
			# cai para longe de quem disparou: a queda da animação (para trás) vira-se para a direção do tiro, até 90°
			_fall_yaw = 0.0
			if hit_dir.length_squared() > 0.01:
				var want := atan2(hit_dir.x, hit_dir.z) - yaw   # para trás do corpo = +Z local
				_fall_yaw = clampf(wrapf(want, -PI, PI), -FALL_TURN, FALL_TURN)
			hit_dir = Vector3.ZERO
			rig.active = false
			aim.active = false
			if gun: gun.visible = false
			tag.visible = false
		_dead_t += dt
		av.rotation.y = PI + leg_yaw + _fall_yaw * smoothstep(0.0, 0.3, _dead_t)
		if _dead_t > BODY_HOLD: _dissolve(clampf((_dead_t - BODY_HOLD) / BODY_FADE, 0.0, 1.0))
		visible = _dead_t < BODY_HOLD + BODY_FADE and not fp_hide
		return
	if not was_alive:
		# renasceu (TDM, Deathmatch) com o corpo ainda no chão: o corpo fica lá como cadáver e some no seu tempo
		if _dead_t > 0.0 and _dead_t < BODY_HOLD and visible: Corpse.leave(self, old_xf)
		_dead_t = 0.0
		visible = true; rig.active = true; aim.active = true
		if gun: gun.visible = true
		tag.visible = false
		_undissolve()
	visible = not fp_hide
	var a := "idle"
	var spd := 1.0
	# direção do movimento em relação à mira: de lado as pernas viram-se (até 70°), para trás anda de costas
	var want_leg := 0.0
	var dir_sign := 1.0
	if moving > 0.4 and ground:
		var fwd := Vector3(-sin(yaw), 0, -cos(yaw))
		var rel := atan2(fwd.cross(_vel).y, fwd.dot(_vel))
		if absf(rel) <= deg_to_rad(110.0): want_leg = clampf(rel, -deg_to_rad(70.0), deg_to_rad(70.0))
		else:
			dir_sign = -1.0
			want_leg = clampf(rel - signf(rel) * PI, -deg_to_rad(70.0), deg_to_rad(70.0))
	leg_yaw = lerp_angle(leg_yaw, want_leg, minf(1.0, dt * 9.0))
	if not ground: a = "jump_loop"
	elif duck > 0.5: a = "crouch_walk" if moving > 0.4 else "crouch"
	elif moving > 0.4:
		if moving < 3.9: a = "walk"; spd = clampf(moving / 2.6, 0.6, 1.5)
		else: a = "jog"; spd = clampf(moving / 5.0, 0.8, 1.3)
	if using: a = "plant"; dir_sign = 1.0; leg_yaw = 0.0
	av.play(a, spd * dir_sign)
	av.rotation.y = PI + leg_yaw
	aim.yaw = -leg_yaw
	aim.pitch = pitch
	_kick = move_toward(_kick, 0.0, dt * 6.0)
	# passos (correr faz barulho; andar devagar e agachado não)
	if ground and moving > 0.5 and not quiet and duck < 0.5:
		_step_acc += moving * dt
		if _step_acc > STEP_M:
			_step_acc = 0.0
			Sfx.play_3d(steps, "step", 2.0)
	elif not ground or moving < 0.3:
		_step_acc = STEP_M * 0.6   # ao recomeçar a correr, o primeiro passo ouve-se logo

## Dissolve do corpo (u de 0 a 1). Corpos dos agentes (char_baked): material próprio só deste corpo com o shader
## char_dissolve (ruído + aresta acesa); outros corpos: transparência da instância. O contorno dos inimigos sai.
func _dissolve(u: float) -> void:
	var mi := av.mesh
	if mi == null: return
	if not _fading:
		_fading = true
		_base_mat = mi.material_override
		for m in av.find_children("*", "MeshInstance3D", true, false): (m as MeshInstance3D).material_overlay = null
		var bm := _base_mat as ShaderMaterial
		if bm != null and bm.shader != null and bm.shader.resource_path.ends_with("char_baked.gdshader"):
			if _dissolve_shader == null: _dissolve_shader = load("res://assets/chars/char_dissolve.gdshader")
			if _dis_mat == null:
				_dis_mat = ShaderMaterial.new()
				_dis_mat.shader = _dissolve_shader
				_dis_mat.set_shader_parameter("noise_tex", load("res://assets/fx/vfx_noise.png"))
			for k in ["alb", "orm", "nrm", "glow", "glow_k"]: _dis_mat.set_shader_parameter(k, bm.get_shader_parameter(k))
			_dis_mat.set_shader_parameter("edge_col", Color(0.35, 1.0, 0.85) if mate else Color(1.0, 0.45, 0.32))
			mi.material_override = _dis_mat
	if mi.material_override == _dis_mat and _dis_mat != null:
		_dis_mat.set_shader_parameter("dissolve", u)
	else:
		mi.transparency = u

func _undissolve() -> void:
	if not _fading: return
	_fading = false
	if av.mesh:
		av.mesh.material_override = _base_mat
		av.mesh.transparency = 0.0
	_apply_outline()

## centro do corpo no mundo (osso da anca): serve à câmara da morte para seguir o corpo a cair
func body_center() -> Vector3:
	if av == null or av.skel == null: return global_position + Vector3(0, 0.9, 0)
	var i := av.skel.find_bone("Hips")
	if i < 0: return global_position + Vector3(0, 0.9, 0)
	return av.skel.global_transform * av.skel.get_bone_global_pose(i).origin

func shoot_fx() -> void:
	_kick = 1.0

func muzzle_pos() -> Vector3:
	if gun and gun.has_meta("muzzle") and gun.visible: return (gun.get_meta("muzzle") as Node3D).global_position
	return global_position + Vector3(0, 1.4 - 0.4 * duck, 0)

# --- alvos do IK (chamado durante a atualização do esqueleto) -----------------------------------------
func arm_targets(r: ArmRig, sk: Skeleton3D) -> void:
	if gun == null or not alive: return
	var s: Dictionary = ViewArms.SPEC.get(gun_key, ViewArms.SPEC["vanguard"])
	var chest := sk.get_bone_global_pose(sk.find_bone("UpperChest"))
	var sk_inv_scale := 1.0 / maxf(0.0001, av.scale.x * av.model.scale.x)
	# a arma fica à frente do ombro direito, apontada para onde o jogador olha (espaço do esqueleto)
	# as pernas podem estar viradas (leg_yaw): a arma desfaz essa rotação para continuar a apontar para a mira
	var tw := Basis(Vector3.UP, -leg_yaw)
	var aimb := tw * Basis(Vector3.UP, PI) * Basis(Vector3.RIGHT, pitch)
	var off: Vector3 = Vector3(-0.13, -0.06 - 0.03 * float(gun_key == "edge"), 0.36 + 0.02 * _kick) * sk_inv_scale
	if reloading: aimb = aimb * Basis(Vector3.FORWARD, 0.5) * Basis(Vector3.RIGHT, 0.25)
	if gun_key == "edge": aimb = aimb * Basis(Vector3.RIGHT, -0.6)
	var holder := Transform3D(aimb.scaled(Vector3.ONE * sk_inv_scale), chest.origin + tw * (Basis(Vector3.RIGHT, -pitch * 0.7) * off))
	gun.transform = holder
	var R: ArmRig.Arm = r.arms[0]
	var L: ArmRig.Arm = r.arms[1]
	R.free = false; L.free = false
	for i in 2:
		var A: ArmRig.Arm = R if i == 0 else L
		var g = s.get("r" if i == 0 else "l")
		if g == null or (i == 1 and reloading):
			A.free = true; A.free_roll = 10.0; A.wrap = false
			A.target = Transform3D(Basis(), chest.origin + Vector3(0.2 if i == 1 else -0.2, -0.35, 0.1) * sk_inv_scale)
			A.curl = 0.4; A.index = -1.0; A.thumb = 0.3
			continue
		A.wrap = true
		A.grip = holder * (g[0] as Vector3)
		A.grip_axis = (holder.basis * (g[1] as Vector3)).normalized()
		A.grip_off = ViewArms.WRIST * sk_inv_scale
		A.target = Transform3D(Basis(), A.grip)
		A.curl = 0.95; A.index = s.get("trig", -1.0) if i == 0 else -1.0; A.thumb = 0.6
	R.pole = Vector3(-0.6, -1, -0.3).normalized()
	L.pole = Vector3(0.6, -1, -0.3).normalized()


## Cadáver deixado no chão quando o jogador renasce antes de o corpo desaparecer (modos em que se renasce): uma cópia
## só do corpo, na pose da animação de morte, que fica até ao fim do tempo e depois dissolve como os outros.
class Corpse extends Node3D:
	static var _all: Array = []
	const MAX := 8
	var av: Avatar
	var t := 0.0
	var mate := false
	var _mat: ShaderMaterial

	static func leave(rp: RemotePlayer, at: Transform3D) -> void:
		var w := rp.get_parent()
		if w == null or rp.av == null: return
		var c := Corpse.new()
		c.mate = rp.mate
		c.t = rp._dead_t
		w.add_child(c)
		c.global_transform = at
		c.av = Avatar.new(rp._look, Color(0, 0, 0, 0), true, false)
		c.add_child(c.av)
		c.av.transform = rp.av.transform
		var pos := rp.av.anim.current_animation_position if rp.av.anim.current_animation == "death" else 9.0
		c.av.play("death", DEATH_SPEED, 0.0)
		c.av.anim.seek(minf(pos, c.av.anim.current_animation_length - 0.01), true)
		_all.append(c)
		while _all.size() > MAX:
			var o = _all.pop_front()
			if is_instance_valid(o): o.queue_free()

	func _process(d: float) -> void:
		t += d
		if t > BODY_HOLD:
			var u := clampf((t - BODY_HOLD) / BODY_FADE, 0.0, 1.0)
			var mi := av.mesh
			if mi != null:
				var bm := mi.material_override as ShaderMaterial
				if _mat == null and bm != null and bm.shader != null and bm.shader.resource_path.ends_with("char_baked.gdshader"):
					if RemotePlayer._dissolve_shader == null: RemotePlayer._dissolve_shader = load("res://assets/chars/char_dissolve.gdshader")
					_mat = ShaderMaterial.new()
					_mat.shader = RemotePlayer._dissolve_shader
					_mat.set_shader_parameter("noise_tex", load("res://assets/fx/vfx_noise.png"))
					for k in ["alb", "orm", "nrm", "glow", "glow_k"]: _mat.set_shader_parameter(k, bm.get_shader_parameter(k))
					_mat.set_shader_parameter("edge_col", Color(0.35, 1.0, 0.85) if mate else Color(1.0, 0.45, 0.32))
					mi.material_override = _mat
				if _mat != null: _mat.set_shader_parameter("dissolve", u)
				else: mi.transparency = u
			if u >= 1.0:
				_all.erase(self)
				queue_free()
