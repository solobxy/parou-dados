# Valorant, frame by frame — notes for TURF (9 Dec 2026)

**What was watched.** YouTube refuses downloads from this server, so the two "videos" are public Twitch VODs from a Radiant streamer on the current client (patch 13.06+ UI):
- **Gameplay:** one full ranked match on Lotus, 13–7 win, from the lobby to the end screens (VOD 2945713350, 0:00:40–0:38:00). Overview every 10 s, then 2–8 frames per second around kills, the draw animation and the buy phase.
- **Interface:** lobby, career, bundle purchase, collection and skin-level upgrades between matches (VOD 2946437478, 0:09:20–0:15:00), plus deathmatch end and lobby from VOD 2949240630.

Not seen in these videos (the streamer hid the store page itself): the daily-offer store grid, Night Market, battle pass and agent contracts. Those are already covered by the earlier store research.

## Source A — ranked match, Lotus, streamer POV (Twitch VOD 2945713350, 0:00:40–0:38:00)
Times below are clip time (add 0:00:40 for the VOD).

### Pre-match flow (0:00–2:40)
- 0:00 Riot splash/loading art while client loads.
- 0:10 Lobby: 5 party slots in a row in the centre, own card in the middle, empty slots show "+". Mode chip on the left ("COMPETITIVE"), friends list on the right, big red FIND MATCH button bottom-centre. Background is dark with gold light streaks.
- 0:20 Queueing: background turns red, a timer appears bottom-centre (0:01) with a cancel icon.
- 0:30 Previous match scoreboard shown over the lobby (rows tinted green/red by team).
- 0:40 "MATCH FOUND" in huge red caps with a big countdown digit under it (2), dark background.
- 0:50–2:10 Agent select: 5×5 grid of square agent portraits on the left; full-size 3D agent standing centre on a themed backdrop (sky + runway); hexagon timer centred under the agent (77 → 0 s); red LOCK IN button right under the timer; your team's 5 portraits + names in a row at the bottom; top right: role icon + agent name in caps ("FADE"), row of 4–5 ability icons, passive + ability text. Hovering an agent swaps the 3D model before locking. After lock the agent loops an idle "personality" pose. Timer keeps running to 0 even when everyone has locked.
- 2:20 Loading screen: map name huge at top-centre ("LOTUS") with mode under it, a "VS" diamond in the centre, each team as 5 stacked horizontal banners (player card art strip + agent portrait + name), left = your team, right = enemies.

### Buy phase / round start
- Banner top-centre: plate with "BUY PHASE" and "PRESS B TO BUY" under it, for the whole buy time.
- Top bar: own team agent portraits on the left, score, round timer in the middle, enemy score + portraits on the right. Timer shows 0:30 buy, then 1:40 round.
- Teammates show as solid green silhouettes through walls (always in buy phase, briefly when called).
- Spawn barriers: glowing translucent walls until buy phase ends.
- Bottom HUD: HP (100) bottom-left with shield icon; 4 ability icons bottom-centre with charge pips; ammo bottom-right "mag | reserve" (e.g. 12 | 36); credits tiny under it; equipped-weapon list on the right edge (rifle, pistol, knife, spike).
- Buy menu (0:03:20): darkened full-screen overlay. Left column = each teammate (portrait, name, weapon icons, credits). Centre = grid by category: SIDEARMS | SMGS | RIFLES | SNIPER RIFLES | HEAVIES, with SHOTGUNS and MACHINE GUNS under. Right = light/heavy shields + a detail card for the hovered item (name, art, description). Bottom row = abilities with charge boxes and prices. Teammates can request weapons (request icon under each).
- Combat report card (right side, after death or at round start): per enemy agent, damage dealt / taken numbers (e.g. 130 / 110) with a body silhouette showing head/body/leg hits, plus ability damage list. When killed: a "KILLED BY" banner with the killer's player card art and weapon.

### Shooting and kills (frame-by-frame at 0:15:09.9–0:15:11.6, 60 fps source)
- Vandal (red/black skin) firing: ammo drops 14→9 in 0.625 s ≈ 9.75 shots/s, matches Vandal fire rate.
- Each shot: short thin tracer in the skin's colour (pink/red), very small muzzle flash, viewmodel kicks up and back a little and recovers between taps.
- Impact on enemy: orange/red spark puff at the hit point, enemy flinches; no blood decals.
- Taking damage: HP number changes instantly (100 → 88), red damage-direction arc near the crosshair.
- Kill (≈0.4 s after first hit): enemy drops into a ragdoll-style fall and the body stays on the ground; short skull/kill marker over the body.
- Kill banner: skin-specific circular emblem appears just BELOW the crosshair (lower-middle of screen, not at the HUD), pops in ~0.1 s, stays ~1.5–2 s, then fades. Each kill in the round uses the next level of the banner (1→5).
- Kill feed (top-right): new row slides in: killer side green (ally) / victim side red (enemy), weapon silhouette in the middle, headshot icon next to it; your own kills get a gold/yellow outline. Rows stack, newest at the bottom, fade after ~5 s.
- Right after the kill he switches to an ability: empty hands raise with a casting gesture (Fade). Weapon swap takes ~0.3 s.
- "SPECTATORS n" text top-right when dead teammates watch you.

### Round end / spike
- "WON" / "LOST" banner top-centre (plate, teal for won), subtitle with reason ("ENEMY TEAM ELIMINATED", "SPIKE DETONATED"...).
- "LAST ROUND BEFORE SWAP", "MATCH POINT", "CLUTCH" use the same plate style as BUY PHASE.
- Spike planted: the round timer turns into a red spike icon in the top bar; "SPIKE PLANTED" text strip; planting/defusing shows a progress bar under the crosshair ("ALLY PLANTING").
- "YOU HAVE THE SPIKE" hint plate under the timer at round start for the carrier.
### HUD close-up (0:35:28, full res)
- Bottom-left: shield icon + HP number ("30") inside a slanted parallelogram frame; low HP turns the frame red.
- Bottom-centre: 4 ability slots with key letters under them (C Q E X); charge pips under each; the ultimate (X) has a row of dots showing ult points (8 dots), filled dots = earned.
- Bottom-right: ammo "25" big + small bars for mag, reserve smaller; credits "¤ 1,400" under it.
- Top: location name ("A Main") above the minimap, top-left; team portraits with a small HP bar under each; dead allies greyed; score 12 – 7 either side of the round timer (1:04).
- Enemy name tags only when you look at them (white text "Brimstone" under the player).
- Skin detail: the "MONSTER" Vandal has an animated glowing screen/decal on the side of the gun that changes with kills (counter screen) — ultra-tier feature visible all the time in first person.

### Match end (0:35:30 → 0:37:10)
- 0:35:30 "VICTORY" in huge teal caps, final score small on each side (13 … 7), dark teal background with vertical light lines. (Defeat = red "DEFEAT".)
- 0:35:40 Map art loading screen with the map name ("LOTUS") while the results load.
- 0:35:50 End-of-game screen with top tabs: RESULTS › MVP · RANK · PROGRESSION · SUMMARY (moves on by itself, you can skip).
  - SUMMARY: "DAILIES 4/4" diamond check + "MISSIONS 0/0"; scoreboard table: Performance Score (0–500), KDA, Trades, First Bloods, Plants, Defuses; rows coloured by team (teal = yours, red = enemy), each row: agent portrait, rank icon, name. "MATCH REPLAY" download button. Requeue timer bottom-centre (0:02) with a red X to cancel.
- 0:36:00 Career page (opened by the player): tabs CAREER · RANK OVERVIEW · RANK LEGACY · MAP RATING · ACCOLADES.
  - Left: top-3 agent cards (big 2D key art, agent name, mastery level number between chevrons, e.g. "<11> JETT").
  - Centre: MATCH HISTORY list filtered by mode (dropdown "COMPETITIVE"), "show only replay downloads" toggle. Each row: agent portrait, rank icon with RR change (+18 / −18), KDA + score, result word coloured (VICTORY 13-7 green, DEFEAT 11-13 red, DRAW 16-16 grey), map image on the right, tags "MATCH MVP" / "TEAM MVP", download-replay button.
  - Right: COMPETITIVE card (rank emblem big, "RADIANT #325", RR bar) and PREMIER HUB team card (team name + logo).

### Global navigation (new 13.06 layout, seen on every menu page)
- Top bar: left red block = game logo + live queue timer + party/expand icon; then icons only: Play/Home, Agents, Career, Battlepass/Events, Collection, Store (cart).
- Right: mail, wallet chips (VP 434, Radianite 140, Kingdom Credits 9,467), settings cog.
- Second row = breadcrumb on the left ("CAREER") + sub-tabs, active tab underlined.
- Far right column: friends/party avatars, always visible.

### Buy phase close-up (0:28:50, full res)
- BUY PHASE plate has a header line "ROUND 16 ////// DEFENDERS" and "PRESS [B] TO BUY" under the big text.
- Floating loadout tags over each teammate during buy phase: portrait, name, credits (125), shield icon, weapon icon — you can see what everyone bought without opening the menu.
- Combat report (shows after you die, stays during the next buy phase, [N] to hide): header "KILLED BY REYNA" + killer's player card art + name ("Space Boy") + weapon skin name ("Wraith"). Rows per enemy you fought: OUTGOING damage (200, "KILLED") vs INCOMING damage (195, "KILLED YOU"), body icon with head/body/leg hit counts, an ALLY row for team damage, then ABILITY damage list with time.
- Voice comms list on the left: who is talking + their location ("In A Link – Team").
- Top bar: allies' portraits each with a thin white HP bar under it; round timer inside a hexagon; scores beside it.
- Knife out = ammo counter hidden, only credits bottom-right (¤ 3,150).

### Weapon draw / equip (0:27:04–0:27:06, 3 fps)
- Coming back from an ability: gun enters from the bottom-right, then the skin's draw flourish: gun tilts nearly vertical, left hand slaps the side, then drops into the idle pose. Whole draw ≈ 1.0–1.3 s; you can fire a bit before the flourish ends.
- The skin's animated side-screen keeps cycling (glitch colours, text, emoji) all the time.
- Enemy tracers are clearly visible as thin yellow/orange lines coming at you — that is how you read where shots come from.
- Destroying an enemy utility shows a red plate under the timer: "HAUNT DESTROYED".
- Kill effect of the skin: on kill, a burst of magenta/orange particles on the victim's body (0:27:10), short (~0.5 s).
## Source B — menus between matches (Twitch VOD 2946437478, 0:09:20–0:15:00, and VOD 2949240630 openings)

### Deathmatch HUD and end
- Top bar in deathmatch lists every player's portrait with their kill count; target score in the centre.
- "1 KILL REMAINING" red banner with the leader's name when someone is one kill from winning.
- "SINGLE KILL" text with a progress bar over the HP when you get a kill (DM streak feedback).
- "RESPAWNING IN 0.1" red plate under the timer; combat report stays on screen while dead.
- "DEFEAT" huge red text, your kills (29) in teal on the left, winner's score (40) on the right, chat log stays visible bottom-left.
- Transition art: full-screen key art (two agents walking to a portal), a white flash, then the next screen.

### Lobby (merged home + lobby, patch 13.06)
- Centre: 5 tall party cards (player card art, level badge at the top e.g. 856, signal bars, READY tag, name + title, rank emblem at the bottom); empty slots are outlined with "+".
- Left panel under the mode name: MAP POOL, LEADERBOARD, ENTER RANGE, PARTY CODE, PARTY CLOSED toggle, LEAVE PARTY — each a thin row with an icon on the right.
- "DAILIES 0/4 · [1] · MISSIONS 0/0" counter at the top-centre.
- Mode menu (click the mode name): LIMITED TIME (Gauntlet: Glitched), WARM UP (Skirmish 2v2, Deathmatch, Basic Training), ARCADE (Team Deathmatch, Spike Rush, Escalation), CUSTOM (Custom Game). Selected mode has a check mark.
- Queueing: the lobby background changes to the queue theme (red diagonal shards), timer chip bottom-centre (0:10) + cancel icon + "practice range" button beside it. Party chat line at the bottom ("[System] KC N4RRATE has joined your party").
- Backgrounds change with the selected mode (dark navy for normal, green jungle for Team Deathmatch).

### Store purchase flow (store page itself was hidden by the streamer)
- Clicking a bundle he can't afford: purchase panel "BUY VP" + "PRICE BREAKDOWN", text "requires 6,666 to purchase", refund-policy small print, bundle art on the right.
- "BUY VALORANT POINTS" full-screen page with a spinner while the payment page loads.
- After buying: "IN PROGRESS…" centred with a dotted spinner (≈2–3 s).
- Reveal screen: each item shown big in 3D on a dark blue background, a strip of all items in the bundle under it (page 1/2, arrows), tick marks on items already seen, buttons on the right: EQUIP (green) / EQUIPPED (greyed tick) and CONTINUE. Player card items show the card art standing in the middle.
- Single skin purchase: "PURCHASE" button with "remaining balance will be ¤ 80" line, then the same IN PROGRESS + reveal.

### Collection (patch 11.10 grid)
- One page: columns SIDEARMS | SMGS + SHOTGUNS + MELEE | RIFLES | SNIPER RIFLES + MACHINE GUNS | PLAYER CARDS + EXPRESSIONS.
- Each weapon is a tile showing the equipped skin and the weapon name small at the bottom-left; hovered tile gets a bright green border.
- Small yellow dot on tiles = new item not seen yet (new item indicator).
- EXPRESSIONS = a radial wheel of 4 sprays/emotes around a centre.
- Weapon page (click a tile): breadcrumb "← WARDEN", tabs SKINS / BUDDIES; left: grid of every owned skin for that weapon; centre: big 3D weapon you can rotate; name with tier icon ("▽ PRIME WARDEN"); LEVELS row (tick for owned level, locked icons for the rest); VARIANTS row of colour swatches; "▶ Variant 3" / "▶ Level 4" video preview button; bottom-right: "REQUIRES LEVELS 2-4 · VARIANT LOCKED" or "PURCHASE LEVELS 2-4" with a Radianite price (R 30). Each level purchase plays IN PROGRESS then unlocks; Radianite balance drops (140 → 10 in this clip).

### Agent select details
- Before anyone picks, the 5 bottom slots are empty boxes with "..." and player names; the background shows the map's sky.
- Timer 78–80 s; LOCK IN under the timer is greyed until you hover an agent.

## TURF vs Valorant — what we have and what is missing

| Area | Valorant (seen) | TURF now |
|---|---|---|
| Round plates | ROUND n + side, MATCH POINT, LAST ROUND BEFORE SWAP, CLUTCH, WON/LOST + reason | All of these now (MATCH POINT, SWAP, CLUTCH added today) |
| Location name | Callout under/over the minimap ("A Main") | Added today, under the minimap |
| Kill banner | Skin emblem under the crosshair, level 1–5, own sounds | Same (position, tiers, per-skin sounds) |
| Kill feed | Ally/enemy colours, weapon, headshot icon, own kills outlined gold | Colours, weapon, headshot icon — **no gold outline on own kills** |
| Combat report | KILLED BY + killer card + skin name, outgoing/incoming per enemy, hit body icon, ability damage | Has KILLED BY and damage rows — **no killer card art, no skin name, no hit body icon** |
| Buy phase | Floating loadout tags over teammates (credits, shield, gun) | Done (v33) |
| Utility destroyed | Red plate "HAUNT DESTROYED" | Done (v33) |
| Match found | Full-screen "MATCH FOUND" + countdown digit | Only a queue state + music — **no screen** |
| Agent select | Themed map backdrop (sky), 5×5 portrait grid, hex timer, team row at the bottom | Dark background, agent row at the bottom, list on the left — works, less flashy |
| Loading screen | Map name + VS + two columns of player card banners | Check / likely simpler |
| End of game | VICTORY/DEFEAT big + score, tabs MVP · RANK · PROGRESSION · SUMMARY, Performance Score 0–500, trades, first bloods, plants, defuses, requeue timer | Result screen with MVP — **no Performance Score, no extra columns, no requeue** |
| Career | Top-3 agent cards, match history (result, KDA, RR ±, map, MVP tags), rank card | Done (v39): career screen with match history |
| Lobby | 5 party cards, mode menu by category, map pool, leaderboard, party code, background changes when queueing | Different layout — **no party cards / mode categories** |
| Bundle purchase | IN PROGRESS loader, then reveal: item big in 3D + strip of all bundle items + EQUIP / CONTINUE | Buy goes straight through — **no reveal screen** |
| Collection | Grid by weapon class, player cards, expressions wheel, yellow "new" dots | Collection screen exists — **no "new" dots** |
| Skin levels / variants | LEVELS row, VARIANTS swatches, video preview, buy levels with Radianite | **Missing (one look per skin)** |
| Skin draw animation | Premium+ skins have their own draw flourish (gun flips up, hand slap) ≈1.2 s | Done (09/12): Premium+ skins tilt nearly vertical, roll and slap, 1.1 s |
| Animated skin parts | Glowing side screen that animates all the time (MONSTER Vandal) | Glow mask only |
| Deathmatch | Kills per player on the top bar, "1 KILL REMAINING", respawn timer | **No deathmatch mode** |

## What to do next (in order)
1. Purchase reveal screen (IN PROGRESS → item in 3D → strip → EQUIP / CONTINUE). Cheap, big "feels like Valorant" win.
2. MATCH FOUND full-screen with countdown.
3. Gold outline on your own kill-feed rows; "<ABILITY> DESTROYED" plate.
4. Buy-phase loadout tags over teammates.
5. Combat report: killer card + skin name + hit body icon.
6. End of game: Performance Score, trades / first bloods / plants / defuses, requeue timer.
7. Per-skin draw flourish for Premium+ skins.
8. Collection "new" dots; skin levels/variants later (needs a Radianite currency).
9. Career match history; lobby party cards and mode menu; deathmatch mode.
