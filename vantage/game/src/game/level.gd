class_name Level
extends Node3D
## Constrói o mapa greybox a partir das caixas do JSON: uma malha por material, luz, céu e marcas dos sites.

## Paleta própria do LUMEN (cidade mediterrânica ao fim da tarde): areia quente, terracota, creme, teal.
## [textura, cor, repetições/m, cor da textura (0-1), força do detalhe, luminância média, rodapé (m)]
const MATS := {
	0: ["paving", "8f877a", 0.55, 0.0, 0.95, 0.497, 0.0],        # chão
	1: ["plaster", "dcc8a6", 0.5, 0.0, 0.75, 0.846, 1.0],        # paredes (rodapé de pedra)
	2: ["concrete", "ece2d0", 0.5, 0.0, 0.35, 0.781, 0.0],       # remates
	3: ["wood_crate", "d7a46a", 0.9, 0.75, 0.5, 0.486, 0.0],     # caixas de madeira
	4: ["metal_teal", "5f9e98", 0.6, 0.3, 0.35, 0.405, 0.0],       # metal pintado (teal)
	5: ["paving", "b0806a", 0.55, 0.0, 0.95, 0.497, 0.0],        # chão do site A (terracota)
	6: ["paving", "8c8e92", 0.55, 0.0, 0.95, 0.497, 0.0],        # chão do site B (ardósia)
	7: ["cobble", "998672", 0.7, 0.0, 0.95, 0.292, 0.0],          # spawn atacantes
	8: ["cobble", "7b8790", 0.7, 0.0, 0.95, 0.292, 0.0],          # spawn defensores
	9: ["planks", "b08a62", 0.6, 0.6, 0.5, 0.448, 0.0],          # plataformas e escadas
	10: ["cobble", "958b7a", 0.7, 0.0, 0.95, 0.292, 0.0],         # mid
}
const FLOORS := [0, 5, 6, 7, 8, 10, 14]   # 14: chão do site C (mapas de três sites)

## Paleta do KILN (olaria / fábrica de tijolo, manhã enevoada): tijolo, betão com fuligem, ferro verde oxidado,
## telha cozida no site A, cais de betão azulado no B. Mesmo formato do MATS.
const MATS_KILN := {
	0: ["concrete_kiln", "8a8378", 0.25, 0.0, 0.5, 0.666, 0.0],   # chão (betão)
	1: ["bricks", "a8583c", 0.9, 0.0, 0.85, 0.523, 0.9],          # paredes de tijolo (rodapé de fuligem)
	2: ["concrete_kiln", "cbc3b5", 0.5, 0.0, 0.4, 0.666, 0.0],    # betão (forno, Gantry, remates)
	3: ["wood_crate", "c8955e", 0.9, 0.75, 0.5, 0.486, 0.0],      # paletes
	4: ["metal_teal", "4f7f6c", 0.6, 0.3, 0.35, 0.405, 0.0],       # ferro pintado verde oxidado
	5: ["cobble", "ab7a60", 0.7, 0.0, 0.95, 0.292, 0.0],           # site A (calçada de barro cozido)
	6: ["concrete_kiln", "6c7480", 0.3, 0.0, 0.5, 0.666, 0.0],    # site B (cais de betão)
	7: ["cobble", "8d7a68", 0.7, 0.0, 0.95, 0.292, 0.0],           # spawn atacantes
	8: ["cobble", "6f7c86", 0.7, 0.0, 0.95, 0.292, 0.0],           # spawn defensores
	9: ["planks", "9c7a55", 0.6, 0.6, 0.5, 0.448, 0.0],           # tábuas (Gantry) e degraus
	10: ["cobble", "9a8e7e", 0.7, 0.0, 0.95, 0.292, 0.0],          # meio (Drying Yard)
}
## Paleta do LOTA (porto de pesca do norte, manhã limpa de Atlântico): casas caiadas com barra azul em baixo, calçada
## clara, granito no cais e no muro do mar, ferro vermelho dos guindastes, cais de betão molhado no A, pátio de tijolo
## cor de areia no B, mosaico claro e molhado no chão da Lota, casco azul da traineira. Mesmo formato do MATS; o 8.º
## valor (opcional) é a rugosidade.
const MATS_LOTA := {
	0: ["cobble", "b9b2a4", 0.7, 0.0, 0.95, 0.292, 0.0],          # calçada
	1: ["plaster", "eeebe4", 0.5, 0.0, 0.7, 0.846, 0.8],          # paredes caiadas (barra azul pintada em baixo)
	2: ["stone_blocks", "aaa69e", 0.5, 0.0, 0.55, 0.675, 0.0],    # granito (muro do mar, cabeços, pilares, remates)
	3: ["wood_crate", "b98f62", 0.9, 0.75, 0.5, 0.486, 0.0],      # caixas de peixe
	4: ["metal_teal", "b0553c", 0.6, 0.0, 0.35, 0.405, 0.0],       # ferro pintado de vermelho (guindaste, tanques, bancas)
	5: ["concrete_kiln", "8a9398", 0.3, 0.0, 0.5, 0.666, 0.0, 0.6],  # site A (cais de betão molhado)
	6: ["paving", "b49c7a", 0.55, 0.0, 0.8, 0.497, 0.0],          # site B (pátio de tijolo)
	7: ["cobble", "a6957f", 0.7, 0.0, 0.95, 0.292, 0.0],          # spawn atacantes
	8: ["cobble", "7f8c95", 0.7, 0.0, 0.95, 0.292, 0.0],          # spawn defensores
	9: ["planks", "8c7155", 0.6, 0.6, 0.5, 0.448, 0.0],           # tábuas (posto do leiloeiro, degraus)
	10: ["tiles_dark", "d3dad8", 0.35, 0.0, 0.6, 0.211, 0.0, 0.5],  # chão da Lota (mosaico molhado)
	12: ["concrete", "6f777b", 0.5, 0.0, 0.3, 0.781, 0.0],        # telhado da Lota (por baixo)
	13: ["planks", "2f5f9c", 0.6, 0.0, 0.45, 0.448, 0.0],         # casco da traineira (azul)
}
## Paleta do BRUMA (quinta de chá nos Açores, manhã de nevoeiro na serra): paredes caiadas com cunhais e molduras de
## basalto negro, calçada de basalto, máquinas da fábrica pintadas de verde, terra vulcânica avermelhada nas fileiras do
## C, sebes de chá (tea_leaves, textura própria: tools/tex_tea_leaves.py), império pintado de azul. 9.º valor (opcional): modo
## dos remates pintados (0 = nenhum: as sebes não têm arestas claras).
const MATS_BRUMA := {
	0: ["cobble", "8e8a84", 0.7, 0.0, 0.95, 0.292, 0.0],          # calçada de basalto
	1: ["plaster", "f1eee7", 0.5, 0.0, 0.7, 0.846, 0.9],          # paredes caiadas (rodapé de basalto pintado em baixo)
	2: ["stone_blocks", "4c4946", 0.5, 0.0, 0.55, 0.675, 0.0],    # basalto negro (cunhais, chaminé, tanque, remates)
	3: ["wood_crate", "b48a58", 0.9, 0.75, 0.5, 0.486, 0.0],      # cestos e caixas de chá
	4: ["metal_teal", "4f7d5c", 0.6, 0.3, 0.35, 0.405, 0.0],       # máquinas da fábrica (ferro pintado de verde)
	5: ["concrete_kiln", "9a958c", 0.3, 0.0, 0.5, 0.666, 0.0],     # site A (chão de betão da fábrica)
	6: ["paving", "b3a284", 0.55, 0.0, 0.8, 0.497, 0.0],          # site B (lajes da casa da pesagem)
	7: ["cobble", "9c8a74", 0.7, 0.0, 0.95, 0.292, 0.0],           # spawn atacantes
	8: ["cobble", "7c8790", 0.7, 0.0, 0.95, 0.292, 0.0],           # spawn defensores
	9: ["planks", "8c7155", 0.6, 0.6, 0.5, 0.448, 0.0],           # tábuas (plataforma da balança, degraus)
	10: ["paving", "a29a8c", 0.55, 0.0, 0.85, 0.497, 0.0],         # meio (Pátio dos Cestos)
	12: ["concrete", "6a6460", 0.5, 0.0, 0.3, 0.781, 0.0],        # telhado da casa da pesagem (por baixo)
	13: ["plaster", "3f6fb5", 0.5, 0.0, 0.6, 0.846, 0.0],          # império (fachada pintada de azul)
	14: ["cobble", "7a6655", 0.7, 0.0, 0.8, 0.292, 0.0],           # site C (terra vulcânica entre as fileiras)
	15: ["tea_leaves", "7fae5a", 1.1, 0.85, 0.9, 0.291, 0.0, 0.95, 0],   # sebes de chá
}
## Paleta da ADEGA (quinta do Douro numa tarde quente de vindima): casas caiadas com barra de xisto escuro e molduras
## de granito, calçada de granito, pipas e tonéis de carvalho escuro, portas verdes, vinha verde, rio Douro verde-escuro.
const MATS_ADEGA := {
	0: ["cobble", "a59c8e", 0.7, 0.0, 0.95, 0.292, 0.0],          # calçada de granito
	1: ["plaster", "f0ebe0", 0.5, 0.0, 0.7, 0.846, 1.0],          # paredes caiadas (barra de xisto em baixo)
	2: ["stone_blocks", "a29a8e", 0.5, 0.0, 0.55, 0.675, 0.0],    # granito (lagar, muro do cais, remates)
	3: ["wood_crate", "bd8d5a", 0.9, 0.75, 0.5, 0.486, 0.0],      # caixas de garrafas e cestos da vindima
	4: ["metal_teal", "3f5e40", 0.6, 0.3, 0.35, 0.405, 0.0],       # ferro pintado de verde (bombas, máquina, portas)
	5: ["paving", "9d9488", 0.55, 0.0, 0.85, 0.497, 0.0],          # site A (lajes de granito do pátio do lagar)
	6: ["planks", "86664a", 0.6, 0.5, 0.6, 0.448, 0.0],           # site B (soalho do armazém dos tonéis)
	7: ["cobble", "9f8c76", 0.7, 0.0, 0.95, 0.292, 0.0],           # spawn atacantes (cais)
	8: ["cobble", "7f8a90", 0.7, 0.0, 0.95, 0.292, 0.0],           # spawn defensores
	9: ["planks", "8c6a4a", 0.6, 0.6, 0.5, 0.448, 0.0],           # tábuas (mezanino, degraus)
	10: ["cobble", "aa9f8b", 0.7, 0.0, 0.95, 0.292, 0.0],          # meio (Terreiro)
	12: ["planks", "5a4434", 0.6, 0.4, 0.4, 0.448, 0.0],          # telhado do armazém e do túnel (vigas, por baixo)
	13: ["planks", "5a3e28", 0.45, 0.55, 0.55, 0.448, 0.0, 0.7],  # carvalho das pipas e dos tonéis
	15: ["tea_leaves", "6f9a45", 1.1, 0.85, 0.9, 0.291, 0.0, 0.95, 0],   # folhas da vinha
}
## Paleta da SALINA (salinas na cratera da ilha do Sal, meio-dia de sol forte): casas de cores claras (ocre com barra de
## rocha vulcânica), terra batida cor de areia na borda, crosta de sal branca no fundo, tanques turquesa e rosa,
## rocha vulcânica castanha nas beiras, ferro ferrugento do teleférico, montes de sal brancos.
const MATS_SALINA := {
	0: ["concrete_kiln", "c2ab8b", 0.3, 0.0, 0.6, 0.666, 0.0],    # borda (terra batida e areia)
	1: ["plaster", "ecd1a7", 0.5, 0.0, 0.7, 0.846, 0.8],          # casas pintadas de ocre (barra de rocha vulcânica)
	2: ["stone_blocks", "755544", 0.5, 0.0, 0.6, 0.675, 0.0],     # rocha vulcânica (beiras, parapeitos, remates)
	3: ["wood_crate", "b88f5f", 0.9, 0.75, 0.5, 0.486, 0.0],      # paletes e sacos
	4: ["metal_teal", "9a5a38", 0.6, 0.2, 0.45, 0.405, 0.0],       # ferro ferrugento (teleférico, moinho, vagonetes)
	5: ["concrete_kiln", "cfc7b8", 0.3, 0.0, 0.5, 0.666, 0.0],     # site A (terreiro de betão da fábrica)
	6: ["concrete", "f0eee8", 0.35, 0.0, 0.35, 0.781, 0.0, 0.8],   # site B (crosta de sal)
	7: ["cobble", "a8927a", 0.7, 0.0, 0.95, 0.292, 0.0],           # spawn atacantes (praça da aldeia)
	8: ["cobble", "84909a", 0.7, 0.0, 0.95, 0.292, 0.0],           # spawn defensores
	9: ["planks", "8c6f50", 0.6, 0.6, 0.5, 0.448, 0.0],           # degraus e rampas
	10: ["concrete", "e8eae6", 0.35, 0.0, 0.35, 0.781, 0.0, 0.8],  # fundo da cratera (sal)
	11: ["concrete", "e2a0a6", 0.3, 0.0, 0.25, 0.781, 0.0, 0.15, 0],   # tanques de salmoura rosa
	13: ["concrete", "56c2bd", 0.3, 0.0, 0.25, 0.781, 0.0, 0.12, 0],   # tanques de salmoura turquesa
	15: ["concrete", "fbfaf5", 0.6, 0.0, 0.4, 0.781, 0.0, 0.95],   # montes de sal e crosta das beiras dos tanques
}
const MATS_BY_THEME := {"lumen": MATS, "kiln": MATS_KILN, "lota": MATS_LOTA, "bruma": MATS_BRUMA, "adega": MATS_ADEGA, "salina": MATS_SALINA}
## o que muda por tema além dos materiais: rodapé, céu, sol, nevoeiro, cores das portadas e dos remates
const THEMES := {
	"lumen": {"mats": "lumen", "band_tex": "stone_blocks", "band_tint": "cbb291", "sky_top": "3b78d6", "sky_hor": "cfe0ee",
		"ground_bot": "3a3530", "ground_hor": "b9b2a6", "sun_rot": Vector3(-52, -38, 0), "sun_e": 1.45, "sun_col": "ffdcae",
		"fog": 0.0012, "fog_col": "cfd8df", "shutters": ["3f8f8a", "b5653f", "3b5a86"], "trim": "efe5d2", "accent": {"A": "ffc43d", "B": "52bfff"},
		"frame": "f1e6d0", "base": "6b5a4a", "kerb": "d9c9a8", "bleach": 0.14, "grime": 0.1},
	"kiln": {"mats": "kiln", "band_tex": "concrete_kiln", "band_tint": "5d5650", "sky_top": "6f8fb2", "sky_hor": "e4dacb",
		"ground_bot": "3a332e", "ground_hor": "b3a796", "sun_rot": Vector3(-46, 62, 0), "sun_e": 1.25, "sun_col": "ffdcb4",
		"fog": 0.002, "fog_col": "d9cfc1", "shutters": ["4f7f6c", "2f3a44", "8a3b2a"], "trim": "d9d0c0", "accent": {"A": "ff7a3d", "B": "4fe0c0"},
		"frame": "cfc5b3", "base": "3f3833", "kerb": "c0b4a0", "bleach": 0.1, "grime": 0.14},
	# portadas nas cores das casas de pescadores (azul, vermelho, amarelo); mar em sea_col
	"lota": {"mats": "lota", "band_tex": "plaster", "band_tint": "6e95d2", "sky_top": "3f80d4", "sky_hor": "dde8ee",
		"ground_bot": "2f6070", "ground_hor": "6f93a0", "sun_rot": Vector3(-50, 128, 0), "sun_e": 1.4, "sun_col": "fff0da",
		"fog": 0.0015, "fog_col": "d6e1e7", "shutters": ["2f5d9e", "b8402f", "d9a43a"], "trim": "f2efe8",
		"amb_e": 0.85, "amb_col": "b8c4ca", "sea_col": "1f5566", "accent": {"A": "ff6a4d", "B": "45d4ff"},
		# cunhais e molduras de granito, como nas casas do norte
		"frame": "a9a59c", "base": "28446e", "kerb": "9b968c", "bleach": 0.06, "grime": 0.09},
	# nevoeiro da serra (mais denso, frio), sol baixo e brando; portadas verdes, vermelhas e azuis das casas açorianas;
	# cunhais e molduras de basalto negro; três cores de local (A laranja, B dourado, C verde-chá)
	"bruma": {"mats": "bruma", "band_tex": "stone_blocks", "band_tint": "3e3b38", "sky_top": "7d98b0", "sky_hor": "dfe5e3",
		"ground_bot": "56664c", "ground_hor": "b0bba9", "sun_rot": Vector3(-38, 150, 0), "sun_e": 1.2, "sun_col": "fff1dc",
		"fog": 0.0026, "fog_col": "d7dfdc", "shutters": ["3f7a4f", "a8362c", "2f5d9e"], "trim": "ece8df",
		"amb_e": 0.9, "amb_col": "b9c2bc", "accent": {"A": "ff8a3d", "B": "ffd34d", "C": "8cff6a"},
		"frame": "3b3937", "base": "34312f", "kerb": "5a5753", "bleach": 0.05, "grime": 0.12},
	# tarde quente do Douro: céu limpo com bruma dourada no horizonte, sol baixo a oeste; portadas verdes, cor de vinho e
	# ocre das quintas; barra e cunhais de xisto escuro; rio verde-escuro; A cor de vinho rosé, B dourado do Porto
	"adega": {"mats": "adega", "band_tex": "stone_blocks", "band_tint": "4a4540", "sky_top": "3c7fd0", "sky_hor": "eadfcb",
		"ground_bot": "4a5a3a", "ground_hor": "b9b39a", "sun_rot": Vector3(-40, 118, 0), "sun_e": 1.45, "sun_col": "ffd9a8",
		"fog": 0.0014, "fog_col": "e6dac6", "shutters": ["2f5c3a", "8a2633", "c99a3a"], "trim": "efe7d6",
		"amb_e": 0.85, "amb_col": "c8baa4", "sea_col": "2d5a4c", "accent": {"A": "ff5c7a", "B": "ffc23d"},
		"frame": "b9b0a2", "base": "3a3632", "kerb": "9a9286", "bleach": 0.1, "grime": 0.11},
	# meio-dia em Cabo Verde: céu azul forte, sol alto e branco, quase sem nevoeiro; portadas turquesa, rosa e amarelas;
	# molduras brancas; A coral, B turquesa
	"salina": {"mats": "salina", "band_tex": "stone_blocks", "band_tint": "5a4034", "sky_top": "2b7fe0", "sky_hor": "f0e4cc",
		"ground_bot": "6a5240", "ground_hor": "d9c6a6", "sun_rot": Vector3(-62, 40, 0), "sun_e": 1.5, "sun_col": "fff3dc",
		"fog": 0.0010, "fog_col": "efe4cf", "shutters": ["2fb5a8", "e07a8f", "f2c14e"], "trim": "f4efe6",
		"amb_e": 0.9, "amb_col": "d6c7ae", "accent": {"A": "ff7b4a", "B": "3fe0d0"},
		"frame": "f4efe6", "base": "5a3f33", "kerb": "8c6b55", "bleach": 0.12, "grime": 0.06},
}

var env: WorldEnvironment
var sun: DirectionalLight3D
var barriers := {}
var theme: Dictionary = THEMES.lumen

## Desempenho (09/12): o cenário (janelas, cornijas, portadas, lanternas: ~72 mil dos ~80 mil triângulos do mapa) era
## uma malha gigante por material e o telemóvel desenhava-o sempre inteiro, mesmo atrás da câmara. Agora é partido numa
## grelha de 3×3 células (o motor deixa de desenhar as que ficam fora do ecrã e da sombra) e todas as malhas são indexadas
## (4 vértices por face em vez de 6). As caixas do mapa (~8 mil triângulos) ficam numa malha por material: parti-las
## também quase não poupava triângulos e triplicava as draw calls. Células mais pequenas: mais draw calls, pouco ganho.
const CELL := 45.0
const ORIGIN := Vector2(-67.5, -63.5)

static func _cell(x: float, z: float) -> Vector2i:
	return Vector2i(clampi(floori((x - ORIGIN.x) / CELL), 0, 2), clampi(floori((z - ORIGIN.y) / CELL), 0, 2))

func build(map: Dictionary, quality: int) -> void:
	theme = THEMES.get(str(map.meta.get("theme", "lumen")), THEMES.lumen)
	var mats: Dictionary = MATS_BY_THEME.get(theme.mats, MATS)
	var by_mat := {}
	for b in map.boxes:
		var key := [int(b[6])]
		if not by_mat.has(key): by_mat[key] = []
		by_mat[key].append(b)
	var shader: Shader = load("res://assets/shaders/world.gdshader")
	var band: Texture2D = load("res://assets/tex/%s.jpg" % theme.band_tex)
	var wmats := {}
	for key in by_mat:
		var m: int = key[0]
		var st := SurfaceTool.new()
		st.begin(Mesh.PRIMITIVE_TRIANGLES)
		st.set_custom_format(0, SurfaceTool.CUSTOM_RGBA_FLOAT)
		for b in by_mat[key]: _box(st, b, m in FLOORS)
		st.index()
		var mesh := st.commit()
		var mi := MeshInstance3D.new()
		mi.mesh = mesh
		if not wmats.has(m): wmats[m] = _world_mat(shader, band, m, mats, theme)
		mi.material_override = wmats[m]
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF if m in FLOORS else GeometryInstance3D.SHADOW_CASTING_SETTING_ON
		add_child(mi)
	_site_marks(map)
	_sea(map)
	_dress(map, quality)
	_lights(quality)

func _world_mat(shader: Shader, band: Texture2D, m: int, mats: Dictionary, theme: Dictionary) -> ShaderMaterial:
	var d: Array = mats.get(m, mats[1])
	var mat := ShaderMaterial.new()
	mat.shader = shader
	mat.set_shader_parameter("tex", load("res://assets/tex/%s.jpg" % d[0]))
	mat.set_shader_parameter("band_tex", band)
	mat.set_shader_parameter("tint", Color(d[1]))
	mat.set_shader_parameter("band_tint", Color(theme.band_tint))
	mat.set_shader_parameter("scale", d[2])
	mat.set_shader_parameter("tex_color", d[3])
	mat.set_shader_parameter("detail", d[4])
	mat.set_shader_parameter("avg_lum", d[5])
	mat.set_shader_parameter("band_h", d[6])
	mat.set_shader_parameter("is_floor", 1.0 if m in FLOORS else 0.0)
	mat.set_shader_parameter("ao_floor", 0.0 if m in FLOORS else 0.2)
	mat.set_shader_parameter("rough", float(d[7]) if d.size() > 7 else (0.55 if m == 4 else 0.88))
	# remates pintados (ver world.gdshader): paredes com cunhais/vergas/capas/barra; caixas, metal e pedra com arestas claras
	mat.set_shader_parameter("trim_mode", int(d[8]) if d.size() > 8 else (0 if m in FLOORS else (1 if m == 1 else 2)))
	mat.set_shader_parameter("frame_col", Color(theme.get("frame", theme.trim)))
	mat.set_shader_parameter("base_col", Color(theme.get("base", "5a5048")))
	mat.set_shader_parameter("bleach", float(theme.get("bleach", 0.12)))
	mat.set_shader_parameter("grime", float(theme.get("grime", 0.1)))
	# relevo: juntas do chão e dos blocos a apanhar a luz (lê-se o padrão de longe, como nos mapas pintados)
	var np_path := "res://assets/tex/%s_n.png" % d[0]
	if ResourceLoader.exists(np_path):
		mat.set_shader_parameter("ntex", load(np_path))
		mat.set_shader_parameter("nstr", 0.7 if m in FLOORS else 0.45)
	return mat

## Mar (meta.sea, LOTA): um plano grande à altura da água, por baixo de todas as lajes do chão (que descem até -1 m), por
## isso só aparece onde não há chão. Só se vê: não tem colisão (quem cai ao mar cai do mapa).
func _sea(map: Dictionary) -> void:
	if not map.meta.has("sea"): return
	var pm := PlaneMesh.new()
	pm.size = Vector2(1000, 1000)
	var mi := MeshInstance3D.new()
	mi.mesh = pm
	var m := StandardMaterial3D.new()
	m.albedo_color = Color(theme.get("sea_col", "1f5566"))
	m.roughness = 0.26
	m.metallic = 0.25
	m.albedo_texture = load("res://assets/tex/concrete.jpg"); m.uv1_triplanar = true; m.uv1_scale = Vector3(0.05, 0.05, 0.05)
	mi.material_override = m
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mi.position = Vector3(0, float(map.meta.sea), 0)
	add_child(mi)

## CUSTOM0 de cada vértice (para os remates pintados do world.gdshader): nas faces de lado, distância ao início e ao fim
## da face (ao longo dela), à base e ao topo da caixa; nos topos, às 4 arestas. +1000 marca uma aresta tapada: ponta da
## face encostada a outra caixa (sem cunhal), base assente em algo (barra escura em vez de verga), topo coberto (sem capa).
## COLOR: variação de cor por caixa (cada prédio/caixa um pouco diferente, como pintado à mão).
func _box(st: SurfaceTool, b: Array, is_floor: bool) -> void:
	var x0: float = b[0]; var y0: float = b[1]; var z0: float = b[2]
	var x1: float = b[3]; var y1: float = b[4]; var z1: float = b[5]
	var W: SimWorld = Data.world
	var tc := Color(1, 1, 1)
	if not is_floor:
		var hv := absi(int(x0 * 13.0 + z0 * 7.0 + y0 * 3.0 + x1 * 5.0)) % 97 / 96.0
		var hw := absi(int(z1 * 11.0 + x0 * 17.0)) % 89 / 88.0
		var v := 0.955 + 0.09 * hv
		tc = Color(v * (1.0 + 0.025 * (hw - 0.5)), v, v * (1.0 - 0.025 * (hw - 0.5)))
	var cx := (x0 + x1) * 0.5; var cz := (z0 + z1) * 0.5
	# base assente em algo (chão, outra caixa) ou no ar (verga de uma passagem); topo livre ou coberto
	var grounded := y0 <= 0.05 or (W != null and W.blocked(cx, y0 - 0.08, cz, 0.05, 0.06))
	var covered := W != null and W.blocked(cx, y1 + 0.02, cz, 0.05, 0.06)
	var gs := 1000.0 if grounded else 0.0
	var cs := 1000.0 if covered else 0.0
	var hp := minf(y1 - y0 - 0.2, 2.0)
	var yp := y0 + 0.1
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
		# pontas da face (só nas de lado): livres = cunhal/ombreira pintada; encostadas a outra caixa ou a um canto = nada
		var fs := 0.0; var fe := 0.0
		if n.y == 0 and not is_floor and W != null and hp > 0.05 and ((x1 - x0) if n.x == 0.0 else (z1 - z0)) < 1.0:
			fs = 1000.0; fe = 1000.0   # faces estreitas (degraus da platibanda, pilaretes): sem cunhais, faziam riscas seguidas
		elif n.y == 0 and not is_floor and W != null and hp > 0.05:
			var ax := n.x == 0.0     # true: face virada para z, a face corre ao longo de x
			var fc: float = (x1 if n.x > 0 else x0) if not ax else (z1 if n.z > 0 else z0)
			var u0: float = x0 if ax else z0
			var u1: float = x1 if ax else z1
			for k in 2:
				var ue: float = u0 - 0.08 if k == 0 else u1 + 0.08
				var shut := false
				# dentro da espessura da parede (até 30 cm: degraus pequenos na fachada não fazem cunhal) e à frente dela
				var th: float = (x1 - x0) if not ax else (z1 - z0)
				# e logo atrás dela: parede em degraus (diagonais feitas de caixas) continua por trás, não é esquina
				for o in [-minf(0.3, th - 0.03) * (n.x + n.z), 0.12 * (n.x + n.z), -(th + 0.25) * (n.x + n.z)]:
					var px: float = ue if ax else fc + o
					var pz: float = fc + o if ax else ue
					if W.blocked(px, yp, pz, 0.03, hp): shut = true
				if k == 0: fs = 1000.0 if shut else 0.0
				else: fe = 1000.0 if shut else 0.0
		for i in [0, 1, 2, 0, 2, 3]:
			var p: Vector3 = v[i]
			var e: Color
			if is_floor: e = Color(1000, 1000, 1000, 1000)
			elif n.y != 0: e = Color(p.x - x0, x1 - p.x, p.z - z0, z1 - p.z)
			elif n.x != 0: e = Color(p.z - z0 + fs, z1 - p.z + fe, p.y - y0 + gs, y1 - p.y + cs)
			else: e = Color(p.x - x0 + fs, x1 - p.x + fe, p.y - y0 + gs, y1 - p.y + cs)
			st.set_normal(n)
			st.set_color(tc)
			st.set_custom(0, e)
			st.add_vertex(p)

## tábuas em cinzento claro (só o relevo da madeira), para a cor pintada das portadas aparecer limpa
static var _grey_cache := {}
static func _grey_tex(path: String) -> Texture2D:
	if _grey_cache.has(path): return _grey_cache[path]
	var src: Texture2D = load(path)
	var img := src.get_image()
	if img == null: return src
	img = img.duplicate()
	if img.is_compressed(): img.decompress()
	img.convert(Image.FORMAT_RGB8)
	img.resize(256, 256, Image.INTERPOLATE_BILINEAR)   # pequena: são portadas (e ~65 mil píxeis contam-se depressa)
	var avg := 0.0
	var w := img.get_width(); var h := img.get_height()
	for y in range(0, h, 8):
		for x in range(0, w, 8): avg += img.get_pixel(x, y).get_luminance()
	avg /= float((w / 8) * (h / 8))
	for y in h:
		for x in w:
			var l := clampf(0.82 + (img.get_pixel(x, y).get_luminance() - avg) * 0.9, 0.0, 1.0)
			img.set_pixel(x, y, Color(l, l, l))
	img.generate_mipmaps()
	var t := ImageTexture.create_from_image(img)
	_grey_cache[path] = t
	return t

## cor de destaque por zona (como cada local tem a sua cor no Valorant): portadas perto do local A na cor do A, perto do
## B na cor do B, o resto nas 3 cores do tema. Ajuda a saber onde se está só pela cor.
func _zone_col(map: Dictionary, p: Vector3, hsh: int) -> Color:
	var acc: Dictionary = theme.get("accent", {})
	for k in acc:
		if not map.meta.sites.has(k): continue
		var r: Array = map.meta.sites[k]
		var c := Vector2((r[0] + r[2]) / 2.0, (r[1] + r[3]) / 2.0)
		if Vector2(p.x, p.z).distance_to(c) < 26.0: return Color(acc[k])
	return Color(theme.shutters[hsh % 3])

func _site_marks(map: Dictionary) -> void:
	var font: Font = UI.font("display")
	for k in map.meta.sites:
		var r: Array = map.meta.sites[k]
		var l := Label3D.new()
		l.text = k
		l.font = font
		l.font_size = 512
		l.pixel_size = 0.012
		l.modulate = Color(Color(theme.get("accent", {}).get(k, "ffffff")), 0.28)   # letra pintada no chão na cor do local
		l.outline_size = 0
		l.double_sided = false
		l.rotation_degrees = Vector3(-90, 0, 0)
		var cx: float = (float(r[0]) + float(r[2])) / 2.0; var cz: float = (float(r[1]) + float(r[3])) / 2.0 + 2.0
		l.position = Vector3(cx, _floor_y(cx, cz) + 0.02, cz)
		l.shaded = false
		l.no_depth_test = false
		add_child(l)
		_site_border(r, Color(theme.get("accent", {}).get(k, "ffffff")))

## altura do chão num ponto (raio de cima para baixo contra as caixas do mapa; 0 se não houver nada)
func _floor_y(x: float, z: float) -> float:
	var W: SimWorld = Data.world
	if W == null: return 0.0
	var d := W.ray(x, 6.0, z, 0.0, -1.0, 0.0, 12.0)   # até -6 m (fundo da cratera da SALINA a -2,8 m)
	return 6.0 - d if d < 12.0 else 0.0

## risca tracejada pintada no chão à volta da zona de plantar, na cor do local (cada traço segue a altura do chão)
func _site_border(r: Array, col: Color) -> void:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var x0: float = r[0]; var z0: float = r[1]; var x1: float = r[2]; var z1: float = r[3]
	var w := 0.16; var dash := 1.1; var gap := 0.55
	var edges := [[Vector2(x0, z0), Vector2(x1, z0)], [Vector2(x1, z0), Vector2(x1, z1)], [Vector2(x1, z1), Vector2(x0, z1)], [Vector2(x0, z1), Vector2(x0, z0)]]
	for e in edges:
		var a: Vector2 = e[0]; var b: Vector2 = e[1]
		var L := a.distance_to(b); var dir := (b - a) / L; var nrm := Vector2(-dir.y, dir.x)
		var t := 0.0
		while t < L:
			var t1 := minf(L, t + dash)
			var p0 := a + dir * t; var p1 := a + dir * t1
			var mid := (p0 + p1) * 0.5
			var y := _floor_y(mid.x, mid.y) + 0.015
			if absf(_floor_y(p0.x, p0.y) - _floor_y(p1.x, p1.y)) < 0.05:   # não pintar por cima de degraus/caixas
				var q := [p0 - nrm * w * 0.5, p1 - nrm * w * 0.5, p1 + nrm * w * 0.5, p0 + nrm * w * 0.5]
				for i in [0, 1, 2, 0, 2, 3]:
					st.set_normal(Vector3.UP)
					st.add_vertex(Vector3(q[i].x, y, q[i].y))
			t = t1 + gap
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.cull_mode = BaseMaterial3D.CULL_DISABLED
	m.albedo_color = Color(col, 0.55)
	var mi := MeshInstance3D.new()
	mi.mesh = st.commit()
	mi.material_override = m
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(mi)

func _lights(quality: int) -> void:
	env = WorldEnvironment.new()
	var e := Environment.new()
	var sky := Sky.new()
	var sm := ProceduralSkyMaterial.new()
	sm.sky_top_color = Color(theme.sky_top)
	sm.sky_horizon_color = Color(theme.sky_hor)
	sm.ground_bottom_color = Color(theme.ground_bot)
	sm.ground_horizon_color = Color(theme.ground_hor)
	sm.sun_curve = 0.08
	sm.sun_angle_max = 20.0
	sky.sky_material = sm
	e.background_mode = Environment.BG_SKY
	e.sky = sky
	e.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	# luz ambiente quente e levantada (sombras cor de mel, não cinzentas): o visual pintado dos táticos modernos
	e.ambient_light_energy = float(theme.get("amb_e", 0.8))
	e.ambient_light_color = Color(theme.get("amb_col", "c8ae8e"))
	e.ambient_light_sky_contribution = 0.3
	e.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	e.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	e.tonemap_exposure = 1.0
	e.tonemap_white = 6.0
	e.glow_enabled = quality >= 1 and int(Settings.get_v("bloom", 1)) == 1
	e.glow_intensity = 0.6
	e.glow_bloom = 0.05
	e.glow_hdr_threshold = 1.2
	e.fog_enabled = true
	e.fog_light_color = Color(theme.fog_col)
	e.fog_density = theme.fog
	e.fog_aerial_perspective = 0.0
	e.fog_sky_affect = 0.0
	e.adjustment_enabled = true
	e.adjustment_saturation = 1.16
	e.adjustment_contrast = 1.05
	env.environment = e
	add_child(env)
	sun = DirectionalLight3D.new()
	sun.rotation_degrees = theme.sun_rot
	sun.light_energy = theme.sun_e
	sun.light_color = Color(theme.sun_col)
	sun.shadow_enabled = quality >= 1
	sun.shadow_bias = 0.04
	sun.shadow_normal_bias = 1.2
	sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS
	sun.directional_shadow_max_distance = 60.0 if quality >= 2 else 40.0
	sun.shadow_blur = 1.5
	sun.shadow_opacity = 0.82     # sombras um pouco abertas: lê-se o que está na sombra
	# a arma e as mãos em 1.ª pessoa (camada 2) não recebem a sombra do mundo: o mapa de sombras é grosso
	# de mais a 30 cm do olho e fazia riscas e manchas a tremer na arma. Um sol igual, sem sombra, só para elas.
	sun.light_cull_mask = 0xFFFFF & ~2
	add_child(sun)
	var vm_sun := DirectionalLight3D.new()
	vm_sun.rotation_degrees = sun.rotation_degrees
	vm_sun.light_energy = sun.light_energy
	vm_sun.light_color = sun.light_color
	vm_sun.shadow_enabled = false
	vm_sun.light_cull_mask = 2
	add_child(vm_sun)

## Paredes de spawn (fase de compras): retângulos translúcidos que mostram o limite.
func set_barriers(map: Dictionary, on: bool) -> void:
	if on and barriers.is_empty():
		# barreira do spawn como no Valorant: cortina fina que se desvanece para cima e uma linha luminosa no chão
		var gt := GradientTexture2D.new()
		gt.fill_from = Vector2(0, 1); gt.fill_to = Vector2(0, 0)
		var g := Gradient.new()
		g.set_color(0, Color(0.35, 1.0, 0.9, 0.2)); g.set_color(1, Color(0.35, 1.0, 0.9, 0.0))
		gt.gradient = g; gt.width = 4; gt.height = 64
		var mat := StandardMaterial3D.new()
		mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		mat.albedo_texture = gt
		mat.cull_mode = BaseMaterial3D.CULL_DISABLED
		mat.disable_receive_shadows = true
		var line_m := StandardMaterial3D.new()
		line_m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		line_m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		line_m.albedo_color = Color(0.45, 1.0, 0.92, 0.7)
		for side in map.meta.buy:
			var r: Array = map.meta.buy[side]
			var n := Node3D.new()
			for e in [[r[0], r[1], r[2], r[1]], [r[0], r[3], r[2], r[3]], [r[0], r[1], r[0], r[3]], [r[2], r[1], r[2], r[3]]]:
				var lx: float = absf(e[2] - e[0]); var lz: float = absf(e[3] - e[1])
				var c := Vector3((e[0] + e[2]) / 2.0, 0.0, (e[1] + e[3]) / 2.0)
				var q := QuadMesh.new()
				q.size = Vector2(maxf(lx, lz), 2.4)
				var mi := MeshInstance3D.new()
				mi.mesh = q
				mi.material_override = mat
				mi.position = c + Vector3(0, 1.2, 0)
				if lz > lx: mi.rotation.y = PI / 2.0
				mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
				n.add_child(mi)
				var ln := MeshInstance3D.new()
				var bm := BoxMesh.new(); bm.size = Vector3(maxf(lx, 0.04), 0.03, maxf(lz, 0.04))
				ln.mesh = bm; ln.material_override = line_m
				ln.position = c + Vector3(0, 0.02, 0)
				ln.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
				n.add_child(ln)
			add_child(n)
			barriers[side] = n
	elif not on:
		for k in barriers: barriers[k].queue_free()
		barriers.clear()

# ------------------------------------------------------------------ cenário (só visual, sem colisão)
## Fachadas: cornijas no topo, faixa a meia altura, janelas com caixilho, parapeito e portadas pintadas, candeeiros.
## Tudo acima da cabeça ou encostado à parede, por isso não muda nada no jogo. Junta tudo em poucas malhas (poucas
## chamadas de desenho no telemóvel). As janelas só aparecem em faces viradas para espaço aberto.
func _dress(map: Dictionary, quality: int) -> void:
	var W: SimWorld = Data.world
	# uma SurfaceTool por tipo de peça e por célula do mapa (ver CELL): fora do ecrã não se desenha
	var tools := {}
	var st_at := func(kind: String, p: Vector3) -> SurfaceTool:
		var k := [kind, _cell(p.x, p.z)]
		if not tools.has(k):
			var t := SurfaceTool.new(); t.begin(Mesh.PRIMITIVE_TRIANGLES)
			tools[k] = t
		return tools[k]
	var n_win := 0
	_tcol = Color(theme.trim).srgb_to_linear()
	var n_kerb := _kerbs(map, st_at)
	for bx in map.boxes:
		if int(bx[6]) != 1: continue
		var x0: float = bx[0]; var y0: float = bx[1]; var z0: float = bx[2]
		var x1: float = bx[3]; var y1: float = bx[4]; var z1: float = bx[5]
		var h := y1 - y0
		if h < 3.0: continue
		# cornija e faixa
		var trim: SurfaceTool = st_at.call("trim", Vector3((x0 + x1) / 2.0, 0, (z0 + z1) / 2.0))
		_add_box(trim, Vector3(x0 - 0.16, y1 - 0.32, z0 - 0.16), Vector3(x1 + 0.16, y1 + 0.06, z1 + 0.16), _tcol)
		_add_box(trim, Vector3(x0 - 0.07, y0 + 2.55, z0 - 0.07), Vector3(x1 + 0.07, y0 + 2.7, z1 + 0.07), _tcol)
		# quatro faces: [eixo normal, sinal, coordenada da face, início e fim ao longo da face]
		var faces := [[0, -1.0, x0, z0, z1], [0, 1.0, x1, z0, z1], [2, -1.0, z0, x0, x1], [2, 1.0, z1, x0, x1]]
		for f in faces:
			var ax: int = f[0]; var sg: float = f[1]; var fc: float = f[2]; var a0: float = f[3]; var a1: float = f[4]
			var L := a1 - a0
			if L < 3.4: continue
			var nwin := int((L - 1.2) / 3.3)
			if nwin <= 0: continue
			var step := L / nwin
			var rows := [3.3] if h < 8.0 else [3.3, 6.0]
			for i in nwin:
				var s0 := a0 + step * (i + 0.5)
				var hsh := absi(int(s0 * 7.0 + fc * 13.0)) % 7
				var wp := Vector3(fc, 0, s0) if ax == 0 else Vector3(s0, 0, fc)
				for ry in rows:
					var cy: float = y0 + ry
					if cy + 1.0 > y1 - 0.4: continue
					# virada para espaço aberto? (em frente à janela e no chão por baixo)
					var out := Vector3(fc + sg * 0.6, cy, s0) if ax == 0 else Vector3(s0, cy, fc + sg * 0.6)
					if W.blocked(out.x - 0.05, cy - 0.5, out.z - 0.05, 0.05, 1.0): continue
					if W.blocked(out.x - 0.05, y0 + 0.3, out.z - 0.05, 0.05, 1.0): continue
					if hsh == 0: continue   # algumas paredes sem janela, para não parecer carimbo
					_window(st_at.call("glass", wp), st_at.call("frame", wp), st_at.call("shut", wp), ax, sg, fc, s0, cy, _zone_col(map, wp, hsh))
					n_win += 1
				if hsh % 2 == 0 and L > 6.0:
					var ly := y0 + 2.3
					var p := Vector3(fc + sg * 0.12, ly, s0 + step * 0.5) if ax == 0 else Vector3(s0 + step * 0.5, ly, fc + sg * 0.12)
					if (ax == 0 and p.z < a1 - 0.4) or (ax == 2 and p.x < a1 - 0.4):
						# lanterna de parede: braço e caixilho em ferro escuro, vidro quente por dentro
						var lamp_k: SurfaceTool = st_at.call("lamp_k", p)
						var o := Vector3(sg, 0, 0) if ax == 0 else Vector3(0, 0, sg)
						var c := p + o * 0.16
						_add_box(lamp_k, (p - o * 0.1 + Vector3(0, 0.16, 0)).min(c + Vector3(0, 0.2, 0)) - Vector3(0.025, 0.0, 0.025), (p - o * 0.1 + Vector3(0, 0.16, 0)).max(c + Vector3(0, 0.2, 0)) + Vector3(0.025, 0.04, 0.025))
						_add_box(lamp_k, c - Vector3(0.12, -0.12, 0.12), c + Vector3(0.12, 0.17, 0.12))
						_add_box(lamp_k, c - Vector3(0.1, 0.17, 0.1), c + Vector3(0.1, -0.13, 0.1))
						_add_box(st_at.call("lamp", p), c - Vector3(0.085, 0.13, 0.085), c + Vector3(0.085, 0.12, 0.085))
	# remates (cornijas, faixas, caixilhos, lancis): a cor vai em cada vértice (lancil mais escuro que a cornija, 1 só material)
	var trim_m := StandardMaterial3D.new()
	trim_m.albedo_texture = load("res://assets/tex/concrete.jpg"); trim_m.uv1_triplanar = true; trim_m.uv1_scale = Vector3(0.5, 0.5, 0.5)
	trim_m.vertex_color_use_as_albedo = true; trim_m.roughness = 0.85
	var gm := StandardMaterial3D.new()
	gm.albedo_color = Color("1d2733"); gm.roughness = 0.12; gm.metallic = 0.55
	gm.emission_enabled = true; gm.emission = Color("ffcf8a"); gm.emission_energy_multiplier = 0.06
	# portadas nas 3 cores do tema: um só material, a cor vai em cada vértice (1 draw call por célula em vez de 3)
	var shut_m := StandardMaterial3D.new()
	shut_m.albedo_texture = _grey_tex("res://assets/tex/planks.jpg"); shut_m.uv1_triplanar = true; shut_m.uv1_scale = Vector3(0.9, 0.9, 0.9)
	shut_m.vertex_color_use_as_albedo = true; shut_m.roughness = 0.8
	var lm := StandardMaterial3D.new()
	lm.albedo_color = Color("f3c98a"); lm.emission_enabled = true; lm.emission = Color("ffb760"); lm.emission_energy_multiplier = 0.55
	var lk := StandardMaterial3D.new()
	lk.albedo_color = Color("23262a"); lk.metallic = 0.5; lk.roughness = 0.55
	# [material, faz sombra, distância máxima (0 = sempre)]. Cornijas e faixas fazem sombra; os caixilhos das janelas só
	# no Alto (30 mil triângulos a mais no mapa de sombras por um contorno de 9 cm); as lanternas (ferro de 5 cm) nunca e
	# desaparecem a 45 m (a essa distância têm 2–3 píxeis). Janelas e portadas somem a 90 m (no Baixo e Médio).
	var far := 0.0 if quality >= 2 else 90.0
	var kinds := {"trim": [trim_m, true, 0.0], "frame": [trim_m, quality >= 2, far], "glass": [gm, false, far],
		"shut": [shut_m, false, far],
		"lamp": [lm, false, 45.0], "lamp_k": [lk, false, 45.0]}
	for k in tools:
		var d: Array = kinds[k[0]]
		_commit(tools[k], d[0], d[1], d[2])
	print("LEVEL janelas ", n_win, " lancis ", n_kerb, " malhas ", get_child_count())

const SHUT_COLS := [Color("3f8f8a"), Color("b5653f"), Color("3b5a86")]
var _tcol := Color(1, 1, 1)

## Lancis: faixa de pedra de 20 cm no chão ao longo da base das paredes, só onde há chão livre em frente (o remate
## entre parede e chão dos mapas pintados). Vão para as malhas dos remates (mesmo material, cor por vértice): sem draw
## calls a mais. 3 cm de altura, sem colisão (os pés não se notam a entrar 3 cm).
func _kerbs(map: Dictionary, st_at: Callable) -> int:
	var W: SimWorld = Data.world
	if W == null: return 0
	var kc := Color(theme.get("kerb", theme.trim)).srgb_to_linear()
	var n_k := 0
	for bx in map.boxes:
		var m := int(bx[6])
		if m != 1 and m != 2: continue
		var x0: float = bx[0]; var y0: float = bx[1]; var z0: float = bx[2]
		var x1: float = bx[3]; var y1: float = bx[4]; var z1: float = bx[5]
		if y1 - y0 < 0.9: continue
		for f in [[0, -1.0, x0, z0, z1], [0, 1.0, x1, z0, z1], [2, -1.0, z0, x0, x1], [2, 1.0, z1, x0, x1]]:
			var ax: int = f[0]; var sg: float = f[1]; var fc: float = f[2]; var a0: float = f[3]; var a1: float = f[4]
			var L := a1 - a0
			if L < 0.5: continue
			var nseg := maxi(1, int(round(L / 0.8)))
			# altura do chão livre em frente de cada troço (NAN = parede tapada ou sem chão perto da base)
			var ys := []
			for i in nseg:
				var s := a0 + L * (i + 0.5) / nseg
				var o := fc + sg * 0.32
				var fy := NAN
				if not W.blocked(o if ax == 0 else s, y0 + 0.25, s if ax == 0 else o, 0.12, 1.3):
					var r := fc + sg * 0.12
					var d := W.ray(r if ax == 0 else s, y0 + 0.6, s if ax == 0 else r, 0.0, -1.0, 0.0, 1.2)
					if d < 1.2 and absf(y0 + 0.6 - d - y0) < 0.3: fy = y0 + 0.6 - d
				ys.append(fy)
			var i := 0
			while i < nseg:
				if is_nan(ys[i]): i += 1; continue
				var j := i + 1
				while j < nseg and not is_nan(ys[j]) and absf(float(ys[j]) - float(ys[i])) < 0.02: j += 1
				var u0 := a0 + L * i / nseg; var u1 := a0 + L * j / nseg
				var y: float = ys[i]
				# só o topo e a frente (4 triângulos): os lados e o fundo nunca se veem
				var o := fc + sg * 0.2
				var P := func(a: float, h: float, u: float) -> Vector3: return Vector3(a, h, u) if ax == 0 else Vector3(u, h, a)
				var nf := Vector3(sg, 0, 0) if ax == 0 else Vector3(0, 0, sg)
				var kst: SurfaceTool = st_at.call("trim", P.call(o, y, (u0 + u1) * 0.5))
				_quad(kst, [P.call(fc, y + 0.03, u0), P.call(o, y + 0.03, u0), P.call(o, y + 0.03, u1), P.call(fc, y + 0.03, u1)], Vector3.UP, kc)
				_quad(kst, [P.call(o, y - 0.01, u0), P.call(o, y - 0.01, u1), P.call(o, y + 0.03, u1), P.call(o, y + 0.03, u0)], nf, kc)
				n_k += 1
				i = j
	return n_k

func _window(glass: SurfaceTool, trim: SurfaceTool, shut: SurfaceTool, ax: int, sg: float, fc: float, s: float, cy: float, shut_col: Color) -> void:
	var w := 1.05
	var h := 1.45
	var d := 0.02 * sg
	# vidro rente à parede; caixilho e parapeito saem um pouco; portadas dos lados
	var gp := func(a: float, y: float, o: float) -> Vector3: return Vector3(fc + o, y, a) if ax == 0 else Vector3(a, y, fc + o)
	_add_box(glass, _min3(gp.call(s - w / 2, cy, d), gp.call(s + w / 2, cy + h, d + 0.01 * sg)), _max3(gp.call(s - w / 2, cy, d), gp.call(s + w / 2, cy + h, d + 0.01 * sg)))
	var fo := 0.09 * sg
	for e in [[s - w / 2 - 0.08, s - w / 2, cy - 0.08, cy + h + 0.08], [s + w / 2, s + w / 2 + 0.08, cy - 0.08, cy + h + 0.08], [s - w / 2, s + w / 2, cy + h, cy + h + 0.08], [s - w / 2 - 0.12, s + w / 2 + 0.12, cy - 0.14, cy]]:
		var deep: float = fo * (2.0 if e[2] < cy - 0.1 else 1.0)
		_add_box(trim, _min3(gp.call(e[0], e[2], 0.0), gp.call(e[1], e[3], deep)), _max3(gp.call(e[0], e[2], 0.0), gp.call(e[1], e[3], deep)), _tcol)
	var so := 0.04 * sg
	for side in [-1.0, 1.0]:
		var a0: float = s + side * (w / 2 + 0.1)
		var a1: float = a0 + side * 0.55
		_add_box(shut, _min3(gp.call(a0, cy, 0.0), gp.call(a1, cy + h, so)), _max3(gp.call(a0, cy, 0.0), gp.call(a1, cy + h, so)), shut_col.lightened(0.25).srgb_to_linear())

## quadrilátero virado para nrm (acerta a ordem dos vértices à convenção do _add_box: (q1-q0)×(q2-q0) contra a normal)
static func _quad(st: SurfaceTool, q: Array, nrm: Vector3, col: Color) -> void:
	if (q[1] - q[0]).cross(q[2] - q[0]).dot(nrm) > 0.0: q = [q[3], q[2], q[1], q[0]]
	for i in [0, 1, 2, 0, 2, 3]:
		st.set_normal(nrm); st.set_color(col); st.add_vertex(q[i])

static func _min3(a: Vector3, b: Vector3) -> Vector3: return Vector3(minf(a.x, b.x), minf(a.y, b.y), minf(a.z, b.z))
static func _max3(a: Vector3, b: Vector3) -> Vector3: return Vector3(maxf(a.x, b.x), maxf(a.y, b.y), maxf(a.z, b.z))

func _add_box(st: SurfaceTool, a: Vector3, b: Vector3, col := Color(0, 0, 0, 0)) -> void:
	var c := [Vector3(a.x, a.y, a.z), Vector3(b.x, a.y, a.z), Vector3(b.x, a.y, b.z), Vector3(a.x, a.y, b.z),
		Vector3(a.x, b.y, a.z), Vector3(b.x, b.y, a.z), Vector3(b.x, b.y, b.z), Vector3(a.x, b.y, b.z)]
	var quads := [[4, 5, 6, 7, Vector3.UP], [3, 2, 1, 0, Vector3.DOWN], [1, 2, 6, 5, Vector3.RIGHT], [3, 0, 4, 7, Vector3.LEFT],
		[2, 3, 7, 6, Vector3.BACK], [0, 1, 5, 4, Vector3.FORWARD]]
	for q in quads:
		var nrm: Vector3 = q[4]
		for i in [0, 1, 2, 0, 2, 3]:
			st.set_normal(nrm)
			if col.a > 0.0: st.set_color(col)
			st.add_vertex(c[q[i]])

func _commit(st: SurfaceTool, m: Material, shadow: bool, vis_end := 0.0) -> void:
	var mi := MeshInstance3D.new()
	st.index()
	mi.mesh = st.commit()
	if vis_end > 0.0:
		mi.visibility_range_end = vis_end
		mi.visibility_range_end_margin = 4.0
	mi.material_override = m
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if shadow else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(mi)
