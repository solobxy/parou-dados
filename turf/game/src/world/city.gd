class_name City
extends Node3D
## Static city: ground, sidewalks, building shells (kit pieces merged per chunk and per material, streamed
## around the camera on worker threads), far-distance boxes, and building colliders.

const CHUNK := 64.0
const NEAR_DEFAULT := 210.0   # chunks whose centre is closer than this get the detailed meshes
static var near_override := 0.0
var NEAR: float:
	get: return near_override if near_override > 0.0 else NEAR_DEFAULT
const FAR_KEEP := 250.0    # detailed chunks further than this are freed

var data: Dictionary
var buildings := {}        # id -> Dictionary
var units := {}            # id -> Dictionary
var _chunk_pieces := {}    # Vector2i -> Array
var _near := {}            # Vector2i -> Node3D (or null while building)
var _far := {}             # Vector2i -> MeshInstance3D
var _jobs := {}            # Vector2i -> task id
var focus := Vector3.ZERO
var ready_chunks := 0
var _mat_cache := {}
var _walls := []          # ground-floor wall pieces [x, z, rot] (graffiti spots)
var _facade := {}         # window, door and blank-wall pieces for FacadeDress

signal chunk_built(key: Vector2i)

func load_city() -> void:
	data = JSON.parse_string(FileAccess.get_file_as_string("res://data/city.json"))
	for b in data.buildings: buildings[b.id] = b
	for u in data.units: units[u.id] = u
	var pieces: Array = JSON.parse_string(FileAccess.get_file_as_string("res://data/city_pieces.json")).pieces
	_assign_paint(pieces)
	_build_city_map()
	pieces.append_array(StreetDress.road_decals(data))
	_walls = StreetDress.wall_spots(pieces)
	_facade = FacadeDress.collect(pieces)
	var names := {}
	for p in pieces:
		var k := Vector2i(floori(p[1] / CHUNK), floori(p[3] / CHUNK))
		if not _chunk_pieces.has(k): _chunk_pieces[k] = []
		_chunk_pieces[k].append(p)
		names[p[0]] = true
	for n in names: Kit.cpu_piece(n)      # load meshes (and their CPU copies) on the main thread once
	for p in pieces: Kit.cpu_piece_tinted(p[0], p[5])   # painted copies too: worker threads only read caches
	_build_ground()
	_build_colliders()
	_build_far()
	_build_furniture()

## Same as load_city, spread over frames so the loading screen can show progress (cb: f 0..1, text).
func load_city_async(cb: Callable) -> void:
	var tree := Engine.get_main_loop() as SceneTree
	cb.call(0.03, "Reading the map")
	await tree.process_frame
	data = JSON.parse_string(FileAccess.get_file_as_string("res://data/city.json"))
	for b in data.buildings: buildings[b.id] = b
	for u in data.units: units[u.id] = u
	cb.call(0.1, "Laying out streets")
	await tree.process_frame
	var pieces: Array = JSON.parse_string(FileAccess.get_file_as_string("res://data/city_pieces.json")).pieces
	_assign_paint(pieces)
	_build_city_map()
	pieces.append_array(StreetDress.road_decals(data))
	_walls = StreetDress.wall_spots(pieces)
	_facade = FacadeDress.collect(pieces)
	var names := {}
	for p in pieces:
		var k := Vector2i(floori(p[1] / CHUNK), floori(p[3] / CHUNK))
		if not _chunk_pieces.has(k): _chunk_pieces[k] = []
		_chunk_pieces[k].append(p)
		names[p[0]] = true
	var list := names.keys()
	for i in list.size():
		Kit.cpu_piece(list[i])
		if i % 6 == 0:
			cb.call(0.16 + 0.54 * float(i) / list.size(), "Loading buildings")
			await tree.process_frame
	for i in pieces.size():
		Kit.cpu_piece_tinted(pieces[i][0], pieces[i][5])
		if i % 4000 == 0:
			cb.call(0.7, "Painting facades")
			await tree.process_frame
	cb.call(0.72, "Paving roads")
	await tree.process_frame
	_build_ground()
	_build_colliders()
	cb.call(0.8, "Drawing the skyline")
	await tree.process_frame
	_build_far()
	cb.call(0.86, "Street lamps and benches")
	await tree.process_frame
	_build_furniture()

## Indoors only a small part of the city can be seen (through windows): detailed blocks further than
## `radius` are hidden and their simple far boxes shown instead. radius <= 0 shows everything again.
var _cull_r := 0.0
## Street dressing per chunk (trees, parked cars, clutter, litter): culled with the chunks indoors.
var dress := []        # [Vector2i chunk, Node3D]
func dress_add(k: Vector2i, n: Node3D) -> void:
	dress.append([k, n])

func set_indoor_cull(pos: Vector3, radius: float) -> void:
	_cull_r = radius
	var f2 := Vector2(pos.x, pos.z)
	for e in dress:
		var dn: Node3D = e[1]
		if not is_instance_valid(dn): continue
		var dc := (Vector2(e[0]) + Vector2(0.5, 0.5)) * CHUNK
		dn.visible = radius <= 0.0 or dc.distance_to(f2) < radius + CHUNK * 0.71
	for k in _near:
		var n: Node3D = _near[k]
		if n == null: continue
		var c := (Vector2(k) + Vector2(0.5, 0.5)) * CHUNK
		var show := radius <= 0.0 or c.distance_to(f2) < radius + CHUNK * 0.71
		if n.visible != show:
			n.visible = show
			if _far.has(k): _far[k].visible = not show

## How many detailed chunks around pos still have to be built.
func pending_near(pos: Vector3) -> int:
	var f2 := Vector2(pos.x, pos.z)
	var n := 0
	for k in _chunk_pieces:
		var c := (Vector2(k) + Vector2(0.5, 0.5)) * CHUNK
		if c.distance_to(f2) < NEAR and (not _near.has(k) or _near[k] == null): n += 1
	return n

func _process(_d: float) -> void:
	_stream()

var stopped := false      # quitting: no new background builds

## Lets in-flight background builds finish while frames keep running (so nothing waits on a stopped main loop).
func drain() -> void:
	stopped = true
	var t0 := Time.get_ticks_msec()
	while not _jobs.is_empty() and Time.get_ticks_msec() - t0 < 4000:
		await get_tree().process_frame

func _stream() -> void:
	if stopped: return
	var f2 := Vector2(focus.x, focus.z)
	for k in _chunk_pieces:
		var c := (Vector2(k) + Vector2(0.5, 0.5)) * CHUNK
		var dist := c.distance_to(f2)
		if dist < NEAR and not _near.has(k) and not _jobs.has(k) and _jobs.size() < 2:
			_jobs[k] = WorkerThreadPool.add_task(_build_chunk.bind(k), false, "chunk")
		elif dist > FAR_KEEP and _near.has(k) and _near[k] != null:
			_near[k].queue_free()
			_near.erase(k)
			if _far.has(k): _far[k].visible = true

## Builds everything synchronously (tests and loading screen).
func build_all_near(pos: Vector3) -> void:
	focus = pos
	var f2 := Vector2(pos.x, pos.z)
	# background builds already running finish on their own first (never build a chunk twice at once)
	var t0 := Time.get_ticks_msec()
	while not _jobs.is_empty() and Time.get_ticks_msec() - t0 < 20000:
		await get_tree().process_frame
	for k in _chunk_pieces:
		var c := (Vector2(k) + Vector2(0.5, 0.5)) * CHUNK
		if c.distance_to(f2) < NEAR and not _near.has(k) and not _jobs.has(k):
			_build_chunk(k)
	# flush deferred adds
	await get_tree().process_frame

func _build_chunk(k: Vector2i) -> void:
	var _tp0 := Time.get_ticks_usec()
	var tools := {}   # material key -> SurfaceTool
	var mats := {}
	for p in _chunk_pieces[k]:
		var xf := Transform3D(Basis(Vector3.UP, deg_to_rad(p[4])), Vector3(p[1], p[2], p[3]))
		for mm in Kit.cpu_piece_tinted(p[0], p[5] if p.size() > 5 else Kit.NATURAL):
			var mesh: Mesh = mm[0]
			var full: Transform3D = xf * mm[1]
			for s in mesh.get_surface_count():
				var mat := mesh.surface_get_material(s)
				var key := mat.resource_name if mat else "none"
				if not tools.has(key):
					var st := SurfaceTool.new()
					st.begin(Mesh.PRIMITIVE_TRIANGLES)
					tools[key] = st
					mats[key] = mat
				(tools[key] as SurfaceTool).append_from(mesh, s, full)
	var _tp1 := Time.get_ticks_usec()
	var node := Node3D.new()
	node.name = "chunk_%d_%d" % [k.x, k.y]
	for key in tools:
		var st: SurfaceTool = tools[key]
		st.index()
		var mi := MeshInstance3D.new()
		mi.mesh = lod_mesh(st.commit_to_arrays())
		mi.material_override = mats[key]
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF if key.begins_with("MI_StreetDecals") else GeometryInstance3D.SHADOW_CASTING_SETTING_ON
		node.add_child(mi)
	if OS.get_environment("TURF_PROF") != "": print("CHUNK %s merge %dms lod %dms" % [k, (_tp1 - _tp0) / 1000, (Time.get_ticks_usec() - _tp1) / 1000])
	_finish_chunk.call_deferred(k, node)

## Each building gets its own facade paint (or stays bare brick): appended to every piece as p[5].
## Buildings are found through a 4 m grid of their footprints.
const PAINTS := ["#efe4cc", "#f4f1ea", "#a9c7a4", "#9fc3e6", "#f0cf6e", "#f2a68c", "#a8dcc8", "#c6b3dd", "#cfd3d8",
	"#5f8fb0", "#f0b8c4", "#f6d2a8", "#7fb3ad", "#e9e39d", "#7a9e7e", "#e07a5f"]
## Each district its own look: how often buildings are painted and in which colours, which bricks or
## concrete they're built of (wall variant, see Kit.WALL_ALT) and how worn they are.
const DISTRICTS := ["residential", "midtown", "downtown", "industrial"]
const DISTRICT_PAINT := {
	"residential": [75, PAINTS],
	"midtown": [55, ["#c96f4a", "#d9a05b", "#e8d8b8", "#8a9a5b", "#b5523b", "#f0e0c0", "#6d8a96", "#a3796b", "#cf8f6a", "#e6c48f"]],
	"downtown": [45, ["#f2f2f0", "#d7dbe0", "#9aa5b1", "#3e4a59", "#2b2f36", "#c9c2b6", "#7c8b99", "#e4e0d8"]],
	"industrial": [60, ["#6f8f7a", "#5d7f9a", "#a0644a", "#b5b3a8", "#c9a24a", "#7d8f96", "#8f9c6a", "#9a5a3c"]],
}
## Cumulative odds (of 100) for wall variants 0 (kit) .. 3.
const DISTRICT_WALLS := {
	"residential": [50, 70, 70, 100], "midtown": [35, 70, 70, 100],
	"downtown": [20, 70, 70, 100], "industrial": [35, 35, 100, 100],
}
var _blook := []      # per building [district index, wall variant, worn 0..1]

func district_at(x: float, z: float) -> String:
	var sw: float = data.street.sw
	for bl in data.blocks:
		var r: Array = bl.rect
		if x >= r[0] - sw and x <= r[2] + sw and z >= r[1] - sw and z <= r[3] + sw: return str(bl.get("district", ""))
	return ""

func _assign_paint(pieces: Array) -> void:
	var cell := 4.0
	var grid := {}
	var tint := []
	_blook.clear()
	for bi in data.buildings.size():
		var b: Dictionary = data.buildings[bi]
		# ids differ only in their last characters, so their string hashes barely differ in the high bits:
		# a generator seeded with it spreads the choices properly
		var rg := RandomNumberGenerator.new()
		rg.seed = hash(str(b.id)) * 2654435761 + 97
		var bx := building_xform(b)
		var dist := district_at(bx.origin.x, bx.origin.z)
		var dp: Array = DISTRICT_PAINT.get(dist, DISTRICT_PAINT.residential)
		var c := Kit.NATURAL
		if rg.randi() % 100 < int(dp[0]):
			var pal: Array = dp[1]
			c = Color.html(pal[rg.randi() % pal.size()]).srgb_to_linear()
			c.a = 0.92
		else:
			rg.randi()
		tint.append(c)
		var odds: Array = DISTRICT_WALLS.get(dist, DISTRICT_WALLS.residential)
		var roll := rg.randi() % 100
		var variant := 0
		while variant < 3 and roll >= int(odds[variant]): variant += 1
		_blook.append([maxi(DISTRICTS.find(dist), 0), variant, rg.randf()])
		var xf := building_xform(b)
		var mn := Vector2(INF, INF)
		var mx := Vector2(-INF, -INF)
		for corner in [Vector3(-b.w / 2.0, 0, -b.d / 2.0), Vector3(b.w / 2.0, 0, -b.d / 2.0), Vector3(-b.w / 2.0, 0, b.d / 2.0), Vector3(b.w / 2.0, 0, b.d / 2.0)]:
			var wpt: Vector3 = xf * corner
			mn = mn.min(Vector2(wpt.x, wpt.z))
			mx = mx.max(Vector2(wpt.x, wpt.z))
		for gx in range(floori(mn.x / cell), floori(mx.x / cell) + 1):
			for gz in range(floori(mn.y / cell), floori(mx.y / cell) + 1):
				grid[Vector2i(gx, gz)] = bi
	for p in pieces:
		var k := Vector2i(floori(float(p[1]) / cell), floori(float(p[3]) / cell))
		var bi: int = grid.get(k, -1)
		if bi < 0:
			for o in [Vector2i(1, 0), Vector2i(-1, 0), Vector2i(0, 1), Vector2i(0, -1)]:
				bi = grid.get(k + o, -1)
				if bi >= 0: break
		p.append(tint[bi] if bi >= 0 else Kit.NATURAL)
	if OS.get_environment("TURF_PROF") != "":
		var painted := 0
		for p in pieces: if (p[5] as Color).a > 0.0: painted += 1
		print("PAINT buildings=%d pieces=%d painted=%d grid=%d" % [data.buildings.size(), pieces.size(), painted, grid.size()])
		var per := {}
		for lk in _blook:
			var k2 := "%s v%d" % [DISTRICTS[lk[0]], lk[1]]
			per[k2] = int(per.get(k2, 0)) + 1
		print("LOOKS ", per)

## 1 texel per metre: per building district, wall variant and wear, for the facade shader.
func _build_city_map() -> void:
	var o := Vector2(data.origin[0], data.origin[1])
	var w := int(data.size[0])
	var h := int(data.size[1])
	var img := Image.create(w, h, false, Image.FORMAT_RGBA8)
	img.fill(Color(0, 0, 0, 0))
	for bi in data.buildings.size():
		var b: Dictionary = data.buildings[bi]
		var xf := building_xform(b)
		var mn := Vector2(INF, INF)
		var mx := Vector2(-INF, -INF)
		for corner in [Vector3(-b.w / 2.0, 0, -b.d / 2.0), Vector3(b.w / 2.0, 0, b.d / 2.0)]:
			var wp: Vector3 = xf * corner
			mn = mn.min(Vector2(wp.x, wp.z))
			mx = mx.max(Vector2(wp.x, wp.z))
		var lk: Array = _blook[bi]
		var r := Rect2i(Vector2i((mn - o).round()), Vector2i((mx - mn).round()))
		img.fill_rect(r.intersection(Rect2i(0, 0, w, h)), Color8(int(lk[0]) * 85, int(lk[1]) * 85, int(float(lk[2]) * 255.0), 255))
	Kit.set_city_map(ImageTexture.create_from_image(img), Vector4(o.x, o.y, w, h))

## Simplified versions of a merged chunk surface (meshoptimizer via ImporterMesh): the GPU draws
## fewer triangles for streets further away. Runs on the worker thread with the merge, so it only takes
## plain arrays (SurfaceTool.commit_to_arrays): reading an ArrayMesh back from a worker is a synchronous
## RenderingServer call that waits for the main thread, and froze the game when the main thread was
## itself waiting on a worker (entering buildings, loading).
static func lod_mesh(arr: Array) -> Mesh:
	var idx = arr[Mesh.ARRAY_INDEX]
	var clean := []
	clean.resize(Mesh.ARRAY_MAX)
	for a in [Mesh.ARRAY_VERTEX, Mesh.ARRAY_NORMAL, Mesh.ARRAY_TANGENT, Mesh.ARRAY_COLOR, Mesh.ARRAY_TEX_UV, Mesh.ARRAY_TEX_UV2, Mesh.ARRAY_INDEX]:
		if arr[a] != null and arr[a].size() > 0: clean[a] = arr[a]
	if idx == null or (idx as PackedInt32Array).size() < 1500:
		var am := ArrayMesh.new()
		am.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, clean)
		return am
	var im := ImporterMesh.new()
	im.add_surface(Mesh.PRIMITIVE_TRIANGLES, clean)
	im.generate_lods(60.0, 25.0, [])
	var out := im.get_mesh()
	if out and out.get_surface_count() > 0: return out
	var am2 := ArrayMesh.new()
	am2.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, clean)
	return am2

func _finish_chunk(k: Vector2i, node: Node3D) -> void:
	if _jobs.has(k):
		WorkerThreadPool.wait_for_task_completion(_jobs[k])
		_jobs.erase(k)
	if _near.has(k) and _near[k] != null:
		node.free()
		return
	add_child(node)
	_near[k] = node
	if _far.has(k): _far[k].visible = false
	if _cull_r > 0.0:
		var c := (Vector2(k) + Vector2(0.5, 0.5)) * CHUNK
		if c.distance_to(Vector2(focus.x, focus.z)) >= _cull_r + CHUNK * 0.71:
			node.visible = false
			if _far.has(k): _far[k].visible = true
	ready_chunks += 1
	chunk_built.emit(k)

# --- ground -------------------------------------------------------------------------------------------
func tex_mat(base: String, scale: float, rough := 0.9) -> StandardMaterial3D:
	var key := base + str(scale)
	if _mat_cache.has(key): return _mat_cache[key]
	var m := StandardMaterial3D.new()
	var dir := "res://assets/city_extra/" if base.begins_with("G_") else "res://assets/city/"
	m.albedo_texture = load(dir + "%s_BaseColor.png" % base)
	if ResourceLoader.exists(dir + "%s_Normal.png" % base):
		m.normal_enabled = true
		m.normal_texture = load(dir + "%s_Normal.png" % base)
	m.uv1_triplanar = true
	m.uv1_world_triplanar = true
	m.uv1_scale = Vector3.ONE / scale
	m.roughness = rough
	if base == "G_Cracked": m.albedo_color = Color(0.7, 0.68, 0.64)       # the scan is bright and bluish
	elif base == "G_Granite": m.albedo_color = Color(0.9, 0.9, 0.88)
	_mat_cache[key] = m
	return m

func _build_ground() -> void:
	var sz: Array = data.size
	var asphalt := MeshInstance3D.new()
	var pm := PlaneMesh.new()
	pm.size = Vector2(sz[0] + 400, sz[1] + 400)
	asphalt.mesh = pm
	asphalt.position.y = -0.16
	asphalt.material_override = tex_mat("T_Concrete_Asphalt", 6.0, 0.95) if ResourceLoader.exists("res://assets/city/T_Concrete_Asphalt_BaseColor.png") else null
	asphalt.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(asphalt)
	# sidewalk slabs, one merged mesh per district: concrete in the rows, herringbone in midtown, granite
	# downtown, cracked concrete in the docks
	var sw: float = data.street.sw
	var looks := {"residential": ["T_Concrete", 3.0, 0.9], "midtown": ["G_Herring", 2.2, 0.85],
		"downtown": ["G_Granite", 3.2, 0.75], "industrial": ["G_Cracked", 3.5, 0.95]}
	var tools := {}
	for bl in data.blocks:
		var dist := str(bl.get("district", ""))
		if not looks.has(dist): dist = "residential"
		if not tools.has(dist):
			tools[dist] = SurfaceTool.new()
			(tools[dist] as SurfaceTool).begin(Mesh.PRIMITIVE_TRIANGLES)
		var r: Array = bl.rect
		var bm := BoxMesh.new()
		var w: float = r[2] - r[0] + 2 * sw
		var d: float = r[3] - r[1] + 2 * sw
		bm.size = Vector3(w, 0.16, d)
		(tools[dist] as SurfaceTool).append_from(bm, 0, Transform3D(Basis(), Vector3((r[0] + r[2]) / 2.0, -0.08, (r[1] + r[3]) / 2.0)))
	for dist in tools:
		var lk: Array = looks[dist]
		var slabs := MeshInstance3D.new()
		slabs.name = "Slabs_" + str(dist)
		slabs.mesh = (tools[dist] as SurfaceTool).commit()
		var exists: bool = ResourceLoader.exists(("res://assets/city_extra/%s_BaseColor.png" if str(lk[0]).begins_with("G_") else "res://assets/city/%s_BaseColor.png") % lk[0])
		slabs.material_override = tex_mat(lk[0], lk[1], lk[2]) if exists else tex_mat("T_Concrete", 3.0)
		slabs.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		add_child(slabs)

func _build_colliders() -> void:
	var body := StaticBody3D.new()
	body.name = "CityCollision"
	add_child(body)
	var ground := CollisionShape3D.new()
	var wb := WorldBoundaryShape3D.new()
	ground.shape = wb
	ground.position.y = -0.16
	body.add_child(ground)
	var sw: float = data.street.sw
	for bl in data.blocks:
		var r: Array = bl.rect
		var cs := CollisionShape3D.new()
		var bs := BoxShape3D.new()
		bs.size = Vector3(r[2] - r[0] + 2 * sw, 0.16, r[3] - r[1] + 2 * sw)
		cs.shape = bs
		cs.position = Vector3((r[0] + r[2]) / 2.0, -0.08, (r[1] + r[3]) / 2.0)
		body.add_child(cs)
		# the kerb is 16 cm: too high for a capsule to walk up, so an invisible gentle slope runs along each edge
		var x0: float = float(r[0]) - sw
		var x1: float = float(r[2]) + sw
		var z0: float = float(r[1]) - sw
		var z1: float = float(r[3]) + sw
		for side in [[Vector3((x0 + x1) / 2.0, 0, z0), Vector3(0, 0, 1), x1 - x0], [Vector3((x0 + x1) / 2.0, 0, z1), Vector3(0, 0, -1), x1 - x0],
				[Vector3(x0, 0, (z0 + z1) / 2.0), Vector3(1, 0, 0), z1 - z0], [Vector3(x1, 0, (z0 + z1) / 2.0), Vector3(-1, 0, 0), z1 - z0]]:
			body.add_child(_kerb_ramp(side[0], side[1], float(side[2])))
	for b in data.buildings:
		var xf := building_xform(b)
		for c in b.col:
			var cs := CollisionShape3D.new()
			var bs := BoxShape3D.new()
			bs.size = Vector3(c[3], c[4], c[5])
			cs.shape = bs
			cs.transform = xf * Transform3D(Basis(), Vector3(c[0], c[1], c[2]))
			body.add_child(cs)

const KERB_RUN := 0.5
const KERB_H := 0.16
## A thin tilted box from the road (KERB_RUN out from the edge) up to the sidewalk edge; inward points at the slab.
func _kerb_ramp(edge: Vector3, inward: Vector3, length: float) -> CollisionShape3D:
	var ang := atan2(KERB_H, KERB_RUN)
	var t := 0.06
	var basis := Basis(Vector3.UP, atan2(inward.x, inward.z)) * Basis(Vector3.RIGHT, -ang)
	var mid := edge - inward * (KERB_RUN / 2.0) + Vector3(0, -KERB_H / 2.0, 0)
	var cs := CollisionShape3D.new()
	var bs := BoxShape3D.new()
	bs.size = Vector3(length, t, sqrt(KERB_RUN * KERB_RUN + KERB_H * KERB_H))
	cs.shape = bs
	cs.transform = Transform3D(basis, mid - basis.y * (t / 2.0))
	return cs

func building_xform(b: Dictionary) -> Transform3D:
	return Transform3D(Basis(Vector3.UP, deg_to_rad(b.rot)), Vector3(b.x, 0, b.z))

func _build_far() -> void:
	var styles := {"brick_red": "T_RedBrick", "brick_pale": "T_Trim", "trim": "T_Trim", "metal": "T_MetalConcrete"}
	var per_chunk := {}
	for b in data.buildings:
		var k := Vector2i(floori(b.x / CHUNK), floori(b.z / CHUNK))
		if not per_chunk.has(k): per_chunk[k] = {}
		var sk: String = styles.get(b.style, "T_Trim")
		if not per_chunk[k].has(sk): per_chunk[k][sk] = []
		per_chunk[k][sk].append(b)
	for k in per_chunk:
		var node := Node3D.new()
		for sk in per_chunk[k]:
			var st := SurfaceTool.new()
			st.begin(Mesh.PRIMITIVE_TRIANGLES)
			for b in per_chunk[k][sk]:
				var bm := BoxMesh.new()
				var h: float = b.floors * 3.0
				bm.size = Vector3(b.w, h, b.d)
				st.append_from(bm, 0, building_xform(b) * Transform3D(Basis(), Vector3(0, h / 2.0, 0)))
			var mi := MeshInstance3D.new()
			mi.mesh = st.commit()
			mi.material_override = tex_mat(sk, 4.0)
			node.add_child(mi)
		add_child(node)
		_far[k] = node

# --- street furniture and night lights ------------------------------------------------------------------
## Street bins can be searched (index = order among the city's bins, as on the server).
func _bin_use(f: Array, i: int) -> void:
	var sb := StaticBody3D.new()
	sb.collision_layer = 2
	sb.collision_mask = 0
	var cs := CollisionShape3D.new()
	var bs := BoxShape3D.new()
	bs.size = Vector3(0.75, 1.15, 0.75)
	cs.shape = bs
	sb.add_child(cs)
	sb.position = Vector3(f[1], 0.57, f[2])
	add_child(sb)
	var idx := i
	Usable.attach(sb, "Search the bin", "Scrap, cans, sometimes more", func(): Game.world.player.search({"bin": idx}, "bin"), "trash-can")
var lamps: PackedVector3Array = []
var _lamp_lights: Array[OmniLight3D] = []
var _lamp_mats: Array[StandardMaterial3D] = []
var night := 0.0

## Same order as the server's list (tools/server_extra.py): searchable furniture inside units.
const SEARCHABLE := ["closet", "nightstand", "desk", "crates", "trash_can", "workbench", "bookshelf"]
var container_index := {}

func _index_containers() -> void:
	var k := 0
	for b in data.buildings:
		for li in b.levels.size():
			var lv: Dictionary = b.levels[li]
			for pi in lv.get("props", []).size():
				var p: Dictionary = lv.props[pi]
				if p.m in SEARCHABLE and str(p.get("u", "")) != "":
					container_index["%s:%d:%d" % [b.id, li, pi]] = k
					k += 1

## Street trees and bushes (Quaternius Stylized Nature MegaKit, CC0) along the kerbs, between the lamps,
## one MultiMesh per tree model surface. Denser in the residential districts.
const TREES := ["CommonTree_3", "CommonTree_4", "CommonTree_5"]
const BUSHES := ["Bush_Common", "Bush_Common_Flowers"]
func _build_trees() -> void:
	var taken := []
	for f in data.get("furniture", []): taken.append(Vector2(f[1], f[2]))
	var spots := {}      # model -> Array of Transform3D
	var rng := RandomNumberGenerator.new()
	rng.seed = 4242
	var body: StaticBody3D = get_node("CityCollision")
	for bl in data.blocks:
		var r: Array = bl.rect
		var dist: String = str(bl.get("district", ""))
		if dist == "industrial": continue          # the docks: no street trees
		var step := 34.0 if dist == "downtown" else 18.0 if dist == "residential" else 26.0
		var kerb := 3.0 - 0.95
		var sides := [[Vector2(r[0], r[1] - kerb), Vector2(1, 0), r[2] - r[0]], [Vector2(r[0], r[3] + kerb), Vector2(1, 0), r[2] - r[0]],
			[Vector2(r[0] - kerb, r[1]), Vector2(0, 1), r[3] - r[1]], [Vector2(r[2] + kerb, r[1]), Vector2(0, 1), r[3] - r[1]]]
		for sd in sides:
			var t := 9.0 + rng.randf() * 4.0
			while t < float(sd[2]) - 6.0:
				var p: Vector2 = sd[0] + sd[1] * t
				t += step + rng.randf() * 4.0
				var clear := true
				for q in taken:
					if (q as Vector2).distance_squared_to(p) < 4.0:
						clear = false
						break
				if not clear: continue
				taken.append(p)
				var bush := dist == "downtown" or rng.randf() < 0.18
				var model: String = BUSHES[rng.randi() % 2] if bush else TREES[rng.randi() % TREES.size()]
				var s := rng.randf_range(0.8, 1.05) if not bush else rng.randf_range(0.7, 0.95)
				var key := "%s|%d|%d" % [model, floori(p.x / CHUNK), floori(p.y / CHUNK)]
				if not spots.has(key): spots[key] = []
				spots[key].append(Transform3D(Basis(Vector3.UP, rng.randf() * TAU).scaled(Vector3.ONE * s), Vector3(p.x, 0, p.y)))
				if not bush:
					var cs := CollisionShape3D.new()
					var cy := CylinderShape3D.new()
					cy.radius = 0.28
					cy.height = 3.0
					cs.shape = cy
					cs.position = Vector3(p.x, 1.5, p.y)
					body.add_child(cs)
	# one MultiMesh per model surface per city chunk: hidden past ~110 m and simplified with distance
	var parts := {}
	for key in spots:
		var model: String = key.split("|")[0]
		if not parts.has(model):
			var path := "res://assets/nature/%s.gltf" % model
			parts[model] = []
			if not ResourceLoader.exists(path): continue
			var inst: Node3D = (load(path) as PackedScene).instantiate()
			for mi in inst.find_children("*", "MeshInstance3D", true, false):
				parts[model].append([(mi as MeshInstance3D).mesh, (mi as MeshInstance3D).transform])
			inst.free()
		for pr in parts[model]:
			var mm := MultiMesh.new()
			mm.transform_format = MultiMesh.TRANSFORM_3D
			mm.mesh = pr[0]
			mm.instance_count = spots[key].size()
			for i in spots[key].size():
				mm.set_instance_transform(i, spots[key][i] * pr[1])
			var mmi := MultiMeshInstance3D.new()
			mmi.multimesh = mm
			mmi.visibility_range_end = 110.0
			mmi.visibility_range_end_margin = 10.0
			mmi.visibility_range_fade_mode = GeometryInstance3D.VISIBILITY_RANGE_FADE_DISABLED
			add_child(mmi)
			dress_add(Vector2i(int(key.split("|")[1]), int(key.split("|")[2])), mmi)

## Shop signs over the entrances: the name in a bright, glowing colour per kind of shop on a dark board.
const SIGN_COL := {"market": Color(0.3, 1.0, 0.55), "lockup": Color(1.0, 0.75, 0.3), "hardware": Color(1.0, 0.55, 0.2),
	"bank": Color(0.4, 0.75, 1.0), "clothing": Color(1.0, 0.4, 0.75), "casino": Color(1.0, 0.25, 0.3), "police": Color(0.35, 0.6, 1.0),
	"electronics": Color(0.3, 0.95, 1.0), "pawn": Color(1.0, 0.85, 0.25), "food": Color(1.0, 0.45, 0.25), "hospital": Color(0.95, 0.95, 1.0),
	"jobs": Color(0.6, 1.0, 0.4), "growshop": Color(0.45, 1.0, 0.35), "bar": Color(1.0, 0.6, 0.2), "cars": Color(1.0, 0.3, 0.3)}
func _build_signs() -> void:
	var board_mat := StandardMaterial3D.new()
	board_mat.albedo_color = Color(0.05, 0.055, 0.065)
	board_mat.roughness = 0.5
	board_mat.metallic = 0.4
	var neon := {}
	UIKit.fonts()
	var font: Font = UIKit.f_head
	for b in data.buildings:
		var shop := str(b.get("extra", {}).get("shop", ""))
		if shop == "": continue
		var xf := building_xform(b)
		var dx := 0.0
		if b.doors.size() > 0: dx = float(b.doors[0].p[0])
		var n := Node3D.new()
		n.transform = xf * Transform3D(Basis(), Vector3(dx, 3.6, float(b.d) / 2.0 + 0.14))
		add_child(n)
		var name := str(b.get("name", shop)).to_upper()
		var c: Color = SIGN_COL.get(shop, Color(1, 0.8, 0.4))
		var px := 0.0046
		var fs := 128
		var tw := font.get_string_size(name, HORIZONTAL_ALIGNMENT_LEFT, -1, fs).x * px
		var w := clampf(tw + 1.0, 2.6, float(b.w) - 0.8)
		if tw > w - 0.5: px *= (w - 0.5) / tw
		var board := MeshInstance3D.new()
		var bm := BoxMesh.new()
		bm.size = Vector3(w, 1.05, 0.14)
		board.mesh = bm
		board.material_override = board_mat
		n.add_child(board)
		# neon tubes along the top and bottom edges: the shop's colour, glowing at night
		if not neon.has(shop):
			var nm := StandardMaterial3D.new()
			nm.albedo_color = c
			nm.emission_enabled = true
			nm.emission = c
			nm.emission_energy_multiplier = 2.4
			neon[shop] = nm
		for y in [0.47, -0.47]:
			var tube := MeshInstance3D.new()
			var tm := BoxMesh.new()
			tm.size = Vector3(w - 0.16, 0.05, 0.04)
			tube.mesh = tm
			tube.material_override = neon[shop]
			tube.position = Vector3(0, y, 0.085)
			tube.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			n.add_child(tube)
		var l := Label3D.new()
		l.text = name
		l.font = font
		l.font_size = fs
		l.pixel_size = px
		l.position = Vector3(0, -0.02, 0.08)
		l.modulate = c
		l.outline_size = 14
		l.outline_modulate = Color(c.r * 0.25, c.g * 0.25, c.b * 0.25)
		l.shaded = false
		l.double_sided = false
		l.autowrap_mode = TextServer.AUTOWRAP_OFF
		l.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
		l.visibility_range_end = 130.0
		n.add_child(l)

func _build_furniture() -> void:
	_build_signs()
	_build_trees()
	StreetDress.build(self, data, _walls)
	FacadeDress.build(self, data, _facade)
	_index_containers()
	var by := {}
	for f in data.get("furniture", []):
		if not by.has(f[0]): by[f[0]] = []
		by[f[0]].append(f)
	var body: StaticBody3D = get_node("CityCollision")
	for model in by:
		var inst := Props.instance(model)
		for mi in inst.find_children("*", "MeshInstance3D", true, false):
			var mesh: Mesh = (mi as MeshInstance3D).mesh
			var local: Transform3D = (mi as MeshInstance3D).transform
			var mm := MultiMesh.new()
			mm.transform_format = MultiMesh.TRANSFORM_3D
			mm.mesh = mesh
			mm.instance_count = by[model].size()
			for i in by[model].size():
				var f: Array = by[model][i]
				mm.set_instance_transform(i, Transform3D(Basis(Vector3.UP, deg_to_rad(f[3])), Vector3(f[1], 0, f[2])) * local)
			var mmi := MultiMeshInstance3D.new()
			mmi.multimesh = mm
			mmi.visibility_range_end = 220.0
			if (mi as MeshInstance3D).material_override: mmi.material_override = (mi as MeshInstance3D).material_override
			add_child(mmi)
			if model.begins_with("street_lamp"):
				for si in mesh.get_surface_count():
					var m := mesh.surface_get_material(si)
					if m is StandardMaterial3D and (m as StandardMaterial3D).emission_enabled: _lamp_mats.append(m)
		inst.free()
		var bins_seen := 0
		for f in by[model]:
			var cs := CollisionShape3D.new()
			if model.begins_with("street_lamp"):
				var cy := CylinderShape3D.new()
				cy.radius = 0.14
				cy.height = 5.0
				cs.shape = cy
				cs.position = Vector3(f[1], 2.5, f[2])
				lamps.append(Vector3(f[1], 0, f[2]))
			else:
				var bs := BoxShape3D.new()
				bs.size = Vector3(1.0, 0.9, 0.6) if model == "bench" else Vector3(0.6, 1.0, 0.6)
				cs.shape = bs
				cs.position = Vector3(f[1], bs.size.y / 2.0, f[2])
				cs.rotation.y = deg_to_rad(f[3])
			body.add_child(cs)
			if model == "street_bin": _bin_use(f, bins_seen)
			if model == "street_bin": bins_seen += 1
	for i in 10:
		var l := OmniLight3D.new()
		l.light_color = Color(1.0, 0.78, 0.5)
		l.omni_range = 11.0
		l.omni_attenuation = 1.3
		l.light_energy = 0.0
		l.shadow_enabled = false
		l.visible = false
		add_child(l)
		_lamp_lights.append(l)

## Called by the world with the night factor (0 day .. 1 night): lights the lamps nearest the camera.
func update_lamps(cam_pos: Vector3, n: float) -> void:
	night = n
	for m in _lamp_mats: m.emission_energy_multiplier = lerpf(0.0, 4.0, n)
	if n <= 0.02:
		for l in _lamp_lights: l.visible = false
		return
	var near := []
	for p in lamps:
		var d := Vector2(p.x - cam_pos.x, p.z - cam_pos.z).length_squared()
		if d < 4900.0: near.append([d, p])
	near.sort_custom(func(a, b): return a[0] < b[0])
	var cap := clampi([0, 3, 6, 10, 4][clampi(int(Game.settings.get("quality", 1)), 0, 4)], 0, _lamp_lights.size())
	for i in _lamp_lights.size():
		var l := _lamp_lights[i]
		if i < near.size() and i < cap:
			l.visible = true
			l.position = near[i][1] + Vector3(0, 5.0, 0)
			l.light_energy = 2.2 * n
		else:
			l.visible = false

# --- queries ------------------------------------------------------------------------------------------
## Building whose footprint contains the world point (or null).
func building_at(p: Vector3, margin := 0.0) -> Variant:
	for b in data.buildings:
		var local: Vector3 = building_xform(b).affine_inverse() * p
		if absf(local.x) <= b.w / 2.0 + margin and absf(local.z) <= b.d / 2.0 + margin:
			return b
	return null
