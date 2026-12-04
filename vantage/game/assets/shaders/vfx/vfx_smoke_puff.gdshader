// Nuvem curta (poeira do sismo, fumo depois da explosão, teletransporte): cartão virado para a câmara com ruído
// a desfazer as bordas. prog 0..1 (o script anima).
shader_type spatial;
render_mode blend_mix, unshaded, cull_disabled, depth_draw_never, shadows_disabled;
#include "res://assets/shaders/vfx/vfx_common.gdshaderinc"
uniform vec4 color : source_color = vec4(0.5, 0.45, 0.4, 0.8);
uniform vec4 color2 : source_color = vec4(0.3, 0.27, 0.25, 0.8);
uniform float prog = 0.0;
uniform float seed = 0.0;
void vertex() {
	MODELVIEW_MATRIX = VIEW_MATRIX * mat4(INV_VIEW_MATRIX[0] * length(MODEL_MATRIX[0].xyz), INV_VIEW_MATRIX[1] * length(MODEL_MATRIX[1].xyz), INV_VIEW_MATRIX[2], MODEL_MATRIX[3]);
}
void fragment() {
	vec2 p = (UV - 0.5) * 2.0;
	float d = length(p);
	float n = vfx_warp(UV * 0.8 + vec2(seed, -prog * 0.3), TIME + seed * 10.0);
	float v = (1.0 - d) * (0.6 + n * 0.8) - prog * 0.9;
	ALBEDO = mix(color2.rgb, color.rgb, smoothstep(0.1, 0.5, n));
	ALPHA = smoothstep(0.0, 0.12, v) * color.a;
}
