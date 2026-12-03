extends Node3D
## The game world: environment and day/night, city, interiors, the local player, other players, NPCs,
## loot bags and everything the server tells us.

var city: City
var interiors: Interiors
var player: Player
var hud
var env: Environment
var sun: DirectionalLight3D
var moon: DirectionalLight3D
var remotes := {}            # id -> RemotePlayer
var names := {}              # id -> name
var door_state := {}
var drops := {}              # id -> Node3D
var npcs: Node3D
var traffic: Node3D
var police: Node3D
var vehicles: Node3D
var my_car: Node3D
var _amb: AudioStreamPlayer
var _sky_h := -99.0
var _fps_acc := 0.0
var _fps_n := 0
var _auto_t := -1.0
var _sky_t := 0.0
var sky_mat: ShaderMaterial

func _exit_tree() -> void:
	if Game.world == self: Game.world = null

## Leaving for the title screen (disconnect, log out): keep the city alive instead of freeing it with us.
func detach_city() -> void:
	if is_instance_valid(city) and city.get_parent() == self:
		city.set_indoor_cull(Vector3.ZERO, 0.0)
		remove_child(city)

func _ready() -> void:
	Game.world = self
	_env()
	city = Game.city
	if city.get_parent() == null: add_child(city)
	interiors = Interiors.new()
	add_child(interiors)
	interiors.setup(city)
	player = Player.new()
	add_child(player)
	interiors.player = player
	var sp: Array = Game.me.get("_spawn", city.data.spawn)
	player.teleport(Vector3(sp[0], sp[1] if sp.size() > 2 else 0.2, sp[2] if sp.size() > 2 else sp[1]), 0.0)
	npcs = Node3D.new()
	npcs.set_script(load("res://src/world/npcs.gd"))
	npcs.name = "NPCs"
	add_child(npcs)
	traffic = Node3D.new()
	traffic.set_script(load("res://src/world/traffic.gd"))
	traffic.name = "Traffic"
	add_child(traffic)
	police = Node3D.new()
	police.set_script(load("res://src/world/police.gd"))
	police.name = "Police"
	add_child(police)
	vehicles = Node3D.new()
	vehicles.name = "Vehicles"
	add_child(vehicles)
	hud = load("res://src/ui/hud.gd").new()
	add_child(hud)
	Net.msg.connect(_on_msg)
	Net.disconnected.connect(_on_disc)
	_amb = AudioStreamPlayer.new()
	_amb.stream = Sfx.stream("amb_city")
	_amb.volume_db = -16.0
	add_child(_amb)
	_amb.play()
	_amb.finished.connect(_amb.play)
	apply_quality()
	Engine.max_fps = int(Game.settings.fps)        # the title screen ran at 30
	_load_in.call_deferred()
	for p in Game.me.get("_players", []): _add_remote(int(p.id), p.name, p.look)
	for dr in Game.me.get("_drops", []): _add_drop(dr.id, dr.p)

func _env() -> void:
	var we := WorldEnvironment.new()
	env = Environment.new()
	var sky := Sky.new()
	sky_mat = SkyKit.make()
	sky.sky_material = sky_mat
	sky.process_mode = Sky.PROCESS_MODE_INCREMENTAL
	sky.radiance_size = Sky.RADIANCE_SIZE_128
	env.sky = sky
	env.background_mode = Environment.BG_SKY
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.ambient_light_energy = 0.8
	env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	env.tonemap_mode = Environment.TONE_MAPPER_ACES
	env.tonemap_exposure = 1.05
	# a warmer, more saturated grade: Port Calder should feel sunny, not grey
	env.adjustment_enabled = true
	env.adjustment_saturation = 1.28
	env.adjustment_contrast = 1.06
	env.adjustment_brightness = 1.02
	env.fog_enabled = true
	env.fog_light_color = Color(0.62, 0.68, 0.76)
	env.fog_density = 0.0016
	env.fog_sky_affect = 0.25
	env.glow_enabled = true
	env.glow_intensity = 0.4
	env.glow_bloom = 0.05
	env.glow_hdr_threshold = 1.2
	we.environment = env
	add_child(we)
	sun = DirectionalLight3D.new()
	sun.shadow_enabled = true
	sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS
	sun.directional_shadow_max_distance = 70.0
	sun.light_angular_distance = 0.6
	add_child(sun)
	moon = DirectionalLight3D.new()
	moon.light_color = Color(0.55, 0.65, 0.95)
	moon.light_energy = 0.0
	moon.shadow_enabled = false
	add_child(moon)

func _process(d: float) -> void:
	city.focus = player.global_position
	_auto_quality(d)
	_dyn_scale(d)
	_perf_sample(d)
	_sky_t -= d
	if _sky_t <= 0:
		_sky_t = 0.5
		_daylight()

var indoors := false
## Inside a building: render only the nearby city (seen through windows) and fewer shadow casters.
func _update_indoors() -> void:
	var b = city.building_at(player.global_position, -0.3)
	var inside: bool = b != null and interiors.level_at(b, player.global_position) >= 0
	# music: the casino has its own; the streets are left to the city sounds
	var in_casino: bool = inside and str(b.get("extra", {}).get("shop", "")) == "casino"
	if Loading.inst == null: Sfx.music("casino" if in_casino else "", 2.0 if in_casino else 3.0)
	if inside != indoors:
		indoors = inside
		apply_quality()
	if indoors: city.set_indoor_cull(player.global_position, 25.0)
	elif city._cull_r > 0.0: city.set_indoor_cull(player.global_position, 0.0)
	_update_district()
	_courier_check()

## Courier: the package is handed over when you reach the address (on foot or by car).
var _delivering := false
func _courier_check() -> void:
	var job = Game.me.get("job")
	if _delivering or not (job is Dictionary) or not job.has("to"): return
	var p := player.global_position
	if Vector2(p.x - float(job.to[0]), p.z - float(job.to[1])).length() > 5.0: return
	_delivering = true
	Net.act("courier", {}, func(r):
		_delivering = false
		if r.ok:
			Sfx.cash()
			hud.toast("Delivered · +%s" % Game.money(int(r.get("pay", 0))), "good")
		else: reply_toast(r))

## The name of the part of town you walk into, once per change (roads between districts keep the last).
const PLACES := {
	"residential": ["THE ROWS", "Homes, back streets and corner shops"],
	"midtown": ["MIDTOWN", "Shops, bars and busy streets"],
	"downtown": ["DOWNTOWN", "Banks, offices and big money"],
	"industrial": ["THE DOCKS", "Warehouses, scrap and spray paint"],
}
var district := ""
func _update_district() -> void:
	if indoors or Loading.inst != null: return
	var p := player.global_position
	var dname := city.district_at(p.x, p.z)
	if dname == "" or dname == district or not PLACES.has(dname): return
	district = dname
	if hud and hud.has_method("place_name"): hud.place_name(PLACES[dname][0], PLACES[dname][1])

func _daylight() -> void:
	_update_indoors()
	var h: float = Game.hour()
	# sun path: rises at 6, sets at 20
	var f := clampf((h - 6.0) / 14.0, 0.0, 1.0)
	var elev := sin(f * PI) * 62.0
	sun.rotation_degrees = Vector3(-maxf(elev, -10.0), 210.0 - f * 160.0, 0)
	var day := clampf(elev / 18.0, 0.0, 1.0)
	sun.light_energy = lerpf(0.0, 2.0, day)
	sun.light_color = Color(1.0, 0.68, 0.45).lerp(Color(1.0, 0.94, 0.84), clampf(elev / 35.0, 0.0, 1.0))
	sun.visible = day > 0.01
	moon.light_energy = lerpf(0.12, 0.0, day)
	moon.rotation_degrees = Vector3(-50, 40, 0)
	env.ambient_light_energy = lerpf(0.3, 1.15, day)
	# the sky's radiance map is re-rendered whenever its uniforms change: only every 15 game minutes
	if absf(h - _sky_h) > 0.25 or absf(h - _sky_h) > 23.0:
		_sky_h = h
		SkyKit.apply(sky_mat, h)
	var night_f := clampf(1.0 - day * 1.4, 0.0, 1.0)
	city.update_lamps(player.global_position, night_f)
	for c in vehicles.get_children(): if c is Car: c.set_night(night_f)
	if traffic: traffic.set_night(night_f)
	env.fog_light_color = Color(0.12, 0.14, 0.2).lerp(Color(0.66, 0.76, 0.9), day)
	Kit.set_night(clampf(1.0 - day * 1.25, 0.0, 1.0))

# --- performance report: once a minute the phone tells the server how the game runs and where it was slow
# (device, frame rate, 1% low, hitches and the place of the worst one). Anonymous; summarised at /perf.
var _pf_ms := PackedFloat32Array()
var _pf_t := 0.0
var _pf_skip := 20.0
var _pf_spk := 0
var _pf_worst := 0.0
var _pf_wat := ""
var _pf_dr := 0.0
var _pf_tr := 0.0
var _pf_dn := 0
var _pf_s := 0.0
var perf_test := false        # tests switch the report on
func _perf_sample(d: float) -> void:
	if (Game.test_mode != "" and not perf_test) or Loading.inst != null or Net.state != "open": return
	if _pf_skip > 0.0:            # streaming settles after loading in
		_pf_skip -= d
		return
	var ms := d * 1000.0
	_pf_ms.append(ms)
	if ms > 50.0: _pf_spk += 1
	if ms > _pf_worst:
		_pf_worst = ms
		_pf_wat = _where()
	_pf_s -= d
	if _pf_s <= 0.0:
		_pf_s = 1.0
		_pf_dr += Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME)
		_pf_tr += Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME) / 1e6
		_pf_dn += 1
	_pf_t += d
	if _pf_t >= 60.0: _perf_send()

## Where you are, for the report: district, inside which building, which floor.
func _where() -> String:
	var p := player.global_position
	var s: String = district if district != "" else city.district_at(p.x, p.z)
	if indoors:
		var b = city.building_at(p, -0.3)
		if b != null: s += " · %s %s fl%d" % [str(b.id), str(b.get("extra", {}).get("shop", b.get("kind", ""))), int(floor(p.y / 3.0))]
	elif player.in_vehicle: s += " · driving"
	return s

func _perf_send() -> void:
	var n := _pf_ms.size()
	if n > 30:
		var sorted := _pf_ms.duplicate()
		sorted.sort()
		var sum := 0.0
		for v in _pf_ms: sum += v
		var mem: Dictionary = OS.get_memory_info()
		var scr := DisplayServer.screen_get_size()
		Net.send({"t": "perf", "v": str(ProjectSettings.get_setting("application/config/version", "")),
			"dev": OS.get_model_name(), "gpu": RenderingServer.get_video_adapter_name(), "os": "%s %s" % [OS.get_name(), OS.get_version()],
			"cores": OS.get_processor_count(), "mem": snappedf(float(mem.get("physical", 0)) / 1073741824.0, 0.1), "scr": "%dx%d" % [scr.x, scr.y],
			"q": int(Game.settings.quality), "sc": float(Game.settings.scale), "fps": roundi(1000.0 / maxf(sum / n, 0.1)),
			"low": roundi(1000.0 / maxf(sorted[int(n * 0.99)], 0.1)), "spk": _pf_spk, "worst": roundi(_pf_worst), "wat": _pf_wat,
			"at": _where(), "in": indoors, "dr": roundi(_pf_dr / maxi(_pf_dn, 1)), "tr": snappedf(_pf_tr / maxi(_pf_dn, 1), 0.01)})
	_pf_ms.clear()
	_pf_t = 0.0
	_pf_spk = 0
	_pf_worst = 0.0
	_pf_wat = ""
	_pf_dr = 0.0
	_pf_tr = 0.0
	_pf_dn = 0

## Graphics presets: 0 low, 1 medium, 2 high.
## First minutes on a new phone: if the frame rate stays low, step the graphics preset down
## (only while the player hasn't picked a preset by hand).
func _auto_quality(d: float) -> void:
	if _auto_t < 0.0 or not Game.settings.get("auto", false) or Game.test_mode != "": return
	_auto_t -= d
	if _auto_t > 6.0: return           # let streaming settle first
	_fps_acc += Engine.get_frames_per_second()
	_fps_n += 1
	if _auto_t > 0.0: return
	var avg := _fps_acc / maxf(1, _fps_n)
	_fps_acc = 0.0
	_fps_n = 0
	var q := int(Game.settings.quality)
	if avg < 34.0 and q > 0 and q < 4:
		Game.set_preset(q - 1, false)
		hud.toast("Graphics set to %s for a smoother game · change it in Settings" % ["Low", "Medium", "High"][q - 1], "info")
		_auto_t = 8.0
	elif avg < 24.0 and q == 0 and float(Game.settings.scale) > 0.41:
		# already Low and still slow: render fewer pixels and see less far
		Game.settings.scale = 0.4
		Game.settings.view = 90.0
		Game.save_cfg()
		Game.apply_settings()
		_auto_t = 8.0
	else:
		_auto_t = 45.0      # look again in a while: busier places can be heavier than where you spawned

# --- dynamic resolution: with Auto graphics on, the 3D image gets a little sharper or softer every 2 s to hold
# the frame rate (the HUD stays crisp). Never above the preset's scale, never below 0.45.
var _dyn_t := 0.0
var _dyn_n := 0
func _dyn_scale(d: float) -> void:
	if not Game.settings.get("auto", false) or Game.test_mode != "" or Loading.inst != null or (Holo.inst != null and is_instance_valid(Holo.inst)): return
	_dyn_t += d
	_dyn_n += 1
	if _dyn_t < 2.0: return
	var fps := _dyn_n / _dyn_t
	_dyn_t = 0.0
	_dyn_n = 0
	var target := float(Game.settings.fps) if int(Game.settings.fps) > 0 else 60.0
	var top := float(Game.settings.scale)
	var vp := get_viewport()
	var cur := vp.scaling_3d_scale
	if fps < target * 0.8: cur = maxf(0.45, cur - (0.1 if fps < target * 0.55 else 0.05))
	elif fps > target * 0.95: cur = minf(top, cur + 0.03)
	if absf(cur - vp.scaling_3d_scale) > 0.001: vp.scaling_3d_scale = cur

## Elevator ride: fade out, move to the same spot on the chosen floor, fade back in.
var _riding := false
func ride_elevator(b: Dictionary, at: Vector3, to: int) -> void:
	if _riding: return
	_riding = true
	Sfx.ui("elevator_ding", -4.0)
	await hud.fade(true)
	var root: Node3D = interiors.active.get(b.id)
	if root:
		var local := root.to_local(at) + Vector3(0, 0, 1.0)
		local.y = float(b.levels[to].y) + 0.1
		player.teleport(root.to_global(local), player.yaw)
	await get_tree().create_timer(0.35).timeout
	Sfx.ui("elevator_ding", -6.0, 1.1)
	hud.fade(false)
	_riding = false

## Keeps the loading screen up until the streets around the spawn point are built.
func _load_in() -> void:
	var ld := Loading.inst
	if ld == null: return
	ld.waiting(false)
	var p := player.global_position
	city.focus = p
	var total := maxi(1, city.pending_near(p))
	var t0 := Time.get_ticks_msec()
	while city.pending_near(p) > 0 and Time.get_ticks_msec() - t0 < 25000:
		ld.step(0.35 + 0.5 * (1.0 - float(city.pending_near(p)) / total), "Building the streets")
		await get_tree().process_frame
	interiors.warm_up()
	ld.step(0.84, "Dressing people")
	await CharKit.warm(get_tree())
	# load every furniture model once now, so walking into a building later never stalls on disk
	var names := {"ceiling_light": true, "chandelier": true, "elevator": true, "loot_bag": true, "weed_plant": true, "weed_plant_ready": true}
	for b in city.data.buildings:
		for lv in b.levels:
			for pr in lv.props: names[pr.m] = true
	for k in Game.items:
		var m: String = Game.items[k].get("model", "")
		if m != "" and Props.has(m): names[m] = true
	var list := names.keys()
	var tb := Time.get_ticks_usec()
	for i in list.size():
		Props.aabb(list[i])
		if Time.get_ticks_usec() - tb > 12000:       # keep the loading screen animating
			ld.step(0.85 + 0.1 * float(i) / list.size(), "Furnishing apartments")
			await get_tree().process_frame
			tb = Time.get_ticks_usec()
	ld.step(0.96, "Opening doors")
	await get_tree().create_timer(0.2).timeout
	ld.step(0.98, "Turning on the lights")
	for i in 3: await get_tree().process_frame
	ld.finish()
	_auto_t = 8.0       # start measuring frame rate once the player is in

## Applies the graphics settings (preset or custom values) to the viewport, lights, environment and streaming.
func apply_quality() -> void:
	var st: Dictionary = Game.settings
	var vp := get_viewport()
	if Game.test_mode == "": vp.scaling_3d_scale = float(st.scale)
	vp.scaling_3d_mode = Viewport.SCALING_3D_MODE_BILINEAR
	# simplified city meshes kick in sooner on lighter presets (pixels of error allowed)
	vp.mesh_lod_threshold = [6.0, 3.0, 1.5, 1.0, 2.0][clampi(int(st.quality), 0, 4)]
	var aa := int(st.aa)
	vp.screen_space_aa = Viewport.SCREEN_SPACE_AA_FXAA if aa == 1 else Viewport.SCREEN_SPACE_AA_DISABLED
	vp.msaa_3d = [Viewport.MSAA_DISABLED, Viewport.MSAA_DISABLED, Viewport.MSAA_2X, Viewport.MSAA_4X][clampi(aa, 0, 3)]
	var sh := int(st.shadows)
	sun.shadow_enabled = sh > 0
	sun.directional_shadow_max_distance = [0.0, 45.0, 90.0][clampi(sh, 0, 2)] * (0.5 if indoors else 1.0)
	sun.directional_shadow_mode = DirectionalLight3D.SHADOW_ORTHOGONAL if sh == 1 else DirectionalLight3D.SHADOW_PARALLEL_4_SPLITS if int(st.quality) == 3 else DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS
	sun.shadow_blur = 1.5 if sh == 2 else 1.0
	RenderingServer.directional_shadow_atlas_set_size(4096 if sh == 2 else 2048, true)
	RenderingServer.directional_soft_shadow_filter_set_quality(RenderingServer.SHADOW_QUALITY_SOFT_LOW if sh == 2 else RenderingServer.SHADOW_QUALITY_HARD)
	env.glow_enabled = bool(st.glow)
	var rs := Sky.RADIANCE_SIZE_64 if int(st.quality) <= 1 else Sky.RADIANCE_SIZE_128
	if env.sky and env.sky.radiance_size != rs: env.sky.radiance_size = rs
	# full SSAO/SSIL only exist in the Forward+ renderer (Settings → "Full ambient occlusion", restart)
	var fplus := RenderingServer.get_current_rendering_method() == "forward_plus"
	env.ssao_enabled = fplus
	env.ssao_intensity = 1.6
	env.ssao_radius = 1.2
	env.ssil_enabled = fplus and int(st.quality) == 3
	if Game.test_mode == "": City.near_override = float(st.view)
	player.cam.far = float(st.view) * 2.6 + 120.0
	env.fog_density = 0.0016 * 185.0 / float(st.view)
	player.cam.fov = float(st.fov)
	# Ultra: a touch of depth of field far away (atmospheric depth)
	if player.cam.attributes == null: player.cam.attributes = CameraAttributesPractical.new()
	var ca: CameraAttributesPractical = player.cam.attributes
	ca.dof_blur_far_enabled = int(st.quality) == 3
	ca.dof_blur_far_distance = float(st.view) * 0.55
	ca.dof_blur_far_transition = 80.0
	ca.dof_blur_amount = 0.05
	Blob.set_enabled(bool(st.ao))
	if interiors: interiors.apply_quality()
	if hud and hud.has_method("apply_settings"): hud.apply_settings()
	for r in remotes.values(): r.show_name(bool(st.names))

# --- server messages ------------------------------------------------------------------------------------
func _on_msg(m: Dictionary) -> void:
	match m.t:
		"me":
			var look_before := JSON.stringify(Game.me.get("look", {}))
			for k in m: if k != "t": Game.me[k] = m[k]
			if JSON.stringify(Game.me.get("look", {})) != look_before: player.set_skin(Game.me.look)
			Game.me_changed.emit()
		"s":
			for row in m.p:
				var id := int(row[0])
				if id == Game.my_id: continue
				if not remotes.has(id): _add_remote(id, names.get(id, "?"), {})
				remotes[id].snap(row)
		"join":
			names[int(m.id)] = m.name
			_add_remote(int(m.id), m.name, m.look)
			hud.feed("%s arrived in town" % m.name)
		"left":
			var id := int(m.left if m.has("left") else m.id)
			if remotes.has(id):
				hud.feed("%s left" % remotes[id].pname)
				remotes[id].queue_free()
				remotes.erase(id)
		"look":
			if remotes.has(int(m.id)): remotes[int(m.id)].set_look(m.look)
		"door":
			door_state[m.d] = m.o == 1
			if int(m.get("by", 0)) != Game.my_id:
				for dn in get_tree().get_nodes_in_group("doors"):
					if dn.id == m.d: dn.set_open(m.o == 1)
		"cl":
			_set_claim(m)
		"claims":
			var seen := {}
			for c in m.c:
				seen[c.u] = true
				_set_claim(c, true)
			for u in Game.claims.keys():
				if not seen.has(u):
					Game.claims.erase(u)
					Game.claims_changed.emit(u)
		"btc":
			Game.btc = int(m.p)
			Game.btc_hist.append(Game.btc)
			if Game.btc_hist.size() > 90: Game.btc_hist.pop_front()
		"toast": hud.toast(m.m, m.get("k", "info"))
		"feed": hud.feed(m.m)
		"alert":
			hud.alert(m)
		"xp": hud.xp_popup(int(m.n), m.get("why", ""))
		"lvl":
			Sfx.ui("jingles_SAX03", -4.0)
			var un: PackedStringArray = Game.unlocks_at(int(m.lvl))
			var sub := "Unlocked: " + ", ".join(un.slice(0, 4)) + (" and more" if un.size() > 4 else "") if not un.is_empty() else "Keep going: more unlocks ahead"
			hud.banner("LEVEL %d" % int(m.lvl), sub)
		"contract":
			Sfx.cash()
			hud.banner("ALL CONTRACTS DONE" if m.get("all", false) else "CONTRACT DONE", "%s · +%s" % [str(m.m), Game.money(int(m.pay))], "check-mark")
		"ach":
			Sfx.ui("jingles_SAX00", -4.0)
			hud.banner(m.name.to_upper(), m.desc, "trophy")
		"chat": hud.chat_line(m.n, m.m)
		"gang":
			if m.has("del"):
				Game.gangs.erase(str(m.del))
			elif m.get("g") is Dictionary:
				Game.gangs[str(m.g.id)] = m.g
			Game.crews_changed.emit()
		"turf":
			var before: Dictionary = Game.turf.get(str(m.b), {})
			Game.turf[str(m.b)] = m
			if str(before.get("g", "")) != str(m.get("g", "")) and str(m.get("g", "")) == Game.my_gang() and Game.my_gang() != "":
				hud.banner("BLOCK TAKEN", "%s holds it now" % Game.gangs.get(Game.my_gang(), {}).get("name", ""), "tower-flag")
			Game.crews_changed.emit()
		"turfall":
			Game.set_turf(m.turf)
		"ginv":
			hud.crew_invite(m.g, str(m.get("from", "")))
		"gchat":
			hud.crew_line(str(m.get("n", "")), str(m.m))
		"hurt":
			hud.hurt(int(m.dmg))
			Sfx.ui("dropLeather", -2.0, 0.8)
		"down":
			hud.show_down(m.get("by"))
		"died":
			if remotes.has(int(m.id)): remotes[int(m.id)].av.play("death")
		"pos":
			player.teleport(Vector3(m.p[0], m.p[1], m.p[2]), player.yaw)
		"drop":
			if m.get("gone", 0): _remove_drop(m.id)
			else: _add_drop(m.id, m.p)
		"jailed":
			hud.show_jail(int(m.secs), int(m.fine), int(m.seized), str(m.by) + (" — shot down" if m.get("shot", false) else (" — you gave up: half the fine and time" if m.get("gaveUp", false) else "")))
		"released":
			hud.toast("You're free to go", "good")
		"err":
			hud.toast(m.m, "bad")

func _set_claim(c: Dictionary, quiet := false) -> void:
	var u: String = c.u
	var before = Game.claims.get(u)
	if c.get("n") == null:
		if Game.claims.has(u):
			Game.claims.erase(u)
			Game.claims_changed.emit(u)
		return
	var changed: bool = before == null or JSON.stringify(before) != JSON.stringify(c)
	Game.claims[u] = c
	if changed: Game.claims_changed.emit(u)

func _on_disc(reason: String) -> void:
	if Game.token == "" or not is_inside_tree(): return      # logged out from the settings
	hud.show_disconnected(reason)

func _add_remote(id: int, n: String, look: Dictionary) -> void:
	if id == Game.my_id or remotes.has(id): return
	names[id] = n
	var r := RemotePlayer.new()
	add_child(r)
	r.setup(id, n, look if look else {})
	remotes[id] = r

func _add_drop(id: String, p: Array) -> void:
	if drops.has(id): return
	var n := Props.solid("loot_bag")
	n.position = Vector3(p[0], p[1], p[2])
	add_child(n)
	Blob.for_prop(n, "loot_bag")
	n.scale = Vector3(0.6, 0.6, 0.6)
	create_tween().tween_property(n, "scale", Vector3.ONE, UIW.dur(0.4)).set_trans(Tween.TRANS_BOUNCE).set_ease(Tween.EASE_OUT)
	Usable.attach(n, "Search bag", "Dropped belongings", func():
		Net.act("loot", {"id": id}, func(r):
			if r.ok:
				Sfx.cash()
				hud.toast("Looted %s and items" % Game.money(r.cash), "good")
			else: reply_toast(r)))
	drops[id] = n

func _remove_drop(id: String) -> void:
	if drops.has(id):
		drops[id].queue_free()
		drops.erase(id)

var puppets := {}    # remote id -> Car
func remote_vehicle(r, v) -> void:
	var id: int = r.id
	if v == null or typeof(v) != TYPE_DICTIONARY:
		if puppets.has(id):
			puppets[id].queue_free()
			puppets.erase(id)
			r.av.visible = true
		return
	if not puppets.has(id) or puppets[id].k != v.k:
		if puppets.has(id): puppets[id].queue_free()
		var c := Car.new()
		vehicles.add_child(c)
		c.setup(v.k, true)
		c.start_engine()
		c.set_driver(r.av.skin)
		puppets[id] = c
	r.av.visible = false
	puppets[id].puppet_to(r._to, v.q)

# --- helpers ----------------------------------------------------------------------------------------
func reply_toast(r: Dictionary) -> void:
	if r.get("ok", false): return
	hud.toast(r.get("e", "Something went wrong"), "bad")

## The unit the player stands in and owns ("" if none).
func my_unit_here() -> String:
	var p := player.global_position
	for u in Game.claims:
		if Game.claim_owner_is_me(u) and unit_contains(u, p): return u
	return ""

func unit_here() -> String:
	var p := player.global_position
	var b = city.building_at(p)
	if b == null: return ""
	for uid in b.units:
		if unit_contains(uid, p): return uid
	return ""

func unit_contains(uid: String, p: Vector3) -> bool:
	if uid == "" or not city.units.has(uid): return false
	var u: Dictionary = city.units[uid]
	var b: Dictionary = city.buildings[u.b]
	var l: Vector3 = city.building_xform(b).affine_inverse() * p
	var r: Array = u.rect
	var ly: float = float(b.levels[int(u.level)].y)
	var top := ly + (6.0 if b.kind == "town" else 3.0)
	if b.kind == "ware": top = ly + 6.0
	return l.x >= minf(r[0], r[2]) - 0.1 and l.x <= maxf(r[0], r[2]) + 0.1 and l.z >= minf(r[1], r[3]) - 0.1 and l.z <= maxf(r[1], r[3]) + 0.1 and p.y >= ly - 0.5 and p.y < top

static var _flash_mat: StandardMaterial3D
func fx_muzzle(arms: ViewArms) -> void:
	var at := arms.muzzle()
	var l := OmniLight3D.new()
	l.light_color = Color(1, 0.75, 0.4)
	l.light_energy = 3.0
	l.omni_range = 4.0
	add_child(l)
	l.global_position = at
	# a quick star of light at the muzzle
	if _flash_mat == null:
		_flash_mat = StandardMaterial3D.new()
		_flash_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		_flash_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		_flash_mat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
		_flash_mat.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
		_flash_mat.albedo_color = Color(1.0, 0.72, 0.35, 0.9)
		var n := 48
		var img := Image.create(n, n, false, Image.FORMAT_RGBA8)
		for y in n:
			for x in n:
				var v := Vector2((x + 0.5) / n * 2.0 - 1.0, (y + 0.5) / n * 2.0 - 1.0)
				var r := v.length()
				var star := pow(absf(cos(v.angle() * 2.0)), 6.0) * 0.6      # four short rays
				var a := clampf(1.0 - r / (0.45 + star * 0.55), 0.0, 1.0)
				img.set_pixel(x, y, Color(1, 1, 1, a * a))
		_flash_mat.albedo_texture = ImageTexture.create_from_image(img)
	var q := MeshInstance3D.new()
	var qm := QuadMesh.new()
	qm.size = Vector2(0.09, 0.09)
	q.mesh = qm
	q.material_override = _flash_mat
	q.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	q.layers = 2
	add_child(q)
	q.global_position = at
	q.rotation.z = randf() * TAU
	get_tree().create_timer(0.05).timeout.connect(func():
		l.queue_free()
		q.queue_free())

func fx_impact(p: Vector3, n: Vector3, flesh: bool) -> void:
	var part := CPUParticles3D.new()
	part.one_shot = true
	part.emitting = true
	part.amount = 10
	part.lifetime = 0.4
	part.explosiveness = 1.0
	part.direction = n
	part.spread = 35.0
	part.initial_velocity_min = 1.5
	part.initial_velocity_max = 3.5
	part.scale_amount_min = 0.02
	part.scale_amount_max = 0.05
	var sm := SphereMesh.new()
	sm.radius = 0.5
	sm.height = 1.0
	part.mesh = sm
	var m := StandardMaterial3D.new()
	m.albedo_color = Color(0.55, 0.05, 0.05) if flesh else Color(0.6, 0.58, 0.55)
	part.material_override = m
	add_child(part)
	part.global_position = p
	get_tree().create_timer(1.0).timeout.connect(part.queue_free)

func spawn_my_car(k: String) -> void:
	if my_car and is_instance_valid(my_car):
		if player.in_vehicle == my_car: player.exit_car()
		my_car.queue_free()
	# nearest road, right-hand lane, facing along the road
	var p := player.global_position
	var best := 1e9
	var pos := Vector3.ZERO
	var dir := Vector3.FORWARD
	for r in city.data.roads:
		var a := Vector3(r.a[0], 0, r.a[1])
		var b := Vector3(r.b[0], 0, r.b[1])
		var ab := b - a
		var t := clampf((p - a).dot(ab) / ab.length_squared(), 0.02, 0.98)
		var q := a + ab * t
		var dd := q.distance_to(Vector3(p.x, 0, p.z))
		if dd < best:
			best = dd
			dir = ab.normalized()
			if (p - q).dot(dir.cross(Vector3.UP)) < 0: dir = -dir
			pos = q + dir.cross(Vector3.UP) * 3.0
	var c := Car.new()
	vehicles.add_child(c)
	c.setup(k)
	c.global_position = pos + Vector3(0, 0.4, 0)
	c.look_at(c.global_position - dir, Vector3.UP)
	c.rotate_y(PI)
	my_car = c
	Usable.attach(c, "Drive", Game.cars.get(k, {}).get("name", "Car"), func(): player.enter_car(c), "city-car")
	hud.toast("Your %s is parked on the street nearby" % Game.cars.get(k, {}).get("name", "car"), "good")
