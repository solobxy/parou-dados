class_name Mats
extends RefCounted
## Interior PBR materials (ambientCG, CC0) with world-space triplanar mapping, shared by every room.

const SETS := {
	"plaster": ["PlasterClean", 2.2, Color(1, 1, 1)],
	"plaster_warm": ["PlasterWarm", 2.2, Color(1, 1, 1)],
	"plaster_grey": ["PlasterGrey", 2.2, Color(1, 1, 1)],
	"plaster_old": ["PaintedPlaster006", 2.2, Color(1, 1, 1)],
	"ceiling": ["PlasterClean", 3.0, Color(1.08, 1.08, 1.08)],
	"wood": ["WoodFloor007", 1.6, Color(1.08, 1.05, 1.02)],
	"wood_dark": ["WoodFloor011", 1.6, Color(1.45, 1.35, 1.3)],
	"wood_light": ["WoodFloor012", 1.6, Color(1, 1, 1)],
	"tile": ["Tiles002", 1.2, Color(1, 1, 1)],
	"subway": ["Tiles008", 0.8, Color(1, 1, 1)],
	"checker": ["Tiles014", 1.0, Color(1, 1, 1)],
	"marble": ["Tiles017", 1.6, Color(1, 1, 1)],
	"carpet": ["Carpet012", 1.5, Color(1, 1, 1)],
	"carpet_beige": ["Carpet008", 1.5, Color(1, 1, 1)],
}
static var _cache := {}
## Painted walls: clean paint colour with a faint plaster relief (no grey concrete, no mould).
const WALL_PAINT := {"plaster": "#efe8dc", "plaster_warm": "#ead7b8", "plaster_grey": "#d6dde3", "plaster_old": "#d3dfcb",
	"ceiling": "#f6f4f0"}
## per style: the colours rooms of that kind get painted in (picked per building and floor)
const STYLE_PAINTS := {
	"modern": ["#f1f1ee", "#dfe5ea", "#cfd8d6", "#e9e2d6", "#c9d3dc", "#2f3a45"],
	"classic": ["#ead7b8", "#e3c9a6", "#c98f6b", "#b8c4a7", "#e6d3c1", "#8f6f5a"],
	"simple": ["#efe8dc", "#f3eee6", "#e4ecef", "#efe3cf", "#dfe8d8"],
	"student": ["#f2d16b", "#8ec5e8", "#f0a38f", "#b9dca0", "#c9b3e6", "#efe8dc"],
	"-": ["#efe8dc", "#ead7b8", "#d6dde3", "#d3dfcb", "#f0dcc8", "#cbd9e6", "#e9d5d1"]}

static func paint_kind(style: String, seed: int) -> String:
	var pal: Array = STYLE_PAINTS.get(style, STYLE_PAINTS["-"])
	return "paint:" + str(pal[absi(seed) % pal.size()])

static func _paint(hex: String) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = Color.html(hex)
	m.normal_enabled = true
	m.normal_texture = load("res://assets/mat/PlasterClean_NormalGL.jpg")
	m.normal_scale = 0.35
	m.roughness = 0.88
	m.uv1_triplanar = true
	m.uv1_world_triplanar = true
	m.uv1_scale = Vector3.ONE / 2.2
	m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
	return m

static func get_mat(kind: String) -> StandardMaterial3D:
	if _cache.has(kind): return _cache[kind]
	if kind.begins_with("paint:") or WALL_PAINT.has(kind):
		_cache[kind] = _paint(kind.substr(6) if kind.begins_with("paint:") else WALL_PAINT[kind])
		return _cache[kind]
	if not SETS.has(kind): return null
	var s: Array = SETS[kind]
	var base := "res://assets/mat/%s_" % s[0]
	var m := StandardMaterial3D.new()
	m.albedo_texture = load(base + "Color.jpg")
	m.albedo_color = s[2]
	m.normal_enabled = true
	m.normal_texture = load(base + "NormalGL.jpg")
	m.normal_scale = 0.8
	m.roughness_texture = load(base + "Roughness.jpg")
	m.roughness_texture_channel = BaseMaterial3D.TEXTURE_CHANNEL_GRAYSCALE
	m.uv1_triplanar = true
	m.uv1_world_triplanar = true
	m.uv1_scale = Vector3.ONE / float(s[1])
	m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
	_cache[kind] = m
	return m
