class_name SimWorld
extends RefCounted
## Mundo estático (caixas do mapa): colisão e raios. Cópia exata de server/world.mjs.

const CELL := 4.0
const EPS := 1e-4
const DYN := 8          # caixas dinâmicas no fim, iguais às do servidor: 0..5 paredes de habilidades, 6..7 portas
const ABIL_DYN := 6
const FAR := -100000.0

var b := PackedFloat64Array()
var mat := PackedInt32Array()
var n := 0
var ns := 0
var dyn_on := PackedByteArray()
var gx0 := 0.0
var gz0 := 0.0
var gw := 0
var gd := 0
var cells: Array = []
var stamp := PackedInt32Array()
var stamp_id := 1
var hit_box := -1
var hit_axis := 0
var map: Dictionary

func _init(m: Dictionary) -> void:
	map = m
	var boxes: Array = m.boxes
	ns = boxes.size()
	n = ns + DYN
	b.resize(n * 6)
	mat.resize(n)
	for i in ns:
		var bx: Array = boxes[i]
		for k in 6: b[i * 6 + k] = float(bx[k])
		mat[i] = int(bx[6])
	for i in range(ns, n):
		for k in 6: b[i * 6 + k] = FAR
		mat[i] = 200
	dyn_on.resize(DYN)
	var bounds: Array = m.meta.bounds
	gx0 = float(bounds[0]); gz0 = float(bounds[1])
	gw = int(ceil((float(bounds[2]) - gx0) / CELL)) + 1
	gd = int(ceil((float(bounds[3]) - gz0) / CELL)) + 1
	cells.resize(gw * gd)
	for i in gw * gd: cells[i] = PackedInt32Array()
	for i in ns:
		var o := i * 6
		for cz in range(cz_of(b[o + 2]), cz_of(b[o + 5]) + 1):
			for cx in range(cx_of(b[o]), cx_of(b[o + 3]) + 1):
				var c: PackedInt32Array = cells[cz * gw + cx]
				c.append(i)
				cells[cz * gw + cx] = c
	stamp.resize(n)

func dyn_set(k: int, x0: float, y0: float, z0: float, x1: float, y1: float, z1: float) -> void:
	if dyn_on[k] != 0: dyn_off(k)
	var i := ns + k
	var o := i * 6
	b[o] = x0; b[o + 1] = y0; b[o + 2] = z0; b[o + 3] = x1; b[o + 4] = y1; b[o + 5] = z1
	for cz in range(cz_of(z0), cz_of(z1) + 1):
		for cx in range(cx_of(x0), cx_of(x1) + 1):
			var c: PackedInt32Array = cells[cz * gw + cx]
			c.append(i)
			cells[cz * gw + cx] = c
	dyn_on[k] = 1

func dyn_off(k: int) -> void:
	if dyn_on[k] == 0: return
	var i := ns + k
	var o := i * 6
	for cz in range(cz_of(b[o + 2]), cz_of(b[o + 5]) + 1):
		for cx in range(cx_of(b[o]), cx_of(b[o + 3]) + 1):
			var c: PackedInt32Array = cells[cz * gw + cx]
			var j := c.find(i)
			if j >= 0: c.remove_at(j)
			cells[cz * gw + cx] = c
	for q in 6: b[o + q] = FAR
	dyn_on[k] = 0

func cx_of(x: float) -> int: return mini(gw - 1, maxi(0, floori((x - gx0) / CELL)))
func cz_of(z: float) -> int: return mini(gd - 1, maxi(0, floori((z - gz0) / CELL)))

func near(minx: float, minz: float, maxx: float, maxz: float) -> PackedInt32Array:
	var out := PackedInt32Array()
	stamp_id += 1
	var id := stamp_id
	for cz in range(cz_of(minz), cz_of(maxz) + 1):
		for cx in range(cx_of(minx), cx_of(maxx) + 1):
			var c: PackedInt32Array = cells[cz * gw + cx]
			for i in c:
				if stamp[i] != id:
					stamp[i] = id
					out.append(i)
	return out

func blocked(x: float, y: float, z: float, r: float, h: float) -> bool:
	for i in near(x - r, z - r, x + r, z + r):
		var o := i * 6
		if x + r > b[o] + EPS and x - r < b[o + 3] - EPS and z + r > b[o + 2] + EPS and z - r < b[o + 5] - EPS \
				and y + h > b[o + 1] + EPS and y < b[o + 4] - EPS:
			return true
	return false

## Raio contra todas as caixas: distância à primeira ou INF (hit_box/hit_axis ficam guardados).
func ray(ox: float, oy: float, oz: float, dx: float, dy: float, dz: float, max_d: float) -> float:
	var best := max_d
	var bi := -1
	var bn := 0
	var ix := 1.0 / dx if dx != 0.0 else INF
	var iy := 1.0 / dy if dy != 0.0 else INF
	var iz := 1.0 / dz if dz != 0.0 else INF
	for i in n:
		var o := i * 6
		var t0 := 0.0
		var t1 := best
		var axis := -1
		var a: float
		var c: float
		if dx == 0.0:
			if ox < b[o] or ox > b[o + 3]: continue
		else:
			a = (b[o] - ox) * ix; c = (b[o + 3] - ox) * ix
			if a > c: var t := a; a = c; c = t
			if a > t0: t0 = a; axis = 0
			if c < t1: t1 = c
			if t0 > t1: continue
		if dy == 0.0:
			if oy < b[o + 1] or oy > b[o + 4]: continue
		else:
			a = (b[o + 1] - oy) * iy; c = (b[o + 4] - oy) * iy
			if a > c: var t := a; a = c; c = t
			if a > t0: t0 = a; axis = 1
			if c < t1: t1 = c
			if t0 > t1: continue
		if dz == 0.0:
			if oz < b[o + 2] or oz > b[o + 5]: continue
		else:
			a = (b[o + 2] - oz) * iz; c = (b[o + 5] - oz) * iz
			if a > c: var t := a; a = c; c = t
			if a > t0: t0 = a; axis = 2
			if c < t1: t1 = c
			if t0 > t1: continue
		if t0 < best and axis >= 0:
			best = t0; bi = i; bn = axis
	hit_box = bi
	hit_axis = bn
	return INF if bi < 0 else best

func clear(ax: float, ay: float, az: float, bx: float, by: float, bz: float) -> bool:
	var dx := bx - ax
	var dy := by - ay
	var dz := bz - az
	var d := sqrt(dx * dx + dy * dy + dz * dz)
	if d < 1e-6: return true
	return ray(ax, ay, az, dx / d, dy / d, dz / d, d) == INF

static func ray_aabb(ox: float, oy: float, oz: float, dx: float, dy: float, dz: float,
		x0: float, y0: float, z0: float, x1: float, y1: float, z1: float, max_d: float) -> float:
	var t0 := 0.0
	var t1 := max_d
	var o := [ox, oy, oz]
	var d := [dx, dy, dz]
	var lo := [x0, y0, z0]
	var hi := [x1, y1, z1]
	for k in 3:
		if absf(d[k]) < 1e-12:
			if o[k] < lo[k] or o[k] > hi[k]: return -1.0
			continue
		var a: float = (lo[k] - o[k]) / d[k]
		var c: float = (hi[k] - o[k]) / d[k]
		if a > c: var t := a; a = c; c = t
		if a > t0: t0 = a
		if c < t1: t1 = c
		if t0 > t1: return -1.0
	return t0
