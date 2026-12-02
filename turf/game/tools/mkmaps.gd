extends SceneTree
const SIDES = {"Left":["L","l"], "Right":["R","r"]}
func _init():
	var prof = SkeletonProfileHumanoid.new()
	var maps = {
		"ual1": {"Root":"root","Hips":"DEF-hips","Spine":"DEF-spine.001","Chest":"DEF-spine.002","UpperChest":"DEF-spine.003","Neck":"DEF-neck","Head":"DEF-head"},
		"ual2": {"Root":"root","Hips":"pelvis","Spine":"spine_01","Chest":"spine_02","UpperChest":"spine_03","Neck":"neck_01","Head":"Head"},
		"kenney": {"Hips":"Hips","Spine":"Spine","Chest":"Chest","UpperChest":"UpperChest","Neck":"Neck","Head":"Head"},
	}
	for side in ["Left","Right"]:
		var L = SIDES[side][0]; var l = SIDES[side][1]
		var u1 = {"Shoulder":"DEF-shoulder.%s","UpperArm":"DEF-upper_arm.%s","LowerArm":"DEF-forearm.%s","Hand":"DEF-hand.%s",
			"ThumbMetacarpal":"DEF-thumb.01.%s","ThumbProximal":"DEF-thumb.02.%s","ThumbDistal":"DEF-thumb.03.%s",
			"IndexProximal":"DEF-f_index.01.%s","IndexIntermediate":"DEF-f_index.02.%s","IndexDistal":"DEF-f_index.03.%s",
			"MiddleProximal":"DEF-f_middle.01.%s","MiddleIntermediate":"DEF-f_middle.02.%s","MiddleDistal":"DEF-f_middle.03.%s",
			"RingProximal":"DEF-f_ring.01.%s","RingIntermediate":"DEF-f_ring.02.%s","RingDistal":"DEF-f_ring.03.%s",
			"LittleProximal":"DEF-f_pinky.01.%s","LittleIntermediate":"DEF-f_pinky.02.%s","LittleDistal":"DEF-f_pinky.03.%s",
			"UpperLeg":"DEF-thigh.%s","LowerLeg":"DEF-shin.%s","Foot":"DEF-foot.%s","Toes":"DEF-toe.%s"}
		for k in u1: maps["ual1"][side+k] = u1[k] % L
		var u2 = {"Shoulder":"clavicle_%s","UpperArm":"upperarm_%s","LowerArm":"lowerarm_%s","Hand":"hand_%s",
			"ThumbMetacarpal":"thumb_01_%s","ThumbProximal":"thumb_02_%s","ThumbDistal":"thumb_03_%s",
			"IndexProximal":"index_01_%s","IndexIntermediate":"index_02_%s","IndexDistal":"index_03_%s",
			"MiddleProximal":"middle_01_%s","MiddleIntermediate":"middle_02_%s","MiddleDistal":"middle_03_%s",
			"RingProximal":"ring_01_%s","RingIntermediate":"ring_02_%s","RingDistal":"ring_03_%s",
			"LittleProximal":"pinky_01_%s","LittleIntermediate":"pinky_02_%s","LittleDistal":"pinky_03_%s",
			"UpperLeg":"thigh_%s","LowerLeg":"calf_%s","Foot":"foot_%s","Toes":"ball_%s"}
		for k in u2: maps["ual2"][side+k] = u2[k] % l
		var kn = {"Shoulder":"Shoulder","UpperArm":"Arm","LowerArm":"ForeArm","Hand":"Hand",
			"ThumbProximal":"HandThumb1","ThumbDistal":"HandThumb2",
			"IndexProximal":"HandIndex1","IndexIntermediate":"HandIndex2","IndexDistal":"HandIndex3",
			"UpperLeg":"UpLeg","LowerLeg":"Leg","Foot":"Foot","Toes":"Toes"}
		for k in kn: maps["kenney"][side+k] = side + kn[k]
	for name in maps:
		var bm = BoneMap.new()
		bm.profile = prof
		for k in maps[name]: bm.set_skeleton_bone_name(k, maps[name][k])
		ResourceSaver.save(bm, "res://assets/anims/map_%s.tres" % name)
	quit()
