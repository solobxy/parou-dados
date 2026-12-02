class_name Player
extends CharacterBody3D
## First-person player: movement, look, arms view model, interaction ray, attacks, placing furniture.

const WALK := 3.4
const RUN := 6.2
const CROUCH := 1.7
const JUMP := 4.6
const EYE := 1.62
const ANIM_CODES := {"idle": 0, "walk": 1, "jog": 2, "sprint": 3, "crouch": 4, "crouch_walk": 5, "jump_loop": 6, "drive": 7,
	"pistol_aim": 8, "pistol_shoot": 9, "punch": 10, "interact": 11, "plant": 12, "water": 13, "harvest": 14, "phone": 15,
	"sit": 16, "death": 17, "dance": 18, "pistol_idle": 19, "pickup": 20, "kneel_fix": 21}

var cam: Camera3D
var head: Node3D
var arms: Avatar
var yaw := 0.0
var pitch := 0.0
var move_in := Vector2.ZERO      # from joystick / keys
var look_in := Vector2.ZERO
var sprint := false
var crouch := false
var want_jump := false
var held := ""                    # item key in hand
var target: Object                # interactable under the crosshair
var target_hit := Vector3.ZERO
var busy := 0.0                   # seconds of an action animation left
var gravity := 9.8
var _step := 0.0
var _send := 0.0
var _anim := "idle"
var _bob := 0.0
var frozen := false
var hold_t := 0.0                 # progress of a hold action
var hold_need := 0.0
var hold_cb: Callable
var placing := ""                 # item key being placed
var ghost: Node3D
var ghost_rot := 0.0
var ghost_ok := false
var _attack_cd := 0.0
var in_vehicle: Node3D

func _ready() -> void:
	collision_layer = 4
	collision_mask = 1
	floor_snap_length = 0.35
	floor_max_angle = deg_to_rad(50)
	var col := CollisionShape3D.new()
	var cap := CapsuleShape3D.new()
	cap.radius = 0.32
	cap.height = 1.8
	col.shape = cap
	col.position.y = 0.9
	col.name = "Col"
	add_child(col)
	head = Node3D.new()
	head.position.y = EYE
	add_child(head)
	cam = Camera3D.new()
	cam.fov = Game.settings.fov
	cam.near = 0.05
	cam.far = 700.0
	head.add_child(cam)
	cam.current = true
	_make_arms()

func _make_arms() -> void:
	arms = Avatar.new(Game.look.get("skin", "humanMaleA"))
	ArmsFilter.apply(arms)
	cam.add_child(arms)
	arms.rotation.y = PI
	arms.position = Vector3(0, -1.56, 0.12)
	for mi in arms.find_children("*", "MeshInstance3D", true, false):
		(mi as MeshInstance3D).cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		(mi as MeshInstance3D).layers = 2
	arms.play("idle")
	arms.visible = false

func set_skin(s: String) -> void:
	if arms: arms.set_skin(s)

func teleport(p: Vector3, yw: float) -> void:
	global_position = p
	velocity = Vector3.ZERO
	yaw = yw
	rotation.y = yaw
	_send = 0.0

func _physics_process(d: float) -> void:
	if in_vehicle:
		var car: Car = in_vehicle
		global_position = car.global_transform * car.driver_offset()
		yaw -= look_in.x
		pitch = clampf(pitch - look_in.y, deg_to_rad(-60), deg_to_rad(40))
		look_in = Vector2.ZERO
		yaw = clampf(yaw, -1.6, 1.6)
		head.global_transform.basis = car.global_basis * Basis(Vector3.UP, PI + yaw) * Basis(Vector3.RIGHT, pitch)
		head.position = Vector3(0, 1.05 + 0.08, 0)
		car.steer_in = -move_in.x
		car.throttle_in = -move_in.y
		_anim = "drive"
		return
	var spd := CROUCH if crouch else (RUN if sprint and move_in.y < -0.3 else WALK)
	if busy > 0: spd *= 0.35
	if frozen: spd = 0.0
	# look
	yaw -= look_in.x
	pitch = clampf(pitch - look_in.y, deg_to_rad(-85), deg_to_rad(85))
	look_in = Vector2.ZERO
	rotation.y = yaw
	head.rotation.x = pitch
	# move
	var dir := (transform.basis * Vector3(move_in.x, 0, move_in.y))
	if dir.length() > 1.0: dir = dir.normalized()
	var accel := 14.0 if is_on_floor() else 3.0
	velocity.x = move_toward(velocity.x, dir.x * spd, accel * spd * d)
	velocity.z = move_toward(velocity.z, dir.z * spd, accel * spd * d)
	if not is_on_floor(): velocity.y -= gravity * d
	elif want_jump and not frozen and not crouch:
		velocity.y = JUMP
		Sfx.ui("cloth1", -14.0)
	want_jump = false
	move_and_slide()
	# fell out of the world: back to the street
	if global_position.y < -20: teleport(Vector3(Game.city.data.spawn[0], 1, Game.city.data.spawn[1]), yaw)
	# eye height (crouch) and a little bob
	var hv := Vector2(velocity.x, velocity.z).length()
	head.position.y = lerpf(head.position.y, EYE - (0.55 if crouch else 0.0), 10 * d)
	if is_on_floor() and hv > 0.5:
		_bob += d * hv * 1.9
		cam.position.y = sin(_bob * 2.0) * 0.025 * clampf(hv / RUN, 0.3, 1.0)
		cam.position.x = cos(_bob) * 0.015 * clampf(hv / RUN, 0.3, 1.0)
		_step += hv * d
		if _step > (1.9 if sprint else 1.45):
			_step = 0.0
			Sfx.at("footstep0%d" % (randi() % 5), global_position, -12.0 if not sprint else -8.0, randf_range(0.9, 1.1), 14.0)
	else:
		cam.position = cam.position.lerp(Vector3.ZERO, 8 * d)
	_anim = "jump_loop" if not is_on_floor() else (("crouch_walk" if hv > 0.3 else "crouch") if crouch else ("idle" if hv < 0.3 else ("sprint" if hv > 4.6 else ("jog" if hv > 3.6 else "walk"))))

func _process(d: float) -> void:
	busy = maxf(0.0, busy - d)
	_attack_cd = maxf(0.0, _attack_cd - d)
	_update_target()
	_update_arms()
	_update_hold(d)
	_update_ghost()
	_send -= d
	if _send <= 0.0 and Net.state == "open":
		_send = 0.1
		var a: String = _anim if busy <= 0 else arms.cur
		var m := {"t": "st", "p": [snappedf(global_position.x, 0.01), snappedf(global_position.y, 0.01), snappedf(global_position.z, 0.01)], "y": snappedf(yaw, 0.01), "a": ANIM_CODES.get(a, 0), "h": held}
		if in_vehicle: m.veh = in_vehicle.net_state()
		Net.send(m)

# --- view model -------------------------------------------------------------------------------------
func _update_arms() -> void:
	var cat: String = Game.item(held).get("cat", "") if held != "" else ""
	var show := held != "" or busy > 0
	arms.visible = show and not in_vehicle
	if not show: return
	if busy > 0: return
	match cat:
		"gun": arms.play("pistol_aim")
		"melee", "tool", "food", "seed", "drug", "supply", "job": arms.play("pistol_idle")
		_: arms.play("pistol_idle")
	arms.hold(held)

func do_anim(a: String, item := "") -> void:
	if item != "": arms.hold(item)
	arms.visible = true
	arms.one_shot(a, "pistol_idle")
	busy = arms.anim.get_animation(a).length * 0.9 if arms.anim.has_animation(a) else 0.6
	get_tree().create_timer(busy).timeout.connect(func(): arms.hold(held))

func equip(k: String) -> void:
	held = k if held != k else ""
	arms.hold(held)
	Sfx.ui("cloth2", -10.0)

# --- interaction ------------------------------------------------------------------------------------
func _update_target() -> void:
	target = null
	if in_vehicle or placing != "": return
	var space := get_world_3d().direct_space_state
	var from := cam.global_position
	var to := from - cam.global_basis.z * 3.0
	var q := PhysicsRayQueryParameters3D.create(from, to, 1 | 2 | 8)
	q.exclude = [get_rid()]
	q.collide_with_areas = true
	var r := space.intersect_ray(q)
	if r.is_empty(): return
	var c: Object = r.collider
	var n: Node = c as Node
	while n and not n.has_meta("interact"):
		n = n.get_parent()
		if n == null or n is Interiors or n is City: n = null; break
	if n:
		target = n.get_meta("interact")
		target_hit = r.position

func use_target(action := "") -> void:
	if target == null or busy > 0: return
	if target is Door and (target as Door).locked_for_me():
		var tool := "crowbar" if Game.inv_count("crowbar") > 0 and held == "crowbar" else ("lockpick" if Game.inv_count("lockpick") > 0 else ("crowbar" if Game.inv_count("crowbar") > 0 else ""))
		if Game.me.get("duty", false) and Game.claims.has(target.unit):
			Net.act("raid", {"u": target.unit}, Game.world.reply_toast)
			return
		if tool != "": start_pick(target, tool)
		else: target.use()
		return
	if action == "Claim" and target is Door:
		Game.world.hud.confirm_claim((target as Door).unit)
		return
	if target.has_method("use"):
		if target is Door: target.use()
		else: target.use(action)

func start_pick(door: Door, tool: String) -> void:
	Net.act("pick_start", {"u": door.unit, "tool": tool}, func(r):
		if not r.ok:
			Game.world.reply_toast(r)
			return
		var secs := float(r.get("secs", 8))
		hold_need = secs
		hold_t = 0.0
		frozen = true
		arms.visible = true
		arms.hold(tool)
		arms.play("kneel_fix")
		Sfx.at("lockpick", door.global_position + Vector3(0, 1, 0), -2.0, 1.0, 25.0)
		hold_cb = func():
			frozen = false
			Net.act("pick_end", {"u": door.unit}, func(r2):
				if r2.ok:
					Sfx.at("metalLatch", door.global_position + Vector3(0, 1, 0), 0.0)
					Game.world.hud.toast("You're in", "good")
				else: Game.world.reply_toast(r2)))

func cancel_hold() -> void:
	if hold_need <= 0: return
	hold_need = 0.0
	frozen = false
	Game.world.hud.toast("Interrupted", "bad")

func _update_hold(d: float) -> void:
	if hold_need <= 0: return
	hold_t += d
	Game.world.hud.set_progress(hold_t / hold_need)
	if move_in.length() > 0.5: cancel_hold(); Game.world.hud.set_progress(-1); return
	if hold_t >= hold_need:
		hold_need = 0.0
		Game.world.hud.set_progress(-1)
		if hold_cb.is_valid(): hold_cb.call()

# --- combat -----------------------------------------------------------------------------------------
func attack() -> void:
	if _attack_cd > 0 or busy > 0 or frozen: return
	var k := held if held != "" and Game.item(held).cat in ["melee", "gun"] else "fists"
	var it: Dictionary = Game.item(k)
	_attack_cd = float(it.get("rate", 0.5))
	var gun: bool = it.cat == "gun"
	if gun:
		var ammo: String = it.get("ammo", "")
		if not it.get("police", false) and Game.inv_count(ammo) <= 0:
			Sfx.ui("metalClick", -6.0)
			Game.world.hud.toast("Out of ammo", "bad")
			return
		arms.one_shot("pistol_shoot", "pistol_aim", 1.4)
		Sfx.at("gun_pistol", global_position + Vector3(0, 1.5, 0), 2.0, randf_range(0.95, 1.05), 120.0)
		Game.world.fx_muzzle(arms)
	else:
		arms.visible = true
		arms.one_shot("punch" if randf() < 0.5 else "punch2", "pistol_idle", 1.3)
		Sfx.at("knifeSlice" if k != "fists" else "cloth1", global_position + Vector3(0, 1.4, 0), -6.0, randf_range(0.9, 1.1))
	var reach: float = float(it.get("range", 1.8))
	var space := get_world_3d().direct_space_state
	var from := cam.global_position
	var q := PhysicsRayQueryParameters3D.create(from, from - cam.global_basis.z * reach, 1 | 16)
	q.exclude = [get_rid()]
	var r := space.intersect_ray(q)
	if r.is_empty(): return
	var c: Node = r.collider
	if gun: Game.world.fx_impact(r.position, r.normal, c.has_meta("remote"))
	if c.has_meta("remote"):
		var head_shot: bool = r.position.y - (c as Node3D).global_position.y > 1.45
		Net.act("hit", {"id": int(c.get_meta("remote")), "w": k, "head": head_shot}, func(rr):
			if rr.ok: Game.world.hud.hitmarker()
			else: Game.world.reply_toast(rr))
	elif c.has_meta("npc") and not gun:
		c.get_meta("npc").shoved(global_position)

# --- placing furniture ------------------------------------------------------------------------------
# --- vehicles ---------------------------------------------------------------------------------------
func enter_car(car: Car) -> void:
	in_vehicle = car
	car.driver_local = true
	car.start_engine()
	$Col.disabled = true
	yaw = 0.0
	pitch = -0.05
	held = ""
	arms.visible = false
	Sfx.at("Car_Door_Close", car.global_position, -4.0)
	Game.world.hud.set_driving(true)

func exit_car() -> void:
	var car: Car = in_vehicle
	if car == null: return
	if car.speed_kmh > 12.0:
		Game.world.hud.toast("Slow down first", "bad")
		return
	in_vehicle = null
	car.driver_local = false
	car.throttle_in = 0.0
	car.stop_engine()
	$Col.disabled = false
	head.transform = Transform3D(Basis(), Vector3(0, EYE, 0))
	var out := car.global_transform * (car.seat.position + Vector3(1.4, -1.1, 0))
	teleport(out + Vector3(0, 0.2, 0), car.global_rotation.y)
	Sfx.at("Car_Door_Open", car.global_position, -4.0)
	Game.world.hud.set_driving(false)

func start_place(k: String) -> void:
	var u: String = Game.world.my_unit_here()
	if u == "":
		Game.world.hud.toast("Go inside a place you claimed", "bad")
		return
	placing = k
	ghost_rot = 0.0
	if ghost: ghost.queue_free()
	ghost = Props.instance(Game.item(k).get("model", k))
	get_parent().add_child(ghost)
	for mi in ghost.find_children("*", "MeshInstance3D", true, false):
		var m := StandardMaterial3D.new()
		m.albedo_color = Color(0.4, 0.9, 1.0, 0.45)
		m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		(mi as MeshInstance3D).material_override = m

func _update_ghost() -> void:
	if placing == "" or ghost == null: return
	var space := get_world_3d().direct_space_state
	var from := cam.global_position
	var q := PhysicsRayQueryParameters3D.create(from, from - cam.global_basis.z * 4.5, 1)
	q.exclude = [get_rid()]
	var r := space.intersect_ray(q)
	ghost_ok = not r.is_empty() and r.normal.y > 0.8 and Game.world.unit_contains(Game.world.my_unit_here(), r.position)
	if not r.is_empty():
		ghost.global_position = r.position
		ghost.rotation.y = yaw + ghost_rot
	for mi in ghost.find_children("*", "MeshInstance3D", true, false):
		((mi as MeshInstance3D).material_override as StandardMaterial3D).albedo_color = Color(0.4, 0.9, 1.0, 0.45) if ghost_ok else Color(1.0, 0.3, 0.25, 0.45)

func confirm_place() -> void:
	if placing == "" or not ghost_ok: return
	var u: String = Game.world.my_unit_here()
	var b: Dictionary = Game.city.buildings[Game.city.units[u].b]
	var local: Vector3 = Game.city.building_xform(b).affine_inverse() * ghost.global_position
	var rot := wrapf(ghost.rotation.y - deg_to_rad(float(b.rot)), -PI, PI)
	Net.act("place", {"u": u, "k": placing, "x": local.x, "y": ghost.global_position.y, "z": local.z, "r": rot}, func(r):
		if r.ok: Sfx.ui("dropLeather", -4.0)
		Game.world.reply_toast(r))
	end_place()

func end_place() -> void:
	placing = ""
	if ghost: ghost.queue_free()
	ghost = null
