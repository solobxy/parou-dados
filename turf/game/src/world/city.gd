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

signal chunk_built(key: Vector2i)

func load_city() -> void:
	data = JSON.parse_string(FileAccess.get_file_as_string("res://data/city.json"))
	for b in data.buildings: buildings[b.id] = b
	for u in data.units: units[u.id] = u
	var pieces: Array = JSON.parse_string(FileAccess.get_file_as_string("res://data/city_pieces.json")).pieces
	var names := {}
	for p in pieces:
		var k := Vector2i(floori(p[1] / CHUNK), floori(p[3] / CHUNK))
		if not _chunk_pieces.has(k): _chunk_pieces[k] = []
		_chunk_pieces[k].append(p)
		names[p[0]] = true
	for n in names: Kit.cpu_piece(n)      # load meshes (and their CPU copies) on the main thread once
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
func set_indoor_cull(pos: Vector3, radius: float) -> void:
	_cull_r = radius
	var f2 := Vector2(pos.x, pos.z)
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
		for mm in Kit.cpu_piece(p[0]):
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
		mi.mesh = _with_lods(st.commit())
		mi.material_override = mats[key]
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF if key.begins_with("MI_StreetDecals") else GeometryInstance3D.SHADOW_CASTING_SETTING_ON
		node.add_child(mi)
	if OS.get_environment("TURF_PROF") != "": print("CHUNK %s merge %dms lod %dms" % [k, (_tp1 - _tp0) / 1000, (Time.get_ticks_usec() - _tp1) / 1000])
	_finish_chunk.call_deferred(k, node)

## Simplified versions of a merged chunk surface (meshoptimizer via ImporterMesh): the GPU draws
## fewer triangles for streets further away. Runs on the worker thread with the merge.
static func _with_lods(am: ArrayMesh) -> Mesh:
	if am.get_surface_count() == 0 or am.surface_get_array_index_len(0) < 1500: return am
	var arr := am.surface_get_arrays(0)
	var clean := []
	clean.resize(Mesh.ARRAY_MAX)
	for a in [Mesh.ARRAY_VERTEX, Mesh.ARRAY_NORMAL, Mesh.ARRAY_TANGENT, Mesh.ARRAY_COLOR, Mesh.ARRAY_TEX_UV, Mesh.ARRAY_TEX_UV2, Mesh.ARRAY_INDEX]:
		clean[a] = arr[a]
	var im := ImporterMesh.new()
	im.add_surface(Mesh.PRIMITIVE_TRIANGLES, clean)
	im.generate_lods(60.0, 25.0, [])
	var out := im.get_mesh()
	return out if out and out.get_surface_count() > 0 else am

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
	m.albedo_texture = load("res://assets/city/%s_BaseColor.png" % base)
	if ResourceLoader.exists("res://assets/city/%s_Normal.png" % base):
		m.normal_enabled = true
		m.normal_texture = load("res://assets/city/%s_Normal.png" % base)
	m.uv1_triplanar = true
	m.uv1_world_triplanar = true
	m.uv1_scale = Vector3.ONE / scale
	m.roughness = rough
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
	# sidewalk slabs, one merged mesh
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var sw: float = data.street.sw
	for bl in data.blocks:
		var r: Array = bl.rect
		var bm := BoxMesh.new()
		var w: float = r[2] - r[0] + 2 * sw
		var d: float = r[3] - r[1] + 2 * sw
		bm.size = Vector3(w, 0.16, d)
		st.append_from(bm, 0, Transform3D(Basis(), Vector3((r[0] + r[2]) / 2.0, -0.08, (r[1] + r[3]) / 2.0)))
	var slabs := MeshInstance3D.new()
	slabs.mesh = st.commit()
	slabs.material_override = tex_mat("T_Concrete", 3.0)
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
	for b in data.buildings:
		var xf := building_xform(b)
		for c in b.col:
			var cs := CollisionShape3D.new()
			var bs := BoxShape3D.new()
			bs.size = Vector3(c[3], c[4], c[5])
			cs.shape = bs
			cs.transform = xf * Transform3D(Basis(), Vector3(c[0], c[1], c[2]))
			body.add_child(cs)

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

func _build_furniture() -> void:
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
