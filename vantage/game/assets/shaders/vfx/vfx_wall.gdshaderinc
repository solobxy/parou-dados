// Parede de gás ou de fogo (cortina vertical). Malha: QuadMesh 1x1 escalado para (comprimento, altura).
// Ideia do campo de forças da GDQuest (MIT, ver CREDITS) adaptada: ruído a subir, erosão no topo, pontas suaves.
#include "res://assets/shaders/vfx/vfx_common.gdshaderinc"
uniform vec4 col_a : source_color = vec4(0.25, 0.55, 0.2, 1.0);   // escuro / base
uniform vec4 col_b : source_color = vec4(0.6, 1.0, 0.45, 1.0);    // claro / topo das chamas
uniform float opacity = 0.92;
uniform float glow = 1.0;
uniform float speed = 0.35;
uniform float seed = 0.0;
uniform float fade = 1.0;      // 0..1 entrada/saída

varying vec2 wuv;
varying vec2 wsz;

void vertex() {
	wsz = vec2(length(MODEL_MATRIX[0].xyz), length(MODEL_MATRIX[1].xyz));
	wuv = vec2(UV.x * wsz.x, (1.0 - UV.y) * wsz.y);
}

void fragment() {
	float t = TIME * speed;
	float h = clamp(wuv.y / max(wsz.y, 0.01), 0.0, 1.0);
	vec2 p = wuv * 0.16 + vec2(seed, 0.0);
	float n = vfx_warp(p + vec2(0.0, -t), TIME);
	float d = texture(noise_tex, wuv * vec2(0.5, 0.35) + vec2(seed * 1.7, -t * 2.2)).g;
	float dens = n * 0.75 + d * 0.35;
	// as pontas e o topo desfazem-se com o ruído
	float ends = smoothstep(0.0, 0.9, wuv.x) * smoothstep(0.0, 0.9, wsz.x - wuv.x);
#ifdef FIRE
	// chamas desenhadas: faixas de cor nítidas (vermelho, laranja, amarelo), sem somar luz (não fica branco)
	float sway = (texture(noise_tex, wuv * vec2(0.08, 0.05) + vec2(seed, -t * 0.6)).r - 0.5) * 0.35;
	float f2 = texture(noise_tex, wuv * vec2(0.22, 0.14) + vec2(seed * 1.3, -t * 1.7)).r;
	float fd = n * 0.65 + f2 * 0.55;
	float cut = mix(0.05, 1.05, pow(clamp(h + sway * h, 0.0, 1.0), 1.0));
	float v = fd * ends - cut + 0.12;
	float a = smoothstep(0.0, 0.035, v);
	vec3 c = col_a.rgb;
	c = mix(c, col_b.rgb, smoothstep(0.1, 0.14, v));
	c = mix(c, vec3(1.0, 0.8, 0.3), smoothstep(0.32, 0.36, v));
	ALBEDO = c * glow;
	ALPHA = a * fade * opacity;
#else
	float g2 = texture(noise_tex, wuv * vec2(0.3, 0.2) + vec2(seed * 1.7, -t * 1.2)).r;
	dens = n * 0.7 + g2 * 0.45;
	float cut = mix(0.0, 0.8, pow(h, 2.2));
	float v = dens * ends - cut;
	float a = smoothstep(0.0, 0.22, v);
	vec3 c = mix(col_a.rgb, col_b.rgb, smoothstep(0.1, 0.6, dens));
	c += col_b.rgb * 0.25 * smoothstep(0.06, 0.0, abs(v - 0.04));   // contorno mais claro
	ALBEDO = c * glow;
	ALPHA = a * fade * opacity;
#endif
}
