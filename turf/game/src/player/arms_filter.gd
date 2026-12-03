class_name ArmsFilter
extends RefCounted
## Cuts a character mesh down to the arms and hands (triangles weighted to arm bones), for the
## first-person view model. Result is cached per source mesh.

static var _cache := {}
const KEEP := ["UpperArm", "LowerArm", "Hand", "Thumb", "Index", "Middle", "Ring", "Little"]

static func apply(av: Avatar) -> void:
	var src: Mesh = av.mesh.mesh
	if _cache.has(src):
		av.mesh.mesh = _cache[src]
		return
	var skin: Skin = av.mesh.skin
	var keep_bind := {}
	for i in skin.get_bind_count():
		var bn := str(skin.get_bind_name(i))
		if bn == "" and skin.get_bind_bone(i) >= 0: bn = av.skel.get_bone_name(skin.get_bind_bone(i))
		for k in KEEP:
			if bn.contains(k):
				keep_bind[i] = true
				break
	var out := ArrayMesh.new()
	for s in src.get_surface_count():
		var arr := src.surface_get_arrays(s)
		var bones: PackedInt32Array = arr[Mesh.ARRAY_BONES]
		var weights: PackedFloat32Array = arr[Mesh.ARRAY_WEIGHTS]
		var idx: PackedInt32Array = arr[Mesh.ARRAY_INDEX]
		var per := bones.size() / maxi(1, arr[Mesh.ARRAY_VERTEX].size())
		var vkeep := PackedByteArray()
		vkeep.resize(arr[Mesh.ARRAY_VERTEX].size())
		for v in vkeep.size():
			var w_arm := 0.0
			for j in per:
				if keep_bind.has(bones[v * per + j]): w_arm += weights[v * per + j]
			vkeep[v] = 1 if w_arm > 0.5 else 0
		var nidx := PackedInt32Array()
		for t in range(0, idx.size(), 3):
			if vkeep[idx[t]] and vkeep[idx[t + 1]] and vkeep[idx[t + 2]]:
				nidx.append(idx[t]); nidx.append(idx[t + 1]); nidx.append(idx[t + 2])
		if nidx.is_empty(): continue
		arr[Mesh.ARRAY_INDEX] = nidx
		var fmt: int = src.surface_get_format(s)
		var cm := 0
		for sh in [Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT, Mesh.ARRAY_FORMAT_CUSTOM1_SHIFT, Mesh.ARRAY_FORMAT_CUSTOM2_SHIFT, Mesh.ARRAY_FORMAT_CUSTOM3_SHIFT]:
			cm |= Mesh.ARRAY_FORMAT_CUSTOM_MASK << sh
		var flags: int = (fmt & cm) | (Mesh.ARRAY_FLAG_USE_8_BONE_WEIGHTS if per == 8 else 0)
		out.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr, [], {}, flags)
		out.surface_set_material(out.get_surface_count() - 1, src.surface_get_material(s))
	_cache[src] = out
	av.mesh.mesh = out
