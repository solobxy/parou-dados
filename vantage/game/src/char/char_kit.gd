class_name CharKit
extends RefCounted
## Character kit (Quaternius Universal Base Characters + clothing built by tools/char_build.py).
## A look is a Dictionary: {b: "m"|"f", sk: tone index, hr: hair id, hc: hair colour id, bd: beard 0/1,
##   w: {slot: [item, paint]}}. Every character is ONE skinned mesh with ONE shared material per body type:
## colours, patterns and fabric are baked into vertex attributes (see assets/chars2/char.gdshader).

const SLOTS := ["top", "legs", "feet", "head", "face", "neck", "hands"]
const SLOT_BASE := 4   # shader slot of the first clothing slot
const ZONES := ["head", "neck", "chest", "belly", "waist", "hips", "uarm_a", "uarm_b", "farm_a", "farm_b",
	"hand", "thigh_a", "thigh_b", "calf_a", "calf_b", "foot"]
const HAIR_TEX2 := ["long", "buns"]   # hairstyles painted with hair texture 2
const SCALE := 0.9875                 # male head bone at 1.58 m, female naturally a bit shorter

static var _cat := {}
static var _kit := {}
static var _tpl := {}
static var _mat := {}
static var _cache := {}
static var _cache_order: Array[String] = []
static var _pending := {}          # key -> Array of callbacks waiting for a mesh built on a worker thread
static var _warm := false

## Loads both bodies and every part's arrays (main thread, behind the loading screen) so later builds can run
## on worker threads that only read these caches. Yields so the loading screen keeps animating.
static func warm(tree: SceneTree = null) -> void:
	if _warm: return
	for sex in ["m", "f"]:
		var t := _template(sex)
		material(sex)
		for part in t.meshes.keys():
			_arrays(sex, part)
			if tree: await tree.process_frame
	_warm = true

## Quitting: lets builds in flight end (their results are dropped).
static func finish() -> void:
	for k in _tasks: WorkerThreadPool.wait_for_task_completion(_tasks[k])
	_tasks.clear()
	_pending.clear()

static func is_cached(look_in, crew_col := Color(0.85, 0.2, 0.2), lod := true) -> bool:
	return _cache.has(key_of(normalize(look_in), crew_col, lod))

## Like build(), but off the main thread: cb(mesh) runs on the main thread when it is ready (at once if cached).
static func build_async(look_in, crew_col: Color, lod: bool, cb: Callable) -> void:
	var look := normalize(look_in)
	var key := key_of(look, crew_col, lod)
	if _cache.has(key) or not _warm:
		cb.call(build(look, crew_col, lod))
		return
	# the callback is bound to its avatar: when it's freed before the mesh is ready, the result is just cached
	if _pending.has(key):
		_pending[key].append(cb)
		return
	_pending[key] = [cb]
	_tasks[key] = WorkerThreadPool.add_task(func():
		var mesh := _make(look, crew_col, lod)
		_done.call_deferred(key, mesh))

## Task ids of builds in flight. Every WorkerThreadPool task has to be waited on once, or the pool
## keeps it and the engine crashed on exit.
static var _tasks := {}

static func _done(key: String, mesh: ArrayMesh) -> void:
	if _tasks.has(key):
		WorkerThreadPool.wait_for_task_completion(_tasks[key])
		_tasks.erase(key)
	_store(key, mesh)
	var cbs: Array = _pending.get(key, [])
	_pending.erase(key)
	for cb in cbs:
		# the avatar that asked may be gone by now (a pedestrian recycled, a player left)
		var oid: int = (cb as Callable).get_object_id()
		if oid != 0 and not is_instance_id_valid(oid): continue
		cb.call(mesh)

static func _store(key: String, mesh: ArrayMesh) -> void:
	if not _cache.has(key): _cache_order.append(key)
	_cache[key] = mesh
	while _cache_order.size() > 32:
		_cache.erase(_cache_order.pop_front())

static func cat() -> Dictionary:
	if _cat.is_empty():
		var j = JSON.parse_string(FileAccess.get_file_as_string("res://data/charkit.json"))
		_cat = j if j is Dictionary else {}
		var k = JSON.parse_string(FileAccess.get_file_as_string("res://assets/chars/kit.json"))
		_kit = k if k is Dictionary else {}
	return _cat

static func wear() -> Dictionary: return cat().get("wear", {})
static func paints() -> Dictionary: return cat().get("paints", {})
static func hairs() -> Dictionary: return cat().get("hair", {})
static func hair_colors() -> Dictionary: return cat().get("hair_colors", {})
static func skin_tones() -> Array: return cat().get("skin_tones", ["#c08460"])

static func default_look(sex := "m") -> Dictionary:
	return {"v": 2, "b": sex, "sk": 3, "hr": "buzz" if sex == "m" else "long", "hc": "darkbrown", "bd": 0,
		"w": {"top": ["tee", "white"], "legs": ["jeans", "denim"], "feet": ["sneakers", "white"]}}

## Old looks were a Kenney skin name; NPCs still pass one. Turn either into a full look.
static func normalize(look) -> Dictionary:
	if look is Dictionary and look.has("b") and look.has("w"):
		return look
	var skin := ""
	if look is Dictionary: skin = str(look.get("skin", ""))
	elif look is String: skin = look
	return from_skin(skin)

## Deterministic look for a legacy skin name (NPCs, old saves): same name -> same person.
static func from_skin(skin: String) -> Dictionary:
	var h := absi(hash(skin if skin != "" else "humanMaleA"))
	var female := skin.contains("Female")
	var l := default_look("f" if female else "m")
	l.sk = h % skin_tones().size()
	var hm := ["buzz", "parted", "buzz", ""] if not female else ["long", "buzz_f", "buns", "long"]
	l.hr = hm[(h >> 3) % hm.size()]
	var hcs := ["black", "darkbrown", "brown", "lightbrown", "blonde", "ginger"]
	l.hc = hcs[(h >> 5) % hcs.size()]
	l.bd = 1 if not female and (h >> 7) % 3 == 0 else 0
	var tops := ["tee", "hoodie", "longsleeve", "bomber", "tee", "muscle", "vest"]
	var legs := ["jeans", "joggers", "cargo", "jeans", "shorts"]
	var feet := ["sneakers", "hightops", "boots", "sneakers"]
	var cols := ["black", "white", "grey", "navy", "red", "olive", "beige", "charcoal", "maroon", "forest", "sky"]
	l.w = {"top": [tops[(h >> 9) % tops.size()], cols[(h >> 12) % cols.size()]],
		"legs": [legs[(h >> 15) % legs.size()], ["denim", "black", "beige", "olive", "charcoal"][(h >> 18) % 5]],
		"feet": [feet[(h >> 20) % feet.size()], ["white", "black", "brown", "grey"][(h >> 22) % 4]]}
	if skin.begins_with("criminal"): l.w.top = ["hoodie_up", "black"]; l.w.head = null
	if (h >> 24) % 4 == 0: l.w["head"] = [["cap", "beanie"][(h >> 26) % 2], cols[(h >> 27) % cols.size()]]
	if skin.begins_with("zombie"): l.sk = 7; l.w.top = ["tee", "grey"]
	return l

# ---------------------------------------------------------------- templates

static func _template(sex: String) -> Dictionary:
	if _tpl.has(sex): return _tpl[sex]
	cat()
	var full: Node = (load("res://assets/chars/%s.glb" % sex) as PackedScene).instantiate()
	var skel: Skeleton3D = full.find_child("GeneralSkeleton", true, false)
	var meshes := {}
	var skin: Skin = null
	var bind := {}
	for c in skel.get_children():
		if c is MeshInstance3D:
			var mi := c as MeshInstance3D
			if skin == null and mi.name == "body":
				skin = mi.skin
			meshes[str(mi.name)] = {"mesh": mi.mesh, "skin": mi.skin}
	for i in skin.get_bind_count():
		bind[str(skin.get_bind_name(i))] = i
	# light skeleton-only scene for each avatar
	for c in skel.get_children():
		if c is MeshInstance3D:
			skel.remove_child(c)
			c.free()
	var ps := PackedScene.new()
	_own(full, full)
	ps.pack(full)
	full.free()
	var t := {"scene": ps, "meshes": meshes, "skin": skin, "bind": bind, "arrays": {}}
	_tpl[sex] = t
	return t

static func _own(n: Node, root: Node) -> void:
	for c in n.get_children():
		c.owner = root
		_own(c, root)

## Personagem com modelo próprio (agente com malha e texturas feitas à parte, ex.: "kovac"): usa o MESMO esqueleto do kit,
## por isso as animações, as mãos e as armas funcionam como nas outras. Devolve {mesh, skin, mat} ou {} se não existir.
static var _agent := {}
static func agent_model(mdl: String) -> Dictionary:
	if mdl == "": return {}
	if _agent.has(mdl): return _agent[mdl]
	var path := "res://assets/chars/%s.glb" % mdl
	var out := {}
	if ResourceLoader.exists(path):
		var n: Node = (load(path) as PackedScene).instantiate()
		var mi: MeshInstance3D = null
		for c in n.find_children("*", "MeshInstance3D", true, false):
			if (c as MeshInstance3D).skin != null: mi = c; break
		if mi != null and mi.mesh != null and mi.skin != null:
			var m := ShaderMaterial.new()
			m.shader = load("res://assets/chars/char_baked.gdshader")
			for k in ["a", "orm", "n"]:
				m.set_shader_parameter({"a": "alb", "orm": "orm", "n": "nrm"}[k], load("res://assets/chars/%s_%s.png" % [mdl, k]))
			out = {"mesh": mi.mesh, "skin": mi.skin, "mat": m}
		n.free()
	_agent[mdl] = out
	return out

## Braços dos agentes do Meshy: a malha do braço fica 7-12 cm abaixo (e às vezes à frente) dos ossos do kit. O desvio de
## cada lado está em data/arm_fit.json (tools/agent_weights.py, espaço da malha). Para o antebraço rodar em volta do
## próprio eixo (e o pulso não se descolar da luva ao agarrar a arma), o ombro, o cotovelo e a mão desse agente descem
## para dentro da malha: pele própria com os binds do braço deslocados + o mesmo desvio no repouso do esqueleto
## (Avatar._fit_arms). Em repouso a malha fica exatamente onde estava.
static var _fit = null
static func arm_fit(mdl: String) -> Dictionary:
	if _fit == null:
		_fit = {}
		var f := FileAccess.open("res://data/arm_fit.json", FileAccess.READ)
		if f != null:
			var d = JSON.parse_string(f.get_as_text())
			if d is Dictionary: _fit = d
	if mdl == "" or not _fit.has(mdl): return {}
	var out := {}
	for side in ["r", "l"]:
		var v: Array = _fit[mdl].get(side, [])
		if v.size() == 3: out[side] = Vector3(float(v[0]), float(v[1]), float(v[2]))
	return out

## cor da pele junto ao pulso, tirada da textura do modelo (tools/agent_wrist_color.py); alfa 0 se não houver
static func arm_wrist(mdl: String) -> Color:
	arm_fit(mdl)
	var v: Array = _fit.get(mdl, {}).get("wrist", [])
	return Color(float(v[0]), float(v[1]), float(v[2]), 1.0) if v.size() == 3 else Color(0, 0, 0, 0)

## nomes dos ossos de cada braço (o braço e tudo o que vem a seguir: antebraço, mão, dedos), por lado
static var _chains := {}
static func arm_chain(sex: String) -> Dictionary:
	if _chains.has(sex): return _chains[sex]
	var n: Node = _template(sex).scene.instantiate()
	var sk: Skeleton3D = n.find_child("GeneralSkeleton", true, false)
	var out := {}
	for side in ["r", "l"]:
		var top := sk.find_bone(("Right" if side == "r" else "Left") + "UpperArm")
		var names := {}
		for i in sk.get_bone_count():
			var p := i
			while p >= 0 and p != top: p = sk.get_bone_parent(p)
			if p == top: names[str(sk.get_bone_name(i))] = true
		out[side] = names
	n.free()
	_chains[sex] = out
	return out

static var _askin := {}
static func agent_skin(mdl: String, sex: String) -> Skin:
	var fit := arm_fit(mdl)
	if fit.is_empty(): return skin_of(sex)
	var k := mdl + "/" + sex
	if _askin.has(k): return _askin[k]
	var s: Skin = skin_of(sex).duplicate()
	var ch := arm_chain(sex)
	for i in s.get_bind_count():
		var nm := str(s.get_bind_name(i))
		for side in fit:
			if ch[side].has(nm): s.set_bind_pose(i, s.get_bind_pose(i) * Transform3D(Basis(), -fit[side]))
	_askin[k] = s
	return s

## A skeleton-only character root (Node3D with Armature/GeneralSkeleton), already scaled.
static func instance_skeleton(sex: String) -> Node3D:
	var n: Node3D = _template(sex).scene.instantiate()
	n.scale = Vector3.ONE * SCALE
	return n

static func skin_of(sex: String) -> Skin:
	return _template(sex).skin

static func material(sex: String) -> ShaderMaterial:
	if _mat.has(sex): return _mat[sex]
	var m := ShaderMaterial.new()
	m.shader = load("res://assets/chars/char.gdshader")
	m.set_shader_parameter("skin_tex", load("res://assets/chars/tex/skin_%s.png" % sex))
	m.set_shader_parameter("skin_nrm", load("res://assets/chars/tex/skin_%s_n.png" % sex))
	m.set_shader_parameter("hair1", load("res://assets/chars/tex/hair1.png"))
	m.set_shader_parameter("hair2", load("res://assets/chars/tex/hair2.png"))
	m.set_shader_parameter("eyes", load("res://assets/chars/tex/eyes.png"))
	m.set_shader_parameter("fabric", load("res://assets/chars/tex/fabric.png"))
	m.set_shader_parameter("fabric_n", load("res://assets/chars/tex/fabric_n.png"))
	_mat[sex] = m
	return m

## Mesh arrays of one template part, with triangle lists per zone precomputed.
static func _arrays(sex: String, part: String) -> Dictionary:
	var t := _template(sex)
	if t.arrays.has(part): return t.arrays[part]
	if not t.meshes.has(part): return {}
	var mesh: Mesh = t.meshes[part].mesh
	var a: Array = mesh.surface_get_arrays(0)
	var n: int = (a[Mesh.ARRAY_VERTEX] as PackedVector3Array).size()
	var bones_per := 4
	if a[Mesh.ARRAY_BONES] != null and (a[Mesh.ARRAY_BONES] as PackedInt32Array).size() == n * 8: bones_per = 8
	# remap bone indices to the body skin when this part has its own skin
	var pskin: Skin = t.meshes[part].skin
	if pskin != null and pskin != t.skin and a[Mesh.ARRAY_BONES] != null:
		var remap := PackedInt32Array()
		for i in pskin.get_bind_count():
			remap.append(int(t.bind.get(str(pskin.get_bind_name(i)), 0)))
		var b: PackedInt32Array = a[Mesh.ARRAY_BONES]
		for i in b.size(): b[i] = remap[b[i]]
		a[Mesh.ARRAY_BONES] = b
	if bones_per == 8:
		a = _to4(a, n)
	# zone of every vertex (UV2.x * 32) for parts that carry one
	var zone := PackedByteArray()
	zone.resize(n)
	var uv2 = a[Mesh.ARRAY_TEX_UV2]
	if uv2 != null and (uv2 as PackedVector2Array).size() == n:
		var u: PackedVector2Array = uv2
		for i in n: zone[i] = clampi(int(u[i].x * 32.0), 0, 31)
	else:
		zone.fill(255)
		var u := PackedVector2Array()
		u.resize(n)
		a[Mesh.ARRAY_TEX_UV2] = u
	var idx: PackedInt32Array = a[Mesh.ARRAY_INDEX]
	var tri_zone := PackedByteArray()   # zone of a triangle when its 3 vertices share it, else 254
	tri_zone.resize(idx.size() / 3)
	for k in idx.size() / 3:
		var z0 := zone[idx[k * 3]]
		tri_zone[k] = z0 if z0 == zone[idx[k * 3 + 1]] and z0 == zone[idx[k * 3 + 2]] else 254
	var d := {"a": a, "n": n, "tri_zone": tri_zone}
	t.arrays[part] = d
	return d

static func _to4(a: Array, n: int) -> Array:
	var b: PackedInt32Array = a[Mesh.ARRAY_BONES]
	var w: PackedFloat32Array = a[Mesh.ARRAY_WEIGHTS]
	var b4 := PackedInt32Array(); b4.resize(n * 4)
	var w4 := PackedFloat32Array(); w4.resize(n * 4)
	for i in n:
		var s := 0.0
		for j in 4:
			b4[i * 4 + j] = b[i * 8 + j]
			w4[i * 4 + j] = w[i * 8 + j]
			s += w[i * 8 + j]
		if s > 0.0:
			for j in 4: w4[i * 4 + j] /= s
	a[Mesh.ARRAY_BONES] = b4
	a[Mesh.ARRAY_WEIGHTS] = w4
	return a

# ---------------------------------------------------------------- building

static func _hex(s: String, fallback := Color(0.5, 0.5, 0.5)) -> Color:
	return Color.html(s) if s.begins_with("#") and Color.html_is_valid(s) else fallback

static func _rgba8(r: float, g: float, b: float, a: float) -> int:
	return (clampi(int(r * 255.0 + 0.5), 0, 255)) | (clampi(int(g * 255.0 + 0.5), 0, 255) << 8) \
		| (clampi(int(b * 255.0 + 0.5), 0, 255) << 16) | (clampi(int(a * 255.0 + 0.5), 0, 255) << 24)

## Paint for a worn item: colours and material values. crew_col replaces the "crew" paint colour.
static func paint_values(pid: String, crew_col := Color(0.85, 0.2, 0.2)) -> Dictionary:
	var p: Dictionary = paints().get(pid, paints().get("black", {}))
	var a := _hex(str(p.get("a", "#202020")))
	if pid == "crew": a = crew_col
	return {"a": a, "b": _hex(str(p.get("b", "#202020"))), "pat": int(p.get("pat", 0)), "met": float(p.get("met", 0)),
		"rough": float(p.get("rough", 0.8)), "emi": float(p.get("emi", 0))}

static func key_of(look: Dictionary, crew_col := Color.BLACK, lod := true) -> String:
	return JSON.stringify([look.get("b"), look.get("sk"), look.get("hr"), look.get("hc"), look.get("bd"), look.get("w"), look.get("mdl", ""), crew_col.to_html(), lod])

## The parts a look shows: [[part name, slot, colour A, colour B, params]], plus zones hidden per part.
static func parts_of(look: Dictionary, crew_col := Color(0.85, 0.2, 0.2)) -> Dictionary:
	var sex: String = look.get("b", "m")
	var w: Dictionary = look.get("w", {}) if look.get("w") is Dictionary else {}
	var hide_body := {}
	var tuck := {}
	var hidden_bits := {}
	for slot in SLOTS:
		var e = w.get(slot)
		if not (e is Array) or e.size() < 1 or str(e[0]) == "": continue
		var it: Dictionary = wear().get(str(e[0]), {})
		if it.is_empty(): continue
		var kg: Dictionary = _kit.get(sex, {}).get("garments", {}).get(str(e[0]), {})
		for z in kg.get("hide", []): hide_body[ZONES.find(z)] = true
		for z in it.get("tuck", []): tuck[ZONES.find(z)] = true
		for hb in it.get("hides", []): hidden_bits[hb] = true
	var tones := skin_tones()
	var tone := _hex(str(tones[clampi(int(look.get("sk", 3)), 0, tones.size() - 1)]))
	var hc := _hex(str(hair_colors().get(str(look.get("hc", "darkbrown")), {}).get("c", "#3b2a20")))
	var parts := []
	parts.append(["body", 0, tone, tone, [0, 0, 0.62, 0]])
	parts.append(["eyes", 1, Color.WHITE, Color.WHITE, [0, 0, 0.2, 0]])
	if not hidden_bits.has("brows"):
		parts.append(["brows", 2 if sex == "m" else 3, hc, hc, [0, 0, 0.5, 0]])
	var hr := str(look.get("hr", ""))
	if hr != "" and not hidden_bits.has("hair") and _template(sex).meshes.has("hair_" + hr):
		parts.append(["hair_" + hr, 3 if hr in HAIR_TEX2 else 2, hc, hc, [0, 0, 0.5, 0]])
	if int(look.get("bd", 0)) == 1 and sex == "m" and not hidden_bits.has("beard"):
		parts.append(["beard", 2, hc, hc, [0, 0, 0.5, 0]])
	for si in SLOTS.size():
		var e = w.get(SLOTS[si])
		if not (e is Array) or e.size() < 1 or str(e[0]) == "": continue
		var it: Dictionary = wear().get(str(e[0]), {})
		if it.is_empty(): continue
		var pv := paint_values(str(e[1]) if e.size() > 1 else "black", crew_col)
		parts.append(["w_" + str(e[0]), SLOT_BASE + si, pv.a, pv.b, [pv.pat, int(it.get("fab", 0)), pv.rough, pv.emi, pv.met]])
	return {"parts": parts, "hide_body": hide_body, "tuck": tuck}

## Builds (or returns the cached) mesh for a look.
static func build(look_in, crew_col := Color(0.85, 0.2, 0.2), lod := true) -> ArrayMesh:
	var look := normalize(look_in)
	var key := key_of(look, crew_col, lod)
	if _cache.has(key):
		_cache_order.erase(key)
		_cache_order.append(key)
		return _cache[key]
	var mesh := _make(look, crew_col, lod)
	_store(key, mesh)
	return mesh

## The actual merge (safe on a worker thread once warm() has run: it only reads the caches).
static func _make(look: Dictionary, crew_col: Color, lod: bool) -> ArrayMesh:
	var sex: String = look.get("b", "m")
	if sex != "m" and sex != "f": sex = "m"
	var spec := parts_of(look, crew_col)
	var V := PackedVector3Array(); var N := PackedVector3Array(); var T := PackedFloat32Array()
	var UV := PackedVector2Array(); var UV2 := PackedVector2Array()
	var B := PackedInt32Array(); var W := PackedFloat32Array()
	var C := PackedColorArray(); var C0 := PackedInt32Array(); var C1 := PackedInt32Array()
	var I := PackedInt32Array()
	for p in spec.parts:
		var d := _arrays(sex, p[0])
		if d.is_empty(): continue
		var a: Array = d.a
		var n: int = d.n
		var base := V.size()
		V.append_array(a[Mesh.ARRAY_VERTEX])
		N.append_array(a[Mesh.ARRAY_NORMAL])
		var tan = a[Mesh.ARRAY_TANGENT]
		if tan != null and (tan as PackedFloat32Array).size() == n * 4: T.append_array(tan)
		else:
			var tz := PackedFloat32Array(); tz.resize(n * 4)
			for i in n: tz[i * 4] = 1.0; tz[i * 4 + 3] = 1.0
			T.append_array(tz)
		UV.append_array(a[Mesh.ARRAY_TEX_UV])
		UV2.append_array(a[Mesh.ARRAY_TEX_UV2])
		B.append_array(a[Mesh.ARRAY_BONES])
		W.append_array(a[Mesh.ARRAY_WEIGHTS])
		var cc := PackedColorArray(); cc.resize(n)
		var ca: Color = p[2]
		var prm: Array = p[4]
		cc.fill(Color(ca.r, ca.g, ca.b, float(prm[4]) if prm.size() > 4 else 0.0))
		C.append_array(cc)
		var c0 := PackedInt32Array(); c0.resize(n)
		var cb: Color = p[3]
		c0.fill(_rgba8(cb.r, cb.g, cb.b, float(prm[2])))
		C0.append_array(c0)
		var c1 := PackedInt32Array(); c1.resize(n)
		c1.fill(_rgba8(float(prm[0]) / 32.0, float(prm[1]) / 16.0, float(prm[3]), float(p[1]) / 16.0))
		C1.append_array(c1)
		# triangles, minus the hidden zones
		var idx: PackedInt32Array = a[Mesh.ARRAY_INDEX]
		var tz: PackedByteArray = d.tri_zone
		var hide: Dictionary = spec.hide_body if p[0] == "body" else (spec.tuck if _is_legs(p[0]) else {})
		if hide.is_empty():
			var off := idx.duplicate()
			if base > 0:
				for i in off.size(): off[i] += base
			I.append_array(off)
		else:
			var keep := PackedInt32Array()
			keep.resize(idx.size())
			var m := 0
			for k in tz.size():
				if hide.has(tz[k]): continue
				keep[m] = idx[k * 3] + base; keep[m + 1] = idx[k * 3 + 1] + base; keep[m + 2] = idx[k * 3 + 2] + base
				m += 3
			keep.resize(m)
			I.append_array(keep)
	var arr := []
	arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = V; arr[Mesh.ARRAY_NORMAL] = N; arr[Mesh.ARRAY_TANGENT] = T
	arr[Mesh.ARRAY_TEX_UV] = UV; arr[Mesh.ARRAY_TEX_UV2] = UV2
	arr[Mesh.ARRAY_COLOR] = C
	arr[Mesh.ARRAY_CUSTOM0] = C0.to_byte_array(); arr[Mesh.ARRAY_CUSTOM1] = C1.to_byte_array()
	arr[Mesh.ARRAY_BONES] = B; arr[Mesh.ARRAY_WEIGHTS] = W
	arr[Mesh.ARRAY_INDEX] = I
	var flags := (Mesh.ARRAY_CUSTOM_RGBA8_UNORM << Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT) | (Mesh.ARRAY_CUSTOM_RGBA8_UNORM << Mesh.ARRAY_FORMAT_CUSTOM1_SHIFT)
	var mesh: ArrayMesh
	if lod:
		var im := ImporterMesh.new()
		im.add_surface(Mesh.PRIMITIVE_TRIANGLES, arr, [], {}, material(sex), "char", flags)
		im.generate_lods(25.0, 60.0, [])
		mesh = im.get_mesh()
	else:
		mesh = ArrayMesh.new()
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr, [], {}, flags)
		mesh.surface_set_material(0, material(sex))
	return mesh

static func _is_legs(part: String) -> bool:
	return part.begins_with("w_") and str(wear().get(part.substr(2), {}).get("slot", "")) == "legs"

static func tri_count(mesh: Mesh) -> int:
	if mesh == null or mesh.get_surface_count() == 0: return 0
	var a: Array = mesh.surface_get_arrays(0)
	return (a[Mesh.ARRAY_INDEX] as PackedInt32Array).size() / 3
