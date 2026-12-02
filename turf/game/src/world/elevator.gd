class_name Elevator
extends Node3D
## Elevator on one floor of an apartment building. Choosing a floor rides the car (fade, sound) and
## puts the player at the same spot on that floor.

var b: Dictionary
var level := 0

func setup(bd: Dictionary, i: int) -> void:
	b = bd
	level = i
	var model := Props.instance("elevator")
	model.position = Vector3(0, 0, -1.08)
	add_child(model)
	var body := StaticBody3D.new()
	var cs := CollisionShape3D.new()
	var bs := BoxShape3D.new()
	bs.size = Vector3(1.6, 2.4, 0.3)
	cs.shape = bs
	cs.position = Vector3(0, 1.2, -1.0)
	body.add_child(cs)
	add_child(body)
	var lbl := Label3D.new()
	lbl.text = "%s" % ("L" if level == 0 else str(level))
	lbl.font_size = 48
	lbl.pixel_size = 0.004
	lbl.modulate = Color(1, 0.6, 0.2)
	lbl.position = Vector3(0, 2.32, -0.96)
	lbl.font = load("res://assets/fonts/BarlowCondensed-SemiBold.ttf")
	add_child(lbl)
	Usable.attach(body, "Elevator", "Floor %s" % ("Lobby" if level == 0 else str(level)), func(): Game.world.hud.open_elevator(self))

func floors() -> Array:
	var out := []
	for i in b.levels.size():
		out.append({"i": i, "name": b.levels[i].name})
	return out

func ride(to: int) -> void:
	if to == level: return
	Sfx.ui("elevator_ding", -4.0)
	var w = Game.world
	await w.hud.fade(true)
	var root: Node3D = w.interiors.active[b.id]
	var local := root.to_local(global_position) + Vector3(0, 0, 1.0)
	local.y = float(b.levels[to].y) + 0.1
	w.player.teleport(root.to_global(local), w.player.yaw)
	await get_tree().create_timer(0.35).timeout
	Sfx.ui("elevator_ding", -6.0, 1.1)
	w.hud.fade(false)
