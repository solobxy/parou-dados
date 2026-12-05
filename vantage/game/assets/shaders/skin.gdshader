shader_type spatial;
// Acabamento das armas (skins) com texturas reais (ambientCG, CC0) projetadas no espaço do objeto (as armas não
// têm UV). Uma zona por material: 0 corpo, 1 detalhe, 2 metal, 3 punho, 4 brilho.
// pattern: 0 liso, 1 faixas (pedra com veios coloridos), 2 metal precioso, 3 veios (rachas de ouro/brasa),
//          4 fibra de carbono com néon, 5 orgânico (musgo, água) com gradiente de cor,
//          6 preto cromado com ouro (corpo e lâmina em preto espelhado, detalhes em ouro polido)
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

uniform int zone = 0;
uniform int pattern = 0;
uniform sampler2D tex_a : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D tex_b : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform float tscale = 4.0;          // repetições por metro
uniform float vein_cut = 0.62;       // limiar dos veios (padrão 3)
uniform vec3 body : source_color = vec3(0.13, 0.14, 0.16);
uniform vec3 accent : source_color = vec3(0.55, 0.57, 0.6);
uniform vec3 metal : source_color = vec3(0.32, 0.33, 0.35);
uniform vec3 grip : source_color = vec3(0.06, 0.06, 0.065);
uniform vec3 glow : source_color = vec3(0.4, 0.9, 0.9);
uniform vec3 glow2 : source_color = vec3(0.7, 0.4, 1.0);
uniform float metallic_v = 0.4;
uniform float rough_v = 0.4;
uniform float emit = 0.0;
uniform float anim = 0.0;
uniform float flash = 0.0;           // brilho extra ao disparar / inspecionar
// mapa de normais cozido de cada modelo (arestas redondas e superfícies macias); nmap_k = 0 desliga
uniform sampler2D nmap : hint_normal, filter_linear_mipmap_anisotropic;
uniform float nmap_k = 0.0;

varying vec3 opos;
varying vec3 onrm;

// amostragem triplanar no espaço do objeto (com deslize opcional para as skins animadas)
vec4 tri(sampler2D t, vec3 p, vec3 n, vec2 drift) {
	vec3 w = pow(abs(n), vec3(4.0)); w /= (w.x + w.y + w.z + 1e-5);
	return texture(t, p.zy + drift) * w.x + texture(t, p.xz + drift) * w.y + texture(t, p.xy + drift) * w.z;
}
float lum(vec3 c) { return dot(c, vec3(0.299, 0.587, 0.114)); }

void vertex() {
	opos = VERTEX;
	onrm = NORMAL;
}

void fragment() {
	vec3 col = body;
	vec3 em = vec3(0.0);
	float met = metallic_v;
	float rou = rough_v;
	float t = TIME * anim;
	vec3 p = opos * tscale;
	if (zone == 1) { col = accent; }
	else if (zone == 2) { col = metal; met = 0.85; rou = 0.3; }
	else if (zone == 3) { col = grip; met = 0.0; rou = 0.8; }
	else if (zone == 4) { col = glow * 0.35; em = glow * (0.6 + emit) * (0.85 + 0.15 * sin(TIME * 3.0 * anim)); }

	if (zone == 0 || zone == 1) {
		vec3 a = tri(tex_a, p, onrm, vec2(0.0, t * 0.02)).rgb;
		float la = lum(a);
		if (pattern == 1) {
			// faixas: a luminância da pedra escolhe entre duas cores; as faixas claras brilham
			float k = smoothstep(0.25, 0.85, la);
			vec3 c2 = mix(glow, glow2, smoothstep(0.3, 0.75, lum(tri(tex_a, p * 0.37, onrm, vec2(t * 0.015, 0.0)).rgb)));
			col = zone == 0 ? mix(body, c2 * 0.55, k) : mix(accent, c2, k * 0.5);
			em += c2 * pow(k, 3.0) * emit * (zone == 0 ? 0.7 : 0.35);
			rou = 0.22; met = 0.55;
		} else if (pattern == 2) {
			// metal precioso: cor da textura tingida, muito metálico
			col = (zone == 0 ? body : accent) * (0.55 + 0.9 * la);
			met = zone == 0 ? metallic_v : 0.95; rou = mix(0.18, 0.4, 1.0 - la);
		} else if (pattern == 3) {
			// veios: base lisa + rachas da segunda textura em ouro (ou brasa)
			vec3 vb = tri(tex_b, p * 0.8, onrm, vec2(0.0)).rgb;
			float v = pow(vb.g, 0.4545);   // canal verde (de volta a sRGB): brasa amarela na lava, veio branco no mármore
			float vein = smoothstep(vein_cut, vein_cut + 0.08, v);
			vec3 base = zone == 0 ? body * (0.75 + 0.45 * la) : accent * 0.7;
			col = mix(base, accent, vein);
			met = mix(metallic_v, 1.0, vein); rou = mix(rough_v, 0.18, vein);
			em += glow * vein * emit * (0.75 + 0.25 * sin(TIME * 2.0 * anim + v * 6.0));
		} else if (pattern == 4) {
			// carbono escuro com riscas de néon diagonais (gradiente de cor ao longo da arma)
			vec3 ng = mix(glow, glow2, smoothstep(-0.3, 0.3, opos.z));
			float la_s = pow(la, 0.4545);
			col = zone == 0 ? body + ng * 0.06 + vec3(la_s * 0.22) : accent * 0.6;
			met = 0.35; rou = mix(0.45, 0.2, la_s);
			float sd = abs(fract(opos.z * 5.0 + opos.y * 2.5 - t * 0.2) - 0.5);
			float line = 1.0 - smoothstep(0.015, 0.04, sd);
			em += ng * line * emit * (zone == 0 ? 1.0 : 0.5);
		} else if (pattern == 5) {
			// orgânico: textura tingida com gradiente ao longo da arma
			float g = smoothstep(-0.35, 0.45, -opos.z + opos.y * 0.5);
			vec3 tint = mix(body, accent, g * 0.6);
			float las = pow(la, 0.4545);
			col = zone == 0 ? tint * (0.35 + 1.0 * las) : accent * (0.5 + 0.6 * las);
			rou = mix(rough_v, rough_v * 0.6, las);
		} else if (pattern == 6) {
			// preto cromado + ouro polido: o preto reflete o céu (muito liso), o ouro é metal puro com leve brilho irregular
			float lc = pow(la, 0.4545);
			if (zone == 0) { col = body * (0.6 + 1.0 * lc); met = metallic_v; rou = mix(rough_v, rough_v * 2.0, 1.0 - lc); }
			else { col = accent * (0.62 + 0.3 * lc); met = 1.0; rou = mix(0.13, 0.26, 1.0 - lc); }
		}
	}
	if (pattern == 6 && zone == 2) { met = 0.97; rou = 0.1; }
	if (nmap_k > 0.0) { NORMAL_MAP = texture(nmap, UV).rgb; NORMAL_MAP_DEPTH = nmap_k; }
	if (pattern == 6) {
		// reflexo falso de estúdio (céu claro em cima, chão escuro, faixas de luz que deslizam pelas faces planas):
		// o preto lê-se espelhado e o ouro cintila
		vec3 R = reflect(-VIEW, NORMAL);
		float fr = 0.35 + 0.65 * pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 2.5);
		float sky = smoothstep(-0.15, 0.85, R.y);
		float soft = 0.55 + 0.45 * sin(R.x * 1.7 - R.y * 1.3 + VERTEX.x * 7.0 - VERTEX.y * 5.0);
		float sw = sin(R.x * 2.5 + R.y * 2.0 + VERTEX.x * 16.0 - VERTEX.y * 11.0 + TIME * anim * 0.5);
		float strip = smoothstep(0.84, 0.985, sw) * (0.4 + 0.6 * sky);
		bool gold = (zone == 1 || zone == 4);
		vec3 rc = gold ? accent * 1.6 : vec3(0.5, 0.58, 0.72);
		em += rc * ((gold ? 0.55 : 0.4) * sky * sky * soft + (gold ? 1.1 : 0.8) * strip) * fr * (zone == 3 ? 0.1 : 1.0);
	}
	ALBEDO = col;
	METALLIC = met;
	ROUGHNESS = rou;
	EMISSION = em + vec3(flash);
}
