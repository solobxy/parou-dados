extends SceneTree
var city: City
var cam: Camera3D
var shots := [
	["aerial", Vector3(60, 140, 200), Vector3(0, 0, 0)],
	["street", Vector3(-1, 1.7, 30), Vector3(-1, 3, -40)],
	["corner", Vector3(30, 12, 40), Vector3(0, 6, 0)],
]
var i := 0
var frames := 0
func _init():
	var env := WorldEnvironment.new(); var e := Environment.new()
	var sky := Sky.new(); var ps := ProceduralSkyMaterial.new(); sky.sky_material = ps; e.sky = sky; e.background_mode = Environment.BG_SKY
	e.ambient_light_source = Environment.AMBIENT_SOURCE_SKY; e.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	env.environment = e; root.add_child(env)
	var sun := DirectionalLight3D.new(); sun.rotation_degrees = Vector3(-40, 35, 0); sun.shadow_enabled = true; sun.directional_shadow_max_distance = 120; root.add_child(sun)
	city = City.new(); root.add_child(city); city.load_city()
	cam = Camera3D.new(); cam.far = 1500; root.add_child(cam)
	var t := Time.get_ticks_msec()
	await city.build_all_near(Vector3(0, 0, 0))
	print("built near in ", Time.get_ticks_msec() - t, " ms, chunks ", city.ready_chunks)
	_place()
func _place():
	cam.look_at_from_position(shots[i][1], shots[i][2])
	city.focus = shots[i][1]
func _process(_d):
	frames += 1
	if frames % 12 == 0:
		root.get_viewport().get_texture().get_image().save_png("/tmp/city_%s.png" % shots[i][0]); print("SHOT ", shots[i][0])
		i += 1
		if i >= shots.size(): quit(); return false
		_place()
	return false
