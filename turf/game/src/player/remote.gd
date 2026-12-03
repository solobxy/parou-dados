class_name RemotePlayer
extends Node3D
## Another player: interpolated position, animation from the server snapshot, name tag, police/wanted
## marker, held item and hit box.

var id := 0
var pname := ""
var crew := ""          # crew id (tag shown before the name)
var av: Avatar
var tag: Label3D
var mark: Label3D
var body: StaticBody3D
var _from := Vector3.ZERO
var _to := Vector3.ZERO
var _yaw_to := 0.0
var _t := 1.0
var flags := 0
var veh: Node3D
var anim_names := {}

func setup(i: int, n: String, look: Dictionary) -> void:
	id = i
	pname = n
	for k in Player.ANIM_CODES: anim_names[Player.ANIM_CODES[k]] = k
	av = Avatar.new(look)
	add_child(av)
	Blob.under(self, Vector2(0.95, 0.95))
	av.rotation.y = PI
	av.play("idle")
	body = StaticBody3D.new()
	body.collision_layer = 16
	body.collision_mask = 0
	body.set_meta("remote", id)
	body.set_meta("interact", self)
	var cs := CollisionShape3D.new()
	var cap := CapsuleShape3D.new()
	cap.radius = 0.32
	cap.height = 1.8
	cs.shape = cap
	cs.position.y = 0.9
	body.add_child(cs)
	add_child(body)
	var f: Font = load("res://assets/fonts/BarlowCondensed-SemiBold.ttf")
	tag = Label3D.new()
	tag.text = n
	tag.font = f
	tag.font_size = 40
	tag.pixel_size = 0.0045
	tag.outline_size = 10
	tag.outline_modulate = Color(0, 0, 0, 0.7)
	tag.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	tag.fixed_size = false
	tag.position.y = 2.05
	tag.no_depth_test = false
	tag.visible = bool(Game.settings.get("names", true))
	add_child(tag)
	mark = Label3D.new()
	mark.font = f
	mark.font_size = 34
	mark.pixel_size = 0.0045
	mark.outline_size = 10
	mark.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	mark.position.y = 2.28
	add_child(mark)

func prompt() -> Dictionary:
	var wanted := flags & 2 != 0
	if Game.me.get("duty", false) and wanted:
		return {"text": "Arrest", "sub": "%s is wanted" % pname, "warn": true}
	var sub := "Police officer" if flags & 1 else ("Wanted" if wanted else "")
	if crew != "": sub = (Game.gangs.get(crew, {}).get("name", "") + (" · " + sub if sub != "" else ""))
	var g = Game.me.get("gang")
	if crew == "" and g is Dictionary and str(g.get("rank", "")) in ["boss", "lt"]:
		return {"text": pname, "sub": sub, "actions": ["invite"]}
	return {"text": pname, "sub": sub}

func use(_a := "") -> void:
	if _a == "invite":
		Net.act("gang_invite", {"id": id}, func(r):
			if r.ok: Game.world.hud.toast("Invite sent to %s" % pname, "good")
			else: Game.world.reply_toast(r))
		return
	if Game.me.get("duty", false) and flags & 2:
		Net.act("arrest", {"id": id}, func(r):
			if r.ok:
				Sfx.ui("metalLatch", 0.0)
				Game.world.hud.banner("ARRESTED", pname, "handcuffs")
			else: Game.world.reply_toast(r))

func set_look(look: Dictionary) -> void:
	av.set_look(look)

func snap(row: Array) -> void:
	var p := Vector3(row[1], row[2], row[3])
	if _t >= 1.0 and global_position.distance_to(p) > 12.0:
		global_position = p
	_from = global_position
	_to = p
	_yaw_to = row[4]
	_t = 0.0
	var a: String = anim_names.get(int(row[5]), "idle")
	flags = int(row[6])
	av.play(a)
	av.hold(str(row[7]))
	var duty := flags & 1 != 0
	var wanted := flags & 2 != 0
	var gid := str(row[9]) if row.size() > 9 and row[9] != null else ""
	if gid != crew:
		crew = gid
		tag.text = ("[%s] %s" % [Game.crew_tag(gid), pname]) if gid != "" and Game.crew_tag(gid) != "" else pname
		if gid != "": av.set_crew_color(Game.crew_col(gid))
	tag.modulate = Color(0.55, 0.78, 1.0) if duty else (Game.crew_col(crew).lerp(Color.WHITE, 0.35) if crew != "" else Color.WHITE)
	if wanted:
		mark.text = "WANTED"
		mark.modulate = Color(1, 0.3, 0.25)
	elif duty:
		mark.text = "POLICE"
		mark.modulate = Color(0.45, 0.7, 1.0)
	else:
		mark.text = ""
	Game.world.remote_vehicle(self, row[8] if row.size() > 8 else null)

func _process(d: float) -> void:
	_t = minf(1.0, _t + d * 10.0)
	global_position = _from.lerp(_to, _t)
	rotation.y = lerp_angle(rotation.y, _yaw_to, minf(1.0, d * 12.0))
	var cam := get_viewport().get_camera_3d()
	if cam:
		var dist := cam.global_position.distance_to(global_position)
		tag.visible = dist < 35.0 and veh == null
		mark.visible = tag.visible or (mark.text == "WANTED" and Game.me.get("duty", false) and dist < 120.0)

func show_name(on: bool) -> void:
	if tag: tag.visible = on
