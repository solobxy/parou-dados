// Parede de cristal (Rampart do Bram). Baseado no "Fresnel crystal" da GDQuest (MIT): brilho nas bordas a pulsar,
// mais células por dentro e fissuras que aparecem com o dano. Projeção pelo mundo (serve para a caixa esticada).
shader_type spatial;
render_mode blend_mix, cull_back, depth_draw_always, shadows_disabled, specular_schlick_ggx;
#include "res://assets/shaders/vfx/vfx_common.gdshaderinc"
uniform vec4 base : source_color = vec4(0.45, 0.85, 0.85, 1.0);
uniform vec4 edge : source_color = vec4(0.7, 1.0, 1.0, 1.0);
uniform float opacity = 0.86;
uniform float damage = 0.0;    // 0 inteira, 1 a partir
uniform float rise = 1.0;      // 0..1 a crescer do chão

varying vec3 wpos;
varying vec3 wnrm;
void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	wnrm = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}

void fragment() {
	vec3 an = abs(wnrm);
	vec2 uv = an.x > an.z ? wpos.zy : wpos.xy;
	if (an.y > 0.7) uv = wpos.xz;
	vec4 nz = texture(noise_tex, uv * 0.35);
	float frost = texture(noise_tex, uv * 0.9 + vec2(0.2, 0.7)).g;
	float lines = (1.0 - smoothstep(0.0, 0.07, nz.b)) * 0.5;      // arestas finas do gelo
	float crack = texture(noise_tex, uv * 0.11 + vec2(0.37, 0.11)).a;
	crack = smoothstep(0.93 - damage * 0.35, 0.97 - damage * 0.35, crack) * step(0.05, damage);
	float fr = vfx_fres(NORMAL, VIEW, 2.5);
	float topg = smoothstep(0.6, 1.0, fract(wpos.y / max(1.0, 3.0)));  // mais claro em cima
	float pul = 0.8 + 0.2 * sin(TIME * 2.2 + wpos.y * 1.5);
	vec3 c = mix(base.rgb * 0.75, base.rgb * 1.1, nz.r * 0.6 + frost * 0.4);
	ALBEDO = mix(c, edge.rgb, lines * 0.6 + topg * 0.15);
	METALLIC = 0.1;
	ROUGHNESS = 0.2;
	EMISSION = edge.rgb * (fr * 0.9 * pul + lines * 0.18) + vec3(0.9, 1.0, 1.0) * crack * 1.4;
	ALPHA = clamp(opacity + fr * 0.15 + crack, 0.0, 1.0) * smoothstep(0.0, 0.15, rise);
}
