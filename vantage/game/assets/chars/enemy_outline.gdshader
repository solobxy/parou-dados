shader_type spatial;
// Contorno dos inimigos (como o do Valorant): casca virada ao contrário, empurrada para fora no ecrã com
// espessura constante em píxeis, da cor escolhida nas definições (vermelho, amarelo ou roxo para daltónicos).
render_mode unshaded, cull_front, depth_draw_opaque, shadows_disabled, fog_disabled;
uniform vec4 color : source_color = vec4(1.0, 0.27, 0.33, 1.0);
uniform float width_px = 1.6;

void vertex() {
	vec4 clip = PROJECTION_MATRIX * (MODELVIEW_MATRIX * vec4(VERTEX, 1.0));
	vec3 nv = normalize((MODELVIEW_MATRIX * vec4(NORMAL, 0.0)).xyz);
	vec2 off = (PROJECTION_MATRIX * vec4(nv, 0.0)).xy;
	float l = length(off);
	if (l > 1e-5) off /= l;
	clip.xy += off * width_px * 2.0 / VIEWPORT_SIZE * clip.w;
	POSITION = clip;
}

void fragment() {
	ALBEDO = color.rgb;
}
