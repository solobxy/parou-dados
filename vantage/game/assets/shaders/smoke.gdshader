shader_type spatial;
// Esfera de fumo das habilidades. Núcleo opaco (tapa mesmo a vista) e casca exterior com a borda a "ferver":
// a casca empurra os vértices com o ruído e desfaz a borda (fresnel), como o fumo do Omen recriado pela NekotoArts
// (CC0, godotshaders.com). Ruído próprio (assets/fx/vfx_noise.png) torcido e a rodar devagar, luz falsa de cima,
// orla com a cor do agente e entrada/saída por dissolução. Vista de dentro (faces de trás) cobre o ecrã.
render_mode blend_mix, depth_draw_always, cull_disabled, unshaded, shadows_disabled;
// shell = 0: núcleo opaco; shell = 1: casca exterior transparente que suaviza a borda
#include "res://assets/shaders/vfx/vfx_common.gdshaderinc"

uniform sampler2D smoke_tex : source_color, filter_linear_mipmap, repeat_enable;
uniform vec3 tint : source_color = vec3(0.6, 0.62, 0.66);
uniform vec3 tint2 : source_color = vec3(0.35, 0.37, 0.42);
uniform vec3 rim : source_color = vec3(0.8, 0.8, 0.9);
uniform float alpha = 1.0;
uniform float t_scale = 0.18;
uniform float shell = 0.0;
uniform float dissolve = 0.0;   // 0 inteiro, 1 desfeito

varying vec3 wpos;
varying vec3 lnrm;

void vertex() {
	lnrm = NORMAL;
	if (shell > 0.5) {
		vec3 o = MODEL_MATRIX[3].xyz;
		float n = textureLod(noise_tex, UV * vec2(4.0, 2.0) + vec2(TIME * 0.02, o.x * 0.1), 0.0).r;
		VERTEX += NORMAL * (n - 0.45) * 0.14;
	}
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	float t = TIME * 0.035;
	vec3 n = abs(lnrm);
	vec2 uv = n.y > 0.6 ? wpos.xz : (n.x > 0.6 ? wpos.zy : wpos.xy);
	float a = texture(smoke_tex, uv * t_scale + vec2(t, -t * 0.7)).a;
	float w = vfx_warp(uv * 0.09, TIME * 0.6);
	float b = texture(noise_tex, uv * 0.21 + vec2(-t * 1.3, t)).g;
	float puff = clamp(a * 0.45 + w * 0.55 + b * 0.25, 0.0, 1.0);
	float fres = clamp(dot(NORMAL, VIEW), 0.0, 1.0);
	vec3 col = mix(tint2, tint, smoothstep(0.25, 0.85, puff));
	// luz de cima e sombra em baixo, com bandas suaves (aspeto desenhado)
	float up = smoothstep(-0.4, 1.0, normalize(lnrm).y);
	col *= 0.72 + 0.38 * up;
	col = mix(col, rim, (1.0 - fres) * 0.35 * (0.5 + puff));
	ALBEDO = col;
	float dis = smoothstep(dissolve - 0.08, dissolve + 0.02, w * 0.85 + 0.1);
	if (shell > 0.5) {
		float edge = FRONT_FACING ? smoothstep(0.0, 0.6, fres) : 1.0;
		ALPHA = alpha * edge * (0.3 + 0.7 * smoothstep(0.2, 0.75, puff)) * dis;
	} else {
		ALPHA = alpha * dis;
	}
}
