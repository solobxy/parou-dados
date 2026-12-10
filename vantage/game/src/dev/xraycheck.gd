extends Node
## Silhueta dos colegas através das paredes: um colega perto e à vista (de frente, arma à frente do peito) não pode ter
## manchas verde-água; um colega atrás da caixa de madeira tem de aparecer em silhueta. Grava /tmp/xray_view.png
## (os dois) e /tmp/xray_close.png (grande plano do colega à vista).
## Uso: xvfb-run -a godot --path . --rendering-method mobile --resolution 1280x720 -- --dev=xraycheck --dev-timeout=300
var mv: MatchView

func _st(pos: Vector3, yaw: float) -> Array:
	return [0, pos, yaw, 0.0, 0.0, 1 | 2, Data.weapon_by_key["vanguard"].id, 100, 50]

func _ready() -> void:
	Settings.set_v("ally_xray", true)
	var sp := Vector3(44.77, 0, 12.54)
	var yaw := 1.3251
	mv = MatchView.new()
	mv.setup({"you": 1, "team": 0, "atk": 0, "phase": "live", "phase_end": 999999, "round": 4, "score": [2, 1], "tick": 0, "seed": 7,
		"players": [{"pid": 1, "name": "Dinis", "team": 0, "agent": "kairo"}, {"pid": 3, "name": "Lia", "team": 0, "agent": "sola"},
			{"pid": 4, "name": "Vex", "team": 0, "agent": "hemlock"}]})
	add_child(mv)
	await get_tree().process_frame
	mv.started = true
	mv.alive = true
	mv.cur_pos = sp; mv.prev_pos = sp
	mv.st.x = sp.x; mv.st.y = sp.y; mv.st.z = sp.z; mv.st.ground = true
	mv.st.inv = PackedInt32Array([Data.weapon_by_key["vanguard"].id, 1, 0]); mv.st.slot = 0
	mv.yaw = yaw; mv.pitch = -0.08
	var fwd := Vector3(-sin(yaw), 0, -cos(yaw))
	var rt := Vector3(cos(yaw), 0, -sin(yaw))
	var near := sp + fwd * 2.4 + rt * 0.9
	var hidden := sp + fwd * 6.0
	for pid in [3, 4]: mv._make_remote(pid)
	mv.rbuf[3] = [_st(near, yaw + PI + 0.3)]
	mv.rbuf[4] = [_st(hidden, yaw + PI)]
	for pid in mv.rbuf: mv.rbuf[pid][0][0] = int(mv.server_tick_now())
	mv.hud.buy.close()
	mv.hud.touch.autoplay = false
	await get_tree().create_timer(2.5).timeout
	await RenderingServer.frame_post_draw
	var img := get_viewport().get_texture().get_image()
	img.save_png("/tmp/xray_view.png")
	var r3: RemotePlayer = mv.remotes[3]
	var r4: RemotePlayer = mv.remotes[4]
	print("XRAY near_on=%s hidden_on=%s" % [r3._xr_on, r4._xr_on])
	var sp3 := mv.cam.unproject_position(r3.global_position + Vector3(0, 1.2, 0))
	var rc := Rect2i(int(sp3.x) - 220, int(sp3.y) - 260, 440, 520)
	rc.position.x = clampi(rc.position.x, 0, img.get_width() - 440); rc.position.y = clampi(rc.position.y, 0, img.get_height() - 520)
	img.get_region(rc).save_png("/tmp/xray_close.png")
	# só o shader (sem a linha de vista): a silhueta forçada no colega à vista também não pode pintar o corpo dele
	var ok_los: bool = not r3._xr_on and r4._xr_on
	for mi in r3.av.find_children("*", "MeshInstance3D", true, false): (mi as MeshInstance3D).material_overlay = RemotePlayer.xray_mat()
	r3._xr_t = 1   # a linha de vista só volta a correr daqui a uns frames
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().get_region(rc).save_png("/tmp/xray_close_shader.png")
	print("XRAYCHECK %s" % ("OK" if ok_los else "FAIL"))
	get_tree().quit()
