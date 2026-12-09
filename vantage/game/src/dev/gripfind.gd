extends Node3D
## Encontra o punho (pistol grip) de cada arma na própria malha: perfil do ponto mais baixo da arma ao longo do
## comprimento; o punho é a saliência para baixo mais perto do ponto de pega antigo, atrás do gatilho.
## Escreve o centro do punho (espaço do modelo) para o handfit usar. Uso: --dev=gripfind [--keys=...]
func _ready():
	var cam := Camera3D.new(); add_child(cam)
	var va := ViewArms.new(Data.agent_by_key["kairo"].look); cam.add_child(va); va.set_process(false)
	var keys := []
	for a in OS.get_cmdline_user_args(): if a.begins_with("--keys="): keys = a.substr(7).split(",")
	if keys.is_empty():
		for w in Data.weapons: keys.append(w.key)
	var out := {}
	for k in keys:
		if str(Data.weapon_by_key[k].cls) == "melee": continue
		va.key = k; va._set_item(); va._swap = 0.0
		await get_tree().process_frame
		var s := va.spec(k)
		var r0: Vector3 = s.r[0]
		# vértices no espaço do modelo (o mesmo das pegas em SPEC)
		var inv := (va.item.global_transform).affine_inverse()
		var pts := PackedVector3Array()
		for mi in va.item.find_children("*", "MeshInstance3D", true, false):
			var m := mi as MeshInstance3D
			if m.mesh == null: continue
			var xf := inv * m.global_transform
			for v in m.mesh.get_faces(): pts.append(xf * v)
		var zmin := 1e9; var zmax := -1e9
		for p in pts: zmin = minf(zmin, p.z); zmax = maxf(zmax, p.z)
		var step := 0.005
		var nb := int((zmax - zmin) / step) + 1
		var low := []; low.resize(nb); low.fill(1e9)
		var high := []; high.resize(nb); high.fill(-1e9)
		for p in pts:
			var i := int((p.z - zmin) / step)
			low[i] = minf(low[i], p.y); high[i] = maxf(high[i], p.y)
		# receptor: mediana do ponto mais baixo nos baldes entre 25% e 75% do comprimento
		var mid := []
		for i in range(int(nb * 0.15), int(nb * 0.85)): if low[i] < 1e8: mid.append(low[i])
		mid.sort()
		var base: float = mid[int(mid.size() * 0.6)] if not mid.is_empty() else 0.0
		# saliências: baldes com o fundo bem abaixo do receptor
		var prot := []
		var cur := []
		for i in nb:
			var deep: bool = low[i] < base - 0.03
			if deep: cur.append(i)
			elif not cur.is_empty(): prot.append(cur); cur = []
		if not cur.is_empty(): prot.append(cur)
		var desc := []
		var best := []; var bd := 1e9
		for pr in prot:
			var z0: float = zmin + pr[0] * step; var z1: float = zmin + (pr[-1] + 1) * step
			var ymin := 1e9
			for i in pr: ymin = minf(ymin, low[i])
			desc.append("[%.3f..%.3f y>=%.3f]" % [z0, z1, ymin])
			# o punho: saliência mais perto do ponto antigo, com pelo menos 4 cm de fundo
			var zc := (z0 + z1) * 0.5
			if base - ymin > 0.04 and absf(zc - r0.z) < bd: bd = absf(zc - r0.z); best = [z0, z1, ymin]
		var line := "GRIP %-9s r0=%s base y=%.3f protrusions %s" % [k, r0, base, " ".join(desc)]
		# o punho à volta do ponto antigo (±4 cm no comprimento): do fundo do receptor até ao fundo do punho;
		# a mão fica a 45% da descida (onde o dedo do meio abraça o punho)
		var ylo := 1e9
		for p in pts:
			if absf(p.z - r0.z) < 0.04: ylo = minf(ylo, p.y)
		var top := maxf(base, r0.y)
		if top - ylo > 0.04 and str(Data.weapon_by_key[k].cls) != "sidearm":
			var yh := top - 0.45 * (top - ylo)
			var c := Vector3.ZERO; var n := 0
			for p in pts:
				if absf(p.y - yh) < 0.006 and absf(p.z - r0.z) < 0.045: c += p; n += 1
			if n > 0:
				c /= n
				out[k] = [snappedf(c.x - r0.x, 0.0005), snappedf(c.y - r0.y, 0.0005), snappedf(c.z - r0.z, 0.0005)]
				line += "  -> grip at y=%.3f (grip %.3f..%.3f), move %s" % [yh, top, ylo, out[k]]
		print(line)
	var f := FileAccess.open("res://data/grip_find.json", FileAccess.WRITE)
	f.store_string(JSON.stringify(out, "\t", true)); f.close()
	get_tree().quit()
