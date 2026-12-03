// Rooms behind the city windows ("interior mapping"): every window piece shows a small furnished room
// with depth and parallax instead of a flat grey card. Homes upstairs (walls, floor, ceiling, furniture,
// curtains or blinds, lit or dark at night); shops on the ground floor (bright, shelves of goods).
// Only the outside face draws: from inside a real interior you look straight through the glass.
// The kit's fake-interior plane spans the whole 2 x 2.8 m piece behind the glass; its UVs give the
// position on it (u 0..1 = 2.85 m along the facade, v 0..1 = top..bottom).
shader_type spatial;
render_mode unshaded, cull_disabled;

uniform float night : hint_range(0.0, 1.0) = 0.0;

varying vec3 wpos;
varying vec3 wnrm;

const float W = 2.85;
const float H = 2.8;
const float D = 3.6;

float h1(vec3 p) { return fract(sin(dot(p, vec3(127.1, 311.7, 74.7))) * 43758.5453); }

vec3 pick(float r, vec3 a, vec3 b, vec3 c, vec3 d) {
	return r < 0.25 ? a : r < 0.5 ? b : r < 0.75 ? c : d;
}

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	wnrm = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}

void fragment() {
	if (!FRONT_FACING) { discard; }
	vec3 n = normalize(wnrm);
	vec3 t = normalize(cross(vec3(0.0, 1.0, 0.0), n));
	vec3 cam = (INV_VIEW_MATRIX * vec4(0.0, 0.0, 0.0, 1.0)).xyz;
	vec3 dw = normalize(wpos - cam);
	// room space: x along the facade (centred), y up from the floor, z into the building
	vec3 o = vec3((UV.x - 0.5) * W, (1.0 - UV.y) * H, 0.0);
	vec3 d = vec3(dot(dw, t), dw.y, max(-dot(dw, n), 0.05));
	vec3 id = floor(wpos - t * o.x - vec3(0.0, o.y, 0.0) + 0.5);   // the piece: same for its whole window
	float r0 = h1(id);
	float r1 = h1(id + 17.3);
	float r2 = h1(id + 41.7);
	float r3 = h1(id + 73.1);
	bool shop = id.y < 1.5;

	float tx = ((d.x > 0.0 ? W * 0.5 : -W * 0.5) - o.x) / (abs(d.x) > 1e-4 ? d.x : 1e-4);
	float ty = ((d.y > 0.0 ? H : 0.0) - o.y) / (abs(d.y) > 1e-4 ? d.y : 1e-4);
	float tz = (D - o.z) / d.z;
	float tt = min(min(tx, ty), tz);
	vec3 p = o + d * tt;

	vec3 wall = shop ? pick(r0, vec3(0.8, 0.78, 0.72), vec3(0.86, 0.74, 0.6), vec3(0.62, 0.72, 0.78), vec3(0.75, 0.82, 0.7))
		: pick(r0, vec3(0.86, 0.78, 0.64), vec3(0.62, 0.72, 0.68), vec3(0.78, 0.66, 0.62), vec3(0.66, 0.7, 0.8));
	vec3 c;
	if (tt == ty) {
		if (d.y < 0.0) {
			// floor: planks at home, tiles in shops
			if (shop) c = mix(vec3(0.75), vec3(0.6), step(0.5, fract(floor(p.x * 1.6) * 0.5 + floor(p.z * 1.6) * 0.5)));
			else c = pick(r1, vec3(0.5, 0.34, 0.2), vec3(0.62, 0.45, 0.28), vec3(0.42, 0.4, 0.38), vec3(0.55, 0.3, 0.25)) * (0.85 + 0.15 * step(0.5, fract(p.x * 3.3)));
		} else {
			c = vec3(0.92, 0.91, 0.88);
			float lamp = 1.0 - smoothstep(0.15, 0.4, length(p.xz - vec2(0.0, D * 0.55)));
			c = mix(c, vec3(1.6, 1.45, 1.2), lamp * (shop ? 1.0 : night));
		}
	} else if (tt == tz) {
		c = wall;
		if (shop) {
			// shelves of goods across the back wall
			float row = fract(p.y / 0.55);
			float shelf = step(0.82, row) * step(p.y, 2.0);
			vec2 cell = floor(vec2(p.x / 0.22, p.y / 0.55));
			float g = h1(vec3(cell, r2 * 10.0));
			vec3 goods = pick(g, vec3(0.9, 0.3, 0.25), vec3(0.95, 0.8, 0.3), vec3(0.3, 0.6, 0.9), vec3(0.4, 0.8, 0.45));
			float has = step(row, 0.7) * step(p.y, 2.0) * step(0.18, fract(p.x / 0.22)) * step(0.2, g + 0.15);
			c = mix(c, goods, has);
			c = mix(c, vec3(0.35, 0.3, 0.28), shelf);
		} else {
			// a picture on the wall and a piece of furniture against it
			vec2 pc = vec2(mix(-0.7, 0.7, r1), 1.55);
			vec2 ps = vec2(0.35 + r2 * 0.3, 0.25 + r3 * 0.15);
			vec2 q = abs(p.xy - pc);
			if (q.x < ps.x && q.y < ps.y) c = (q.x > ps.x - 0.04 || q.y > ps.y - 0.04) ? vec3(0.2, 0.15, 0.1) : pick(r3, vec3(0.3, 0.5, 0.7), vec3(0.8, 0.5, 0.3), vec3(0.4, 0.6, 0.35), vec3(0.75, 0.7, 0.55));
			float fw = 0.6 + r3 * 0.5;
			float fh = r2 < 0.5 ? 0.85 : 0.5;
			vec3 furn = pick(r2, vec3(0.35, 0.22, 0.15), vec3(0.25, 0.28, 0.35), vec3(0.5, 0.42, 0.33), vec3(0.3, 0.32, 0.3));
			if (abs(p.x - mix(-0.4, 0.4, r0)) < fw && p.y < fh) c = furn * (0.8 + 0.2 * step(fh - 0.08, p.y));
		}
	} else {
		c = wall * 0.86;
		// a doorway in one side wall now and then
		if (!shop && r1 > 0.6 && abs(p.z - D * 0.6) < 0.45 && p.y < 2.05) c = vec3(0.18, 0.15, 0.13);
	}
	// corners and depth read darker
	c *= mix(1.0, 0.62, clamp(tt / (D * 1.4), 0.0, 1.0));

	// curtains or blinds right behind the glass
	if (!shop) {
		float edge = W * 0.5 - abs(o.x);
		if (r3 < 0.35 && edge < 0.38 + r1 * 0.2) c = pick(r2, vec3(0.75, 0.25, 0.25), vec3(0.85, 0.8, 0.65), vec3(0.3, 0.4, 0.6), vec3(0.5, 0.6, 0.45)) * (0.75 + 0.25 * sin(o.x * 40.0));
		else if (r3 > 0.75 && o.y > mix(1.3, 2.4, r1)) c = vec3(0.86, 0.84, 0.78) * (0.8 + 0.2 * step(0.45, fract(o.y * 11.0)));
	}

	// light: dim by day (behind dark glass); at night some homes are lit (warm, cool or TV blue)
	bool lit = shop || r1 > 0.42;
	vec3 tint = shop ? vec3(1.0, 0.98, 0.94) : r2 < 0.6 ? vec3(1.0, 0.84, 0.62) : r2 < 0.85 ? vec3(0.92, 0.95, 1.0) : vec3(0.55, 0.7, 1.0);
	vec3 day = c * (shop ? 0.6 : 0.55);
	vec3 dark = c * (lit ? 1.15 : 0.05) * tint;
	ALBEDO = mix(day, dark, night);
}
