class_name Sim
extends RefCounted
## Simulação partilhada de um jogador (movimento + arma), passo fixo de 1/128 s.
## Cópia exata de server/sim.mjs: mesma ordem de operações, floats de 64 bits, estado arredondado a float32.

const FIRE := 1
const ALT := 2
const JUMP := 4
const CROUCH := 8
const WALK := 16
const RELOAD := 32
const USE := 64
const AB1 := 128
const AB2 := 256
const ULT := 512
const INSPECT := 1024
const DROP := 2048
const AB3 := 4096
# habilidades de movimento previstas: 1 = investida, 2 = impulso para cima, 3 = carga de salto
const MV_DASH := 1
const MV_UPDRAFT := 2
const MV_BOOST := 3
const DASH_SPEED := 26.0
const DASH_S := 0.26
const UPDRAFT_V := 9.2
const BOOST_H := 10.5
const BOOST_V := 7.8
const CONC_MUL := 0.72
const CONC_SPREAD := 3.5
const DEG := PI / 180.0

static var _f32 := PackedFloat32Array([0.0])

static func f32(v: float) -> float:
	_f32[0] = v
	return _f32[0]

class State:
	var x := 0.0
	var y := 0.0
	var z := 0.0
	var vx := 0.0
	var vy := 0.0
	var vz := 0.0
	var ground := false
	var crouch := false
	var duck := 0.0
	var prev_btn := 0
	var jump_t := 0
	var land_t := 0
	var tag_t := 0
	var tag_mul := 1.0
	var can_use := false
	var lock := false
	var slot := 1
	var inv := PackedInt32Array([-1, 1, 0])
	var ammo := PackedInt32Array([0, 12, 0])
	var res := PackedInt32Array([0, 36, 0])
	var equip_t := 0
	var reload_t := 0
	var fire_t := 0.0
	var spray := 0.0
	var zoom := 0
	var burst := 0
	var spin := 0.0
	var shots := 0
	var mv_btn := PackedInt32Array([0, 0])
	var mv_kind := PackedInt32Array([0, 0])
	var mv_n := PackedInt32Array([0, 0])
	var dash_t := 0
	var dash_x := 0.0
	var dash_z := 0.0
	var slow_t := 0
	var slow_mul := 1.0
	var conc_t := 0

	func copy() -> State:
		var s := State.new()
		s.x = x; s.y = y; s.z = z; s.vx = vx; s.vy = vy; s.vz = vz
		s.ground = ground; s.crouch = crouch; s.duck = duck; s.prev_btn = prev_btn
		s.jump_t = jump_t; s.land_t = land_t; s.tag_t = tag_t; s.tag_mul = tag_mul
		s.can_use = can_use; s.lock = lock; s.slot = slot
		s.inv = inv.duplicate(); s.ammo = ammo.duplicate(); s.res = res.duplicate()
		s.equip_t = equip_t; s.reload_t = reload_t; s.fire_t = fire_t; s.spray = spray; s.zoom = zoom; s.burst = burst; s.spin = spin; s.shots = shots
		s.mv_btn = mv_btn.duplicate(); s.mv_kind = mv_kind.duplicate(); s.mv_n = mv_n.duplicate()
		s.dash_t = dash_t; s.dash_x = dash_x; s.dash_z = dash_z; s.slow_t = slow_t; s.slow_mul = slow_mul; s.conc_t = conc_t
		return s

class Cmd:
	var tick := 0
	var mx := 0.0
	var mz := 0.0
	var yaw := 0.0
	var pitch := 0.0
	var btn := 0
	var slot := 0
	var lag := 0.0
	# valores quantizados (o que vai na rede)
	var qmx := 0
	var qmz := 0
	var qyaw := 0
	var qpitch := 0

	## quantiza e desquantiza (cliente e servidor usam os mesmos números)
	func set_from(move: Vector2, yaw_rad: float, pitch_rad: float, buttons: int, sel: int) -> void:
		qmx = clampi(int(round(clampf(move.x, -1, 1) * 127.0)), -127, 127)
		qmz = clampi(int(round(clampf(move.y, -1, 1) * 127.0)), -127, 127)
		var q := int(round(yaw_rad / TAU * 65536.0)) % 65536
		if q < 0: q += 65536
		qyaw = q
		qpitch = clampi(int(round(pitch_rad / (PI / 2.0) * 32767.0)), -32767, 32767)
		mx = qmx / 127.0
		mz = qmz / 127.0
		yaw = qyaw / 65536.0 * TAU
		pitch = qpitch / 32767.0 * (PI / 2.0)
		btn = buttons
		slot = sel

class Ctx:
	var world: SimWorld
	var cfg: Dictionary
	var weapons: Array
	var seed := 0
	var pid := 0
	var confine = null     # [x0, z0, x1, z1] ou null
	var events: Array = []

static func eye_h(st: State, C: Dictionary) -> float:
	return C.eyeStand + (C.eyeCrouch - C.eyeStand) * st.duck

static func body_h(st: State, C: Dictionary) -> float:
	return C.crouchH if st.crouch else C.standH

## xorshift32 determinístico, igual ao servidor
class Rng:
	var x := 0
	func _init(seed: int, pid: int, shot: int) -> void:
		x = (seed ^ (pid * 73856093) ^ (shot * 19349663)) & 0xFFFFFFFF
		if x == 0: x = 0x9E3779B9
		next(); next(); next()
	func next() -> float:
		x = (x ^ (x << 13)) & 0xFFFFFFFF
		x = x ^ (x >> 17)
		x = (x ^ (x << 5)) & 0xFFFFFFFF
		return x / 4294967296.0

static func spread_deg(st: State, w: Dictionary, C: Dictionary) -> float:
	var sp0: Dictionary = w.spread
	# modo de pontaria / alternativo: ads/alt podem substituir walk/run/air/crouchMul/acumulação (igual a sim.mjs)
	var z = null
	if st.zoom > 0: z = w.ads if w.has("ads") else (w.alt if w.has("alt") else null)
	var sp: Dictionary = sp0
	if z != null:
		var own_acc: bool = z.has("sprayPerShot") or z.has("sprayMax")
		sp = { "base": z.spread, "walk": z.get("walk", sp0.walk), "run": z.get("run", sp0.run), "air": z.get("air", sp0.air),
			"crouchMul": z.get("crouchMul", sp0.crouchMul), "sprayPerShot": z.get("sprayPerShot", sp0.sprayPerShot),
			"sprayMax": z.get("sprayMax", sp0.sprayMax), "accurateShots": z.get("accurateShots", sp0.accurateShots) }
		if z.has("curve"): sp["curve"] = z.curve
		elif not own_acc and sp0.has("curve"): sp["curve"] = sp0.curve
	var base: float = sp.base
	var max_s: float = w.speed * (w.ads.speedMul if (st.zoom > 0 and w.has("ads")) else 1.0)
	var speed := sqrt(st.vx * st.vx + st.vz * st.vz)
	var dz: float = C.deadzone * max_s
	var walk_s: float = max_s * C.walkMul
	var s: float
	if not st.ground: s = sp.air
	elif speed <= dz: s = base * (sp.crouchMul if st.crouch else 1.0)
	elif speed <= walk_s: s = base + (sp.walk - base) * minf(1.0, (speed - dz) / maxf(1e-6, walk_s - dz))
	else: s = sp.walk + (sp.run - sp.walk) * minf(1.0, (speed - walk_s) / maxf(1e-6, max_s - walk_s))
	# aterragem: +7° durante 0,225 s (Valorant v1.09), somado
	if st.land_t > 0 and st.ground: s += float(C.landSpread)
	if st.conc_t > 0: s += CONC_SPREAD
	var n := floori(st.spray)
	if sp.has("curve"):
		var cv: Array = sp.curve
		s += float(cv[mini(n, cv.size() - 1)])
	elif n >= sp.accurateShots:
		# sprayPerShot negativo (Ares): a dispersão aperta até sprayMax (negativo)
		var add: float = sp.sprayPerShot * (n - sp.accurateShots + 1)
		s += maxf(sp.sprayMax, add) if add < 0.0 else minf(sp.sprayMax, add)
	return s

## recuo (graus) do tiro n da rajada, igual a recoilDeg em server/sim.mjs: deriva lateral com trocas de sentido ao acaso
## (sorteio determinístico) depois das balas protegidas e multiplicadores a correr / agachado / ADS quando há st e ctx
static func recoil_deg(w: Dictionary, n: int, st = null, ctx = null) -> Vector2:
	var r: Dictionary = w.recoil
	var up: float = minf(r.climbMax, r.climb * n)
	var side := 0.0
	if n >= r.sideStart:
		if r.has("yawSwitchS") and st != null and ctx != null:
			var rnd := Rng.new(int(ctx.seed) ^ 0x2545F491, int(ctx.pid), int(st.shots) - n)
			var step: float = r.sideAmp * r.sideFreq
			var win: float = r.yawSwitchS * w.rps
			var dir := -1.0 if rnd.next() < 0.5 else 1.0
			var since := 0.0
			for j in range(int(r.sideStart), n + 1):
				if j > int(r.sideStart) and since >= win and rnd.next() < float(r.yawFlip):
					dir = -dir
					since = 0.0
				since += 1.0
				side = maxf(-float(r.sideAmp), minf(float(r.sideAmp), side + dir * step))
		else:
			side = r.sideAmp * sin((n - r.sideStart + 1) * r.sideFreq)
	if st != null and ctx != null:
		var C: Dictionary = ctx.cfg.move
		var max_s: float = w.speed * (w.ads.speedMul if (st.zoom > 0 and w.has("ads")) else 1.0)
		var v2: float = st.vx * st.vx + st.vz * st.vz
		var walk_s: float = max_s * C.walkMul
		var dz: float = max_s * C.deadzone
		if r.has("runMul") and (not st.ground or v2 > walk_s * walk_s):
			up *= float(r.runMul); side *= float(r.get("runYawMul", 1.0))
		elif st.crouch and st.ground and v2 <= dz * dz:
			up *= float(r.get("crouchPitch", 1.0)); side *= float(r.get("crouchYaw", 1.0))
		if st.zoom > 0 and w.has("ads"):
			up *= float(C.adsRecoilMul); side *= float(C.adsRecoilMul)
	return Vector2(up, side)

static func _overlaps(world: SimWorld, x: float, y: float, z: float, R: float, h: float, i: int) -> bool:
	var b := world.b
	var o := i * 6
	var E := 1e-4
	return x + R > b[o] + E and x - R < b[o + 3] - E and z + R > b[o + 2] + E and z - R < b[o + 5] - E and y + h > b[o + 1] + E and y < b[o + 4] - E

static func _move_h(st: State, axis: int, d: float, world: SimWorld, C: Dictionary, h: float) -> void:
	if d == 0.0: return
	var R: float = C.radius
	var nx := st.x
	var nz := st.z
	if axis == 0: nx += d
	else: nz += d
	var l := world.near(minf(st.x, nx) - R, minf(st.z, nz) - R, maxf(st.x, nx) + R, maxf(st.z, nz) + R)
	var blocked := false
	var top := -1e9
	for i in l:
		if _overlaps(world, nx, st.y, nz, R, h, i):
			blocked = true
			var t := world.b[i * 6 + 4]
			if t > top: top = t
	if not blocked:
		st.x = nx; st.z = nz
		return
	if st.ground and top - st.y <= C.step and top > st.y:
		var free := true
		for i in l:
			if _overlaps(world, nx, top, nz, R, h, i):
				free = false
				break
		if free:
			st.x = nx; st.z = nz; st.y = top
			return
	var b := world.b
	if axis == 0:
		var lim := nx
		for i in l:
			if not _overlaps(world, nx, st.y, nz, R, h, i): continue
			var o := i * 6
			if d > 0.0 and b[o] >= st.x + R - 1e-3: lim = minf(lim, b[o] - R)
			elif d < 0.0 and b[o + 3] <= st.x - R + 1e-3: lim = maxf(lim, b[o + 3] + R)
		st.x = maxf(st.x, minf(lim, nx)) if d > 0.0 else minf(st.x, maxf(lim, nx))
		if st.x != nx: st.vx = 0.0
	else:
		var lim := nz
		for i in l:
			if not _overlaps(world, nx, st.y, nz, R, h, i): continue
			var o := i * 6
			if d > 0.0 and b[o + 2] >= st.z + R - 1e-3: lim = minf(lim, b[o + 2] - R)
			elif d < 0.0 and b[o + 5] <= st.z - R + 1e-3: lim = maxf(lim, b[o + 5] + R)
		st.z = maxf(st.z, minf(lim, nz)) if d > 0.0 else minf(st.z, maxf(lim, nz))
		if st.z != nz: st.vz = 0.0

static func _move_v(st: State, d: float, world: SimWorld, C: Dictionary, h: float) -> void:
	var R: float = C.radius
	var ny := st.y + d
	var l := world.near(st.x - R, st.z - R, st.x + R, st.z + R)
	var b := world.b
	if d < 0.0:
		var floor_y := -1e9
		for i in l:
			if _overlaps(world, st.x, ny, st.z, R, h, i) and b[i * 6 + 4] <= st.y + 1e-3: floor_y = maxf(floor_y, b[i * 6 + 4])
		if floor_y > -1e9:
			st.y = floor_y; st.vy = 0.0; st.ground = true
			return
		st.y = ny; st.ground = false
	elif d > 0.0:
		var ceil_y := 1e9
		for i in l:
			if _overlaps(world, st.x, ny, st.z, R, h, i) and b[i * 6 + 1] >= st.y + h - 1e-3: ceil_y = minf(ceil_y, b[i * 6 + 1])
		if ceil_y < 1e9:
			st.y = ceil_y - h; st.vy = 0.0
		else:
			st.y = ny
		st.ground = false

static func _floor_below(st: State, world: SimWorld, C: Dictionary, down: float):
	var R: float = C.radius
	var b := world.b
	var best = null
	for i in world.near(st.x - R, st.z - R, st.x + R, st.z + R):
		var o := i * 6
		var t := b[o + 4]
		if t > st.y + 1e-3 or t < st.y - down: continue
		if st.x + R > b[o] + 1e-4 and st.x - R < b[o + 3] - 1e-4 and st.z + R > b[o + 2] + 1e-4 and st.z - R < b[o + 5] - 1e-4:
			if best == null or t > best: best = t
	return best

static func step(st: State, inp: Cmd, ctx: Ctx) -> void:
	var C: Dictionary = ctx.cfg.move
	var T: float = ctx.cfg.tick
	var dt := 1.0 / T
	var world := ctx.world
	var btn := inp.btn
	var pressed := btn & ~st.prev_btn
	var w: Dictionary = ctx.weapons[st.inv[st.slot]] if st.inv[st.slot] >= 0 else ctx.weapons[0]
	var was_ground := st.ground

	var diff: float = C.standH - C.crouchH
	if (btn & CROUCH) != 0 and not st.crouch:
		st.crouch = true
		if not st.ground: st.y += diff
	elif (btn & CROUCH) == 0 and st.crouch:
		if st.ground:
			if not world.blocked(st.x, st.y, st.z, C.radius, C.standH): st.crouch = false
		elif not world.blocked(st.x, st.y - diff, st.z, C.radius, C.standH):
			st.y -= diff; st.crouch = false
		elif not world.blocked(st.x, st.y, st.z, C.radius, C.standH):
			st.crouch = false
	var d_target := 1.0 if st.crouch else 0.0
	var d_rate := dt / 0.12
	if st.duck < d_target: st.duck = minf(d_target, st.duck + d_rate)
	elif st.duck > d_target: st.duck = maxf(d_target, st.duck - d_rate)
	var h := body_h(st, C)

	st.lock = st.can_use and (btn & USE) != 0
	var mx := inp.mx
	var mz := inp.mz
	var ml := sqrt(mx * mx + mz * mz)
	var dx := 0.0
	var dz := 0.0
	if ml > 1e-3 and not st.lock:
		mx /= ml; mz /= ml
		var s := sin(inp.yaw)
		var c := cos(inp.yaw)
		dx = mx * c - mz * s
		dz = -mx * s - mz * c
	var max_s: float = w.speed * (w.ads.speedMul if (st.zoom > 0 and w.has("ads")) else 1.0)
	var mul: float = C.crouchMul if st.crouch else (C.walkMul if (btn & WALK) != 0 else 1.0)
	if st.tag_t > 0: mul *= st.tag_mul
	if st.slow_t > 0: mul *= st.slow_mul
	if st.conc_t > 0: mul *= CONC_MUL
	var wish_s := max_s * mul if (dx != 0.0 or dz != 0.0) else 0.0

	var jumped := false
	for k in 2:
		if (pressed & st.mv_btn[k]) == 0 or st.mv_n[k] <= 0 or st.lock or st.dash_t > 0: continue
		var kind := st.mv_kind[k]
		var fx := -sin(inp.yaw)
		var fz := -cos(inp.yaw)
		if kind == MV_DASH:
			st.dash_t = int(round(DASH_S * T))
			if dx != 0.0 or dz != 0.0:
				st.dash_x = dx; st.dash_z = dz
			else:
				st.dash_x = fx; st.dash_z = fz
		elif kind == MV_UPDRAFT:
			st.vy = UPDRAFT_V; st.ground = false; jumped = true
		elif kind == MV_BOOST:
			st.vx += fx * BOOST_H; st.vz += fz * BOOST_H; st.vy = BOOST_V; st.ground = false; jumped = true
		else:
			continue
		st.mv_n[k] -= 1
	if st.ground:
		if (btn & JUMP) != 0 and st.jump_t == 0 and not st.lock and not st.crouch:
			st.vy = C.jumpV; st.ground = false; jumped = true; st.jump_t = int(C.jumpCooldownTicks)
		var sp := sqrt(st.vx * st.vx + st.vz * st.vz)
		if sp > 0.0:
			var control := maxf(sp, C.stopSpeed)
			var ns := maxf(0.0, sp - control * C.friction * dt)
			st.vx *= ns / sp; st.vz *= ns / sp
		if wish_s > 0.0:
			var cur := st.vx * dx + st.vz * dz
			var add := wish_s - cur
			if add > 0.0:
				var a := minf(C.accel * dt * wish_s, add)
				st.vx += a * dx; st.vz += a * dz
	elif wish_s > 0.0:
		var ws := minf(wish_s, C.airWishCap)
		var cur := st.vx * dx + st.vz * dz
		var add := ws - cur
		if add > 0.0:
			var a := minf(C.airAccel * dt * wish_s, add)
			st.vx += a * dx; st.vz += a * dz
	if not st.ground: st.vy -= C.gravity * dt
	else: st.vy = minf(st.vy, 0.0) - C.gravity * dt
	if st.dash_t > 0:
		st.vx = st.dash_x * DASH_SPEED; st.vz = st.dash_z * DASH_SPEED
		if st.vy < 0.0: st.vy = 0.0
		st.dash_t -= 1
		if st.dash_t == 0:
			st.vx = st.dash_x * max_s; st.vz = st.dash_z * max_s

	_move_h(st, 0, st.vx * dt, world, C, h)
	_move_h(st, 2, st.vz * dt, world, C, h)
	_move_v(st, st.vy * dt, world, C, h)
	if not st.ground and was_ground and not jumped and st.vy <= 0.0:
		var fl = _floor_below(st, world, C, C.step)
		if fl != null:
			st.y = fl; st.vy = 0.0; st.ground = true
	if ctx.confine != null:
		var cf: Array = ctx.confine
		var R: float = C.radius
		if st.x < cf[0] + R: st.x = cf[0] + R; st.vx = 0.0
		elif st.x > cf[2] - R: st.x = cf[2] - R; st.vx = 0.0
		if st.z < cf[1] + R: st.z = cf[1] + R; st.vz = 0.0
		elif st.z > cf[3] - R: st.z = cf[3] - R; st.vz = 0.0
	if st.ground and not was_ground:
		st.land_t = int(C.landPenaltyTicks); st.jump_t = int(C.jumpCooldownTicks)
	elif st.land_t > 0:
		st.land_t -= 1
	if st.ground and st.jump_t > 0 and not jumped: st.jump_t -= 1
	if st.tag_t > 0:
		st.tag_t -= 1
		if st.tag_t == 0: st.tag_mul = 1.0
	if st.slow_t > 0:
		st.slow_t -= 1
		if st.slow_t == 0: st.slow_mul = 1.0
	if st.conc_t > 0: st.conc_t -= 1

	_step_weapon(st, inp, ctx, pressed)

	st.prev_btn = btn
	st.x = f32(st.x); st.y = f32(st.y); st.z = f32(st.z)
	st.vx = f32(st.vx); st.vy = f32(st.vy); st.vz = f32(st.vz)
	st.duck = f32(st.duck); st.fire_t = f32(st.fire_t); st.spray = f32(st.spray); st.spin = f32(st.spin)
	st.dash_x = f32(st.dash_x); st.dash_z = f32(st.dash_z)

static func _step_weapon(st: State, inp: Cmd, ctx: Ctx, pressed: int) -> void:
	var T: float = ctx.cfg.tick
	var W: Array = ctx.weapons
	if inp.slot >= 1 and inp.slot <= 3:
		var s := inp.slot - 1
		if s != st.slot and st.inv[s] >= 0:
			st.slot = s; st.equip_t = int(round(W[st.inv[s]].equipS * T)); st.reload_t = 0; st.zoom = 0; st.spray = 0.0; st.fire_t = 0.0; st.burst = 0; st.spin = 0.0
	var w: Dictionary = W[st.inv[st.slot]] if st.inv[st.slot] >= 0 else W[0]
	var melee: bool = w.cls == "melee"
	if st.equip_t > 0: st.equip_t -= 1
	if st.reload_t > 0:
		st.reload_t -= 1
		if st.reload_t == 0:
			var need: int = int(w.mag) - st.ammo[st.slot]
			var take := mini(need, st.res[st.slot])
			st.ammo[st.slot] += take; st.res[st.slot] -= take
	var btn := inp.btn
	if not melee and st.reload_t == 0 and st.equip_t == 0 and st.ammo[st.slot] < int(w.mag) and st.res[st.slot] > 0 \
			and ((pressed & RELOAD) != 0 or (st.ammo[st.slot] == 0 and (btn & FIRE) != 0)):
		# reloadPer: recarga bala a bala (Bucky, Marshal) ou parcial (Outlaw 1 bala = 2,3 s)
		var load := mini(int(w.mag) - st.ammo[st.slot], st.res[st.slot])
		st.reload_t = int(round((w.reloadS - float(w.get("reloadPer", 0.0)) * (int(w.mag) - load)) * T)); st.zoom = 0; st.burst = 0
	# alt.direct (Valorant): o botão direito dispara logo o modo alternativo (rajada da Classic, cartucho da Bucky,
	# golpe pesado da faca); zoom fica 1 só enquanto essa rajada dura (igual a sim.mjs)
	var direct: bool = w.has("alt") and bool(w.alt.get("direct", false))
	if (pressed & ALT) != 0 and (w.has("ads") or w.has("alt")) and st.equip_t == 0 and st.reload_t == 0:
		if direct:
			if st.burst == 0 and st.fire_t <= 1.0 and (melee or st.ammo[st.slot] > 0) and not st.lock:
				st.zoom = 1; st.burst = int(w.alt.get("burst", 1))
		else:
			var levels := 2 if (w.has("ads") and w.ads.has("zoom2")) else 1
			st.zoom = 0 if st.zoom >= levels else st.zoom + 1
			st.burst = 0
	var alt = w.alt if (st.zoom > 0 and w.has("alt")) else null
	var bz = w.alt if direct else (w.ads if w.has("ads") else null)
	var burst_n: int = int(bz.burst) if (st.zoom > 0 and bz != null and bz.has("burst")) else 0
	var rps: float = alt.rps if alt != null else w.rps
	if w.has("rpsMax"):
		rps = w.rpsMax if (st.zoom > 0 and w.has("ads") and w.ads.get("maxRate", false)) else w.rps + (w.rpsMax - w.rps) * st.spin
	if st.zoom > 0 and w.has("ads"): rps *= w.ads.rpsMul
	# farol de estímulo (slow_mul > 1): dispara mais depressa (igual ao servidor, arredondado a centésimas)
	if st.slow_t > 0 and st.slow_mul > 1.001 and not melee: rps *= 1.0 + round((st.slow_mul - 1.0) * 150.0) / 100.0

	st.fire_t -= 1.0
	var trigger: bool = (btn & FIRE) != 0 if (w.auto and alt == null and burst_n == 0) else (pressed & FIRE) != 0
	if burst_n > 0 and st.burst > 0: trigger = true
	var can := st.equip_t == 0 and st.reload_t == 0 and st.fire_t <= 0.0 and (melee or st.ammo[st.slot] > 0) and not st.lock
	if w.has("spinS"):
		if (btn & FIRE) != 0 and can: st.spin = minf(1.0, st.spin + 1.0 / (w.spinS * T))
		elif (btn & FIRE) == 0: st.spin = maxf(0.0, st.spin - 2.0 / (w.spinS * T))
	if trigger and can:
		if burst_n > 0 and st.burst == 0: st.burst = burst_n
		_fire(st, inp, ctx, w, melee, alt)
		if burst_n > 0:
			st.burst -= 1
			st.fire_t += T / float(bz.burstRps)
			if st.burst <= 0 or (not melee and st.ammo[st.slot] == 0):
				st.burst = 0
				st.fire_t += float(bz.get("burstGap", 0.0)) * T
		else:
			st.fire_t += T / rps
	else:
		if st.burst > 0 and not melee and st.ammo[st.slot] == 0: st.burst = 0
		if st.fire_t < 0.0: st.fire_t = 0.0
		if st.fire_t <= 0.0 and st.spray > 0.0:
			var r: Dictionary = w.recoil
			var per_s := maxf(1.0, r.climbMax / maxf(r.climb, 0.01)) / maxf(r.recoverS, 0.05)
			st.spray = maxf(0.0, st.spray - per_s / T)
	if direct and st.burst == 0: st.zoom = 0

static func _fire(st: State, inp: Cmd, ctx: Ctx, w: Dictionary, melee: bool, alt) -> void:
	var C: Dictionary = ctx.cfg.move
	if not melee: st.ammo[st.slot] -= 1
	st.shots += 1
	var n := floori(st.spray)
	var rc := Vector2.ZERO if melee else recoil_deg(w, n, st, ctx)
	var up := rc.x
	var side := rc.y
	var s := 0.0 if melee else spread_deg(st, w, C)
	# em movimento (ou no ar) a dispersão é quase uniforme no cone (Valorant v6.11); parado mantém o centro mais denso
	var mv_s: float = w.speed * (w.ads.speedMul if (st.zoom > 0 and w.has("ads")) else 1.0) * C.deadzone
	var moving: bool = not st.ground or st.vx * st.vx + st.vz * st.vz > mv_s * mv_s
	var rnd := Rng.new(ctx.seed, ctx.pid, st.shots)
	var dirs: Array = []
	var P := 1 if melee else (int(alt.pellets) if alt != null else int(w.get("pellets", 1)))
	for k in P:
		var u := rnd.next()
		var r := s * (sqrt(u) if moving else u)
		var th := 2.0 * PI * rnd.next()
		var yaw := inp.yaw + (side + r * cos(th)) * DEG
		var pitch := maxf(-1.55, minf(1.55, inp.pitch + (up + r * sin(th)) * DEG))
		var cp := cos(pitch)
		dirs.append(Vector3(-sin(yaw) * cp, sin(pitch), -cos(yaw) * cp))
	# rajada do modo alternativo (Classic): a acumulação conta rajadas, não balas (tabela de dispersão da wiki por rajada)
	st.spray += (1.0 / float(alt.burst)) if (alt != null and int(alt.get("burst", 1)) > 1) else 1.0
	var ev := { "type": "shot", "wid": int(w.id), "ox": st.x, "oy": st.y + eye_h(st, C), "oz": st.z, "dirs": dirs, "n": n, "melee": melee, "up": up, "side": side }
	if alt != null and alt.has("splitAt"):
		# Bucky (botão direito): um cartucho segue a linha da mira e só abre em chumbos a splitAt metros
		var cyaw := inp.yaw + side * DEG
		var cpitch := maxf(-1.55, minf(1.55, inp.pitch + up * DEG))
		ev["split"] = float(alt.splitAt)
		ev["cdir"] = Vector3(-sin(cyaw) * cos(cpitch), sin(cpitch), -cos(cyaw) * cos(cpitch))
	if alt != null and alt.has("dmgMul"): ev["mul"] = float(alt.dmgMul)
	ctx.events.append(ev)
