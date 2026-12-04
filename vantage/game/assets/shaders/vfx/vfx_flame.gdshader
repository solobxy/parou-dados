// Chama estilizada (cartão virado para a câmara, sempre na vertical). Baseado no "Stylized fire" da GDQuest
// (MIT, a partir do guia da MinionsArt): ruído a subir com erosão e faixas de cor nítidas.
// Malha: QuadMesh com center_offset (0, 0.5, 0) para a base ficar no chão.
shader_type spatial;
render_mode blend_mix, unshaded, cull_disabled, depth_draw_never, shadows_disabled;
#include "res://assets/shaders/vfx/vfx_common.gdshaderinc"
uniform vec4 col_hot : source_color = vec4(1.0, 0.95, 0.7, 1.0);
uniform vec4 col_mid : source_color = vec4(1.0, 0.55, 0.15, 1.0);
uniform vec4 col_out : source_color = vec4(0.85, 0.18, 0.06, 1.0);
uniform float glow = 1.2;
uniform float speed = 1.4;
uniform float fade = 1.0;

varying float seed;

void vertex() {
	vec3 pos = MODEL_MATRIX[3].xyz;
	vec3 f = INV_VIEW_MATRIX[3].xyz - pos; f.y = 0.0;
	f = length(f) > 0.001 ? normalize(f) : vec3(0.0, 0.0, 1.0);
	vec3 r = normalize(cross(vec3(0.0, 1.0, 0.0), f));
	float sx = length(MODEL_MATRIX[0].xyz), sy = length(MODEL_MATRIX[1].xyz);
	MODELVIEW_MATRIX = VIEW_MATRIX * mat4(vec4(r * sx, 0.0), vec4(0.0, sy, 0.0, 0.0), vec4(f * sx, 0.0), vec4(pos, 1.0));
	seed = fract(pos.x * 0.173 + pos.z * 0.311);
}

void fragment() {
	float x = (UV.x - 0.5) * 2.0;
	float y = 1.0 - UV.y;
	float n = texture(noise_tex, vec2(UV.x * 0.6 + seed * 7.0, y * 0.7 - TIME * speed * 0.6)).r;
	float n2 = texture(noise_tex, vec2(UV.x * 0.9 - seed * 3.0, y * 0.9 - TIME * speed) + vec2(0.37, 0.61)).r;
	// a chama ondula mais em cima e é redonda em baixo
	float xd = x + (n - 0.5) * 0.7 * y;
	float w = sqrt(max(1.0 - y, 0.0)) * 0.92;
	float body = (1.0 - smoothstep(w * 0.55, w, abs(xd))) * smoothstep(0.0, 0.12, y);
	// línguas de fogo: em cima o ruído come a chama, em baixo fica cheia
	float v = body * (0.55 + n2 * 0.5) - y * (0.3 + n * 0.6);
	float a = smoothstep(0.08, 0.12, v);
	vec3 c = col_out.rgb;
	c = mix(c, col_mid.rgb, smoothstep(0.2, 0.24, v));
	c = mix(c, col_hot.rgb, smoothstep(0.42, 0.46, v));
	ALBEDO = c * glow;
	ALPHA = a * fade;
}
