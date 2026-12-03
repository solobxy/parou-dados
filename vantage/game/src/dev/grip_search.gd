extends Node3D
## Procura a pose da pistola (rotação do pivô e pega da mão esquerda) que respeita os limites do braço.
func _ready() -> void:
	var cam := Camera3D.new(); add_child(cam)
	var va := ViewArms.new(Data.agent_by_key["kairo"].look)
	cam.add_child(va); va.set_process(false)
	var base: Dictionary = ViewArms.SPEC["pulse"].duplicate(true)
	var best := []
	for ry in [0.0, 6.0, 12.0, 18.0]:
		for rz in [0.0, -10.0, 10.0]:
			for ax in [-0.3, 0.0, 0.3]:
				for lx in [-0.01, -0.025]:
					for ly in [-0.08, -0.095]:
						var sp := base.duplicate(true)
						sp.rot = Vector3(2, ry, rz)
						sp.l = [Vector3(lx, ly, 0.012), Vector3(ax, 0.97, -0.24).normalized()]
						ViewArms.SPEC_OVERRIDE = sp
						va.key = "pulse"; va._set_item()
						var worst := 0.0
						var clamped := false
						for ph in ["idle", "walk", "sprint", "kick", "crouch", "look", "reload", "inspect"]:
							va.hv = 0.0; va.sprinting = false; va.crouching = false; va._kick = 0.0; va._reload = -1.0; va._inspect = -1.0; va._lag = Vector2.ZERO; va._bob = 0.0
							match ph:
								"walk": va.hv = 3.4; va._bob = 1.3
								"sprint": va.hv = 6.0; va.sprinting = true
								"kick": va._kick = 1.0
								"crouch": va.crouching = true
								"look": va._lag = Vector2(0.08, -0.08)
								"reload": va._reload = 0.3; va._reload_len = 1.75
								"inspect": va._inspect = 0.4
							va._place_item(); va.av.skel.advance(0.0)
							await get_tree().process_frame
							for i in 2:
								worst = maxf(worst, va.rig.twist_deg[i])
								if va.rig.clamped[i] or va.rig.reach_err[i] * va.av.model.scale.x > 0.02 and not (i == 1 and ph == "reload"): clamped = true
						best.append([0 if not clamped else 1, worst, sp.rot, sp.l])
	best.sort_custom(func(a, b): return a[0] < b[0] or (a[0] == b[0] and a[1] < b[1]))
	for i in 6: print("GRIP ", best[i])
	get_tree().quit()
