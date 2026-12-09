extends Node3D
## Som 3D: o mesmo som perto, longe e atrás de uma parede. Verifica o modelo de distância, o abafar ao longe
## e o abafar atrás de paredes. Uso: godot --headless --path . -- --dev=sfx3d
var fails := 0
func _ok(c: bool, m: String) -> void:
	print(("OK    " if c else "FALHA ") + m)
	if not c: fails += 1
func _ready() -> void:
	var cam := Camera3D.new(); add_child(cam); cam.current = true
	# sítio aberto e uma parede: procura no mapa um raio livre e um bloqueado a partir do mesmo ponto
	var o := Vector3.ZERO; var free_dir := Vector3.ZERO; var wall_dir := Vector3.ZERO
	var b: Array = Data.map.meta.bounds
	for gx in range(int(b[0]) + 4, int(b[2]) - 4, 3):
		for gz in range(int(b[1]) + 4, int(b[3]) - 4, 3):
			var p := Vector3(gx, 1.6, gz)
			if Data.world.blocked(p.x, 0.01, p.z, 0.4, 1.8): continue
			for dv in [Vector3.RIGHT, Vector3.LEFT, Vector3.FORWARD, Vector3.BACK]:
				var h: float = Data.world.ray(p.x, p.y, p.z, dv.x, dv.y, dv.z, 25.0)
				if h == INF or h > 25.0: free_dir = dv
				elif h < 6.0: wall_dir = dv
			if free_dir != Vector3.ZERO and wall_dir != Vector3.ZERO: o = p; break
			free_dir = Vector3.ZERO; wall_dir = Vector3.ZERO
		if o != Vector3.ZERO: break
	_ok(o != Vector3.ZERO, "encontrou um sítio com caminho livre e uma parede")
	cam.global_position = o
	await get_tree().process_frame
	_ok(not Sfx.occluded(self, o + free_dir * 20.0), "som a 20 m sem parede: não abafado")
	_ok(Sfx.occluded(self, o + wall_dir * 10.0), "som atrás da parede: abafado")
	Sfx.play_at(self, o + free_dir * 3.0, "shot_vanguard", 0.0, 140.0)
	var p3: AudioStreamPlayer3D = Sfx._pool3[Sfx._pool3.size() - 1]
	_ok(p3.attenuation_model == AudioStreamPlayer3D.ATTENUATION_INVERSE_SQUARE_DISTANCE, "cai com a distância (inverso do quadrado)")
	_ok(p3.attenuation_filter_db < 0.0 and p3.panning_strength > 0.0, "ao longe fica abafado e tem direção")
	_ok(p3.attenuation_filter_cutoff_hz > 5000.0, "perto e à vista: som limpo")
	Sfx.play_at(self, o + wall_dir * 10.0, "shot_vanguard", 0.0, 140.0)
	var p4: AudioStreamPlayer3D = Sfx._pool3[Sfx._pool3.size() - 1]
	print("p3 ", p3.volume_db, " ", p3.attenuation_filter_cutoff_hz, " p4 ", p4.volume_db, " ", p4.attenuation_filter_cutoff_hz, " same=", p3 == p4)
	_ok(p4.attenuation_filter_cutoff_hz < 2000.0 and p4.volume_db < p3.volume_db, "atrás da parede: mais baixo e abafado")
	print("SOM3D OK" if fails == 0 else "SOM3D: %d falhas" % fails)
	get_tree().quit(0 if fails == 0 else 1)
