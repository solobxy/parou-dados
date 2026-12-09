extends Node3D
## Teste das skins (facas Butterfly Midas Noir e Karambit Neon Drift + 4 skins de teste): ids de skins que já não existem (de um perfil guardado no servidor ou no cliente) não podem
## rebentar nada nem mudar o aspeto: loja vazia, coleção, arma na mão (faca e inspeção) e armas dos outros jogadores.
## Uso: godot --headless --path game -- --dev=noskins
var fails := 0

func _ok(c: bool, m: String) -> void:
	if not c:
		fails += 1
		print("NOSKINS FALHOU: ", m)

func _ready() -> void:
	_ok(Data.collections.keys() == ["midas", "synth", "regalia", "redline", "voidglass", "arctic", "lawbringer", "shogun", "abyss"], "coleções: %s" % [Data.collections.keys()])
	_ok(Data.skin_valid("regalia:vanguard") and Data.skin_valid("redline:phase") and Data.skin_valid("arctic:longbow") and Data.skin_valid("voidglass:edge"), "as 4 skins de teste válidas")
	_ok(Data.skin_has_fx("regalia") and Data.skin_has_fx("redline") and Data.skin_has_fx("voidglass") and not Data.skin_has_fx("arctic"), "efeitos e sons só de Premium para cima")
	_ok(Data.skin_valid("midas:edge") and Data.skin_valid("synth:edge"), "skins das facas válidas")
	_ok(not Data.skin_valid("midas:vanguard") and not Data.skin_valid("synth:pulse"), "midas e synth continuam só na faca")
	_ok(Data.skin_weapon_name("midas:edge") == "Butterfly" and Data.skin_weapon_name("synth:edge") == "Karambit", "nomes das facas")
	var stale := ["velha:vanguard", "antiga:edge", "extinta:pulse", "", "x", "a:b:c"]
	for s in stale: _ok(not Data.skin_valid(s), "skin_valid(%s)" % s)
	_ok(Data.skin_price("velha:vanguard") == 0, "skin_price")
	# armas: uma skin removida dá exatamente o aspeto de origem (material cozido), não um acabamento a meio
	for k in ["vanguard", "edge", "pulse"]:
		var a := WeaponModels.make(k, "")
		var b := WeaponModels.make(k, "velha:" + k)
		var ma: Material = null; var mb: Material = null
		for mi in a.find_children("*", "MeshInstance3D", true, false): ma = (mi as MeshInstance3D).get_surface_override_material(0); break
		for mi in b.find_children("*", "MeshInstance3D", true, false): mb = (mi as MeshInstance3D).get_surface_override_material(0); break
		_ok(ma != null and ma == mb, "material de origem para " + k)
		a.free(); b.free()
	_ok(WeaponModels.tracer_color("velha:vanguard") == WeaponModels.tracer_color(""), "tracejante")
	# mão: faca e arma com ids antigos, inspeção da faca de origem e da arma
	var cam := Camera3D.new(); add_child(cam)
	var va := ViewArms.new(Data.agent_by_key["kairo"].look)
	cam.add_child(va)
	va.skins = {"edge": "antiga:edge", "pulse": "extinta:pulse"}
	for k in ["edge", "pulse", "vanguard"]:
		va.key = k
		va._set_item()
		_ok(va.item != null and va.item.get_child_count() > 0, "arma na mão " + k)
		va.inspect()
		for i in 40: va._process(0.05)
		va.recoil(1.0); va.reload(2.0)
		for i in 20: va._process(0.05)
	# facas com skin válida (Butterfly e Karambit): formas, voltas da inspeção e sacar, sem falhas
	for sk in ["midas:edge", "synth:edge"]:
		va.skins = {"edge": sk}
		va.key = "edge"
		va._set_item()
		_ok(va.item != null and str(va.item.get_meta("form", "")).begins_with("knife_"), "forma da faca " + sk)
		for iv in 3:
			va._ivar = iv
			va.inspect()
			for i in 60: va._process(0.05)
		va.swing(0.4)
		for i in 10: va._process(0.05)
	# MatchView: o roster com skins antigas fica sem skins
	var mv := MatchView.new()
	mv.roster = {1: {"pid": 1, "team": 0, "skins": {"edge": "antiga:edge", "pulse": "extinta:pulse"}}}
	_ok(mv._skins_of(1).is_empty(), "_skins_of filtra ids antigos")
	# perfil da v25 com a Midas Noir na Vandal e no Phantom (já não existe) e na faca (continua): só a faca fica
	mv.roster = {1: {"pid": 1, "team": 0, "skins": {"vanguard": "midas:vanguard", "phase": "synth:phase", "edge": "midas:edge"}}}
	_ok(mv._skins_of(1).size() == 1 and mv._skins_of(1).has("edge"), "_skins_of só deixa a faca")
	mv.free()
	# loja vazia (servidor sem coleções) e com uma coleção que o cliente não tem
	for data in [{"t": "store", "prism": 100, "owned": [], "featured": null, "daily": [], "dailyEndsIn": 100},
			{"t": "store", "prism": 100, "owned": ["velha:vanguard"], "featured": {"col": "velha", "items": [], "price": 0, "full": 0, "endsIn": 5}, "daily": [], "dailyEndsIn": 100}]:
		var st := StoreScreen.new()
		add_child(st)
		st.data = data
		st._build()
		st._process(0.1)
		st.queue_free()
	# coleção com um perfil antigo (possui e tem equipadas skins que já não existem)
	Net.profile = {"owned": ["velha:vanguard", "antiga:edge"], "equipped": {"vanguard": "velha:vanguard", "edge": "antiga:edge"}}
	var cs := CollectionScreen.new()
	add_child(cs)
	await get_tree().process_frame
	cs._open("vanguard")
	await get_tree().process_frame
	cs._open("edge")
	await get_tree().process_frame
	_ok(cs.sel_skin == "", "coleção sem skin selecionada")
	cs.queue_free()
	print("NOSKINS ", "OK" if fails == 0 else "FALHOU %d" % fails)
	get_tree().quit(0 if fails == 0 else 1)
