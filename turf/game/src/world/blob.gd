class_name Blob
extends RefCounted
## Cheap ambient occlusion that works on the Mobile renderer: soft contact shadows under furniture,
## people and cars, and darkened strips where floors and ceilings meet walls. Alpha-blended black quads
## (same result on every renderer) sharing two materials; toggled by the "ao" setting.

static var enabled := true
static var _round: StandardMaterial3D
static var _edge: StandardMaterial3D
static var _quad: PlaneMesh
static var _quad_c: CachedMesh

## Falloff texture built pixel by pixel (GradientTexture2D's radial fill rendered black on some drivers).
## radial: dark centre fading out; edge: dark at v=0 fading to white at v=1. Values are sRGB.
static func _tex(radial: bool) -> ImageTexture:
	var n := 64
	var img := Image.create(n, n, false, Image.FORMAT_RGBA8)
	for y in n:
		for x in n:
			var t: float
			if radial:
				var dx := (x + 0.5) / n * 2.0 - 1.0
				var dy := (y + 0.5) / n * 2.0 - 1.0
				t = clampf(sqrt(dx * dx + dy * dy), 0.0, 1.0)
			else:
				t = clampf((y + 0.5) / n, 0.0, 1.0)
			var k := smoothstep(0.0, 1.0, t)
			var a := lerpf(0.55 if radial else 0.42, 0.0, k)     # darkness = alpha over black
			if t >= 0.98: a = 0.0
			img.set_pixel(x, y, Color(0, 0, 0, a))
	return ImageTexture.create_from_image(img)

static func _mat(radial: bool) -> StandardMaterial3D:
	var t := _tex(radial)
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.albedo_texture = t
	m.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED
	m.cull_mode = BaseMaterial3D.CULL_BACK
	m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR
	m.texture_repeat = false
	m.albedo_color = Color(1, 1, 1, 1)
	m.disable_receive_shadows = true
	m.render_priority = -1
	return m

static func _init_res() -> void:
	if _quad: return
	_quad = PlaneMesh.new()
	_quad.size = Vector2.ONE
	_quad_c = CachedMesh.from_mesh(_quad)
	_round = _mat(true)
	_edge = _mat(false)

static func _mi(radial: bool) -> MeshInstance3D:
	_init_res()
	var mi := MeshInstance3D.new()
	mi.mesh = _quad
	mi.material_override = _round if radial else _edge
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mi.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
	mi.visible = enabled
	mi.add_to_group("blob")
	return mi

## Soft round shadow under an object (size in metres, local to the parent).
static func under(parent: Node3D, sz: Vector2, at := Vector3.ZERO) -> MeshInstance3D:
	var mi := _mi(true)
	mi.scale = Vector3(maxf(sz.x, 0.2), 1.0, maxf(sz.y, 0.2))
	mi.position = at + Vector3(0, 0.034, 0)
	parent.add_child(mi)
	return mi

## Contact shadow transform for a prop, sized from its footprint; identity = none (things on walls, rugs).
static func prop_xf(model: String) -> Transform3D:
	if model in ["rug", "ceiling_light", "chandelier", "mirror", "lamp_industrial", "elevator"]: return Transform3D()
	var ab := Props.aabb(model)
	if ab.size.y < 0.05: return Transform3D()
	var grow := 1.35 if ab.size.y > 0.5 else 1.2
	return under_xf(Vector2(ab.size.x * grow + 0.15, ab.size.z * grow + 0.15), Vector3(ab.get_center().x, 0, ab.get_center().z))

## Contact shadow under one prop (as a child, so it moves with it).
static func for_prop(body: Node3D, model: String) -> void:
	var xf := prop_xf(model)
	if xf == Transform3D(): return
	var mi := _mi(true)
	mi.transform = xf
	body.add_child(mi)

## Darkened band where a floor (up=true) or ceiling meets a wall: from a to b along the wall,
## reaching `width` metres into the room in direction n (horizontal, unit length).
static func edge(parent: Node3D, a: Vector3, b: Vector3, n: Vector3, width := 0.55, up := true) -> void:
	var along := b - a
	var L := along.length()
	if L < 0.1: return
	var mi := _mi(false)
	var yv := Vector3.UP if up else Vector3.DOWN
	var zv := n.normalized()
	var xv := yv.cross(zv)
	mi.basis = Basis(xv * L, yv, zv * width)
	mi.position = (a + b) / 2.0 + zv * width / 2.0 + (yv * 0.034 if up else yv * 0.012)
	parent.add_child(mi)

## Transforms of the quads (for batching many into one mesh).
static func under_xf(sz: Vector2, at := Vector3.ZERO, rot_y := 0.0) -> Transform3D:
	var b := Basis(Vector3.UP, rot_y).scaled(Vector3(maxf(sz.x, 0.2), 1.0, maxf(sz.y, 0.2)))
	return Transform3D(b, at + Vector3(0, 0.034, 0))

static func edge_xf(a: Vector3, b: Vector3, n: Vector3, width := 0.55, up := true) -> Transform3D:
	var L := (b - a).length()
	var yv := Vector3.UP if up else Vector3.DOWN
	var zv := n.normalized()
	var xv := yv.cross(zv)
	return Transform3D(Basis(xv * maxf(L, 0.01), yv, zv * width), (a + b) / 2.0 + zv * width / 2.0 + (yv * 0.034 if up else yv * 0.012))

## Many AO quads merged into two meshes (round blobs and edge bands): two draw calls per room set.
class Batch:
	var round_st: SurfaceTool
	var edge_st: SurfaceTool
	var nr := 0
	var ne := 0
	func _init() -> void:
		Blob._init_res()
		round_st = SurfaceTool.new()
		round_st.begin(Mesh.PRIMITIVE_TRIANGLES)
		edge_st = SurfaceTool.new()
		edge_st.begin(Mesh.PRIMITIVE_TRIANGLES)
	func add_round(xf: Transform3D) -> void:
		round_st.append_from(Blob._quad_c, 0, xf)
		nr += 1
	func add_edge(xf: Transform3D) -> void:
		edge_st.append_from(Blob._quad_c, 0, xf)
		ne += 1
	func commit(parent: Node3D) -> void:
		for pair in [[round_st, nr, Blob._round], [edge_st, ne, Blob._edge]]:
			if pair[1] == 0: continue
			var mi := MeshInstance3D.new()
			mi.mesh = (pair[0] as SurfaceTool).commit()
			mi.material_override = pair[2]
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			mi.visible = Blob.enabled
			mi.add_to_group("blob")
			parent.add_child(mi)

static func set_enabled(on: bool) -> void:
	enabled = on
	var tree := Engine.get_main_loop() as SceneTree
	if tree == null: return
	for n in tree.get_nodes_in_group("blob"): (n as Node3D).visible = on
