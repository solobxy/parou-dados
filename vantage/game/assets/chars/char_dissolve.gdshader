shader_type spatial;
// Corpo a desaparecer depois da morte (só o corpo que está a morrer usa isto; os vivos ficam com char_baked, sem discard).
// Mesmo aspeto do char_baked; `dissolve` de 0 (inteiro) a 1 (desaparecido) come o corpo com ruído suave, com uma
// aresta acesa na cor `edge_col`. O ruído é o R do vfx_noise.png (tools/vfx_noise.py, sem costuras).
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;
uniform sampler2D alb : source_color, filter_linear_mipmap_anisotropic;
uniform sampler2D orm : filter_linear_mipmap_anisotropic;
uniform sampler2D nrm : hint_normal, filter_linear_mipmap_anisotropic;
uniform sampler2D noise_tex : filter_linear_mipmap, repeat_enable;
uniform vec3 glow : source_color = vec3(0.56, 0.48, 1.0);
uniform float glow_k = 1.6;
uniform float dissolve : hint_range(0.0, 1.0) = 0.0;
uniform vec3 edge_col : source_color = vec3(1.0, 0.55, 0.32);

void fragment() {
	float n = texture(noise_tex, UV * 3.0).r * 0.75 + texture(noise_tex, UV * 11.0).g * 0.25;
	float th = dissolve * 1.12 - 0.06;
	if (n < th) discard;
	float edge = (1.0 - smoothstep(0.0, 0.07, n - th)) * step(0.001, dissolve);
	vec3 o = texture(orm, UV).rgb;
	ALBEDO = mix(texture(alb, UV).rgb, edge_col * 0.3, edge);
	ROUGHNESS = clamp(o.g, 0.08, 1.0);
	METALLIC = o.b;
	NORMAL_MAP = texture(nrm, UV).xyz;
	NORMAL_MAP_DEPTH = 1.0;
	EMISSION = glow * o.r * glow_k + edge_col * edge * 3.5;
}
