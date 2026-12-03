extends Node3D
## City police (NPC officers). When you're wanted and no player cop is on duty, the server sends a patrol
## (Game.me.pol): a cruiser drives in with lights and siren, officers get out and chase you on foot. They cuff you
## when they catch you, tase you when you run (heat 2+) and shoot (heat 3). Out of their sight long enough, or
## hidden indoors a while, they give up. Your phone runs them and tells the server what happened; people nearby
## see a copy of the chase (puppets).

const RUN_FAR := 6.3          # m/s while more than 12 m behind (a sprinting player does 6.2)
const RUN_NEAR := 5.6
const LOSE_DAY := 12.0        # seconds out of sight before they give up
const LOSE_NIGHT := 9.0
const WAIT_SECS := 25.0       # waiting outside the building you went into
const SEE_DAY := 50.0
const SEE_NIGHT := 30.0
const CUFF_SECS := 1.5
const CUFF_R := 1.3
const CAR_FAST := 20.0        # chasing someone in a car
const CAR_CRUISE := 15.0
const ARRIVE := 28.0          # the cruiser stops this close to you (on foot)
const BADGE := Color(0.86, 0.87, 0.92)   # the accent colour on the uniform (cap badge) instead of crew red

static var _mesh: ArrayMesh
static var _red: StandardMaterial3D
static var _blue: StandardMaterial3D
static var _head: StandardMaterial3D
static var _rear: StandardMaterial3D
static var _names := {}       # anim code -> name

var lvl := 0                  # heat of the pursuit we're running (0 = none)
var phase := ""               # coming, chase, wait, leave
var cruisers: Array = []
var officers: Array = []
var seen := false
var unseen_t := 0.0
var wait_t := 0.0
var cuff := 0.0
var eta_left := 0.0
var last_seen := Vector3.ZERO
var _n := -1                  # the server's dispatch counter we're running
var _ping := 0.0
var _los_t := 0.0
var _net_t := 0.0
var _hud_t := 0.0
var _sync_t := 0.0
var _leave_t := 0.0
var _lost_asked := false
var _hit_sent := 0.0
var _backup := false
var _flash := 0.0
var _blocks: Array[Rect2] = []
var _T                        # the traffic node: road data and lanes
var puppets := {}             # owner id -> {"cars": [], "offs": [], "t": msec}

class Cruiser:
	extends AnimatableBody3D
	var road := 0
	var s := 1.0
	var t := 0.0
	var speed := 0.0
	var turn: Array = []
	var turn_k := 0.0
	var next_road := -1
	var next_s := 1.0
	var next_t := 0.0
	var front := 2.3
	var parked := false
	var aboard: Array = []     # officers still inside
	var siren: AudioStreamPlayer3D
	var lamp: OmniLight3D
	var ray := PhysicsRayQueryParameters3D.new()
	var stuck := 0.0
	var ignore := 0.0
	var lights := true
	var ut_cd := 0.0

class Officer:
	extends CharacterBody3D
	var av: Avatar
	var hp := 70
	var down := 0.0
	var stagger := 0.0
	var mode := "chase"        # chase, wait, back, aboard
	var car: Cruiser
	var tase_cd := 3.0
	var shoot_cd := 2.0
	var aim := 0.0
	var aim_kind := ""
	var sees := false
	var last_p := Vector3.ZERO
	var check_t := 1.0
	var dodge := 0.0
	var dodge_dir := 1.0
	var anim := "idle"
	var pol: Node
	func prompt() -> Dictionary:
		if down > 0.0: return {"text": "Officer down", "sub": "Get out of here", "warn": true}
		return {"text": "Surrender", "sub": "Hands up: smaller fine, less time · or run, hide, fight", "warn": true}
	func hurt(from: Vector3, dmg: int) -> void:
		pol.call("officer_hurt", self, from, dmg)
	func shoved(from: Vector3) -> void:
		hurt(from, 0)
	func set_anim(a: String) -> void:
		anim = a
		av.play(a)

# ------------------------------------------------------------------------------------------------ setup
func _ready() -> void:
	for k in Player.ANIM_CODES: _names[Player.ANIM_CODES[k]] = k
	Net.msg.connect(_on_msg)

func _init_world() -> bool:
	if not _blocks.is_empty(): return true
	if Game.city == null or Game.city.data.is_empty() or Game.world == null: return false
	for bl in Game.city.data.blocks:
		var r: Array = bl.rect
		_blocks.append(Rect2(float(r[0]), float(r[1]), float(r[2]) - float(r[0]), float(r[3]) - float(r[1])))
	_T = Game.world.traffic
	if _T._roads.is_empty(): _T._init_roads()
	return true

static func cop_look(i: int) -> Dictionary:
	var f := i % 3 == 2
	var tones: int = CharKit.skin_tones().size()
	return {"v": 2, "b": "f" if f else "m", "sk": (i * 5 + 2) % tones, "hr": "buns" if f else ["buzz", "parted"][i % 2],
		"hc": ["black", "darkbrown", "brown", "blonde"][i % 4], "bd": 1 if not f and i % 4 == 3 else 0,
		"w": {"top": ["longsleeve", "navy"], "legs": ["cargo", "navy"], "feet": ["boots", "black"], "head": ["cap", "navy"]}}

static func _mats() -> void:
	if _red: return
	_red = StandardMaterial3D.new()
	_red.albedo_color = Color(0.9, 0.05, 0.05)
	_red.emission_enabled = true
	_red.emission = Color(1.0, 0.08, 0.05)
	_blue = StandardMaterial3D.new()
	_blue.albedo_color = Color(0.05, 0.15, 0.95)
	_blue.emission_enabled = true
	_blue.emission = Color(0.1, 0.3, 1.0)
	_head = StandardMaterial3D.new()
	_head.albedo_color = Color(1.0, 0.97, 0.86)
	_head.emission_enabled = true
	_head.emission = Color(1.0, 0.95, 0.8)
	_head.emission_energy_multiplier = 1.2
	_rear = StandardMaterial3D.new()
	_rear.albedo_color = Color(0.9, 0.08, 0.06)
	_rear.emission_enabled = true
	_rear.emission = Color(1.0, 0.1, 0.05)
	_rear.emission_energy_multiplier = 0.8

## Black-and-white police sedan in one mesh: body (vertex coloured), head and tail lights, red and blue flashers.
static func police_mesh() -> ArrayMesh:
	if _mesh: return _mesh
	_mats()
	var tp: Dictionary = StreetDress.car_template("police_sedan")
	var ti: PackedInt32Array = tp.idx
	var tl: PackedByteArray = tp.light
	var am := ArrayMesh.new()
	var mats := [StreetDress.car_material(), _head, _rear, _red, _blue]
	for kind in 5:
		# packed arrays inside an Array are copies: build each surface's index list in a local
		var part := PackedInt32Array()
		for i in range(0, ti.size(), 3):
			if mini(tl[ti[i]], 4) == kind: part.append_array([ti[i], ti[i + 1], ti[i + 2]])
		if part.is_empty(): continue
		var arr := []
		arr.resize(Mesh.ARRAY_MAX)
		arr[Mesh.ARRAY_VERTEX] = tp.pos
		arr[Mesh.ARRAY_NORMAL] = tp.nor
		arr[Mesh.ARRAY_COLOR] = tp.col
		arr[Mesh.ARRAY_INDEX] = part
		am.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
		am.surface_set_material(am.get_surface_count() - 1, mats[kind])
	_mesh = am
	return am

func _siren_player(parent: Node3D) -> AudioStreamPlayer3D:
	var sp := AudioStreamPlayer3D.new()
	var st := Sfx.stream("siren")
	if st is AudioStreamOggVorbis: (st as AudioStreamOggVorbis).loop = true
	sp.stream = st
	sp.bus = "SFX"
	sp.unit_size = 16.0
	sp.max_distance = 260.0
	sp.volume_db = -4.0
	sp.position.y = 1.7
	parent.add_child(sp)
	return sp

func _make_cruiser() -> Cruiser:
	var c := Cruiser.new()
	c.collision_layer = 32
	c.collision_mask = 0
	c.sync_to_physics = false
	var mi := MeshInstance3D.new()
	mi.mesh = police_mesh()
	c.add_child(mi)
	var ab: AABB = StreetDress.car_template("police_sedan").aabb
	var cs := CollisionShape3D.new()
	var bs := BoxShape3D.new()
	bs.size = Vector3(ab.size.x * 0.9, ab.size.y * 0.7, ab.size.z * 0.95)
	cs.shape = bs
	cs.position = Vector3(ab.get_center().x, ab.size.y * 0.37, ab.get_center().z)
	c.add_child(cs)
	c.front = ab.end.z
	Blob.under(c, Vector2(2.2, 4.6))
	c.ray.collision_mask = 1 | 4 | 8 | 16 | 32
	c.ray.exclude = [c.get_rid()]
	c.siren = _siren_player(c)
	if int(Game.settings.get("quality", 1)) >= 1:
		c.lamp = OmniLight3D.new()
		c.lamp.position = Vector3(0, 2.3, 0)
		c.lamp.omni_range = 11.0
		c.lamp.light_energy = 0.0
		c.lamp.shadow_enabled = false
		c.add_child(c.lamp)
	add_child(c)
	return c

func _make_officer(i: int, car: Cruiser) -> Officer:
	var o := Officer.new()
	o.pol = self
	o.car = car
	o.collision_layer = 8
	o.collision_mask = 1 | 32
	o.floor_snap_length = 0.35
	o.floor_max_angle = deg_to_rad(50)
	o.set_meta("npc", o)
	var cs := CollisionShape3D.new()
	var cap := CapsuleShape3D.new()
	cap.radius = 0.3
	cap.height = 1.8
	cs.shape = cap
	cs.position.y = 0.9
	o.add_child(cs)
	o.av = Avatar.new(cop_look(i), BADGE)
	o.add_child(o.av)
	Blob.under(o, Vector2(0.95, 0.95))
	var u := Usable.attach(o, "Surrender", "", surrender)
	u.prompt_cb = o.prompt
	add_child(o)
	if lvl >= 3: o.av.hold("police_pistol")
	o.mode = "aboard"
	o.visible = false
	o.collision_layer = 0
	return o

# ------------------------------------------------------------------------------------------------ pursuit
func _start(heat: int, eta: float, n: int) -> void:
	_clear(false)
	if not _init_world(): return
	lvl = heat
	_n = n
	phase = "coming"
	eta_left = eta
	seen = false
	unseen_t = 0.0
	wait_t = 0.0
	cuff = 0.0
	_lost_asked = false
	_backup = false
	_ping = 0.0
	_dispatch(eta, 1 if heat <= 1 else 2)
	if heat >= 3: _call_backup()
	Sfx.ui("radio", -6.0)
	Game.world.hud.toast("Someone called the cops — a patrol is on its way", "bad")

func _escalate(heat: int) -> void:
	lvl = heat
	if lvl >= 3:
		for o in officers: (o as Officer).av.hold("police_pistol")
		_call_backup()
		Sfx.ui("radio", -6.0)
		Game.world.hud.toast("Shots fired: officers are drawing their guns", "bad")

func _call_backup() -> void:
	if _backup: return
	_backup = true
	_dispatch(10.0, 2)

## A cruiser with officers aboard on a road far enough away to arrive in about eta seconds.
func _dispatch(eta: float, crew: int) -> void:
	var pp: Vector3 = Game.world.player.global_position
	var c := _make_cruiser()
	cruisers.append(c)
	if not _place(c, Vector2(pp.x, pp.z), clampf(eta * 11.0, 70.0, 170.0)):
		_place(c, Vector2(pp.x, pp.z), 60.0)
	c.speed = CAR_CRUISE
	c.siren.play()
	for i in crew:
		var o := _make_officer(officers.size() + randi() % 9, c)
		officers.append(o)
		c.aboard.append(o)

func _place(c: Cruiser, pp: Vector2, want: float) -> bool:
	var cam := get_viewport().get_camera_3d()
	var best := []
	var best_score := 1e9
	for _try in 40:
		var ri: int = randi() % _T._roads.size()
		var L: float = _T._roads[ri][2]
		var t := randf_range(10.0, L - 10.0)
		var s := 1.0 if randf() < 0.5 else -1.0
		var p: Vector2 = _T._lane(ri, s, t)
		var fwd: Vector2 = _T._roads[ri][1] * s
		var score := absf(p.distance_to(pp) - want)
		if fwd.dot((pp - p).normalized()) < 0.0: score += 40.0      # facing away from you
		if cam and cam.is_position_in_frustum(Vector3(p.x, 1.0, p.y)) and p.distance_to(pp) < 90.0: score += 30.0
		if score < best_score:
			best_score = score
			best = [ri, s, t, p, fwd]
	if best.is_empty(): return false
	c.road = best[0]
	c.s = best[1]
	c.t = best[2]
	c.turn = []
	_pose(c, best[3], best[4])
	return best_score < 60.0

func _pose(c: Cruiser, p: Vector2, f: Vector2) -> void:
	c.global_transform = Transform3D(Basis(Vector3.UP, atan2(f.x, f.y)), Vector3(p.x, -0.16, p.y))

## They give up (or the server called them off): officers go back to the cars and drive away.
func _leave(tell := false) -> void:
	if phase == "leave" or lvl == 0: return
	phase = "leave"
	_leave_t = 0.0
	cuff = 0.0
	for o in officers:
		var of := o as Officer
		if of.mode != "aboard": of.mode = "back"
	for c in cruisers:
		(c as Cruiser).siren.stop()
	if tell:
		Sfx.ui("radio", -8.0, 0.9)
		Game.world.hud.banner("CLEAN GETAWAY", "The police lost you", "running-ninja")
	Game.world.hud.police_status("", Color.WHITE)
	Game.world.hud.cuffing(-1.0)

func _clear(send_empty := true) -> void:
	for o in officers: (o as Node).queue_free()
	for c in cruisers: (c as Node).queue_free()
	officers.clear()
	cruisers.clear()
	if lvl > 0 and send_empty: Net.send({"t": "npcp", "u": []})
	lvl = 0
	phase = ""
	cuff = 0.0
	if Game.world and Game.world.hud:
		Game.world.hud.police_status("", Color.WHITE)
		Game.world.hud.cuffing(-1.0)

## The server's word: Game.me.pol is the pursuit after you (null when it's over).
func _sync() -> void:
	var pl: Player = Game.world.player
	if int(Game.me.get("jail", 0)) > 0 or float(Game.me.get("hp", 100)) <= 0.0:
		if lvl > 0: _clear()
		return
	var pol = Game.me.get("pol")
	if pol is Dictionary and int(pol.get("lost", 0)) == 0:
		var n := int(pol.get("n", 0))
		if lvl == 0 or n != _n: _start(int(pol.get("lvl", 1)), float(pol.get("eta", 10)), n)
		elif int(pol.get("lvl", 1)) > lvl: _escalate(int(pol.get("lvl", 1)))
	elif lvl > 0 and phase != "leave":
		_leave(false)

func _night() -> bool:
	var h: float = Game.hour()
	return h < 6.0 or h > 20.0

# ------------------------------------------------------------------------------------------------ frame
func _process(d: float) -> void:
	if Game.world == null or Game.world.player == null: return
	_sync_t -= d
	if _sync_t <= 0.0:
		_sync_t = 0.25
		_sync()
	_flash += d
	var on := fmod(_flash, 0.5) < 0.25
	if _red:
		_red.emission_energy_multiplier = 4.0 if on else 0.15
		_blue.emission_energy_multiplier = 0.15 if on else 4.0
	_update_puppets(d)
	if lvl == 0: return
	var pl: Player = Game.world.player
	var pp: Vector3 = pl.global_position
	var space := get_world_3d().direct_space_state
	eta_left = maxf(0.0, eta_left - d)
	var night := _night()
	for c in cruisers:
		var cr := c as Cruiser
		if not is_instance_valid(cr): continue
		if cr.lamp:
			cr.lamp.light_energy = (2.2 if night else 0.6) if cr.lights else 0.0
			cr.lamp.light_color = Color(1.0, 0.15, 0.1) if on else Color(0.15, 0.3, 1.0)
		_drive_cruiser(cr, d, space, pl)
	if phase == "leave":
		_leave_t += d
		var any := false
		for c in cruisers:
			var cr := c as Cruiser
			if not is_instance_valid(cr): continue
			var far := cr.global_position.distance_to(pp) > 120.0
			if not far and _leave_t < 40.0: any = true
		for o in officers:
			var of := o as Officer
			if of.mode != "aboard" and _leave_t < 40.0 and of.global_position.distance_to(pp) < 60.0: any = true
		_net(d)
		if not any: _clear()
		return
	# what the officers see
	_los_t -= d
	if _los_t <= 0.0:
		_los_t = 0.2
		seen = _look(space, pl, night)
	if phase == "coming" and (seen or eta_left <= 0.0): phase = "chase"
	if seen:
		unseen_t = 0.0
		last_seen = pp
		_ping -= d
		if _ping <= 0.0:
			_ping = 3.0
			Net.act("npcpol", {"k": "seen"})
	elif phase != "coming":
		unseen_t += d
	var inside: bool = Game.world.indoors
	if phase == "chase" and inside: phase = "wait"
	elif phase == "wait" and not inside:
		phase = "chase"
	if phase == "wait" and _police_near(pp, 45.0): wait_t += d     # the clock runs once they're outside
	var lose := LOSE_NIGHT if night else LOSE_DAY
	if not _lost_asked and ((phase == "wait" and wait_t > WAIT_SECS) or (phase == "chase" and unseen_t > lose and _nearest(pp) > 16.0)):
		_ask_lost()
	_update_cuff(d, pl)
	_net(d)
	_hud_t -= d
	if _hud_t <= 0.0:
		_hud_t = 0.25
		_hud(lose)

func _physics_process(d: float) -> void:
	if lvl == 0 or Game.world == null or Game.world.player == null: return
	var pl: Player = Game.world.player
	var space := get_world_3d().direct_space_state
	for o in officers:
		var of := o as Officer
		if is_instance_valid(of) and of.mode != "aboard": _officer(of, d, pl, space)

func _ask_lost() -> void:
	_lost_asked = true
	Net.act("npcpol", {"k": "lost"}, func(r):
		if r.ok: _leave(true)
		else:
			_lost_asked = false
			unseen_t = maxf(0.0, unseen_t - 3.0)
			wait_t = maxf(0.0, wait_t - 3.0))

func _police_near(pp: Vector3, r: float) -> bool:
	for o in officers:
		if (o as Officer).mode != "aboard" and (o as Officer).global_position.distance_to(pp) < r: return true
	for c in cruisers:
		if (c as Cruiser).global_position.distance_to(pp) < r: return true
	return false

func _nearest(pp: Vector3) -> float:
	var best := 1e9
	for o in officers:
		var of := o as Officer
		if of.mode != "aboard" and of.down <= 0.0: best = minf(best, of.global_position.distance_to(pp))
	for c in cruisers:
		var cr := c as Cruiser
		if not cr.aboard.is_empty(): best = minf(best, cr.global_position.distance_to(pp))
	return best

## Can any officer (or a cruiser with officers aboard) see you?
func _look(space: PhysicsDirectSpaceState3D, pl: Player, night: bool) -> bool:
	var rng := SEE_NIGHT if night else SEE_DAY
	var head := pl.global_position + Vector3(0, 1.45 if not pl.crouch else 0.9, 0)
	var excl: Array[RID] = [pl.get_rid()]
	if pl.in_vehicle: excl.append((pl.in_vehicle as CollisionObject3D).get_rid())
	var any := false
	for o in officers:
		var of := o as Officer
		of.sees = false
		if of.mode == "aboard" or of.down > 0.0: continue
		var eye := of.global_position + Vector3(0, 1.6, 0)
		if eye.distance_to(head) > rng: continue
		var q := PhysicsRayQueryParameters3D.create(eye, head, 1)
		q.exclude = excl
		if space.intersect_ray(q).is_empty():
			of.sees = true
			any = true
	if Game.world.indoors: return any
	for c in cruisers:
		var cr := c as Cruiser
		if cr.aboard.is_empty(): continue
		var eye := cr.global_position + Vector3(0, 1.5, 0)
		if eye.distance_to(head) > rng * 1.2: continue
		var q := PhysicsRayQueryParameters3D.create(eye, head, 1)
		q.exclude = excl
		if space.intersect_ray(q).is_empty(): any = true
	return any

func _hud(lose: float) -> void:
	var hud = Game.world.hud
	var stars := "HEAT %d/3 · " % lvl      # the HUD font has no star glyphs
	match phase:
		"coming":
			hud.police_status(stars + ("POLICE ON THE WAY · %d s" % ceili(eta_left) if eta_left > 0.5 else "POLICE ARRIVING"), Color(0.55, 0.75, 1.0))
		"chase":
			if seen: hud.police_status(stars + "SPOTTED — RUN OR HIDE", Color(1.0, 0.35, 0.3))
			else: hud.police_status(stars + "OUT OF SIGHT · %d" % maxi(1, ceili(lose - unseen_t)), Color(1.0, 0.8, 0.3))
		"wait":
			if wait_t > 0.0: hud.police_status(stars + "POLICE WAITING OUTSIDE · %d" % maxi(1, ceili(WAIT_SECS - wait_t)), Color(1.0, 0.8, 0.3))
			else: hud.police_status(stars + "HIDING INSIDE · POLICE COMING", Color(0.55, 0.75, 1.0))

# ------------------------------------------------------------------------------------------------ cruiser
func _drive_cruiser(c: Cruiser, d: float, space: PhysicsDirectSpaceState3D, pl: Player) -> void:
	var pp: Vector3 = pl.global_position
	var goal := Vector2(pp.x, pp.z)
	var dist := Vector2(c.global_position.x, c.global_position.z).distance_to(goal)
	var want := CAR_CRUISE
	if phase == "leave":
		var all_in := true
		for o in officers: if (o as Officer).car == c and (o as Officer).mode != "aboard": all_in = false
		if not all_in and _leave_t < 10.0:
			want = 0.0
		else:
			c.lights = false
			# drive away from you: aim at a point far behind the car
			goal = Vector2(c.global_position.x, c.global_position.z) + Vector2(c.global_basis.z.x, c.global_basis.z.z) * 200.0
	elif pl.in_vehicle:
		var moving: bool = (pl.in_vehicle as Car).speed_kmh > 8.0
		if c.parked and not moving:
			want = 0.0               # you stopped: the officers on foot come to pull you out
		else:
			# chase the car; officers on foot nearby climb back in first
			var waiting := false
			for o in officers:
				var of := o as Officer
				if of.car == c and of.mode != "aboard" and of.down <= 0.0 and of.global_position.distance_to(c.global_position) < 30.0: waiting = true
			if waiting and c.parked:
				want = 0.0
				for o in officers:
					var of := o as Officer
					if of.car == c and of.mode == "chase": of.mode = "back"
			else:
				c.parked = false
				want = CAR_FAST if dist > 20.0 else clampf(dist - 8.0, 0.0, 10.0)
				if not c.siren.playing: c.siren.play()
				# you stopped in the car right in front of them: they get out
				if not moving and dist < 16.0 and c.speed < 0.5 and not c.aboard.is_empty(): _park(c)
	else:
		if c.parked: want = 0.0
		elif dist < ARRIVE or (Game.world.indoors and dist < 42.0):
			want = 0.0
			if c.speed < 0.5: _park(c)
		elif dist < 50.0:
			want = 9.0
	_move_cruiser(c, d, space, goal, want)

func _park(c: Cruiser) -> void:
	if c.parked: return
	c.parked = true
	get_tree().create_timer(3.0).timeout.connect(func():
		if is_instance_valid(c) and c.parked: c.siren.stop())
	Sfx.at("Car_Door_Open", c.global_position, -2.0)
	var side := 1.0
	for o in c.aboard.duplicate():
		var of := o as Officer
		of.global_position = c.global_transform * Vector3(1.6 * side, 0.15, 0.4 - (0.0 if side > 0 else 1.2))
		side = -side
		of.visible = true
		of.collision_layer = 8
		of.mode = "chase"
		of.set_anim("sprint")
		of.last_p = of.global_position
	c.aboard.clear()
	if phase == "coming": phase = "chase"

func _move_cruiser(c: Cruiser, d: float, space: PhysicsDirectSpaceState3D, goal: Vector2, want: float) -> void:
	var fwd := c.global_transform.basis.z
	var look := 5.0 if not c.turn.is_empty() else 4.0 + c.speed * 0.8
	var from := c.global_position + fwd * (c.front + 0.2) + Vector3(0, 0.75, 0)
	c.ray.from = from
	c.ray.to = from + fwd * look
	c.ray.collision_mask = (1 | 4 | 8 | 16) if c.ignore > 0.0 else (1 | 4 | 8 | 16 | 32)
	var hit := space.intersect_ray(c.ray)
	var target := want
	if not hit.is_empty():
		var dist: float = from.distance_to(hit.position)
		target = minf(want, 0.0 if dist < 3.0 else want * clampf((dist - 3.0) / look, 0.0, 1.0))
	c.ignore = maxf(c.ignore - d, 0.0)
	c.speed = move_toward(c.speed, target, (11.0 if target < c.speed else 4.5) * d)
	if c.speed < 0.3 and want > 0.0:
		c.stuck += d
		if c.stuck > 1.5 and not hit.is_empty() and hit.collider is AnimatableBody3D:
			c.ignore = 2.5        # sirens on: traffic gets out of the way
			c.stuck = 0.0
	else:
		c.stuck = 0.0
	var step := c.speed * d
	if not c.turn.is_empty():
		_follow_turn(c, step)
		return
	if step <= 0.0: return
	var L: float = _T._roads[c.road][2]
	var p2 := Vector2(c.global_position.x, c.global_position.z)
	var f2: Vector2 = _T._roads[c.road][1] * c.s
	# you're behind us (or we reached the end of the road): turn around
	var to_goal := goal - p2
	c.ut_cd -= d
	if c.ut_cd <= 0.0 and ((to_goal.length() > 30.0 and f2.dot(to_goal.normalized()) < -0.4 and phase != "leave") or (c.t + c.s * 6.0 < 3.0 or c.t + c.s * 6.0 > L - 3.0)):
		if _uturn(c):
			c.ut_cd = 6.0
			return
	c.t += c.s * step
	for x in _T._roads[c.road][3]:
		var tc: float = x[0]
		var ahead := (tc - c.t) * c.s
		if ahead > 0.0 and ahead < 7.0:
			_choose(c, tc, int(x[1]), float(x[2]), goal)
			break
	if c.turn.is_empty():
		c.t = clampf(c.t, 2.0, L - 2.0)
		_pose(c, _T._lane(c.road, c.s, c.t), f2)

func _uturn(c: Cruiser) -> bool:
	# not in the middle of a crossing
	for x in _T._roads[c.road][3]:
		if absf(float(x[0]) - c.t) < 9.0: return false
	var d: Vector2 = _T._roads[c.road][1]
	var p0: Vector2 = _T._lane(c.road, c.s, c.t)
	var p1: Vector2 = _T._roads[c.road][0] + d * (c.t + c.s * 7.0)
	var p2: Vector2 = _T._lane(c.road, -c.s, c.t)
	c.turn = [p0, p1, p2, (p0.distance_to(p1) + p1.distance_to(p2)) * 0.85]
	c.turn_k = 0.0
	c.next_road = c.road
	c.next_s = -c.s
	c.next_t = c.t
	return true

## At a crossing: straight on or turn, whichever gets closer to the goal.
func _choose(c: Cruiser, tc: float, other: int, uc: float, goal: Vector2) -> void:
	var L: float = _T._roads[c.road][2]
	var best := -2.0          # -2 straight, else the exit direction on the other road
	var ahead_t := clampf(tc + c.s * 30.0, 3.0, L - 3.0)
	var best_d: float = (_T._lane(c.road, c.s, ahead_t) as Vector2).distance_to(goal)
	if absf(ahead_t - tc) < 10.0: best_d = 1e9         # dead end ahead
	var Lo: float = _T._roads[other][2]
	for s2 in [1.0, -1.0]:
		var exit_t: float = uc + s2 * 7.0
		if exit_t < 8.0 or exit_t > Lo - 8.0: continue
		var far_t := clampf(uc + s2 * 30.0, 3.0, Lo - 3.0)
		var dd: float = (_T._lane(other, s2, far_t) as Vector2).distance_to(goal) + 3.0
		if dd < best_d:
			best_d = dd
			best = s2
	if best == -2.0: return
	var p0: Vector2 = _T._lane(c.road, c.s, tc - c.s * 7.0)
	var p2: Vector2 = _T._lane(other, best, uc + best * 7.0)
	var f0: Vector2 = _T._roads[c.road][1] * c.s
	var f2: Vector2 = _T._roads[other][1] * best
	var den := f0.x * f2.y - f0.y * f2.x
	if absf(den) < 0.1: return
	var w := p2 - p0
	var k := (w.x * f2.y - w.y * f2.x) / den
	var p1 := p0 + f0 * k
	c.turn = [p0, p1, p2, (p0.distance_to(p1) + p1.distance_to(p2)) * 0.85]
	c.turn_k = 0.0
	c.next_road = other
	c.next_s = best
	c.next_t = uc + best * 7.0

func _follow_turn(c: Cruiser, step: float) -> void:
	c.turn_k = minf(c.turn_k + step / maxf(float(c.turn[3]), 0.1), 1.0)
	var k := c.turn_k
	var p0: Vector2 = c.turn[0]
	var p1: Vector2 = c.turn[1]
	var p2: Vector2 = c.turn[2]
	var p := p0.lerp(p1, k).lerp(p1.lerp(p2, k), k)
	var tan := (p1 - p0).lerp(p2 - p1, k)
	if tan.length() > 0.001: _pose(c, p, tan.normalized())
	if k >= 1.0:
		c.road = c.next_road
		c.s = c.next_s
		c.t = c.next_t
		c.turn = []

# ------------------------------------------------------------------------------------------------ officers
func _officer(o: Officer, d: float, pl: Player, space: PhysicsDirectSpaceState3D) -> void:
	if o.down > 0.0:
		o.down -= d
		if o.down <= 0.0:
			o.hp = 70
			o.av.one_shot("get_up", "sprint")
			o.stagger = 1.4
		return
	if not o.is_on_floor(): o.velocity.y -= 9.8 * d
	else: o.velocity.y = 0.0
	if o.stagger > 0.0:
		o.stagger -= d
		o.velocity.x = 0.0
		o.velocity.z = 0.0
		o.move_and_slide()
		return
	var pp := pl.global_position
	var me2 := Vector2(o.global_position.x, o.global_position.z)
	var goal := Vector2(pp.x, pp.z)
	var dist := me2.distance_to(goal)
	var spd := 0.0
	var anim := "idle"
	match o.mode:
		"back":
			# you got out of the car (or stopped it) while they ran back: after you again
			if phase != "leave" and (pl.in_vehicle == null or (pl.in_vehicle as Car).speed_kmh < 4.0):
				o.mode = "chase"
				return
			if not is_instance_valid(o.car):
				o.mode = "aboard"
				o.visible = false
				return
			goal = Vector2(o.car.global_position.x, o.car.global_position.z)
			if me2.distance_to(goal) < 2.6:
				o.mode = "aboard"
				o.visible = false
				o.collision_layer = 0
				o.car.aboard.append(o)
				o.car.parked = false
				Sfx.at("Car_Door_Close", o.car.global_position, -4.0)
				return
			spd = RUN_NEAR if phase != "leave" else 2.6
			anim = "sprint" if phase != "leave" else "walk"
		_:
			if phase == "wait":
				# you went inside: stand at the front of the building
				goal = _outside(goal)
				if me2.distance_to(goal) > 1.5:
					spd = 3.6
					anim = "jog"
				else:
					anim = "phone" if o.get_index() % 2 == 0 else "idle"
					o.rotation.y = lerp_angle(o.rotation.y, atan2(pp.x - o.global_position.x, pp.z - o.global_position.z), d * 4.0)
			elif o.aim > 0.0:
				o.aim -= d
				anim = "pistol_aim"
				o.rotation.y = lerp_angle(o.rotation.y, atan2(pp.x - o.global_position.x, pp.z - o.global_position.z), d * 12.0)
				if o.aim <= 0.0: _fire(o, pl, dist)
			elif not seen and unseen_t > 2.0 and dist > 6.0:
				# lost sight: jog to where you were last seen and look around there
				goal = Vector2(last_seen.x, last_seen.z)
				if me2.distance_to(goal) > 1.5:
					spd = 3.8
					anim = "jog"
				else:
					anim = "idle"
					o.rotation.y += d * 1.2
			else:
				spd = RUN_FAR if dist > 12.0 else RUN_NEAR
				anim = "sprint"
				if dist < 2.2: spd = 2.5
				if dist < CUFF_R * 0.8: spd = 0.0
				# heat 2+: taser at mid range; heat 3: they shoot
				if o.sees and not pl.in_vehicle:
					if lvl >= 3 and o.shoot_cd <= 0.0 and dist < 28.0 and dist > 2.5:
						o.aim = 0.35
						o.aim_kind = "gun"
					elif lvl >= 2 and o.tase_cd <= 0.0 and dist > 3.5 and dist < 11.0 and pl.stun <= 0.0:
						o.aim = 0.55
						o.aim_kind = "taser"
				elif o.sees and pl.in_vehicle and lvl >= 3 and o.shoot_cd <= 0.0 and dist < 22.0:
					o.aim = 0.35
					o.aim_kind = "gun"
				if dist < 1.2: anim = "push" if cuff > 0.0 else "idle"
				if pl.in_vehicle and dist < 3.0:
					spd = 0.0           # at the car door
					anim = "push"
	o.tase_cd -= d
	o.shoot_cd -= d
	var dir := Vector3.ZERO
	if spd > 0.0:
		var wp := _route(me2, goal)
		dir = Vector3(wp.x - me2.x, 0.0, wp.y - me2.y)
		if dir.length() > 0.05: dir = dir.normalized()
		if o.dodge > 0.0:
			o.dodge -= d
			dir = dir.rotated(Vector3.UP, 1.0 * o.dodge_dir)
		o.check_t -= d
		if o.check_t <= 0.0:
			o.check_t = 1.0
			if o.global_position.distance_to(o.last_p) < 0.6 * spd / 3.0:
				o.dodge = 0.8
				o.dodge_dir = 1.0 if randf() < 0.5 else -1.0
			o.last_p = o.global_position
		o.rotation.y = lerp_angle(o.rotation.y, atan2(dir.x, dir.z), d * 10.0)
	o.velocity.x = dir.x * spd
	o.velocity.z = dir.z * spd
	o.move_and_slide()
	if o.anim != anim and o.aim <= 0.0 or (o.aim > 0.0 and o.anim != "pistol_aim"):
		o.set_anim(anim)

## Nearest point on the street in front of the building at p (outside its block).
func _outside(p: Vector2) -> Vector2:
	for r in _blocks:
		if r.has_point(p):
			var g := r.grow(1.6)
			var cands := [Vector2(g.position.x, p.y), Vector2(g.end.x, p.y), Vector2(p.x, g.position.y), Vector2(p.x, g.end.y)]
			var best: Vector2 = cands[0]
			for c in cands: if (c as Vector2).distance_to(p) < best.distance_to(p): best = c
			return best
	return p

## Next waypoint from a to b: straight, or around the corner of the block in the way.
func _route(a: Vector2, b: Vector2) -> Vector2:
	var hit := Rect2()
	var hit_d := 1e9
	for r in _blocks:
		var g := r.grow(0.9)
		if g.has_point(a) or g.has_point(b): continue
		if not _seg_hits(a, b, g): continue
		var dd := a.distance_to(r.get_center())
		if dd < hit_d:
			hit_d = dd
			hit = r
	if hit_d >= 1e9: return b
	var g2 := hit.grow(1.8)
	var g1 := hit.grow(0.9)
	var best := b
	var best_d := 1e9
	for c in [g2.position, Vector2(g2.end.x, g2.position.y), g2.end, Vector2(g2.position.x, g2.end.y)]:
		var cv := c as Vector2
		if _seg_hits(a, cv, g1.grow(-0.05)): continue
		var dd := a.distance_to(cv) + cv.distance_to(b)
		if dd < best_d:
			best_d = dd
			best = cv
	return best

static func _seg_hits(a: Vector2, b: Vector2, r: Rect2) -> bool:
	var t0 := 0.0
	var t1 := 1.0
	var dv := b - a
	var p := [-dv.x, dv.x, -dv.y, dv.y]
	var q := [a.x - r.position.x, r.end.x - a.x, a.y - r.position.y, r.end.y - a.y]
	for i in 4:
		var pi_: float = p[i]
		var qi: float = q[i]
		if absf(pi_) < 1e-9:
			if qi < 0.0: return false
		else:
			var tt := qi / pi_
			if pi_ < 0.0: t0 = maxf(t0, tt)
			else: t1 = minf(t1, tt)
			if t0 > t1: return false
	return true

func _fire(o: Officer, pl: Player, dist: float) -> void:
	var pp := pl.global_position
	if o.aim_kind == "taser":
		o.tase_cd = randf_range(5.0, 7.5)
		Sfx.at("taser", o.global_position + Vector3(0, 1.3, 0), -2.0, randf_range(0.95, 1.05), 40.0)
		o.av.one_shot("pistol_shoot", "sprint")
		var chance := 0.5 if pl.sprint else 0.65
		if dist > 8.0: chance -= 0.15
		if not o.sees: chance = 0.0
		if randf() < chance:
			pl.stun = 2.0
			Sfx.ui("taser", -2.0, 1.1)
			Game.world.hud.flash(Color(0.75, 0.85, 1.0, 0.55))
			Game.world.hud.toast("TASED!", "bad")
	else:
		o.shoot_cd = randf_range(1.1, 1.6)
		Sfx.at("gun_pistol", o.global_position + Vector3(0, 1.4, 0), 2.0, randf_range(0.95, 1.05), 120.0)
		o.av.one_shot("pistol_shoot", "pistol_aim")
		var chance := clampf(0.6 - dist * 0.015, 0.15, 0.6) if o.sees else 0.0
		if pl.sprint: chance *= 0.7
		if pl.in_vehicle: chance *= 0.5
		if randf() < chance:
			Net.act("npcpol", {"k": "hurt", "dmg": randi_range(8, 12)})
		else:
			var miss := pp + Vector3(randf_range(-1.2, 1.2), randf_range(0.2, 1.6), randf_range(-1.2, 1.2))
			Game.world.fx_impact(miss, (o.global_position - miss).normalized(), false)

func _update_cuff(d: float, pl: Player) -> void:
	if phase != "chase":
		cuff = 0.0
		Game.world.hud.cuffing(-1.0)
		return
	var pp := pl.global_position
	var near: Officer = null
	for o in officers:
		var of := o as Officer
		if of.mode != "chase" or of.down > 0.0 or of.stagger > 0.0: continue
		var dd := Vector2(of.global_position.x - pp.x, of.global_position.z - pp.z).length()
		# at a car door they reach in from further away (the driver sits inside the body)
		var reach := 3.0 if pl.in_vehicle else (CUFF_R if cuff <= 0.0 else 1.9)
		if dd < reach: near = of
	if near and pl.in_vehicle:
		var car: Car = pl.in_vehicle
		if car.speed_kmh < 4.0:
			pl.exit_car()             # dragged out of the car
			Game.world.hud.toast("They pulled you out of the car", "bad")
		else:
			near = null
	if near == null or Game.world.indoors:
		cuff = maxf(0.0, cuff - d * 2.0)
		Game.world.hud.cuffing(cuff / CUFF_SECS if cuff > 0.0 else -1.0)
		return
	if cuff <= 0.0: Sfx.at("metalClick", pp + Vector3(0, 1.0, 0), -4.0)
	cuff += d
	pl.slow = 0.3
	Game.world.hud.cuffing(cuff / CUFF_SECS)
	if cuff >= CUFF_SECS:
		cuff = 0.0
		Game.world.hud.cuffing(-1.0)
		Net.act("npcpol", {"k": "caught"}, func(r):
			if r.ok: Sfx.ui("metalLatch", 0.0)
			else: Game.world.reply_toast(r))

## Hands up (hold): arrested on the spot, with a smaller fine and less time than being caught.
func surrender() -> void:
	if phase != "chase" and phase != "wait": return
	var pl: Player = Game.world.player
	pl.channel(1.2, "Hands up", func():
		Net.act("npcpol", {"k": "surrender"}, func(r):
			if r.ok: Sfx.ui("metalLatch", 0.0)
			else: Game.world.reply_toast(r)))

## You hit an officer: it hurts them, stops the cuffing and makes everything worse.
func officer_hurt(o: Officer, from: Vector3, dmg: int) -> void:
	if o.down > 0.0 or o.mode == "aboard": return
	o.hp -= dmg
	cuff = 0.0
	Sfx.at("dropLeather", o.global_position + Vector3(0, 1.3, 0), 0.0, randf_range(0.65, 0.85))
	var t := Time.get_ticks_msec() / 1000.0
	if t - _hit_sent > 4.0:
		_hit_sent = t
		Net.act("npcpol", {"k": "hit"})
	if o.hp <= 0:
		o.down = 22.0
		o.aim = 0.0
		o.set_anim("death")
		o.velocity = Vector3.ZERO
		var standing := 0
		for x in officers: if (x as Officer).down <= 0.0 and (x as Officer).mode != "aboard": standing += 1
		if standing == 0: _call_backup()
		return
	o.stagger = 0.9
	o.aim = 0.0
	o.av.one_shot("knockback" if dmg > 0 else "hit", "sprint")

# ------------------------------------------------------------------------------------------------ network
## Where our officers are, for people nearby (0.2 s).
func _net(d: float) -> void:
	_net_t -= d
	if _net_t > 0.0: return
	_net_t = 0.2
	var rows := []
	for c in cruisers:
		var cr := c as Cruiser
		if not is_instance_valid(cr): continue
		var g := cr.global_position
		rows.append([0, snappedf(g.x, 0.1), snappedf(g.y, 0.01), snappedf(g.z, 0.1), snappedf(cr.global_rotation.y, 0.01), (1 if cr.lights else 0) | (2 if cr.siren.playing else 0)])
	for o in officers:
		var of := o as Officer
		if of.mode == "aboard": continue
		var g := of.global_position
		rows.append([1, snappedf(g.x, 0.1), snappedf(g.y, 0.01), snappedf(g.z, 0.1), snappedf(of.rotation.y, 0.01), int(Player.ANIM_CODES.get(of.anim, 0))])
	Net.send({"t": "npcp", "u": rows.slice(0, 6)})

func _on_msg(m: Dictionary) -> void:
	match str(m.get("t", "")):
		"npcp": _puppet(int(m.id), m.u)
		"left":
			var id := int(m.get("left", m.get("id", 0)))
			if puppets.has(id): _puppet(id, [])

## Someone else's chase, as they report it: cars with lights and sirens, officers running.
func _puppet(id: int, rows: Array) -> void:
	var P: Dictionary = puppets.get(id, {"cars": [], "offs": [], "t": 0})
	P.t = Time.get_ticks_msec()
	var cars := []
	var offs := []
	for r in rows:
		if (r as Array).size() < 6: continue
		if int(r[0]) == 0: cars.append(r)
		else: offs.append(r)
	while (P.cars as Array).size() < cars.size():
		var n := Node3D.new()
		var mi := MeshInstance3D.new()
		mi.mesh = police_mesh()
		n.add_child(mi)
		n.set_meta("siren", _siren_player(n))
		add_child(n)
		n.global_position = Vector3(float(cars[(P.cars as Array).size()][1]), -0.16, float(cars[(P.cars as Array).size()][3]))
		(P.cars as Array).append(n)
	while (P.cars as Array).size() > cars.size(): ((P.cars as Array).pop_back() as Node).queue_free()
	while (P.offs as Array).size() < offs.size():
		var n := Node3D.new()
		var av := Avatar.new(cop_look((P.offs as Array).size() + id), BADGE)
		n.add_child(av)
		n.set_meta("av", av)
		Blob.under(n, Vector2(0.95, 0.95))
		add_child(n)
		n.global_position = Vector3(float(offs[(P.offs as Array).size()][1]), float(offs[(P.offs as Array).size()][2]), float(offs[(P.offs as Array).size()][3]))
		(P.offs as Array).append(n)
	while (P.offs as Array).size() > offs.size(): ((P.offs as Array).pop_back() as Node).queue_free()
	for i in cars.size():
		var n: Node3D = P.cars[i]
		var r: Array = cars[i]
		n.set_meta("to", Vector3(float(r[1]), -0.16, float(r[3])))
		n.set_meta("yaw", float(r[4]))
		var sp: AudioStreamPlayer3D = n.get_meta("siren")
		var siren_on := int(r[5]) & 2 != 0
		if siren_on and not sp.playing: sp.play()
		elif not siren_on and sp.playing: sp.stop()
	for i in offs.size():
		var n: Node3D = P.offs[i]
		var r: Array = offs[i]
		n.set_meta("to", Vector3(float(r[1]), float(r[2]), float(r[3])))
		n.set_meta("yaw", float(r[4]))
		(n.get_meta("av") as Avatar).play(str(_names.get(int(r[5]), "idle")))
	if cars.is_empty() and offs.is_empty(): puppets.erase(id)
	else: puppets[id] = P

func _update_puppets(d: float) -> void:
	if puppets.is_empty(): return
	var now := Time.get_ticks_msec()
	for id in puppets.keys():
		var P: Dictionary = puppets[id]
		if now - int(P.t) > 3000:
			_puppet(int(id), [])
			continue
		for n in (P.cars as Array) + (P.offs as Array):
			var nd := n as Node3D
			if not nd.has_meta("to"): continue
			nd.global_position = nd.global_position.lerp(nd.get_meta("to"), minf(1.0, d * 8.0))
			nd.rotation.y = lerp_angle(nd.rotation.y, float(nd.get_meta("yaw")), minf(1.0, d * 8.0))
