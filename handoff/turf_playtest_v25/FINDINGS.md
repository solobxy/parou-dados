# TURF v25 playtest — findings and proposed fixes

Investigation only (7 Dec 2026, 00:47–01:06 Lisbon / WET). Read against `origin/main` (`0bed39a7`, published v25). No game code or assets were changed, no Meshy credits were spent, and nothing was committed to `main`.

Godot 4.7.2 first-person, ADS, reload and turntable shots were taken under xvfb from an isolated worktree at `/tmp/turf-v25-inspect` (detached `origin/main`). The `meshy/vanguard` and `hotfix/v25.1` worktrees were not checked out or written to.

Images and tables live next to this file. Nothing below ships until Dinis approves.

## Summary

| # | Issue | Cause in one line | Release | Effort | Credits |
|---|---|---|---|---|---|
| 1 | Frenzy v3 looks thin / small at the ends | Mesh is 31% narrower than v2; grips are not the cause | v26 | Meshy redo + review | 30 |
| 2 | Planted-spike icon is a bow and arrow | `UI.icon("high-shot")` is `high-shot.svg` (bow) | v25.2 | 30–60 min | 0 |
| 3 | No red flash when hit | A faint full-screen `ColorRect` exists; not an edge vignette | v25.2 | 1–2 h | 0 |
| 4 | 5v5 top bar overlaps the round number; a “B” sits on it | Fixed 420×74 bar; five chips overflow; “B” is Bram’s initial | v25.2 | 2–3 h | 0 |
| 5 | Teammate names hidden in smoke | Smoke writes depth and a 2D overlay covers `Label3D`s; no ally cull | v25.2 | 1–2 h | 0 |
| 6 | Operator shot sounds silenced / muffled | The OGG itself is a 150 ms dull thump (ElevenLabs), not a mixer bug | v26 | 2–4 h Operator, then the set | 0 |
| 7 | Guardian reload has no magazine to seat | `sentry.glb` has only a welded `gun` part; no mag mesh | v25.2 | 1–2 h Guardian, 3–6 h batch | 0 |
| 8 | Spike-planted / round-start banners block the view | Mid-screen 64 px text; a tiny scale-in already exists | v26 (small enough for v25.2) | ~1 h | 0 |
| 9 | ADS feels like a plain zoom | FOV lerp only; hip pose stays; sniper scope is drawn in code | v26 | 1–2 days | 0 |
| 10 | No spike-plant sound | `spike_planted.ogg` already plays; the announcer line is missing | v25.2 | 1–2 h | 0 (ElevenLabs) |
| 11 | Skin effects must stay at full quality | `skin_fx` is a player setting, not locked, not tied to Auto fps | v25.2 | ~30 min | 0 |
| 12 | Store taps do nothing | `tap_up` ignores finger 0; owned offers have no preview | tap fix v25.2; 3D popup v26 | 15 min + 4–8 h | 0 |

v25.1 (skins hotfix, branch `hotfix/v25.1`) is separate and must not pick these up without a new go-ahead.

---

## 1. Frenzy v3 proportions — mesh problem (v26)

**Cause.** `buzz.glb` bounding box is 1.66 × 10.38 × 17.40 cm (width × height × length). Classic (`pulse`) is 2.14 × 11.69 × 17.53; Frenzy v2 backup is 2.41 × 10.66 × 17.40; Stinger (`wasp`) is 2.26 × 12.17 × 28.50. v3 is the thinnest: 23% narrower than Classic and 31% narrower than v2. There is no non-1 node scale. `grips.json` scale is 0.0955 vs Classic 0.0963. `view_arms.gd` uses the pistol class pose (`rot.z` 6 > 5 → `VM_PISTOL` scale 1.7). There is no `VM_TWEAK` for buzz. Offsets are not the cause. The body is Classic-length but only 1.66 cm thick, so the muzzle and grip ends look needle-thin.

Headless xvfb shots confirm it in first person: the Frenzy sits small in the lower right with a skinny muzzle; the Stinger fills more of the view. The turntable shows a long, slab-thin receiver and a very slim compensator.

**Proposed fix.** A uniform scale-up would still look thin. Prefer a Meshy image-to-3D redo (30 credits) with a chunkier brief: mag housing and body closer to ~2.4–3 cm wide, same length. Optional free interim: a temporary width scale or a bake widen, only if Dinis wants something in v25.2 before the redo.

**Files.** `vantage/game/assets/weapons/buzz.glb`, `vantage/game/data/grips.json`, `vantage/game/src/char/view_arms.gd`. v2 backup in `weapons/buzz_v2old/`.

**Effort / credits / release.** 30 Meshy credits + review. v26.

**Images.** `frenzy_dimensions.png`, `glb_measures.json`, `godot_frenzy_vs_stinger.png`.

---

## 2. Planted-spike icon is a bow and arrow (v25.2)

**Cause.** In `hud.gd` `_build_top`, `spike_icon.texture = UI.icon("high-shot")`. That texture is `high-shot.svg`, a bow-and-arrow icon from game-icons.net (CC BY 3.0). It appears in the timer slot when `phase == "planted"` (the timer is hidden). The same icon is the headshot mark in the kill feed (`KillRow`) and the fallback in `ui.gd` for unknown ability icons. The minimap draws its own spike shape, not this icon. The plant/defuse bar has no icon.

**Proposed fix.** Draw an original TURF flat-white tactical canister/spike (Valorant-like, not a copy of Riot’s). Ship SVG + PNG at 64/128/256/512. New `assets/icons/spike.svg`, and a separate headshot icon — do not keep the bow as the HS mark. Change `hud.gd` (`spike_icon` and the kill-feed HS) and, optionally, keep the minimap shape or point it at the new icon.

**Files.** `vantage/game/src/ui/hud.gd`, `vantage/game/src/ui/ui.gd`, `vantage/game/assets/icons/high-shot.svg`, new `assets/icons/spike.svg` (and a headshot icon).

**Effort / credits / release.** 30–60 min, 0 credits. v25.2.

**Images.** `high-shot_icon.png`, `spike_icon_current.png`, `spike_icon_proposed.png`, `spike_icon_proposed_card.png`.

---

## 3. No red hit flash — faint full-screen wash (v25.2)

**Cause.** `hud.gd` already builds a full-rect `ColorRect` vignette (`Color(0.9,0.1,0.1,0)`). `damage_from(apos, dmg)` (from `match_view.gd`) sets `alpha = clamp(0.08 + dmg/300, 0, 0.35)` and fades at 1.6/s (~0.2 s for a typical hit). A 26-damage body shot is only ~0.17 over the whole screen, easy to miss and not an edge pulse. Directional chevrons already exist in `DamageIndicator` (1.2 s, radius 22% of the screen). A solid full-screen rect also sits awkwardly against “no VFX generated in code” if it stays as the main effect.

**Proposed fix.** A pre-made PNG edge vignette (`assets/ui/dmg_vignette.png`, 1024², transparent centre, red falloff), shown in a full-rect `TextureRect`, alpha tweened by damage. Keep `DamageIndicator`. No shader. The server already sends hit position and damage.

**Files.** `vantage/game/src/ui/hud.gd`, `vantage/game/src/game/match_view.gd`, new `assets/ui/dmg_vignette.png`.

**Effort / credits / release.** 1–2 h, 0 credits. v25.2.

**Images.** `damage_flash_current_vs_proposed.png`.

---

## 4. 5v5 top bar overlap — “B” is Bram (v25.2)

**Cause.** `hud.gd` `_build_top` builds a fixed 420×74 px bar, centre-top. It is not scaled by `hud_scale` (that setting only changes touch buttons). Ally/enemy rows are 104×34 at y=12, but five 23 px chips plus 3 px gaps need 127 px, and `clip_contents` is off, so the chips draw over the centre. The round label sits at (140, 50), 4 px under the chip row. `AgentChip` draws the first letter of the agent name, so the “B” on the round number is Bram, not a site letter or a spike-carrier mark. World site A/B labels are `Label3D`s in `level.gd`. Layout mocks at 20:9 and 4:3, and at visual scales 0.75 / 1.00 / 1.25, show the same overlap because the bar itself does not scale.

**Proposed fix.** A reserved centre well (scores + timer + round) that chips must not enter; flexible portrait rows in the leftover width; shrink or clip chips. Valorant-style: portraits outboard, timer/score/round in the middle.

**Files.** `vantage/game/src/ui/hud.gd` (`_build_top`, `_rows`, `AgentChip`).

**Effort / credits / release.** 2–3 h, 0 credits. v25.2.

**Images.** `hud_5v5_20x9.png` (and `_top`, `_planted`), `hud_5v5_4x3.png` (same), `hud_5v5_20x9_scales_0.75_1.00_1.25.png`, `hud_5v5_4x3_scales_0.75_1.00_1.25.png`, `hud_5v5_20x9_if_rows_grow.png`.

---

## 5. Teammate names hidden in smoke — render occlusion (v25.2)

**Cause.** Ally nameplates in `remote.gd` are `Label3D`s with `no_depth_test = true` and `tag.visible = mate`. There is no line-of-sight or smoke visibility check. Enemies already stay hidden (`visible` is false when not a teammate). Smoke is a mesh (`assets/shaders/smoke.gdshader`) with `depth_draw_always`; it draws after the label and covers it. When the camera is inside smoke, `hud.gd` also puts a 2D `smoke_rect` at 92% grey over the whole screen, which hides 3D labels even with `no_depth_test`. This is a draw-order / overlay problem, not a shared enemy/ally cull.

**Proposed fix.** 2D nameplates on the HUD (unproject world position), drawn after `smoke_rect`, allies only. Leave enemy tags off. Optional extra: stop the smoke shader writing depth. No in-engine smoke shot was taken (code path only); do not change enemy visibility.

**Files.** `vantage/game/src/game/remote.gd`, `vantage/game/src/ui/hud.gd`, maybe `abilities_view.gd` / `smoke.gdshader`.

**Effort / credits / release.** 1–2 h, 0 credits. v25.2.

---

## 6. Operator shot is muffled in the file, not in the mixer (v26)

**Cause.** Own shots call `Sfx.play("shot_" + w.key, -1 dB)` (2D). Longbow is not flagged `silenced`. Distant shots use `play_at` with a 6 kHz / −18 dB attenuation filter (extra muffling at range only). `shot_longbow.ogg` is a 1.60 s file with only ~150 ms of audible body, then ~1.45 s of near-silence. Peak −0.6 dB, RMS −25.6 dB, high-band 10%, air 1%, spectral centroid ~1049 Hz (Vandal ~3858 Hz, 41% high). The far file is duller still (centroid 858 Hz, peak −8.4 dB). `sfx.gd` notes that gun and spike shots were made with ElevenLabs (`tools/sfx_eleven.py`). That is why they lack Valorant’s sharp high transient, heavy low boom, long tail and bolt-cycle after the shot. Riot audio may be used for analysis only and must never ship.

Other short/thin shots: Bucky ~132 ms body, Stinger ~153 ms; a few near-clips (Frenzy, Spectre, Sheriff, Classic). `spike_defused.ogg` is clipped (peak +2.7 dB, 576 clipped samples). Kill/head files `kill_1`–`kill_5` and `kill_head` exist and play from `kill_banner.gd`, often at −9 dB (quiet). `ALIAS["kill"]` still points at the dull UI blip `ui_confirmation_002`. `head` uses `hit_head0/1` (very thin, centroid ~8 kHz).

**Proposed fix.** Replace the Operator (and later the other guns, plus kill/headshot confirms) with layered *recorded* CC0 or royalty-free shots, edited in a DAW, shipped as OGG. Do not generate another ElevenLabs gunshot. Dinis’s rule: no sounds generated in code; AI audio is allowed, but recorded shots will match Valorant’s crack better.

Concrete candidates, listed only — nothing was downloaded into the repo:

- [Freesound 816114 — “FPS Sniper Shot” by qubodup](https://freesound.org/s/816114), CC0, 1.55 s game-ready mix (layers of muffled + echoey shots).
- [Freesound 816113 — “FPS Sniper Shot Alt” by qubodup](https://freesound.org/people/qubodup/sounds/816113/), CC0, 1.55 s alternative mix.
- [Freesound 815476 — “Sniper Shot Echoey” by qubodup](https://freesound.org/people/qubodup/sounds/815476), CC0, 1.55 s, extracted from the 2025 International Sniper Competition (real recording, M110-class rifle). Use as a layer, not a one-shot replace (voices were faded early).
- qubodup “Sniper Shot Muffled” (July 8, 2025, CC0; African Lion 2025 B-roll) and “Sniper Shot in Field 2 (M2010)” (May 23, 2026, CC0) are the same recorded family — confirm the licence on the Freesound page before use.
- Sonniss GDC Game Audio bundles: recorded, royalty-free for games under the Sonniss EULA (not CC0). Good for a boom/tail layer if a bundle is already on hand.
- SFXMint “Single Sniper Rifle Gunshot 27”, “Bolt-Action Rifle Gunshot 28”, “Valley Echo Sniper Rifle Gunshot 35”: CC0, but marked AI-generated. Fallback only; prefer the recorded Freesound layers.

**Files.** `vantage/game/assets/sfx/shot_longbow.ogg`, `shot_longbow_far.ogg`, other `shot_*.ogg`, `kill_*.ogg`, `hit_head*.ogg`; `vantage/game/src/core/sfx.gd`.

**Effort / credits / release.** 2–4 h for the Operator, then a pass over the set. 0 Meshy credits. v26.

**Images / tables.** `operator_shot_analysis.png`, `audio_analysis.json`. (Reference copies of the current OGGs are under `sfx/` in this folder, for analysis only.)

---

## 7. Guardian reload — no magazine part (v25.2)

**Cause.** `sentry.glb` has a single `gun` mesh. The magazine is welded into the body, so nothing visible comes out or goes in. The left hand still IKs to `view_arms.gd` `SPEC.sentry.mag` = (0, −12 cm, −4 cm), a guessed point, not a well. `grips.json` has no `mag` key for sentry. Headless reload frames show the rifle alone; there is no magazine in the hand to seat.

Same missing mag part: Bulldog, Warden, Ares, Odin, Judge, Bucky, Marshal, Operator, Outlaw, Shorty. Sheriff has `cyl/gun/trigger` (revolver, OK). Guns that do have a `mag` part, but off the reload target: Frenzy 9.5 cm, Stinger 9.1, Spectre 5.2, Vandal 4.0, Classic 3.8, Bandit 1.6, Ghost 1.2, Phantom 1.2.

**Proposed fix.** In Blender, split the sculpted mag off `sentry.glb` (no Meshy redo). Set `SPEC.mag` and `grips.json` mag to the well centre. Repeat for the other welded guns that should show a mag, and nudge the already-split guns whose mag part is centimetres off the target.

**Files.** `vantage/game/assets/weapons/sentry.glb`, `vantage/game/src/char/view_arms.gd` (`SPEC`), `vantage/game/data/grips.json`, `grip_fix.json`.

**Effort / credits / release.** 1–2 h Guardian, ~3–6 h for the batch. 0 credits. v25.2.

**Images / tables.** `guardian_reload_no_mag.png`, `godot_guardian_reload.png`, `mag_alignment.json`.

---

## 8. Spike-planted and round-start banners block the view (v26, or v25.2 if pulled forward)

**Cause.** `hud.gd` `_build_banner` / `show_banner`: anchor CENTER, position (−400, −170), size 800×120, font 64. It snaps to alpha 1, scales 1.06→1 in 0.25 s, then fades (`_banner_t * 2.5`). That mid-screen block hides the fight. Used for: `ROUND N` / ATTACK|DEFEND (2.2 s, during buy), `SPIKE PLANTED` (1.8 s), `ROUND WON/LOST` (4.0 s), `ELIMINATED` (2.0 s), and `notice()` gold 3.0 s. No banner textures exist.

**Proposed fix.** Keep the same control. Move it under the top bar (y ≈ 88 px, clear of the issue-4 centre well), font ~36, 1.6–2.0 s total: 12 px slide + fade-in 0.18 s, hold, fade-out 0.35 s. Tweens only, no generated VFX, no new textures required.

**Files.** `vantage/game/src/ui/hud.gd` (`_build_banner`, `show_banner`). Do this after, or together with, the issue-4 layout so the new position stays clear of the well.

**Effort / credits / release.** ~1 h, 0 credits. Planned for v26 with the other polish; small enough to pull into v25.2 if Dinis wants it sooner.

**Images.** `banner_spike_planted_current.png`, `banner_round_start_current.png`, `banner_spike_planted_proposed.png`.

---

## 9. ADS is a camera FOV zoom, not a sight picture (v26)

**Cause.** `match_view.gd` lerps `cam.fov` with `d * 18` (~0.15 s) by `1/zoom`. Arms hide only when `ads.scope` is true (Marshal, Outlaw, Operator). There is no sight-aligned viewmodel pose in `view_arms.gd`. `crosshair.gd` keeps the normal crosshair on non-scope ADS; snipers use a procedural `_draw_scope()` (black mask, cross, red dot) drawn in code, which should become a texture. Headless shots of the Bulldog and Guardian in ADS show the same hip pose, just zoomed — the sight is not on the camera axis.

Ghost, Bandit and Sheriff have no ADS in this build, by decision. Pistols and shotguns neither. Bulldog `ads.burst` (3 rounds at 13.333 rps) is already in `weapons.json`; the mismatch Dinis felt is the missing sight picture, not missing burst data.

**Zoom values (public 2026 references: scoped-sensitivity tables).** TURF already matches Valorant on the rifles and the Operator. An earlier note that Marshal/Outlaw should drop from 3.5 to 2.5 was wrong — Valorant’s Marshal and Outlaw are 3.5x. Do not change those zooms.

| Gun | TURF key | TURF zoom | Valorant | Sight picture to build |
|---|---|---|---|---|
| Stinger, Spectre, Ares, Odin | wasp, hornet, anvil, titan | 1.15 | 1.15 | Raise viewmodel, iron / reflex, PNG reticle, hide hip crosshair |
| Bulldog, Phantom, Vandal | mastiff, phase, vanguard | 1.25 | 1.25 | Same. Bulldog already bursts on ADS |
| Guardian | sentry | 1.5 | 1.5 | Same, ACOG-style sight if the mesh has one |
| Warden | verdict | 2.0 | 2.0 | Scope or 2x optic as the mesh allows |
| Marshal, Outlaw | kestrel, outrider | 3.5 | 3.5 | Texture scope overlay, hide arms |
| Operator | longbow | 2.5 / 5.0 | 2.5 / 5.0 | Texture scope, two zoom stages |

**Proposed fix.** Per-gun sight sockets (free: an empty `Node3D` on the existing Meshy glb, or a recorded point in `grips.json` / `SPEC` — no new Meshy spend if the iron sights exist). An ADS pose that puts that socket on the camera axis. A PNG reticle for rifles (hip crosshair hidden or replaced). Texture scopes for the snipers, not `_draw_scope()`. Transition stays ~0.15 s unless Dinis wants it slower. No generated VFX.

**Files.** `vantage/game/src/game/match_view.gd`, `vantage/game/src/char/view_arms.gd`, `vantage/game/src/ui/crosshair.gd`, `vantage/game/data/weapons.json`, `vantage/game/data/grips.json`, new reticle/scope PNGs, optional sight sockets on the weapon GLBs.

**Effort / credits / release.** 1–2 days for all ADS guns. 0 credits if sockets are placed on existing meshes. v26. In-engine shots of Marshal and Operator ADS were not captured (the xvfb loop stopped after Bulldog / Guardian / Frenzy / Stinger); the code path is the same zoom-only behaviour.

**Images.** `godot_ads_zoom_only.png`.

---

## 10. Spike-plant sound — SFX is wired, announcer line is missing (v25.2)

**Cause.** `hud.on_spike("planted")` already calls `Sfx.play("spike_planted", -2 dB)` (2D, both teams). `assets/sfx/spike_planted.ogg` is 1.44 s, peak +0.9 dB, RMS −23.8 dB (a bit quiet) and is already in `--dev=sounds`. There is no `sounds.json`; aliases live in `sfx.gd`. `ALIAS` lists `spike_beep` only; unknown names load `assets/sfx/<name>.ogg` directly, so the plant file still plays. Defuse, explode and beep also exist (`spike_defused` is clipped). What Valorant has and we don’t is a team-specific announcer line. That is what reads as “no plant sound” in play.

**Proposed fix.** Keep or slightly boost the existing SFX. Add ElevenLabs TTS (allowed: AI audio, not code-generated sound) with a non-Riot announcer voice, 2D, both teams, team-specific lines: attackers “Spike planted.”, defenders “Spike planted. Defend.” Ship OGG Vorbis to match the current setup. Add e.g. `ann_spike_planted_atk` and `ann_spike_planted_def` in `sfx.gd` / `--dev=sounds` (count goes up by 2, or 3 if the SFX is also replaced). Hook in `on_spike` / `on_phase` `"planted"`.

ElevenLabs: `ELEVENLABS_API_KEY` is already set on this box (not printed). `vantage/tools/sfx_eleven.py` is the existing tool. No extra account is needed. CC0 fallback: Freesound “device arming / keypad beeps / mechanical latch” under CC0, plus a recorded voice if TTS is declined.

**Files.** `vantage/game/src/ui/hud.gd`, `vantage/game/src/core/sfx.gd`, `vantage/game/assets/sfx/spike_planted.ogg`, new `ann_spike_planted_*.ogg`, `vantage/game/src/dev/sounds.gd`.

**Effort / credits / release.** 1–2 h, 0 Meshy credits (ElevenLabs usage only). v25.2. Optionally remake the SFX if it still reads as weak after a volume pass, or fix the clipped defuse file in the same pass.

---

## 11. Lock skin effects at full quality (v25.2)

**Cause.** Key `skin_fx` in `settings.gd` (line 30): 0 off, 1 reduced, 2 full (already the default). The Performance section of `settings_screen.gd` (line 134) exposes “Skin effects” Off/Reduced/Full, plus a note on line 135. VIEWMODEL is a separate tab and must stay adjustable. Readers: `view_arms.gd` (inspect trails, auras, `_skin_fx`), `fx.gd` `kill_burst` (reduced drops light and ring), `match_view.gd` (skin tracers / finishers). Not tied to `quality`, Auto 120 fps, or Swappy — those never change `skin_fx`. After v25.1 removes the Dec 3–5 skins, this code still sits there for future skins, so the setting would still appear. Hardcoding remains the right call.

**Proposed fix.** Delete the choice and the note in `settings_screen.gd` lines 134–135. In `settings.gd` `_init`, after load, if `skin_fx != 2`, set it to 2 and save (a `skin_fx_v2` migration flag, same pattern as `aa_v2` / `fps_v2`). `get_v("skin_fx")` can keep returning 2. Perf: the default is already full; players who had set Off/Reduced will use more GPU on kill bursts and knife auras once new skins ship. Cost is modest (pooled CPUParticles, no shadows). No other auto-quality logic depends on this key.

**Files.** `vantage/game/src/core/settings.gd`, `vantage/game/src/ui/settings_screen.gd`. Callers can stay as they are once the value is forced to 2.

**Effort / credits / release.** ~30 min, 0 credits. v25.2.

---

## 12. Store taps do nothing (tap fix v25.2, 3D preview v26)

**Cause.** Two stacked bugs.

1. `ui.gd` `tap_up` / `tap_down` require `InputEventScreenTouch and e.index > 0`. The first finger is index 0, so a normal tablet tap never fires. Mouse left-click works (desktop only). The same helper is used by the store, collection, agent-select chips, some menu cards, settings rows, and `widgets.gd`. Real `Button`s (`W.btn`) work, which is how the Store tab itself opens.

2. `store_screen.gd` `OfferCard` only opens a buy dialog when `not owned`. Dinis owns every skin, so daily offers do nothing even after the tap fix. Featured thumbs only call `banner.focus_id` (spin the bundle stage). A Valorant-style preview popup was never built.

Reuse already in the project: `W.WeaponStage` in `widgets.gd` (the collection opens a 3D stage + equip, but it also uses the broken `tap_up`). The store already has `BundleStage` (SubViewport, rotating GLBs). No in-engine store screenshot was taken (needs a signed-in menu boot); the layout bugs are in `store_tap_bugs.png`.

**Correction (01:30):** the `index > 0` check is deliberate — with `emulate_mouse_from_touch=true` the first finger arrives as an emulated mouse event, and the check avoids double counting. Do NOT change it. Cause 1 above is therefore not a bug; the real gap is cause 2 plus the missing preview.

**Proposed fix.** Build a store popup: dim + `WeaponStage`, drag-to-rotate, variant row, Equip if owned / Buy if not, close on an outside tap (handle touch, not only `InputEventMouseButton` as the current dim does) or Back. No level/video buttons until that content exists. After v25.1, featured/daily must not reference removed collections or the store can break or look empty — coordinate with the hotfix.

**Files.** `vantage/game/src/ui/ui.gd` (`tap_up`, `tap_down`), `vantage/game/src/ui/store_screen.gd`, `vantage/game/src/ui/collection_screen.gd`, `vantage/game/src/ui/widgets.gd` (`WeaponStage`, `BundleStage`).

**Effort / credits / release.** Preview popup 4–8 h (v26). No tap fix needed. 0 credits.

**Images.** `store_tap_bugs.png`.

---

## What was not captured in-engine

- Teammate-behind-smoke and the live store menu (would need a signed-in match / menu boot; code paths are solid enough to fix from).
- Marshal and Operator ADS frames (xvfb loop covered Frenzy, Stinger, Guardian and Bulldog; the zoom-only code path is the same).
- Frenzy v2 side-by-side in the same Godot session (v2 is a backup folder, not a weapon key). Measurements and the v3 vs Stinger shots are in this folder.

## Pending Dinis decisions

- Approve the v25.2 / v26 split, or pull banners (issue 8) into v25.2.
- Frenzy: Meshy redo at 30 credits, or a free width-scale stopgap first.
- Operator / gun shots: start with the listed Freesound CC0 layers, or wait.
- ElevenLabs announcer lines for the plant (and later other round calls).
- No implementation until he says go. v25.1 stays a skins-only hotfix.
