# Agent arm diagnosis (7 Dec 2026, ~00:43–01:00 Lisbon)

No Meshy spend, no regenerations, no commits. Raw meshes, 15k bakes and in-game rigs were inspected in T-pose (bind) and in idle, run, crouch and gun-hold.

## Verdict

This is a real mesh/rig bug in every posed model, not a preview-camera artefact. The raw Meshy T-pose meshes are complete: both arms, no missing side, no mid-arm amputation, no collapsing taper. The 15k bake only does what the pipeline asked — it cuts the hands at a fixed wrist X (`0.68` m / `0.612` f) and leaves a clean hole so the game's gloves can be joined. In bind pose those gloves sit on the stumps and the arms look whole.

The break appears as soon as the skeleton leaves T-pose. Sleeve and forearm vertices were weighted by nearest point on the **naked kit body**, so loose or slightly offset sleeves do not follow the arm bones. The gloves keep the kit's own hand weights and move correctly. The wrist-cut hole is left behind at the shoulder or mid-upper-arm, looking like a severed, hollow tube. Where a sleeve is still partly weighted to the arm, it stretches into a taper. A 3/4 beauty shot hides this; a close-up of the arms does not.

## Defects (all 10)

| Agent | (a) cut/severed mid-arm | (b) taper toward the end | (c) arm missing entirely | (d) clip / lean behind | Root cause | Suggested fix | Credits |
|---|---|---|---|---|---|---|---|
| Kovac | Yes — both coat sleeves left as hollow tubes; gloves hang off | Mild — undersuit tube between stump and glove | No (looks empty when you look into the sleeve hole) | Yes — one arm tucked back in idle; sleeves clip the coat | Weights (3). Raw (1) and bake (2) OK. Not a preview-only artefact (4). | Reweight sleeves to arm bones; keep game gloves | 0 |
| Hemlock | Yes — left coat sleeve is an open shell | Mild | No | Yes — sleeve flaps clip the torso | Same, plus some forearm verts weighted to `thumb_01` (9–10%) | Same reweight | 0 |
| Nyx | Yes — left sleeve is a hollow purple flap | Mild | No | Yes | Same, plus `thumb_01` weights on the forearm (15%) | Same reweight | 0 |
| Static | Yes — worst clothing breakup; jacket torn into flaps | Yes — white jacket stretches into a cone on one side | No | Yes | Same, plus almost 50/50 `upperarm`/`lowerarm` on the forearm (elbow is vague) | Same reweight | 0 |
| Sola | Yes — left yellow sleeve is a hollow tube | Yes — right sleeve tapers to a spike into the glove | No | Yes — wing rack also pulls with the spine | Same, plus a very small right wrist hole (radius 2.4 cm vs glove ~4–5 cm) | Same reweight; optional tighter wrist join | 0 |
| Bram | Yes — both sleeves torn open, gloves disconnected | Yes — dark sleeve flaps stretch | No | Yes — back panel plus sleeves clip in crouch | Same, plus 40/60 upper/lower arm weights | Same reweight | 0 |
| Kairo | Yes — left sleeve hollow-cut; right a bit better because of the blade gauntlet | Mild on the gauntlet side | No | Yes | Same, plus 36/64 upper/lower on the left forearm (the blade is bulky, so nearest-surface hits both bones) | Same reweight | 0 |
| Igna | Yes — both orange cuffs left behind; one black forearm hangs as a separate sausage | Yes — a thin leftover strap hangs off the left cuff | No | Yes | Same, plus the worst T-pose droop (wrist ~4 cm below the kit gloves) | Same reweight; optionally lower the glove join or rotate the bake arms up (still 0 cr) | 0 |
| Riot | Yes — even with bare arms: left upper arm is a hollow cut of skin, forearm gone from that shell | Mild | No in the mesh; the left forearm *looks* missing in idle because only the glove moved | Mild | Same mechanism, no loose coat needed — the cut Meshy arm shell is still offset from the skinny kit body | Same reweight | 0 |
| Tecton | Yes — both navy sleeves hollow-cut | Mild | No | Yes | Same (forearm weights are otherwise healthy, ~86% `lowerarm`) | Same reweight | 0 |

## What was ruled out

1. **Raw Meshy mesh.** After the same height scale the bake uses, every agent has both arms, hands past the wrist (9k–21k verts past the cut on each side), and a T-pose span close to the kit (`span/H` 0.90–1.06 vs kit 0.94 f / 1.02 m). No side is missing. Hemlock's 7 leftover bake islands and Nyx's 3 were tiny accessory scraps (hundreds to 3k faces), not arms.
2. **Bake/decimation holes.** Each 15k mesh has two wrist holes at the intended X, with a sensible radius (2.4–6.6 cm). No arm geometry is missing in bind pose. Igna's mid-forearm looks thin in a bin with one vertex; that is droop/pinch, not a bake hole.
3. **Preview only.** Bind-pose Blender shots look acceptable. The same GLB, in Godot, with idle / gun-hold / run / crouch, shows the hollow cuts. The earlier lineup hid it because of the 3/4 body camera.

## Recommended fix (0 credits)

Re-run a weight pass on the existing bakes in `tools/agent_rig.py` (or a one-off `agent_reweight.py`):

- Bind sleeve and forearm vertices to `upperarm_*` / `lowerarm_*` with bone envelopes, automatic armature weights, or a simple arm-volume cage around the kit skeleton in T-pose — not nearest-surface on the naked body.
- Keep the game gloves and their original kit weights, so gun grips stay.
- Leave coat tails and capes on the spine; only the arm *volumes* should follow the arm bones.
- Re-pack the 10 GLBs. No Meshy call, no new concept images.

Optional 0-credit follow-ups: cut the Meshy mesh further out (closer to the fingers) so more of the original cuff stays; or keep the Meshy hands and drop the glove swap, at the cost of weaker gun grips.

A new 30-credit Meshy generation would not fix this on its own — the raw models are already fine.

## Image paths

- Contact sheet: `/workspace/turf-notes/agents/arm_check/overview.png`
- Per agent: `/workspace/turf-notes/agents/arm_check/<key>_arms.png` (raw T-pose, baked stumps, rigged bind, gun-hold, idle arms front, idle arms back)
- Extra frames (idle, run, crouch, gun, close-ups, Blender bind/raw): `/workspace/turf-agents/arm_diag/frames/`
- Numbers: `/workspace/turf-agents/arm_diag/measure.json`
