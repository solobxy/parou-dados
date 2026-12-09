extends Node
## Teste com servidor: na coleção, escolher uma variante por desbloquear, carregar em UNLOCK (gasta Radianite no
## servidor), depois EQUIP (fica a variante equipada). Precisa de uma conta com a skin e Radianite suficiente.
## Uso: godot --path . -- --dev=chromaflow --server=ws://127.0.0.1:PORT/srv/ws --key=... [--chroma=phase:redline:venom]
var cs: CollectionScreen
var step := 0
var t := 0.0
var weapon := "phase"
var skin := "redline:phase"
var vid := "venom"
var rad0 := 0

func _ready() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--chroma="):
			var p := a.substr(9).split(":")
			weapon = p[0]; skin = p[1] + ":" + p[0]; vid = p[2]

func _fail(m: String) -> void:
	print("CHROMAFLOW FALHOU: ", m)
	get_tree().quit(1)

func _process(d: float) -> void:
	t += d
	match step:
		0:
			if not Net.profile.has("owned"): return
			if not (Net.profile.owned as Array).has(skin): return _fail("a conta não tem " + skin)
			rad0 = CollectionScreen.rad()
			cs = CollectionScreen.new()
			add_child(cs)
			cs._open(weapon)
			cs.sel_skin = skin; cs.sel_var = vid
			cs._fill_list()
			var cost := int(Data.variant_def(skin.split(":")[0], vid).cost)
			if CollectionScreen.has_variant(skin, vid): return _fail("a variante já estava desbloqueada")
			if not cs.equip_b.text.begins_with("UNLOCK") or cs.equip_b.disabled != (rad0 < cost): return _fail("botão: " + cs.equip_b.text)
			cs.equip_b.pressed.emit()
			step = 1; t = 0.0
		1:
			if CollectionScreen.has_variant(skin, vid):
				var cost := int(Data.variant_def(skin.split(":")[0], vid).cost)
				if CollectionScreen.rad() != rad0 - cost: return _fail("Radianite %d → %d" % [rad0, CollectionScreen.rad()])
				if cs.equip_b.text != "EQUIP": return _fail("depois de desbloquear o botão diz " + cs.equip_b.text)
				print("desbloqueada: ", skin, ":", vid, "  Radianite ", rad0, " → ", CollectionScreen.rad())
				cs.equip_b.pressed.emit()
				step = 2; t = 0.0
			elif t > 5.0: return _fail("o servidor não desbloqueou")
		2:
			if CollectionScreen.variant_for(skin) == vid and str(Net.profile.equipped.get(weapon, "")) == skin:
				if cs.equip_b.text != "EQUIPPED": return _fail("depois de equipar o botão diz " + cs.equip_b.text)
				if CollectionScreen.with_variant(skin) != skin + ":" + vid: return _fail("with_variant")
				print("CHROMAFLOW OK: equipada ", CollectionScreen.with_variant(skin))
				get_tree().quit(0)
			elif t > 5.0: _fail("o servidor não equipou")
