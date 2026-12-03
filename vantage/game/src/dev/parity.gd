extends SceneTree
## Compara a simulação GDScript com a do servidor (tools/parity_gen.mjs -> /tmp/parity.json).

static func hx(h: String) -> float:
	return h.hex_decode().decode_double(0)

func _initialize() -> void:
	var data = load("res://src/core/data.gd").new()
	var cases = JSON.parse_string(FileAccess.get_file_as_string("/tmp/parity.json"))
	var bad := 0
	var total := 0
	var maxe := 0.0
	for c in cases:
		var st := Sim.State.new()
		st.x = c.start[0]; st.z = c.start[1]; st.ground = true
		var inv: Array = c.start[2]
		st.inv = PackedInt32Array([int(inv[0]), int(inv[1]), int(inv[2])]); st.slot = 0
		st.ammo = PackedInt32Array([int(data.weapons[inv[0]].mag), int(data.weapons[inv[1]].mag), 0])
		st.res = PackedInt32Array([int(data.weapons[inv[0]].reserve), int(data.weapons[inv[1]].reserve), 0])
		st.mv_btn = PackedInt32Array([Sim.AB2, Sim.AB3]); st.mv_kind = PackedInt32Array([Sim.MV_UPDRAFT, Sim.MV_DASH]); st.mv_n = PackedInt32Array([40, 40])
		var ctx := Sim.Ctx.new()
		ctx.world = SimWorld.new(JSON.parse_string(FileAccess.get_file_as_string("res://data/map_verge.json"))); ctx.cfg = data.cfg; ctx.weapons = data.weapons; ctx.seed = 987654321; ctx.pid = 3
		var k := 0
		for e in c.seq:
			var q = e.q
			var inp := Sim.Cmd.new()
			inp.mx = int(q.qmx) / 127.0; inp.mz = int(q.qmz) / 127.0
			inp.yaw = int(q.qyaw) / 65536.0 * TAU; inp.pitch = int(q.qpitch) / 32767.0 * (PI / 2.0)
			inp.btn = int(q.btn); inp.slot = int(q.slot)
			st.slow_t = int(q.slowT); st.slow_mul = float(q.slowMul); st.conc_t = int(q.concT)
			ctx.events = []
			Sim.step(st, inp, ctx)
			var s: Array = []
			for h in e.s: s.append(hx(h))
			var got := [st.x, st.y, st.z, st.vx, st.vy, st.vz, st.slot, st.ammo[0], st.ammo[1], st.res[0], st.fire_t, st.spray, st.shots, st.duck, 1 if st.ground else 0, 1 if st.crouch else 0, st.zoom, st.burst, st.spin, st.dash_t, st.mv_n[0], st.mv_n[1], st.dash_x, st.dash_z]
			total += 1
			var err := 0.0
			for i in s.size(): err = maxf(err, absf(float(s[i]) - float(got[i])))
			var ev_ok: bool = ctx.events.size() == e.ev.size()
			if ev_ok:
				for j in e.ev.size():
					var dirs: Array = ctx.events[j].dirs
					for p in dirs.size():
						var v: Vector3 = dirs[p]
						var ex: Array = e.ev[j][p]
						# os tiros guardam Vector3 (float32): compara com essa precisão
						if absf(v.x - hx(ex[0])) > 1e-6 or absf(v.y - hx(ex[1])) > 1e-6 or absf(v.z - hx(ex[2])) > 1e-6: ev_ok = false
			maxe = maxf(maxe, err)
			if err > 0.0 or not ev_ok:
				bad += 1
				if bad <= 5: print("diferença no passo ", k, " erro ", err, " tiros ok ", ev_ok, "\n  js ", s, "\n  gd ", got)
				# volta a alinhar com o servidor para continuar a comparar
				st.x = s[0]; st.y = s[1]; st.z = s[2]; st.vx = s[3]; st.vy = s[4]; st.vz = s[5]
				st.fire_t = s[10]; st.spray = s[11]; st.shots = int(s[12]); st.duck = s[13]; st.zoom = int(s[16]); st.burst = int(s[17]); st.spin = s[18]; st.dash_t = int(s[19]); st.mv_n[0] = int(s[20]); st.mv_n[1] = int(s[21]); st.dash_x = s[22]; st.dash_z = s[23]
			k += 1
	print("passos ", total, " diferentes ", bad, " maior erro ", maxe)
	print("PARIDADE OK" if bad == 0 else "PARIDADE FALHOU")
	quit(0 if bad == 0 else 1)
