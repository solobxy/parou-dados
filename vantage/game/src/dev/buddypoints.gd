extends Node
## Mede o ponto onde a gun buddy se prende em cada modelo de arma (os de origem e os das skins com modelo próprio) e
## grava data/buddy_points.json. Como no Valorant: lado esquerdo da caixa da culatra, à frente do carregador e perto do
## cimo (nas pistolas, no lado da armação por baixo da corrediça, à frente do guarda-mato), onde se vê na 1.ª pessoa. Mede-se na malha: fatia da arma nesse z, à altura
## escolhida, o vértice mais à esquerda (−x) e mais 3 mm para fora.
## Uso: xvfb-run -a godot --path . --rendering-method mobile -- --dev=buddypoints
const OUT := "res://data/buddy_points.json"

func _ready() -> void:
	await get_tree().process_frame
	var out := {}
	var n := 0
	for f in DirAccess.get_files_at("res://assets/weapons"):
		if not f.ends_with(".glb"): continue
		var mk := f.trim_suffix(".glb")
		if mk.begins_with("knife") or mk.begins_with("edge"): continue   # facas sem buddy
		var wkey := mk.split("_")[0]
		var w: Dictionary = Data.weapon_by_key.get(wkey, {})
		if w.is_empty(): print("BP sem arma ", mk); continue
		var ps: PackedScene = load("res://assets/weapons/" + f)
		var root: Node3D = ps.instantiate()
		add_child(root)
		var pts := PackedVector3Array()
		for mi in root.find_children("*", "MeshInstance3D", true, false):
			var xf := _rel(root, mi as Node3D)
			var mesh: Mesh = (mi as MeshInstance3D).mesh
			for si in mesh.get_surface_count():
				var arr := mesh.surface_get_arrays(si)
				for v in (arr[Mesh.ARRAY_VERTEX] as PackedVector3Array): pts.append(xf * v)
		if pts.is_empty(): print("BP sem vértices ", mk); root.queue_free(); continue
		var bb := AABB(pts[0], Vector3.ZERO)
		for p in pts: bb = bb.expand(p)
		var g := root.find_child("grip_r", true, false) as Node3D
		var grip := _rel(root, g).origin if g else Vector3(0, bb.position.y + bb.size.y * 0.3, bb.get_center().z + bb.size.z * 0.15)
		var pistol := str(w.get("cls", "")) == "sidearm"
		# à vista na 1.ª pessoa: à frente da mão de apoio nas pistolas, na caixa da culatra à frente do carregador nas outras
		var z0 := bb.position.z + 0.014 if pistol else grip.z - 0.16
		var yc := grip.y + (0.05 if pistol else 0.085)
		z0 = clampf(z0, bb.position.z + 0.03, bb.end.z - 0.03)
		yc = clampf(yc, bb.position.y + 0.01, bb.end.y - 0.01)
		# vértice mais à esquerda perto de (yc, z0); se a fatia estiver vazia (buraco), alarga
		var best := INF
		# janela de 2 x 3 cm (alarga se a malha tiver poucos vértices aí); o lado esquerdo tem de estar à esquerda do meio
		for r in [1.0, 2.0, 4.0]:
			for p in pts:
				if absf(p.z - z0) < 0.012 * r and absf(p.y - yc) < 0.018 * r: best = minf(best, p.x)
			if best < -0.006: break
		if best == INF or best > -0.006: best = minf(-0.01, bb.position.x * 0.5)
		var at := Vector3(best - (0.008 if pistol else 0.003), yc, z0)   # nas pistolas um pouco mais para fora (a mão de apoio)
		out[mk] = [snappedf(at.x, 0.0001), snappedf(at.y, 0.0001), snappedf(at.z, 0.0001)]
		print("BP %-22s grip=%s bb=%s at=%s" % [mk, grip, bb, at])
		n += 1
		root.queue_free()
	var keys := out.keys(); keys.sort()
	var sorted := {}
	for k in keys: sorted[k] = out[k]
	var fh := FileAccess.open(OUT, FileAccess.WRITE)
	fh.store_string(JSON.stringify({"_": "Ponto da gun buddy em cada modelo de arma (espaço do modelo, m): lado esquerdo da culatra. Feito por --dev=buddypoints.", "points": sorted}, "  ") + "\n")
	fh.close()
	print("BUDDYPOINTS OK %d" % n)
	get_tree().quit(0)

func _rel(root: Node3D, n: Node3D) -> Transform3D:
	var xf := n.transform
	var p := n.get_parent()
	while p != null and p != root:
		if p is Node3D: xf = (p as Node3D).transform * xf
		p = p.get_parent()
	return xf
