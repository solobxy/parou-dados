class_name Mats
extends RefCounted
## Interior PBR materials (ambientCG, CC0) with world-space triplanar mapping, shared by every room.

const SETS := {
	"plaster": ["PlasterClean", 2.2, Color(1, 1, 1)],
	"plaster_warm": ["PlasterWarm", 2.2, Color(1, 1, 1)],
	"plaster_grey": ["PlasterGrey", 2.2, Color(1, 1, 1)],
	"plaster_old": ["PaintedPlaster006", 2.2, Color(1, 1, 1)],
	"ceiling": ["PlasterClean", 3.0, Color(1.08, 1.08, 1.08)],
	"wood": ["WoodFloor007", 1.6, Color(1, 1, 1)],
	"wood_dark": ["WoodFloor011", 1.6, Color(1, 1, 1)],
	"wood_light": ["WoodFloor012", 1.6, Color(1, 1, 1)],
	"tile": ["Tiles002", 1.2, Color(1, 1, 1)],
	"subway": ["Tiles008", 0.8, Color(1, 1, 1)],
	"checker": ["Tiles014", 1.0, Color(1, 1, 1)],
	"marble": ["Tiles017", 1.6, Color(1, 1, 1)],
	"carpet": ["Carpet012", 1.5, Color(1, 1, 1)],
	"carpet_beige": ["Carpet008", 1.5, Color(1, 1, 1)],
}
static var _cache := {}

static func get_mat(kind: String) -> StandardMaterial3D:
	if _cache.has(kind): return _cache[kind]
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
