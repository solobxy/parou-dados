extends Node
## Teste da narradora: em que momento sai cada fala (ronda 1, match point, última ronda, 2/3/4 abates, ace, vitória).
## Uso: godot --headless --path game -- --dev=announcer
var fails := 0

func _ok(c: bool, m: String) -> void:
	if not c: fails += 1; print("NARRADORA FALHOU: ", m)

func _said(v: AgentVoice) -> String:
	if v._ann_player == null or v._ann_player.stream == null: return ""
	return v._ann_player.stream.resource_path.get_file().trim_prefix("vo_ann_").trim_suffix(".ogg")

func _case(setup: Callable, want: String, label: String) -> void:
	var v := AgentVoice.new(); add_child(v)
	var fake := Node3D.new(); fake.set_script(null); add_child(fake)
	setup.call(v)
	await get_tree().create_timer(0.9).timeout
	_ok(_said(v) == want, "%s: esperava '%s', saiu '%s'" % [label, want, _said(v)])
	v.queue_free(); fake.queue_free()

func _ready() -> void:
	await _case(func(v): v.round_announce(1, [0, 0]), "round1", "ronda 1")
	await _case(func(v): v.round_announce(7, [3, 3]), "", "ronda normal")
	await _case(func(v): v.round_announce(18, [12, 5]), "matchpoint", "match point (eles)")
	await _case(func(v): v.round_announce(18, [5, 12]), "matchpoint", "match point (nós)")
	await _case(func(v): v.round_announce(24, [12, 12]), "lastround", "última ronda")
	await _case(func(v): v.announce("plant"), "plant", "spike plantada")
	await _case(func(v): v.announce("defuse"), "defuse", "spike desarmada")
	await _case(func(v): v.announce("nada"), "", "chave desconhecida")
	# abates do próprio jogador (com uma vista falsa: só o que o AgentVoice lê)
	var gs := GDScript.new()
	gs.source_code = "extends Node3D\nvar me := 1\nvar roster := {1: {\"agent\": \"kovac\"}}\nfunc is_mate(p): return false\n"
	gs.reload()
	for c in [[2, 5, "2k"], [3, 5, "3k"], [4, 5, "4k"], [5, 5, "ace"], [1, 5, ""]]:
		await _case(func(v):
			var fv := Node3D.new(); fv.set_script(gs); v.add_child(fv); v.view = fv
			v.my_kill(c[0], c[1]), c[2], "%d abates" % c[0])
	await _case(func(v):
		var fv := Node3D.new(); fv.set_script(gs); v.add_child(fv); v.view = fv
		v.match_over(true), "victory", "vitória")
	await _case(func(v):
		var fv := Node3D.new(); fv.set_script(gs); v.add_child(fv); v.view = fv
		v.match_over(false), "defeat", "derrota")
	for k in AgentVoice.ANN: _ok(Sfx.stream("vo_ann_" + k) != null, "ficheiro vo_ann_" + k)
	print("NARRADORA OK" if fails == 0 else "NARRADORA: %d falhas" % fails)
	get_tree().quit(0 if fails == 0 else 1)
