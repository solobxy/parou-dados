shader_type spatial;
render_mode cull_back, diffuse_toon, specular_toon;
// Braços da 1.ª pessoa: pele com a textura do modelo (tom do agente), luvas e mangas pintadas por máscaras
// guardadas nas cores dos vértices (tools/fp_arms_build.py):
//   r = mão, g = distância do pulso (0) ao cotovelo (0,5) e ao ombro (1), b = 2.ª/3.ª falanges.
// Mesmo estilo das personagens (luz em degraus suaves e contorno de luz).

uniform sampler2D tex : source_color, filter_linear_mipmap_anisotropic;
uniform vec3 skin_tone : source_color = vec3(0.75, 0.52, 0.38);
uniform vec3 skin_ref = vec3(0.4072, 0.2419, 0.1715);   // cor média (linear) da textura
uniform vec4 glove_a : source_color = vec4(0.11, 0.115, 0.13, 1.0);  // a = 0: sem luvas
uniform vec4 glove_b : source_color = vec4(0.2, 0.21, 0.23, 1.0);     // remate no pulso
uniform float fingerless = 0.0;
uniform float glove_all = 0.0;   // 1: a malha só tem a mão (manga do modelo do agente por cima): a luva cobre-a toda, até ao corte do pulso
uniform vec4 sleeve_a : source_color = vec4(0.2, 0.2, 0.2, 0.0);      // a = 0: braços à mostra
uniform vec4 sleeve_b : source_color = vec4(0.1, 0.1, 0.1, 1.0);      // punho da manga
uniform float sleeve_from = 0.07;

varying vec4 vc;
varying vec3 opos;

float lum(vec3 c) { return dot(c, vec3(0.2126, 0.7152, 0.0722)); }
float h21(vec2 p) { p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }

void vertex() {
	vc = COLOR;
	opos = VERTEX;
}

void fragment() {
	vec3 t = texture(tex, UV).rgb;
	vec3 alb = t * (skin_tone / skin_ref);
	float rough = 0.55;
	float spec = 0.35;
	// rugas e pregas da textura da pele aproveitadas no tecido (dá dobras às luvas e mangas)
	float fold = clamp(lum(t) / lum(skin_ref), 0.55, 1.45);
	if (glove_a.a > 0.5) {
		float m = max(smoothstep(0.35, 0.65, vc.r), glove_all);
		if (fingerless > 0.5) m *= 1.0 - smoothstep(0.3, 0.6, vc.b);
		float cuff = m * (1.0 - smoothstep(0.35, 0.5, vc.r)) ;
		vec3 g = mix(glove_a.rgb, glove_b.rgb, smoothstep(0.0, 1.0, cuff * 3.0)) * mix(0.8, 1.15, fold - 0.55);
		alb = mix(alb, g, m);
		rough = mix(rough, 0.72, m);
		spec = mix(spec, 0.25, m);
	}
	if (sleeve_a.a > 0.5) {
		float m = smoothstep(sleeve_from - 0.004, sleeve_from + 0.004, vc.g);
		float cuff = m * (1.0 - smoothstep(sleeve_from + 0.028, sleeve_from + 0.036, vc.g));
		// trama do tecido (fina) + pregas
		float weave = 0.94 + 0.06 * h21(floor(opos.xy * 900.0) + floor(opos.z * 900.0));
		vec3 s = mix(sleeve_a.rgb, sleeve_b.rgb, cuff) * weave * mix(0.85, 1.12, fold - 0.55);
		alb = mix(alb, s, m);
		rough = mix(rough, 0.85, m);
		spec = mix(spec, 0.15, m);
	}
	ALBEDO = alb;
	ROUGHNESS = rough;
	SPECULAR = spec;
	RIM = 0.7;
	RIM_TINT = 0.5;
}
