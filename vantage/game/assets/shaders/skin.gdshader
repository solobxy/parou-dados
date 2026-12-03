shader_type spatial;
// Acabamento das armas (skins). Uma zona por material: 0 body, 1 accent, 2 metal, 3 grip, 4 glow.
// Os padrões usam a posição no espaço do objeto (as armas não precisam de UV).
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

uniform int zone = 0;
uniform int pattern = 0;            // 0 solid, 1 gradient, 2 aurora, 3 engrave, 4 kintsugi, 5 synth, 6 obsidian, 7 camo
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
uniform float scale = 18.0;          // tamanho do padrão (por metro)
uniform float flash = 0.0;           // brilho extra ao disparar / inspecionar

varying vec3 opos;
varying vec3 onrm;

float h31(vec3 p) { p = fract(p * 0.3183099 + 0.1); p *= 17.0; return fract(p.x * p.y * p.z * (p.x + p.y + p.z)); }
float vnoise(vec3 x) {
	vec3 i = floor(x); vec3 f = fract(x); f = f * f * (3.0 - 2.0 * f);
	return mix(mix(mix(h31(i), h31(i + vec3(1,0,0)), f.x), mix(h31(i + vec3(0,1,0)), h31(i + vec3(1,1,0)), f.x), f.y),
	           mix(mix(h31(i + vec3(0,0,1)), h31(i + vec3(1,0,1)), f.x), mix(h31(i + vec3(0,1,1)), h31(i + vec3(1,1,1)), f.x), f.y), f.z);
}
float fbm(vec3 p) { float a = 0.5, s = 0.0; for (int i = 0; i < 4; i++) { s += a * vnoise(p); p *= 2.03; a *= 0.5; } return s; }
// distância à aresta mais próxima de um diagrama de Voronoi (rachas, veios)
float voronoi_edge(vec3 p) {
	vec3 i = floor(p); vec3 f = fract(p);
	float d1 = 8.0, d2 = 8.0;
	for (int z = -1; z <= 1; z++) for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) {
		vec3 g = vec3(float(x), float(y), float(z));
		vec3 o = vec3(h31(i + g), h31(i + g + 17.1), h31(i + g + 31.7));
		float d = length(g + o - f);
		if (d < d1) { d2 = d1; d1 = d; } else if (d < d2) { d2 = d; }
	}
	return d2 - d1;
}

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
	vec3 p = opos * scale;
	if (zone == 1) { col = accent; }
	else if (zone == 2) { col = metal; met = 0.85; rou = 0.3; }
	else if (zone == 3) { col = grip; met = 0.0; rou = 0.75 + 0.15 * vnoise(opos * 220.0); }
	else if (zone == 4) { col = glow * 0.35; em = glow * (0.6 + emit) * (0.85 + 0.15 * sin(TIME * 3.0 * anim)); }

	if (zone == 0 || zone == 1) {
		if (pattern == 1) {                       // gradiente ao longo da arma
			float g = smoothstep(-0.3, 0.5, opos.z * -1.0 + opos.y * 0.6);
			col = mix(col, mix(col, glow2, 0.55), g);
		} else if (pattern == 2) {                // aurora: faixas que escorrem
			float n = fbm(vec3(opos.x * 6.0, opos.y * 9.0 + t * 0.35, opos.z * 3.0 - t * 0.5));
			float band = smoothstep(0.42, 0.62, n) * smoothstep(0.85, 0.62, n);
			vec3 a = mix(glow, glow2, smoothstep(0.3, 0.7, fbm(opos * 4.0 + t * 0.2)));
			col = mix(col, a * 0.5, band * 0.6);
			em += a * band * emit * (zone == 0 ? 0.9 : 0.4);
			rou = 0.2;
		} else if (pattern == 3) {                // gravado: arabescos finos em ouro
			float s = sin(p.x * 1.0 + sin(p.z * 0.9) * 2.6) * sin(p.z * 1.1 + sin(p.y * 1.3) * 2.2);
			float line = 1.0 - smoothstep(0.0, 0.12, abs(s));
			if (zone == 0) { col = mix(col, accent, line * 0.9); met = mix(met, 1.0, line); rou = mix(0.55, 0.22, line); }
		} else if (pattern == 4) {                // kintsugi: porcelana com veios de ouro
			float e = voronoi_edge(opos * 11.0);
			float vein = 1.0 - smoothstep(0.0, 0.05, e);
			if (zone == 0) { col = mix(body, accent, vein); met = mix(0.05, 1.0, vein); rou = mix(0.22, 0.2, vein); em += glow * vein * emit; }
		} else if (pattern == 5) {                // synth: pôr do sol com riscas e cromado
			float g = smoothstep(-0.12, 0.08, opos.y);
			vec3 sun = mix(glow2, glow, g);
			float stripes = step(0.5, fract(opos.y * 40.0 + t * 0.2));
			col = mix(body, sun, 0.55 + 0.25 * stripes * (1.0 - g));
			em += sun * 0.25 * emit * stripes;
			met = 0.75; rou = 0.2;
		} else if (pattern == 6) {                // obsidiana com veios de lava a pulsar
			float e = voronoi_edge(opos * 9.0 + vec3(0.0, t * 0.05, 0.0));
			float vein = 1.0 - smoothstep(0.0, 0.07, e);
			float pulse = 0.65 + 0.35 * sin(TIME * 2.2 * max(anim, 0.2) + opos.z * 14.0);
			col = mix(vec3(0.02), col, 0.5);
			em += mix(glow2, glow, vein) * vein * emit * pulse;
			met = 0.3; rou = 0.08;
		} else if (pattern == 7) {                // camuflagem de duas cores
			float n = fbm(opos * 9.0);
			col = mix(body, accent, step(0.52, n));
			if (zone == 1) col = accent;
			rou = 0.6;
		}
	}
	// riscos de uso subtis (dão realismo às zonas de metal)
	if (zone == 2) rou += 0.15 * vnoise(opos * vec3(400.0, 6.0, 400.0)) - 0.05;
	ALBEDO = col;
	METALLIC = clamp(met, 0.0, 1.0);
	ROUGHNESS = clamp(rou, 0.04, 1.0);
	EMISSION = em + glow * flash * (zone == 4 ? 2.0 : 0.0);
	// aresta iluminada (fresnel) para as armas lerem bem contra o fundo escuro
	float fr = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 4.0);
	EMISSION += col * fr * 0.12;
}
