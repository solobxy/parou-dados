shader_type spatial;
render_mode cull_back, diffuse_toon, specular_toon;
// Sombreamento estilizado (como os heróis do Valorant): luz em degraus suaves, brilho em toon e contorno de luz
// (rim) que separa a personagem do fundo. O detalhe dos tecidos fica, mas mais suave.
// One material for every character of a body type. The look is baked into the vertices (CharKit):
//   COLOR   rgb = main colour (sRGB), a = metallic
//   CUSTOM0 rgb = second colour (sRGB), a = roughness
//   CUSTOM1 r = pattern / 32, g = fabric layer / 16, b = emission, a = slot / 16
//   UV2.y   1 on accent parts (cuffs, hems, soles, brims) -> second colour
// Slots: 0 skin, 1 eyes, 2 hair (texture 1), 3 hair (texture 2), 4+ clothing.

uniform sampler2D skin_tex : source_color, filter_linear_mipmap_anisotropic;
uniform sampler2D skin_nrm : hint_normal, filter_linear_mipmap;
uniform sampler2D hair1 : source_color, filter_linear_mipmap;
uniform sampler2D hair2 : source_color, filter_linear_mipmap;
uniform sampler2D eyes : source_color, filter_linear_mipmap;
uniform sampler2DArray fabric : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2DArray fabric_n : hint_normal, filter_linear_mipmap, repeat_enable;
uniform vec3 skin_ref = vec3(0.6544, 0.4539, 0.3156);
uniform float fabric_scale = 2.6;
// 1 nos braços da 1.ª pessoa: roupa escura não fica um borrão preto ao sol (sobe o preto e reforça o contorno)
instance uniform float fp = 0.0;

varying vec4 v_a;
varying vec4 v_b;
varying vec4 v_c;
varying float v_acc;

vec3 lin(vec3 c) { return pow(max(c, vec3(0.0)), vec3(2.2)); }

float h21(vec2 p) {
	p = fract(p * vec2(123.34, 456.21));
	p += dot(p, p + 45.32);
	return fract(p.x * p.y);
}

float vnoise(vec2 p) {
	vec2 i = floor(p), f = fract(p);
	vec2 u = f * f * (3.0 - 2.0 * f);
	return mix(mix(h21(i), h21(i + vec2(1, 0)), u.x), mix(h21(i + vec2(0, 1)), h21(i + vec2(1, 1)), u.x), u.y);
}

float fbm(vec2 p) {
	return vnoise(p) * 0.6 + vnoise(p * 2.03 + 7.1) * 0.3 + vnoise(p * 4.1 + 3.3) * 0.1;
}

void vertex() {
	v_a = COLOR;
	v_b = CUSTOM0;
	v_c = CUSTOM1;
	v_acc = UV2.y;
}

void fragment() {
	int slot = int(v_c.a * 16.0 + 0.5);
	vec3 alb;
	float rough = 0.6;
	float metal = 0.0;
	vec3 emi = vec3(0.0);
	if (slot == 0) {
		vec3 t = texture(skin_tex, UV).rgb;
		vec3 ts = pow(t, vec3(1.0 / 2.2));
		float mx = max(ts.r, max(ts.g, ts.b));
		float mn = min(ts.r, min(ts.g, ts.b));
		float sat = (mx - mn) / max(mx, 0.001);
		float m = smoothstep(0.16, 0.3, sat);
		vec3 tinted = t / lin(skin_ref) * lin(v_a.rgb);
		alb = mix(t, tinted, m);
		NORMAL_MAP = texture(skin_nrm, UV).rgb;
		rough = 0.62;
	} else if (slot == 1) {
		alb = texture(eyes, UV).rgb;
		rough = 0.22;
	} else if (slot <= 3) {
		vec3 h = slot == 2 ? texture(hair1, UV).rgb : texture(hair2, UV).rgb;
		float l = dot(pow(h, vec3(1.0 / 2.2)), vec3(0.333));
		alb = lin(v_a.rgb) * (0.25 + l * 1.05);
		rough = 0.48;
	} else {
		int pat = int(v_c.r * 32.0 + 0.5);
		float layer = floor(v_c.g * 16.0 + 0.5);
		vec3 ca = lin(v_a.rgb);
		vec3 cb = lin(v_b.rgb);
		vec2 uv = UV;
		float k = 0.0;
		if (v_acc > 0.5) {
			k = 1.0;
		} else if (pat == 1) { // woodland camo: two blob layers
			float n1 = fbm(uv * 5.0);
			float n2 = fbm(uv * 5.0 + 19.7);
			k = step(0.55, n1);
			ca = mix(ca, ca * 0.45, step(0.6, n2) * (1.0 - k));
		} else if (pat == 2) { // stripes
			k = step(0.5, fract(uv.y * 14.0));
		} else if (pat == 3) { // checker
			vec2 c = floor(uv * 12.0);
			k = mod(c.x + c.y, 2.0);
		} else if (pat == 4) { // plaid from the woven tile
			vec3 p = texture(fabric, vec3(uv * fabric_scale, 7.0)).rgb;
			k = smoothstep(0.15, 0.45, dot(p, vec3(0.333)));
		} else if (pat == 5) { // tiger
			k = smoothstep(0.45, 0.55, sin(uv.y * 38.0 + fbm(uv * 7.0) * 9.0) * 0.5 + 0.5);
		} else if (pat == 7) { // digital camo
			vec2 c = floor(uv * 40.0);
			float n = fbm(c * 0.09);
			k = step(0.52, n);
			ca = mix(ca, ca * 0.5, step(0.6, h21(c)) * (1.0 - k) * step(0.42, n));
		} else if (pat == 8) { // spots
			vec2 c = floor(uv * 9.0);
			vec2 f = fract(uv * 9.0) - 0.5 - (vec2(h21(c), h21(c + 3.1)) - 0.5) * 0.5;
			k = 1.0 - smoothstep(0.16, 0.22, length(f) + fbm(uv * 30.0) * 0.06);
		}
		alb = mix(ca, cb, k);
		if (pat == 6) { // holographic
			float f = dot(NORMAL, VIEW);
			alb = 0.6 + 0.32 * cos(6.2831 * (vec3(0.0, 0.33, 0.67) + f * 1.4 + uv.y * 1.2));
			alb = lin(alb);
		}
		vec4 ft = texture(fabric, vec3(uv * fabric_scale, layer));
		alb *= ft.r / 0.694;
		NORMAL_MAP = texture(fabric_n, vec3(uv * fabric_scale, layer)).rgb;
		NORMAL_MAP_DEPTH = 0.8;
		metal = v_a.a;
		rough = max(0.05, v_b.a);
		emi = alb * v_c.b * 4.0;
	}
	if (fp > 0.5 && slot != 0) alb = max(alb, vec3(0.05)) + vec3(0.012);
	ALBEDO = alb;
	ROUGHNESS = clamp(rough + 0.12, 0.0, 1.0);
	METALLIC = metal;
	EMISSION = emi;
	RIM = slot == 1 ? 0.0 : mix(0.45, 0.85, fp);
	RIM_TINT = 0.55;
	NORMAL_MAP_DEPTH = slot >= 4 ? 0.45 : 0.6;
}
