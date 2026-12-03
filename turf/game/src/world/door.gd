class_name Door
extends Node3D
## A hinged door (kit Door_* leaf). Opening is sent to the server, which broadcasts it to everyone.
## Unit doors ("d_uXXX") are locked for everyone but the claim owner (and break-ins / police raids).

const OPEN_DEG := -100.0
var id := ""
var unit := ""
var kind := "wood"
var width := 1.1
var is_open := false
var leaf: AnimatableBody3D
var _tw: Tween

func setup(did: String, uid: String, k: String, w := 1.1) -> void:
	id = did
	unit = uid
	kind = k
	width = w
	add_to_group("doors")
	add_to_group("interact")
	leaf = AnimatableBody3D.new()
	leaf.sync_to_physics = false
	add_child(leaf)
	var model_name := "Door_1" if k == "unit" else ("Door_2" if k == "shop" else "Door_3")
	var tint := _street_colour(did) if uid == "" and k != "unit" else Color(0, 0, 0, 0)
	for mm in Kit.piece(model_name):
		var mi := MeshInstance3D.new()
		mi.mesh = mm[0]
		if tint.a > 0.0:
			for si in (mm[0] as Mesh).get_surface_count():
				var sm := (mm[0] as Mesh).surface_get_material(si)
				if sm and sm.resource_name == "MI_Trim_MetalConcrete": mi.set_surface_override_material(si, _paint(tint))
		# kit leaf spans x in [-1, 0]: hinge at its x=-1 edge -> shift right by 1, scale to the opening
		mi.transform = Transform3D(Basis().scaled(Vector3(w, 1.0, 1.0)), Vector3(w, 0, 0)) * mm[1]
		leaf.add_child(mi)
	var cs := CollisionShape3D.new()
	var bs := BoxShape3D.new()
	bs.size = Vector3(w, 2.2, 0.08)
	cs.shape = bs
	cs.position = Vector3(w / 2.0, 1.1, 0)
	leaf.add_child(cs)
	leaf.set_meta("interact", self)
	if Game.city: is_open = Game.world.door_state.get(id, false) if Game.world else false
	leaf.rotation.y = deg_to_rad(OPEN_DEG) if is_open else 0.0

## Front doors in their own colour (red, green, navy, black, yellow, teal, white) or plain.
const COLOURS := ["#8e2a2a", "#24513a", "#23395b", "#1c1c1e", "#c9962a", "#2a6e6c", "#e4e0d6", "#5a3a5e"]
static var _mats := {}
static func _street_colour(did: String) -> Color:
	var rg := RandomNumberGenerator.new()
	rg.seed = hash(did) * 2654435761 + 5
	if rg.randf() < 0.35: return Color(0, 0, 0, 0)
	return Color.html(COLOURS[rg.randi() % COLOURS.size()])

static func _paint(c: Color) -> StandardMaterial3D:
	var k := c.to_html()
	if not _mats.has(k):
		var m := StandardMaterial3D.new()
		m.albedo_color = c
		m.roughness = 0.45
		m.metallic_specular = 0.6
		_mats[k] = m
	return _mats[k]

func set_open(o: bool, sound := true) -> void:
	if o == is_open: return
	is_open = o
	if _tw: _tw.kill()
	_tw = create_tween()
	_tw.tween_property(leaf, "rotation:y", deg_to_rad(OPEN_DEG) if o else 0.0, 0.45).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	if sound: Sfx.at("doorOpen_1" if o else "doorClose_2", global_position + global_basis * Vector3(width / 2, 1.2, 0), -4.0, randf_range(0.95, 1.05), 18.0)

func locked_for_me() -> bool:
	if unit == "" or not Game.claims.has(unit): return false
	var c: Dictionary = Game.claims[unit]
	if int(c.get("id", 0)) == Game.my_id: return false
	return int(c.get("open", 0)) <= 0

## Interaction prompt for the player HUD.
func prompt() -> Dictionary:
	if unit != "":
		var u: Dictionary = Game.unit(unit)
		var claimed := Game.claims.has(unit)
		if claimed and locked_for_me():
			return {"text": "Locked · %s" % Game.claims[unit].n, "sub": "Claimed — hold to pick the lock" if Game.inv_count("lockpick") > 0 or Game.inv_count("crowbar") > 0 else "Claimed by another player", "locked": true}
		var t := "Close" if is_open else "Open"
		if not claimed:
			return {"text": t, "sub": "%s · %s m² · Claim %s" % [u.get("label", ""), u.get("area", 0), Game.money(u.get("price", 0))], "alt": "Claim"}
		return {"text": t, "sub": "Your place" if Game.claim_owner_is_me(unit) else "Unlocked"}
	return {"text": "Close" if is_open else "Open", "sub": ""}

func use() -> void:
	if locked_for_me():
		Sfx.at("metalLatch", global_position + Vector3(0, 1, 0), -6.0)
		Game.world.hud.toast("Locked", "bad")
		return
	var want := not is_open
	set_open(want)
	Net.act("door", {"d": id, "o": 1 if want else 0}, func(r):
		if not r.ok:
			set_open(not want, false)
			Game.world.hud.toast(r.get("e", "Locked"), "bad"))
