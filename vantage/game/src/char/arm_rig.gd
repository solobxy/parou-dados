class_name ArmRig
extends SkeletonModifier3D
## Poses the first-person forearms and hands: two-bone IK per arm towards a wrist target, the hand turned to
## the wanted orientation (fingers / thumb directions), and fingers curled around whatever is held.
## Targets are pulled from `provider.arm_targets()` at modification time, so hands never lag the item.

class Arm:
	var upper := -1
	var lower := -1
	var hand := -1
	var l1 := 0.0
	var l2 := 0.0
	var v1 := Vector3.UP          # upper-arm local direction to the elbow
	var v2 := Vector3.UP          # forearm local direction to the wrist
	var rest_frame := Basis()     # (fingers, thumb, fingers x thumb) of the hand at rest, skeleton space
	var hand_rest := Basis()      # hand global rest basis
	var palm_local := Vector3.ZERO  # palm normal in the hand bone's own frame
	var fingers: Array = []       # [bone, rest rotation, local curl axis, max angle, is_index]
	var thumbs: Array = []
	var right := true
	# inputs, skeleton space
	var target := Transform3D()   # origin = wrist, basis.x = fingers, basis.y = thumb
	var pole := Vector3.DOWN
	var curl := 0.0
	var index := -1.0             # trigger finger; < 0 follows curl
	var thumb := 0.0
	var free := false             # no grip: the hand just follows the forearm, relaxed (always anatomical)
	var wrap := false             # wrap a handle: grip point + handle axis; the rig picks hand turn and elbow
	var grip := Vector3.ZERO      # skeleton space
	var grip_axis := Vector3.UP   # towards the top of the handle
	var grip_off := Vector2.ZERO  # grip centre from the wrist (along fingers, out of the palm), skeleton units
	var free_roll := 0.0          # forearm roll for a free hand, degrees from palm-facing-in
	var grip_r := 0.0             # handle radius (skeleton units); > 0: each finger curls until it touches it
	var grip_hull := PackedVector3Array()   # outline of the handle cut (skeleton space): fingers stop on it
	var pose := ""                # mão posta à mão (POSES): "grip", "handguard", "support", "knife"
	var grip_fwd := Vector3.ZERO  # frente da arma (esqueleto); no punho os dedos apontam para a frente, não para o lado
	var fwd_bias := 0.0
	var side_dir := Vector3.ZERO  # (esqueleto) direção fixa dos dedos, no espaço da arma: a mão de apoio por baixo do guarda-mão, palma para cima
	var fit_min := 1.0            # (testes) quanto a pose teve de abrir para não entrar na pega
	var fit_fail := 0             # (testes) dedos que mesmo abertos ao máximo ainda entram na pega
	var fit_log := {}             # (testes) abertura por dedo
	var fit_over := {}            # data/hand_fit.json: abertura de cada dedo medida contra a malha real da arma
	var curls := {}               # solved curl per finger joint
	var curl_key := ""

var arms: Array[Arm] = []
var provider: Object

# anatomical limits (degrees): wrist bend away from the forearm line, forearm roll, finger hinges
const WRIST_MAX := 72.0
const DEV_MAX := 30.0        # sideways wrist bend allowed when wrapping a handle
const TWIST_MAX := 90.0
const THUMB_FROM_KNUCKLES := 55.9   # thumb axis of the rig the item poses were tuned on      # pronation / supination from mid-position (palm facing in)
# what the last solve did, per arm (for the automatic anatomy check)
var wrist_deg := [0.0, 0.0]
var twist_deg := [0.0, 0.0]
var reach_err := [0.0, 0.0]
var clamped := [false, false]

func setup(sk: Skeleton3D) -> void:
	arms.clear()
	for side in ["Right", "Left"]:
		var a := Arm.new()
		a.right = side == "Right"
		a.upper = sk.find_bone(side + "UpperArm")
		a.lower = sk.find_bone(side + "LowerArm")
		a.hand = sk.find_bone(side + "Hand")
		var r_low := sk.get_bone_rest(a.lower)
		var r_hand := sk.get_bone_rest(a.hand)
		a.l1 = r_low.origin.length()
		a.l2 = r_hand.origin.length()
		a.v1 = r_low.origin.normalized()
		a.v2 = r_hand.origin.normalized()
		var hg := sk.get_bone_global_rest(a.hand)
		a.hand_rest = hg.basis.orthonormalized()
		var mid := sk.find_bone(side + "MiddleProximal")
		if mid < 0: mid = sk.find_bone(side + "IndexProximal")
		var th := sk.find_bone(side + "ThumbProximal")
		var f := (sk.get_bone_global_rest(mid).origin - hg.origin).normalized()
		# thumb side of the hand: across the knuckles (little -> index) is the same on every rig, while the thumb
		# joint itself droops towards the palm by a different amount per model
		# The item poses (ViewArms.SPEC) were tuned with a thumb axis 56 degrees off the knuckle line, towards the
		# palm: rebuild that axis from the knuckles so every hand model reads the poses the same way.
		var ix := sk.find_bone(side + "IndexProximal")
		var lt := sk.find_bone(side + "LittleProximal")
		var t := sk.get_bone_global_rest(th).origin - hg.origin
		t = (t - f * t.dot(f)).normalized()
		var k := t                       # knuckle line: the fingers' real hinge axis
		if ix >= 0 and lt >= 0:
			k = sk.get_bone_global_rest(ix).origin - sk.get_bone_global_rest(lt).origin
			k = (k - f * k.dot(f)).normalized()
			t = k.rotated(f, deg_to_rad(THUMB_FROM_KNUCKLES) * (-1.0 if side == "Right" else 1.0))
			t = (t - f * t.dot(f)).normalized()
		a.rest_frame = Basis(f, t, f.cross(t))
		a.palm_local = (a.hand_rest.inverse() * (t.cross(f) if a.right else f.cross(t))).normalized()
		# fingers curl towards the palm: about the thumb axis (right hand) or its opposite (left)
		var curl_axis := k if a.right else -k
		var thumb_axis := k.cross(f)      # folds the thumb across the curled fingers
		for i in sk.get_bone_count():
			var n := sk.get_bone_name(i)
			if not n.begins_with(side) or n.ends_with("_end") or n.contains("Hand"): continue
			var gr := sk.get_bone_global_rest(i).basis.orthonormalized()
			var rest_q := sk.get_bone_rest(i).basis.get_rotation_quaternion()
			if n.contains("Thumb"):
				var ax := (gr.inverse() * thumb_axis).normalized()
				a.thumbs.append([i, rest_q, ax, deg_to_rad(50.0 if n.contains("Proximal") else 40.0), false, "Thumb", Vector3.UP, 0.0])
			elif n.contains("Index") or n.contains("Middle") or n.contains("Ring") or n.contains("Little"):
				var ax := (gr.inverse() * curl_axis).normalized()
				var mx := 80.0 if n.contains("Proximal") else (95.0 if n.contains("Intermediate") else 65.0)   # MCP 90 / PIP 100 / DIP 80 max
				var chain := "Index" if n.contains("Index") else ("Middle" if n.contains("Middle") else ("Ring" if n.contains("Ring") else "Little"))
				a.fingers.append([i, rest_q, ax, deg_to_rad(mx), n.contains("Index"), chain, Vector3.UP, 0.0])
		# dedos abertos no modelo em repouso: ao agarrar juntam-se (ângulo de cada dedo até ao do meio, no plano
		# da palma), como numa mão a fechar
		var pn := (t.cross(f) if a.right else f.cross(t)).normalized()
		var mid_dir := Vector3.ZERO
		var dirs := {}
		for e in a.fingers:
			if not sk.get_bone_name(e[0]).contains("Proximal"): continue
			var ch := -1
			for j in sk.get_bone_count():
				if sk.get_bone_parent(j) == e[0]: ch = j
			if ch < 0: continue
			var d := sk.get_bone_global_rest(ch).origin - sk.get_bone_global_rest(e[0]).origin
			d = (d - pn * d.dot(pn)).normalized()
			dirs[e[0]] = d
			if e[5] == "Middle": mid_dir = d
		for e in a.fingers:
			if dirs.has(e[0]) and mid_dir != Vector3.ZERO:
				e[6] = (sk.get_bone_global_rest(e[0]).basis.orthonormalized().inverse() * pn).normalized()
				e[7] = (dirs[e[0]] as Vector3).signed_angle_to(mid_dir, pn)
		arms.append(a)

func _process_modification_with_delta(_delta: float) -> void:
	var sk := get_skeleton()
	if sk == null or arms.is_empty(): return
	if provider and provider.has_method("arm_targets"): provider.arm_targets(self, sk)
	for i in arms.size():
		if arms[i].wrap: _wrap(sk, arms[i])
		_solve(sk, arms[i], i)

## Wrapping a handle: the forearm should run square to the handle (no sideways wrist bend), so the elbow is put
## where that happens, and the hand turns around the handle to line up with the forearm (no up/down bend).
func _wrap(sk: Skeleton3D, a: Arm) -> void:
	var S := sk.get_bone_global_pose(a.upper).origin
	var t := a.grip_axis.normalized()
	var P := a.grip
	var f := P - S
	f = (f - t * f.dot(t))
	f = f.normalized() if f.length_squared() > 1e-8 else Vector3.FORWARD
	var T := P
	for it in 3:
		var palm := t.cross(f) if a.right else f.cross(t)
		T = P - f * a.grip_off.x - palm * a.grip_off.y
		var to := T - S
		var d := clampf(to.length(), absf(a.l1 - a.l2) + 0.001, a.l1 + a.l2 - 0.001)
		var dir := to.normalized()
		var x := (a.l1 * a.l1 - a.l2 * a.l2 + d * d) / (2.0 * d)
		var h := sqrt(maxf(0.0, a.l1 * a.l1 - x * x))
		var C := S + dir * x
		# circle of possible elbows: pick the one that makes (wrist - elbow) square to the handle, nearest the default
		var pole := a.pole - dir * a.pole.dot(dir)
		var u := pole.normalized() if pole.length_squared() > 1e-6 else dir.cross(Vector3.RIGHT).normalized()
		var v := dir.cross(u).normalized()
		var A := u.dot(t) * h
		var B := v.dot(t) * h
		var rhs := (T - C).dot(t)
		var Rr := sqrt(A * A + B * B)
		var th := 0.0
		# the wrist may bend sideways a little (ulnar / radial deviation): only move the elbow if it must
		var slack := a.l2 * sin(deg_to_rad(DEV_MAX))
		if a.fwd_bias < 0.0: slack = 1e9        # punho de arma: o cotovelo fica onde o polo o põe (atrás e em baixo)
		if Rr > 1e-5 and absf(A - rhs) > slack:
			var base := atan2(B, A)
			var best := 99.0
			for bound in [rhs - slack, rhs + slack]:
				var c := clampf(bound / Rr, -1.0, 1.0)
				for cand in [wrapf(base + acos(c), -PI, PI), wrapf(base - acos(c), -PI, PI)]:
					if absf(cand) < absf(best): best = cand
			th = clampf(best, -1.3, 1.3)          # never swing the elbow up above the arm
		var E := C + (u * cos(th) + v * sin(th)) * h
		a.pole = (E - C).normalized()
		var fa := T - E
		fa = fa - t * fa.dot(t)
		if fa.length_squared() > 1e-8: f = fa.normalized()
		# punho de arma: a mão segura com o pulso atrás do punho e os dedos à volta da frente (como na vida real);
		# o antebraço vem do lado, por isso os dedos rodam para a frente da arma (o pulso dobra um pouco para o lado)
		if a.fwd_bias > 0.0 and a.grip_fwd != Vector3.ZERO:
			var gf := a.grip_fwd - t * a.grip_fwd.dot(t)
			if gf.length_squared() > 1e-8: f = f.slerp(gf.normalized(), a.fwd_bias).normalized()
		# mão de apoio da espingarda: a orientação vem da arma (pose de animador), não do antebraço
		if a.side_dir != Vector3.ZERO:
			var sd := a.side_dir - t * a.side_dir.dot(t)
			if sd.length_squared() > 1e-8: f = sd.normalized()
	a.target = Transform3D(Basis(f, t, f.cross(t)), T)

## A hand with nothing to hold: straight wrist, forearm rolled to a relaxed angle.
func _solve_free(sk: Skeleton3D, a: Arm, ai: int, S: Transform3D, E: Vector3, Tc: Vector3, lb2: Basis, lg: Transform3D) -> void:
	var axis := (Tc - lg.origin).normalized()
	var hinge := axis.cross((E - S.origin).normalized())
	if hinge.length() > 0.05:
		var medial := hinge.normalized() * (-1.0 if a.right else 1.0)
		var pn0 := (lb2 * sk.get_bone_rest(a.hand).basis).orthonormalized() * a.palm_local
		pn0 = (pn0 - axis * pn0.dot(axis)).normalized()
		var roll := medial.signed_angle_to(pn0, axis)
		var want := deg_to_rad(a.free_roll * (1.0 if a.right else -1.0))
		lb2 = Basis(axis, want - roll) * lb2
	var low := Transform3D(lb2, lg.origin)
	sk.set_bone_global_pose(a.lower, low)
	var wrist := (low * sk.get_bone_rest(a.hand)).origin
	sk.set_bone_global_pose(a.hand, Transform3D((lb2 * sk.get_bone_rest(a.hand).basis).orthonormalized(), wrist))
	wrist_deg[ai] = 0.0
	twist_deg[ai] = absf(a.free_roll)
	clamped[ai] = false
	reach_err[ai] = 0.0
	for f in a.fingers:
		var amt: float = clampf(a.index if (f[4] and a.index >= 0.0) else a.curl, 0.0, 1.0)
		sk.set_bone_pose_rotation(f[0], _finger_q(f, amt, clampf(amt * 1.1, 0.0, GRIP_CLOSE)))
	for f in a.thumbs:
		sk.set_bone_pose_rotation(f[0], _finger_q(f, a.thumb, 0.0))

## Curl of each finger around a handle of radius grip_r: the handle sits across the palm where the wrap puts it
## (grip_off from the wrist, along the hand's thumb axis), so this is solved once in the hand's rest frame and
## cached; each chain bends in steps until a joint or the fingertip reaches the handle surface.
const FINGER_R := 0.0085      # half the thickness of a finger (m)
## Poses de mão feitas à mão (fração do limite de cada junta: base 80°, meio 95°, ponta 65°), como as de um
## animador: cada dedo tem a sua forma; a pega só decide quanto a mão abre por inteiro (a forma não muda), para
## nenhum dedo atravessar uma pega grossa. Por construção nenhuma junta passa do limite nem dobra ao contrário.
const POSES := {
	# mão direita no punho da arma: médio, anelar e mindinho enrolados, o mindinho um pouco mais fechado
	"grip": {"Index": [0.8, 0.85, 0.7], "Middle": [0.85, 0.88, 0.72], "Ring": [0.88, 0.9, 0.74], "Little": [0.92, 0.92, 0.75], "Thumb": [0.55, 0.45]},
	# mão esquerda por baixo do guarda-mão: dedos meio fechados a segurar de lado, polegar ao longo do cano
	"handguard": {"Index": [0.55, 0.62, 0.5], "Middle": [0.6, 0.68, 0.55], "Ring": [0.65, 0.72, 0.58], "Little": [0.7, 0.75, 0.6], "Thumb": [0.3, 0.2]},
	# pistola: a mão de apoio abraça a mão do disparo por fora, polegar para a frente ao longo da arma
	"support": {"Index": [0.7, 0.75, 0.55], "Middle": [0.72, 0.78, 0.58], "Ring": [0.75, 0.8, 0.6], "Little": [0.78, 0.82, 0.62], "Thumb": [0.18, 0.1]},
	# faca: punho fechado à volta do cabo, polegar por cima dos dedos
	"knife": {"Index": [0.92, 0.92, 0.78], "Middle": [0.94, 0.94, 0.8], "Ring": [0.95, 0.95, 0.8], "Little": [0.96, 0.95, 0.8], "Thumb": [0.7, 0.6]},
}

## abre a pose inteira (mesma forma) até nenhum ponto do dedo entrar na pega; pontos já dentro com o dedo
## direito (nó dos dedos encostado à pega) não contam
var _fit_last := [1.0, true]
func _fit_pose(sk: Skeleton3D, bones: Array, base: Array, P0: Vector3, t: Vector3, ub: Vector3, vb: Vector3, poly: PackedVector2Array, lim: float) -> Array:
	var start := sk.get_bone_global_rest(sk.get_bone_parent(bones[0][0]))
	var inside_at := func(sc: float, fr: float = FINGER_R) -> Array:
		var g := start
		var pts: Array[Vector3] = [g.origin]
		for b in bones.size():
			var e: Array = bones[b]
			var amt := float(base[mini(b, base.size() - 1)]) * sc
			g = g * Transform3D(Basis(_finger_q(e, amt, GRIP_CLOSE if e[5] != "Thumb" else 0.0)), sk.get_bone_rest(e[0]).origin)
			pts.append(g.origin)
		var seg := (pts[-1] - pts[-2]).length()
		pts.append(g * (Vector3(0, 1, 0) * seg * 0.9))
		var ins := []
		for i in range(2, pts.size()):
			for u in [0.5, 1.0]:
				var d: Vector3 = pts[i - 1].lerp(pts[i], u) - P0
				var hit := false
				if poly.is_empty():
					d -= t * d.dot(t)
					hit = d.length() < lim - FINGER_R + fr
				else: hit = _near_poly(Vector2(d.dot(ub), d.dot(vb)), poly, fr)
				if hit: ins.append(i * 2 + int(u))
		return ins
	var stuck: Array = inside_at.call(0.0)
	var sc := 1.0
	var ok := false
	while sc > 0.499:
		ok = true
		for i in inside_at.call(sc):
			if not stuck.has(i): ok = false; break
		if ok: break
		sc -= 0.05
	sc = maxf(sc, 0.5)
	if not ok:
		# pega muito grossa para este dedo: fica encostado (a pele toca, o centro do dedo nunca atravessa a arma)
		var stuck0: Array = inside_at.call(0.0, 0.0)
		ok = true
		for i in inside_at.call(sc, 0.0):
			if not stuck0.has(i): ok = false; break
	_fit_last = [sc, ok]
	var out := []
	for b in bones.size(): out.append(float(base[mini(b, base.size() - 1)]) * sc)
	return out

func _solve_curls(sk: Skeleton3D, a: Arm) -> void:
	var H := sk.get_bone_global_rest(a.hand)
	var f := a.rest_frame.x.normalized()
	var t := a.rest_frame.y.normalized()
	var palm := (t.cross(f) if a.right else f.cross(t)).normalized()
	var P0 := H.origin + f * a.grip_off.x + palm * a.grip_off.y
	var lim := a.grip_r + FINGER_R
	# contorno real da pega levado para a mão em repouso (a mão está alinhada com a pega por construção)
	var poly := PackedVector2Array()
	var ub := palm
	var vb := t.cross(palm).normalized()
	var key := "%s|%.4f|%.4f|%.4f|%s" % [a.pose, a.grip_r, a.grip_off.x, a.grip_off.y, str(a.fit_over)]
	if a.grip_hull.size() >= 3:
		var tb := a.target.basis.orthonormalized()
		var M := a.rest_frame.orthonormalized() * tb.inverse()
		for q in a.grip_hull:
			var qr := H.origin + M * (q - a.target.origin)
			poly.append(Vector2((qr - P0).dot(ub), (qr - P0).dot(vb)))
		key += "|%d|%d|%d|%d" % [roundi(poly[0].x * 400.0), roundi(poly[0].y * 400.0), roundi(poly[poly.size() / 2].x * 400.0), roundi(poly[poly.size() / 2].y * 400.0)]
	if key == a.curl_key: return
	a.curl_key = key
	a.curls.clear()
	a.fit_min = 1.0; a.fit_fail = 0; a.fit_log.clear()
	var chains := {}
	for e in a.fingers + a.thumbs:
		if not chains.has(e[5]): chains[e[5]] = []
		chains[e[5]].append(e)
	for ch in chains:
		var bones: Array = chains[ch]
		if POSES.has(a.pose) and (POSES[a.pose] as Dictionary).has(ch) and a.fit_over.has(ch):
			var bp: Array = POSES[a.pose][ch]
			var fo = a.fit_over[ch]
			for b in bones.size():
				# lista = valor de cada junta medido contra a malha da arma; número = a pose feita à mão, mais aberta/fechada
				a.curls[bones[b][0]] = clampf(float(fo[mini(b, fo.size() - 1)]) if fo is Array else float(bp[mini(b, bp.size() - 1)]) * float(fo), 0.0, 1.0)
			a.fit_log[ch] = str(fo)
			continue
		if POSES.has(a.pose) and (POSES[a.pose] as Dictionary).has(ch):
			var fit := _fit_pose(sk, bones, POSES[a.pose][ch], P0, t, ub, vb, poly, lim)
			for b in bones.size(): a.curls[bones[b][0]] = fit[b]
			a.fit_min = minf(a.fit_min, float(_fit_last[0]))
			a.fit_log[ch] = "%.2f%s" % [_fit_last[0], "" if _fit_last[1] else "!"]
			if not _fit_last[1]: a.fit_fail += 1
			continue
		var start := sk.get_bone_global_rest(sk.get_bone_parent(bones[0][0]))
		var amts := []
		amts.resize(bones.size()); amts.fill(0.0)
		# junta a junta (base, meio, ponta): cada uma dobra até o que está à frente dela tocar na pega, e a
		# seguinte continua a partir daí; o dedo fica a abraçar a pega em vez de a atravessar
		for j in bones.size():
			var hit := 1.0
			var was_in := false
			var c := 0.0
			while c <= 1.0001:
				amts[j] = c
				var g := start
				var pts: Array[Vector3] = [g.origin]
				for b in bones.size():
					var e: Array = bones[b]
					g = g * Transform3D(Basis(_finger_q(e, amts[b], GRIP_CLOSE)), sk.get_bone_rest(e[0]).origin)
					pts.append(g.origin)
				var seg := (pts[-1] - pts[-2]).length()
				pts.append(g * (Vector3(0, 1, 0) * seg * 0.9))
				var inside := false
				for i in range(j + 2, pts.size()):
					for u in [0.5, 1.0]:
						var d: Vector3 = pts[i - 1].lerp(pts[i], u) - P0
						if poly.is_empty():
							d -= t * d.dot(t)
							if d.length() < lim: inside = true
						elif _near_poly(Vector2(d.dot(ub), d.dot(vb)), poly, FINGER_R): inside = true
				if c == 0.0: was_in = inside          # já dentro com a junta direita: ignora até sair
				elif was_in: was_in = inside
				elif inside:
					hit = maxf(0.0, c - 0.0125)
					break
				c += 0.025
			amts[j] = hit
		_natural_grip(amts, ch == "Thumb")
		for b in bones.size(): a.curls[bones[b][0]] = amts[b]

## pega natural, como uma pose feita por um animador: a curva calculada pela pega só afina dentro destes limites.
## Dedos (base, meio, ponta): nunca ficam esticados a apontar para fora (era o «dedo partido» quando um dedo tocava
## na pega logo no início), e a ponta acompanha o meio como numa mão real (≈ 2/3 da curva da articulação do meio).
const GRIP_MIN := [0.45, 0.55]
static func _natural_grip(amts: Array, thumb: bool) -> void:
	if thumb:
		for i in amts.size(): amts[i] = clampf(float(amts[i]), 0.25, 0.9)
		return
	if amts.size() < 3: return
	amts[0] = clampf(float(amts[0]), GRIP_MIN[0], 1.0)
	amts[1] = clampf(float(amts[1]), GRIP_MIN[1], 1.0)
	var m := float(amts[1])
	amts[2] = clampf(float(amts[2]), 0.6 * m, minf(1.0, 0.85 * m + 0.15))

## ponto dentro do contorno (convexo) ou a menos de r de uma aresta
static func _near_poly(p: Vector2, poly: PackedVector2Array, r: float) -> bool:
	if Geometry2D.is_point_in_polygon(p, poly): return true
	for i in poly.size():
		var a := poly[i]; var b := poly[(i + 1) % poly.size()]
		if p.distance_to(Geometry2D.get_closest_point_to_segment(p, a, b)) < r: return true
	return false

const GRIP_CLOSE := 0.85
## rotação de uma junta: fecha os dedos (para junto do do meio) e dobra-a para a palma
func _finger_q(e: Array, amt: float, close: float) -> Quaternion:
	var q: Quaternion = e[1]
	if float(e[7]) != 0.0: q = q * Quaternion(e[6], float(e[7]) * close)
	return q * Quaternion(e[2], clampf(amt, 0.0, 1.0) * float(e[3]))

func _solve(sk: Skeleton3D, a: Arm, ai: int) -> void:
	var S := sk.get_bone_global_pose(a.upper)
	var T := a.target.origin
	var to := T - S.origin
	var d := clampf(to.length(), absf(a.l1 - a.l2) + 0.001, a.l1 + a.l2 - 0.001)
	var dir := to.normalized() if to.length_squared() > 1e-8 else Vector3.FORWARD
	var x := (a.l1 * a.l1 - a.l2 * a.l2 + d * d) / (2.0 * d)
	var h := sqrt(maxf(0.0, a.l1 * a.l1 - x * x))
	var pn := a.pole - dir * a.pole.dot(dir)
	if pn.length_squared() < 1e-6: pn = dir.cross(Vector3.RIGHT)
	pn = pn.normalized()
	var E := S.origin + dir * x + pn * h
	var Tc := S.origin + dir * d
	# upper arm points at the elbow
	var ub := S.basis.orthonormalized()
	var ub2 := Basis(Quaternion((ub * a.v1).normalized(), (E - S.origin).normalized())) * ub
	var up := Transform3D(ub2, S.origin)
	sk.set_bone_global_pose(a.upper, up)
	# forearm points at the wrist
	var lg := up * sk.get_bone_rest(a.lower)
	var lb := lg.basis.orthonormalized()
	var lb2 := Basis(Quaternion((lb * a.v2).normalized(), (Tc - lg.origin).normalized())) * lb
	if a.free:
		_solve_free(sk, a, ai, S, E, Tc, lb2, lg)
		return
	# wanted hand orientation
	var fd := a.target.basis.x.normalized()
	var td := a.target.basis.y
	td = (td - fd * td.dot(fd)).normalized()
	var R := Basis(fd, td, fd.cross(td)) * a.rest_frame.transposed()
	var hb := (R * a.hand_rest).orthonormalized()
	# the forearm takes the roll of the hand (the wrist itself can't roll), within its range
	var h0 := (lb2 * sk.get_bone_rest(a.hand).basis).orthonormalized()
	var q := (hb * h0.inverse()).get_rotation_quaternion()
	var axis := (Tc - lg.origin).normalized()
	var p := Vector3(q.x, q.y, q.z)
	var tw := Quaternion(axis.x * p.dot(axis), axis.y * p.dot(axis), axis.z * p.dot(axis), q.w)
	var was_clamped := false
	if tw.length_squared() > 1e-8: lb2 = Basis(tw.normalized()) * lb2
	# forearm roll measured the anatomical way: the palm against the elbow's hinge (palm facing in = 0)
	var hinge := axis.cross((E - S.origin).normalized())
	twist_deg[ai] = 0.0
	# with the elbow nearly straight the upper arm turns too (shoulder rotation), so the forearm limit only
	# applies once the elbow is bent past ~25 degrees
	if hinge.length() > 0.42:
		var medial := hinge.normalized() * (-1.0 if a.right else 1.0)
		var pn0 := (lb2 * sk.get_bone_rest(a.hand).basis).orthonormalized() * a.palm_local
		pn0 = (pn0 - axis * pn0.dot(axis)).normalized()
		var roll := rad_to_deg(medial.signed_angle_to(pn0, axis))
		twist_deg[ai] = absf(roll)
		if absf(roll) > TWIST_MAX:
			var corr := deg_to_rad(clampf(roll, -TWIST_MAX, TWIST_MAX) - roll)
			lb2 = Basis(axis, corr) * lb2
			hb = (Basis(axis, corr) * hb).orthonormalized()
			was_clamped = true
	# what is left is the wrist bending; keep it inside what a wrist can do
	var h1 := (lb2 * sk.get_bone_rest(a.hand).basis).orthonormalized()
	var sw := (hb * h1.inverse()).get_rotation_quaternion()
	var sa := rad_to_deg(sw.get_angle())
	if sa > 180.0: sa = 360.0 - sa
	if sa > WRIST_MAX:
		sw = Quaternion().slerp(sw, WRIST_MAX / sa)
		hb = (Basis(sw) * h1).orthonormalized()
		was_clamped = true
	wrist_deg[ai] = minf(sa, WRIST_MAX)
	clamped[ai] = was_clamped
	var low := Transform3D(lb2, lg.origin)
	sk.set_bone_global_pose(a.lower, low)
	var wrist := (low * sk.get_bone_rest(a.hand)).origin
	reach_err[ai] = wrist.distance_to(T)      # skeleton units
	sk.set_bone_global_pose(a.hand, Transform3D(hb, wrist))
	# fingers and thumb only hinge one way, from straight to their own limit; wrapping a handle each finger
	# curls just until it touches the handle (thick grips: less curl, never through the gun)
	if a.wrap and a.grip_r > 0.0: _solve_curls(sk, a)
	var wrapped := a.wrap and a.grip_r > 0.0
	var authored := not wrapped and not a.free and POSES.has(a.pose)
	if authored:
		a.curls.clear(); a.curl_key = ""
		for e in a.fingers + a.thumbs:
			var bp: Array = POSES[a.pose][e[5]]
			var nth := 0
			for e2 in a.fingers + a.thumbs:
				if e2[0] == e[0]: break
				if e2[5] == e[5]: nth += 1
			var fo = a.fit_over.get(e[5], 1.0)
			a.curls[e[0]] = clampf(float(fo[mini(nth, fo.size() - 1)]) if fo is Array else float(bp[mini(nth, bp.size() - 1)]) * float(fo), 0.0, 1.0)
	for f in a.fingers:
		var trig: bool = f[4] and a.index >= 0.0
		var amt: float = a.index if trig else (float(a.curls.get(f[0], a.curl)) if wrapped or authored else a.curl)
		var close := GRIP_CLOSE if (wrapped or authored) and not trig else clampf(amt * 1.1, 0.0, GRIP_CLOSE)
		if trig:
			close = 0.5
			# dedo no gatilho: base pouco dobrada, meio mais e ponta a acompanhar (forma de gancho, não um dedo reto)
			var jd := rad_to_deg(float(f[3]))
			amt = a.index * (0.75 if jd < 85.0 and jd > 70.0 else (1.35 if jd >= 85.0 else 0.9)) * float(a.fit_over.get("Trigger", 1.0))
		sk.set_bone_pose_rotation(f[0], _finger_q(f, amt, close))
	for f in a.thumbs:
		var tm: float = (float(a.curls.get(f[0], a.thumb)) if POSES.has(a.pose) else minf(float(a.curls.get(f[0], a.thumb)), maxf(a.thumb, 0.85))) if wrapped else (float(a.curls.get(f[0], a.thumb)) if authored else a.thumb)
		sk.set_bone_pose_rotation(f[0], _finger_q(f, tm, 0.0))


## (testes) lê a pose real de cada junta dos dedos e mede quanto dobra em volta do seu eixo: nunca para trás
## (< 0°) nem além do limite; e a torção fora do eixo (dedo «partido» de lado)
func finger_report(sk: Skeleton3D, a: Arm) -> Dictionary:
	var rep := {"back": 0.0, "over": 0.0, "side": 0.0}
	for e in a.fingers + a.thumbs:
		var q: Quaternion = (e[1] as Quaternion).inverse() * sk.get_bone_pose_rotation(e[0])
		if float(e[7]) != 0.0 and e[5] != "Thumb":
			# tira o fecho lateral (os dedos juntam-se), que é aplicado antes da dobra
			var best := 1e9; var qq := q
			for c in [0.0, 0.5, GRIP_CLOSE]:
				var t := Quaternion(e[6], float(e[7]) * c).inverse() * q
				var ax := t.get_axis(); var ang := t.get_angle()
				var off := 0.0 if ang < 1e-4 else rad_to_deg(ang) * (1.0 - absf(ax.normalized().dot(e[2])))
				if off < best: best = off; qq = t
			q = qq
		var ang := q.get_angle()
		var axis := q.get_axis().normalized() if ang > 1e-4 else Vector3(e[2])
		var along := rad_to_deg(ang) * axis.dot(e[2])
		var side := rad_to_deg(ang) * sqrt(maxf(0.0, 1.0 - pow(axis.dot(e[2]), 2)))
		rep.back = maxf(rep.back, -along)
		rep.over = maxf(rep.over, along - rad_to_deg(float(e[3])))
		rep.side = maxf(rep.side, side)
	return rep
