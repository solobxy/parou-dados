class_name FacadeDress
extends RefCounted
## What makes one building different from the next: striped awnings over shop windows and canopies over
## front doors, balconies, flower boxes under windows, a fire escape up one column of windows, chimneys,
## water towers, air-con boxes, aerials and dishes on the roofs, and murals on big blank walls.
## Each building rolls its own style once (seeded by its id), so a street mixes them. All of it is merged
## per 64 m chunk into one vertex-coloured mesh (one draw call), murals into one textured mesh.

## Upper-floor window pieces: [glass bottom above the floor, glass half width].
const WIN := {"Brick_Window_Trim_Single": [0.59, 0.23], "Trim_Window": [1.15, 0.5], "Brick_Window_Trim": [0.31, 0.5],
	"Brick_Inset_Window": [0.8, 0.78], "Brick_Window_Square_Single": [0.61, 0.22], "Brick_Window_CurvedDouble": [0.56, 1.15],
	"Brick_RedWhite_DoubleWindow": [0.44, 0.99], "Metal_Window": [0.04, 1.43], "Brick_Inset_Window_Curved": [0.8, 0.78],
	"Brick_Inset_Window_Curved_Small": [0.8, 0.5]}
const GROUND_WIN := {"Trim_FirstFloor_Window_001": 0.94, "Metal_FirstFloor_Window": 0.9}
const PLAIN_UP := ["Brick_Plain_3", "Metal_Plain_3", "Trim_Plain_3"]

const AWNING := [["#b3262b", "#f2efe6"], ["#1f5a3a", "#f2efe6"], ["#23395b", "#f2efe6"], ["#d9a42b", "#2b2b2e"],
	["#2a7a78", "#f2efe6"], ["#7a2a4a", "#f0d9b5"], ["#e07a2a", "#f2efe6"], ["#2b2b2e", "#d9d9d9"]]
const RAIL := ["#1c1c1e", "#e9e6df", "#24402e", "#6b3a22", "#3a4652"]
const FLOWERS := ["#d93a4a", "#f2c12e", "#e86fb0", "#f0f0f0", "#8a5ad9", "#f28c28"]

class Geo:
	var pos := PackedVector3Array()
	var nor := PackedVector3Array()
	var col := PackedColorArray()
	var idx := PackedInt32Array()

	func quad(a: Vector3, b: Vector3, c: Vector3, d: Vector3, n: Vector3, cl: Color) -> void:
		var o := pos.size()
		pos.append_array([a, b, c, d])
		nor.append_array([n, n, n, n])
		col.append_array([cl, cl, cl, cl])
		idx.append_array([o, o + 1, o + 2, o, o + 2, o + 3])

	## Box of half size h at c in the frame xf (faces wound for Godot's clockwise fronts).
	func box(xf: Transform3D, c: Vector3, h: Vector3, cl: Color) -> void:
		var b := xf.basis
		var p := func(x: float, y: float, z: float) -> Vector3: return xf * (c + Vector3(x * h.x, y * h.y, z * h.z))
		quad(p.call(-1, 1, 1), p.call(1, 1, 1), p.call(1, -1, 1), p.call(-1, -1, 1), (b * Vector3(0, 0, 1)).normalized(), cl)
		quad(p.call(1, 1, -1), p.call(-1, 1, -1), p.call(-1, -1, -1), p.call(1, -1, -1), (b * Vector3(0, 0, -1)).normalized(), cl)
		quad(p.call(1, 1, 1), p.call(1, 1, -1), p.call(1, -1, -1), p.call(1, -1, 1), (b * Vector3(1, 0, 0)).normalized(), cl)
		quad(p.call(-1, 1, -1), p.call(-1, 1, 1), p.call(-1, -1, 1), p.call(-1, -1, -1), (b * Vector3(-1, 0, 0)).normalized(), cl)
		quad(p.call(-1, 1, -1), p.call(1, 1, -1), p.call(1, 1, 1), p.call(-1, 1, 1), (b * Vector3(0, 1, 0)).normalized(), cl)
		quad(p.call(-1, -1, 1), p.call(1, -1, 1), p.call(1, -1, -1), p.call(-1, -1, -1), (b * Vector3(0, -1, 0)).normalized(), cl)

	## Upright prism with n sides (tanks, pots, dishes), radius r, from y0 to y0 + hh.
	func prism(xf: Transform3D, c: Vector3, r: float, hh: float, cl: Color, n := 8, top_r := -1.0) -> void:
		var tr := r if top_r < 0.0 else top_r
		for i in n:
			var a0 := TAU * i / n
			var a1 := TAU * (i + 1) / n
			var p0 := c + Vector3(cos(a0) * r, 0, sin(a0) * r)
			var p1 := c + Vector3(cos(a1) * r, 0, sin(a1) * r)
			var q0 := c + Vector3(cos(a0) * tr, hh, sin(a0) * tr)
			var q1 := c + Vector3(cos(a1) * tr, hh, sin(a1) * tr)
			var nn := xf.basis * Vector3(cos((a0 + a1) / 2.0), 0.0, sin((a0 + a1) / 2.0))
			quad(xf * q1, xf * q0, xf * p0, xf * p1, nn.normalized(), cl)
			if tr > 0.001:
				var o := pos.size()
				pos.append_array([xf * (c + Vector3(0, hh, 0)), xf * q0, xf * q1])
				var up := (xf.basis * Vector3.UP).normalized()
				nor.append_array([up, up, up])
				col.append_array([cl, cl, cl])
				idx.append_array([o, o + 1, o + 2])

static func collect(pieces: Array) -> Dictionary:
	var out := {"win": [], "gwin": [], "door": [], "plain": []}
	for p in pieces:
		var n: String = p[0]
		var y := float(p[2])
		var e := [n, float(p[1]), y, float(p[3]), float(p[4])]
		if WIN.has(n) and y > 2.5: out.win.append(e)
		elif GROUND_WIN.has(n) and y < 0.3: out.gwin.append(e)
		elif n.begins_with("DoorFrame") and y < 0.3: out.door.append(e)
		elif (n in PLAIN_UP and y > 2.5) or (n in StreetDress.WALLS and y < 0.3): out.plain.append(e)
	return out

static func _c(h: String) -> Color:
	return Color.html(h)

## One style per building.
static func _style(b: Dictionary, dist: String) -> Dictionary:
	var rg := RandomNumberGenerator.new()
	rg.seed = hash(str(b.id)) * 2246822519 + 13
	var kind := str(b.kind)
	var floors := int(b.get("floors", 2))
	var shop := str(b.get("extra", {}).get("shop", ""))
	var s := {}
	var balc_odds := {"residential": 0.45, "midtown": 0.4, "downtown": 0.25, "industrial": 0.08}.get(dist, 0.3) as float
	if kind == "town": balc_odds *= 0.55
	if kind in ["ware"] or shop in ["police", "bank", "hospital"]: balc_odds = 0.0
	s.balc = rg.randf() < balc_odds
	s.balc_every = 1 + rg.randi() % 2
	s.balc_col = _c(RAIL[rg.randi() % RAIL.size()])
	s.balc_deep = rg.randf_range(0.75, 1.05)
	s.flower = not s.balc and rg.randf() < ({"residential": 0.4, "midtown": 0.3, "downtown": 0.12}.get(dist, 0.0) as float)
	s.flower_col = _c(FLOWERS[rg.randi() % FLOWERS.size()])
	var aw: Array = AWNING[rg.randi() % AWNING.size()]
	s.aw_a = _c(aw[0])
	s.aw_b = _c(aw[1])
	s.awning = (shop != "" and rg.randf() < 0.85) or (shop == "" and kind != "ware" and rg.randf() < 0.3)
	s.canopy = kind == "town" and rg.randf() < 0.35
	s.fire = kind == "apt" and floors >= 3 and dist in ["residential", "midtown", "industrial"] and rg.randf() < 0.5
	if s.fire: s.balc = false
	s.fire_col = _c(["#1f2023", "#2b2f2a", "#4a2a22"][rg.randi() % 3])
	s.roof = []
	var w := float(b.w)
	var d := float(b.d)
	var spot := func() -> Vector3: return Vector3(rg.randf_range(-w / 2.0 + 1.4, w / 2.0 - 1.4), 0, rg.randf_range(-d / 2.0 + 1.4, d / 2.0 - 1.4))
	if kind == "town":
		for i in 1 + rg.randi() % 2:
			if rg.randf() < 0.75: s.roof.append(["chimney", spot.call(), rg.randf()])
	else:
		if kind == "apt" and floors >= 4 and dist in ["residential", "midtown", "industrial"] and rg.randf() < 0.4:
			s.roof.append(["tower", spot.call(), rg.randf()])
		for i in rg.randi() % 3:
			if rg.randf() < (0.75 if dist == "downtown" or kind in ["shop", "ware"] else 0.5): s.roof.append(["hvac", spot.call(), rg.randf()])
	if rg.randf() < 0.35: s.roof.append(["aerial", spot.call(), rg.randf()])
	if rg.randf() < 0.22: s.roof.append(["dish", spot.call(), rg.randf()])
	s.mural = dist in ["residential", "midtown", "industrial"] and rg.randf() < 0.55
	s.mural_cell = rg.randi() % 4
	return s

static var fire_spots := []      # where the fire escapes went (tests look at them)
static var awning_spots := []

static func build(city: Node3D, data: Dictionary, spots: Dictionary) -> void:
	fire_spots.clear()
	awning_spots.clear()
	var t0 := Time.get_ticks_usec()
	var bg := StreetDress.BGrid.new(city, data)
	var styles := {}
	var dists := {}
	var style_of := func(bi: int) -> Dictionary:
		if not styles.has(bi):
			var b: Dictionary = data.buildings[bi]
			var o: Vector3 = city.building_xform(b).origin
			dists[bi] = str(city.district_at(o.x, o.z))
			styles[bi] = _style(b, dists[bi])
		return styles[bi]
	var geo := {}
	var geo_at := func(p: Vector3) -> Geo:
		var k := Vector2i(floori(p.x / City.CHUNK), floori(p.z / City.CHUNK))
		if not geo.has(k): geo[k] = Geo.new()
		return geo[k]
	var owner_of := func(e: Array) -> int:
		var basis := Basis(Vector3.UP, deg_to_rad(e[4]))
		return bg.inside(Vector3(e[1], 0, e[3]) - basis * Vector3(0, 0, 0.4), 0.05)
	var n_aw := 0
	var n_balc := 0
	var n_flow := 0
	# shop windows: striped awnings
	for e in spots.gwin:
		var bi: int = owner_of.call(e)
		if bi < 0: continue
		var st: Dictionary = style_of.call(bi)
		if not st.awning: continue
		var xf := Transform3D(Basis(Vector3.UP, deg_to_rad(e[4])), Vector3(e[1], e[2], e[3]))
		_awning(geo_at.call(xf.origin), xf, float(GROUND_WIN[e[0]]) + 0.12, 1.05, 2.88, st.aw_a, st.aw_b)
		awning_spots.append(xf)
		n_aw += 1
	# front doors of houses: small canopies
	for e in spots.door:
		var bi: int = owner_of.call(e)
		if bi < 0: continue
		var st: Dictionary = style_of.call(bi)
		if not (st.canopy or (st.awning and str(data.buildings[bi].get("extra", {}).get("shop", "")) != "")): continue
		var xf := Transform3D(Basis(Vector3.UP, deg_to_rad(e[4])), Vector3(e[1], e[2], e[3]))
		_awning(geo_at.call(xf.origin), xf, 0.95, 0.75, 2.95, st.aw_a, st.aw_b)
		n_aw += 1
	# upper windows: balconies or flower boxes; one column per building carries the fire escape
	var columns := {}       # bi -> {column key: [entries]}
	for e in spots.win:
		var bi: int = owner_of.call(e)
		if bi < 0: continue
		var st: Dictionary = style_of.call(bi)
		var ck := "%d|%d|%d" % [roundi(e[1] * 10.0), roundi(e[3] * 10.0), roundi(e[4])]
		if st.fire:
			if not columns.has(bi): columns[bi] = {}
			if not columns[bi].has(ck): columns[bi][ck] = []
			columns[bi][ck].append(e)
		var xf := Transform3D(Basis(Vector3.UP, deg_to_rad(e[4])), Vector3(e[1], e[2], e[3]))
		var wi: Array = WIN[e[0]]
		var floor_i := roundi(float(e[2]) / 3.0)
		var hsh := absi(hash(ck))
		if st.balc and (hsh / 7) % int(st.balc_every) == 0 and floor_i >= 1:
			if bg.inside(xf.origin + xf.basis * Vector3(0, 0, 1.4), 0.0) >= 0: continue
			_balcony(geo_at.call(xf.origin), xf, float(wi[1]) + 0.45, st.balc_deep, st.balc_col)
			n_balc += 1
		elif st.flower and (hsh / 13) % 10 < 7:
			_flower_box(geo_at.call(xf.origin), xf, float(wi[1]) + 0.1, float(wi[0]), st.flower_col, hsh)
			n_flow += 1
	var n_fire := 0
	for bi in columns:
		var cols: Dictionary = columns[bi]
		var best := ""
		for ck in cols:
			if best == "" or (cols[ck] as Array).size() > (cols[best] as Array).size(): best = ck
		var col: Array = cols[best]
		if col.size() < 2: continue
		col.sort_custom(func(a, b2): return a[2] < b2[2])
		var e0: Array = col[0]
		var xf := Transform3D(Basis(Vector3.UP, deg_to_rad(e0[4])), Vector3(e0[1], 0.0, e0[3]))
		if bg.inside(xf.origin + xf.basis * Vector3(0, 0, 1.6), 0.0) >= 0: continue
		var top := 0.0
		for e in col: top = maxf(top, float(e[2]))
		_fire_escape(geo_at.call(xf.origin), xf, 3.0, top, styles[bi].fire_col)
		fire_spots.append(xf)
		n_fire += 1
	# roofs
	var n_roof := 0
	for bi in data.buildings.size():
		var st: Dictionary = style_of.call(bi)
		var b: Dictionary = data.buildings[bi]
		var bx: Transform3D = city.building_xform(b)
		var ry := float(b.get("floors", 2)) * 3.0
		for it in st.roof:
			var p: Vector3 = it[1] + Vector3(0, ry, 0)
			_roof_item(geo_at.call(bx * p), bx, p, it[0], it[2])
			n_roof += 1
	var n_mural := _murals(city, data, spots, bg, style_of)
	for k in geo:
		var g: Geo = geo[k]
		if g.idx.is_empty(): continue
		var arr := []
		arr.resize(Mesh.ARRAY_MAX)
		arr[Mesh.ARRAY_VERTEX] = g.pos
		arr[Mesh.ARRAY_NORMAL] = g.nor
		arr[Mesh.ARRAY_COLOR] = g.col
		arr[Mesh.ARRAY_INDEX] = g.idx
		var mi := MeshInstance3D.new()
		mi.name = "facade_%d_%d" % [k.x, k.y]
		mi.mesh = City.lod_mesh(arr)
		mi.material_override = StreetDress.prop_material()
		mi.visibility_range_end = 115.0
		mi.visibility_range_end_margin = 10.0
		city.add_child(mi)
		city.dress_add(k, mi)
	if OS.get_environment("TURF_PROF") != "":
		print("FACADE awnings=%d balconies=%d flowers=%d fire=%d roof=%d murals=%d %dms" % [n_aw, n_balc, n_flow, n_fire, n_roof, n_mural, (Time.get_ticks_usec() - t0) / 1000])

## Sloping striped awning: hw half width, depth out from the wall, top height.
static func _awning(g: Geo, xf: Transform3D, hw: float, depth: float, top: float, a: Color, b: Color) -> void:
	var drop := depth * 0.45
	var slope := atan2(drop, depth)
	var stripes := maxi(4, roundi(hw * 2.0 / 0.32))
	var sw := hw * 2.0 / stripes
	var len := sqrt(depth * depth + drop * drop)
	var tilt := Transform3D(Basis(Vector3.RIGHT, slope), Vector3(0, top - drop / 2.0, 0.06 + depth / 2.0))
	for i in stripes:
		var cx := -hw + sw * (i + 0.5)
		var cl := a if i % 2 == 0 else b
		g.box(xf * tilt, Vector3(cx, 0, 0), Vector3(sw / 2.0, 0.015, len / 2.0), cl)
		g.box(xf, Vector3(cx, top - drop - 0.12, 0.06 + depth), Vector3(sw / 2.0, 0.12, 0.012), cl)       # valance
	for sx in [-1.0, 1.0]:
		g.box(xf, Vector3(sx * (hw - 0.03), top - drop / 2.0 - 0.02, 0.06 + depth / 2.0), Vector3(0.015, 0.015, len / 2.0), Color(0.15, 0.15, 0.16))

static func _balcony(g: Geo, xf: Transform3D, hw: float, depth: float, rail: Color) -> void:
	var slab := Color(0.62, 0.6, 0.57)
	g.box(xf, Vector3(0, -0.04, depth / 2.0 + 0.03), Vector3(hw, 0.06, depth / 2.0), slab)
	g.box(xf, Vector3(0, 1.0, depth + 0.02), Vector3(hw, 0.025, 0.025), rail)
	for sx in [-1.0, 1.0]:
		g.box(xf, Vector3(sx * hw, 1.0, depth / 2.0 + 0.03), Vector3(0.025, 0.025, depth / 2.0), rail)
		g.box(xf, Vector3(sx * hw, 0.5, depth + 0.02), Vector3(0.025, 0.5, 0.025), rail)
	var bars := maxi(3, roundi(hw * 2.0 / 0.3))
	for i in range(1, bars):
		g.box(xf, Vector3(-hw + hw * 2.0 * i / bars, 0.5, depth + 0.02), Vector3(0.012, 0.48, 0.012), rail)
	for i in range(1, 3):
		g.box(xf, Vector3(-hw, 0.5, depth * i / 3.0), Vector3(0.012, 0.48, 0.012), rail)
		g.box(xf, Vector3(hw, 0.5, depth * i / 3.0), Vector3(0.012, 0.48, 0.012), rail)

static func _flower_box(g: Geo, xf: Transform3D, hw: float, sill: float, flower: Color, hsh: int) -> void:
	var y := sill - 0.06
	g.box(xf, Vector3(0, y, 0.16), Vector3(hw, 0.09, 0.11), Color(0.36, 0.25, 0.17))
	var n := maxi(3, roundi(hw * 2.0 / 0.26))
	for i in n:
		var x := -hw + hw * 2.0 * (i + 0.5) / n
		var h := 0.08 + float((hsh >> (i % 16)) % 5) * 0.025
		g.box(xf, Vector3(x, y + 0.09 + h / 2.0, 0.16), Vector3(hw / n * 0.9, h / 2.0, 0.09), Color(0.2, 0.42, 0.18))
		if (hsh >> (i % 12)) % 3 != 0:
			g.box(xf, Vector3(x, y + 0.09 + h + 0.03, 0.16), Vector3(0.04, 0.035, 0.04), flower)

## Platforms at every floor from `from` to `top`, rails, and a ladder between them.
static func _fire_escape(g: Geo, xf: Transform3D, from: float, top: float, cl: Color) -> void:
	var hw := 1.15
	var dp := 1.0
	var y := from
	while y <= top + 0.1:
		g.box(xf, Vector3(0, y, dp / 2.0 + 0.05), Vector3(hw, 0.025, dp / 2.0), cl)
		g.box(xf, Vector3(0, y + 0.95, dp + 0.05), Vector3(hw, 0.02, 0.02), cl)
		for sx in [-1.0, 1.0]:
			g.box(xf, Vector3(sx * hw, y + 0.95, dp / 2.0 + 0.05), Vector3(0.02, 0.02, dp / 2.0), cl)
			g.box(xf, Vector3(sx * hw, y + 0.47, dp + 0.05), Vector3(0.02, 0.47, 0.02), cl)
		for i in range(1, 6):
			g.box(xf, Vector3(-hw + hw * 2.0 * i / 6.0, y + 0.47, dp + 0.05), Vector3(0.01, 0.46, 0.01), cl)
		# ladder down to the platform below (the lowest one stops short of the pavement)
		var y0 := y - 3.0 if y - 3.0 >= from - 0.1 else y - 1.4
		var lx := hw * 0.55 * (1.0 if roundi(y / 3.0) % 2 == 0 else -1.0)
		var mid := Vector3(lx, (y + y0) / 2.0, dp * 0.55)
		var lean := Transform3D(Basis(Vector3.RIGHT, -0.32), mid)
		var hl := (y - y0) / 2.0 / cos(0.32)
		for sx in [-0.22, 0.22]:
			g.box(xf * lean, Vector3(sx, 0, 0), Vector3(0.018, hl, 0.018), cl)
		var rungs := int((y - y0) / 0.3)
		for i in range(1, rungs):
			g.box(xf * lean, Vector3(0, -hl + hl * 2.0 * i / rungs, 0), Vector3(0.22, 0.012, 0.012), cl)
		y += 3.0

static func _roof_item(g: Geo, bx: Transform3D, p: Vector3, kind: String, r: float) -> void:
	var xf := bx * Transform3D(Basis(Vector3.UP, r * TAU), p)
	match kind:
		"chimney":
			var brick := Color(0.55, 0.25, 0.18) if r < 0.6 else Color(0.35, 0.33, 0.32)
			g.box(xf, Vector3(0, 0.6, 0), Vector3(0.3, 0.6, 0.38), brick)
			g.box(xf, Vector3(0, 1.24, 0), Vector3(0.34, 0.05, 0.42), Color(0.4, 0.4, 0.4))
			g.prism(xf, Vector3(-0.12, 1.29, 0), 0.08, 0.28, Color(0.55, 0.35, 0.25), 6)
			g.prism(xf, Vector3(0.14, 1.29, 0.1), 0.08, 0.22, Color(0.55, 0.35, 0.25), 6)
		"tower":
			var wood := Color(0.45, 0.32, 0.2) if r < 0.6 else Color(0.5, 0.52, 0.54)
			for c in [Vector2(-0.8, -0.8), Vector2(0.8, -0.8), Vector2(0.8, 0.8), Vector2(-0.8, 0.8)]:
				g.box(xf, Vector3(c.x, 0.9, c.y), Vector3(0.06, 0.9, 0.06), Color(0.18, 0.18, 0.19))
			g.box(xf, Vector3(0, 1.75, 0), Vector3(1.05, 0.05, 1.05), Color(0.18, 0.18, 0.19))
			g.prism(xf, Vector3(0, 1.8, 0), 1.15, 2.1, wood, 10)
			for yy in [2.3, 3.0, 3.6]:
				g.prism(xf, Vector3(0, yy, 0), 1.17, 0.05, Color(0.15, 0.15, 0.16), 10)
			g.prism(xf, Vector3(0, 3.9, 0), 1.2, 0.75, Color(0.22, 0.2, 0.19), 10, 0.05)
		"hvac":
			g.box(xf, Vector3(0, 0.45, 0), Vector3(0.7, 0.45, 0.55), Color(0.72, 0.73, 0.72))
			g.prism(xf, Vector3(0.25, 0.9, 0), 0.32, 0.04, Color(0.2, 0.2, 0.21), 10)
			g.box(xf, Vector3(-0.45, 0.95, 0), Vector3(0.18, 0.05, 0.4), Color(0.55, 0.56, 0.56))
		"aerial":
			g.box(xf, Vector3(0, 1.3, 0), Vector3(0.025, 1.3, 0.025), Color(0.3, 0.3, 0.32))
			for yy in [2.0, 2.3, 2.55]:
				g.box(xf, Vector3(0, yy, 0), Vector3(0.45 - (yy - 2.0) * 0.3, 0.012, 0.012), Color(0.3, 0.3, 0.32))
		"dish":
			g.box(xf, Vector3(0, 0.3, 0), Vector3(0.04, 0.3, 0.04), Color(0.3, 0.3, 0.32))
			var tilt := xf * Transform3D(Basis(Vector3.RIGHT, -0.8), Vector3(0, 0.65, 0.05))
			g.prism(tilt, Vector3.ZERO, 0.38, 0.06, Color(0.86, 0.86, 0.84), 10, 0.3)

## Murals on blank side walls: the largest run of plain wall pieces (3 x 2 or bigger) on one face.
static var _mural_mat: StandardMaterial3D
static func _murals(city: Node3D, data: Dictionary, spots: Dictionary, bg, style_of: Callable) -> int:
	var faces := {}       # "bi|rot|plane" -> {Vector2i(along, floor): true}, plus "_any" cells holding windows
	var busy := {}
	var add := func(e: Array, plain: bool) -> void:
		var basis := Basis(Vector3.UP, deg_to_rad(e[4]))
		var bi: int = bg.inside(Vector3(e[1], 0, e[3]) - basis * Vector3(0, 0, 0.4), 0.05)
		if bi < 0: return
		var nrm := basis * Vector3(0, 0, 1)
		var along := basis * Vector3(1, 0, 0)
		var plane := roundi(Vector3(e[1], 0, e[3]).dot(nrm) * 2.0)
		var key := "%d|%d|%d" % [bi, roundi(e[4]), plane]
		var cell := Vector2i(roundi(Vector3(e[1], 0, e[3]).dot(along) / 2.0), roundi(float(e[2]) / 3.0))
		var dst: Dictionary = faces if plain else busy
		if not dst.has(key): dst[key] = {}
		dst[key][cell] = true
	for e in spots.plain: add.call(e, true)
	for e in spots.win: add.call(e, false)
	var pos := PackedVector3Array()
	var nor := PackedVector3Array()
	var uv := PackedVector2Array()
	var idx := PackedInt32Array()
	var done := {}
	var n := 0
	for key in faces:
		var parts: PackedStringArray = (key as String).split("|")
		var bi := int(parts[0])
		if done.has(bi): continue
		var st: Dictionary = style_of.call(bi)
		if not st.mural: continue
		var cells: Dictionary = faces[key]
		var blocked: Dictionary = busy.get(key, {})
		# find a 3-wide, 2-high block of plain cells (or 4 x 3)
		var found := false
		for size in [Vector2i(4, 3), Vector2i(3, 2)]:
			for c in cells:
				var ok := true
				for dx in size.x:
					for dy in size.y:
						var cc := Vector2i(c.x + dx, c.y + dy)
						if not cells.has(cc) or blocked.has(cc):
							ok = false
							break
					if not ok: break
				if not ok: continue
				var rot := float(parts[1])
				var basis := Basis(Vector3.UP, deg_to_rad(rot))
				var nrm := basis * Vector3(0, 0, 1)
				var along := basis * Vector3(1, 0, 0)
				var plane := float(parts[2]) / 2.0
				var a0 := float(c.x) * 2.0 - 1.0
				var a1 := float(c.x + size.x - 1) * 2.0 + 1.0
				var y0 := float(c.y) * 3.0 + 0.3
				var y1 := float(c.y + size.y) * 3.0 - 0.3
				var span := minf(a1 - a0, y1 - y0)            # square artwork
				var am := (a0 + a1) / 2.0
				var ym := (y0 + y1) / 2.0
				if bg.inside(nrm * (plane + 1.5) + along * am, 0.0) >= 0: continue     # wall against a neighbour
				var base := pos.size()
				var o := nrm * (plane + 0.08)
				for q in [Vector2(-1, 1), Vector2(1, 1), Vector2(1, -1), Vector2(-1, -1)]:
					pos.append(o + along * (am + q.x * span / 2.0) + Vector3(0, ym + q.y * span / 2.0, 0))
					nor.append(nrm)
				var u0 := float(int(st.mural_cell) % 2) * 0.5
				var v0 := float(int(st.mural_cell) / 2) * 0.5
				uv.append_array([Vector2(u0, v0), Vector2(u0 + 0.5, v0), Vector2(u0 + 0.5, v0 + 0.5), Vector2(u0, v0 + 0.5)])
				idx.append_array([base, base + 1, base + 2, base, base + 2, base + 3])
				done[bi] = true
				n += 1
				found = true
				break
			if found: break
	if n == 0: return 0
	if _mural_mat == null:
		_mural_mat = StandardMaterial3D.new()
		_mural_mat.albedo_texture = load("res://assets/city_extra/murals.png")
		_mural_mat.roughness = 0.9
		_mural_mat.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
	var arr := []
	arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = pos
	arr[Mesh.ARRAY_NORMAL] = nor
	arr[Mesh.ARRAY_TEX_UV] = uv
	arr[Mesh.ARRAY_INDEX] = idx
	var am := ArrayMesh.new()
	am.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
	var mi := MeshInstance3D.new()
	mi.name = "Murals"
	mi.mesh = am
	mi.material_override = _mural_mat
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	city.add_child(mi)
	return n
