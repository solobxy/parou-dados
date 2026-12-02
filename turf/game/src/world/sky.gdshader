shader_type sky;
// Three real HDR skies (Poly Haven, CC0) mixed by time of day.
uniform sampler2D day : filter_linear, repeat_enable;
uniform sampler2D dusk : filter_linear, repeat_enable;
uniform sampler2D night : filter_linear, repeat_enable;
uniform float w_day = 1.0;
uniform float w_dusk = 0.0;
uniform float w_night = 0.0;
uniform float exposure = 1.0;
void sky() {
	vec2 uv = SKY_COORDS;
	vec3 c = texture(day, uv).rgb * w_day + texture(dusk, uv).rgb * w_dusk + texture(night, uv).rgb * w_night;
	COLOR = c * exposure;
}
