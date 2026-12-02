extends SceneTree
# Builds res://assets/anims/lib.res from the retargeted Quaternius UAL1/UAL2 libraries.
const PICK = {
	"ual1": {"Idle_Loop":"idle","Walk_Loop":"walk","Jog_Fwd_Loop":"jog","Sprint_Loop":"sprint","Jump_Start":"jump_start","Jump_Loop":"jump_loop","Jump_Land":"jump_land",
		"Driving_Loop":"drive","Pistol_Idle_Loop":"pistol_idle","Pistol_Aim_Neutral":"pistol_aim","Pistol_Shoot":"pistol_shoot","Pistol_Reload":"pistol_reload",
		"Interact":"interact","PickUp_Table":"pickup","Sitting_Idle_Loop":"sit","Sitting_Enter":"sit_enter","Sitting_Exit":"sit_exit","Death01":"death","Hit_Chest":"hit",
		"Punch_Jab":"punch","Punch_Cross":"punch2","Crouch_Idle_Loop":"crouch","Crouch_Fwd_Loop":"crouch_walk","Dance_Loop":"dance","Idle_Talking_Loop":"talk","Fixing_Kneeling":"kneel_fix","Roll":"roll","Walk_Formal_Loop":"walk_formal","Push_Loop":"push"},
	"ual2": {"Farm_PlantSeed":"plant","Farm_Watering":"water","Farm_Harvest":"harvest","Idle_TalkingPhone_Loop":"phone","Consume":"eat","Walk_Carry_Loop":"carry","OverhandThrow":"throw","Idle_FoldArms_Loop":"fold_arms","Yes":"yes","Idle_No_Loop":"no","Chest_Open":"open_chest","Hit_Knockback":"knockback","LayToIdle":"get_up"},
}
func _init():
	var lib = AnimationLibrary.new()
	for src in PICK:
		var sc = load("res://assets/anims/%s.glb" % src).instantiate()
		var ap: AnimationPlayer = sc.get_node("AnimationPlayer")
		for a0 in PICK[src]:
			var a: String = a0
			if not ap.has_animation(a): a = a0.trim_suffix("_Loop")
			if not ap.has_animation(a): print("MISSING ", src, " ", a0); continue
			var an: Animation = ap.get_animation(a).duplicate(true)
			an.loop_mode = Animation.LOOP_LINEAR if a0.ends_with("_Loop") else Animation.LOOP_NONE
			# drop Root bone motion: we move the CharacterBody ourselves
			for t in range(an.get_track_count() - 1, -1, -1):
				var p := str(an.track_get_path(t))
				if p.ends_with(":Root"): an.remove_track(t)
			lib.add_animation(PICK[src][a0], an)
		if src == "ual1": print("track0 ", ap.get_animation("Idle").track_get_path(0))
		sc.free()
	print("anims ", lib.get_animation_list().size())
	ResourceSaver.save(lib, "res://assets/anims/lib.res", ResourceSaver.FLAG_COMPRESS)
	quit()
