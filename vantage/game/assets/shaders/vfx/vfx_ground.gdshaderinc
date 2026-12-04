// Zona no chão (poça de fogo/ácido, campos, aviso do ataque, fissuras, portal). QuadMesh 2x2 deitado.
// shape: 0 disco, 1 faixa (comprimento = escala X), 2 cone (vértice em baixo, abre para a frente)
#include "res://assets/shaders/vfx/vfx_common.gdshaderinc"
uniform vec4 col_in : source_color = vec4(1.0, 0.5, 0.2, 1.0);
uniform vec4 col_rim : source_color = vec4(1.0, 0.8, 0.4, 1.0);
uniform vec4 chan = vec4(1.0, 0.0, 0.0, 0.0);   // canal do ruído usado no padrão de dentro
uniform float inner = 0.55;     // opacidade de dentro
uniform float rim_w = 0.08;     // largura do anel
uniform float glow = 1.4;
uniform float spin = 0.05;      // rotação do padrão
uniform float flow = 0.1;       // padrão a ir para fora (+) ou para dentro (-)
uniform float scale = 1.0;
uniform float fade = 1.0;
uniform float pulse = 0.0;
uniform int shape = 0;
uniform float seed = 0.0;

varying vec2 wsz;
void vertex() {
	wsz = vec2(length(MODEL_MATRIX[0].xyz), length(MODEL_MATRIX[2].xyz));
}

void fragment() {
	vec2 p = (UV - 0.5) * 2.0;
	float t = TIME;
	float d;
	vec2 puv;
	if (shape == 1) {
		d = max(abs(p.y), smoothstep(0.7, 1.0, abs(p.x)));
		puv = vec2(p.x * wsz.x * 0.16, p.y * 0.5);
	} else if (shape == 2) {
		float y = 1.0 - UV.y;
		float half_w = y;   // o script dá a largura certa ao cone (escala X = comprimento × tan(ângulo/2))
		float lx = (UV.x - 0.5) * 2.0;
		d = max(abs(lx) / max(half_w, 0.001), y);
		d = max(d, 1.0 - smoothstep(0.0, 0.08, y));
		puv = vec2(lx * 0.5, y) * scale * 1.5;
	} else {
		d = length(p);
		float a = atan(p.y, p.x) / 6.2831853;
		puv = vec2(a * 3.0 + t * spin, d * scale - t * flow);
	}
	float edge = (texture(noise_tex, UV * 1.3 + vec2(seed, t * 0.03)).r - 0.5) * 0.12;
	float dn = d + edge;
	float body = 1.0 - smoothstep(0.92, 1.0, dn);
	float rim = smoothstep(1.0 - rim_w - 0.06, 1.0 - rim_w * 0.4, dn) * body;
	float pat = dot(texture(noise_tex, puv + vec2(seed)), chan);
	pat = mix(pat, dot(texture(noise_tex, puv * 1.9 - vec2(t * 0.04, seed)), chan), 0.4);
	float pu = 1.0 + pulse * sin(t * 6.0);
	vec3 c = mix(col_in.rgb * (0.45 + pat), col_rim.rgb * 1.3, rim);
	ALBEDO = c * glow * pu;
	ALPHA = clamp(body * inner * (0.35 + pat) + rim, 0.0, 1.0) * fade * col_in.a;
}
