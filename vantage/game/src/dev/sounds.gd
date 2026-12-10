extends Node3D
## Teste dos sons: cada nome usado no jogo tem ficheiro, e cada agente toca os seus ao usar habilidades,
## ao aparecerem no mapa e nos efeitos de um instante (sem servidor). Uso: godot --headless --path game -- --dev=sounds
class Stub extends Node:
	var roster := {}
	var T := 128.0
	var me := 1
	var fx: Fx
	var cam: Camera3D
	func is_mate(_p) -> bool: return true
	func shake(_k) -> void: pass

var missing: Array[String] = []
var played := {}

func _need(n: String) -> void:
	if n == "": return
	played[n] = true
	if Sfx.stream(n) == null and not missing.has(n): missing.append(n)

func _ready() -> void:
	# 1) nomes fixos usados no código
	for n in ["ult_ready", "round_start", "spike_planted", "spike_defused", "spike_explode", "spike_beep", "abil_stun",
		"kill_1", "kill_2", "kill_3", "kill_4", "kill_5", "kill_head", "hit", "head", "knife", "knife_hit", "flyby",
		"lock", "max", "round_lose", "bong", "victory", "defeat", "confirm", "step", "impact", "casing",
		"abil_flashpop", "abil_igna_kindle_burst", "abil_sola_beam",
		"abil_kairo_knife_throw", "abil_bram_mend", "abil_bram_secondwind", "abil_scan_ping", "abil_reveal",
		"abil_tecton_burst", "abil_barrier_break", "abil_cast", "abil_boom", "abil_sola_shock_boom",
		"abil_riot_finale_boom", "abil_riot_cluster_boom", "abil_riot_rollie_boom", "abil_riot_sub_boom",
		"abil_faro_gust", "abil_saba_release", "abil_saba_sting",
		"abil_suzu_bell", "abil_suzu_toll", "abil_suzu_gravel", "abil_caju_kick", "abil_caju_hit", "abil_caju_sand"]:
		_need(n)
	# narradora (AgentVoice.ANN)
	for k in AgentVoice.ANN: _need("vo_ann_" + k)
	# 2) armas: tiro perto e longe, sacar e recarregar por classe
	for w in Data.weapons:
		if str(w.cls) != "melee": _need("shot_" + str(w.key)); _need("shot_" + str(w.key) + "_far")
		_need("equip_" + str(w.cls))
		if str(w.cls) != "melee":
			_need("reload_out_" + str(w.cls)); _need("reload_in_" + str(w.cls))
	# 3) skins: sacar, abate e camada do tiro de cada coleção
	for k in Data.collections:
		if not Data.skin_has_fx(k): continue   # Select/Deluxe: sem sons próprios
		for s in ["equip", "kill", "layer"]: _need("skin_%s_%s" % [k, s])
		# banner de kill próprio (as coleções com efeito de kill): 5 níveis + headshot
		if str(Data.collections[k].get("kill", "none")) != "none":
			for lv in range(1, 6): _need("kb_%s_%d" % [k, lv])
			_need("kb_%s_hs" % k)
	# 3b) falas de cada agente
	for a in Data.agents:
		for kk in AgentVoice.KEYS: _need("vo_%s_%s" % [a.key, kk])
	# 3c) música (faixas e toques curtos)
	for path in Music.TRACKS.values() + Music.STINGS.values():
		played[path] = true
		if not ResourceLoader.exists(str(path)) and not missing.has(path): missing.append(path)
	# 4) tabelas das habilidades
	for v in AbilitiesView.SPAWN_SND.values(): _need(str(v[0]))
	for v in AbilitiesView.AGENT_SPAWN.values(): _need(str(v[0]))
	for v in AbilitiesView.LOOP_SND.values(): _need(str(v[0]))
	for lst in AbilitiesView.AGENT_CAST.values():
		for n in lst: _need(str(n))
	# cada agente do jogo tem entrada nos sons de lançar
	for a in Data.agents:
		if not AbilitiesView.AGENT_CAST.has(str(a.key)): missing.append("AGENT_CAST:" + str(a.key))
	# 5) caminho real: cada agente, cada tipo de entidade e cada efeito (apanha erros de código)
	var stub := Stub.new(); add_child(stub)
	stub.fx = Fx.new(); add_child(stub.fx)
	var cam := Camera3D.new(); add_child(cam); stub.cam = cam
	var pid := 1
	for a in Data.agents:
		stub.roster[pid] = {"agent": str(a.key), "team": 0}
		pid += 1
	var av := AbilitiesView.new(); av.view = stub; add_child(av)
	for owner in stub.roster:
		for vk in range(1, 36):
			var e := {"vk": vk, "owner": owner, "pos": Vector3(0, 1, -5), "r": 1.0, "node": Node3D.new()}
			av.add_child(e.node)
			av._sounds(e, vk)
		for kind in range(1, 16):
			for arg in [0, 1, 2, 3, 4, 35, 60, 70]:
				av.fx(kind, owner, Vector3(0, 1, -5), arg, Vector3(0, 1, -20))
	print("SONS verificados: ", played.size())
	if missing.is_empty(): print("SONS OK")
	else: print("SONS EM FALTA: ", missing)
	get_tree().quit(0 if missing.is_empty() else 1)
