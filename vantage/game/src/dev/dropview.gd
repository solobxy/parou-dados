extends Node3D
## Armas no chão (DropsView) vistas de cima e de perto, no mapa, para ver tamanho, pose e brilho. Grava /tmp/dropview.png
func _ready() -> void:
	var lv := Level.new(); add_child(lv); lv.build(Data.map, 1)
	var sp: Array = Data.map.meta.spawns.atk[0]
	var base := Vector3(float(sp[0]), float(sp[1]), float(sp[2]))
	var dv := DropsView.new(); add_child(dv)
	var l := []
	var ks := ["vanguard", "verdict", "longbow", "hornet", "gavel", "titan"]
	for i in ks.size():
		l.append([i + 1, int(Data.weapon_by_key[ks[i]].id), base.x + (i % 3 - 1) * 1.1, base.y, base.z - 2.0 - (i / 3) * 1.2, i * 0.7])
	dv.set_list(l)
	var cam := Camera3D.new(); cam.fov = 70; add_child(cam); cam.current = true
	cam.position = base + Vector3(0, 1.62, 0.6); cam.look_at(base + Vector3(0, 0, -2.6), Vector3.UP)
	await get_tree().create_timer(1.5).timeout
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png("/tmp/dropview.png")
	print("DROPVIEW OK")
	get_tree().quit()
