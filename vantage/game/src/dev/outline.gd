extends Node3D
## Inimigos com contorno à altura dos olhos, a 6, 14 e 28 m (vermelho), mais um colega sem contorno.
func _ready() -> void:
	var lv := Level.new(); add_child(lv); lv.build(Data.map, 1)
	var cam := Camera3D.new(); cam.fov = 103; cam.keep_aspect = Camera3D.KEEP_WIDTH
	add_child(cam); cam.current = true
	var o := Vector3(44.8, 1.62, 12.5)
	var tgt := Vector3(20, 1.5, 6)
	cam.position = o; cam.look_at(tgt, Vector3.UP)
	var fw := (tgt - o); fw.y = 0; fw = fw.normalized()
	var rt := fw.cross(Vector3.UP)
	var looks := [Data.agent_by_key["kairo"].look, Data.agent_by_key["sola"].look, Data.agent_by_key["kovac"].look, Data.agent_by_key["kairo"].look]
	var base := Vector3(o.x, 0, o.z)
	var spots := [base + fw * 6.0 - rt * 1.2, base + fw * 13.0 + rt * 2.0, base + fw * 22.0 - rt * 0.5, base + fw * 9.0 + rt * 3.5]
	for i in 4:
		var rp := RemotePlayer.new()
		add_child(rp)
		rp.setup(i + 1, 1 if i < 3 else 0, i == 3, looks[i], "P%d" % i, {})
		rp.set_weapon("vanguard")
		rp.apply(spots[i], PI / 2.0, 0.0, 0.0, 1 | 2, int(Data.weapon_by_key["vanguard"].id), 0.016)
	await get_tree().create_timer(1.0).timeout
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png("/home/claude/shots/outline.png")
	print("OUTLINE FIM")
	get_tree().quit()
