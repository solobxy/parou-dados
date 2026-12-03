class_name Level
extends Node3D
## Constrói o mapa greybox a partir das caixas do JSON: uma malha por material, luz, céu e marcas dos sites.

## Paleta própria do LUMEN (cidade mediterrânica ao fim da tarde): areia quente, terracota, creme, teal.
## [textura, cor, repetições/m, cor da textura (0-1), força do detalhe, luminância média, rodapé (m)]
const MATS := {
	0: ["paving", "8f877a", 0.33, 0.0, 0.55, 0.607, 0.0],        # chão
	1: ["plaster", "dcc8a6", 0.5, 0.0, 0.45, 0.831, 1.0],        # paredes (rodapé de pedra)
	2: ["concrete", "ece2d0", 0.5, 0.0, 0.35, 0.723, 0.0],       # remates
	3: ["wood_crate", "d7a46a", 0.9, 0.75, 0.5, 0.298, 0.0],     # caixas de madeira
	4: ["metal_teal", "5f9e98", 0.6, 0.3, 0.35, 0.35, 0.0],       # metal pintado (teal)
	5: ["paving", "b0806a", 0.33, 0.0, 0.55, 0.607, 0.0],        # chão do site A (terracota)
	6: ["paving", "8c8e92", 0.33, 0.0, 0.55, 0.607, 0.0],        # chão do site B (ardósia)
	7: ["cobble", "998672", 0.45, 0.0, 0.6, 0.56, 0.0],          # spawn atacantes
	8: ["cobble", "7b8790", 0.45, 0.0, 0.6, 0.56, 0.0],          # spawn defensores
	9: ["planks", "b08a62", 0.6, 0.6, 0.5, 0.317, 0.0],          # plataformas e escadas
	10: ["cobble", "958b7a", 0.45, 0.0, 0.6, 0.56, 0.0],         # mid
}
const FLOORS := [0, 5, 6, 7, 8, 10]

var env: WorldEnvironment
var sun: DirectionalLight3D
var barriers := {}

func build(map: Dictionary, quality: int) -> void:
	var by_mat := {}
	for b in map.boxes:
		var m := int(b[6])
		if not by_mat.has(m): by_mat[m] = []
		by_mat[m].append(b)
	var shader: Shader = load("res://assets/shaders/world.gdshader")
	var band: Texture2D = load("res://assets/tex/stone_blocks.jpg")
	for m in by_mat:
		var st := SurfaceTool.new()
		st.begin(Mesh.PRIMITIVE_TRIANGLES)
		for b in by_mat[m]: _box(st, b, m in FLOORS)
		var mesh := st.commit()
		var mi := MeshInstance3D.new()
		mi.mesh = mesh
		var d: Array = MATS.get(m, MATS[1])
		var mat := ShaderMaterial.new()
		mat.shader = shader
		mat.set_shader_parameter("tex", load("res://assets/tex/%s.jpg" % d[0]))
		mat.set_shader_parameter("band_tex", band)
		mat.set_shader_parameter("tint", Color(d[1]))
		mat.set_shader_parameter("band_tint", Color("cbb291"))
		mat.set_shader_parameter("scale", d[2])
		mat.set_shader_parameter("tex_color", d[3])
		mat.set_shader_parameter("detail", d[4])
		mat.set_shader_parameter("avg_lum", d[5])
		mat.set_shader_parameter("band_h", d[6])
		mat.set_shader_parameter("is_floor", 1.0 if m in FLOORS else 0.0)
		mat.set_shader_parameter("ao_floor", 0.0 if m in FLOORS else 0.2)
		mat.set_shader_parameter("rough", 0.55 if m == 4 else 0.88)
		mi.material_override = mat
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF if m in FLOORS else GeometryInstance3D.SHADOW_CASTING_SETTING_ON
		add_child(mi)
	_site_marks(map)
	_lights(quality)

func _box(st: SurfaceTool, b: Array, is_floor: bool) -> void:
	var x0: float = b[0]; var y0: float = b[1]; var z0: float = b[2]
	var x1: float = b[3]; var y1: float = b[4]; var z1: float = b[5]
	var faces := [
		[Vector3(0, 1, 0), [Vector3(x0, y1, z0), Vector3(x1, y1, z0), Vector3(x1, y1, z1), Vector3(x0, y1, z1)]],
		[Vector3(0, -1, 0), [Vector3(x0, y0, z1), Vector3(x1, y0, z1), Vector3(x1, y0, z0), Vector3(x0, y0, z0)]],
		[Vector3(1, 0, 0), [Vector3(x1, y0, z0), Vector3(x1, y0, z1), Vector3(x1, y1, z1), Vector3(x1, y1, z0)]],
		[Vector3(-1, 0, 0), [Vector3(x0, y0, z1), Vector3(x0, y0, z0), Vector3(x0, y1, z0), Vector3(x0, y1, z1)]],
		[Vector3(0, 0, 1), [Vector3(x1, y0, z1), Vector3(x0, y0, z1), Vector3(x0, y1, z1), Vector3(x1, y1, z1)]],
		[Vector3(0, 0, -1), [Vector3(x0, y0, z0), Vector3(x1, y0, z0), Vector3(x1, y1, z0), Vector3(x0, y1, z0)]],
	]
	for f in faces:
		var n: Vector3 = f[0]
		if n.y < 0 and y0 <= -0.99: continue          # fundo das lajes do chão nunca se vê
		if is_floor and n.y == 0: continue              # lados das lajes ficam escondidos
		var v: Array = f[1]
		for i in [0, 1, 2, 0, 2, 3]:
			st.set_normal(n)
			st.add_vertex(v[i])

func _site_marks(map: Dictionary) -> void:
	var font: Font = load("res://assets/fonts/Anton-Regular.ttf")
	for k in map.meta.sites:
		var r: Array = map.meta.sites[k]
		var l := Label3D.new()
		l.text = k
		l.font = font
		l.font_size = 512
		l.pixel_size = 0.012
		l.modulate = Color(1, 1, 1, 0.16)
		l.outline_size = 0
		l.double_sided = false
		l.rotation_degrees = Vector3(-90, 0, 0)
		l.position = Vector3((r[0] + r[2]) / 2.0, 0.02, (r[1] + r[3]) / 2.0 + 2.0)
		l.shaded = false
		l.no_depth_test = false
		add_child(l)

func _lights(quality: int) -> void:
	env = WorldEnvironment.new()
	var e := Environment.new()
	var sky := Sky.new()
	var sm := ProceduralSkyMaterial.new()
	sm.sky_top_color = Color("4f86cf")
	sm.sky_horizon_color = Color("d9e3ea")
	sm.ground_bottom_color = Color("3a3530")
	sm.ground_horizon_color = Color("b9b2a6")
	sm.sun_curve = 0.08
	sm.sun_angle_max = 20.0
	sky.sky_material = sm
	e.background_mode = Environment.BG_SKY
	e.sky = sky
	e.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	e.ambient_light_energy = 0.55
	e.ambient_light_color = Color("9a948a")
	e.ambient_light_sky_contribution = 0.45
	e.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	e.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	e.tonemap_exposure = 0.95
	e.glow_enabled = quality >= 1
	e.glow_intensity = 0.6
	e.glow_bloom = 0.05
	e.glow_hdr_threshold = 1.2
	e.fog_enabled = true
	e.fog_light_color = Color("cfd8df")
	e.fog_density = 0.0012
	e.fog_aerial_perspective = 0.0
	e.fog_sky_affect = 0.0
	e.adjustment_enabled = true
	e.adjustment_saturation = 1.05
	e.adjustment_contrast = 1.06
	env.environment = e
	add_child(env)
	sun = DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-52, -38, 0)
	sun.light_energy = 1.3
	sun.light_color = Color("ffe6c2")
	sun.shadow_enabled = quality >= 1
	sun.shadow_bias = 0.04
	sun.shadow_normal_bias = 1.2
	sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS
	sun.directional_shadow_max_distance = 60.0 if quality >= 2 else 40.0
	sun.shadow_blur = 1.5
	add_child(sun)

## Paredes de spawn (fase de compras): retângulos translúcidos que mostram o limite.
func set_barriers(map: Dictionary, on: bool) -> void:
	if on and barriers.is_empty():
		var mat := StandardMaterial3D.new()
		mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		mat.albedo_color = Color(0.3, 0.95, 0.85, 0.12)
		mat.cull_mode = BaseMaterial3D.CULL_DISABLED
		for side in map.meta.buy:
			var r: Array = map.meta.buy[side]
			var n := Node3D.new()
			for e in [[r[0], r[1], r[2], r[1]], [r[0], r[3], r[2], r[3]], [r[0], r[1], r[0], r[3]], [r[2], r[1], r[2], r[3]]]:
				var mi := MeshInstance3D.new()
				var q := BoxMesh.new()
				var lx: float = absf(e[2] - e[0]); var lz: float = absf(e[3] - e[1])
				q.size = Vector3(maxf(lx, 0.02), 3.0, maxf(lz, 0.02))
				mi.mesh = q
				mi.material_override = mat
				mi.position = Vector3((e[0] + e[2]) / 2.0, 1.5, (e[1] + e[3]) / 2.0)
				mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
				n.add_child(mi)
			add_child(n)
			barriers[side] = n
	elif not on:
		for k in barriers: barriers[k].queue_free()
		barriers.clear()
