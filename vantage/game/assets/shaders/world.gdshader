shader_type spatial;
// Mapa estilizado (ao estilo de um tático moderno): cor de paleta controlada por material, com o detalhe
// de uma textura real (ambientCG, CC0) por cima. A textura dá superfície; a paleta manda na cor.
// Projeção pelo mundo (sem UVs nos blocos), rodapé de pedra nas paredes, escurecimento junto ao chão
// e topos um pouco mais claros. Barato: 1 ou 2 leituras de textura por píxel.
render_mode diffuse_burley, specular_schlick_ggx;

uniform sampler2D tex : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D band_tex : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec3 tint : source_color = vec3(0.8);
uniform vec3 band_tint : source_color = vec3(0.7);
uniform float scale = 0.5;           // repetições por metro
uniform float tex_color = 0.0;       // 0 = só o detalhe (luminância) sobre a cor da paleta; 1 = cor da textura
uniform float detail = 0.5;          // força do detalhe
uniform float avg_lum = 0.5;         // luminância média da textura (para o detalhe ficar centrado em 1)
uniform float band_h = 0.0;          // altura do rodapé (0 = sem rodapé)
uniform float ao_floor = 0.3;
uniform float is_floor = 0.0;
uniform float rough = 0.85;
uniform sampler2D ntex : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;   // relevo (tools/tex_normals.py)
uniform float nstr = 0.0;            // força do relevo (0 = sem normal map)

varying vec3 wpos;
varying vec3 wnrm;

float h21(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
// ruído suave (valor), para manchas grandes de cor como pintadas à mão
float vnoise(vec2 p) {
	vec2 i = floor(p); vec2 f = fract(p);
	vec2 u = f * f * (3.0 - 2.0 * f);
	return mix(mix(h21(i), h21(i + vec2(1, 0)), u.x), mix(h21(i + vec2(0, 1)), h21(i + vec2(1, 1)), u.x), u.y);
}

vec3 surf(sampler2D t, vec2 uv, vec3 tn, float tc) {
	vec3 c = texture(t, uv).rgb;
	float l = dot(c, vec3(0.299, 0.587, 0.114)) / avg_lum;
	vec3 lumcol = tn * mix(1.0, clamp(l, 0.55, 1.45), detail);
	return mix(lumcol, c * tn * 1.6, tc);
}

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	wnrm = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}

void fragment() {
	vec3 n = abs(wnrm);
	vec2 uv = n.y > 0.5 ? wpos.xz : (n.x > 0.5 ? wpos.zy : wpos.xy);
	vec3 col = surf(tex, uv * scale, tint, tex_color);
	if (band_h > 0.0 && n.y < 0.5 && wpos.y < band_h) {
		vec3 b = surf(band_tex, uv * scale * 1.4, band_tint, 0.35);
		col = b;
	}
	// variação muito leve por placa de 4 m (quebra a repetição)
	col *= 0.965 + 0.05 * h21(floor(uv * 0.25));
	// manchas pintadas: zonas largas um pouco mais claras/quentes e outras mais frias (o "pintado à mão")
	float pn = vnoise(uv * 0.18) * 0.65 + vnoise(uv * 0.55) * 0.35;
	col *= mix(vec3(0.93, 0.95, 1.0), vec3(1.06, 1.02, 0.95), pn);
	// paredes: um pouco mais claras em cima (luz do céu), como nos cenários pintados
	if (n.y < 0.5) col *= mix(1.0, 1.06, smoothstep(1.5, 6.0, wpos.y));
	if (n.y < 0.5) col *= mix(1.0 - ao_floor, 1.0, smoothstep(0.0, 1.3, wpos.y));
	else if (wnrm.y > 0.5 && is_floor < 0.5) col *= 1.07;
	ALBEDO = col;
	if (nstr > 0.0 && !(band_h > 0.0 && n.y < 0.5 && wpos.y < band_h)) {
		vec2 t = (texture(ntex, uv * scale).rg * 2.0 - 1.0) * nstr;
		vec3 nw = wnrm;
		if (n.y > 0.5) nw += vec3(t.x, 0.0, t.y);
		else if (n.x > 0.5) nw += vec3(0.0, -t.y, t.x);
		else nw += vec3(t.x, -t.y, 0.0);
		NORMAL = normalize((VIEW_MATRIX * vec4(normalize(nw), 0.0)).xyz);
	}
	ROUGHNESS = rough;
	METALLIC = 0.0;
	SPECULAR = 0.3;
}
