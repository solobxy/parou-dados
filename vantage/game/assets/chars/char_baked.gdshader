shader_type spatial;
// Personagem com texturas próprias (Nyx): albedo, ORM (R = linhas que brilham, G = rugosidade, B = metálico) e normais cozidas.
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;
uniform sampler2D alb : source_color, filter_linear_mipmap_anisotropic;
uniform sampler2D orm : filter_linear_mipmap_anisotropic;
uniform sampler2D nrm : hint_normal, filter_linear_mipmap_anisotropic;
uniform vec3 glow : source_color = vec3(0.56, 0.48, 1.0);
uniform float glow_k = 1.6;

void fragment() {
	vec3 o = texture(orm, UV).rgb;
	ALBEDO = texture(alb, UV).rgb;
	ROUGHNESS = clamp(o.g, 0.08, 1.0);
	METALLIC = o.b;
	NORMAL_MAP = texture(nrm, UV).xyz;
	NORMAL_MAP_DEPTH = 1.0;
	float pulse = 0.85 + 0.15 * sin(TIME * 1.6);
	EMISSION = glow * o.r * glow_k * pulse;
}
