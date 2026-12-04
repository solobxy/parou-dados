// Bola de fogo/energia de uma explosão. Ideia do "Stylized explosion" da GDQuest (MIT): o ruído decide onde ainda há
// fogo e onde já é fumo, e o fumo desfaz-se por erosão. prog vai de 0 a 1 durante a explosão (o script anima).
shader_type spatial;
render_mode blend_mix, unshaded, cull_back, depth_draw_never, shadows_disabled;
#include "res://assets/shaders/vfx/vfx_common.gdshaderinc"
uniform vec4 col_hot : source_color = vec4(1.0, 0.95, 0.75, 1.0);
uniform vec4 col_fire : source_color = vec4(1.0, 0.5, 0.12, 1.0);
uniform vec4 col_smoke : source_color = vec4(0.22, 0.2, 0.2, 1.0);
uniform float prog = 0.0;
uniform float glow = 1.1;
uniform float seed = 0.0;
uniform float bumps = 0.18;

varying float vn;
void vertex() {
	vn = textureLod(noise_tex, UV * vec2(2.0, 1.0) + vec2(seed, prog * 0.15), 0.0).r;
	VERTEX += NORMAL * (vn - 0.45) * bumps * (0.6 + prog);
}

void fragment() {
	float fr = clamp(dot(NORMAL, VIEW), 0.0, 1.0);
	float n = texture(noise_tex, UV * vec2(3.0, 1.5) + vec2(seed, -prog * 0.4)).r;
	float n2 = texture(noise_tex, UV * vec2(6.0, 3.0) - vec2(seed, prog * 0.6)).g;
	float heat = (n * 0.8 + 0.35) * (0.35 + fr * 0.8) - prog * 1.25;
	vec3 c = col_smoke.rgb * (0.6 + 0.6 * n2);
	c = mix(c, col_fire.rgb * glow, smoothstep(0.0, 0.05, heat));
	c = mix(c, col_hot.rgb * glow, smoothstep(0.34, 0.4, heat));
	float er = (n * 0.6 + n2 * 0.4) * (0.45 + fr * 0.7);
	ALBEDO = c;
	ALPHA = smoothstep(prog * 1.1 - 0.06, prog * 1.1 + 0.02, er + 0.12);
}
