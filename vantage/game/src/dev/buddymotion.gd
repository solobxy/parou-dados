extends Node3D
## Gun buddy na 1.ª pessoa ao longo do tempo: 4 fases de 2 s (parado, a andar, a virar, a disparar) com a câmara e a arma
## a mexer como em jogo. Mede, por fase, o ângulo máximo à vertical, a velocidade angular média e o «tremer» (mudança
## média do ângulo de frame para frame) e grava uma folha com 8 recortes por fase à volta da buddy (/tmp/buddymotion.png).
## Uso: xvfb-run -a godot --path . --rendering-method mobile --resolution 1280x720 -- --dev=buddymotion [--bm=vanguard:honey_jar]
var GUN := "vanguard"
var BID := "honey_jar"
const PHASE_S := 2.0
const PER := 8
const CW := 320
const CH := 260
var OFF := Vector2i(-204, -110)   # o viewmodel desenha-se com FOV próprio: o ponto projetado não cai na buddy

func _ready() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--bmoff="): OFF = Vector2i(int(a.substr(8).get_slice(",", 0)), int(a.substr(8).get_slice(",", 1)))
		if a.begins_with("--bm="):
			GUN = a.substr(5).get_slice(":", 0); BID = a.substr(5).get_slice(":", 1)
	var lv := Level.new(); add_child(lv); lv.build(Data.map, 1)
	var cam := Camera3D.new(); cam.fov = 80; cam.keep_aspect = Camera3D.KEEP_WIDTH; cam.near = 0.02
	add_child(cam); cam.current = true
	cam.position = Vector3(44.8, 1.62, 12.5); cam.look_at(Vector3(20, 1.5, 6), Vector3.UP)
	var base := cam.transform
	var arms := ViewArms.new({})
	cam.add_child(arms)
	arms.key = GUN
	var t0 := Time.get_ticks_msec()
	while (arms.shown != GUN or arms.item == null) and Time.get_ticks_msec() - t0 < 20000: await get_tree().process_frame
	var b := GunBuddy.attach(arms.item, BID, true)
	for i in 40: await get_tree().process_frame
	var sheet := Image.create(CW * PER, CH * 4, false, Image.FORMAT_RGB8)
	var names := ["rest", "walk", "turn", "shoot"]
	var all_ok := true
	for ph in 4:
		cam.transform = base
		arms.hv = 0.0
		var t := 0.0
		var prev_ang := -1.0
		var jit := 0.0; var nj := 0
		var max_ang := 0.0; var sum_w := 0.0; var nf := 0
		var next_shot := 0.0
		var shot_i := 0
		var fire_t := 0.0
		var cap_at := PHASE_S / PER * 0.5
		while t < PHASE_S:
			var d := get_process_delta_time()
			if d <= 0.0: d = 1.0 / 60.0
			t += d
			match ph:
				1:   # a andar em frente a 5,4 m/s (o balanço da arma vem do hv)
					arms.hv = 5.4
					cam.position += -cam.global_basis.z * 5.4 * d
				2:   # a virar para um lado e para o outro (~170°/s, como um flick lento)
					var w := 3.0 * signf(sin(t * PI / 0.7))
					cam.rotate_y(w * d)
					arms.look_delta(Vector2(-w * d, 0))
				3:   # rajada: um tiro a cada 0,1 s (coice da arma), parada de 0,5 s ao meio
					fire_t += d
					if fire_t >= next_shot and not (t > 0.8 and t < 1.3):
						arms.recoil(0.7); next_shot = fire_t + 0.1
			await get_tree().process_frame
			nf += 1
			max_ang = maxf(max_ang, b.dbg_ang)
			sum_w += b.dbg_w
			if prev_ang >= 0.0: jit += absf(b.dbg_ang - prev_ang); nj += 1
			prev_ang = b.dbg_ang
			if t >= cap_at and shot_i < PER:
				cap_at += PHASE_S / PER
				await RenderingServer.frame_post_draw
				var img := get_viewport().get_texture().get_image()
				img.convert(Image.FORMAT_RGB8)
				var sp := cam.unproject_position(b.global_position)
				if shot_i == 0 and ph == 0: print("BM proj=%s" % sp)
				if ph == 0 and shot_i == 0: img.save_png("/tmp/buddymotion_full.png")
				var r := Rect2i(int(sp.x) - CW / 2 + OFF.x, int(sp.y) - 70 + OFF.y, CW, CH)
				r.position.x = clampi(r.position.x, 0, img.get_width() - CW)
				r.position.y = clampi(r.position.y, 0, img.get_height() - CH)
				sheet.blit_rect(img, r, Vector2i(shot_i * CW, ph * CH))
				shot_i += 1
		var mw := sum_w / maxf(1.0, nf)
		var mj := rad_to_deg(jit / maxf(1.0, nj))
		print("BM %s frames=%d max_ang=%.1f° mean_w=%.2f rad/s jitter=%.2f°/frame" % [names[ph], nf, rad_to_deg(max_ang), mw, mj])
		# parado: tem de pender quieta; nas outras fases nunca passa dos limites nem treme
		if ph == 0 and (rad_to_deg(max_ang) > 25.0 or mj > 0.5): all_ok = false
		if rad_to_deg(max_ang) > rad_to_deg(GunBuddy.MAXA) + 25.0 or mj > 6.0: all_ok = false
	sheet.save_png("/tmp/buddymotion.png")
	print("BUDDYMOTION %s" % ("OK" if all_ok else "FAIL"))
	get_tree().quit()
