class_name StreetDress
extends RefCounted
## Street life that isn't in the generated map: cars parked along the kerbs, lane arrows before the
## crossings and graffiti on bare ground-floor walls. Everything is deterministic (same city on every
## phone and on the server's bin list), merged per 64 m chunk into one draw call per material.

const PARK_MODELS := {"sedan": 3.0, "hatchback": 3.0, "suv": 2.0, "pickup": 1.4, "van": 1.0, "taxi": 0.6,
	"muscle": 0.5, "sports": 0.35, "roadster": 0.25}
## Ordinary street colours (sRGB) with a few loud ones: most parked cars are white, grey or black.
const PAINT := ["#f2f2ef", "#e8e8e4", "#b9bdc2", "#8d9298", "#4a4e54", "#1d1f23", "#15171b", "#2c3e66", "#1f2f4d",
	"#7a1f24", "#b3262b", "#d9cbb0", "#3d5a40", "#6f8fb3", "#e0b33c", "#d9652b", "#2a8c8a", "#5b2a6e"]
## What's parked where: vans and pickups by the docks, taxis and SUVs downtown.
const PARK_BY_DISTRICT := {
	"industrial": {"van": 3.0, "pickup": 3.0, "sedan": 1.0, "hatchback": 1.0, "suv": 1.0},
	"downtown": {"sedan": 3.0, "suv": 3.0, "taxi": 2.0, "sports": 0.8, "hatchback": 1.0, "roadster": 0.3},
	"midtown": {"sedan": 3.0, "hatchback": 3.0, "suv": 1.5, "taxi": 1.0, "muscle": 0.6, "van": 0.6},
}
const PARK_CHANCE := {"industrial": 0.2, "downtown": 0.34, "midtown": 0.34, "residential": 0.3}
const SLOT := 6.4          # kerb length per parked car
const KERB_GAP := 0.25     # space between the car's side and the kerb
const GRAF_CELLS := Vector2i(4, 4)
const WALLS := ["Trim_FirstFloor_Wall", "Metal_FirstFloor_Wall", "Brick_BottomTrim", "Metal_Plain_3"]
const GRAF_CHANCE := {"industrial": 0.24, "residential": 0.13, "midtown": 0.08, "downtown": 0.04}

## Lane arrows ~15 m before every crossing, right-hand lanes. Returned as extra kit pieces
## ([name, x, y, z, rot, tint]) merged into the chunk meshes with the other road markings.
static func road_decals(data: Dictionary) -> Array:
	var out := []
	for r in data.roads:
		var a := Vector2(r.a[0], r.a[1])
		var b := Vector2(r.b[0], r.b[1])
		var L := a.distance_to(b)
		var d := (b - a) / L
		for t in _crossings(data, r):
			for f_sign in [1.0, -1.0]:
				var tt: float = t - f_sign * 15.5
				if tt < 6.0 or tt > L - 6.0: continue
				var f: Vector2 = d * f_sign
				var right := Vector2(-f.y, f.x)        # (f.x, 0, f.y) x UP = (-f.y, 0, f.x)
				var p: Vector2 = a + d * tt + right * 3.0
				out.append(["Decal_ArrowStraight", p.x, 0.0, p.y, rad_to_deg(atan2(-f.x, -f.y)), Kit.NATURAL])
	return out

## Distances along road r where other roads cross it.
static func _crossings(data: Dictionary, r: Dictionary) -> Array:
	var a := Vector2(r.a[0], r.a[1])
	var b := Vector2(r.b[0], r.b[1])
	var d := (b - a).normalized()
	var L := a.distance_to(b)
	var out := []
	for o in data.roads:
		if o == r: continue
		var oa := Vector2(o.a[0], o.a[1])
		var ob := Vector2(o.b[0], o.b[1])
		var od := (ob - oa).normalized()
		var den := d.x * od.y - d.y * od.x
		if absf(den) < 0.5: continue
		var w := oa - a
		var t := (w.x * od.y - w.y * od.x) / den
		var u := (w.x * d.y - w.y * d.x) / den
		if t > -1.0 and t < L + 1.0 and u > -1.0 and u < oa.distance_to(ob) + 1.0: out.append(t)
	return out

## Builds parked cars and graffiti under `city` (collision boxes go into its CityCollision body).
static func build(city: Node3D, data: Dictionary, walls: Array) -> void:
	var t0 := Time.get_ticks_usec()
	var n_cars := _parked(city, data)
	var t1 := Time.get_ticks_usec()
	var n_graf := _graffiti(city, data, walls)
	var t2 := Time.get_ticks_usec()
	var n_clut := _clutter(city, data, walls)
	var n_lit := _litter(city, data)
	if OS.get_environment("TURF_PROF") != "":
		print("DRESS cars=%d %dms graffiti=%d %dms clutter=%d litter=%d %dms" % [n_cars, (t1 - t0) / 1000, n_graf,
			(t2 - t1) / 1000, n_clut, n_lit, (Time.get_ticks_usec() - t2) / 1000])

## Building footprints on a 4 m grid, so "is there a building here?" is cheap.
class BGrid:
	var cell := 4.0
	var grid := {}
	var xfs := []
	var data: Dictionary
	func _init(city: Node3D, d: Dictionary) -> void:
		data = d
		for bi in d.buildings.size():
			var b: Dictionary = d.buildings[bi]
			var xf: Transform3D = city.building_xform(b)
			xfs.append(xf.affine_inverse())
			var mn := Vector2(INF, INF)
			var mx := Vector2(-INF, -INF)
			for corner in [Vector3(-b.w / 2.0, 0, -b.d / 2.0), Vector3(b.w / 2.0, 0, -b.d / 2.0), Vector3(-b.w / 2.0, 0, b.d / 2.0), Vector3(b.w / 2.0, 0, b.d / 2.0)]:
				var wp: Vector3 = xf * corner
				mn = mn.min(Vector2(wp.x, wp.z))
				mx = mx.max(Vector2(wp.x, wp.z))
			for gx in range(floori(mn.x / cell), floori(mx.x / cell) + 1):
				for gz in range(floori(mn.y / cell), floori(mx.y / cell) + 1):
					var key := Vector2i(gx, gz)
					if not grid.has(key): grid[key] = []
					grid[key].append(bi)
	func inside(p: Vector3, margin: float) -> int:
		for bi in grid.get(Vector2i(floori(p.x / cell), floori(p.z / cell)), []):
			var b: Dictionary = data.buildings[bi]
			var l: Vector3 = xfs[bi] * p
			if absf(l.x) <= b.w / 2.0 + margin and absf(l.z) <= b.d / 2.0 + margin: return bi
		return -1

# ------------------------------------------------------------------------------- clutter and litter

## What stands against the walls in each district (model: weight).
const CLUTTER := {
	"industrial": {"dumpster": 3.0, "barrel": 3.0, "pallet": 2.0, "tires": 2.0, "trash_bags": 2.0, "boxes": 1.0},
	"residential": {"wheelie_bin": 4.0, "trash_bags": 2.0, "boxes": 1.0, "dumpster": 0.5},
	"midtown": {"trash_bags": 3.0, "boxes": 3.0, "dumpster": 1.5, "wheelie_bin": 1.0},
	"downtown": {"wheelie_bin": 2.0, "trash_bags": 1.0, "dumpster": 0.5},
}
const CLUTTER_CHANCE := {"industrial": 0.17, "residential": 0.08, "midtown": 0.07, "downtown": 0.03}
const SOLID := ["dumpster", "wheelie_bin", "barrel", "tires"]
const PROP_PAINT := {
	"dumpster": ["#2f5d3a", "#2c4a6b", "#5a5d60", "#6b3a2a", "#8a6d1f"],
	"wheelie_bin": ["#2e5e35", "#3a3d42", "#264a73", "#6b4a2b", "#8a1f22"],
	"barrel": ["#1f4f8a", "#9a2a22", "#2f6b3a", "#7a4a20", "#5a5f64", "#b58a1f"],
}

static var _ptemps := {}
## Flat-coloured street prop flattened to arrays; "body paint" vertices are repainted per copy.
static func prop_template(pname: String) -> Dictionary:
	if _ptemps.has(pname): return _ptemps[pname]
	var pos := PackedVector3Array()
	var nor := PackedVector3Array()
	var col := PackedColorArray()
	var idx := PackedInt32Array()
	var paint_idx := PackedInt32Array()
	var root := Props.instance(pname)
	for mi in root.get_children():
		var m: Mesh = (mi as MeshInstance3D).mesh
		var xf: Transform3D = (mi as MeshInstance3D).transform
		for si in m.get_surface_count():
			var a := m.surface_get_arrays(si)
			var mat := m.surface_get_material(si)
			var nm := mat.resource_name.to_lower() if mat else ""
			var c: Color = (mat as StandardMaterial3D).albedo_color if mat is StandardMaterial3D else Color(0.5, 0.5, 0.5)
			var base := pos.size()
			var v: PackedVector3Array = a[Mesh.ARRAY_VERTEX]
			var n: PackedVector3Array = a[Mesh.ARRAY_NORMAL]
			for i in v.size():
				pos.append(xf * v[i])
				nor.append((xf.basis * n[i]).normalized())
				col.append(c)
				if nm == "body paint": paint_idx.append(base + i)
			var ii = a[Mesh.ARRAY_INDEX]
			if ii == null or (ii as PackedInt32Array).is_empty():
				for i in v.size(): idx.append(base + i)
			else:
				for i in (ii as PackedInt32Array): idx.append(base + i)
	root.free()
	var ab := AABB()
	for i in pos.size(): ab = AABB(pos[i], Vector3.ZERO) if i == 0 else ab.expand(pos[i])
	_ptemps[pname] = {"pos": pos, "nor": nor, "col": col, "idx": idx, "paint_idx": paint_idx, "aabb": ab}
	return _ptemps[pname]

static func _pick(weights: Dictionary, r: float) -> Variant:
	var total := 0.0
	for k in weights: total += float(weights[k])
	var acc := r * total
	for k in weights:
		acc -= float(weights[k])
		if acc <= 0.0: return k
	return weights.keys()[0]

## Bins, bags, boxes, skips, drums, pallets and tyres against bare ground-floor walls.
## Where the clutter goes: [[model, x, y, z, yaw, paint hex or ""], ...]. Worked out once by
## src/dev/dump_clutter.gd into data/clutter.json, which the server also reads: its skips, bins, bags and
## boxes are searchable (index = order among the searchable ones, same on both sides).
static func clutter_list(city: Node3D, data: Dictionary, walls: Array) -> Array:
	var bg := BGrid.new(city, data)
	var taken := []
	for f in data.get("furniture", []): taken.append(Vector2(f[1], f[2]))
	var out := []
	for w in walls:
		var h := absi(hash(Vector3i(roundi(w[0] * 10.0) + 7, roundi(w[1] * 10.0) - 3, roundi(w[2]) + 101)))
		var dist := str(city.district_at(w[0], w[1]))
		if not CLUTTER.has(dist): continue
		if float(h % 1000) / 1000.0 >= float(CLUTTER_CHANCE[dist]): continue
		var basis := Basis(Vector3.UP, deg_to_rad(w[2]))
		var normal := basis * Vector3(0, 0, 1)
		var along := basis * Vector3(1, 0, 0)
		var at := Vector3(w[0], 0.0, w[1])
		if bg.inside(at - normal * 0.4, 0.05) < 0: continue           # not facing out of its building
		if bg.inside(at + normal * 2.2, 0.0) >= 0: continue           # alley too narrow
		var near := false
		for q in taken:
			if (q as Vector2).distance_to(Vector2(at.x, at.z)) < 2.4:
				near = true
				break
		if near: continue
		var pname: String = _pick(CLUTTER[dist], float((h >> 10) % 1000) / 1000.0)
		var count := 1 + ((h >> 20) % 2 if pname in ["wheelie_bin", "barrel"] else 0)
		for k in count:
			var tp := prop_template(pname)
			var ab: AABB = tp.aabb
			var half_d := maxf(absf(ab.position.z), absf(ab.end.z))
			var side := (float((h >> (4 + k)) % 7) - 3.0) * 0.12 + (float(k) - 0.5 * float(count - 1)) * (ab.size.x + 0.15)
			var p := at + normal * (half_d + 0.12) + along * side
			var yaw := deg_to_rad(w[2]) + (float((h >> (8 + k)) % 21) - 10.0) * 0.012
			if pname in ["trash_bags", "tires", "boxes"]: yaw += float((h >> 12) % 360) * 0.0175 * 0.25
			var paint := ""
			if PROP_PAINT.has(pname):
				var pal: Array = PROP_PAINT[pname]
				paint = pal[((h >> 14) + k) % pal.size()]
			out.append([pname, snappedf(p.x, 0.01), 0.0, snappedf(p.z, 0.01), snappedf(yaw, 0.001), paint])
		taken.append(Vector2(at.x, at.z))
	return out

const SEARCHABLE := {"dumpster": ["Search the skip", "Scrap, copper, sometimes cash"], "wheelie_bin": ["Search the bin", "Cans, junk, loose change"],
	"trash_bags": ["Go through the bags", "Junk, sometimes cash"], "boxes": ["Check the boxes", "Scrap and odds and ends"]}

static func _clutter(city: Node3D, data: Dictionary, walls: Array) -> int:
	var list: Array = []
	if FileAccess.file_exists("res://data/clutter.json"):
		list = JSON.parse_string(FileAccess.get_file_as_string("res://data/clutter.json"))
	else:
		list = clutter_list(city, data, walls)
	var per_chunk := {}
	var body: StaticBody3D = city.get_node("CityCollision")
	var n := 0
	var junk := 0
	for e in list:
		var pname: String = e[0]
		var tp := prop_template(pname)
		var ab: AABB = tp.aabb
		var xf := Transform3D(Basis(Vector3.UP, float(e[4])), Vector3(float(e[1]), float(e[2]), float(e[3])))
		var paint := Color.html(e[5]) if str(e[5]) != "" else Color(0, 0, 0, 0)
		var key := Vector2i(floori(xf.origin.x / City.CHUNK), floori(xf.origin.z / City.CHUNK))
		if not per_chunk.has(key): per_chunk[key] = []
		per_chunk[key].append([pname, xf, paint])
		if pname in SOLID:
			var cs := CollisionShape3D.new()
			var bs := BoxShape3D.new()
			bs.size = ab.size * Vector3(0.95, 1.0, 0.95)
			cs.shape = bs
			cs.transform = xf * Transform3D(Basis(), ab.get_center())
			body.add_child(cs)
		if SEARCHABLE.has(pname):
			var sb := StaticBody3D.new()
			sb.collision_layer = 2
			sb.collision_mask = 0
			var cs2 := CollisionShape3D.new()
			var bs2 := BoxShape3D.new()
			bs2.size = ab.size + Vector3(0.1, 0.1, 0.1)
			cs2.shape = bs2
			sb.add_child(cs2)
			sb.transform = xf * Transform3D(Basis(), ab.get_center())
			city.add_child(sb)
			var idx := junk
			var kind := pname
			var tx: Array = SEARCHABLE[pname]
			Usable.attach(sb, tx[0], tx[1], func(): Game.world.player.search({"junk": idx}, kind), "trash-can")
			junk += 1
		n += 1
	for key in per_chunk:
		var pos := PackedVector3Array()
		var nor := PackedVector3Array()
		var col := PackedColorArray()
		var idx := PackedInt32Array()
		for e in per_chunk[key]:
			var tp: Dictionary = prop_template(e[0])
			var xf: Transform3D = e[1]
			var base := pos.size()
			pos.append_array(xf * (tp.pos as PackedVector3Array))
			nor.append_array(Transform3D(xf.basis, Vector3.ZERO) * (tp.nor as PackedVector3Array))
			var cc: PackedColorArray = (tp.col as PackedColorArray).duplicate()
			if (e[2] as Color).a > 0.0:
				for i in (tp.paint_idx as PackedInt32Array): cc[i] = e[2]
			col.append_array(cc)
			var ii: PackedInt32Array = tp.idx
			var n0 := idx.size()
			idx.resize(n0 + ii.size())
			for i in ii.size(): idx[n0 + i] = ii[i] + base
		var arr := []
		arr.resize(Mesh.ARRAY_MAX)
		arr[Mesh.ARRAY_VERTEX] = pos
		arr[Mesh.ARRAY_NORMAL] = nor
		arr[Mesh.ARRAY_COLOR] = col
		arr[Mesh.ARRAY_INDEX] = idx
		var mi := MeshInstance3D.new()
		mi.name = "clutter_%d_%d" % [key.x, key.y]
		mi.mesh = City.lod_mesh(arr)
		mi.material_override = prop_material()
		mi.visibility_range_end = 95.0
		city.add_child(mi)
		city.dress_add(key, mi)
	return n

static var _prop_mat: StandardMaterial3D
static func prop_material() -> StandardMaterial3D:
	if _prop_mat == null:
		_prop_mat = StandardMaterial3D.new()
		_prop_mat.vertex_color_use_as_albedo = true
		_prop_mat.vertex_color_is_srgb = true
		_prop_mat.roughness = 0.62
		_prop_mat.metallic = 0.12
	return _prop_mat

## Stains, cracks, papers, cans, leaves, butts and gum on the pavements (more of it in the docks).
const LITTER := {
	"industrial": [34, {0: 3.0, 1: 3.0, 2: 3.0, 3: 1.0, 13: 2.5, 14: 2.5, 5: 1.0, 7: 1.0, 8: 1.0, 12: 1.0}],
	"residential": [14, {9: 3.0, 10: 3.0, 5: 1.0, 11: 1.0, 15: 1.0, 13: 1.0, 3: 0.6}],
	"midtown": [20, {11: 2.0, 15: 2.0, 7: 1.0, 8: 1.0, 12: 1.5, 6: 1.5, 4: 1.0, 13: 1.0}],
	"downtown": [7, {15: 2.0, 11: 1.0, 4: 1.0}],
}
const LITTER_SIZE := {0: 2.2, 1: 1.9, 2: 2.4, 3: 1.8, 4: 2.2, 5: 0.7, 6: 0.7, 7: 0.42, 8: 0.42, 9: 1.2, 10: 1.2,
	11: 0.7, 12: 0.45, 13: 1.6, 14: 1.6, 15: 0.9}

static var _litter_mat: StandardMaterial3D
static func litter_material() -> StandardMaterial3D:
	if _litter_mat == null:
		_litter_mat = StandardMaterial3D.new()
		_litter_mat.albedo_texture = load("res://assets/city_extra/litter.png")
		_litter_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		_litter_mat.roughness = 0.7
		_litter_mat.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
		_litter_mat.render_priority = -2
	return _litter_mat

static func _litter(city: Node3D, data: Dictionary) -> int:
	var rng := RandomNumberGenerator.new()
	rng.seed = 5150
	var sw: float = data.street.sw
	var per_chunk := {}
	var n := 0
	for bl in data.blocks:
		var dist := str(bl.get("district", ""))
		if not LITTER.has(dist): continue
		var cfg: Array = LITTER[dist]
		var r: Array = bl.rect
		var perim: float = 2.0 * ((r[2] - r[0]) + (r[3] - r[1]))
		var count := int(float(cfg[0]) * perim / 260.0)
		for i in count:
			var cellk := int(_pick(cfg[1], rng.randf()))
			var big := cellk <= 4 or cellk == 13 or cellk == 14
			# along the block's edge: on the pavement, or (stains) on the road by the kerb
			var t: float = rng.randf() * perim
			var side := 0
			var lens := [r[2] - r[0], r[3] - r[1], r[2] - r[0], r[3] - r[1]]
			while t > float(lens[side]):
				t -= float(lens[side])
				side += 1
			var out := rng.randf_range(0.4, sw - 0.4)
			var y := 0.02
			if big and cellk <= 2 and rng.randf() < 0.5:
				out = sw + rng.randf_range(0.8, 2.5)                 # oil on the road where cars park
				y = -0.14
			var p: Vector2
			match side:
				0: p = Vector2(r[0] + t, r[1] - out)
				1: p = Vector2(r[2] + out, r[1] + t)
				2: p = Vector2(r[2] - t, r[3] + out)
				_: p = Vector2(r[0] - out, r[3] - t)
			var sz := float(LITTER_SIZE.get(cellk, 0.8)) * rng.randf_range(0.8, 1.2)
			var xf := Transform3D(Basis(Vector3.UP, rng.randf() * TAU), Vector3(p.x, y + float(i % 3) * 0.002, p.y))
			var key := Vector2i(floori(p.x / City.CHUNK), floori(p.y / City.CHUNK))
			if not per_chunk.has(key): per_chunk[key] = []
			per_chunk[key].append([cellk, xf, sz])
			n += 1
	for key in per_chunk:
		var pos := PackedVector3Array()
		var nor := PackedVector3Array()
		var uv := PackedVector2Array()
		var idx := PackedInt32Array()
		for e in per_chunk[key]:
			var ci: int = e[0]
			var xf: Transform3D = e[1]
			var hs: float = e[2] * 0.5
			var u0 := float(ci % 4) * 0.25
			var v0 := float(ci / 4) * 0.25
			var base := pos.size()
			for c in [Vector2(-hs, -hs), Vector2(hs, -hs), Vector2(hs, hs), Vector2(-hs, hs)]:
				pos.append(xf * Vector3(c.x, 0.0, c.y))
				nor.append(Vector3.UP)
			uv.append_array([Vector2(u0, v0), Vector2(u0 + 0.25, v0), Vector2(u0 + 0.25, v0 + 0.25), Vector2(u0, v0 + 0.25)])
			idx.append_array([base, base + 1, base + 2, base, base + 2, base + 3])
		var arr := []
		arr.resize(Mesh.ARRAY_MAX)
		arr[Mesh.ARRAY_VERTEX] = pos
		arr[Mesh.ARRAY_NORMAL] = nor
		arr[Mesh.ARRAY_TEX_UV] = uv
		arr[Mesh.ARRAY_INDEX] = idx
		var am := ArrayMesh.new()
		am.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
		var mi := MeshInstance3D.new()
		mi.name = "litter_%d_%d" % [key.x, key.y]
		mi.mesh = am
		mi.material_override = litter_material()
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		mi.visibility_range_end = 75.0
		city.add_child(mi)
		city.dress_add(key, mi)
	return n

# ---------------------------------------------------------------------------------------------- cars

## One template per model: body + four wheels flattened into vertex-coloured arrays.
## paint_mask marks the vertices of the main body colour (repainted per car).
static var _temps := {}
static func car_template(slug: String) -> Dictionary:
	if not _temps.has(slug): _temps[slug] = _car_template(slug)
	return _temps[slug]

static func _car_template(slug: String) -> Dictionary:
	var light := PackedByteArray()   # 1 headlight, 2 rear light (for cars that drive with their lights on)
	var pos := PackedVector3Array()
	var nor := PackedVector3Array()
	var col := PackedColorArray()
	var mask := PackedByteArray()
	var idx := PackedInt32Array()
	var parts := []   # [Mesh, Transform3D]
	var body := Props.instance("car_" + slug)
	for mi in body.get_children(): parts.append([(mi as MeshInstance3D).mesh, (mi as MeshInstance3D).transform])
	body.free()
	var md: Dictionary = Car.meta().get(slug, Car.meta().sedan)
	var wheel := Props.instance("wheel_" + slug)
	for w in md.wheels:
		var wx := Transform3D(Basis(Vector3.UP, PI) if float(w[0]) < 0.0 else Basis(), Vector3(w[0], w[1], w[2]))
		for mi in wheel.get_children(): parts.append([(mi as MeshInstance3D).mesh, wx * (mi as MeshInstance3D).transform])
	wheel.free()
	var paint_name := ""
	for pr in parts:
		var m: Mesh = pr[0]
		for si in m.get_surface_count():
			var mat := m.surface_get_material(si)
			var nm := mat.resource_name.to_lower() if mat else ""
			if nm.begins_with("body ") and nm not in ["body white", "body black"] and paint_name == "": paint_name = nm
	for pr in parts:
		var m: Mesh = pr[0]
		var xf: Transform3D = pr[1]
		for si in m.get_surface_count():
			var a := m.surface_get_arrays(si)
			var mat := m.surface_get_material(si)
			var nm := mat.resource_name.to_lower() if mat else ""
			var c: Color = (mat as StandardMaterial3D).albedo_color if mat is StandardMaterial3D else Color(0.5, 0.5, 0.5)
			if nm.contains("window"): c = Color(0.09, 0.11, 0.14)
			var base := pos.size()
			var v: PackedVector3Array = a[Mesh.ARRAY_VERTEX]
			var n: PackedVector3Array = a[Mesh.ARRAY_NORMAL]
			for i in v.size():
				pos.append(xf * v[i])
				nor.append((xf.basis * n[i]).normalized())
				col.append(c)
				mask.append(1 if nm == paint_name and slug != "taxi" else 0)
				light.append(3 if nm.contains("siren red") else 4 if nm.contains("siren blue") else 1 if nm.contains("headlight") else 2 if nm.contains("rear") else 0)
			var ii = a[Mesh.ARRAY_INDEX]
			if ii == null or (ii as PackedInt32Array).is_empty():
				for i in v.size(): idx.append(base + i)
			else:
				for i in (ii as PackedInt32Array): idx.append(base + i)
	var ab := AABB()
	for i in pos.size(): ab = AABB(pos[i], Vector3.ZERO) if i == 0 else ab.expand(pos[i])
	var paint_idx := PackedInt32Array()
	for i in mask.size(): if mask[i] == 1: paint_idx.append(i)
	return {"pos": pos, "nor": nor, "col": col, "mask": mask, "idx": idx, "aabb": ab, "light": light, "paint_idx": paint_idx}

static var _car_mat: StandardMaterial3D
static func car_material() -> StandardMaterial3D:
	if _car_mat == null:
		_car_mat = StandardMaterial3D.new()
		_car_mat.vertex_color_use_as_albedo = true
		_car_mat.vertex_color_is_srgb = true
		_car_mat.roughness = 0.38
		_car_mat.metallic = 0.3
		_car_mat.metallic_specular = 0.6
	return _car_mat

static func _parked(city: Node3D, data: Dictionary) -> int:
	var rng := RandomNumberGenerator.new()
	rng.seed = 90210
	var temps := _temps
	var spawn := Vector2(data.spawn[0], data.spawn[1])
	var per_chunk := {}   # Vector2i -> Array of [slug, Transform3D, Color]
	var body: StaticBody3D = city.get_node("CityCollision")
	var count := 0
	for r in data.roads:
		var a := Vector2(r.a[0], r.a[1])
		var b := Vector2(r.b[0], r.b[1])
		var L := a.distance_to(b)
		var d := (b - a) / L
		var cross := _crossings(data, r)
		for side in [1.0, -1.0]:
			var sv: Vector2 = Vector2(-d.y, d.x) * float(side)
			var f := d if Vector2(-d.y, d.x).dot(sv) > 0.0 else -d       # right-hand traffic
			var t := 9.0 + rng.randf() * 3.0
			while t < L - 9.0:
				var here := t
				t += SLOT
				var near_x := false
				for c in cross:
					if absf(float(c) - here) < 13.0:
						near_x = true
						break
				var kerb: Vector2 = a + d * here + sv * (float(r.w) / 2.0 + 1.5)
				var dist := str(city.district_at(kerb.x, kerb.y))
				var roll := rng.randf()
				var pick_r := rng.randf()
				if near_x or roll > float(PARK_CHANCE.get(dist, 0.3)): continue
				var slug: String = _pick(PARK_BY_DISTRICT.get(dist, PARK_MODELS), pick_r)
				car_template(slug)
				var ab: AABB = temps[slug].aabb
				var half_w := maxf(absf(ab.position.x), absf(ab.end.x))
				var off := float(r.w) / 2.0 - KERB_GAP - half_w
				var p: Vector2 = a + d * (here + rng.randf_range(-0.4, 0.4)) + sv * off
				if p.distance_to(spawn) < 14.0: continue
				var yaw := atan2(f.x, f.y) + rng.randf_range(-0.035, 0.035)
				var xf := Transform3D(Basis(Vector3.UP, yaw), Vector3(p.x, -0.16, p.y))
				var paint := Color.html(PAINT[rng.randi() % PAINT.size()])
				var k := Vector2i(floori(p.x / City.CHUNK), floori(p.y / City.CHUNK))
				if not per_chunk.has(k): per_chunk[k] = []
				per_chunk[k].append([slug, xf, paint])
				var cs := CollisionShape3D.new()
				var bs := BoxShape3D.new()
				bs.size = Vector3(ab.size.x * 0.9, ab.size.y * 0.7, ab.size.z * 0.95)
				cs.shape = bs
				cs.transform = xf * Transform3D(Basis(), Vector3(ab.get_center().x, ab.size.y * 0.37, ab.get_center().z))
				body.add_child(cs)
				count += 1
	Blob._init_res()
	for k in per_chunk:
		var pos := PackedVector3Array()
		var nor := PackedVector3Array()
		var col := PackedColorArray()
		var idx := PackedInt32Array()
		var spos := PackedVector3Array()
		var suv := PackedVector2Array()
		var sidx := PackedInt32Array()
		for e in per_chunk[k]:
			var tp: Dictionary = temps[e[0]]
			var xf: Transform3D = e[1]
			var paint: Color = e[2]
			var base := pos.size()
			pos.append_array(xf * (tp.pos as PackedVector3Array))
			nor.append_array(Transform3D(xf.basis, Vector3.ZERO) * (tp.nor as PackedVector3Array))
			var cc: PackedColorArray = (tp.col as PackedColorArray).duplicate()
			for i in (tp.paint_idx as PackedInt32Array): cc[i] = paint
			col.append_array(cc)
			var ii: PackedInt32Array = tp.idx
			var n0 := idx.size()
			idx.resize(n0 + ii.size())
			for i in ii.size(): idx[n0 + i] = ii[i] + base
			# soft contact shadow under the car (works with shadows off)
			var ab: AABB = tp.aabb
			var hx := ab.size.x * 0.62
			var hz := ab.size.z * 0.56
			var cz := ab.get_center().z
			var sb := spos.size()
			for c in [Vector2(-hx, -hz), Vector2(hx, -hz), Vector2(hx, hz), Vector2(-hx, hz)]:
				spos.append(xf * Vector3(c.x, 0.012, cz + c.y))
			suv.append_array([Vector2(0, 0), Vector2(1, 0), Vector2(1, 1), Vector2(0, 1)])
			sidx.append_array([sb, sb + 1, sb + 2, sb, sb + 2, sb + 3])
		var arr := []
		arr.resize(Mesh.ARRAY_MAX)
		arr[Mesh.ARRAY_VERTEX] = pos
		arr[Mesh.ARRAY_NORMAL] = nor
		arr[Mesh.ARRAY_COLOR] = col
		arr[Mesh.ARRAY_INDEX] = idx
		var mi := MeshInstance3D.new()
		mi.name = "parked_%d_%d" % [k.x, k.y]
		mi.mesh = City.lod_mesh(arr)
		mi.material_override = car_material()
		mi.visibility_range_end = 120.0
		mi.visibility_range_end_margin = 10.0
		city.add_child(mi)
		city.dress_add(k, mi)
		var sarr := []
		sarr.resize(Mesh.ARRAY_MAX)
		sarr[Mesh.ARRAY_VERTEX] = spos
		sarr[Mesh.ARRAY_TEX_UV] = suv
		sarr[Mesh.ARRAY_INDEX] = sidx
		var sm := ArrayMesh.new()
		sm.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, sarr)
		var smi := MeshInstance3D.new()
		smi.mesh = sm
		smi.material_override = Blob._round
		smi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		smi.visibility_range_end = 70.0
		city.add_child(smi)
		city.dress_add(k, smi)
	return count

# ------------------------------------------------------------------------------------------ graffiti

static var _graf_mat: StandardMaterial3D
static func graffiti_material() -> StandardMaterial3D:
	if _graf_mat == null:
		_graf_mat = StandardMaterial3D.new()
		_graf_mat.albedo_texture = load("res://assets/city_extra/graffiti.png")
		_graf_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		_graf_mat.roughness = 0.85
		_graf_mat.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
		_graf_mat.render_priority = -1
	return _graf_mat

## Ground-floor wall pieces that could carry a piece of graffiti: [x, z, rot].
static func wall_spots(pieces: Array) -> Array:
	var out := []
	for p in pieces:
		if absf(float(p[2])) < 0.3 and WALLS.has(p[0]): out.append([float(p[1]), float(p[3]), float(p[4])])
	return out

static func _graffiti(city: Node3D, data: Dictionary, walls: Array) -> int:
	var bg := BGrid.new(city, data)
	var inside := func(p: Vector3, margin: float) -> int: return bg.inside(p, margin)
	var district_of := func(p: Vector3) -> String: return str(city.district_at(p.x, p.z))
	var pos := PackedVector3Array()
	var nor := PackedVector3Array()
	var uv := PackedVector2Array()
	var idx := PackedInt32Array()
	var last := {}     # building index -> how many it already has
	var n := 0
	for w in walls:
		var h := absi(hash(Vector3i(roundi(w[0] * 10.0), roundi(w[1] * 10.0), roundi(w[2]))))
		var basis := Basis(Vector3.UP, deg_to_rad(w[2]))
		var normal := basis * Vector3(0, 0, 1)
		var at := Vector3(w[0], 0.0, w[1])
		var own: int = inside.call(at - normal * 0.4, 0.05)
		if own < 0: continue
		var ob: Dictionary = data.buildings[own]
		var shop := str(ob.get("extra", {}).get("shop", ""))
		if shop in ["police", "bank", "hospital"]: continue
		var chance: float = GRAF_CHANCE.get(district_of.call(at), 0.08)
		if float(h % 1000) / 1000.0 >= chance: continue
		if int(last.get(own, 0)) >= 2: continue
		if inside.call(at + normal * 1.6, 0.0) >= 0: continue          # another building right in front
		last[own] = int(last.get(own, 0)) + 1
		# throw-ups most often, then tags, stencils now and then
		var r := (h >> 10) % 100
		var ci := (h >> 4) % 8 if r < 55 else 8 + (h >> 4) % 6 if r < 88 else 14 + (h >> 4) % 2
		var u0 := float(ci % GRAF_CELLS.x) / GRAF_CELLS.x
		var v0 := float(ci / GRAF_CELLS.x) / GRAF_CELLS.y
		var du := 1.0 / GRAF_CELLS.x
		var dv := 1.0 / GRAF_CELLS.y
		var sx := 0.92 + float((h >> 14) % 9) / 100.0         # half width 0.92..1.0 m
		var cy := 1.2 + float((h >> 18) % 30) / 100.0
		var sy := sx * 0.5
		var lift := 0.085 + float(n % 3) * 0.002
		var base := pos.size()
		for c in [Vector2(-sx, sy), Vector2(sx, sy), Vector2(sx, -sy), Vector2(-sx, -sy)]:
			pos.append(at + basis * Vector3(c.x, cy + c.y, lift))
			nor.append(normal)
		uv.append_array([Vector2(u0, v0), Vector2(u0 + du, v0), Vector2(u0 + du, v0 + dv), Vector2(u0, v0 + dv)])
		idx.append_array([base, base + 1, base + 2, base, base + 2, base + 3])
		n += 1
	if n == 0: return 0
	var arr := []
	arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = pos
	arr[Mesh.ARRAY_NORMAL] = nor
	arr[Mesh.ARRAY_TEX_UV] = uv
	arr[Mesh.ARRAY_INDEX] = idx
	var am := ArrayMesh.new()
	am.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
	var mi := MeshInstance3D.new()
	mi.name = "Graffiti"
	mi.mesh = am
	mi.material_override = graffiti_material()
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	city.add_child(mi)
	return n
