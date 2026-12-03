shader_type spatial;
// Esfera de fumo das habilidades: textura real de fumo (Kenney Particle Pack, CC0) projetada pelo mundo e a rodar
// devagar, borda suave (fresnel) e opaca no meio. Vista de dentro (faces de trás) cobre o ecrã com a mesma cor.
render_mode blend_mix, depth_draw_always, cull_disabled, unshaded, shadows_disabled;
// shell = 0: núcleo opaco; shell = 1: casca exterior transparente que suaviza a borda

uniform sampler2D smoke_tex : source_color, filter_linear_mipmap, repeat_enable;
uniform vec3 tint : source_color = vec3(0.6, 0.62, 0.66);
uniform vec3 tint2 : source_color = vec3(0.35, 0.37, 0.42);
uniform float alpha = 1.0;
uniform float t_scale = 0.18;
uniform float shell = 0.0;

varying vec3 wpos;
varying vec3 lnrm;

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	lnrm = NORMAL;
}

void fragment() {
	float t = TIME * 0.035;
	vec3 n = abs(lnrm);
	vec2 uv = n.y > 0.6 ? wpos.xz : (n.x > 0.6 ? wpos.zy : wpos.xy);
	float a = texture(smoke_tex, uv * t_scale + vec2(t, -t * 0.7)).a;
	float b = texture(smoke_tex, uv * t_scale * 1.9 + vec2(-t * 1.3, t)).a;
	float puff = clamp(a * 0.65 + b * 0.55, 0.0, 1.0);
	float fres = clamp(dot(NORMAL, VIEW), 0.0, 1.0);
	vec3 col = mix(tint2, tint, puff);
	col *= 0.82 + 0.25 * smoothstep(-0.2, 1.0, normalize(lnrm).y);
	ALBEDO = col;
	if (shell > 0.5) {
		float edge = FRONT_FACING ? smoothstep(0.0, 0.55, fres) : 1.0;
		ALPHA = alpha * edge * (0.35 + 0.65 * puff);
	} else {
		ALPHA = alpha;
	}
}
