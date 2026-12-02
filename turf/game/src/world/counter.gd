class_name Counter
extends Node3D
## Staffed spot inside a building: shop clerk, bank teller, locker terminal, police desk, job board.

var b: Dictionary
var kind := ""
var clerk: Avatar

const CLERK_SKINS := {"bank": "criminalMaleA", "police": "survivorMaleB", "casino": "criminalMaleA", "clothing": "skaterFemaleA",
	"food": "humanFemaleA", "market": "skaterMaleA", "hardware": "survivorMaleB", "electronics": "skaterMaleA",
	"growshop": "survivorFemaleA", "pawn": "criminalMaleA", "cars": "humanMaleA", "jobs": "humanFemaleA", "bar": "humanMaleA",
	"lockup": "survivorMaleB", "hospital": "humanFemaleA"}

func setup(bd: Dictionary, k: String) -> void:
	b = bd
	kind = k
	var shop: String = b.get("extra", {}).get("shop", "")
	if k == "clerk" or k == "bank" or k == "duty" or k == "jobs":
		clerk = Avatar.new(CLERK_SKINS.get(shop, "humanMaleA"))
		add_child(clerk)
		clerk.rotation.y = PI      # face the customer (+z is the shop floor)
		clerk.play("idle" if shop != "bar" else "fold_arms")
	var body := StaticBody3D.new()
	var cs := CollisionShape3D.new()
	var bs := BoxShape3D.new()
	bs.size = Vector3(1.6, 1.9, 0.9)
	cs.shape = bs
	cs.position = Vector3(0, 0.95, 0)
	body.add_child(cs)
	body.collision_layer = 2       # interaction only, doesn't block walking
	add_child(body)
	var label := "Shop"
	var sub: String = b.get("name", "")
	match k:
		"stash": label = "Open locker"; sub = "Items stored here are safe"
		"bank": label = "Bank"; sub = "Deposit cash — banked money is safe"
		"duty": label = "Police desk"; sub = "Go on or off duty"
		"jobs": label = "Job board"; sub = "Work for the city"
		_:
			match shop:
				"casino": label = "Cashier"
				"cars": label = "Showroom"
				"bar": label = "Bar"
				"police": label = "Police desk"
				"hospital": label = "Reception"
	Usable.attach(body, label, sub, _use)

func _use() -> void:
	var shop: String = b.get("extra", {}).get("shop", "")
	var hud = Game.world.hud
	if clerk: clerk.one_shot("talk", "idle")
	match kind:
		"stash": hud.open_panel("locker")
		"bank": hud.open_panel("bank")
		"duty": hud.open_panel("police")
		"jobs": hud.open_panel("jobs")
		_:
			match shop:
				"police": hud.open_panel("police")
				"jobs": hud.open_panel("jobs")
				"cars": hud.open_panel("cars")
				"clothing": hud.open_panel("clothing")
				"pawn": hud.open_panel("pawn")
				"casino": hud.open_panel("cashier")
				"bank": hud.open_panel("bank")
				"lockup": hud.open_panel("locker")
				"hospital": hud.toast("You're fine. Come back if you get hurt.", "info")
				_: hud.open_shop(shop, b.get("name", "Shop"))
