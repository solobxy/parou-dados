# Viewmodel study: knife and weapon holds, draw, inspect, skin flourishes and ADS (10 Dec 2026)

How Valorant (PC and Mobile) holds the knife and guns in first person, frame by frame, and what TURF changed to get
the same feel. Only poses, timing and choreography were taken; no Riot models, textures, animation data or icons.

## How it was watched
YouTube is blocked on this server, so public Twitch VODs were read with `yt-dlp -g` and `ffmpeg`: bursts of 3–15 fps
around each moment, put on contact sheets and looked at one by one. For the Operator clip every frame was decoded
at 15 fps (seeking inside HLS is not frame-exact; the decoded run is).

| Source | What | Times used |
|---|---|---|
| Valorant Mobile, Twitch VOD 2953947011 (CN client) | knife idle, draws, inspects, skin knives, pistol skin inspect | 858–860, 1034–1041, 1178–1181, 1298–1301, 1358–1361, 1478–1481, 1598–1601, 1737.7–1738.5 s |
| Valorant PC, Twitch VOD 2948051417 (buy phase, skin knife) | knife idle on PC with the left hand | 886–890 s |
| Valorant PC, Twitch VOD 1223820208 (39 s Operator clip) | scope in / scope out | 4.4–8.2 s, 10.5–11.4 s |
| Valorant Mobile 2953947011 | hip pose of an SMG while suppressed (not ADS) | 1313–1317 s |

## What was seen

### Knife idle
- Mobile (858–860 s, 1738.6 s): right hand in a hammer grip at the bottom-right corner, wrist cut by the screen edge.
  The blade points up-left at the screen centre, 15–25° above horizontal; tip at about 55 % across, 70 % down.
- The LEFT hand is in view at the bottom-left (x 23–41 %, lower 30 % of the screen): open, fingers relaxed and a bit
  spread, back of the hand towards the camera, fingers pointing up-right towards the knife. A guard, not a grip.
- PC (886–890 s): same idea, bigger and more central: blade nearly horizontal to the left, tip at 38 % / 58 %; the left
  forearm crosses the bottom of the screen and the open hand points at the right wrist.
- The left hand sways on its own while walking; it leaves the screen during the inspect.

### Knife draw (equip)
1737.83 → 1738.43 s at 15 fps, about 0.5 s in all:
- 0.00 s knife enters from the right edge, low, blade almost flat pointing left.
- +0.07 s the hand sweeps up and in, the blade rotates up towards the centre.
- +0.13–0.27 s highest point (above the idle pose); the left hand comes up from the bottom-left about 0.1 s after the knife.
- +0.27–0.6 s settles down into the idle with a small overshoot.
- Knife → rifle (1299.48 → 1299.88 s): the knife drops out in ~0.07 s, the rifle rises from the bottom-right in ~0.4 s.

### Knife inspect (standard knife)
1034.0 → 1036.0 s, one cycle ≈ 2 s:
- raise: the knife comes up almost vertical, tip up (≈0.3 s); the left hand drops out of view.
- show the flat: the fist turns so the face of the blade faces the camera; held ≈0.7 s.
- tilt the other way to show the other side (≈0.4 s), then back down to the guard (≈0.4 s).

### Skin knives
- 1178–1181 s (curved premium knife) and 1600.3–1600.7 s: the skin knife is drawn and held upright along the right
  edge, blade vertical, showing its face, before it settles — a distinct draw from the standard knife.
- 1358–1361 s: another skin knife with its own idle (blade up and forward) and a slash with a coloured trail.

### Gun inspect
Pistol skin inspect (1598.0 → 1599.7 s): the muzzle tips up (≈60–70°) and the gun rolls to show its left side, then
it lowers and turns to a clean side profile (muzzle to the left), then back to the hip.

### ADS / scope
- Operator, scope in (4.4–5.6 s, every frame at 15 fps): from the hip, in ~0.07 s the gun swings to the centre and
  straightens; at +0.13 s the scope's eyepiece is in the middle of the screen; at +0.2 s the scope overlay is on,
  already at full zoom. The FOV does not ease in before the overlay: it switches with it.
- Scope out (after the shot at 7.07–7.13 s and 10.6–10.8 s): the overlay is gone in one frame; the gun reappears near
  the centre and swings back to the hip in ~0.1–0.15 s (faster than going in).
- Rifles with iron sights / holo (Vandal-like): not caught on video this time (mobile players here use hip fire). From
  earlier notes and general knowledge (grade C): the gun rises to the bottom-centre with the sight under the
  crosshair, short zoom (1.15–1.25×) in about the same 0.15 s, out a bit faster.

## What TURF changed (branch feat/knife)

All poses pass `--dev=arms_check` (ARMS OK, worst wrist 69° of 72, worst roll 89° of 90); `--dev=clipcheck` total
stays 561. New dev tool `--dev=vmstudy --set=knife|skins|guns|ads|scope|lh|kpose` freezes any frame of these animations
in a plain scene (fast on llvmpipe) and writes full frames.

- **Knife idle** (`VM_POSE.edge`): higher and more central, blade tilted ~25° up towards the centre.
- **Left-hand guard with the knife** (`KNIFE_LH`, `_knife_lh`, `arm_targets`): the free left hand now sits at the
  bottom-left, open (curl 0.12), forearm rolled 85° (back of the hand up, fingers towards the knife), with its own slow
  breathing. It comes in after the knife on the draw, leaves the screen during the inspect and pulls back a little on a
  stab.
- **Knife draw** (all knife forms, `_draw_k`, 0.5 s for the standard knife): enters from the right, low and flat, rises
  above the guard and settles with a small bump. The generic "rise from below" switch motion is turned off for the knife.
- **Standard knife inspect** (variant 0): raise towards vertical, turn the fist to show the face of the blade and hold,
  tilt to the other side, back to the guard. Variants 1 and 2 kept.
- **Skin flourishes** (`skins.json` `kdraw` / `kinspect`, gated by the skin's "flourish" level when the collection has
  levels): `rise` (lifted upright along the right edge showing the face, like the skin draws at 1180 / 1600 s), `twirl`
  (spins twice on the blade axis), `toss` (thrown up end over end and caught; the hand opens while it is in the air).
  Voidglass: rise on draw, twirl in the inspect. Ember: toss on both. Butterfly and karambit keep their own animations.
- **Gun inspect** (all guns): two phases like the pistol skin inspect — muzzle up and roll to show the left side, pause,
  then turn to show the right side (slide / magazine checks stay where they were), then back. Peak yaw lowered to 60 %
  of the old one so the left hand stays within its limits (the Stinger failed at 70 % with the full turn).
- **ADS timing**: in 0.15 s with a fast start (ease-out), out in 0.11 s with smoothstep (was 0.16 s both ways).
- **Scopes** (Kestrel, Outrider, Longbow): before, the arms vanished and the scope overlay appeared the same frame you
  pressed. Now the gun swings to the centre (scope eyepiece to the middle, 45 % of the way, then pulled back until the
  left hand reaches the handguard) and the overlay plus the zoom switch on only when the raise reaches 0.9
  (`ViewArms.SCOPE_SHOW`, `MatchView.scope_view()`, crosshair); leaving the scope snaps the FOV back and the gun returns
  from the centre. Scope eyepiece points added to `weapons.json` (`ads.sight`, measured with `--dev=ads_sight --measure`,
  3 cm below the top of the scope).

## Known gaps
- ~~The aimed (100 %) pose of the iron-sight rifles failed `arms_check --ads`~~ fixed 10 Dec, see below.
- No iron-sight ADS footage was found in these VODs; the rifle ADS timing is the old notes plus the scope measurements.
- The left hand is limited by arm reach: it cannot go as far left as on Valorant PC without moving the shoulders.

## ADS arms and real-scale step 2 (branch feat/ads, 10 Dec 2026)

**Rifle ADS anatomy.** Aiming scales the gun 2.6x around the rear sight (z x0.5, 22° pitch), so the pistol grip
ended up 45 cm behind and 30 cm below the eye: the right arm reached backwards and the forearm rolled up to 150°
(`arms_check --ads`: 20 failures on Vanguard, Phase, Sentry, Mastiff, Anvil, Titan, Hornet). `ViewArms._ads_arms` now
carries the arms with the aimed gun: the arm model is moved and scaled (x1.33–1.46) so that both grips keep the
geometry they have at the hip (`m = |grip L - grip R| aimed / at the hip`, the right grip as the anchor). The hands
stay on the grips of the visible gun; ads50 is the same mapping half way. Result: ARMS OK with the aimed pose always
checked (worst wrist 65°, roll 85°); the rear sight lands on the same pixel as before in `--dev=ads_sight` (all 8
guns 800,585 at 1600x900, unchanged); arms stay off screen when aimed (pixel diff of the ADS shots: 0 on 5 guns, a
sleeve edge in the bottom corners on Stinger and Vanguard). `fparms --ads --wide` has far views (back, side, below)
that show the right hand on the grip with the elbow down and back instead of the forearm twisted under the gun.

**Tests now see the game's shoulders.** `arms_check`, `clipcheck` and `handfit` ran without the per-gun shoulder
offset of `VM_POSE[2]` (only `_process` applied it). With it the real clip total was 980, not 561 (Longbow right hand
38 -> 416). All three now set `_sh_off`.

**vmpose --clip --start.** Adds to the error: hand vertices inside the gun (same test as clipcheck, sampled 1 in 3,
only for poses that already win), "elbow behind the wrist, wrist behind the grip" (camera z, cm), and the right
forearm at reload 30 %/60 % (the reload tilt pushed a first Longbow solution to 92°). `--start` starts from the current
VM_POSE. About 5 minutes per gun.

**Longbow.** The left grip in `grip_fix.json` was the left edge of the 7 cm wide stock (the 3.5 cm cut only caught
one side; centre x -0.0075, r 1.45 cm, while the stock centre is x +0.025): written by hand (centre 0.025, -0.06,
r 3.7 cm, outline of the lower stock) and kept in `KEEP_L`. Left hand 306 -> 25 with that alone. New pose from vmpose:
right hand 416 -> 0, left 26, roll -1.4°, same screen placement (scope at the right edge, left forearm in view, right
hand off screen). Clip total 980 -> 284; the rest are fingertips (at most ~30 per gun).
