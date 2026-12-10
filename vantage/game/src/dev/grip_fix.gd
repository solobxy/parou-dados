extends Node3D
## Põe cada mão no centro real do punho / guarda-mão de cada arma e mede a grossura, a partir do próprio modelo:
## corta o modelo com um plano perpendicular ao eixo da pega no ponto de pega, junta os pontos do corte perto
## desse ponto (deslocamento para a média, 4 passos) e guarda o centro e o raio mediano em data/grip_fix.json.
## O rig põe a mão nesse centro e dobra cada dedo até tocar na superfície (sem atravessar a arma).
const NEAR := 0.035

func _ready() -> void:
	var out := {}
	var only := ""
	var sides := ["r", "l"]
	for ua in OS.get_cmdline_user_args():
		if ua.begins_with("--only="): only = ua.substr(7)
		if ua.begins_with("--sides="): sides = Array(ua.substr(8).split(","))   # --sides=l: só a mão esquerda, a direita fica como estava
	var prev_all: Dictionary = {}
	if FileAccess.file_exists("res://data/grip_fix.json"):
		prev_all = JSON.parse_string(FileAccess.get_file_as_string("res://data/grip_fix.json"))
	if only != "": out = prev_all.duplicate(true)      # só um modelo: o resto fica como está
	ViewArms.GFIX_OFF = true     # mede a partir do ponto escrito (SPEC + VM_POSE[3]), não da medição anterior
	var arms := ViewArms.new({})
	add_child(arms)
	var jobs := []
	for w in Data.weapons: jobs.append([w.key, w.key, ""])
	# formas da faca (borboleta, karambit) com a skin de uma coleção que as tenha
	for c in Data.collections.values():
		var f := str(c.get("knife", ""))
		if f == "": continue
		var mk := WeaponModels.model_key("edge", str(c.key) + ":edge")      # modelo próprio da coleção = pega própria
		var jk := "edge_" + f if mk == "knife_" + f else mk
		if not jobs.any(func(j): return j[0] == jk): jobs.append([jk, "edge", str(c.key) + ":edge"])
	# armas com modelo próprio numa skin (coleções com "models"): pega medida nesse modelo
	for c in Data.collections.values():
		var ms: Dictionary = c.get("models", {})
		for wk in ms:
			if wk == "edge" and str(c.get("knife", "")) != "": continue
			if not jobs.any(func(j): return j[0] == str(ms[wk])): jobs.append([str(ms[wk]), str(wk), str(c.key) + ":" + str(wk)])
	for jb in jobs:
		var k: String = jb[0]
		if only != "" and k != only: continue
		arms.skins = {str(jb[1]): jb[2]}
		var s: Dictionary = arms.spec(jb[1])
		var item := WeaponModels.make(jb[1], jb[2])
		add_child(item)
		var tris := PackedVector3Array()
		for mi in item.find_children("*", "MeshInstance3D", true, false):
			var m: Mesh = (mi as MeshInstance3D).mesh
			var xf := item.global_transform.affine_inverse() * (mi as MeshInstance3D).global_transform
			for si in m.get_surface_count():
				var arr := m.surface_get_arrays(si)
				var vs: PackedVector3Array = arr[Mesh.ARRAY_VERTEX]
				var idx = arr[Mesh.ARRAY_INDEX]
				if idx == null or (idx as PackedInt32Array).is_empty():
					for i in vs.size(): tris.append(xf * vs[i])
				else:
					for i in (idx as PackedInt32Array): tris.append(xf * vs[i])
		var res := {}
		var pv: Dictionary = prev_all.get(k, {})
		for side in ["r", "l"]:
			if not sides.has(side) or (side == "l" and KEEP_L.has(str(jb[1]))):
				for f in [side, side + "_hull"]:
					if pv.has(f): res[f] = pv[f]
				continue
			if not s.has(side) or (s[side] as Array).size() != 2: continue
			var ax: Vector3 = (s[side][1] as Vector3).normalized()
			if side == "l" and ax != Vector3(0, 0, -1): continue      # mão de apoio da pistola agarra a outra mão
			var p0: Vector3 = s[side][0]
			if side == "l": p0 = _off_mag(str(jb[1]), p0)
			var pts := PackedVector3Array()
			# corte: pontos onde as arestas dos triângulos atravessam o plano
			for j in range(0, tris.size(), 3):
				for e in 3:
					var a := tris[j + e]; var b := tris[j + (e + 1) % 3]
					var da := (a - p0).dot(ax); var db := (b - p0).dot(ax)
					if (da < 0.0) != (db < 0.0) and absf(da - db) > 1e-9:
						pts.append(a.lerp(b, da / (da - db)))
			var c := p0
			var near := []
			for rad in [NEAR, NEAR * 1.8]:          # ponto de pega fora do modelo: procura um pouco mais longe
				c = p0
				for it in 5:
					near.clear()
					for p in pts:
						if p.distance_to(c) < (rad if it == 0 else NEAR): near.append(p)
					if near.is_empty(): break
					var sum := Vector3.ZERO
					for p in near: sum += p
					c = sum / near.size()
				if near.size() >= 3: break
			if near.size() < 3:
				print("GRIP ", k, " ", side, " sem corte perto do ponto de pega")
				continue
			var ds := []
			for p in near: ds.append((p as Vector3).distance_to(c))
			ds.sort()
			var r: float = ds[ds.size() / 2]
			res[side] = [snappedf(c.x, 0.0005), snappedf(c.y, 0.0005), snappedf(c.z, 0.0005), snappedf(r, 0.0005)]
			# contorno do corte (envolvente convexa) para os dedos pararem na superfície real (punhos e
			# guarda-mãos são caixas, não cilindros)
			var u := ax.cross(Vector3.RIGHT if absf(ax.x) < 0.9 else Vector3.UP).normalized()
			var v := ax.cross(u).normalized()
			var p2 := PackedVector2Array()
			for p in near: p2.append(Vector2(((p as Vector3) - c).dot(u), ((p as Vector3) - c).dot(v)))
			var hull := Geometry2D.convex_hull(p2)
			var h3 := []
			for i in hull.size() - 1:
				var q := c + u * hull[i].x + v * hull[i].y
				h3.append_array([snappedf(q.x, 0.0005), snappedf(q.y, 0.0005), snappedf(q.z, 0.0005)])
			res[side + "_hull"] = h3
			print("GRIP %s %s moved %.1f cm  r=%.1f cm  n=%d" % [k, side, c.distance_to(p0) * 100.0, r * 100.0, near.size()])
		out[k] = res
		item.queue_free()
	# entradas que não são medidas aqui ficam como estão
	if only == "" and FileAccess.file_exists("res://data/grip_fix.json"):
		var prev: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://data/grip_fix.json"))
		for pk in prev:
			if not jobs.any(func(j): return j[0] == pk): out[pk] = prev[pk]
	var f := FileAccess.open("res://data/grip_fix.json", FileAccess.WRITE)
	f.store_string(JSON.stringify(out, "  "))
	f.close()
	print("GRIP FIM")
	get_tree().quit()

## A mão esquerda puxada para trás (VM_POSE[3]) não pode ficar em cima do carregador nem atrás dele. Frente do
## carregador de cada arma, lida no perfil da malha (dev/gunprofile.gd: o fundo da arma desce de repente); a mão
## fica pelo menos 8,5 cm à frente (o anelar e o mínimo ficam atrás do centro da mão). Mastiff: na bomba.
## Wasp: o corte no ponto escrito cai no cano fininho; a pega da mão esquerda fica a que foi afinada à mão
const KEEP_L := ["wasp", "snub", "longbow"]   # Longbow (10/12): o corte de 3,5 cm só apanhava a borda esquerda da coronha larga (7 cm); centro e contorno da parte de baixo escritos à mão.
# Stinger v3: a medição sobe para o tubo de cima do guarda-mão; fica no centro do guarda-mão (escrito à mão)
const MAG_FRONT := {"vanguard": -0.175, "anvil": -0.145,
	"titan": -0.145, "halberd": -0.175, "longbow": -0.13, "outrider": -0.02, "sentry": -0.175, "phase": -0.128, "mastiff": -0.165}
func _off_mag(k: String, p0: Vector3) -> Vector3:
	if not MAG_FRONT.has(k): return p0
	var z := minf(p0.z, float(MAG_FRONT[k]) - 0.085)
	if z != p0.z: print("GRIP %s l: fora do carregador %.3f -> %.3f" % [k, p0.z, z])
	return Vector3(p0.x, p0.y, z)
