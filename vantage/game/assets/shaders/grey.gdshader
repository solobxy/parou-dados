shader_type spatial;
// Greybox: cor por material, grelha de 1 m e de 4 m em coordenadas do mundo, escurecimento junto ao chão
// (ar de oclusão) e variação muito subtil para não parecer plástico.
render_mode diffuse_burley, specular_schlick_ggx;

uniform vec3 base : source_color = vec3(0.5);
uniform float line_dark = 0.16;
uniform float rough = 0.85;
uniform float ao_floor = 0.35;      // quanto as paredes escurecem junto ao chão
uniform float is_floor = 0.0;

varying vec3 wpos;
varying vec3 wnrm;

float h21(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
float grid(vec2 p, float w) {
	vec2 g = abs(fract(p - 0.5) - 0.5) / fwidth(p);
	float l = min(g.x, g.y);
	return 1.0 - clamp(l / w, 0.0, 1.0);
}

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	wnrm = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}

void fragment() {
	vec3 n = abs(wnrm);
	vec2 uv = n.y > 0.5 ? wpos.xz : (n.x > 0.5 ? wpos.zy : wpos.xy);
	float g1 = grid(uv, 1.1);
	float g4 = grid(uv * 0.25, 1.6);
	vec3 col = base;
	// variação por placa de 4 m (muito leve)
	col *= 0.96 + 0.06 * h21(floor(uv * 0.25));
	col = mix(col, col * (1.0 - line_dark), g1 * 0.55);
	col = mix(col, col * (1.0 - line_dark * 1.8), g4);
	// paredes mais escuras junto ao chão, topos ligeiramente mais claros
	if (n.y < 0.5) col *= mix(1.0 - ao_floor, 1.0, smoothstep(0.0, 1.4, wpos.y));
	else if (wnrm.y > 0.5 && is_floor < 0.5) col *= 1.08;
	ALBEDO = col;
	ROUGHNESS = rough;
	METALLIC = 0.0;
	SPECULAR = 0.35;
}
