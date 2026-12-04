// Esfera ou cúpula de energia (orbe, portal, raio do estimulante, onda de revelação).
// Baseado no "Force field" da GDQuest (MIT): bordas brilhantes (fresnel), padrão a correr e linha de varrimento.
// Sem textura de profundidade (fica leve nos telemóveis fracos e funciona no modo de compatibilidade).
shader_type spatial;
render_mode blend_add, unshaded, cull_disabled, depth_draw_never, shadows_disabled;
#include "res://assets/shaders/vfx/vfx_common.gdshaderinc"
uniform vec4 color : source_color = vec4(0.4, 0.8, 1.0, 1.0);
uniform float edge_power = 3.0;
uniform float edge = 1.4;
uniform float center = 0.06;
uniform float pattern = 0.6;       // força das células
uniform float scroll = 0.03;
uniform float scan = 0.35;
uniform float fade = 1.0;
uniform float erode = 0.0;         // 0..1 desfaz-se pelo ruído (onda de choque a acabar)

void fragment() {
	float f = vfx_fres(NORMAL, VIEW, edge_power) * edge + center;
	vec4 nz = texture(noise_tex, UV * vec2(6.0, 3.0) + vec2(TIME * scroll));
	f *= mix(1.0, 0.35 + 1.3 * (1.0 - smoothstep(0.0, 0.18, nz.b)), pattern);
	float off = mod(-TIME * 0.5, 2.0) - 1.0;
	float sl = smoothstep(0.42, 0.5, UV.y + off) * (1.0 - smoothstep(0.5, 0.58, UV.y + off));
	float a = f + sl * scan;
	a *= smoothstep(erode - 0.05, erode + 0.05, nz.r * 0.9 + 0.08);
	ALBEDO = color.rgb * 1.6;
	ALPHA = clamp(a, 0.0, 1.0) * fade * color.a;
}
