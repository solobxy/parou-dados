shader_type spatial;
// Colegas através das paredes (como no Valorant Mobile): silhueta lisa verde-água só nas partes tapadas pelo cenário.
// Teste de profundidade invertido: só desenha onde já há alguma coisa à frente. Para isso não apanhar o próprio colega
// (a arma à frente do peito, o queixo à frente da gola, um braço à frente do corpo: manchas verdes no corpo à vista),
// a silhueta é puxada MARGIN metros para a câmara ao longo do raio de vista (no ecrã fica igual): só passa onde o que
// está à frente fica a mais de MARGIN do corpo, ou seja, uma parede e não ele próprio. A MatchView desliga também a
// silhueta de quem está à vista (linha de vista à cabeça, ao peito ou à anca).
render_mode unshaded, depth_test_inverted, depth_draw_never, cull_back, shadows_disabled, fog_disabled, blend_mix, skip_vertex_transform;
uniform vec4 color : source_color = vec4(0.18, 0.9, 0.78, 0.55);
uniform float margin = 0.6;

void vertex() {
	vec3 v = (MODELVIEW_MATRIX * vec4(VERTEX, 1.0)).xyz;
	float len = length(v);
	v *= max(0.05, len - margin) / max(len, 1e-4);
	VERTEX = v;
	NORMAL = normalize((MODELVIEW_MATRIX * vec4(NORMAL, 0.0)).xyz);
}

void fragment() {
	ALBEDO = color.rgb;
	ALPHA = color.a;
}
