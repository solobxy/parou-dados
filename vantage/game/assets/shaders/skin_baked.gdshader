shader_type spatial;
// Skin com modelo e texturas próprios (coleção «Azulejo», modelo da caravela): albedo, normal e ORM cozidos de um
// modelo de 500 mil triângulos (tools/meshy_bake.py + tools/meshy_pack.py). ORM: R = máscara de luz, G = rugosidade, B = metálico.
// Por instância (como skin_ceramic): build 0..1 monta a peça aos blocos com a borda acesa; sweep = faixa de luz que passa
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

instance uniform float build = 1.0;
instance uniform float sweep = -9.0;
instance uniform float pulse = 0.0;

varying vec3 opos;

float h31(vec3 p) { return fract(sin(dot(p, vec3(12.9898, 78.233, 37.719))) * 43758.5453); }

void vertex() { opos = VERTEX; }

void fragment() {
	vec3 col = texture(alb, UV).rgb;
	vec3 o = texture(orm, UV).rgb;
	float alongz = -opos.z;   // metros ao longo da arma (+ para a boca do cano)
	float paint = clamp(1.0 - dot(col, vec3(0.33)) * 1.25, 0.0, 1.0);   // tinta azul escura (o vidrado é claro)
	float met = o.b;
	float rou = clamp(o.g * rough_k, 0.05, 1.0);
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
	CLEARCOAT = (1.0 - met) * cc_k;
	CLEARCOAT_ROUGHNESS = 0.06;
	EMISSION = em;
}
