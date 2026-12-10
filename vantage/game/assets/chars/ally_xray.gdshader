shader_type spatial;
// Colegas através das paredes (como no Valorant Mobile): silhueta lisa verde-água só nas partes tapadas.
// Teste de profundidade invertido: só desenha onde já há alguma coisa à frente (parede, caixa...); onde o próprio
// colega está à vista a profundidade é a dele e o teste falha.
render_mode unshaded, depth_test_inverted, depth_draw_never, cull_back, shadows_disabled, fog_disabled, blend_mix;
uniform vec4 color : source_color = vec4(0.18, 0.9, 0.78, 0.55);

void fragment() {
	ALBEDO = color.rgb;
	ALPHA = color.a;
}
