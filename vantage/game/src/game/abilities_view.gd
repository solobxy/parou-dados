class_name AbilitiesView
extends Node3D
## Desenha as habilidades que o servidor manda (fumos, fogo, ácido, paredes, sensores, projéteis, ultimates)
## e os efeitos de um instante (explosões, clarões, teletransportes, curas). Só texturas reais (Kenney, CC0) e
## formas simples; cor de cada agente. Também mantém as paredes sólidas na cópia local do mundo (previsão).

const VK_SMOKE := 1
const VK_FIRE := 2
const VK_ACID := 3
const VK_GASWALL := 4
const VK_FIREWALL := 5
const VK_PIT := 6
const VK_PROJ := 7
const VK_SLOW := 8
const VK_STIM := 9
const VK_STRIKE := 10
const VK_ARROW := 11
const VK_DRONE := 12
const VK_CAM := 13
const VK_TRAP := 14
const VK_BARRIER := 15
const VK_ROLLER := 16
const VK_ROCKET := 17
const VK_FLASHORB := 18
const VK_BLINDWAVE := 19
const VK_RIFT := 20
const VK_QUAKE := 21
const VK_SHOCK := 22
const VK_PORTAL := 23
const VK_MARKER := 24
const VK_BEAM := 25
# Faro e Saba
const VK_HIVE := 26
const VK_BEES := 27
const VK_STINGS := 28
const VK_LAMP := 29
const VK_NECTAR := 30
# Suzu e Caju
const VK_GRAVEL := 31
const VK_WARD := 32
const VK_BELL := 33
const VK_TOLL := 34
const VK_RODA := 35
## poste do farol (igual ao servidor: LAMP_HW, LAMP_H)
const LAMP_HW := 0.22
const LAMP_H := 1.5
## sino da Suzu (igual ao servidor: BELL_HW, BELL_H)
const BELL_HW := 0.24
const BELL_H := 0.6
## pedra clara do cascalho e areia do Caju
const GRAVEL_COL := Color(0.74, 0.72, 0.68)
const SAND_COL := Color(0.86, 0.74, 0.52)

var view                      # MatchView (ou um substituto nos testes)
var ents := {}             # id -> {node, vk, team, owner, pos, a, b, r, left, wait, seen}
var _mats := {}
var _tex := {}
var _t := 0.0
var _dyn_used := {}        # id de parede -> [k, k] caixas dinâmicas na cópia local do mundo

func tex(n: String) -> Texture2D:
	if not _tex.has(n): _tex[n] = load("res://assets/fx/%s.png" % n)
	return _tex[n]

func _owner_color(owner: int) -> Color:
	var ag: Dictionary = Data.agent_by_key.get(str(view.roster.get(owner, {}).get("agent", "")), {})
	return Color(str(ag.get("color", "#cfd6e0")))

func _sprite_mat(t: Texture2D, c: Color, add := true, billboard := true) -> StandardMaterial3D:
	var k := "%s|%s|%s|%s" % [t.resource_path, c.to_html(), add, billboard]
	if _mats.has(k): return _mats[k]
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	if add: m.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	m.albedo_texture = t
	m.albedo_color = c
	m.cull_mode = BaseMaterial3D.CULL_DISABLED
	if billboard: m.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
	m.disable_receive_shadows = true
	_mats[k] = m
	return m

func _quad(size: Vector2, mat: Material) -> MeshInstance3D:
	var q := QuadMesh.new(); q.size = size
	var mi := MeshInstance3D.new(); mi.mesh = q; mi.material_override = mat
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return mi

func _solid(mesh: Mesh, c: Color, emit := 0.0) -> MeshInstance3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = c
	m.roughness = 0.4; m.metallic = 0.3
	if emit > 0.0: m.emission_enabled = true; m.emission = c; m.emission_energy_multiplier = emit
	var mi := MeshInstance3D.new(); mi.mesh = mesh; mi.material_override = m
	return mi

# ------------------------------------------------------------------ rede
func read(b: PackedByteArray, o: int) -> int:
	var n := b[o]; o += 1
	var seen := {}
	for i in n:
		var id := b.decode_u16(o)
		var vk := b[o + 2]
		var ts := b[o + 3]
		var owner := b[o + 4]
		var pos := Vector3(b.decode_float(o + 5), b.decode_float(o + 9), b.decode_float(o + 13))
		var ea := b.decode_float(o + 17)
		var eb := b.decode_float(o + 21)
		var r := b[o + 25] / 10.0
		var left: float = b.decode_u16(o + 26) * 4.0 / float(view.T)
		var wait: float = b.decode_u16(o + 28) * 4.0 / float(view.T)
		o += 30
		seen[id] = true
		var e: Dictionary = ents.get(id, {})
		if e.is_empty():
			e = {"vk": vk, "team": ts >> 4, "owner": owner, "pos": pos, "shown": pos, "a": ea, "b": eb, "r": r, "left": left, "wait": wait, "hp": ts & 15, "born": _t}
			if vk == VK_QUAKE: e["ang"] = float(_abil_p(owner, "conccone").get("ang", 55.0))
			if vk == VK_LAMP: e["sa"] = ea
			e.node = _make(e)
			ents[id] = e
			add_child(e.node)
			e.node.global_position = pos
			_sounds(e, vk)
		e.pos = pos; e.a = ea; e.b = eb; e.r = r; e.left = left; e.wait = wait; e.hp = ts & 15
		if vk == VK_BARRIER: _barrier_sync(id, e)
		elif vk == VK_LAMP: _lamp_sync(id, e)
		elif vk == VK_BELL: _lamp_sync(id, e, BELL_HW, BELL_H)
	for id in ents.keys():
		if not seen.has(id): _remove(id)
	return o

## sons de cada habilidade: um ao aparecer e, nas que duram, um contínuo enquanto estão no mapa. Cada agente tem os
## seus (ElevenLabs, tools/sfx_eleven.py); SPAWN_SND fica como reserva para o que não tiver som próprio.
const SPAWN_SND := {VK_SMOKE: ["abil_smoke", 0.0], VK_FIRE: ["abil_molotov", 3.0], VK_ACID: ["abil_splash", 0.0],
	VK_GASWALL: ["abil_gas", 0.0], VK_FIREWALL: ["abil_molotov", 2.0], VK_PIT: ["abil_mud", 2.0], VK_SLOW: ["abil_goo", 2.0],
	VK_STIM: ["abil_beacon", 0.0], VK_STRIKE: ["abil_charge", 3.0], VK_ARROW: ["abil_arrow", 0.0], VK_CAM: ["abil_camera", -2.0],
	VK_TRAP: ["abil_trap_arm", -2.0], VK_BARRIER: ["abil_barrier", 4.0], VK_ROCKET: ["abil_rocket", 3.0], VK_BLINDWAVE: ["abil_wave", 2.0],
	VK_RIFT: ["abil_quake", 0.0], VK_QUAKE: ["abil_quake", 2.0], VK_SHOCK: ["abil_charge", 0.0], VK_PORTAL: ["abil_teleport", 0.0],
	VK_BEAM: ["abil_beam", 2.0], VK_FLASHORB: ["abil_cast", -4.0]}
## "agente:tipo" -> [som, dB, alcance]; som vazio = calado (o lançamento já soa)
const AGENT_SPAWN := {
	"kovac:9": ["abil_kovac_beacon", 0.0, 40.0], "kovac:2": ["abil_kovac_ember", 2.0, 50.0],
	"kovac:1": ["abil_kovac_skyfall", 2.0, 55.0], "kovac:10": ["abil_kovac_lance", 5.0, 110.0],
	"hemlock:3": ["abil_hemlock_spit", 1.0, 45.0], "hemlock:1": ["abil_hemlock_haze", 0.0, 45.0],
	"hemlock:4": ["abil_hemlock_veil", 1.0, 55.0], "hemlock:6": ["abil_hemlock_hollow", 5.0, 80.0],
	
	"static:14": ["abil_static_tripline", -2.0, 30.0], "static:1": ["abil_static_cage", 0.0, 45.0],
	"static:13": ["abil_static_watcher", -2.0, 30.0],
	"sola:12": ["abil_sola_drone", 0.0, 45.0], "sola:25": ["abil_charge", -2.0, 70.0],
	"bram:15": ["abil_bram_rampart", 4.0, 55.0], "bram:8": ["abil_bram_drag", 2.0, 45.0],
	"kairo:1": ["abil_kairo_mist", 0.0, 40.0],
	"igna:5": ["abil_igna_curtain", 3.0, 60.0], "igna:2": ["abil_igna_kindle_burst", 2.0, 50.0], "igna:18": ["", 0.0, 0.0],
	"riot:16": ["abil_riot_rollie", 0.0, 40.0], "riot:17": ["", 0.0, 0.0],
	"tecton:22": ["abil_tecton_aftershock", 0.0, 40.0], "tecton:20": ["abil_tecton_rift", 3.0, 65.0],
	"tecton:21": ["abil_tecton_upheaval", 5.0, 80.0], "tecton:18": ["", 0.0, 0.0],
	"faro:8": ["abil_splash", 2.0, 45.0], "faro:19": ["abil_wave", 2.0, 55.0], "faro:29": ["abil_faro_lamp", 0.0, 40.0], "faro:21": ["", 0.0, 0.0],
	"saba:26": ["abil_trap_arm", -2.0, 30.0], "saba:27": ["", 0.0, 0.0], "saba:28": ["abil_splash", 0.0, 45.0], "saba:30": ["", 0.0, 0.0],
	"suzu:31": ["abil_suzu_gravel", 0.0, 35.0], "suzu:32": ["abil_suzu_charm", 0.0, 35.0], "suzu:33": ["abil_suzu_bell", -8.0, 30.0], "suzu:34": ["", 0.0, 0.0],
	"caju:21": ["", 0.0, 0.0], "caju:35": ["", 0.0, 0.0]}
## som ao usar cada habilidade (c, q, e, x); vazio = o som vem do que aparece no mapa
const AGENT_CAST := {
	"kovac": ["", "abil_throw", "", ""],
	"hemlock": ["abil_throw", "abil_throw", "", ""],
	"static": ["", "abil_throw", "", "abil_static_echo"],
	"sola": ["", "abil_bow_shot", "abil_bow_shot", "abil_sola_lancefall"],
	"bram": ["", "abil_throw", "", ""],
	"kairo": ["abil_throw", "abil_kairo_liftoff", "abil_kairo_slipstream", "abil_kairo_edgestorm"],
	"igna": ["", "abil_igna_solar", "abil_igna_kindle", "abil_igna_rekindle"],
	"riot": ["abil_riot_kick", "abil_throw", "", "abil_riot_finale"],
	"tecton": ["", "abil_tecton_flarepoint", "", ""],
	"faro": ["abil_throw", "", "", "abil_faro_horn"],
	"saba": ["", "abil_throw", "", "abil_saba_queen"],
	"suzu": ["", "", "", ""],
	"caju": ["", "", "abil_caju_slide", "abil_caju_roda"]}
## os contínuos novos estão todos a -25 dBFS RMS (tools/sfx_eleven.py); os antigos (lama, eletricidade) a cerca de -25
const LOOP_SND := {VK_SMOKE: ["abil_smoke_loop", -10.0, 16.0], VK_FIRE: ["abil_kovac_ember_loop", -4.0, 28.0],
	VK_FIREWALL: ["abil_firewall_loop", -2.0, 30.0], VK_ACID: ["abil_acid_loop", -5.0, 24.0],
	VK_PIT: ["abil_mud_loop", -4.0, 28.0], VK_GASWALL: ["abil_gaswall_loop", -7.0, 26.0], VK_DRONE: ["abil_drone_loop", -5.0, 30.0],
	VK_ROLLER: ["abil_roller_loop", -4.0, 30.0], VK_SHOCK: ["abil_elec_loop", -6.0, 24.0],
	VK_BEES: ["abil_saba_swarm_loop", -2.0, 26.0], VK_STINGS: ["abil_saba_swarm_loop", -3.0, 26.0], VK_NECTAR: ["abil_saba_swarm_loop", 0.0, 34.0]}

func _agent(owner: int) -> String:
	return str(view.roster.get(owner, {}).get("agent", ""))

## parâmetros (p) da habilidade do tipo kind do agente de owner ({} se não tiver)
func _abil_p(owner: int, kind: String) -> Dictionary:
	var ag: Dictionary = Data.agent_by_key.get(_agent(owner), {})
	for k in ag.get("abilities", {}):
		if str(ag.abilities[k].get("kind", "")) == kind: return ag.abilities[k].get("p", {})
	return {}

func _sounds(e: Dictionary, vk: int) -> void:
	var key := "%s:%d" % [_agent(int(e.owner)), vk]
	var snd: Array = []
	if AGENT_SPAWN.has(key): snd = AGENT_SPAWN[key]
	elif SPAWN_SND.has(vk): snd = [SPAWN_SND[vk][0], SPAWN_SND[vk][1], 45.0]
	# seta da Sola: em voo não soa (o arco já soou); a de reconhecimento soa ao cravar
	if vk == VK_ARROW and float(e.r) <= 2.0: snd = []
	if not snd.is_empty() and str(snd[0]) != "": Sfx.play_at(self, e.pos, str(snd[0]), float(snd[1]), float(snd[2]))
	if LOOP_SND.has(vk):
		var st: AudioStream = Sfx.stream(LOOP_SND[vk][0])
		if st == null: return
		if st is AudioStreamOggVorbis: (st as AudioStreamOggVorbis).loop = true
		var p := AudioStreamPlayer3D.new()
		p.stream = st
		Sfx.setup_3d(p, float(LOOP_SND[vk][2]))
		p.volume_db = float(LOOP_SND[vk][1]) + linear_to_db(maxf(0.0001, Sfx.vol()))
		p.autoplay = true
		(e.node as Node3D).add_child(p)

## cores da explosão de cada agente: [quente, fogo, fumo]
func _boom_pal(owner: int) -> Array:
	match _agent(owner):
		"sola": return [Color(0.7, 0.9, 1.0), Color(0.25, 0.55, 1.0), Color(0.12, 0.16, 0.3)]
		"tecton": return [Color(1.0, 0.78, 0.4), Color(0.88, 0.5, 0.22), Color(0.45, 0.38, 0.3)]
	return [Color(1.0, 0.8, 0.32), Color(1.0, 0.42, 0.08), Color(0.24, 0.21, 0.2)]

## explosão: cada agente com a sua
func _boom_snd(owner: int, arg: int, at: Vector3) -> Array:
	match _agent(owner):
		"sola": return ["abil_sola_shock_boom", 4.0, 70.0]
		"tecton": return ["abil_tecton_burst", 3.0, 60.0]
		"riot":
			if arg >= 65: return ["abil_riot_finale_boom", 7.0, 140.0]
			if arg >= 50: return ["abil_riot_cluster_boom", 5.0, 80.0]
			for e in ents.values():
				if int(e.vk) == VK_ROLLER and int(e.owner) == owner and (e.pos as Vector3).distance_to(at) < 4.0:
					return ["abil_riot_rollie_boom", 5.0, 80.0]
			return ["abil_riot_sub_boom", 2.0, 55.0]
	return ["abil_boom", 4.0, 70.0]

func _remove(id: int) -> void:
	var e: Dictionary = ents[id]
	ents.erase(id)
	if _dyn_used.has(id):
		for k in _dyn_used[id]: Data.world.dyn_off(k)
		_dyn_used.erase(id)
	var nd: Node3D = e.node
	# saída suave: encolhe e desaparece
	var tw := nd.create_tween()
	tw.tween_property(nd, "scale", Vector3.ONE * 0.01, 0.35).set_ease(Tween.EASE_IN).set_trans(Tween.TRANS_CUBIC)
	tw.tween_callback(nd.queue_free)

# parede sólida: as mesmas caixas que o servidor, na cópia local do mundo (o movimento previsto bate nelas)
func _barrier_sync(id: int, e: Dictionary) -> void:
	if _dyn_used.has(id): return
	var free := []
	for k in SimWorld.ABIL_DYN:
		if Data.world.dyn_on[k] == 0: free.append(k)
	if free.size() < 2: return
	var c: Vector3 = e.pos
	var end := Vector3(e.a, c.y, e.b)
	var d := end - c
	var ks := [free[0], free[1]]
	var th := 0.35
	for i in 2:
		var p0 := c - d + d * i
		var p1 := p0 + d
		Data.world.dyn_set(ks[i], minf(p0.x, p1.x) - th, c.y, minf(p0.z, p1.z) - th, maxf(p0.x, p1.x) + th, c.y + e.r, maxf(p0.z, p1.z) + th)
	_dyn_used[id] = ks

# poste do farol (e sino da Suzu): uma caixa, como no servidor (as balas e o movimento previsto batem nele)
func _lamp_sync(id: int, e: Dictionary, hw := LAMP_HW, h := LAMP_H) -> void:
	if _dyn_used.has(id): return
	for k in SimWorld.ABIL_DYN:
		if Data.world.dyn_on[k] != 0: continue
		var c: Vector3 = e.pos
		Data.world.dyn_set(k, c.x - hw, c.y, c.z - hw, c.x + hw, c.y + h, c.z + hw)
		_dyn_used[id] = [k]
		return

## enxame: pontos escuros (abelhas) com um brilho leve na cor do agente, cada um na sua órbita (_bees_anim)
func _bees(root: Node3D, n: int, col: Color) -> void:
	var holder := Node3D.new(); holder.name = "bees"
	root.add_child(holder)
	var body := SphereMesh.new(); body.radius = 0.035; body.height = 0.06; body.radial_segments = 6; body.rings = 3
	var m := StandardMaterial3D.new()
	m.albedo_color = Color(0.09, 0.07, 0.04); m.emission_enabled = true; m.emission = col; m.emission_energy_multiplier = 0.35
	m.roughness = 0.6
	for i in n:
		var b := MeshInstance3D.new(); b.mesh = body; b.material_override = m
		b.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		b.set_meta("s", Vector3(randf() * TAU, randf_range(0.6, 1.0), randf_range(2.5, 6.0)))
		holder.add_child(b)

## spread = raio da nuvem, h = altura do centro, rise = quanto sobe e desce
func _bees_anim(nd: Node3D, spread: float, h: float, rise: float) -> void:
	var holder: Node3D = nd.get_node_or_null("bees")
	if holder == null: return
	for c in holder.get_children():
		var b := c as Node3D
		var s: Vector3 = b.get_meta("s")
		var a := s.x + _t * s.z
		var rr := spread * s.y * (0.75 + 0.25 * sin(_t * 3.1 + s.x * 5.0))
		b.position = Vector3(cos(a) * rr, h + rise * sin(_t * s.z * 0.7 + s.x) + 0.04 * sin(_t * 41.0 + s.x * 9.0), sin(a * 1.3) * rr)

# ------------------------------------------------------------------ construir
func _make(e: Dictionary) -> Node3D:
	var root := Node3D.new()
	var col := _owner_color(e.owner)
	var vk: int = e.vk
	var q := int(Settings.get_v("quality", 1))
	match vk:
		VK_SMOKE, VK_PIT:
			# núcleo opaco (tapa mesmo a vista) + casca exterior que "ferve" para a borda ficar viva
			var holder := Node3D.new(); holder.name = "sphere"; holder.scale = Vector3.ONE * 0.05
			root.add_child(holder)
			var sp_pal: Array = SMOKE_PAL.get(_agent(e.owner), [Color(0.74, 0.76, 0.8).lerp(col, 0.25), col.lightened(0.35)])
			# fumo com a cor do agente bem visível (lê-se de quem é ao longe), não nevoeiro cinzento
			var base: Color = (sp_pal[0] as Color).lerp(sp_pal[1], 0.22)
			if vk == VK_PIT: base = Color(0.34, 0.6, 0.36)
			for shell in [0.0, 1.0]:
				var sm := MeshInstance3D.new()
				var sp := SphereMesh.new(); sp.radius = 0.9 if shell == 0.0 else 1.0; sp.height = sp.radius * 2.0; sp.radial_segments = 32 if shell == 1.0 else 24; sp.rings = 16 if shell == 1.0 else 12
				sm.mesh = sp
				var m := ShaderMaterial.new()
				m.shader = load("res://assets/shaders/smoke.gdshader")
				m.set_shader_parameter("smoke_tex", tex("smoke_05"))
				m.set_shader_parameter("noise_tex", Vfx.noise())
				m.set_shader_parameter("tint", base)
				m.set_shader_parameter("tint2", base.darkened(0.35))
				m.set_shader_parameter("rim", sp_pal[1] if vk == VK_SMOKE else Color(0.55, 1.0, 0.45))
				m.set_shader_parameter("shell", shell)
				m.set_shader_parameter("dissolve", 1.0)
				m.render_priority = 1 if shell == 1.0 else 0
				sm.material_override = m
				sm.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
				sm.name = "s%d" % int(shell)
				holder.add_child(sm)
			if vk == VK_PIT:
				root.add_child(Vfx.ground(false, {"col_in": Color(0.2, 0.42, 0.18, 0.95), "col_rim": Color(0.55, 1.0, 0.4), "inner": 0.7, "spin": 0.02, "flow": -0.05, "glow": 1.0, "fade": 0.0}))
		VK_FIRE, VK_ACID:
			var fire := vk == VK_FIRE
			var ac := Color(0.45, 1.0, 0.35)
			if fire:
				root.add_child(Vfx.ground(false, {"col_in": Color(0.55, 0.12, 0.04, 0.9), "col_rim": Color(1.0, 0.55, 0.15), "inner": 0.65, "rim_w": 0.1, "spin": 0.03, "flow": 0.06, "glow": 1.5, "fade": 0.0, "seed": randf() * 9.0}))
			else:
				root.add_child(Vfx.ground(false, {"col_in": Color(0.18, 0.5, 0.12, 0.92), "col_rim": Color(0.6, 1.0, 0.35), "inner": 0.8, "rim_w": 0.07, "spin": 0.04, "flow": -0.04, "glow": 1.2, "fade": 0.0, "chan": Vector4(0.4, 0.0, 0.6, 0.0), "seed": randf() * 9.0}))
			var n := 12 if q >= 1 else 7
			for i in n:
				var p := {"col_hot": Color(1.0, 0.86, 0.42), "col_mid": Color(1.0, 0.5, 0.12), "col_out": Color(0.8, 0.16, 0.05).lerp(col, 0.15), "glow": 1.2, "speed": 1.4 + 0.2 * (i % 3), "fade": 0.0}
				if not fire: p = {"col_hot": Color(0.8, 1.0, 0.5), "col_mid": Color(0.4, 0.85, 0.25), "col_out": Color(0.16, 0.45, 0.12), "glow": 1.05, "speed": 0.8, "fade": 0.0}
				root.add_child(Vfx.flame(p, "f%d" % i))
			if fire and q >= 1:
				var l := OmniLight3D.new(); l.light_color = Color(1.0, 0.55, 0.2); l.light_energy = 1.4; l.omni_range = 5.0; l.position.y = 0.8; l.name = "light"
				root.add_child(l)
		VK_GASWALL, VK_FIREWALL, VK_BLINDWAVE:
			var w: Node3D
			match vk:
				VK_GASWALL: w = Vfx.wall(false, {"col_a": Color(0.07, 0.2, 0.06), "col_b": Color(0.3, 0.62, 0.22), "opacity": 0.94, "speed": 0.3, "glow": 1.0, "fade": 0.0})
				VK_FIREWALL: w = Vfx.wall(true, {"col_a": Color(0.85, 0.2, 0.06), "col_b": Color(1.0, 0.55, 0.12), "opacity": 1.0, "speed": 0.55, "glow": 1.0, "fade": 0.0})
				# vaga de luz (Faro): branca quente com a orla na cor do agente
				_: w = Vfx.wall(false, {"col_a": col.lightened(0.45), "col_b": Color(1.0, 0.95, 0.82), "opacity": 0.5, "speed": 0.9, "glow": 1.4, "fade": 1.0})
			root.add_child(w)
		VK_SLOW, VK_STIM, VK_STRIKE, VK_MARKER:
			var p2: Dictionary
			match vk:
				VK_SLOW: p2 = {"col_in": Color(0.45, 0.8, 1.0), "col_rim": Color(0.8, 0.97, 1.0), "inner": 0.5, "chan": Vector4(0.2, 0.0, 0.0, 1.0), "spin": 0.01, "flow": 0.0, "glow": 1.1}
				VK_STIM: p2 = {"col_in": col, "col_rim": col.lightened(0.4), "inner": 0.22, "spin": 0.08, "flow": 0.15, "pulse": 0.25, "glow": 1.3}
				VK_STRIKE: p2 = {"col_in": Color(1.0, 0.3, 0.15), "col_rim": Color(1.0, 0.55, 0.25), "inner": 0.25, "spin": 0.25, "flow": -0.3, "pulse": 0.5, "glow": 1.6}
				_: p2 = {"col_in": col, "col_rim": col.lightened(0.4), "inner": 0.15, "spin": 0.12, "flow": -0.1, "glow": 1.4}
			root.add_child(Vfx.ground(true, p2))
			if vk == VK_STIM:
				var bc := Vfx.beam(col, "beam", 1.6)
				root.add_child(bc)
			if vk == VK_STRIKE:
				var col_b := Vfx.beam(Color(1.0, 0.45, 0.15), "beam", 2.4)
				col_b.visible = false
				root.add_child(col_b)
				for i in (8 if q >= 1 else 5):
					var f := Vfx.flame({"col_hot": Color(1.0, 0.86, 0.42), "col_mid": Color(1.0, 0.5, 0.12), "col_out": Color(0.85, 0.18, 0.05), "glow": 1.3, "speed": 2.2, "fade": 0.0}, "f%d" % i)
					root.add_child(f)
			if vk == VK_MARKER:
				root.add_child(Vfx.flame({"col_hot": Color(1.0, 0.9, 0.55), "col_mid": col.lightened(0.15), "col_out": col.darkened(0.25), "glow": 1.2, "speed": 1.2, "fade": 1.0}, "f0"))
		VK_BARRIER:
			var bm := BoxMesh.new(); bm.size = Vector3(1, 1, 1)
			var mi := Vfx.mesh(bm, Vfx.mat("vfx_crystal", {"base": Color(0.42, 0.82, 0.85).lerp(col, 0.2), "edge": Color(0.75, 1.0, 1.0), "rise": 0.0}), "box")
			root.add_child(mi)
		VK_HIVE:
			# colmeia: caixa hexagonal com tampa e faixas na cor do agente; brilho e abelhas só quando está armada
			var hx := CylinderMesh.new(); hx.top_radius = 0.2; hx.bottom_radius = 0.24; hx.height = 0.34; hx.radial_segments = 6; hx.rings = 1
			var hv := _solid(hx, Color(0.62, 0.42, 0.14), 0.0); hv.name = "core"; hv.position.y = 0.17
			root.add_child(hv)
			var lid := CylinderMesh.new(); lid.top_radius = 0.12; lid.bottom_radius = 0.22; lid.height = 0.08; lid.radial_segments = 6; lid.rings = 1
			var ld := _solid(lid, Color(0.2, 0.14, 0.06), 0.0); ld.position.y = 0.38
			root.add_child(ld)
			for i in 3:
				var band := CylinderMesh.new(); band.top_radius = 0.215 + 0.014 * i; band.bottom_radius = band.top_radius; band.height = 0.025; band.radial_segments = 6; band.rings = 1
				var bn := _solid(band, col, 1.4); bn.position.y = 0.07 + 0.1 * i
				root.add_child(bn)
			var hg := _quad(Vector2(0.9, 0.9), _sprite_mat(tex("light_01"), Color(col, 0.8)))
			hg.name = "glow"; hg.position.y = 0.25
			root.add_child(hg)
			_bees(root, 5, col)
		VK_BEES:
			var bg := _quad(Vector2(0.9, 0.9), _sprite_mat(tex("light_01"), Color(col, 0.55)))
			bg.name = "glow"
			root.add_child(bg)
			_bees(root, 26 if q >= 1 else 14, col)
		VK_STINGS, VK_NECTAR:
			var big := vk == VK_NECTAR
			if big:
				root.add_child(Vfx.ground(true, {"col_in": col.lerp(Color(1.0, 0.85, 0.45), 0.3), "col_rim": col.lightened(0.35), "inner": 0.12, "rim_w": 0.06, "spin": 0.05, "flow": 0.08, "glow": 1.2}))
				var dome := Vfx.shield({"color": Color(col, 0.5), "edge_power": 3.0, "edge": 1.1, "center": 0.0, "pattern": 0.8, "scan": 0.2, "erode": 0.0}, "dome", true)
				root.add_child(dome)
			else:
				root.add_child(Vfx.ground(false, {"col_in": Color(0.42, 0.26, 0.05, 0.88), "col_rim": col.lightened(0.2), "inner": 0.75, "rim_w": 0.08, "spin": 0.05, "flow": -0.05, "glow": 1.2, "fade": 0.0, "seed": randf() * 9.0}))
			_bees(root, (60 if big else 34) if q >= 1 else (30 if big else 18), col)
			if q >= 1:
				var ln := OmniLight3D.new(); ln.light_color = col; ln.light_energy = 1.0 if big else 0.6; ln.omni_range = 7.0 if big else 4.0; ln.position.y = 1.0
				root.add_child(ln)
		VK_LAMP:
			# farol: poste escuro, lanterna com lente na cor do agente e o feixe que roda (núcleo + halo)
			var post := CylinderMesh.new(); post.top_radius = 0.07; post.bottom_radius = 0.13; post.height = LAMP_H - 0.25; post.radial_segments = 10; post.rings = 1
			var pm := _solid(post, Color(0.16, 0.18, 0.22), 0.0); pm.position.y = (LAMP_H - 0.25) * 0.5
			root.add_child(pm)
			var foot := CylinderMesh.new(); foot.top_radius = 0.18; foot.bottom_radius = LAMP_HW; foot.height = 0.1; foot.radial_segments = 10; foot.rings = 1
			var fm := _solid(foot, Color(0.12, 0.13, 0.16), 0.0); fm.position.y = 0.05
			root.add_child(fm)
			var head := Node3D.new(); head.name = "head"; head.position.y = LAMP_H - 0.12
			root.add_child(head)
			var cage := CylinderMesh.new(); cage.top_radius = 0.1; cage.bottom_radius = 0.14; cage.height = 0.26; cage.radial_segments = 8; cage.rings = 1
			var lens := _solid(cage, col.lightened(0.55), 3.0); lens.name = "lens"
			head.add_child(lens)
			var cap := CylinderMesh.new(); cap.top_radius = 0.0; cap.bottom_radius = 0.17; cap.height = 0.12; cap.radial_segments = 8; cap.rings = 1
			var cm := _solid(cap, Color(0.16, 0.18, 0.22), 0.0); cm.position.y = 0.19
			head.add_child(cm)
			var lg := _quad(Vector2(1.3, 1.3), _sprite_mat(tex("star_06"), Color(col.lightened(0.5), 0.95)))
			lg.name = "glow"
			head.add_child(lg)
			var core_b := Vfx.beam(col.lightened(0.45), "beam", 2.4)
			(core_b.material_override as ShaderMaterial).set_shader_parameter("core_white", 0.8)
			root.add_child(core_b)
			# halo em cone: fino na lanterna, largo ao longe (como o feixe de um farol)
			var halo := Vfx.beam(Color(col.lightened(0.2), 0.5), "halo", 1.2)
			var cone_m := CylinderMesh.new(); cone_m.top_radius = 1.0; cone_m.bottom_radius = 0.08; cone_m.height = 1.0
			cone_m.radial_segments = 16; cone_m.rings = 1; cone_m.cap_top = false; cone_m.cap_bottom = false
			halo.mesh = cone_m
			root.add_child(halo)
			if q >= 1:
				var sl := SpotLight3D.new(); sl.name = "spot"; sl.light_color = col.lightened(0.4); sl.light_energy = 5.0
				sl.spot_range = 22.0; sl.spot_angle = 14.0; sl.shadow_enabled = false
				head.add_child(sl)
		VK_GRAVEL:
			# cascalho rastelado (jardim seco): disco de pedra clara, sulcos em anéis e seixos soltos; orla na cor do agente
			root.add_child(Vfx.ground(false, {"col_in": Color(GRAVEL_COL.darkened(0.18), 0.94), "col_rim": col.lightened(0.2), "inner": 0.92, "rim_w": 0.045, "spin": 0.0, "flow": 0.0, "glow": 0.8, "fade": 0.0, "seed": randf() * 9.0}))
			var rk := Node3D.new(); rk.name = "rake"
			root.add_child(rk)
			var sm2 := StandardMaterial3D.new(); sm2.albedo_color = GRAVEL_COL; sm2.roughness = 0.95
			for i in 4:
				var tor := TorusMesh.new(); var rr0 := 0.24 + 0.22 * i
				tor.inner_radius = rr0 - 0.03; tor.outer_radius = rr0; tor.rings = 40; tor.ring_segments = 4
				var tm := MeshInstance3D.new(); tm.mesh = tor; tm.material_override = sm2; tm.scale = Vector3(1, 0.3, 1); tm.position.y = 0.01
				tm.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
				rk.add_child(tm)
			var peb := SphereMesh.new(); peb.radius = 0.05; peb.height = 0.05; peb.radial_segments = 6; peb.rings = 3
			var pm2 := StandardMaterial3D.new(); pm2.albedo_color = GRAVEL_COL.darkened(0.12); pm2.roughness = 1.0
			for i in (48 if q >= 1 else 20):
				var pb := MeshInstance3D.new(); pb.mesh = peb; pb.material_override = pm2
				var a3 := randf() * TAU
				var d3 := sqrt(randf()) * 0.97
				pb.position = Vector3(cos(a3) * d3, 0.012, sin(a3) * d3); pb.scale = Vector3.ONE * randf_range(0.5, 1.4)
				pb.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
				rk.add_child(pb)
		VK_WARD:
			# omamori: bolsinha de pano na cor do agente pendurada de um pau, anel a pulsar no chão
			root.add_child(Vfx.ground(true, {"col_in": col, "col_rim": col.lightened(0.4), "inner": 0.1, "rim_w": 0.04, "spin": 0.06, "flow": 0.12, "pulse": 0.3, "glow": 1.0}))
			var stick := CylinderMesh.new(); stick.top_radius = 0.014; stick.bottom_radius = 0.02; stick.height = 1.05; stick.radial_segments = 6; stick.rings = 1
			var sk := _solid(stick, Color(0.34, 0.23, 0.13)); sk.position.y = 0.52
			root.add_child(sk)
			var hook := BoxMesh.new(); hook.size = Vector3(0.22, 0.02, 0.02)
			var hk := _solid(hook, Color(0.34, 0.23, 0.13)); hk.position = Vector3(0.1, 1.02, 0)
			root.add_child(hk)
			var pv := Node3D.new(); pv.name = "pouch"; pv.position = Vector3(0.19, 1.01, 0)
			root.add_child(pv)
			var cord := CylinderMesh.new(); cord.top_radius = 0.004; cord.bottom_radius = 0.004; cord.height = 0.1; cord.radial_segments = 4; cord.rings = 1
			var cd := _solid(cord, Color(1.0, 0.85, 0.4), 0.8); cd.position.y = -0.05
			pv.add_child(cd)
			var bx := BoxMesh.new(); bx.size = Vector3(0.11, 0.16, 0.035)
			var pc := _solid(bx, col.darkened(0.15), 0.7); pc.position.y = -0.18
			pv.add_child(pc)
			var knot := SphereMesh.new(); knot.radius = 0.022; knot.height = 0.044; knot.radial_segments = 8; knot.rings = 4
			var kn := _solid(knot, Color(1.0, 0.85, 0.4), 1.2); kn.position.y = -0.1
			pv.add_child(kn)
			var wg := _quad(Vector2(0.9, 0.9), _sprite_mat(tex("light_01"), Color(col, 0.7)))
			wg.name = "glow"; wg.position = Vector3(0.19, 0.84, 0)
			root.add_child(wg)
			if q >= 1:
				var wl := OmniLight3D.new(); wl.light_color = col; wl.light_energy = 0.7; wl.omni_range = 4.0; wl.position.y = 0.9
				root.add_child(wl)
		VK_BELL:
			# sino de bronze num pequeno pórtico de madeira virado para quem o pôs; faixa na cor do agente; balança ao tocar
			root.rotation.y = float(e.a)
			var wood := Color(0.28, 0.18, 0.1)
			for sx in [-1.0, 1.0]:
				var post := BoxMesh.new(); post.size = Vector3(0.05, BELL_H, 0.05)
				var pp := _solid(post, wood); pp.position = Vector3(sx * 0.2, BELL_H * 0.5, 0)
				root.add_child(pp)
			var cross := BoxMesh.new(); cross.size = Vector3(0.52, 0.05, 0.07)
			var cr := _solid(cross, wood); cr.position.y = BELL_H
			root.add_child(cr)
			var sw := Node3D.new(); sw.name = "swing"; sw.position.y = BELL_H - 0.03
			root.add_child(sw)
			var bronze := StandardMaterial3D.new(); bronze.albedo_color = Color(0.62, 0.44, 0.2); bronze.metallic = 0.85; bronze.roughness = 0.32
			var bel := CylinderMesh.new(); bel.top_radius = 0.075; bel.bottom_radius = 0.15; bel.height = 0.3; bel.radial_segments = 16; bel.rings = 3
			var bm3 := MeshInstance3D.new(); bm3.mesh = bel; bm3.material_override = bronze; bm3.position.y = -0.19
			sw.add_child(bm3)
			var crown := SphereMesh.new(); crown.radius = 0.08; crown.height = 0.08; crown.radial_segments = 12; crown.rings = 4; crown.is_hemisphere = true
			var cw := MeshInstance3D.new(); cw.mesh = crown; cw.material_override = bronze; cw.position.y = -0.04
			sw.add_child(cw)
			var lip := TorusMesh.new(); lip.inner_radius = 0.135; lip.outer_radius = 0.16; lip.rings = 20; lip.ring_segments = 6
			var lp := _solid(lip, col, 1.6); lp.position.y = -0.33
			sw.add_child(lp)
			var bg2 := _quad(Vector2(1.1, 1.1), _sprite_mat(tex("star_06"), Color(col.lightened(0.4), 0.9)))
			bg2.name = "glow"; bg2.position.y = 0.4; bg2.visible = false
			root.add_child(bg2)
		VK_TOLL:
			# o grande sino, translúcido na cor do agente, por cima de onde a Suzu o tocou; anel no chão
			root.add_child(Vfx.ground(true, {"col_in": col, "col_rim": col.lightened(0.4), "inner": 0.2, "rim_w": 0.05, "spin": 0.04, "flow": 0.0, "glow": 1.4}))
			var sw2 := Node3D.new(); sw2.name = "swing"; sw2.position.y = 4.6
			root.add_child(sw2)
			var gb := CylinderMesh.new(); gb.top_radius = 0.55; gb.bottom_radius = 1.05; gb.height = 1.7; gb.radial_segments = 32; gb.rings = 4; gb.cap_bottom = false
			var gsh := Vfx.shield({"color": Color(col, 0.6), "edge_power": 2.2, "edge": 1.3, "center": 0.12, "pattern": 0.5, "scan": 0.35, "erode": 0.0}, "bell", true)
			gsh.mesh = gb; gsh.position.y = -0.95
			sw2.add_child(gsh)
			var glip := TorusMesh.new(); glip.inner_radius = 0.98; glip.outer_radius = 1.08; glip.rings = 48; glip.ring_segments = 6
			var gl2 := _solid(glip, col.lightened(0.3), 2.4); gl2.position.y = -1.8
			sw2.add_child(gl2)
			var top := _quad(Vector2(2.6, 2.6), _sprite_mat(tex("light_01"), Color(col, 0.8)))
			top.name = "glow"; top.position.y = 4.0
			root.add_child(top)
			if q >= 1:
				var tl := OmniLight3D.new(); tl.name = "light"; tl.light_color = col; tl.light_energy = 2.0; tl.omni_range = 10.0; tl.position.y = 3.5
				root.add_child(tl)
		VK_RODA:
			# roda de capoeira: círculo no chão na cor do agente e 8 estacas com uma cabaça a brilhar (berimbaus) à volta
			root.add_child(Vfx.ground(true, {"col_in": col, "col_rim": col.lightened(0.3), "inner": 0.06, "rim_w": 0.025, "spin": 0.1, "flow": 0.25, "glow": 1.6}))
			var posts := Node3D.new(); posts.name = "posts"
			root.add_child(posts)
			var stk_m := CylinderMesh.new(); stk_m.top_radius = 0.018; stk_m.bottom_radius = 0.028; stk_m.height = 1.5; stk_m.radial_segments = 6; stk_m.rings = 1
			var gourd := SphereMesh.new(); gourd.radius = 0.11; gourd.height = 0.2; gourd.radial_segments = 10; gourd.rings = 5
			for i in 8:
				var holder2 := Node3D.new()
				posts.add_child(holder2)
				var st2 := _solid(stk_m, Color(0.45, 0.3, 0.15)); st2.position.y = 0.75
				holder2.add_child(st2)
				var gd2 := _solid(gourd, col.darkened(0.25), 0.5); gd2.position = Vector3(0, 0.35, 0.06)
				holder2.add_child(gd2)
			if q >= 1:
				var rl := OmniLight3D.new(); rl.light_color = col; rl.light_energy = 1.2; rl.omni_range = 12.0; rl.position.y = 2.5
				root.add_child(rl)
		VK_RIFT, VK_QUAKE:
			var g := Vfx.ground(true, {"col_in": col.lerp(Color(1.0, 0.6, 0.3), 0.3), "col_rim": col.lightened(0.4), "inner": 0.9, "rim_w": 0.06, "chan": Vector4(0.0, 0.0, 0.0, 1.0), "spin": 0.0, "flow": 0.0, "glow": 1.4, "shape": 1 if vk == VK_RIFT else 2, "scale": 3.0, "fade": 0.3})
			root.add_child(g)
		_:
			# objetos pequenos: núcleo sólido + brilho da cor do agente
			var core: Mesh
			match vk:
				VK_ARROW, VK_ROCKET:
					var cm := CylinderMesh.new(); cm.top_radius = 0.03 if vk == VK_ARROW else 0.08; cm.bottom_radius = cm.top_radius; cm.height = 0.9 if vk == VK_ARROW else 0.7
					core = cm
				VK_CAM, VK_TRAP, VK_SHOCK:
					var bx := BoxMesh.new(); bx.size = Vector3(0.22, 0.14, 0.22) if vk != VK_TRAP else Vector3(0.3, 0.05, 0.3)
					core = bx
				VK_DRONE:
					var cd := CylinderMesh.new(); cd.top_radius = 0.28; cd.bottom_radius = 0.22; cd.height = 0.1
					core = cd
				VK_PORTAL, VK_BEAM:
					core = null
				_:
					var sp2 := SphereMesh.new(); sp2.radius = 0.09; sp2.height = 0.18
					core = sp2
			if core:
				var cmi := _solid(core, col.darkened(0.2), 0.6)
				cmi.name = "core"
				if vk == VK_ARROW or vk == VK_ROCKET: cmi.rotation_degrees.x = 90
				root.add_child(cmi)
			var gl_size := 0.6
			var gl_tex := "light_01"
			match vk:
				VK_FLASHORB: gl_size = 1.1; gl_tex = "star_06"
				VK_PORTAL: gl_size = 2.2; gl_tex = "twirl_02"
				VK_ROCKET: gl_size = 1.2; gl_tex = "flame_05"
				VK_TRAP: gl_size = 0.8; gl_tex = "light_02"
				VK_BEAM: gl_size = 1.0; gl_tex = "star_07"
			var glow := _quad(Vector2(gl_size, gl_size), _sprite_mat(tex(gl_tex), Color(col, 0.9)))
			glow.name = "glow"
			root.add_child(glow)
			# orbes e cargas com casca de energia (lê-se melhor ao longe)
			if vk in [VK_FLASHORB, VK_SHOCK, VK_BEAM, VK_ROLLER]:
				var shc := Color(1, 1, 1) if vk == VK_FLASHORB else col
				var sh := Vfx.shield({"color": shc, "edge_power": 2.0, "edge": 1.6, "center": 0.15, "pattern": 0.5, "scan": 0.0}, "orb", true)
				sh.scale = Vector3.ONE * (0.32 if vk != VK_BEAM else 0.45)
				root.add_child(sh)
			if vk == VK_PORTAL:
				root.add_child(Vfx.ground(false, {"col_in": Color(0.04, 0.02, 0.08, 0.95), "col_rim": col.lightened(0.3), "inner": 0.95, "rim_w": 0.14, "spin": 0.35, "flow": -0.5, "scale": 2.0, "glow": 1.3}))
			if vk in [VK_FLASHORB, VK_ROCKET, VK_ROLLER, VK_DRONE, VK_PORTAL] and q >= 1:
				var l2 := OmniLight3D.new(); l2.light_color = col; l2.light_energy = 1.2; l2.omni_range = 3.5
				root.add_child(l2)
	return root

## fumo de cada agente: [cor, orla]
const SMOKE_PAL := {"kovac": [Color(0.66, 0.64, 0.62), Color(1.0, 0.62, 0.3)], "hemlock": [Color(0.42, 0.62, 0.4), Color(0.6, 1.0, 0.45)],
	"static": [Color(0.7, 0.74, 0.8), Color(0.55, 0.85, 1.0)],
	"kairo": [Color(0.84, 0.9, 0.95), Color(0.75, 0.95, 1.0)],
	"saba": [Color(0.8, 0.7, 0.52), Color(1.0, 0.74, 0.3)]}

func _sp(n: Node, k: String, v) -> void:
	((n as MeshInstance3D).material_override as ShaderMaterial).set_shader_parameter(k, v)

# ------------------------------------------------------------------ animar
func _process(d: float) -> void:
	_t += d
	for id in ents:
		var e: Dictionary = ents[id]
		var nd: Node3D = e.node
		e.shown = (e.shown as Vector3).lerp(e.pos, minf(1.0, d * 22.0))
		nd.global_position = e.shown
		var vk: int = e.vk
		var age: float = _t - e.born
		# entrada (0→1 no primeiro meio segundo) e saída (1→0 no último)
		var inn := clampf(age / 0.45, 0.0, 1.0)
		var out := clampf(float(e.left) / 0.6, 0.0, 1.0)
		match vk:
			VK_SMOKE, VK_PIT:
				var sm: Node3D = nd.get_node("sphere")
				var grow := clampf((age - e.wait * 0.2) / 0.55, 0.0, 1.0)
				grow = 1.0 - pow(1.0 - grow, 3.0)
				sm.scale = Vector3.ONE * maxf(0.05, e.r * grow)
				var dis := 1.0 - minf(grow, out)
				_sp(sm.get_node("s0"), "dissolve", dis)
				_sp(sm.get_node("s1"), "dissolve", dis)
				if vk == VK_PIT and nd.has_node("disc"):
					var gd: Node3D = nd.get_node("disc")
					gd.scale = Vector3(e.r * 1.05, e.r * 1.05, 1); gd.position.y = -e.r * 0.4 + 0.06
					_sp(gd, "fade", minf(grow, out))
			VK_FIRE, VK_ACID:
				var rr: float = e.r
				var k0 := minf(inn, out)
				var disc: Node3D = nd.get_node("disc")
				disc.scale = Vector3(rr * (0.6 + 0.4 * inn), rr * (0.6 + 0.4 * inn), 1.0)
				disc.position.y = 0.05
				_sp(disc, "fade", k0)
				var n := 0
				for c in nd.get_children():
					if not c.name.begins_with("f"): continue
					var i := n; n += 1
					var ang := i * 2.399 + _t * 0.1
					var rad := rr * sqrt(fmod(i * 0.618 + 0.1, 1.0)) * 0.85
					var f := c as Node3D
					f.position = Vector3(cos(ang) * rad, 0.0, sin(ang) * rad)
					var hgt := (2.0 if vk == VK_FIRE else 0.9) * (0.8 + 0.25 * sin(_t * 3.0 + i * 1.7)) * (1.0 - 0.3 * rad / maxf(rr, 0.1))
					f.scale = Vector3(hgt * (0.8 if vk == VK_FIRE else 1.2), hgt, 1.0)
					_sp(f, "fade", k0)
			VK_GASWALL, VK_FIREWALL:
				var a := Vector3(e.pos.x, e.pos.y, e.pos.z)
				var bb := Vector3(e.a, e.pos.y, e.b)
				var w: Node3D = nd.get_node("wall")
				var h := 4.6 if vk == VK_GASWALL else 4.0
				Vfx.place_wall(w, a, bb, h)
				for l in w.get_children(): _sp(l, "fade", minf(inn, out))
			VK_BLINDWAVE:
				var w2: Node3D = nd.get_node("wall")
				var dir := (e.pos - e.shown) as Vector3
				if dir.length() > 0.02: e["dir"] = dir.normalized()
				var dv: Vector3 = e.get("dir", Vector3.FORWARD)
				var side := dv.cross(Vector3.UP).normalized() * 2.4
				Vfx.place_wall(w2, e.shown - side - Vector3(0, 1.2, 0), e.shown + side - Vector3(0, 1.2, 0), 3.2)
				for l in w2.get_children(): _sp(l, "fade", minf(inn, out))
			VK_SLOW, VK_STIM, VK_MARKER:
				var g: Node3D = nd.get_node("disc")
				var rs: float = e.r if vk != VK_MARKER else 1.4
				g.scale = Vector3(rs * (0.5 + 0.5 * inn), rs * (0.5 + 0.5 * inn), 1.0)
				g.position.y = 0.05
				_sp(g, "fade", minf(inn, out))
				if vk == VK_STIM:
					Vfx.place_beam(nd.get_node("beam"), e.shown, e.shown + Vector3(0, 3.5, 0), 0.12)
					_sp(nd.get_node("beam"), "fade", minf(inn, out) * (0.7 + 0.3 * sin(_t * 5.0)))
				if vk == VK_MARKER:
					var f0: Node3D = nd.get_node("f0")
					f0.scale = Vector3(0.8, 1.2 + 0.15 * sin(_t * 4.0), 1.0)
			VK_STRIKE:
				var g2: Node3D = nd.get_node("disc")
				g2.scale = Vector3(e.r, e.r, 1.0); g2.position.y = 0.05
				var on: bool = e.wait <= 0.0
				_sp(g2, "inner", 0.6 if on else 0.2)
				_sp(g2, "fade", out)
				var bm: MeshInstance3D = nd.get_node("beam")
				bm.visible = on
				if on:
					var top: Vector3 = e.shown + Vector3(0, 40.0, 0)
					Vfx.place_beam(bm, e.shown, top, e.r * 0.55 * (0.9 + 0.1 * sin(_t * 18.0)))
					_sp(bm, "fade", out)
				var n2 := 0
				for c in nd.get_children():
					if not c.name.begins_with("f"): continue
					var ang2 := n2 * TAU / 8.0 + _t * 0.6
					var f2 := c as Node3D
					f2.position = Vector3(cos(ang2) * e.r * 0.7, 0.0, sin(ang2) * e.r * 0.7)
					f2.scale = Vector3(1.6, 2.4 + 0.4 * sin(_t * 6.0 + n2), 1.0)
					_sp(f2, "fade", out if on else 0.0)
					n2 += 1
			VK_BARRIER:
				var box: MeshInstance3D = nd.get_node("box")
				var c0: Vector3 = e.pos
				var end := Vector3(e.a, c0.y, e.b)
				var L2 := c0.distance_to(end) * 2.0
				var rise := clampf(age / 0.4, 0.05, 1.0)
				rise = 1.0 - pow(1.0 - rise, 3.0)
				box.global_position = c0 + Vector3(0, e.r / 2.0 * rise, 0)
				box.scale = Vector3(L2, e.r * rise, 0.7)
				box.look_at(box.global_position + (end - c0).cross(Vector3.UP), Vector3.UP)
				_sp(box, "rise", rise)
				_sp(box, "damage", clampf(1.0 - float(e.hp) / 15.0, 0.0, 1.0))
			VK_RIFT, VK_QUAKE:
				var g3: MeshInstance3D = nd.get_node("disc")
				var warn := clampf(1.0 - e.left / 1.2, 0.0, 1.0)
				var a3 := Vector3(e.pos.x, e.pos.y + 0.06, e.pos.z)
				if vk == VK_RIFT:
					var e3 := Vector3(e.a, a3.y, e.b)
					var dd := e3 - a3
					g3.global_position = (a3 + e3) * 0.5
					g3.rotation = Vector3(-PI * 0.5, atan2(-dd.z, dd.x), 0.0)
					g3.scale = Vector3(maxf(dd.length() * 0.5, 0.1), e.r * 1.2, 1.0)
				else:
					# cone (55° no Tecton, 70° no Faro): vértice em quem lançou, a abrir para onde olhava
					g3.global_position = a3 + Vector3(-sin(e.a), 0, -cos(e.a)) * e.r * 0.5
					g3.rotation = Vector3(-PI * 0.5, e.a, 0.0)
					g3.scale = Vector3(e.r * tan(deg_to_rad(float(e.get("ang", 55.0)) * 0.5)), e.r * 0.5, 1.0)
				_sp(g3, "fade", 0.25 + 0.75 * warn)
				_sp(g3, "glow", 1.0 + 1.4 * warn)
			VK_HIVE:
				var armed: bool = int(e.hp) == 1
				var hgl: MeshInstance3D = nd.get_node("glow")
				hgl.visible = armed
				hgl.scale = Vector3.ONE * (1.0 + 0.15 * sin(_t * 6.0))
				(nd.get_node("bees") as Node3D).visible = armed
				if armed: _bees_anim(nd, 0.32, 0.45, 0.12)
			VK_BEES:
				_bees_anim(nd, 0.45, 0.0, 0.15)
				(nd.get_node("glow") as Node3D).scale = Vector3.ONE * (0.8 + 0.2 * sin(_t * 13.0))
			VK_STINGS, VK_NECTAR:
				var gd: MeshInstance3D = nd.get_node("disc")
				var rr2: float = e.r
				var k2 := minf(inn, out)
				gd.scale = Vector3(rr2 * (0.6 + 0.4 * inn), rr2 * (0.6 + 0.4 * inn), 1.0); gd.position.y = 0.05
				_sp(gd, "fade", k2)
				if vk == VK_NECTAR:
					var dm: MeshInstance3D = nd.get_node("dome")
					dm.scale = Vector3(rr2, rr2 * 0.45, rr2) * (0.3 + 0.7 * inn)
					_sp(dm, "erode", 1.0 - k2)
				(nd.get_node("bees") as Node3D).scale = Vector3.ONE * maxf(0.05, k2)
				_bees_anim(nd, rr2 * 0.85, 1.0 if vk == VK_STINGS else 1.6, 0.5 if vk == VK_STINGS else 0.9)
			VK_GRAVEL:
				var gg: MeshInstance3D = nd.get_node("disc")
				var k3 := minf(inn, out)
				gg.scale = Vector3(e.r, e.r, 1.0); gg.position.y = 0.03
				_sp(gg, "fade", k3)
				(nd.get_node("rake") as Node3D).scale = Vector3(e.r * (0.7 + 0.3 * inn), maxf(0.05, k3), e.r * (0.7 + 0.3 * inn))
			VK_WARD:
				var wd: MeshInstance3D = nd.get_node("disc")
				var k4 := minf(inn, out)
				wd.scale = Vector3(e.r * (0.5 + 0.5 * inn), e.r * (0.5 + 0.5 * inn), 1.0); wd.position.y = 0.05
				_sp(wd, "fade", k4)
				(nd.get_node("pouch") as Node3D).rotation.z = sin(_t * 2.1) * 0.18
				(nd.get_node("glow") as Node3D).scale = Vector3.ONE * (0.8 + 0.2 * sin(_t * 3.0)) * k4
			VK_BELL:
				# balança depois de tocar (fx 14) e acende por um instante
				var since: float = _t - float(e.get("ring", -10.0))
				var swing := sin(since * 13.0) * 0.55 * exp(-since * 1.6) if since < 4.0 else 0.0
				(nd.get_node("swing") as Node3D).rotation.x = swing
				var bgl: Node3D = nd.get_node("glow")
				bgl.visible = since < 0.9
				if bgl.visible: bgl.scale = Vector3.ONE * (1.0 + since * 2.0) * (1.0 - since / 0.9)
			VK_TOLL:
				var td: MeshInstance3D = nd.get_node("disc")
				var k5 := minf(inn, out)
				td.scale = Vector3(3.2, 3.2, 1.0); td.position.y = 0.05
				_sp(td, "fade", k5)
				var since2: float = _t - float(e.get("ring", -10.0))
				var sw3: Node3D = nd.get_node("swing")
				sw3.rotation.x = sin(since2 * 5.0) * 0.28 * exp(-since2 * 0.9) if since2 < 5.0 else 0.0
				sw3.scale = Vector3.ONE * (0.4 + 0.6 * inn)
				_sp(sw3.get_node("bell"), "erode", 1.0 - k5)
				(nd.get_node("glow") as Node3D).scale = Vector3.ONE * k5 * (1.0 + (0.6 * exp(-since2 * 3.0) if since2 < 2.0 else 0.0))
				if nd.has_node("light"): (nd.get_node("light") as OmniLight3D).light_energy = (2.0 + (6.0 * exp(-since2 * 2.5) if since2 < 2.0 else 0.0)) * k5
			VK_RODA:
				var rd: MeshInstance3D = nd.get_node("disc")
				var k6 := minf(inn, out)
				rd.scale = Vector3(e.r, e.r, 1.0) * (0.6 + 0.4 * inn); rd.position.y = 0.05
				_sp(rd, "fade", k6)
				var pi_ := 0
				for hp2 in nd.get_node("posts").get_children():
					var a7 := TAU * pi_ / 8.0 + 0.2
					(hp2 as Node3D).position = Vector3(cos(a7), 0.0, sin(a7)) * float(e.r) * (0.6 + 0.4 * inn)
					(hp2 as Node3D).rotation.y = -a7 + PI * 0.5
					(hp2 as Node3D).scale = Vector3.ONE * maxf(0.05, k6)
					pi_ += 1
			VK_LAMP:
				# o servidor manda o ângulo do feixe; aqui roda suave (pelo caminho mais curto entre os dois ângulos)
				var sa: float = e.get("sa", e.a)
				sa += wrapf(float(e.a) - sa, -PI, PI) * minf(1.0, d * 18.0)
				e["sa"] = sa
				var on2: bool = float(e.wait) <= 0.0
				var hd: Node3D = nd.get_node("head")
				var top2: Vector3 = nd.global_position + Vector3(0, LAMP_H - 0.12, 0)
				var dir3 := Vector3(-sin(sa), -0.03, -cos(sa))
				var reach := float(e.r) * 0.95
				var cb: MeshInstance3D = nd.get_node("beam")
				var hb: MeshInstance3D = nd.get_node("halo")
				cb.visible = on2; hb.visible = on2
				if on2:
					Vfx.place_beam(cb, top2, top2 + dir3 * reach, 0.09)
					Vfx.place_beam(hb, top2, top2 + dir3 * reach, 1.5)
					_sp(cb, "fade", out); _sp(hb, "fade", out * 0.45)
				hd.rotation.y = sa
				if hd.has_node("spot"):
					var sl2: SpotLight3D = hd.get_node("spot")
					sl2.visible = on2
					sl2.rotation = Vector3(-0.03, 0.0, 0.0)
				(hd.get_node("glow") as Node3D).scale = Vector3.ONE * ((1.0 + 0.1 * sin(_t * 9.0)) if on2 else 0.35)
			_:
				if nd.has_node("glow"):
					var gl: MeshInstance3D = nd.get_node("glow")
					gl.scale = Vector3.ONE * (1.0 + 0.12 * sin(_t * 10.0))
				if nd.has_node("orb"):
					var ob: Node3D = nd.get_node("orb")
					var base_s := 0.32
					if vk == VK_BEAM: base_s = 0.25 + 0.5 * clampf(1.0 - float(e.wait) / 0.9, 0.0, 1.0)
					ob.scale = Vector3.ONE * base_s * (1.0 + 0.08 * sin(_t * 14.0))
				if nd.has_node("disc") and vk == VK_PORTAL:
					var pd: Node3D = nd.get_node("disc")
					pd.position.y = 0.05; pd.scale = Vector3(1.4 * inn, 1.4 * inn, 1.0)
				if nd.has_node("core") and vk in [VK_DRONE, VK_ROLLER]:
					nd.get_node("core").rotation.y += d * 8.0
				if vk == VK_ARROW or vk == VK_ROCKET:
					var dir2 := (e.pos - e.shown) as Vector3
					if dir2.length() > 0.01: nd.look_at(nd.global_position + dir2, Vector3.UP if absf(dir2.normalized().y) < 0.98 else Vector3.RIGHT)

# ------------------------------------------------------------------ efeitos de um instante
func fx(kind: int, owner: int, at: Vector3, arg: int, ex: Vector3) -> void:
	var col := _owner_color(owner)
	var near: bool = owner == int(view.me)
	match kind:
		1: # explosão: bola de fogo que vira fumo, onda de choque, anel e poeira (cores do agente)
			var r := arg / 10.0
			view.fx.impact(at, Vector3.UP, 1)
			var pal := _boom_pal(owner)
			Vfx.explosion(self, at, r, pal, r >= 6.5)
			_burst(at + Vector3(0, 0.6, 0), tex("star_07"), Color(pal[0], 1.0), r * 1.6, 0.16, true)
			if int(Settings.get_v("quality", 1)) >= 1:
				var l := OmniLight3D.new(); l.light_color = pal[1]; l.light_energy = 6.0; l.omni_range = r * 3.0
				add_child(l); l.global_position = at + Vector3(0, 1, 0)
				var lt := l.create_tween(); lt.tween_property(l, "light_energy", 0.0, 0.35); lt.tween_callback(l.queue_free)
			var bs := _boom_snd(owner, arg, at)
			Sfx.play_at(self, at, str(bs[0]), float(bs[1]), float(bs[2]))
			view.shake(clampf(1.0 - view.cam.global_position.distance_to(at) / 18.0, 0.0, 1.0) * 0.6)
		2: # clarão
			_burst(at, tex("star_06"), Color(1, 1, 1), 3.2, 0.2, true)
			Vfx.wave(self, at, 3.5, Color(1.0, 0.97, 0.9), 0.3, 0.2)
			Sfx.play_at(self, at, "abil_flashpop", 2.0, 55.0)
		3, 4: # teletransporte: remoinho escuro no chão, nuvem e casca da cor do agente
			var dark := Color(0.06, 0.04, 0.1)
			var g := Vfx.ground(false, {"col_in": Color(dark, 0.95), "col_rim": col.lightened(0.3), "inner": 0.95, "rim_w": 0.14, "spin": 0.6, "flow": -0.8, "scale": 2.0, "glow": 1.3})
			add_child(g); g.global_position = Vector3(at.x, at.y + 0.06, at.z)
			g.scale = Vector3(1.8, 1.8, 1) if kind == 3 else Vector3(0.2, 0.2, 1)
			var tw := g.create_tween()
			tw.tween_property(g, "scale", Vector3(0.1, 0.1, 1) if kind == 3 else Vector3(1.8, 1.8, 1), 0.45).set_ease(Tween.EASE_IN_OUT)
			tw.tween_callback(g.queue_free)
			for k in 4: Vfx.puff(self, at + Vector3(randf_range(-0.5, 0.5), 0.5 + k * 0.45, randf_range(-0.5, 0.5)), 2.2, col.darkened(0.4), dark, 0.8, Vector3(0, 0.7, 0))
			Vfx.wave(self, at + Vector3(0, 1, 0), 1.6, col, 0.35, 0.8)
			if kind == 4 and arg == 1: Sfx.play_at(self, at, "abil_igna_kindle_burst", 3.0, 50.0)   # Rekindle: volta
		5: # feixe (atravessa paredes)
			if ex != Vector3.INF:
				Vfx.flash_beam(self, at, ex, 0.75, col.lightened(0.15), 0.5, 2.6)
				Vfx.flash_beam(self, at, ex, 0.22, Color(1, 1, 1), 0.35, 2.0)
				Vfx.wave(self, at, 1.2, col, 0.25, 0.3)
			Sfx.play_at(self, at, "abil_sola_beam", 5.0, 100.0)
		6: # lâmina
			if ex != Vector3.INF:
				view.fx.tracer(at, ex, col.lightened(0.4), 0.025)
				Vfx.flash_beam(self, at, ex, 0.05, col.lightened(0.5), 0.18, 2.4)
			Sfx.play_at(self, at, "abil_kairo_knife_throw", 0.0, 35.0)
		7, 8: # cura (anel verde a subir) e reviver (pilar de luz)
			var hc := Color(0.45, 1.0, 0.7)
			Vfx.ring(self, at - Vector3(0, 0.9, 0), 1.4 if kind == 7 else 3.0, hc, 0.7)
			if kind == 8:
				Vfx.flash_beam(self, at - Vector3(0, 0.2, 0), at + Vector3(0, 9.0, 0), 0.9, hc, 1.1, 2.2)
				Vfx.wave(self, at + Vector3(0, 0.8, 0), 2.6, hc, 0.6, 0.5)
			else:
				_burst(at, tex("light_02"), Color(hc, 0.9), 1.8, 0.8, true)
				Vfx.flash_beam(self, at - Vector3(0, 0.9, 0), at + Vector3(0, 1.4, 0), 0.55, hc, 0.6, 1.6)
			Sfx.play_at(self, at, "abil_bram_mend" if kind == 7 else "abil_bram_secondwind", -1.0 if kind == 7 else 2.0, 35.0)
		9: # revelação: onda da cor do agente
			Vfx.wave(self, at + Vector3(0, 0.6, 0), 7.0 if arg == 0 else 3.0, Color(col, 0.35), 0.55, 0.2)
			Vfx.ring(self, at, 6.0 if arg == 0 else 2.5, col, 0.6, 0.06)
			Sfx.play_at(self, at, "abil_scan_ping", -3.0, 40.0)
			if near or view.is_mate(owner): Sfx.play("abil_reveal", -8.0)
		10: # sismo: poeira e anel no chão (no Faro é o vendaval: rajada clara, sem poeira de pedra)
			if _agent(owner) == "faro":
				_gale(at, owner, col, ex)
				return
			if _agent(owner) == "caju":
				_sand(at, owner, ex)
				return
			var dc := Color(0.62, 0.52, 0.42)
			Vfx.ring(self, at, 5.0 if arg == 0 else 8.0, col.lerp(Color(1.0, 0.7, 0.4), 0.4), 0.5, 0.15)
			for k in (5 if arg == 1 else 3):
				var a2 := randf() * TAU
				Vfx.puff(self, at + Vector3(cos(a2), 0.4, sin(a2)) * randf_range(0.5, 3.0), 2.6, dc, dc.darkened(0.3), 1.0, Vector3(0, 0.9, 0))
			Sfx.play_at(self, at, "abil_tecton_burst", 2.0 if arg == 0 else -2.0, 60.0)
		11: # lançar
			_cast_snd(owner, arg, at, near)
		12: # parede partida
			_burst(at, tex("star_06"), Color(0.75, 1.0, 1.0), 3.2, 0.25, true)
			for k in 4: Vfx.puff(self, at + Vector3(randf_range(-2, 2), randf_range(-0.6, 0.6), randf_range(-0.5, 0.5)), 1.6, Color(0.75, 0.95, 0.95), Color(0.45, 0.7, 0.72), 0.8, Vector3(0, -0.4, 0))
			Vfx.wave(self, at, 2.5, Color(0.7, 1.0, 1.0), 0.3, 0.9)
			Sfx.play_at(self, at, "abil_barrier_break", 3.0, 50.0)
			# como no Valorant: quem partiu a utilidade do inimigo vê «<NOME> DESTROYED» (arg = quem partiu; 0 = servidor antigo)
			if arg != 0 and arg == int(view.me) and not view.is_mate(owner) and view.get("hud") != null:
				var nm := "BARRIER"
				var ag: Dictionary = Data.agent_by_key.get(str(view.roster.get(owner, {}).get("agent", "")), {})
				for k in ag.get("abilities", {}):
					if str(ag.abilities[k].get("kind", "")) in ["barrier", "lighthouse", "bell"]: nm = str(ag.abilities[k].name).to_upper()
				view.hud.util_destroyed(nm)
		13: # enxame (Saba): arg 0 = sai da colmeia, 1 = pica
			var amber := col.lightened(0.15)
			if arg == 0:
				for k in 3: Vfx.puff(self, at + Vector3(randf_range(-0.2, 0.2), 0.2 + k * 0.15, randf_range(-0.2, 0.2)), 0.9, amber, Color(0.25, 0.17, 0.05), 0.6, Vector3(0, 1.2, 0))
				Sfx.play_at(self, at, "abil_saba_release", 0.0, 40.0)
			else:
				_burst(at, tex("star_07"), Color(amber, 1.0), 1.3, 0.18, true)
				Vfx.wave(self, at, 1.1, amber, 0.25, 0.8)
				Sfx.play_at(self, at, "abil_saba_sting", 2.0, 40.0)
		14: # Suzu: arg 0 = o sino toca, 1 = badalada da ultimate, 2 = cascalho pisado a correr
			match arg:
				0:
					_ring_ent(VK_BELL, at)
					Vfx.wave(self, at, 3.0, Color(col, 0.5), 0.5, 0.3)
					Vfx.ring(self, at - Vector3(0, BELL_H, 0), float(_abil_p(owner, "bell").get("r", 10.0)), col, 0.7, 0.05)
					Sfx.play_at(self, at, "abil_suzu_bell", 3.0, 55.0)
				1:
					_ring_ent(VK_TOLL, at)
					var tr := float(_abil_p(owner, "toll").get("r", 26.0))
					Vfx.ring(self, at - Vector3(0, 1.1, 0), tr, col.lightened(0.2), 1.3, 0.025)
					Vfx.wave(self, at + Vector3(0, 2.5, 0), 9.0, Color(col, 0.35), 0.9, 0.2)
					_burst(at + Vector3(0, 3.6, 0), tex("star_06"), Color(col.lightened(0.5), 1.0), 5.0, 0.35, true)
					Sfx.play_at(self, at, "abil_suzu_toll", 6.0, 140.0)
					if view.cam: view.shake(clampf(1.0 - view.cam.global_position.distance_to(at) / tr, 0.0, 1.0) * 0.35)
				_:
					for k in 3: Vfx.puff(self, at + Vector3(randf_range(-0.3, 0.3), 0.08, randf_range(-0.3, 0.3)), 0.7, GRAVEL_COL, GRAVEL_COL.darkened(0.3), 0.5, Vector3(0, 0.6, 0))
					Vfx.ring(self, at, 1.8, col, 0.45, 0.08)
					Sfx.play_at(self, at, "abil_suzu_gravel", 2.0, 45.0)
		15: # Caju: arg 0 = meia-lua (golpe à volta dele), 1 = rasteira a apanhar alguém
			if arg == 0:
				_crescent(at, col)
				Vfx.ring(self, at - Vector3(0, 0.95, 0), float(_abil_p(owner, "spin").get("r", 3.2)), col, 0.35, 0.1)
				for k in 5:
					var a8 := randf() * TAU
					Vfx.puff(self, at + Vector3(cos(a8) * 1.2, -0.85, sin(a8) * 1.2), 1.0, SAND_COL, SAND_COL.darkened(0.35), 0.6, Vector3(cos(a8), 0.4, sin(a8)) * 1.5)
				Sfx.play_at(self, at, "abil_caju_kick", 3.0, 40.0)
			else:
				_burst(at + Vector3(0, 0.4, 0), tex("star_07"), Color(col.lightened(0.3), 1.0), 1.8, 0.2, true)
				for k in 4: Vfx.puff(self, at + Vector3(randf_range(-0.4, 0.4), 0.1, randf_range(-0.4, 0.4)), 1.1, SAND_COL, SAND_COL.darkened(0.35), 0.7, Vector3(0, 1.0, 0))
				Sfx.play_at(self, at, "abil_caju_hit", 3.0, 40.0)

## o sino (ou o grande sino) mais perto de at balança e acende (fx 14)
func _ring_ent(vk: int, at: Vector3) -> void:
	var best: Dictionary = {}
	var bd := 3.0
	for e in ents.values():
		if int(e.vk) != vk: continue
		var d := Vector2(e.pos.x - at.x, e.pos.z - at.z).length()
		if d < bd: bd = d; best = e
	if not best.is_empty(): best["ring"] = _t

## meia-lua do Caju: fita de luz em arco à volta dele, à altura da anca, que roda num instante
func _crescent(at: Vector3, col: Color) -> void:
	var n := 10
	var a0 := randf() * TAU
	for k in n:
		var a1 := a0 + k * (TAU * 0.85 / n)
		var a2 := a1 + TAU * 0.85 / n
		var h1 := 0.1 + 0.5 * sin(PI * k / float(n))
		var p1 := at + Vector3(cos(a1) * 1.5, h1 - 0.2, sin(a1) * 1.5)
		var p2 := at + Vector3(cos(a2) * 1.5, 0.1 + 0.5 * sin(PI * (k + 1) / float(n)) - 0.2, sin(a2) * 1.5)
		Vfx.flash_beam(self, p1, p2, 0.12, col.lightened(0.25), 0.25 + 0.02 * k, 1.8, 0.7)

## areia do Caju: punhado de areia em cone curto para onde olhava (ex = 1 m à frente de at)
func _sand(at: Vector3, owner: int, ex: Vector3) -> void:
	var ang0 := 0.0
	if ex != Vector3.INF: ang0 = atan2(-(ex.x - at.x), -(ex.z - at.z))
	var pp := _abil_p(owner, "conccone")
	var cone := deg_to_rad(float(pp.get("ang", 60.0)))
	var reach := float(pp.get("len", 9.0))
	var eye := at + Vector3(0, 1.4, 0)
	for k in 12:
		var a4 := ang0 + randf_range(-cone, cone) * 0.5
		var dd := Vector3(-sin(a4), randf_range(-0.12, 0.05), -cos(a4))
		var p4 := eye + dd * randf_range(0.8, reach * 0.8)
		Vfx.puff(self, p4, randf_range(1.0, 1.9), SAND_COL, SAND_COL.darkened(0.3), 0.8, dd * 5.0 + Vector3(0, -0.5, 0))
	for k in 5:
		var a5 := ang0 + (float(k) / 4.0 - 0.5) * cone * 0.8
		var d5 := Vector3(-sin(a5), -0.05, -cos(a5))
		Vfx.flash_beam(self, eye + d5 * 0.6, eye + d5 * reach, 0.06, SAND_COL.lightened(0.2), 0.3, 1.2, 0.3)
	Sfx.play_at(self, at, "abil_caju_sand", 3.0, 45.0)

## vendaval do Faro: anel, nuvens claras empurradas ao longo do cone (para onde ele olhava) e a rajada
## ex = um ponto 1 m à frente de at, na direção do cone (o servidor manda-o com o efeito)
func _gale(at: Vector3, owner: int, col: Color, ex: Vector3) -> void:
	var fw := Color(0.82, 0.9, 1.0)
	Vfx.ring(self, at, 6.0, col.lightened(0.4), 0.45, 0.08)
	var ang0: float = 0.0
	if ex != Vector3.INF: ang0 = atan2(-(ex.x - at.x), -(ex.z - at.z))
	var cone := deg_to_rad(float(_abil_p(owner, "conccone").get("ang", 70.0)))
	for k in 14:
		var a4 := ang0 + randf_range(-cone, cone) * 0.5
		var p4 := at + Vector3(-sin(a4), 0.0, -cos(a4)) * randf_range(2.0, 16.0) + Vector3(0, randf_range(0.3, 1.8), 0)
		Vfx.puff(self, p4, 3.4, fw, col.lightened(0.5), 1.0, Vector3(-sin(a4), 0.1, -cos(a4)) * 10.0)
	# riscas de vento ao longo do cone
	for k in 7:
		var a5 := ang0 + (float(k) / 6.0 - 0.5) * cone * 0.9
		var d5 := Vector3(-sin(a5), 0.0, -cos(a5))
		var h5 := randf_range(0.4, 2.0)
		Vfx.flash_beam(self, at + d5 * 1.5 + Vector3(0, h5, 0), at + d5 * randf_range(14.0, 22.0) + Vector3(0, h5 + 0.3, 0), 0.1, fw, 0.55, 1.6, 0.6)
	Sfx.play_at(self, at, "abil_faro_gust", 4.0, 70.0)

## som ao usar: arg = 1..4 (c, q, e, x) vem do servidor; 0 = servidor antigo (som genérico)
func _cast_snd(owner: int, code: int, at: Vector3, near: bool) -> void:
	if code <= 0 or code > 4:
		Sfx.play_at(self, at, "abil_cast", -6.0 if not near else -4.0, 25.0)
		return
	var lst: Array = AGENT_CAST.get(_agent(owner), [])
	if lst.size() < code or str(lst[code - 1]) == "":
		if view and "voice" in view and view.voice: view.voice.cast(owner, code, at)
		return
	var ult := code == 4
	Sfx.play_at(self, at, str(lst[code - 1]), (2.0 if ult else -2.0) + (1.0 if near else 0.0), 70.0 if ult else 35.0)
	if view and "voice" in view and view.voice: view.voice.cast(owner, code, at)

## sprite que cresce e desaparece (um instante)
func _burst(at: Vector3, t: Texture2D, c: Color, size: float, life: float, add: bool) -> void:
	var q := _quad(Vector2(1, 1), _sprite_mat(t, c, add).duplicate())
	add_child(q)
	q.global_position = at
	q.scale = Vector3.ONE * size * 0.4
	q.rotation.z = randf() * TAU
	var m: StandardMaterial3D = q.material_override
	var tw := q.create_tween().set_parallel()
	tw.tween_property(q, "scale", Vector3.ONE * size, life).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_CUBIC)
	tw.tween_property(m, "albedo_color:a", 0.0, life).set_ease(Tween.EASE_IN)
	tw.chain().tween_callback(q.queue_free)

## a linha de a até b passa por um fumo ou por uma parede de gás/fogo? (assistência de mira)
func blocks_view(a: Vector3, b: Vector3) -> bool:
	for id in ents:
		var e: Dictionary = ents[id]
		if float(e.wait) > 0.0: continue
		if e.vk == VK_SMOKE or e.vk == VK_PIT:
			var c: Vector3 = e.pos
			var ab := b - a
			var t := clampf((c - a).dot(ab) / maxf(0.0001, ab.length_squared()), 0.0, 1.0)
			if (a + ab * t).distance_to(c) < float(e.r) * 0.95: return true
		elif e.vk == VK_GASWALL or e.vk == VK_FIREWALL:
			var p0 := Vector2(e.pos.x, e.pos.z)
			var p1 := Vector2(float(e.a), float(e.b))
			if Geometry2D.segment_intersects_segment(Vector2(a.x, a.z), Vector2(b.x, b.z), p0, p1) != null and minf(a.y, b.y) < float(e.pos.y) + 4.5: return true
	return false

## a câmara está dentro de um fumo? (para escurecer o ecrã e esconder o HUD de inimigos)
func smoke_at(p: Vector3) -> float:
	var best := 0.0
	for id in ents:
		var e: Dictionary = ents[id]
		if e.vk != VK_SMOKE and e.vk != VK_PIT: continue
		var d := p.distance_to(e.shown)
		var r: float = (e.node.get_node("sphere") as Node3D).scale.x
		if d < r: best = maxf(best, clampf((r - d) / 0.8, 0.0, 1.0))
	return best
