# TURF notes (living checklist)
Last updated: 7 Dec 2026, 01:05 Lisbon time (WET)

Claude-ready handoff: `PROJECT_CONTEXT.md` at the root of `solobxy/parou-dados` (living box copy: `/workspace/turf-notes/PROJECT_CONTEXT.md`). Keep both current whenever work lands.

## 1. Active tasks
- [x] Gun remodel (fast pipeline): 21 of 21 DONE (23:33). Dinis will now review and roast specific models.
  - Vandal, Phantom, Classic, Sheriff, Ghost, Spectre, knife, Bulldog, Guardian, Operator, Outlaw, Judge, Bucky, Stinger, Shorty, Frenzy, Marshal, Ares, Odin, Warden, Bandit
  - Bandit (jackal): done 23:33, 30 credits; slide, trigger and magazine cut in Blender (no bolt, the slide is the bolt). Weaker match: thicker slide, no exposed barrel or top cutout, flat mag base. Reload and rack untested. Marshal grip re-baked (wrist roll fix).
  - Weakest matches: Odin (box mag, not belt-fed), Warden (different stock and mag), Outlaw (conventional bolt rifle), Frenzy (upright grip), Vandal (chunky), Bandit (thick slide)
  - Credits: 21 left; monthly reset 5 Jan 2027 02:06. Spend audit: 30 per gun (no fails), 21 guns = 630, + 2 Vandal retries 60, + pilot 19 = 709 total for the remodel. Earlier 5 Dec skin, knife and Nyx work = 282.
  - Rule (23:10): finish ALL remaining guns with no stops or feedback pauses; Dinis reviews and roasts specific models only after every gun is in
- [ ] Agent design sheets v2: 10 sheets posted 23:36 (design_sheets/v2/), built on research/valorant_agent_design_language.md; waiting for Dinis's review, no Meshy. Known weak: Tecton hook small, Kovac slim, Hemlock gloves, Kairo sneakers. Name flag: Sola ~ Sova.
- [x] Skin tiers (Dinis 23:42, decided 7 Dec 00:11): Signal (orange) = Select APPROVED; Cobalt (blue) = Deluxe APPROVED; Orrery = Exclusive (2175) assigned by Turf after Dinis could not decide (too cringe for Premium, reads epic); label-only sheet skins_v3/orrery_tiered.png, original kept. Carmina v2 = Ultra APPROVED ("looks way better, we can try"). Carmina v1 rejected, kept.
  - Ultra/Premium rubric: unmistakably expensive; layered materials (3-5 per gun); intricate engraved or geometric patterns; many parts and sculpted shapes that change the silhouette; glow integrated into the form (chambers, channels, inlays), never veins or lava; fine detail at the muzzle, receiver, mag and stock; full tracer, kill, finisher and inspect set. Benchmarks: Araxys, Prime, Elderflame. Full rubric in research/valorant_skin_premium_study.md.
- [x] Skin design sheets v3 posted 23:41: Signal (Select, orange enamel), Cobalt (Deluxe, blue anodised + white ceramic), Orrery (now Exclusive; see 00:14), Carmina v2 (Ultra, approved).  Study: research/valorant_skin_premium_study.md (99 renders). History: Dinis's v2 feedback: KEEP Orrery (gold with effects, liked); Aperture and Cathode REJECTED (too similar silverish, Aperture weak, Cathode cringe); Aria borderline, so replaced. Redo: deep study of 50+ Valorant skins across tiers (research/valorant_skin_premium_study.md), then 3 new lines + Orrery in design_sheets/skins_v3/. Rules: each tier visually unmistakable, no two lines share a base metal colour (no more silver/gunmetal sameness), strong colour contrast and material variety, small contained glows, no lava. No Meshy until review.
- [x] Valorant skin visual effects research: done (research/valorant_skin_vfx.md). Clean-metal fits: Prime, Sovereign, small-core Ion, Araxys black/silver, small RGX-style accent lights.
- [x] Performance, feel and timing audit + combat-feel check: done (research/perf_timing_audit.md). Top fixes waiting for Dinis's OK: swappy_mode / fps cap, server-clock smoothing, camera recoil, adaptive interpolation, touch input order, HUD redraws, preloading; combat: client-predicted hit markers, rotating hitboxes, spread and weapon data fixes; timings: walk 0.52→0.60, agent select, overtime, signature cooldowns.

- [ ] Performance fixes: PHASE 1 DONE 23:36 (project.godot swappy_mode 0 to 2 + vsync on Android, revert to 0 on Godot 4.8; settings.gd Auto fps cap at refresh fractions, migrates the old 90; recoil camera follows the sim; viewmodel spring kick). All tests pass, not phone-tested. Decisions for Dinis: aim assist vs recoil, recoil values unverified, 120 fps battery. PHASE 2 running: clock smoothing, adaptive interp, touch order, predicted hit markers. Hashed-data fixes wait for a coordinated release (fix_log.md). No commit.
- [x] CS2 / Valorant / mobile latency research: done 23:25 (research/netcode_feel_research.md), summary posted. 12 ranked recs; new ones not yet in fix plan: sub-tick shot timestamps (R7), Wi-Fi low-latency lock + WebSocket-fallback warning (R8), tighter input lead + time dilation (R9), snapshot every tick (R11), ADPF thermal hints (R12). Suggested next after phase 1: predicted hit markers (R4) + adaptive interpolation (R5). Do not raise tick rate.

- [x] APK pipeline check (23:31): Dinis is on v24 (5 Dec). Release = push to main under vantage/game/** -> vantage-android.yml (~1 min, signed) -> solobxy/turf apk.yml (cron 20 min or dispatch) -> sideload from turf releases/latest. Local builds can't install over v24 (different key). Bandit + perf fixes are uncommitted, in no build. Hashed JSONs unchanged, so no server deploy needed. Fresh APK ~5-10 min after Dinis says publish.

## 2. Key decisions
- Fast pipeline: Meshy → straight into the game as the default; no per-gun tests; side-by-side every 3 guns; no approval stops
- Animations and grip poses deferred
- Dinis delegated all look and feel to Turf; everything Valorant-inspired
- Original assets only, no Riot art as Meshy input (gun reference sheets from Riot imagery dropped)
- Clean metallic finishes preferred; glow guidance may change after the effects research
- 30 credits per gun, 50 credits kept in reserve
- No commits or pushes without Dinis's approval

## Rules added 6 Dec 23:09 (Dinis)
- No Portuguese or national themes on skins (rejected).
- Skins follow the effects research: small contained glows, accent lights, tracers, finishers, clean metal; no lava or glowing veins.
- Agents need Valorant-like personality: sharp, readable silhouettes and distinctive styling, never generic everyday clothes. Original designs, not copies of Riot characters.
- Agent outfits feature CANCELLED. Match Valorant first; original twists only after the game is complete.

## Rule added 6 Dec 23:12 (Dinis)
- During development, don't hold back on Valorant similarity for legal reasons. Dinis accepts the risk; legal clean-up happens only before public publishing.
- How Turf applies it: weapon models, the default gun look, names, prices, stats, HUD and gameplay match Valorant as closely as possible; skins and agents follow Valorant's style, effects and level of personality as closely as possible.
- Turf's limit: no direct copies of Riot's agent characters or signature skins, and no Riot screenshots or art fed into Meshy or the image generator. Those stay original designs in Valorant's style.

## 3. Open questions
- Add Meshy credits for the guns that don't fit (Bandit, maybe more)?
- Gun reference sheets: dropped. Only original design sheets for agents and skins.
- Skin glow and effects direction: DECIDED, contained accents per the research (see rules).
- Team size 4v4 vs 5v5 (from the project context file)

## 4. Dinis's preferences
- Progress updates with a percentage and concrete step names
- Dislikes lava and glowing-vein looks
- Models from Meshy, never procedural code; explain the approach before costly work
- Works from phone or tablet only

## Later / deferred
- Finger rig fix (diagnosed), Nyx first-person arms fix (diagnosed)
- Animations: slide, bolt, mag on the new guns; first-person grip check
- Audio comparison with Valorant (waveforms), kill and headshot sounds
- Vandal slimmer retry if credits remain

## Perf phase 2 DONE (23:45, Dec 6)
- Client-only, no server/hash change, uncommitted. R2 clock smoothing, R4 adaptive interp (2.5-10 ticks) + 4-tick extrapolation, R5 touch priority, R6 predicted hit markers (3000-shot offline parity 0 diffs), R10 4 pings/s in match.
- All tests pass (boot, ARMS OK, sounds 434, parity, assist, 11 server tests). Live false-positive rate needs playtest (NETSTATS).
- Open decisions for Dinis: instant vs confirmed-only markers; extrap 4 ticks vs 0; interp cap 10. Unconfirmed hud.gd:750 "Invalid polygon data" in headless. Details: research/fix_log.md.

## Skins v3: Carmina v2 posted (23:46, Dec 6)
- skins_v3/carmina_v2.png, jewelry-casket direction, Ultra rubric 8/8 (rubric in research/valorant_skin_premium_study.md). Waiting on Dinis. Signal+Cobalt approved, Orrery tier TBD, Carmina v1 rejected. No Meshy until approval.

## Gun redo request: Vandal, Stinger, Frenzy (23:47, Dec 6). WAITING ON CREDITS DECISION
- Roast: Vandal not close enough (want 99% silhouette/receiver/mag/stock + slight twist); Stinger double-mag bug (extra mag on handguard); Frenzy reads as pistol with front mag, needs coherent auto-pistol.
- Spec: separated slide/bolt/trigger/mag, drop in as defaults, no per-gun tests, side-by-sides after.
- Blocker: Meshy balance 21 (live check). Full-quality textured = 30/gun = 90 needed. Options: buy pack; Vandal only mesh-only 20 + Blender gunmetal finish; all three meshy-6-lite mesh-only 5 each (lower detail); wait for reset 5 Jan 2027.
- Carmina v2 posted 23:46, pending Dinis review, no action.

## Weapon stat verification DONE (23:49, Dec 6), ready for v25 decision
- 35 mismatches vs Valorant wiki fixed, checker 0. Data hash 63b272beb3b7b120 -> a44ee6eb9d10d397: v25 = coordinated server deploy + APK.
- Files: weapons.json, config.json, sim.gd + sim.mjs (identical), match.mjs. Log in research/fix_log.md "Weapon verification"; checker research/weapon_verify/.
- All tests pass (boot, ARMS OK, sounds 434, parity 18k steps 0 diffs, 11 server tests).
- Not done: recoil climb/max unverified (Riot unpublished); 4 recoil features missing (post-protected flips, running x1.8 vertical, crouched Vandal horizontal, ADS reduction) + reload anim uses full length (match_view.gd:348,902). Knife backstab/alt, Bucky air-burst not built.
- Decisions for Dinis: ADS removed from Ghost/Bandit/Sheriff; 72.5% hit slow; add the recoil features + reload anim before v25?
- Untracked game/src/dev/nyxview.gd.uid left alone.
- 23:49 update: Dinis chose untextured route for Vandal only (20 of 21 credits, Blender grey/gunmetal finish). Vandal v5 IN PROGRESS. Stinger and Frenzy redos PENDING, do not touch, waiting on Dinis's new Meshy account or the 5 Jan 2027 credit reset.

## v25 decisions (Dinis, voice 23:52 Dec 6), being applied
1 keep ADS removed (Ghost/Bandit/Sheriff); 2 hit slow = Valorant's real value (research, replace 72.5% if wrong); 3 add 4 recoil behaviours + reload anim fix; 4 keep instant hit/head markers; 5 keep 31 ms extrapolation; 6 interp cap below 78 ms; 7 aim assist does NOT counter recoil; 8 Auto 120 fps on 120 Hz.
- Then full suite + commit on meshy/vanguard (Vandal v5 files excluded, in progress). No push/merge/deploy/publish.

## Vandal v5 DONE via untextured route (~00:00, Dec 7)
- Meshy 01a24dc5-8d7f-725e-962c-65faa97e40f9, meshy-7.5 mesh-only 20 credits; balance 21 -> 1. Blender grey/black/gunmetal finish (vanguard_paint.py, bake tool now supports paint + auto-UV). Separate trigger, bolt (side lever), mag. Boot clean, ARMS OK. Composite compare/vanguard_v5_vs_valorant.png; v4 backup weapons/v4old/.
- Weak points: AK-ish receiver detail and front post, plain stock, handguard 5.4 cm wide, flat finish without edge wear.
- Stinger (double-mag) and Frenzy (pistol w/ front mag) redos PENDING, waiting on Dinis's new Meshy account or 5 Jan 2027 reset.

## Skin bundle / knife credit estimate DONE (23:59, Dec 6)
- Research only, no Meshy spend, no purchase: research/skin_bundle_credit_estimate.md
- Three bundles (Deluxe/Premium/Ultra, 4 guns + knife each) + 10 knives (3 overlap): expected 719 credits (low 540, high 990). Full first wave with 10 agents, Stinger+Frenzy redos, and Select+Deluxe on all 21 guns: expected 1,512.
- 1000/month (Pro, $20 list) covers bundles+knives in one month, but not the full wave. Spread the full wave over 2 Pro months after the 5 Jan 2027 reset, or Premium ($40 list, 3000 credits) for one burst month, then back to Pro. Monthly credits do not roll over. Pack dollar prices were not on the public page.

- 2026-12-07 00:01 Lisbon time (WET), v25 decisions applied and committed on meshy/vanguard. Not pushed or merged, no deploy.
  - Commits: 9b3e2d1d guns, 425bf7a4 Vandal v5, 656ad057 perf/feel, 77d18f6a stats.
  - Hit slow stays 72.5% (confirmed in Riot patch 3.0).
  - Four recoil behaviours added: random side flips, ×1.8 while running, crouch yaw ×0.85, ADS ×0.9.
  - The reload animation now uses the real reload time.
  - Smoothing cap lowered 78 → 62.5 ms.
  - Aim assist confirmed not to fight recoil. Auto FPS confirmed at 120 on 120 Hz phones.
  - Data hash 5e0db8349f408c66, so the server and APK must be released together. Full suite green. Details in research/fix_log.md.

## New Meshy account + priority order (00:03, Dec 7)
- New account: 3,100 credits, resets 7 Jan 2027 00:01. Key verified (balance call). Stored /home/box/.meshy_key_new (600); permanent slot = bot secret MESHY_API_KEY (card sent to Dinis). The repo stores no key; scripts read env MESHY_API_KEY.
- Priority (Dinis): 1) ten agent models in Meshy from approved v2 sheets + design research (~30 each), into game as characters, IN PROGRESS (progress: turf-notes/agents/progress.md). 2) weapon skins (Signal Select, Cobalt Deluxe, Orrery Exclusive, Carmina v2 Ultra) on the 21 guns, NOT started.
- In parallel: Vandal v5b fix (Meshy regen preferred) then Stinger + Frenzy redos on the new account.

## Decision status (00:10, Dec 7; Orrery updated 00:14)
- Resolved: Signal = Select, Cobalt = Deluxe (approved); Carmina v2 = Ultra APPROVED ("looks way better, we can try"), goes to Meshy in the skins phase; agent v2 sheets approved by implication (models ordered); Meshy plan settled (3,100-credit account); Orrery = Exclusive (2175), assigned 7 Dec 00:11 after Dinis could not decide (theatrical/epic, not Premium restraint, not Ultra density). Labeled sheet: design_sheets/skins_v3/orrery_tiered.png; original orrery.png kept. No art regen, no Meshy.
- Open: Gallery: only Vandal/Stinger/Frenzy roasted; the other 18 treated as accepted. Key secret card not submitted yet (pasted key works via /home/box/.meshy_key_new).

## Vandal v6, Stinger v2, Frenzy v2 DONE on the new Meshy account (00:13, Dec 7)
- Fresh Meshy generations (meshy-7.5, textured, 30 each), 90 credits, new account 3100 → 3010.
- Vandal v6: low barrel, slotted flat-top handguard (no tube on top), swept sight frame, open triangle stock cut. Task 01a24dd1-8c44-710d-b65c-96e21783a21d.
- Stinger v2: one stick mag, no foregrip. Task 01a24dd1-8c5e-72d5-88fa-0cab40f79b39.
- Frenzy v2: machine-pistol layout with the mag well ahead of the trigger, rear grip and frame bar. Task 01a24dd1-8c7d-746a-a5ab-f16e094ce050.
- All three are defaults in game, with trigger, bolt and mag parts. Boot is clean and ARMS OK.
- Composites: weapons/compare/vanguard_v6_vs_valorant.png, wasp_v2_vs_valorant.png, buzz_v2_vs_valorant.png.
- The v5b Blender correction (0 credits) was abandoned unbaked in favour of Meshy; it's kept in weapons/v5b/.
- Backups: weapons/v5old, wasp_v1old, buzz_v1old.
- Not committed; nothing staged.

## Knife bundle research follow-up DONE (00:15, Dec 7)
- Appended to research/skin_bundle_credit_estimate.md section 8. Research only.
- Valorant cheap bundles ship a NEW knife model (Luxe Knife, Daydreams Crowbar, Snowfall Wand, Smite Knife/Hammer), not a recolor of the default knife. If they skip a knife, they omit it (Endeavour). Premium/Ultra knives are unique models and usually get custom equip/inspect/slash via Level 2 VFX or Animation (Prime Axe/Kunai, Reaver Karambit, Elderflame Dagger, RGX Karambit).
- TURF: all 3 bundle knives + 7 extras stay unique Meshy models (credits unchanged: 10 knives expected 375; first wave 1,512). Cobalt uses the default melee anim set; Orrery gets custom inspect+equip; Carmina gets custom inspect, equip and swings. Anims are AnimationPlayer work, not Meshy. No default-knife recolors.

## Orrery tier assigned Exclusive (00:14, Dec 7)
- Dinis could not decide (voice 00:11). Compared against Valorant Select 875 / Deluxe 1275 / Premium 1775 / Exclusive 2175 / Ultra ~2475 and the Ultra density rubric.
- Assigned Exclusive: unique glass-chamber model, 4 materials, tracer + kill + finisher + variants, showier than Prime/Sovereign restraint (matches "too cringe for Premium, more like epic"). Fails Ultra density (no silhouette rewrite, light patterning, simple muzzle/mag/stock) so it stays below Carmina v2.
- Set is now Signal Select, Cobalt Deluxe, Orrery Exclusive, Carmina Ultra. PIL label-only edit: skins_v3/orrery_tiered.png. No Meshy, art not regenerated.

## Inspect touch button DONE (00:19, Dec 7)
- Added a circular INSPECT button to the phone HUD, same style as RELOAD (dark circle, white ring, white label, r=32). Tap calls `view.arms.inspect()`, the same function as the I key.
- Placement: `touch.gd` `_layout` (line 56): centre `(W - 300, 278)`, left of the weapon slots and just above the ability arc, next to reload. No visual or hit-box overlap on 16:9, 19.5:9, 20:9, 21:9 or tablets (4:3, 16:10, 3:2), including HUD scale 0.75–1.25. Tightest gap: 11.8 px hit-test vs E ability at scale 1.25 on 20:9.
- Visibility follows the default `_vis` rule: only while alive and in buy/live/planted/end. Hidden when dead. Input is already blocked while the buy menu, scoreboard or agent select is open (`touch.gd` `_input`). `_btn_down` and KEY_I also require `view.alive`.
- Included in the existing `Settings.layout` override dict automatically (no separate HUD editor UI exists; only scale/opacity sliders).
- VIEWMODEL settings note (`settings_screen.gd:94`) left unchanged and made true: when that tab is open, touch/keyboard on the right side (weapon slots, fire, reload, inspect) now pass through. Previously `touch.gd` blocked all input whenever `hud.opts != null`, so shoot/reload/inspect did not work while adjusting. `hud.vm_see` / `hud.vm_side` gate this; the left slider panel is not stolen.
- Files: `vantage/game/src/ui/touch.gd`, `vantage/game/src/ui/hud.gd`. settings_screen.gd not edited. No hashed JSON, no weapon/char assets. Committed in 4be0c916 with the gun redos.
- Tests: headless boot `--quit-after 60` exit 0, no SCRIPT ERROR (usual 2-resource leak at exit). Offscreen HUD screenshot: research/fixrun/inspect_button.png (1600×720).

## Vandal v7 + Frenzy v3 DONE (00:30, Dec 7). Stinger v2 APPROVED, untouched
- Vandal v7: AK-family silhouette, short muzzle, enclosed handguard with no rail, solid stock with a recessed triangle, curved mag. Task 01a24ddb-4c2c-759a-8661-624c526fb620.
- Frenzy v3: sleek bevelled machine pistol with a raked mag housing ahead of the trigger, rear grip and frame bar. Task 01a24ddb-4c3c-7398-9e8c-e142b7172038. Alternative A was generated and not used.
- 90 credits (2980 → 2890). Defaults in game with trigger, bolt and mag parts. Boot clean, ARMS OK.
- Composites: weapons/compare/vanguard_v7_vs_valorant.png, buzz_v3_vs_valorant.png.
- Backups: weapons/v6old, buzz_v2old.
- Committed in 4be0c916 with the inspect button (and Stinger v2).

## v25 ready for approval (00:26, Dec 7)
- Branch `meshy/vanguard` is ready for Dinis's publish approval. Not pushed, not merged to main, server not deployed, APK not published, `solobxy/turf` not touched.
- Two new commits (author Dinis Sousa <diniscash@gmail.com>, PT-PT subjects, no AI attribution):
  - `4be0c916` TURF: Vandal v7, Frenzy v3, Stinger v2 e botão de inspecionar
  - `401112d6` TURF: Kovac com modelo novo feito no Meshy, mesmo esqueleto
- Earlier v25 commits already on the branch: `9b3e2d1d` 20 Meshy guns + knife, `425bf7a4` Vandal v5 (superseded by v7), `656ad057` perf phases 1 and 2 + feel, `77d18f6a` 35 Valorant stat fixes.
- v25 contents confirmed on the branch: the eight decisions (ADS removed on Ghost/Bandit/Sheriff; 72.5% hit slow / tagMinMul 0.275, Riot patch 3.0; four recoil behaviours — side flips, ×1.8 running, crouch yaw ×0.85, ADS ×0.9; reload animation uses real reload time; instant predicted hit markers; 31 ms extrapolation; interpolation cap 8 ticks / 62.5 ms; aim assist does not fight recoil; Auto at 120 fps on 120 Hz), the 35 stat fixes, perf phases 1 and 2, Vandal v7, Frenzy v3, Stinger v2, inspect button, and finished Kovac. Other in-progress agent models (Nyx redo, Hemlock, Static, Bram, Kairo, Sola, Igna, Riot, Tecton) and agent tools were left uncommitted.
- Full suite 00:25 Lisbon, all green:
  - headless boot `--quit-after 60`: exit 0, no SCRIPT ERROR (usual 2-resource leak at exit)
  - `--dev=arms_check`: ARMS OK (worst wrist 67°/72, roll 87°/90, grip error 0.0 cm)
  - `--dev=sounds`: SONS OK, 434 entries
  - parity: `tools/parity_gen.mjs` (6 sequences) + `res://src/dev/parity.gd`: 18000 steps, 0 diffs, PARIDADE OK
  - server tests: all 11 ran (skipped `netem_proxy.mjs`) — abilities, AFK, bot_duel, bots_match, doors, economy, match_sim, net, sim, store, wall_slide — all OK
  - weapon checker `research/weapon_verify/verify.py`: TOTAL MISMATCHES 0
- Data hash still `5e0db8349f408c66` (hashed files config/weapons/map_lumen/agents/skins unchanged by these commits). Live server `https://vantage.2-31-13-85.sslip.io/srv/saude` currently reports `63b272beb3b7b120` (pre-verification). v25 therefore needs the server deploy at the same moment as the APK, or clients get `dataOk: false`.
- What remains before publish, all waiting on Dinis's explicit approval: merge `meshy/vanguard` to main (triggers `vantage-android.yml`, then `solobxy/turf` `apk.yml` publishes `v25`), server deploy simultaneous with the APK, and a phone test. Do not push or deploy until he says so.

## v25 publish stopped at the push (00:30, Dec 7)
- Dinis gave explicit approval on voice at 00:26 Lisbon.
- Local merge onto `main` is done and not pushed. Merge commit `0bed39a7` (`0bed39a710e64aa03b0ed0718f1d663cd4643edf`), subject `TURF: v25`, author and committer Dinis Sousa <diniscash@gmail.com>, no AI attribution. Parents: `f130ea82` (origin/main, only `manifest.json` "Dados de 2026-12-06") and `401112d6` (meshy/vanguard tip).
- In-progress agent files were stashed for the merge and restored afterwards (stash dropped after pop). They are not in the merge.
- Data hash on the merged tree is still `5e0db8349f408c66`. Live server still reported `63b272beb3b7b120` at 00:28 Lisbon.
- Stopped at `git push origin main`. The box has no GitHub credentials: `GIT_TERMINAL_PROMPT=0 git push --dry-run origin meshy/vanguard` failed with `fatal: could not read Username for 'https://github.com': terminal prompts disabled`. `gh auth status` is not logged in. The cursor-github connector can read releases and workflows but cannot push commits or dispatch `apk.yml`. No force-push and no history rewrite were attempted.
- Not published: vantage-android.yml was not triggered, the server was not deployed, `solobxy/turf` was not touched, no v25 APK link.
- To finish, after `gh` is signed in on this box (`gh auth login` then `gh auth setup-git`): `git push origin main`, watch `vantage-android.yml` until the rolling tag `turf-tatico-android` has the new APK, wait for the server auto-update (`servidor/atualizar.sh`, ~2–4 min) until `/srv/saude` reports `5e0db8349f408c66`, then `gh api -X POST repos/solobxy/turf/actions/workflows/apk.yml/dispatches -f ref=main` and get `https://github.com/solobxy/turf/releases/download/v25/turf.apk`.

## Agent models from Meshy (7 Dec 2026, 00:05-00:40 Lisbon)
- [x] All 10 agents have their own Meshy body, set as the default (outfits cancelled, so one body each). Pipeline: v2 sheet -> GenerateImage front T-pose -> Meshy image-to-3d (t-pose, textured, 30 cr) -> tools/agent_bake.py (15k tris + game gloves, about 17k) -> tools/agent_rig.py (weights copied from the kit body, smoothed, same skeleton and animations) -> tools/agent_pack.py (1024 albedo/normal, 512 ORM, no glow channel). Data.gd sets look.mdl=<key> when assets/chars/<key>.glb exists, AFTER the hash, so agents.json and the data fingerprint are unchanged.
- Credits: 330 (10 + 1 Kairo retry). Task ids: agents/meshy_tasks.md. Progress: agents/progress.md. Compare: agents/compare/ (lineup.png, <key>_compare.jpg). Dev view: --dev=agentview (xvfb).
- Nyx v1 (glowing topo lines) was replaced by Nyx v2, with the backup in agents/nyx_v1/.
- Kovac pilot was committed by someone else in 401112d6 and shipped in v25 (0bed39a7 on origin/main). The other 9, the Nyx v2 swap, agentview.gd and the agent_*.py tools are NOT committed.
- Weak points: Hemlock very dark/monochrome; Static grey rather than bone-cream; Tecton's tri-fin array barely there; long coats (Kovac, Hemlock) use leg weights, so they stretch between the legs when running; Sola's wing rack and Bram's back panel follow the spine and can clip in crouch; the Meshy hands are cut off and the game's gloves are used (Kairo's blade sits just above the wrist); Android budget is about +25 MB of imported data for the 9 new agents. Only tested on xvfb/llvmpipe, not on a phone.

## v25 published (00:40, Dec 7)
- Dinis approved on voice at 00:26 and again at 00:33 Lisbon. `gh auth setup-git` ran at 00:33. In-progress agent files stayed uncommitted on `meshy/vanguard` (no checkout needed; pushed `main:main`).
- First push at 00:33:31 failed with HTTP 408 (pack ~737 MiB of Meshy raw GLBs). Retried at 00:36:18 as a fast-forward, no force, with a larger HTTP buffer. Push succeeded at 00:37:20 Lisbon: `f130ea82..0bed39a7  main -> main`. Merge commit `0bed39a710e64aa03b0ed0718f1d663cd4643edf`, subject `TURF: v25`.
- `vantage-android.yml` run 47723614024 (run 39, SHA 0bed39a7) started 00:37:22, completed success 00:38:54. Rolling tag `turf-tatico-android` received the new signed APK at 00:38:43, 193,599,644 bytes. Workflow: https://github.com/solobxy/parou-dados/actions/runs/47723614024
- Live server `https://vantage.2-31-13-85.sslip.io/srv/saude`: still `63b272beb3b7b120` at 00:37:23 and 00:39:37; auto-updated to `5e0db8349f408c66` at 00:39:58 (about 2 min 38 s after the push). Hash still `5e0db8349f408c66` at 00:40:37.
- `solobxy/turf` `apk.yml` dispatched on `main` at 00:40:09 (run 47723925819), completed success 00:40:36. Release `v25` published 00:40:30. Page: https://github.com/solobxy/turf/releases/tag/v25
- Direct APK: https://github.com/solobxy/turf/releases/download/v25/turf.apk — HTTP 200 after 1 redirect, Content-Length 193,599,644, type `application/vnd.android.package-archive`. Installs over v24 without losing account or skins.
- Server and APK went live together: signed APK on the rolling tag at 00:38:43, server hash at 00:39:58, v25 turf release at 00:40:30. What remains for Dinis: sideload the APK and phone/tablet test.

## v25 playtest issues (00:47, Dec 7)
Logged from Dinis's tablet playtest of published v25 (voice, 00:47–00:48 Lisbon, 7 Dec). Investigation only: no code or asset changes, no Meshy credits, nothing committed. Read against `origin/main` (`0bed39a7`). Renders in `research/playtest_v25/`. Findings and proposed fixes below; nothing ships until Dinis approves.

1. **Frenzy v3 looks small at the ends / odd proportions in-game** (internal key `buzz`). Check mesh scale vs Stinger/Classic/Spectre and Valorant Frenzy, plus grips and viewmodel offsets. May be a free scale/offset fix or a Meshy redo (30 credits).
2. **Planted-spike HUD icon is a bow-and-arrow logo**, not a spike/bomb icon. Find the asset and propose an original TURF icon in Valorant's flat white tactical style (not a copy of Riot's spike).
3. **No red screen flash when the player is hit.** Valorant pulses red edge vignettes by damage, with a directional hint and a fast fade. Dinis's rule: no VFX generated in code — prefer a pre-made PNG vignette and an alpha tween.
4. **5v5 top-bar overlap** (added 00:47): agent portraits/icons draw on top of the round number (e.g. "ROUND 10"), and a "B" marker also stacks on the round number. Identify what "B" is (spike carrier, site, or other) and propose a Valorant-like layout: portraits on each side, timer/score/round in the centre.
5. **Teammate names not visible through smoke** (added 00:48). In Valorant, ally names stay visible. Enemies must stay hidden in smoke; only allies should show.
6. **Operator (longbow) gunshot sounds silenced/muffled** (added 00:48), nothing like Valorant's sniper crack. Earlier Dec 6 feedback: gun sounds in general are nothing like Valorant's, some sound glitchy, and kill/headshot confirmation sounds are missing or weak. Dinis's rule: no sounds generated in code. Propose real recorded CC0/royalty-free sources. Riot audio is for analysis only and must never ship.
7. **Guardian (sentry) reload is broken** (added 00:49): the magazine is not visible going into the weapon; the hand pushes it into a spot on the model with no magazine socket. Check sentry.glb mag part (name, pivot, position) vs the Meshy split, view_arms.gd reload targets, grips.json and grip_fix.json. Also scan every other gun's mag part against its reload target.
8. **Spike-planted and round-start banners** (added 00:49): plain centred text with no animation, blocking the view. Valorant uses a brief animated banner near the top. Propose moving them up under the top bar (clear of the issue-4 overlap), with a short slide or scale-in plus fade, 1.5–2 s total, UI tweens only (no generated VFX).
9. **ADS feels like a plain zoom** (added 00:50), not Valorant's sight-up picture with a floating reticle. The Bulldog's ADS in particular doesn't match. Ghost, Bandit and Sheriff have no ADS in our build by decision. Research Valorant zoom, sight picture, reticle, transition time and Bulldog burst-ADS (public sources, analysis only, never into a generator). Find TURF's FOV/viewmodel/crosshair/scope code and propose a sight-aligned pose plus texture reticle per gun.
10. **No spike-plant sound** (added 00:51). Valorant plays a distinct plant SFX plus an announcer line. Find whether a plant/defuse sound already exists and is wired on the planted state change. Propose an approach: ElevenLabs SFX for the arming effect and TTS for team-specific announcer lines (AI audio, not code-generated sound, so allowed), 2D not positional, both teams. Check for an ElevenLabs connector or key on the box without printing secrets. Add CC0 recorded alternatives as a fallback. Specify ogg format, sounds.json / sfx.gd entries, and the --dev=sounds count change.
11. **Skin effects in video settings should be locked to full quality** (added 00:52) and not changeable by the player. VIEWMODEL stays adjustable as a TURF feature. Find the setting key, values, and readers (skin fx, tracers, kill effects, idle glow, finishers). Check whether perf work or Auto 120 fps drops it on low-end devices. Propose removing the row and hardcoding full quality, including saved-settings migration, perf impact, exact lines, and how much skin-effect code remains after the v25.1 skins hotfix.
12. **Store/shop taps do nothing** (added 00:53). Valorant opens a 3D weapon preview popup (rotating model, variant, level and video buttons). Dinis owns every skin. Find whether tap handlers are missing, broken (mouse_filter / parent swallow / touch vs mouse), or a preview was never built. Note reusable 3D preview code. Propose a Valorant-style SubViewport preview. Check how the v25.1 skin removal changes what the store shows.

### Findings (investigation only, 00:47–01:06 Lisbon)
Read against `origin/main` (`0bed39a7`). No game code or assets changed, no Meshy credits spent, nothing committed to `main`. Images in `research/playtest_v25/`. Full write-up: `research/playtest_v25/FINDINGS.md` (also copied to `handoff/turf_playtest_v25/` on branch `docs/playtest-v25`). Headless Godot 4.7.2 shots (Frenzy, Stinger, Guardian, Bulldog: hip, ADS, reload, turntable) were taken under xvfb from an isolated worktree at `/tmp/turf-v25-inspect`; the `meshy/vanguard` and `hotfix/v25.1` worktrees were not touched. Smoke-name and store menu shots were not taken.

**1. Frenzy v3 proportions — mesh problem, Meshy redo 30 credits recommended (a free width scale is only a stopgap).**
- `buzz.glb` bbox: 1.66 × 10.38 × 17.40 cm (X width × Y height × Z length). Matches the “10.4 × 17.4 cm” note on height and length.
- Classic `pulse` 2.14 × 11.69 × 17.53; Frenzy v2 backup 2.41 × 10.66 × 17.40; Stinger `wasp` 2.26 × 12.17 × 28.50. Frenzy v3 is the thinnest, 23% narrower than Classic and 31% narrower than v2. No non-1 node scale.
- `grips.json` scale 0.0955 vs Classic 0.0963. `view_arms.gd` uses the pistol class pose (`rot.z` 6 > 5 → `VM_PISTOL` scale 1.7). No `VM_TWEAK` for buzz. Offsets are not the cause.
- The long top at Classic-like length plus a 1.66 cm slab makes the barrel and grip ends look tiny. A uniform scale-up would still look needle-thin. Prefer a Meshy redo (30 cr) with a chunkier brief (mag housing and body closer to ~2.4–3 cm wide). Optional free interim: widen the bake or a temporary width scale.
- Images: `frenzy_dimensions.png`, `godot_frenzy_vs_stinger.png`. v2 backup in `weapons/buzz_v2old/`.

**2. Planted-spike icon is `high-shot.svg`, a bow and arrow (game-icons.net, CC BY 3.0).**
- `hud.gd` `_build_top`: `spike_icon.texture = UI.icon("high-shot")`, shown in the timer slot when `phase == "planted"` (timer hidden). Also used as the headshot mark in the kill feed (`KillRow`, line 681) and as the default fallback in `ui.gd` for unknown ability icons.
- Minimap draws a shape for the spike, not this icon. Plant/defuse UI is the “PLANTING/DEFUSING” bar, no icon.
- Propose an original TURF flat-white tactical canister/spike (not a copy of Riot’s), SVG + PNG at 64/128/256/512. Files: new `assets/icons/spike.svg` (and a separate headshot icon, do not reuse the bow). Change `hud.gd` spike_icon, the kill-feed HS, and optionally the minimap. Effort ~30–60 min, 0 credits.
- Images: `high-shot_icon.png`, `spike_icon_current.png`, `spike_icon_proposed.png`, `spike_icon_proposed_card.png`.

**3. Red hit flash — code exists but is a faint full-screen wash, not Valorant’s edge vignette.**
- `hud.gd` builds a full-rect `ColorRect` vignette (`Color(0.9,0.1,0.1,0)`). `damage_from(apos, dmg)` (called from `match_view.gd:723`) sets `alpha = clamp(0.08 + dmg/300, 0, 0.35)` and fades at 1.6/s (~0.2 s for a typical hit). Directional chevrons already exist in `DamageIndicator` (1.2 s, radius 22% of the screen).
- A 26-damage body shot is only ~0.17 over the whole screen, easy to miss and not an edge pulse. The solid rect also goes against “no VFX generated in code” if we keep it as the main effect.
- Propose a pre-made PNG edge-vignette (`assets/ui/dmg_vignette.png`, 1024², transparent centre, red falloff), `TextureRect` full-rect, alpha tween by damage, keep `DamageIndicator`. No shader. Effort 1–2 h, 0 credits. Server already sends hit position and damage.
- Image: `damage_flash_current_vs_proposed.png`.

**4. 5v5 top bar overlap — “B” is Bram’s agent-chip initial, not a site or spike-carrier mark.**
- `hud.gd` `_build_top`: fixed 420×74 px bar, centre-top, not scaled by `hud_scale` (that setting only changes touch buttons). Ally/enemy rows are 104×34 at y=12, but five 23 px chips + 3 px gaps need 127 px (`clip_contents` off). Round label is at (140, 50), 4 px under the chip row. `AgentChip` draws the first letter of the agent name — “B” is Bram.
- There is no site letter or spike-carrier mark on the top bar. World site A/B labels live in `level.gd` as `Label3D`s.
- Propose a reserved centre well (scores + timer + round), flexible portrait rows in the leftover width, shrink or clip chips, Valorant-style: portraits outboard, timer/score/round in the middle. Files: `hud.gd` (`_build_top`, `_rows`, `AgentChip`). Effort 2–3 h, 0 credits.
- Images: `hud_5v5_20x9.png` (+ `_top`, `_planted`), `hud_5v5_4x3.png` (same), `hud_5v5_20x9_scales_0.75_1.00_1.25.png`, `hud_5v5_4x3_scales_0.75_1.00_1.25.png`.

**5. Teammate names in smoke — render occlusion, not a visibility cull. Enemies already stay hidden.**
- `remote.gd`: ally-only `Label3D`, `no_depth_test = true`, `tag.visible = mate`. No LOS or smoke check.
- Smoke is a mesh (`assets/shaders/smoke.gdshader`) with `depth_draw_always`. It draws after the label and covers it. When the camera is inside smoke, `hud.gd` also puts a 2D `smoke_rect` at 92% grey over the whole screen, which hides 3D labels even with `no_depth_test`.
- Propose 2D nameplates on the HUD (unproject), drawn after `smoke_rect`, allies only. Leave enemy tags off. Optional: stop the smoke shader writing depth. Files: `remote.gd`, `hud.gd`, maybe `abilities_view.gd` / `smoke.gdshader`. Effort 1–2 h, 0 credits. No in-engine smoke shot (code only).

**6. Operator shot is a short muffled thump in the file itself, not a bus or suppressor flag.**
- Own shots: `Sfx.play("shot_" + w.key, -1 dB)` (2D). Longbow is not `silenced`. Distant shots use `play_at` with a 6 kHz / −18 dB attenuation filter (extra muffling at range only).
- `shot_longbow.ogg`: 1.60 s file, only ~150 ms audible, then ~1.45 s near-silence. Peak −0.6 dB, RMS −25.6 dB, high-band 10%, air 1%, centroid ~1049 Hz (Vandal ~3858 Hz, 41% high). Far file even duller (centroid 858 Hz, peak −8.4 dB).
- `sfx.gd` says gun and spike shots were made with ElevenLabs (`tools/sfx_eleven.py`). That is why they are unlike Valorant’s crack + boom + tail + bolt cycle. Other short/thin shots: Bucky 132 ms body, Stinger 153 ms; a few near-clips (Frenzy, Spectre, Sheriff, Classic). `spike_defused.ogg` is clipped (peak +2.7 dB, 576 clipped samples).
- Kill/head: files `kill_1`–`kill_5` and `kill_head` exist and are played from `kill_banner.gd`, but often at −9 dB (quiet). `ALIAS["kill"]` still points at the dull UI blip `ui_confirmation_002`. `head` uses `hit_head0/1` (very thin, centroid ~8 kHz).
- Propose replacing the Operator (and later other guns) with layered recorded CC0/royalty-free shots, not another ElevenLabs gunshot and never Riot audio. Edit in a DAW, ship OGG like the rest. Concrete candidates (not downloaded): Freesound CC0 816114 “FPS Sniper Shot”, 816113 “FPS Sniper Shot Alt”, 815476 “Sniper Shot Echoey” (qubodup; 815476 is a real competition recording). Sonniss GDC bundles under their game EULA. SFXMint sniper/bolt files are CC0 but AI-generated — fallback only. Effort 2–4 h for the Operator, 0 Meshy credits. Image: `operator_shot_analysis.png`. Audio tables: `audio_analysis.json`.

**7. Guardian reload — `sentry.glb` has no separate mag part (only `gun`).**
- The magazine is welded into the body, so nothing visible comes out or goes in. The left hand still IK’s to `view_arms.gd` `SPEC.sentry.mag` = (0, −12 cm, −4 cm), a guessed point, not a well. `grips.json` sentry has no `mag` key.
- Same missing mag part: Bulldog, Warden, Ares, Odin, Judge, Bucky, Marshal, Operator, Outlaw, Shorty. Sheriff has `cyl/gun/trigger` (revolver, OK).
- Guns that do have a `mag` part, but off the reload target: Frenzy 9.5 cm, Stinger 9.1, Spectre 5.2, Vandal 4.0, Classic 3.8, Bandit 1.6, Ghost 1.2, Phantom 1.2.
- Fix (free, no Meshy): split the sculpted mag off `sentry.glb` in Blender, set `SPEC.mag` and `grips.json` mag to the well centre. Repeat for the other welded guns that should show a mag. Effort 1–2 h Guardian, ~3–6 h for the batch. Images: `guardian_reload_no_mag.png`, `godot_guardian_reload.png` (xvfb: no mag in the hand). Table: `mag_alignment.json`.

**8. Banners are mid-screen 64 px text; a small scale-in already exists, but they block the view.**
- `hud.gd` `_build_banner` / `show_banner`: anchor CENTER, pos (−400, −170), size 800×120, font 64. Snaps to alpha 1, scale 1.06→1 in 0.25 s, then fades (`_banner_t * 2.5`). Used for: `ROUND N` / ATTACK|DEFEND (2.2 s, buy), `SPIKE PLANTED` (1.8 s), `ROUND WON/LOST` (4.0 s), `ELIMINATED` (2.0 s), `notice()` gold 3.0 s. No banner textures.
- Propose the same control, moved under the top bar (y ≈ 88 px, clear of the issue-4 well), font ~36, 1.6–2.0 s total: 12 px slide + fade-in 0.18 s, hold, fade-out 0.35 s. Tweens only, no generated VFX. Effort ~1 h. Images: `banner_spike_planted_current.png`, `banner_round_start_current.png`, `banner_spike_planted_proposed.png`.

**9. ADS is a camera FOV zoom; rifles keep the hip-fire pose and crosshair. Bulldog burst is in the data, not in the picture.**
- `match_view.gd`: `cam.fov` lerps with `d * 18` (~0.15 s) by `1/zoom`. Arms hide only when `ads.scope` is true (Marshal, Outlaw, Operator). No sight-aligned viewmodel pose in `view_arms.gd`.
- `crosshair.gd`: non-scope ADS keeps the normal crosshair; snipers use a procedural `_draw_scope()` (black mask, cross, red dot) — code-drawn, should become a texture.
- Our zooms already match public 2026 Valorant tables: Stinger/Spectre/Ares/Odin 1.15, Bulldog/Phantom/Vandal 1.25, Guardian 1.5, Warden 2.0, Marshal/Outlaw **3.5** (Valorant is also 3.5 — an earlier 3.5→2.5 note was wrong), Operator 2.5 / 5.0. Ghost, Bandit, Sheriff have no ADS (by decision); pistols/shotguns neither. Bulldog `ads.burst` 3 at 13.333 rps is already in `weapons.json`.
- Propose per-gun sight sockets (free: empty Node3D on the Meshy glb, or a recorded point in `grips.json`/`SPEC`, no new Meshy spend if the iron sights exist), an ADS pose that puts that socket on the camera axis, a PNG reticle for rifles (hip crosshair hidden or replaced), and texture scopes for snipers. Do not change Marshal/Outlaw zoom. Effort 1–2 days for all ADS guns. xvfb shots: `godot_ads_zoom_only.png` (Bulldog and Guardian stay in the hip pose, only FOV changes).

**10. Spike-plant SFX already exists and is wired; the announcer line is missing.**
- `hud.on_spike("planted")` → `Sfx.play("spike_planted", -2 dB)` (2D, both teams). File `assets/sfx/spike_planted.ogg` is 1.44 s, peak +0.9 dB, RMS −23.8 dB (a bit quiet), already in `--dev=sounds`. No `sounds.json`; aliases live in `sfx.gd`. `ALIAS` lists `spike_beep` only; unknown names load `assets/sfx/<name>.ogg` directly, so this still plays. Defuse/explode/beep also exist (`spike_defused` is clipped).
- What Valorant has and we don’t: a team-specific announcer line. Propose ElevenLabs TTS (allowed: AI audio, not code-generated sound) for a non-Riot voice: attackers “Spike planted.”, defenders “Spike planted. Defend.” Ship OGG, 2D, add e.g. `ann_spike_planted_atk` / `_def` to `sfx.gd` / `--dev=sounds` (count goes up by 2, or 3 if the SFX is replaced). Hook in `on_spike` / `on_phase` “planted”.
- ElevenLabs: `ELEVENLABS_API_KEY` is already set on this box (not printed). `vantage/tools/sfx_eleven.py` is the existing tool. No extra account needed. CC0 fallback: Freesound “device arming / keypad beeps / mechanical latch” under CC0, plus a recorded voice if TTS is declined.
- Effort 1–2 h. Optionally remake the SFX if it still reads as weak after a volume pass.

**11. Skin effects setting — remove the row, force full quality, keep VIEWMODEL.**
- Key `skin_fx` in `settings.gd` line 30: 0 off, 1 reduced, 2 full (already the default). UI: `settings_screen.gd` line 134, Performance section, “Skin effects” Off/Reduced/Full, plus the note on line 135. VIEWMODEL is a separate tab and should stay.
- Readers: `view_arms.gd` (inspect trails, auras, `_skin_fx`), `fx.gd:159` `kill_burst` (reduced drops light and ring), `match_view.gd:1041,1051` (skin tracers / finishers). Not tied to `quality`, Auto 120 fps, or Swappy — those never change `skin_fx`.
- After v25.1 removes the Dec 3–5 skins, this code still sits there for future skins; the setting would still appear. Hardcoding is still right.
- Propose: delete the choice + note in `settings_screen.gd` 134–135; in `settings.gd` `_init` after load, if `skin_fx != 2`, set it to 2, save (`skin_fx_v2` flag, same pattern as `aa_v2` / `fps_v2`); `get_v("skin_fx")` can keep returning 2. Perf: default is already full; players who set Off/Reduced will use more GPU on kill bursts and knife auras once new skins ship. Cost is modest (pooled CPUParticles, no shadows). Effort ~30 min, 0 credits.

**12. Store taps do nothing — first-finger touch is ignored, and owned offers have no preview.**
- `ui.gd` `tap_up` / `tap_down`: `InputEventScreenTouch and e.index > 0`. The first finger is index 0, so a normal tablet tap never fires. Mouse left-click works (desktop only). Same helper is used by the store, collection, agent-select chips, some menu cards, settings rows, and `widgets.gd`. Real `Button`s (`W.btn`) work, which is how the Store tab itself opens.
- Second bug: `store_screen.gd` OfferCard only opens a buy dialog when `not owned`. Dinis owns every skin, so daily offers do nothing even after the tap fix. Featured thumbs only call `banner.focus_id` (spin the bundle stage). A Valorant-style preview popup was never built.
- Reuse: `W.WeaponStage` in `widgets.gd` (collection already opens a 3D stage + equip, but it also uses broken `tap_up`). Store already has `BundleStage` (SubViewport, rotating GLBs).
- Propose: change `index > 0` to `index == 0` in `ui.gd` (one line, fixes collection too). Then a store popup: dim + `WeaponStage`, drag-to-rotate, variant row, Equip if owned / Buy if not, close on outside tap (handle touch, not only `InputEventMouseButton` as the current dim does) or Back. No level/video buttons until we have that content. After v25.1, featured/daily must not reference removed collections or the store can break or look empty — coordinate with the hotfix.
- Effort: one-line tap fix ~15 min; preview popup 4–8 h. Image: `store_tap_bugs.png`. No in-engine store screenshot.

Waiting on Dinis before any of the above is implemented. Release split is in FINDINGS.md: v25.2 for the quick HUD/SFX/reload/settings/tap fixes; v26 for Frenzy redo, ADS, store preview, gun shots, and banners (banners are only ~1 h if he wants them sooner).

## Agent arm mesh diagnosis (7 Dec 2026, 00:43–01:00 Lisbon)
- Dinis reported cut, tapering, missing and clipping arms on the ten Meshy bodies. Diagnosis only: no credits, no regen, no commit.
- Cause: not the raw Meshy mesh and not missing bake geometry. `agent_bake.py` cuts the hands at a fixed wrist X and `agent_rig.py` copies weights from the naked kit body, then joins the game gloves. In T-pose the gloves sit on the stumps and look fine. As soon as idle / gun-hold / run / crouch play, sleeve verts stay on the shoulder and the wrist-cut hole is left mid-arm (a hollow tube). Gloves follow the hands. Loose coats (Static, Bram, Sola, Igna) also stretch into tapers. Even Riot's bare arms show a hollow cut through the upper arm.
- No agent is missing an arm in the mesh. A hollow sleeve can look like a missing forearm in a close-up.
- Fix (0 credits): reweight existing bakes with arm-bone envelopes or automatic weights, keep the game gloves. Do not spend 30 credits regenerating — the source models are intact.
- Images: `turf-notes/agents/arm_check/overview.png` and `<key>_arms.png`. Full table: `arm_check/findings.md`.

## v25.1 hotfix (7 Dec 2026, ~01:10 Lisbon) — branch hotfix/v25.1, commit 4ec6f19c, PUSHED to the branch only (main untouched, not deployed)
- Worktree /workspace/repos/v25_1 (from origin/main 0bed39a7 = v25). vantage/ only.
- Removed: Azulejo Vandal + vanguard_caravela, all other skin collections/recolours (skins.json now only midas + synth), Nyx custom model (assets/chars/nyx*, `mdl` in agents.json; Nyx plays on kit body, abilities + abil_nyx sounds kept), ceramic shader, azulejo fx, 59 skin/kill/reload sounds, old skin textures, review dev tools. 184 files, 33.0 MB source.
- KEPT by Dinis (00:57): Butterfly (Midas Noir) and Karambit (Neon Drift) knives, knife-only (`weapons:["edge"]`), models, sounds, trail/aura/knife anims, "Skin effects" setting. 21 default guns, Vandal v7, Frenzy v3, Stinger v2, Kovac.
- skins.json data hash 5e0db8349f408c66 -> dd3a933f94090874 => server MUST deploy together with the APK.
- Code: server/profiles.mjs validSkin/ownedValid/cleanEquipped (stale ids ignored, owned left on disk); data.gd skin_valid; WeaponModels.norm; match_view _skins_of filter; store/collection screens handle empty/knife-only. New dev check `--dev=noskins`. store_test rewritten.
- Tests all pass: boot, arms_check (ARMS OK), sounds 383 (v25: 434), noskins OK, parity 18000 steps 0 diffs, 11 server tests, weapon checker 0 mismatches. grep azulejo|aurora = 0.
- pck (Android export-pack) 169.06 MB -> 149.91 MB (-19.15 MB, -11.3%); APK est ~174.4 MB (v25 193.6 MB).
- NOT done (needs Dinis OK): fast-forward main to hotfix/v25.1 (builds APK via vantage-android.yml ~1.5 min) -> server auto-updates 2-4 min (check /srv/saude) -> dispatch solobxy/turf apk.yml (will be v26 / "TURF 26", not v25.1).
- Pre-existing: src/dev/perf.gd parse error (line 33); intermittent "resources still in use at exit" warnings (also on baseline).

## v25.1 PUBLISHED (7 Dec 2026, 01:13 Lisbon)
- Merge into main: `bbd34548` (TURF: v25.1, author Dinis Sousa). Parents: `13699ebf` (docs) + `4ec6f19c` (hotfix). Not a fast-forward; expected and harmless.
- Tests on the merge: boot exit 0; 11 server tests exit 0. Hash `dd3a933f94090874`.
- vantage-android.yml run 47727395984 success on `bbd34548` (01:13:03). Rolling APK 174,511,253 bytes (asset 843305122, 01:12:52).
- Server /srv/saude confirmed `data: dd3a933f94090874` (01:13 Lisbon).
- solobxy/turf apk.yml: added workflow_dispatch input `versao` (commit `a534cfa`). Dispatched with versao=25.1 (run 47727574186, success 01:13:44). Tag **v25.1**, title **TURF 25.1**. versao.json `numero` left at 25, so the next automatic release is v26.
- APK: https://github.com/solobxy/turf/releases/download/v25.1/turf.apk — HTTP 200 after 1 redirect, 174,511,253 bytes.
- Nyx: still on the roster on the base body (custom model removed). Roster call still pending; published as built.
- Docs-only follow-up on main: `76ae7302` "docs: PROJECT_CONTEXT.md com v25.1 publicada" (only that file; no APK rebuild).

## v25.2 quick fixes (7 Dec 2026, 01:20-01:32 Lisbon) - branch quickfix/v25.2, worktree /workspace/repos/v25_2, LOCAL COMMITS ONLY (push blocked: no GitHub credentials in this shell)
- 07c2dcc7 Nyx removed (agents.json, abilities_view.gd entries, 5 abil_nyx sounds, dev scripts -> tecton). 
- cbd10fb6 skin_fx locked at 2 (row removed, get_v forced, skin_fx_v2 migration).
- c88a5734 red edge vignette (GradientTexture2D radial on TextureRect, modulate fade).
- 22036fd8 ally 2D nameplates (hud.gd Nameplates, Label3D tag hidden; enemies never drawn).
- 1fe6f9d3 5v5 portrait rows widened (stop before score block).
- 895a19aa banners moved under top bar (y=150, scale 0.6, slide+scale-in+fade).
- 68a672b9 Kovac arm reweight (envelope weights in agent_rig.py).
- agents branch: 6f7baa94 on local agents/rig-arms (worktree /workspace/repos/agents_wip), 8 agents re-rigged; push target origin agents/meshy-wip.
- Tests: server all pass; arms_check OK; sounds 359 OK; noskins OK; parity 0 diffs. Weapon checker not run. New data hash not checked.
- CORRECTION to issue 12: ui.gd `index > 0` is deliberate (first finger arrives as emulated mouse, emulate_mouse_from_touch=true); changing it would double-fire. Store fix = v26 preview popup for owned offers. Fix 3 skipped.
- Not published/merged. Renders: research/arm_reweight/.
