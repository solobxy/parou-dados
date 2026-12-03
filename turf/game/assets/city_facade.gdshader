shader_type spatial;
// Facade walls (brick / concrete) of the city kit, painted per building: vertex COLOR rgb = paint (linear),
// COLOR a = how much paint covers the natural material (0 = bare brick). Set by City when merging chunks.
uniform sampler2D albedo_tex : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D normal_tex : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D orm_tex : hint_default_white, filter_linear_mipmap, repeat_enable;
uniform float normal_depth = 1.0;

void fragment() {
	vec3 t = texture(albedo_tex, UV).rgb;
	float l = dot(t, vec3(0.299, 0.587, 0.114));
	// paint keeps the relief: mortar lines and grime stay darker than the painted bricks
	vec3 painted = COLOR.rgb * clamp(0.62 + l * 1.3, 0.45, 1.15);
	ALBEDO = mix(t, painted, COLOR.a);
	vec3 orm = texture(orm_tex, UV).rgb;
	AO = orm.r;
	AO_LIGHT_AFFECT = 0.3;
	ROUGHNESS = mix(orm.g, 0.8, COLOR.a * 0.5);
	METALLIC = orm.b;
	NORMAL_MAP = texture(normal_tex, UV).rgb;
	NORMAL_MAP_DEPTH = normal_depth;
}
