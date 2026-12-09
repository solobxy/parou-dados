extends Node
## Teste com servidor: na coleção, escolher o nível a seguir ao que a skin tem, carregar em UNLOCK LEVEL (gasta Radianite
## no servidor), depois escolher um nível mais baixo e EQUIP (fica esse nível a mostrar). Também confere que saltar um
## nível deixa o botão desligado. Precisa de uma conta com a skin (Premium+), num nível abaixo do 3, e Radianite suficiente.
## Uso: godot --path . -- --dev=levelflow --server=ws://127.0.0.1:PORT/ws --key=... [--lvskin=phase:redline]
var cs: CollectionScreen
var step := 0
var t := 0.0
var weapon := "phase"
var skin := "redline:phase"
var want := 0
var rad0 := 0

func _ready() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--lvskin="):
			var p := a.substr(9).split(":")
			weapon = p[0]; skin = p[1] + ":" + p[0]

func _fail(m: String) -> void:
	print("LEVELFLOW FALHOU: ", m)
	get_tree().quit(1)

func _process(d: float) -> void:
	t += d
	match step:
		0:
			if not Net.profile.has("owned"): return
			if not (Net.profile.owned as Array).has(skin): return _fail("a conta não tem " + skin)
			if not CollectionScreen.has_levels(skin): return _fail(skin + " não tem níveis")
			var own := CollectionScreen.level_owned(skin)
			if own >= Data.level_max() - 1: return _fail("a skin já está no nível %d" % own)
			want = own + 1
			rad0 = CollectionScreen.rad()
			cs = CollectionScreen.new()
			add_child(cs)
			cs._open(weapon)
			cs.sel_skin = skin; cs.sel_var = CollectionScreen.variant_for(skin)
			# saltar um nível: botão desligado
			cs.sel_lv = want + 1
			cs._fill_list()
			if not cs.equip_b.disabled or not cs.equip_b.text.ends_with("FIRST"): return _fail("saltar nível: " + cs.equip_b.text)
			cs.sel_lv = want
			cs._fill_list()
			var cost := int(Data.level_def(want).cost)
			if not cs.equip_b.text.begins_with("UNLOCK LEVEL %d" % want) or cs.equip_b.disabled != (rad0 < cost): return _fail("botão: " + cs.equip_b.text)
			if cs.lv_box.get_child_count() < Data.level_max() + 1: return _fail("trilho dos níveis incompleto")
			cs.equip_b.pressed.emit()
			step = 1; t = 0.0
		1:
			if CollectionScreen.level_owned(skin) == want:
				var cost := int(Data.level_def(want).cost)
				if CollectionScreen.rad() != rad0 - cost: return _fail("Radianite %d → %d" % [rad0, CollectionScreen.rad()])
				if CollectionScreen.level_shown(skin) != want: return _fail("depois de comprar mostra o nível %d" % CollectionScreen.level_shown(skin))
				print("comprado: ", skin, " nível ", want, "  Radianite ", rad0, " → ", CollectionScreen.rad())
				# mostrar o nível 1 na partida
				cs.sel_lv = 1
				cs._fill_list()
				if cs.equip_b.text != "EQUIP": return _fail("nível 1 escolhido, o botão diz " + cs.equip_b.text)
				cs.equip_b.pressed.emit()
				step = 2; t = 0.0
			elif t > 15.0: return _fail("o servidor não desbloqueou")
		2:
			if CollectionScreen.level_shown(skin) == 1 and str(Net.profile.equipped.get(weapon, "")) == skin:
				if cs.equip_b.text != "EQUIPPED": return _fail("depois de equipar o botão diz " + cs.equip_b.text)
				print("LEVELFLOW OK: ", skin, " com o nível ", CollectionScreen.level_owned(skin), ", a mostrar o 1")
				get_tree().quit(0)
			elif t > 15.0: _fail("o servidor não equipou o nível")
