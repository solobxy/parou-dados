shader_type spatial;
// Mapa estilizado (ao estilo de um tático moderno): cor de paleta controlada por material, com o detalhe
// de uma textura pintada por cima. A textura dá superfície; a paleta manda na cor.
// Projeção pelo mundo (sem UVs nos blocos), rodapé de pedra nas paredes, escurecimento junto ao chão
// e topos um pouco mais claros. Barato: 1 ou 2 leituras de textura por píxel.
// 10/12: variação de cor pintada (manchas grandes, paredes desbotadas pelo sol em cima e sujas em baixo, escorridos
// por baixo dos topos, chão com zonas gastas) e remates pintados (cunhais e ombreiras nas esquinas e nas portas,
// verga por cima das passagens, capa nos muros baixos, barra escura em baixo, arestas claras nas caixas). Tudo pelo
// shader, com as distâncias às arestas de cada caixa em CUSTOM0 (Level._box): nenhuma malha nem draw call a mais.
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
// remates: 0 = nenhum (chão), 1 = paredes (cunhais, vergas, capas, barra), 2 = arestas claras (caixas, metal, pedra)
uniform int trim_mode = 0;
uniform vec3 frame_col : source_color = vec3(0.92, 0.88, 0.8);   // cunhais, ombreiras, vergas e capas
uniform vec3 base_col : source_color = vec3(0.35, 0.31, 0.27);   // barra pintada junto ao chão
uniform float frame_w = 0.13;        // largura dos cunhais/ombreiras (m)
uniform float bleach = 0.1;          // quanto o sol desbota as paredes em cima
uniform float grime = 0.1;           // sujidade: escorridos debaixo dos topos e manchas do chão

varying vec3 wpos;
varying vec3 wnrm;
varying vec4 edg;    // distâncias às arestas: início/fim ao longo da face, base/topo (+1000 = aresta tapada; ver Level._box)
varying vec3 vtint;  // variação de cor por caixa (cada prédio um pouco diferente)

float h21(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
// ruído suave (valor), para manchas grandes de cor como pintadas à mão
float vnoise(vec2 p) {
	vec2 i = floor(p); vec2 f = fract(p);
	vec2 u = f * f * (3.0 - 2.0 * f);
	return mix(mix(h21(i), h21(i + vec2(1, 0)), u.x), mix(h21(i + vec2(0, 1)), h21(i + vec2(1, 1)), u.x), u.y);
}

// cor da paleta com o detalhe da textura; devolve também o fator de detalhe (para os remates o herdarem)
vec3 surf(sampler2D t, vec2 uv, vec3 tn, float tc, out float dl) {
	vec3 c = texture(t, uv).rgb;
	float l = dot(c, vec3(0.299, 0.587, 0.114)) / avg_lum;
	dl = mix(1.0, clamp(l, 0.55, 1.45), detail);
	return mix(tn * dl, c * tn * 1.6, tc);
}

// 1 dentro da faixa de largura w a partir da aresta (d = distância à aresta), com contorno suave a 1 píxel
float strip(float d, float w) {
	float aa = max(fwidth(d), 0.004);
	return 1.0 - smoothstep(w - aa, w + aa, d);
}

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	wnrm = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
	edg = CUSTOM0;
	vtint = COLOR.rgb;
}

void fragment() {
	vec3 n = abs(wnrm);
	bool side = n.y < 0.5;
	vec2 uv = n.y > 0.5 ? wpos.xz : (n.x > 0.5 ? wpos.zy : wpos.xy);
	float dl;
	vec3 col = surf(tex, uv * scale, tint, tex_color, dl);
	bool in_band = band_h > 0.0 && side && wpos.y < band_h;
	if (in_band) {
		float bdl;
		col = surf(band_tex, uv * scale * 1.4, band_tint, 0.35, bdl);
	}
	col *= vtint;
	// variação muito leve por placa de 4 m (quebra a repetição)
	col *= 0.965 + 0.05 * h21(floor(uv * 0.25));
	// manchas pintadas: zonas largas um pouco mais claras/quentes e outras mais frias (o "pintado à mão")
	float pn = vnoise(uv * 0.18) * 0.65 + vnoise(uv * 0.55) * 0.35;
	col *= mix(vec3(0.93, 0.95, 1.0), vec3(1.06, 1.02, 0.95), pn);
	float lv = wpos.y;                      // altura dentro da caixa (paredes)
	float top = 99.0;
	if (side && is_floor < 0.5) {
		lv = mod(edg.z, 1000.0);
		top = mod(edg.w, 1000.0);
		// sol: a parte de cima desbota (mais clara, menos saturada), em manchas largas
		float sb = smoothstep(1.4, 5.5, lv) * (0.55 + 0.45 * vnoise(vec2(uv.x * 0.22, wpos.y * 0.15) + 7.3));
		col = mix(col, vec3(dot(col, vec3(0.333))) * 1.12 + vec3(0.025, 0.018, 0.0), sb * bleach);
		// escorridos: riscas verticais mais escuras logo abaixo dos topos (chuva a escorrer das capas e cornijas)
		float rs = smoothstep(0.5, 0.9, vnoise(vec2(uv.x * 1.6, 3.1)));
		col *= 1.0 - grime * rs * smoothstep(1.6, 0.25, top) * step(edg.w, 999.0);
	} else if (is_floor > 0.5) {
		// chão: zonas gastas mais claras e cantos mais sujos, em manchas largas (lê-se de longe, sem ruído)
		float fp = vnoise(wpos.xz * 0.06 + 11.0) * 0.7 + vnoise(wpos.xz * 0.21) * 0.3;
		col *= mix(1.0 - grime, 1.0 + grime * 0.6, smoothstep(0.25, 0.75, fp));
	}
	// paredes: um pouco mais claras em cima (luz do céu), como nos cenários pintados
	if (side) col *= mix(1.0, 1.06, smoothstep(1.5, 6.0, wpos.y));
	if (side) col *= mix(1.0 - ao_floor, 1.0, smoothstep(0.0, 1.3, wpos.y));
	else if (wnrm.y > 0.5 && is_floor < 0.5) col *= 1.07;
	// remates pintados
	if (trim_mode == 1) {
		vec3 fc = frame_col * mix(1.0, dl, 0.6);
		if (side) {
			float du = min(edg.x, edg.y);                         // >= 1000 se a aresta estiver encostada a outra caixa
			float fr = strip(du, frame_w);
			if (edg.z < 999.0) fr = max(fr, strip(edg.z, frame_w));          // verga por cima de uma passagem
			float cap = (edg.w < 999.0 && lv + top < 3.0) ? strip(top, 0.1) : 0.0;   // capa dos muros baixos
			float base = (edg.z >= 999.0) ? strip(lv, 0.12) : 0.0;            // barra escura junto ao chão
			// risca fina mais escura por dentro do remate (contorno pintado, nítido)
			float ln = max(strip(du, frame_w + 0.025) - fr, (edg.z < 999.0 ? strip(edg.z, frame_w + 0.025) - strip(edg.z, frame_w) : 0.0));
			ln = max(ln, (cap > 0.0 || (edg.w < 999.0 && lv + top < 3.0)) ? strip(top, 0.125) - strip(top, 0.1) : 0.0);
			if (band_h > 0.0) {
				// remate claro em cima do rodapé de pedra
				fr = max(fr, strip(abs(wpos.y - band_h - 0.03), 0.035));
			}
			col *= 1.0 - 0.28 * ln;
			col = mix(col, base_col * mix(1.0, dl, 0.5), base * (1.0 - fr));
			col = mix(col, fc, max(fr, cap));
		} else if (wnrm.y > 0.5) {
			col = fc * 1.04;                                      // topo dos muros: capa
		}
	} else if (trim_mode == 2) {
		// arestas claras pintadas (como chanfros apanhados pela luz): todas as arestas da face
		float d = min(min(mod(edg.x, 1000.0), mod(edg.y, 1000.0)), min(mod(edg.z, 1000.0), mod(edg.w, 1000.0)));
		col *= 1.0 + 0.16 * strip(d, 0.045);
	}
	ALBEDO = col;
	if (nstr > 0.0 && !in_band) {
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
