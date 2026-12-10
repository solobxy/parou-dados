extends Node3D
## Gun buddy na arma dos outros (3.ª pessoa): um agente com a Vandal e a buddy, câmara ao lado esquerdo.
## Grava /tmp/remotebuddy.png. Uso: xvfb-run -a godot --path . --rendering-method mobile --resolution 1280x720 -- --dev=remotebuddy
func _ready() -> void:
	var lv := Level.new(); add_child(lv); lv.build(Data.map, 1)
	var rp := RemotePlayer.new()
	add_child(rp)
	var ag: Dictionary = Data.agent_by_key["kairo"]
	rp.setup(2, 1, false, ag.look, "Rook", {}, {})
	rp.buddies = {"vanguard": "temple_bell"}
	rp.position = Vector3(44.0, 0.0, 12.0)
	var wid := int(Data.weapon_by_key["vanguard"].id)
	for i in 40:
		rp.apply(rp.position, 0.0, 0.0, 0.0, 1, wid, 1.0 / 60.0)
		await get_tree().process_frame
	var cam := Camera3D.new(); cam.fov = 40
	add_child(cam); cam.current = true
	var b: Node3D = rp.gun.find_child("buddy", true, false) if rp.gun else null
	var at := b.global_position if b else rp.position + Vector3(0, 1.3, 0)
	cam.position = at + Vector3(-1.1, 0.25, -0.35); cam.look_at(at + Vector3(0, -0.1, 0), Vector3.UP)
	for i in 30: await get_tree().process_frame
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png("/tmp/remotebuddy.png")
	print("REMOTEBUDDY ", b != null, " at=", at)
	get_tree().quit()
