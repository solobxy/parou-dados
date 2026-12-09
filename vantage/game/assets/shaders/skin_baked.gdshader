shader_type spatial;
// Skin com modelo e texturas próprios: albedo, normal e ORM cozidos de um
// modelo de 500 mil triângulos (tools/meshy_bake.py + tools/meshy_pack.py). ORM: R = máscara de luz, G = rugosidade, B = metálico.
// Por instância: build 0..1 monta a peça aos blocos com a borda acesa; sweep = faixa de luz que passa
// na tinta; pulse = brilho curto ao disparar.
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

uniform sampler2D alb : source_color, filter_linear_mipmap_anisotropic;
uniform sampler2D orm : filter_linear_mipmap_anisotropic;
uniform sampler2D nrm : hint_normal, filter_linear_mipmap_anisotropic;
uniform vec3 glow : source_color = vec3(0.25, 0.5, 1.0);
uniform vec3 glow2 : source_color = vec3(0.5, 0.85, 1.0);
uniform float emit = 1.0;
uniform float anim = 1.0;
uniform float cc_k = 1.0;          // verniz por cima do vidrado
uniform float nmap_k = 1.0;
uniform float rough_k = 1.0;

// variante de cor (chroma, skins.json "variants"): troca a matiz das partes pintadas e tinge as neutras (metal, marfim).
// Contas em sRGB aproximado (como as cores escolhidas no JSON). tint_k = 0: cores de origem.
uniform float tint_k = 0.0;
uniform float tint_h = 0.0;        // matiz nova das partes com cor (0..1)
uniform float from_h = -1.0;       // só troca as cores perto desta matiz (-1 = todas)
uniform float hue_w = 0.12;        // largura dessa faixa de matiz
uniform float t_sat = 1.0;         // saturação das partes com cor (×)
uniform float t_val = 1.0;         // brilho das partes com cor (×)
uniform vec3 wash = vec3(0.5);     // cor por cima das partes neutras (sobreposição: 0,5 = sem mudança)
uniform float wash_k = 0.0;
uniform float n_val = 1.0;         // brilho das partes neutras (×): escurecer metal claro (variantes «enegrecidas»)

instance uniform float build = 1.0;
instance uniform float sweep = -9.0;
instance uniform float pulse = 0.0;

varying vec3 opos;

float h31(vec3 p) { return fract(sin(dot(p, vec3(12.9898, 78.233, 37.719))) * 43758.5453); }

void vertex() { opos = VERTEX; }

vec3 rgb2hsv(vec3 c) {
	vec4 K = vec4(0.0, -1.0 / 3.0, 2.0 / 3.0, -1.0);
	vec4 p = mix(vec4(c.bg, K.wz), vec4(c.gb, K.xy), step(c.b, c.g));
	vec4 q = mix(vec4(p.xyw, c.r), vec4(c.r, p.yzx), step(p.x, c.r));
	float d = q.x - min(q.w, q.y);
	return vec3(abs(q.z + (q.w - q.y) / (6.0 * d + 1e-10)), d / (q.x + 1e-10), q.x);
}
vec3 hsv2rgb(vec3 c) {
	vec3 p = abs(fract(c.xxx + vec3(1.0, 2.0 / 3.0, 1.0 / 3.0)) * 6.0 - 3.0);
	return c.z * mix(vec3(1.0), clamp(p - 1.0, 0.0, 1.0), c.y);
}
vec3 overlay(vec3 b, vec3 o) {
	return mix(2.0 * b * o, 1.0 - 2.0 * (1.0 - b) * (1.0 - o), step(0.5, b));
}
vec3 chroma(vec3 col) {
	vec3 s = pow(max(col, vec3(0.0)), vec3(1.0 / 2.2));
	vec3 h = rgb2hsv(s);
	float colored = smoothstep(0.12, 0.32, h.y) * smoothstep(0.03, 0.10, h.z);
	if (from_h >= 0.0) {
		float d = abs(fract(h.x - from_h + 0.5) - 0.5);
		colored *= 1.0 - smoothstep(hue_w * 0.5, hue_w, d);
	}
	vec3 nc = hsv2rgb(vec3(tint_h, clamp(h.y * t_sat, 0.0, 1.0), clamp(h.z * t_val, 0.0, 1.0)));
	s = mix(s, nc, colored * tint_k);
	s *= mix(1.0, n_val, 1.0 - colored);
	s = mix(s, overlay(s, wash), wash_k * (1.0 - colored));
	return pow(s, vec3(2.2));
}

void fragment() {
	vec3 col = texture(alb, UV).rgb;
	if (tint_k > 0.0 || wash_k > 0.0) col = chroma(col);
	vec3 o = texture(orm, UV).rgb;
	float alongz = -opos.z;   // metros ao longo da arma (+ para a boca do cano)
	float paint = clamp(1.0 - dot(col, vec3(0.33)) * 1.25, 0.0, 1.0);   // tinta azul escura (o vidrado é claro)
	float met = o.b;
	float rou = clamp(o.g * rough_k, 0.2, 1.0);   // abaixo de 0,2 ficava espelho (brilho «molhado»)
	vec3 em = mix(glow, glow2, 0.5 + 0.5 * sin(TIME * 2.2 * anim + alongz * 9.0)) * o.r * (0.7 + emit);

	// faixa de luz da inspeção: acende a tinta e dá um brilho ao vidrado
	float band = exp(-pow((alongz - sweep) / 0.06, 2.0));
	em += mix(glow, glow2, 0.5) * band * (0.15 + 1.6 * paint + 1.5 * o.r) * emit;
	em += glow * pulse * (o.r * 2.0 + paint * 0.25);

	// montar: blocos de 2 cm aparecem de trás para a frente, cada um no seu momento, com a borda acesa
	if (build < 0.999) {
		float hh = h31(floor(opos / 0.02));
		float order = clamp(0.65 * hh + 0.35 * clamp((alongz + 0.45) / 1.1, 0.0, 1.0), 0.0, 1.0);
		float b = build * 1.12;
		if (order > b) discard;
		float edge = 1.0 - smoothstep(0.0, 0.1, b - order);
		em += mix(glow2, vec3(1.0), 0.3) * edge * 3.0;
		col = mix(col, glow, edge * 0.5);
	}

	NORMAL_MAP = texture(nrm, UV).rgb;
	NORMAL_MAP_DEPTH = nmap_k;
	ALBEDO = col;
	METALLIC = met;
	ROUGHNESS = rou;
	CLEARCOAT = (1.0 - met) * cc_k * 0.3;
	CLEARCOAT_ROUGHNESS = 0.22;
	EMISSION = em;
}
