class_name Usable
extends Node3D
## Generic interactable: a prompt and a callback. Attach to (or under) a collider; the collider's
## "interact" meta points here.

var text := "Use"
var sub := ""
var on_use: Callable
var icon := ""

static func attach(body: Node, t: String, s: String, cb: Callable, ic := "") -> Usable:
	var u := Usable.new()
	u.text = t
	u.sub = s
	u.on_use = cb
	u.icon = ic
	body.add_child(u)
	body.set_meta("interact", u)
	u.add_to_group("interact")
	return u

func prompt() -> Dictionary:
	return {"text": text, "sub": sub, "icon": icon}

func use(_a := "") -> void:
	if on_use.is_valid(): on_use.call()
