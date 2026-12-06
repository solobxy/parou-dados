shader_type spatial;
// Skin de cerâmica (coleção «Azulejo»): vidrado branco com craquelê, azulejos pintados a azul-cobalto nas zonas
// «tile», cobalto vidrado no detalhe, metal azul-escuro e luz cobalto. As armas não têm UV: os azulejos são
// projetados no espaço do objeto pelo eixo dominante (sem mistura, para as juntas ficarem nítidas).
// Por instância (cada arma na mão ou no mundo anima sozinha):
//   build  0..1  os azulejos montam-se um a um, com a borda acesa (ao sacar; o carregador novo na recarga)
//   sweep        posição (metros ao longo da arma) de uma faixa de luz que passa nos azulejos (inspecionar)
//   pulse  0..1  brilho curto ao disparar
// Zonas: 0 vidrado, 1 cobalto, 2 metal, 3 punho, 4 luz, 5 azulejos, 6 molduras brancas.
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

uniform int zone = 0;
uniform sampler2D tex_a : source_color, filter_linear_mipmap_anisotropic, repeat_enable;   // azulejo (A = tinta)
uniform sampler2D tex_b : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;   // craquelê
uniform float tile_size = 0.034;
// «banho» de vidrado: a frente da arma (alongz > dip, em metros) mergulhada em cobalto, com escorridos irregulares
// para trás e a orla mais escura onde o vidrado acumula; os azulejos veem-se por baixo, azul sobre azul
uniform float dip = -9.0;
uniform vec3 body : source_color = vec3(0.95, 0.95, 0.93);
uniform vec3 accent : source_color = vec3(0.1, 0.24, 0.62);
uniform vec3 metal : source_color = vec3(0.11, 0.13, 0.2);
uniform vec3 grip : source_color = vec3(0.05, 0.07, 0.15);
uniform vec3 glow : source_color = vec3(0.25, 0.5, 1.0);
uniform vec3 glow2 : source_color = vec3(0.5, 0.85, 1.0);
uniform float emit = 1.0;
uniform float anim = 1.0;
// mapa de normais cozido de cada modelo (arestas redondas e superfícies macias); nmap_k = 0 desliga
uniform sampler2D nmap : hint_normal, filter_linear_mipmap_anisotropic;
uniform float nmap_k = 0.0;
uniform float cc_k = 1.0;          // força do verniz por cima do vidrado

instance uniform float build = 1.0;
instance uniform float sweep = -9.0;
instance uniform float pulse = 0.0;

varying vec3 opos;
varying vec3 onrm;

float h31(vec3 p) { return fract(sin(dot(p, vec3(12.9898, 78.233, 37.719))) * 43758.5453); }

void vertex() {
	opos = VERTEX;
	onrm = NORMAL;
}

void fragment() {
	// eixo pela normal da face (não pela suavizada): nas peças curvas o padrão não estica nem muda de eixo a meio
	vec3 fn = normalize(cross(dFdx(opos), dFdy(opos)));
	vec3 an = abs(fn);
	// eixo dominante: plano do azulejo e as duas direções dele no espaço do objeto
	vec2 uv; vec3 ta; vec3 tb;
	if (an.x >= an.y && an.x >= an.z) { uv = opos.zy; ta = vec3(0, 0, 1); tb = vec3(0, 1, 0); }
	else if (an.y >= an.z) { uv = opos.xz; ta = vec3(1, 0, 0); tb = vec3(0, 0, 1); }
	else { uv = opos.xy; ta = vec3(1, 0, 0); tb = vec3(0, 1, 0); }
	vec2 tu = uv / tile_size;
	vec2 cell = floor(tu);
	vec2 f = fract(tu);

	vec3 col = body;
	vec3 em = vec3(0.0);
	float met = 0.0;
	float rou = 0.14;
	float cc = 1.0;
	float paint = 0.0;
	float alongz = -opos.z;   // metros ao longo da arma (+ para a boca do cano)

	if (zone == 5) {
		vec4 a = texture(tex_a, f);
		col = a.rgb;
		paint = a.a;
		// junta entre azulejos: estreita, mais escura e baça; cada azulejo com um tom ligeiramente diferente
		vec2 e = min(f, 1.0 - f);
		float g = 1.0 - smoothstep(0.012, 0.03, min(e.x, e.y));
		float th = h31(vec3(cell, 3.0));
		col *= 0.96 + 0.06 * th;
		col = mix(col, vec3(0.62, 0.64, 0.66), g);
		rou = mix(0.1, 0.7, g); cc = 1.0 - g;
		// almofada do vidrado: o centro do azulejo inclina a normal como uma superfície ligeiramente abaulada
		vec2 pc = (f - 0.5) * 2.0;
		vec3 bend = (ta * pc.x + tb * pc.y) * 0.12 * (1.0 - g);
		NORMAL = normalize(NORMAL + (VIEW_MATRIX * (MODEL_MATRIX * vec4(bend, 0.0))).xyz);
		float crk = texture(tex_b, tu * 0.35).r;
		col *= mix(1.0, crk, 0.35);
		em += glow * paint * emit * 0.08;
	} else if (zone == 0) {
		float crk = texture(tex_b, uv * 9.0).r;
		col = body * mix(1.0, crk, 0.22);
		// o vidrado acumula um pouco de azul nas zonas viradas para baixo
		col = mix(col, vec3(0.78, 0.83, 0.95), clamp(-onrm.y, 0.0, 1.0) * 0.18);
		rou = 0.12;
	} else if (zone == 1) {
		float crk = texture(tex_b, uv * 9.0).r;
		col = accent * (0.85 + 0.25 * clamp(onrm.y * 0.5 + 0.5, 0.0, 1.0)) * mix(1.0, crk, 0.3);
		rou = 0.1;
	} else if (zone == 6) {
		// molduras e cordas em relevo: vidrado branco brilhante (não vão ao banho de cobalto)
		float crk = texture(tex_b, uv * 12.0).r;
		col = body * 1.02 * mix(1.0, crk, 0.15);
		rou = 0.09;
	} else if (zone == 2) {
		col = metal; met = 0.85; rou = 0.3; cc = 0.0;
	} else if (zone == 3) {
		col = grip; rou = 0.55; cc = 0.3;
	} else {
		col = glow * 0.35; cc = 0.0;
		em = mix(glow, glow2, 0.5 + 0.5 * sin(TIME * 2.2 * anim + alongz * 9.0)) * (0.8 + emit);
	}

	if (dip > -5.0 && (zone == 0 || zone == 5) && opos.y > -0.045) {   // o carregador (por baixo) não vai ao banho
		float u = opos.y * 70.0 + opos.x * 41.0;
		float tongue = pow(clamp(0.5 + 0.5 * sin(u) + 0.3 * sin(u * 2.3 + 1.7), 0.0, 1.0), 5.0) * 0.032;
		float edge = dip - tongue - 0.003 * sin(u * 5.0);
		float g = smoothstep(edge - 0.0025, edge + 0.0025, alongz);
		float rim = clamp(1.0 - abs(alongz - edge - 0.003) / 0.0035, 0.0, 1.0);
		vec3 glaze = accent * (zone == 5 ? (1.05 - 0.45 * paint) : 1.0);
		col = mix(col, glaze, g);
		col *= 1.0 - 0.35 * rim * g;
		rou = mix(rou, 0.07, g);
		cc = mix(cc, 1.0, g);
	}

	// faixa de luz da inspeção: acende a tinta dos azulejos e dá um brilho ao vidrado
	float band = exp(-pow((alongz - sweep) / 0.06, 2.0));
	em += mix(glow, glow2, 0.5) * band * (zone == 5 ? (0.4 + 2.2 * paint) : (zone == 4 ? 1.5 : 0.25)) * emit;
	em += glow * pulse * (zone == 4 ? 2.0 : (zone == 5 ? paint * 0.8 : 0.0));

	// montar: cada azulejo (ou bloco de 2,5 cm nas outras zonas) aparece num momento seu, com a borda acesa
	if (build < 0.999) {
		float hh = zone == 5 ? h31(vec3(cell, 7.0)) : h31(floor(opos / 0.025));
		// de trás para a frente, com um pouco de acaso
		float order = clamp(0.65 * hh + 0.35 * clamp((alongz + 0.45) / 1.1, 0.0, 1.0), 0.0, 1.0);
		float b = build * 1.12;
		if (order > b) discard;
		float edge = 1.0 - smoothstep(0.0, 0.1, b - order);
		em += mix(glow2, vec3(1.0), 0.3) * edge * 3.0;
		col = mix(col, glow, edge * 0.5);
	}

	if (nmap_k > 0.0) { NORMAL_MAP = texture(nmap, UV).rgb; NORMAL_MAP_DEPTH = nmap_k; }
	ALBEDO = col;
	METALLIC = met;
	ROUGHNESS = rou;
	CLEARCOAT = cc * cc_k;
	CLEARCOAT_ROUGHNESS = 0.06;
	EMISSION = em;
}
