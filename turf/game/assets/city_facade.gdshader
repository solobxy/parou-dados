shader_type spatial;
// Facade walls (brick / concrete) of the city kit.
// Paint: vertex COLOR rgb = paint (linear), COLOR a = how much paint covers the material (0 = bare).
// District look: city_map (1 texel per metre, set by City) holds per building R = district (0 rows,
// 1 midtown, 2 downtown, 3 docks), G = wall variant (0 = kit texture, 1..3 = slices of the alt arrays,
// mapped wall-aligned in world space) and B = how weathered it is. Grime: splash at the foot of the wall,
// streaks running down from the roofline, more of both in the docks, almost none downtown.
uniform sampler2D albedo_tex : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D normal_tex : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D orm_tex : hint_default_white, filter_linear_mipmap, repeat_enable;
uniform float normal_depth = 1.0;

uniform sampler2DArray alt_albedo : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2DArray alt_normal : filter_linear_mipmap, repeat_enable;
uniform sampler2DArray alt_orm : filter_linear_mipmap, repeat_enable;
uniform vec3 alt_tile = vec3(1.5, 1.5, 1.5);     // metres per texture tile, per slice
uniform bool has_alt = false;

uniform sampler2D city_map : filter_nearest, repeat_disable;
uniform vec4 city_rect = vec4(-268.0, -195.0, 536.0, 390.0);
uniform bool has_map = false;
uniform sampler2D drips : filter_linear_mipmap, repeat_enable;
uniform sampler2D dirt : source_color, filter_linear_mipmap, repeat_enable;

varying vec3 wpos;
varying vec3 wnrm;

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	wnrm = (MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz;
}

void fragment() {
	vec3 n = normalize(wnrm);
	float district = 0.0;
	float variant = 0.0;
	float worn = 0.5;
	if (has_map) {
		vec2 mp = (wpos.xz - n.xz * 0.6 - city_rect.xy) / city_rect.zw;
		vec4 cm = texture(city_map, mp);
		if (cm.a > 0.5) {
			district = floor(cm.r * 3.0 + 0.5);
			variant = floor(cm.g * 3.0 + 0.5);
			worn = cm.b;
		}
	}
	// along the wall (walls are axis aligned), up the wall
	float along = abs(n.z) > abs(n.x) ? wpos.x * sign(n.z) : -wpos.z * sign(n.x);
	vec3 t;
	vec3 orm;
	vec3 nm;
	if (has_alt && variant > 0.5 && abs(n.y) < 0.7) {
		float layer = variant - 1.0;
		float tile = layer < 0.5 ? alt_tile.x : layer < 1.5 ? alt_tile.y : alt_tile.z;
		vec3 auv = vec3(along / tile, -wpos.y / tile, layer);
		t = texture(alt_albedo, auv).rgb;
		orm = texture(alt_orm, auv).rgb;
		nm = texture(alt_normal, auv).rgb;
	} else {
		t = texture(albedo_tex, UV).rgb;
		orm = texture(orm_tex, UV).rgb;
		nm = texture(normal_tex, UV).rgb;
	}
	float l = dot(t, vec3(0.299, 0.587, 0.114));
	// paint keeps the relief: mortar lines and grime stay darker than the painted bricks
	vec3 painted = COLOR.rgb * clamp(0.62 + l * 1.3, 0.45, 1.15);
	vec3 c = mix(t, painted, COLOR.a);

	// weathering
	float g = district > 2.5 ? 0.95 : district > 1.5 ? 0.18 : district > 0.5 ? 0.45 : 0.35;
	g *= 0.55 + 0.9 * worn;
	float streak = 1.0 - texture(drips, vec2(along * 0.21, wpos.y * 0.085)).r;
	float splash = 1.0 - smoothstep(0.0, 1.5 + worn, wpos.y);
	// the dirt texture only varies the amount (its colour in linear space is near black)
	float dv = clamp(dot(texture(dirt, vec2(along, wpos.y) * 0.19).rgb, vec3(0.333)) * 7.0, 0.45, 1.4);
	float amt = clamp(g * (0.6 * splash + 0.75 * streak * streak) * dv, 0.0, 0.65);
	c *= mix(vec3(1.0), vec3(0.6, 0.56, 0.5), amt);
	if (district > 2.5) c = mix(c, vec3(dot(c, vec3(0.3, 0.59, 0.11))) * vec3(1.02, 0.97, 0.9), 0.35);   // docks: faded
	ALBEDO = c;
	AO = orm.r;
	AO_LIGHT_AFFECT = 0.3;
	ROUGHNESS = clamp(mix(orm.g, 0.8, COLOR.a * 0.5) + amt * 0.2, 0.0, 1.0);
	METALLIC = orm.b;
	NORMAL_MAP = nm;
	NORMAL_MAP_DEPTH = normal_depth;
}
