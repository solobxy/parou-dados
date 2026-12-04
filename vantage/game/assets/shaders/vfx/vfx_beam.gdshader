// Feixe (Lancefall da Sola, coluna do Orbital Lance, pilar do Second Wind). Malha: CylinderMesh aberto, alinhado
// com o eixo Y; o núcleo fica branco e as bordas da cor do agente, com ruído a correr ao longo do feixe.
shader_type spatial;
render_mode blend_add, unshaded, cull_disabled, depth_draw_never, shadows_disabled;
#include "res://assets/shaders/vfx/vfx_common.gdshaderinc"
uniform vec4 color : source_color = vec4(1.0, 0.6, 0.2, 1.0);
uniform float speed = 2.0;
uniform float fade = 1.0;
uniform float glow = 2.0;
uniform float len_scale = 0.05;   // repetições do padrão por metro
uniform float core_white = 1.0;   // quanto o centro fica branco

varying float L;
void vertex() { L = length(MODEL_MATRIX[1].xyz); }

void fragment() {
	float core = pow(clamp(abs(dot(NORMAL, VIEW)), 0.0, 1.0), 1.5);
	float n = texture(noise_tex, vec2(UV.x * 2.0, UV.y * L * len_scale - TIME * speed)).r;
	float n2 = texture(noise_tex, vec2(UV.x * 3.0 + 0.3, UV.y * L * len_scale * 2.3 - TIME * speed * 1.7)).a;
	float ends = smoothstep(0.0, 0.03, UV.y) * smoothstep(0.0, 0.03, 1.0 - UV.y);
	vec3 c = mix(color.rgb, vec3(1.0), smoothstep(0.55, 0.95, core) * core_white);
	ALBEDO = c * glow * (0.7 + 0.6 * n + n2 * 0.8);
	ALPHA = clamp(core * (0.5 + n) + n2 * 0.4, 0.0, 1.0) * ends * fade;
}
