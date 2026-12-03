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
var arms: ViewArms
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
var hold_label := ""
var hold_need := 0.0
var hold_cb: Callable
var placing := ""                 # item key being placed
var ghost: Node3D
var ghost_rot := 0.0
var ghost_ok := false
var _attack_cd := 0.0
var in_vehicle: Node3D
var stun := 0.0                   # tased: can't move or fight
var slow := 0.0                   # held by an officer: barely moves

func _ready() -> void:
	collision_layer = 4
	collision_mask = 1 | 32     # world, cars (parked ones are world; driving traffic is 32)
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
	arms = ViewArms.new(Game.me.get("look", Game.look))
	cam.add_child(arms)

func set_skin(s) -> void:
	if not arms: return
	var l := CharKit.normalize(s)
	if str(l.get("b", "m")) != arms.av.sex:
		# another body type means another skeleton: rebuild the view model, keep what is in hand
		var k: String = arms.key
		arms.queue_free()
		_make_arms()
		arms.key = k
	else:
		arms.set_skin(l)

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
		# chase camera behind the car; swipe to look around, it drifts back behind
		yaw -= look_in.x
		pitch = clampf(pitch - look_in.y, deg_to_rad(-35), deg_to_rad(25))
		look_in = Vector2.ZERO
		yaw = lerpf(yaw, 0.0, d * 0.8)
		var flat := car.global_basis.z
		flat.y = 0.0
		flat = flat.normalized().rotated(Vector3.UP, yaw)
		var want := car.global_position - flat * (6.4 + pitch * 4.0) + Vector3(0, 2.4 - pitch * 3.0, 0)
		head.global_position = head.global_position.lerp(want, minf(1.0, d * 8.0))
		head.look_at(car.global_position + Vector3(0, 1.1, 0), Vector3.UP)
		cam.position = Vector3.ZERO
		car.steer_in = -move_in.x
		car.throttle_in = -move_in.y
		_anim = "drive"
		return
	var spd := CROUCH if crouch else (RUN if sprint and move_in.y < -0.3 else WALK)
	if busy > 0: spd *= 0.35
	if slow > 0.0:
		slow -= d
		spd *= 0.3
	if stun > 0.0:
		stun -= d
		spd = 0.0
		cam.rotation.z = sin(stun * 40.0) * 0.02 * stun
	elif cam.rotation.z != 0.0: cam.rotation.z = 0.0
	if frozen: spd = 0.0
	# look
	arms.look_delta(look_in)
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
	if busy <= 0: head.position.y = lerpf(head.position.y, EYE - (0.55 if crouch else 0.0), 10 * d)
	if is_on_floor() and hv > 0.5:
		_bob += d * hv * 1.9
		var bob_k := 1.0 if Game.settings.get("bob", true) else 0.0
		cam.position.y = sin(_bob * 2.0) * 0.025 * clampf(hv / RUN, 0.3, 1.0) * bob_k
		cam.position.x = cos(_bob) * 0.015 * clampf(hv / RUN, 0.3, 1.0) * bob_k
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

# --- first-person arms -------------------------------------------------------------------------------
func _update_arms() -> void:
	arms.visible = in_vehicle == null and placing == ""
	arms.key = held if in_vehicle == null else ""
	arms.hv = Vector2(velocity.x, velocity.z).length()
	arms.sprinting = sprint and move_in.y < -0.3
	arms.crouching = crouch
	arms.work = hold_need > 0.0

func vm_swing() -> void:
	arms.swing(float(Game.item(held if held != "" else "fists").get("rate", 0.5)))

func do_anim(a: String, item := "") -> void:
	# first person: the hand reaches out and the camera dips; others see the full animation (sent as anim code)
	arms.cur = a
	busy = 1.1
	if a == "eat":
		arms.eat(item)
		return
	if item != "" and Props.has(Game.item(item).get("model", item)):
		arms.show_item(item, 1.6)
	arms.reach()
	var tw := create_tween()
	tw.tween_property(head, "position:y", EYE - 0.45, 0.25).set_ease(Tween.EASE_OUT)
	tw.tween_interval(0.5)
	tw.tween_property(head, "position:y", EYE, 0.3)

func equip(k: String) -> void:
	held = k if held != k else ""
	Sfx.ui("cloth2", -10.0)

# --- interaction ------------------------------------------------------------------------------------
func _update_target() -> void:
	target = null
	if in_vehicle or placing != "": return
	var space := get_world_3d().direct_space_state
	var from := cam.global_position
	var to := from - cam.global_basis.z * 3.0
	var q := PhysicsRayQueryParameters3D.create(from, to, 1 | 2 | 8 | 16)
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
		if held != "" and Game.item(held).get("breach", false): tool = held      # axe / sledgehammer: smash it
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
		hold_label = "Forcing the door" if tool == "crowbar" else ("Picking the lock" if tool == "lockpick" else "Smashing the door")
		frozen = true
		arms.cur = "kneel_fix"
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
	Game.world.hud.set_progress(-1)
	Game.world.hud.toast("Interrupted", "bad")

## Timed action with the progress circle: moving cancels it; cb runs when it completes.
func channel(secs: float, label: String, cb: Callable, anim := "") -> void:
	if hold_need > 0 or busy > 0: return
	hold_need = secs
	hold_t = 0.0
	hold_label = label
	hold_cb = cb
	if anim != "": arms.cur = anim

func _update_hold(d: float) -> void:
	if hold_need <= 0: return
	hold_t += d
	Game.world.hud.set_progress(hold_t / hold_need, hold_label)
	if move_in.length() > 0.5: cancel_hold(); Game.world.hud.set_progress(-1); return
	if hold_t >= hold_need:
		hold_need = 0.0
		Game.world.hud.set_progress(-1)
		Game.buzz(25)
		if hold_cb.is_valid(): hold_cb.call()

## Rummage through a bin or a piece of furniture (server decides what's inside).
func search(args: Dictionary, kind: String) -> void:
	if hold_need > 0 or busy > 0: return
	var secs := 2.2 if kind in ["bin", "trash_can", "wheelie_bin", "trash_bags", "boxes"] else (2.8 if kind == "dumpster" else 3.2)
	Sfx.ui("cloth3", -8.0)
	channel(secs, "Searching", func():
		Net.act("search", args, func(r):
			if not r.ok:
				Game.world.reply_toast(r)
				return
			var got: Dictionary = r.get("got", {})
			var parts := []
			for k in got: parts.append("%s ×%d" % [Game.item(k).get("name", k), int(got[k])])
			if int(r.get("cash", 0)) > 0: parts.append(Game.money(r.cash))
			if parts.is_empty():
				Game.world.hud.toast("Nothing useful", "info")
			else:
				Sfx.ui("dropLeather", -6.0)
				Game.world.hud.toast("Found " + ", ".join(parts), "good")
				for k in got:
					if Game.item(k).get("cat", "") == "blueprint": Game.world.hud.banner("RARE FIND", Game.item(k).name, "scroll-unfurled")), "kneel_fix")
	arms.reach()

# --- combat -----------------------------------------------------------------------------------------
func attack() -> void:
	if _attack_cd > 0 or busy > 0 or frozen or stun > 0.0: return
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
		arms.recoil(0.4 if float(it.get("rate", 0.5)) < 0.15 else 1.0)
		Sfx.at("gun_pistol", global_position + Vector3(0, 1.5, 0), 2.0, randf_range(0.95, 1.05), 120.0)
		Game.world.fx_muzzle(arms)
	else:
		vm_swing()
		Sfx.at("knifeSlice" if k != "fists" else "cloth1", global_position + Vector3(0, 1.4, 0), -6.0, randf_range(0.9, 1.1))
	var reach: float = float(it.get("range", 1.8))
	var space := get_world_3d().direct_space_state
	var from := cam.global_position
	var q := PhysicsRayQueryParameters3D.create(from, from - cam.global_basis.z * reach, 1 | 8 | 16)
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
	elif c.has_meta("npc"):
		var dmg := 100 if gun else int(it.get("dmg", 12))
		c.get_meta("npc").hurt(global_position, dmg)
		Game.world.hud.hitmarker()

# --- placing furniture ------------------------------------------------------------------------------
# --- vehicles ---------------------------------------------------------------------------------------
func enter_car(car: Car) -> void:
	in_vehicle = car
	car.driver_local = true
	car.start_engine()
	car.set_driver(Game.me.get("look", Game.look))
	$Col.disabled = true
	yaw = 0.0
	pitch = 0.0
	head.top_level = true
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
	car.set_driver("")
	$Col.disabled = false
	head.top_level = false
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
