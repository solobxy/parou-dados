extends Node3D
## Marcas de bala e traçantes vistos como no jogo: uma rajada minha (traçante neutro) e uma inimiga de lado (traçante
## quente) contra uma caixa escura e uma parede clara; fotogramas com o rasto a desvanecer e as marcas que ficam, de
## perto (3 m) e de longe (12 m). Uso: xvfb-run -a godot --path . --resolution 1280x720 -- --dev=feelfx [--out=/pasta]
var cam: Camera3D
var fx: Fx
var out := "/home/claude/shots/feel"

func _ready() -> void:
	for a in OS.get_cmdline_user_args(): if a.begins_with("--out="): out = a.substr(6)
	DirAccess.make_dir_recursive_absolute(out)
	var lv := Level.new(); add_child(lv); lv.build(Data.map, 1)
	cam = Camera3D.new(); cam.fov = 103; cam.keep_aspect = Camera3D.KEEP_WIDTH; cam.near = 0.02
	add_child(cam); cam.current = true
	fx = Fx.new(); add_child(fx)
	# caixa de madeira escura do spawn dos atacantes (38,1..40,3 × 11,4..13,5) vista a ~12 m, depois a ~3 m
	var box := Vector3(39.2, 0.9, 12.45)
	var far := Vector3(51.0, 1.62, 13.4)
	cam.position = far
	cam.look_at(box, Vector3.UP)
	await get_tree().create_timer(1.2).timeout
	Engine.time_scale = 0.1
	# a minha rajada: 10 tiros num leque pequeno na caixa
	for i in 10:
		var tgt := box + Vector3(0.0, randf_range(-0.45, 0.6), randf_range(-0.7, 0.7))
		_shot(far + Vector3(-0.3, -0.25, 0.25), cam.position, tgt, Color(1.0, 0.93, 0.75), false)
	# rajada inimiga de lado (de um ponto à esquerda, a 15 m), na parede atrás
	var foe := Vector3(41.5, 1.4, 1.0)
	for i in 6:
		var tgt2 := Vector3(46.0 + randf_range(-1.5, 1.5), randf_range(0.6, 2.2), 19.54)
		_shot(foe, foe, tgt2, Color(1.0, 0.93, 0.75).lerp(MatchView.ENEMY_TRACER, 0.6), true)
	for w in [[0.02, "fx_trace_a"], [0.12, "fx_trace_b"], [0.3, "fx_trace_c"]]:
		await get_tree().create_timer(float(w[0])).timeout
		await _snap(w[1])
	Engine.time_scale = 1.0
	await get_tree().create_timer(0.8).timeout
	await _snap("fx_holes_far")
	cam.position = box + Vector3(3.2, 0.5, 0.6)
	cam.look_at(box, Vector3.UP)
	await get_tree().create_timer(0.5).timeout
	await _snap("fx_holes_near")
	cam.position = Vector3(46.0, 1.5, 16.0)
	cam.look_at(Vector3(46.0, 1.4, 19.54), Vector3.UP)
	await get_tree().create_timer(0.5).timeout
	await _snap("fx_holes_wall")
	print("FEELFX OK")
	get_tree().quit()

func _shot(muzzle: Vector3, o: Vector3, tgt: Vector3, col: Color, remote: bool) -> void:
	var dir := (tgt - o).normalized()
	var t := Data.world.ray(o.x, o.y, o.z, dir.x, dir.y, dir.z, 200.0)
	if t == INF: return
	var end := o + dir * t
	fx.tracer(muzzle, end, col, 0.013)
	fx.impact(end, MatchView.surface_normal(o, end), 1)

func _snap(nm: String) -> void:
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png("%s/%s.png" % [out, nm])
