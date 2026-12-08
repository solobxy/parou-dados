shader_type spatial;
// Manga do modelo do agente na 1.ª pessoa: o mesmo que char_baked, mas com as duas faces (a manga do Meshy é uma casca
// fina; de perto via-se o vazio por dentro do punho). O lado de dentro fica mais escuro, como o forro.
render_mode blend_mix, depth_draw_opaque, cull_disabled, diffuse_burley, specular_schlick_ggx;
uniform sampler2D alb : source_color, filter_linear_mipmap_anisotropic;
uniform sampler2D orm : filter_linear_mipmap_anisotropic;
uniform sampler2D nrm : hint_normal, filter_linear_mipmap_anisotropic;
uniform vec3 glow : source_color = vec3(0.56, 0.48, 1.0);
uniform float glow_k = 1.6;

void fragment() {
	vec3 o = texture(orm, UV).rgb;
	ALBEDO = texture(alb, UV).rgb * (FRONT_FACING ? 1.0 : 0.45);
	ROUGHNESS = clamp(o.g, 0.08, 1.0);
	METALLIC = o.b;
	if (FRONT_FACING) {
		NORMAL_MAP = texture(nrm, UV).xyz;
		NORMAL_MAP_DEPTH = 1.0;
	} else {
		NORMAL = -NORMAL;
	}
	float pulse = 0.85 + 0.15 * sin(TIME * 1.6);
	EMISSION = glow * o.r * glow_k * pulse;
}
