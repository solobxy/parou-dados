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
				a.thumbs.append([i, rest_q, ax, deg_to_rad(50.0 if n.contains("Proximal") else 40.0)])
			elif n.contains("Index") or n.contains("Middle") or n.contains("Ring") or n.contains("Little"):
				var ax := (gr.inverse() * curl_axis).normalized()
				var mx := 80.0 if n.contains("Proximal") else (95.0 if n.contains("Intermediate") else 65.0)   # MCP 90 / PIP 100 / DIP 80 max
				a.fingers.append([i, rest_q, ax, deg_to_rad(mx), n.contains("Index")])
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
		sk.set_bone_pose_rotation(f[0], f[1] * Quaternion(f[2], amt * f[3]))
	for f in a.thumbs:
		sk.set_bone_pose_rotation(f[0], f[1] * Quaternion(f[2], clampf(a.thumb, 0.0, 1.0) * f[3]))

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
	# fingers and thumb only hinge one way, from straight to their own limit
	for f in a.fingers:
		var amt: float = clampf(a.index if (f[4] and a.index >= 0.0) else a.curl, 0.0, 1.0)
		sk.set_bone_pose_rotation(f[0], f[1] * Quaternion(f[2], amt * f[3]))
	for f in a.thumbs:
		sk.set_bone_pose_rotation(f[0], f[1] * Quaternion(f[2], clampf(a.thumb, 0.0, 1.0) * f[3]))
