extends Node
## Ícones das armas: renders dos próprios modelos 3D (de lado), não desenhos.
## silhouette = branco liso (kill feed, HUD); senão a cores com a skin (loja, coleção).

var cache := {}
var _busy := false
var _queue: Array = []
var _node: Node

func get_icon(key: String, skin := "", silhouette := true, size := Vector2i(256, 96)) -> Texture2D:
	var k := "%s|%s|%s|%dx%d" % [key, skin, silhouette, size.x, size.y]
	if cache.has(k): return cache[k]
	# silhuetas já feitas (tools: --dev=bakeicons): sem esperar pelo render, que nos telemóveis fracos demora
	if silhouette and skin == "" and size == Vector2i(256, 96):
		var bp := "res://assets/icons/weapons/%s.png" % key
		if ResourceLoader.exists(bp):
			cache[k] = load(bp)
			return cache[k]
	var tex := ImageTexture.new()
	cache[k] = tex
	# silhuetas (HUD, kill feed) passam à frente das miniaturas a cores da loja/coleção
	if silhouette: _queue.push_front([k, key, skin, silhouette, size, tex])
	else: _queue.append([k, key, skin, silhouette, size, tex])
	_pump()
	return tex

func idle() -> bool: return not _busy and _queue.is_empty()

## Render sem ler os ficheiros feitos (para os refazer).
func render_now(key: String) -> ImageTexture:
	var tex := ImageTexture.new()
	_queue.push_front(["bake|" + key, key, "", true, Vector2i(256, 96), tex])
	_pump()
	return tex

func _pump() -> void:
	if _busy or _queue.is_empty(): return
	var tree := get_tree()
	_busy = true
	var job: Array = _queue.pop_front()
	var vp := SubViewport.new()
	vp.size = job[4]
	vp.transparent_bg = true
	vp.own_world_3d = true
	vp.msaa_3d = Viewport.MSAA_4X
	vp.render_target_update_mode = SubViewport.UPDATE_ONCE
	add_child(vp)
	var w := WeaponModels.make(job[1], job[2])
	w.rotation_degrees = Vector3(0, 90, 0)
	vp.add_child(w)
	if job[3]:
		var m := StandardMaterial3D.new()
		m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		m.albedo_color = Color(0.93, 0.91, 0.88)
		for mi in w.find_children("*", "MeshInstance3D", true, false):
			for s in (mi as MeshInstance3D).mesh.get_surface_count(): (mi as MeshInstance3D).set_surface_override_material(s, m)
	else:
		var sun := DirectionalLight3D.new()
		sun.rotation_degrees = Vector3(-35, 30, 0)
		sun.light_energy = 1.5
		vp.add_child(sun)
		var fill := DirectionalLight3D.new()
		fill.rotation_degrees = Vector3(-10, 210, 0)
		fill.light_energy = 0.7
		fill.light_color = Color(0.7, 0.85, 1.0)
		vp.add_child(fill)
		var env := WorldEnvironment.new()
		var e := Environment.new()
		e.background_mode = Environment.BG_CLEAR_COLOR
		e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
		e.ambient_light_color = Color(0.55, 0.6, 0.7)
		e.ambient_light_energy = 0.7
		e.tonemap_mode = Environment.TONE_MAPPER_FILMIC
		# céu só para reflexos, senão os metais (ouro, níquel) saem pretos nas miniaturas
		var sky := Sky.new(); var skm := ProceduralSkyMaterial.new()
		skm.sky_top_color = Color(0.55, 0.62, 0.75); skm.sky_horizon_color = Color(0.85, 0.85, 0.88)
		skm.ground_bottom_color = Color(0.18, 0.18, 0.2); skm.ground_horizon_color = Color(0.6, 0.6, 0.62)
		sky.sky_material = skm; e.sky = sky
		e.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
		env.environment = e
		vp.add_child(env)
	# enquadrar pela caixa da arma
	var aabb := AABB()
	var first := true
	for mi in w.find_children("*", "MeshInstance3D", true, false):
		var a: AABB = (mi as MeshInstance3D).get_aabb()
		a = (w.transform * (mi as MeshInstance3D).transform) * a
		aabb = a if first else aabb.merge(a)
		first = false
	var cam := Camera3D.new()
	cam.projection = Camera3D.PROJECTION_ORTHOGONAL
	var c := aabb.get_center()
	var asp := float(job[4].x) / float(job[4].y)
	cam.size = maxf(aabb.size.y * 1.12, aabb.size.x / asp * 1.08)
	cam.keep_aspect = Camera3D.KEEP_HEIGHT
	cam.position = Vector3(c.x, c.y, 2.0)
	vp.add_child(cam)
	cam.current = true
	await tree.process_frame
	await tree.process_frame
	await RenderingServer.frame_post_draw
	var img := vp.get_texture().get_image()
	(job[5] as ImageTexture).set_image(img)
	vp.queue_free()
	_busy = false
	_pump()
