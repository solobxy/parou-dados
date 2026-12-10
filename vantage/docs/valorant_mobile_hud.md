# Valorant Mobile HUD, frame by frame (10 Dec 2026)

**What was watched.** Twitch VOD **2953947011** (Valorant Mobile, Chinese client 1.26, 720p30, Lotus/Haven-like maps). I downloaded 15 minutes (VOD 1:03:00–1:18:00) and pulled every frame at 5 fps. Then I read the HP number of every frame with tesseract to find each moment the player takes damage (100→47, 100→67, 100→74→48→22, death at 1:07:26). Around each hit I looked at 15–30 fps bursts. The TURF part was checked with screenshots from a real local match (`/home/claude/reports/vmhud/*.png`). Earlier notes on Valorant PC are in `valorant_video_notes.md`. The VODs listed in the task but not watched this time are 2953670269, 2954423888, 2953298740 (portrait capture) and 2572816414 (already covered on 10/12).

Times are VOD time (h:mm:ss).

## Getting shot (what the owner asked for)

| Moment | What is on screen | Seen at |
|---|---|---|
| Shot lands | The HP number changes in the **same frame** as the hit (100 → 74 → 48), with no count-down. The HP bar under it jumps to its new length at the same time; there is no "chip" trail. The shield number drops to 0 before HP goes down. | 1:08:55.8–1:08:56.1 (30 fps), 1:04:35.5 |
| Direction | A **thin amber/orange arc** (not red) on a ring around the crosshair, about 1/4 of the screen height out. It points toward the shooter and has a small tooth in the middle pointing outward. It covers about 70–90 px at 720p, appears within one frame and stays about 0.6 s, then fades out by about 1.0 s. A second hit refreshes it. | 1:04:35.6–1:04:36.0, 1:06:16.1–1:06:17.0, 1:07:25.8 |
| Screen edges | **No red vignette or edge glow** in any hit frame on mobile. Valorant PC shows a red glow on the edge facing the attacker (see the earlier notes, tarik VOD). | all hits above |
| Camera | No visible aim punch or flinch. The view does not move between the frame before and the frame after a hit (the slow-down is movement tagging, which TURF already has on the server: `match.mjs` damage → `tagT`/`tagMul`). | 1:06:16.0 → 1:06:16.1 |
| Enemy tracer | The enemy's tracer passes close to the camera as a big warm streak (yellow to orange to red) for 2–5 frames, which tells you where it came from. | 1:04:35.0–1:04:35.6, 1:06:16.0 |
| HP 50 and below | The HP bar turns **red**; the number stays white. | 1:08:56.0 ("48") |
| HP 30 and below | The number turns red too, and the number and bar **pulse together between white and red once per second** until healed. No screen effect. | 1:08:56.4–1:09:01 ("22") |
| Death | Cut to a death camera behind your own falling body, with the killer in view. The amber arc stays for about 0.3 s. The combat report shows at once, bottom right (damage dealt / taken). Bottom HUD hides. | 1:07:26.4–1:07:28 |

## Other HUD items checked against the VOD

| Idea | Verified? | Notes |
|---|---|---|
| Site markers with distance ("B 36 m") | **Yes** | Small letter in a thin ring at each site's position, drawn over walls. Only one site shows the distance under it ("36 米" at 1:03:10 buy phase, "22 米" at 1:06:00 live round), the other letters have no number. Shown in buy phase and in the live round. |
| Off-screen / through-wall teammates | **Yes**, as flat teal silhouettes through walls (1:03:50 live round, 1:06:16) | Not arrows at the screen edge: allies behind walls are drawn as a solid teal shape. |
| Ability held: fire button turns into the ability, red CANCEL | **Yes** (1:08:20 buy phase: big red round "取消" CANCEL top-right of centre plus a "释放" release button with the ability icon; 1:06:00: drone aim with an X at top right) | **Not built.** In TURF abilities fire on tap, with no equip/aim step. Adding one changes how every ability is used, so I left it for a decision. |
| CANCEL while defusing | **Yes**, a red X "取消" box right of the crosshair while defusing (1:04:42) | TURF defuses only while USE is held, so letting go already cancels. Not needed. |
| Location name under the minimap | **Yes** ("守方重生点" = defender spawn, "C部署区") | TURF already has it. |
| "Ult ready" line for allies | **Not seen** in these 15 minutes | Not built. |
| Kill feed position | On mobile it sits **top-left under the minimap**, with roman numerals for multi-kills (1:04:42) | TURF keeps it top-right like PC. Not changed. |
| Weapon request plate ("requesting Vandal") under the timer | **Yes** (1:03:20) | Not built. |

## What changed in TURF

- **Damage arc** (`hud.gd` `DamageIndicator`): thin amber arc (3 px plus a dark under-stroke) with a tooth pointing to the shooter, on a ring at 25% of the screen height. It widens a little with more damage. It fades in over 0.06 s, holds, and fades out by 1.0 s (was red, 6 px, 1.2 s, no tooth). The red glow on the attacker's side stays, because it is what PC Valorant does.
- **Edge vignette** (`DamageVignette`): kept because the owner asked for red at the edges on 10/12, but lighter and shorter: up to 0.5 instead of 0.85, and it decays faster. The direction now comes from the arc and the side glow. The low-HP pulse at the edges is unchanged.
- **HP readout** (`Hud.hp_colors`): the bar is white above 50 and red at 50 and below. At 30 and below, the number and the bar pulse white↔red at 1 Hz. Before, both turned red at 30 with no pulse.
- **Site markers** (`Hud.SiteMarks`): each site letter in a small ring at the site's centre, drawn over walls in the buy phase and the live round. The nearest site shows "NN m" under it, and the letter hides when you are within 7 m of it. Setting: *Settings › Interface › Site markers* (on by default).
- **Teammates through walls** (`assets/chars/ally_xray.gdshader`, `remote.gd`): a flat teal silhouette at 55% alpha, drawn only where a wall is in front (inverted depth test in Godot 4.7). It is removed when the teammate dies. Setting: *Teammates through walls* (on by default, applies from the next match).
- Dev hooks: `--open=hurt` (22 HP, faces the nearest site, takes a 52-damage hit from front-left, and the arc is held for the screenshot) and `--open=xray` (faces the farthest living teammate).

## Proof

- `/home/claude/reports/vmhud/hurt4.png`: amber arc upper-left toward the shooter, red glow at that edge, HP 22 mid-pulse, site marker "74 m" under the crosshair.
- `/home/claude/reports/vmhud/buy2.png`: buy phase, "A 83 m" site marker with nothing staged.
- `/home/claude/reports/vmhud/xray3.png` (zoom `xray3_crop.png`): teal silhouettes of three teammates behind a building, the "A" site marker.
- VOD frames: `/home/claude/reports/vmhud/b1.jpg` (30 fps hit), `b2.jpg`, `b3.jpg` (HP bar at 30 fps), `s3hp.jpg` (low-HP pulse), `b4.jpg` (death), `q4.jpg` (site markers, CANCEL, teal ally).
