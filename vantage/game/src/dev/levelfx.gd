extends Node
## Teste dos níveis das skins no cliente (sem servidor): o que cada nível liga (brilho do modelo, traçante, clarão,
## floreado, efeito de abate), skins sem níveis (Select/Deluxe) e o roster da partida com "lv".
## Uso: godot --headless --path . -- --dev=levelfx
var fails := 0

func _ok(c: bool, m: String) -> void:
	print(("OK    " if c else "FALHA ") + m)
	if not c: fails += 1

func _ready() -> void:
	_ok(Data.level_max() == 4 and Data.level_defs().size() == 4, "4 níveis nos dados")
	_ok(Data.fx_level("glow") == 2 and Data.fx_level("tracer") == 2 and Data.fx_level("flash") == 2 and Data.fx_level("sound") == 2, "nível 2: brilho, traçante, clarão, sons")
	_ok(Data.fx_level("flourish") == 3 and Data.fx_level("equip") == 3, "nível 3: floreado e som de sacar")
	_ok(Data.fx_level("kill") == 4 and Data.fx_level("banner") == 4, "nível 4: efeito de abate e emblema")
	_ok(Data.skin_has_levels("redline") and not Data.skin_has_levels("arctic") and not Data.skin_has_levels("ember"), "níveis só nas Premium+")
	_ok(not Data.skin_fx_at("arctic", 4, "kill") and Data.skin_fx_at("redline", 4, "kill") and not Data.skin_fx_at("redline", 3, "kill"), "skin_fx_at")
	# modelo: nível 1 sem luz, nível 2 com
	var b1 := WeaponModels.baked_material("redline:phase", "phase_redline", 1)
	var b2 := WeaponModels.baked_material("redline:phase", "phase_redline", 2)
	_ok(b1 != null and b2 != null and b1 != b2, "materiais diferentes por nível")
	if b1 and b2:
		_ok(b1.get_shader_parameter("glow") == Color.BLACK and float(b1.get_shader_parameter("emit")) == 0.0, "nível 1: modelo cozido sem luz")
		_ok(b2.get_shader_parameter("glow") != Color.BLACK and float(b2.get_shader_parameter("emit")) > 0.0, "nível 2: modelo cozido com luz")
	_ok(float(WeaponModels.material("synth:edge", 4, 1).get_shader_parameter("emit")) == float(WeaponModels.material("synth:edge", 4, 4).get_shader_parameter("emit")), "Deluxe igual em qualquer nível")
	_ok(float(WeaponModels.material("redline:phase", 4, 1).get_shader_parameter("emit")) == 0.0, "zonas no nível 1 sem luz")
	_ok(WeaponModels.finish_of("redline:phase").get("emit") == WeaponModels.finish_of("redline:phase", 4).get("emit"), "sem nível = nível máximo")
	# traçante e clarão
	var std := WeaponModels.tracer_color("")
	_ok(WeaponModels.tracer_color("redline:phase", 1) == std and WeaponModels.tracer_color("redline:phase", 2) != std, "traçante com cor só no nível 2+")
	_ok(WeaponModels.tracer_color("redline:phase:cobalt", 2) == Color("#4ab0ff"), "traçante da variante no nível 2")
	_ok(WeaponModels.flash_color("redline:phase", 1).a == 0.0 and WeaponModels.flash_color("redline:phase", 2).a > 0.0, "clarão com cor só no nível 2+")
	_ok(WeaponModels.flash_color("arctic:phase", 4).a == 0.0, "Select sem clarão de cor")
	# braços: floreado só no 3+
	var va := ViewArms.new(Data.agents[0].look)
	add_child(va)
	va.skins = {"phase": "redline:phase", "longbow": "arctic:longbow"}
	va.levels = {"phase": 2}
	_ok(not va._has_flourish("phase"), "nível 2: sem floreado")
	va.levels = {"phase": 3}
	_ok(va._has_flourish("phase"), "nível 3: floreado")
	va.levels = {}
	_ok(va._has_flourish("phase") and not va._has_flourish("longbow"), "sem níveis = máximo; Select nunca")
	va.queue_free()
	print("LEVELFX " + ("OK" if fails == 0 else "FALHOU %d" % fails))
	get_tree().quit(0 if fails == 0 else 1)
