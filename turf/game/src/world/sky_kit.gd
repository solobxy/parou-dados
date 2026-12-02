class_name SkyKit
extends RefCounted
## Builds the day/dusk/night sky material and sets weights from the hour.

static func make() -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = load("res://src/world/sky.gdshader")
	m.set_shader_parameter("day", load("res://assets/sky/kloofendal_48d_partly_cloudy_puresky_1k.hdr"))
	m.set_shader_parameter("dusk", load("res://assets/sky/qwantani_dusk_2_puresky_1k.hdr"))
	m.set_shader_parameter("night", load("res://assets/sky/qwantani_night_puresky_1k.hdr"))
	return m

## Weights for day, dusk (sunrise/sunset) and night at hour h.
static func weights(h: float) -> Vector3:
	var day := 0.0
	var dusk := 0.0
	var night := 0.0
	if h >= 7.5 and h <= 18.0: day = 1.0
	elif h > 18.0 and h < 19.5: var t := (h - 18.0) / 1.5; day = 1.0 - t; dusk = t
	elif h >= 19.5 and h < 21.0: var t2 := (h - 19.5) / 1.5; dusk = 1.0 - t2; night = t2
	elif h >= 5.0 and h < 6.5: var t3 := (h - 5.0) / 1.5; night = 1.0 - t3; dusk = t3
	elif h >= 6.5 and h < 7.5: var t4 := (h - 6.5); dusk = 1.0 - t4; day = t4
	else: night = 1.0
	return Vector3(day, dusk, night)

static func apply(m: ShaderMaterial, h: float) -> void:
	var w := weights(h)
	m.set_shader_parameter("w_day", w.x)
	m.set_shader_parameter("w_dusk", w.y)
	m.set_shader_parameter("w_night", w.z)
	m.set_shader_parameter("exposure", w.x + w.y * 0.9 + w.z * 0.22)
