# Map design for TURF (Valorant-style, original layouts)

Rule: maps play like Valorant (same structure, scale and pacing) but every layout is our own. No copies of Riot maps, not even with small changes.

## What Riot says about how they build maps (their dev blogs)
- Each map starts from one design question / hook, and is pushed in that one direction instead of trying to suit every weapon and ability (Fracture blog). Split's hook was an off-site position you must hold to take or keep each site.
- Process: proposal with a goal and constraints, then a greybox (plain blocks) that is played and changed several times a week until it plays well; only then block-in (every wall and piece of cover fixed), then art (Ascent blog).
- Sightlines, encounter distances and opening widths are all tuned in the greybox by playtests (Ascent blog).
- "Clean zone": keep detail below ~0.3 m and above ~2.7 m; between those heights walls stay plain so heads and bodies read clearly (Ascent blog).
- Sites are marked by architecture (a high site and a low site, a landmark per area) so players know where they are (Ascent blog).
- Defenders need a safe rotation through their own spawn, or post-plant attackers can trap them there (Fracture blog).
- Neutral areas must be worth taking for defenders, and work as either a flank route or a retake route (Fracture blog).

Sources: playvalorant.com dev blogs "The Birth of Ascent", "The Creation of Split", "Controlled Ruptures - Making VALORANT's Fracture".

## Our structure for every map
- 2 sites (A and B), 3 lanes (A, mid, B), mid connects to both sites.
- Or 3 sites (A, B and C, like Valorant's three-site maps): B in the middle in front of the defender spawn, 5 attacker
  lanes (A long, A short, B main, C short, C long), mid connects to all three; defenders rotate behind the sites.
  Rotations between neighbouring sites are shorter than on 2-site maps (defenders are spread 2-1-2).
- Defender spawn close to both sites; attacker spawn far, with a buy phase that covers the extra distance.
- Each site: 2-3 entrances, a choke before each, cover for 2-3 defenders, one height or default plant spot.
- A door or other mechanic only if it answers the map's one design question.

## Measured on LUMEN (server nav paths, 6.75 m/s run, buy-zone edge to plant zone; see the LUMEN section below)
| Route | Distance | Time |
|---|---|---|
| Attackers → A (shortest) | 83.4 m | 12.4 s |
| Attackers → B (shortest) | 92.1 m | 13.6 s |
| Defenders → A | 37.9 m | 5.6 s |
| Defenders → B | 38.2 m | 5.7 s |
| A ↔ B rotation (through the Cinema) | 80.7 m | 12.0 s |

Target ranges for new maps (our estimate, grade C until playtested): defenders reach a site 3–7 s before attackers can; attackers 12–18 s to either site; a rotation 10–16 s; the two attacker routes within 2 s of each other.


## Scale (13/12/2026: maps shrunk to Valorant size)
Dinis: the maps were far too big, too much walking. Every generator now passes its output through `tools/map_scale.py`
(`ESCALA` at the top of each `gen_map_*.py`). It removes whole 0.5 m columns and rows that repeat their neighbour across
the full map, spread evenly, so nothing disappears: open streets and long walls get shorter, while doors, stairs, cover,
ledges and wall thickness keep their sizes. No strip gets narrower than 2 m. Heights do not change. Everything stays
on the 0.5 m grid, so the bot grid and collisions match. `meta.scale` holds the factor and the removed columns and rows;
`server/test/map_scale.mjs` converts the original plan coordinates the tests use.

| Map | Footprint before → after | X / Z factor | Attackers → nearest site (buy edge, 6.75 m/s) |
|---|---|---|---|
| LUMEN | 128 × 130 → 96 × 98 m | 0.75 / 0.75 | 83.4 m / 12.4 s → 56.2 m / 8.3 s |
| KILN | 124 × 118 → 90 × 85 m | 0.72 / 0.72 | 88.2 m / 13.1 s → 58.1 m / 8.6 s |
| LOTA | 124 × 120 → 102 × 94 m | 0.82 / 0.78 | 82.0 m / 12.1 s → 65.1 m / 9.6 s |
| BRUMA | 160 × 140 → 120 × 102 m | 0.75 / 0.73 | 88.3 m / 13.1 s → 64.3 m / 9.5 s |
| ADEGA | 144 × 128 → 114 × 96 m | 0.80 / 0.75 | 85.7 m / 12.7 s → 63.6 m / 9.4 s |
| SALINA | 144 × 122 → 104 × 88 m | 0.72 / 0.72 | 87.9 m / 13.0 s → 64.3 m / 9.5 s |

New target ranges, used by the route tests: attackers 8–13 s to the nearest site (each lane 8–14 s); defenders
2–5.5 s (SALINA B 6.5 s); defenders 3.5–7 s ahead of attackers; rotation 7–12 s (through spawn up to 14 s); mid contest
within 3 s; sites at least 45 m apart (BRUMA neighbours 30 m).
Side effect: open areas shrink more than detailed ones, so attackers now reach mid relatively earlier on LUMEN (4.8 vs
7.1 s, was 7.1 vs 8.0), ADEGA (4.6 vs 7.3) and SALINA (5.8 vs 8.1). On LOTA the three lane ranges moved closer together
(longest sightlines 35.5 / 31.1 / 19.5 m), and on SALINA dropping into the pans now saves less time (0.9 s, was 2.5 s).
Check these in playtests.

## Checks before a map ships
- `server/test/*` route test: the timings above inside the ranges.
- Bots can walk between every callout (nav grid).
- No sightline from one spawn into the other.
- Screenshots from every callout (`--dev=mapview`).

## KILN (2.º mapa, tools/gen_map_kiln.py)
Hook: who holds the Gantry? A 2.8 m loading gantry links A and B over the defender edge of mid: the defenders' fast rotation, but it faces mid and has a stair in the middle, so taking mid lets attackers cut it or enter either site from above. A is the low site (kiln yard, chimney landmark), B the high site (loading dock at 1.2 m). No doors.

Measured by `server/test/kiln_map_test.mjs` from the buy-zone edge (barriers) to the plant zone, server nav paths at 6.75 m/s:
| Route | Distance | Time |
|---|---|---|
| Attackers → A | 91.4 m | 13.5 s |
| Attackers → B | 88.2 m | 13.1 s |
| Defenders → A | 34.9 m | 5.2 s |
| Defenders → B | 37.7 m | 5.6 s |
| A ↔ B over the Gantry | 76.4 m | 11.3 s |
| A ↔ B through spawn | 94.9 m | 14.1 s |
| Attackers → middle of the Gantry | 64.9 m | 9.6 s |
| Defenders → end / middle of the Gantry | 36.0 / 82.1 m | 5.3 / 12.2 s |


## LOTA (3.º mapa, tools/gen_map_lota.py)
Hook: pick your range. Each lane is built for one fight distance, so choosing a lane is choosing a gun: the Long Quay to A runs straight along the sea wall (longest sightline 49.8 m: rifles and snipers), mid goes through the Lota, the covered fish-auction hall (pillars, stalls and the auctioneer's podium: longest sightline 34.4 m), and the fishermen's alleys to B turn every 16–18 m (longest sightline 24.2 m, lobby included: shotguns and SMGs). Measured by the test with eye-to-chest rays between every pair of floor points of each lane on a 1 m grid. Theme: a northern Portuguese fishing harbour (whitewashed houses with a blue painted base, granite quay, red crane, a blue trawler on A as the landmark, lighthouse out at sea). A is the open pier head with the sea on the west (no floor under the water: falling in kills, and a dropped spike goes back to the nearest floor); B is the enclosed net yard with a 1 m stone terrace. The sea wall is 1.5 m, too high to jump (tested). No doors, no teleporters.

Measured by `server/test/lota_map_test.mjs` (same method as KILN: buy-zone edge to plant zone, server nav paths at 6.75 m/s):
| Route | Distance | Time |
|---|---|---|
| Attackers → A (shortest) | 82.0 m | 12.1 s |
| Attackers → B (shortest) | 84.0 m | 12.4 s |
| Attackers → A by the Long Quay / through the Lota | 88.3 / 86.1 m | 13.1 / 12.8 s |
| Attackers → B by the alleys / through the Lota | 96.6 / 98.4 m | 14.3 / 14.6 s |
| Defenders → A | 42.7 m | 6.3 s |
| Defenders → B | 36.5 m | 5.4 s |
| A ↔ B through the Lota | 82.4 m | 12.2 s |
| A ↔ B through spawn | 101.6 m | 15.0 s |
| Attackers / defenders → centre of the Lota | 47.0 / 47.6 m | 7.0 / 7.1 s |

## BRUMA (4.º mapa, o primeiro com três sites, tools/gen_map_bruma.py)
Hook: stand or crouch? The tea bushes are 1.35 m hedges: standing (eyes 1.62 m) you see over every row and are seen;
crouched (1.3 m) you vanish behind them but are blind. The C lane (the Terraces) and C site (the Tea Rows) are built of
these rows and mid has a few: every fight in the rows is a choice between information and safety. A (the Factory) is the
opposite: walls and machines, close fights. Theme: an Azorean tea estate in the mist (whitewashed walls with black basalt
cornerstones, basalt cobbles, green tea machines, red volcanic soil between the rows, a blue Holy Spirit chapel (império)
as the C landmark, a basalt chimney on A, the covered weigh house on B, cryptomeria trees outside the walls). Three
sites: A west (walls, machines), B centre (in front of the defender spawn, half roofed, one attacker entrance through
the Weigh Lane elbow), C east (tea rows, a 1 m upper terrace, a 9 m gate from the Terraces). Defenders reach A and C by the
West/East Halls (two doors into each outer site, for retakes) and B by two stairs, one on each side, so A ↔ B and B ↔ C are
equal. No doors, no teleporters.

Code for three sites (works for any number; 2-site maps unchanged): `meta.sites` with A, B, C; Match.inSite, plant and
defuse by rectangle; bots pick a site among all (Match.pickBotSite), keep a plan per site (`meta.bots.C`) and defend
2-1-2 (A, B, C, A, C, then mid); «Going C» ping (`goc`, refused on 2-site maps) and in the client wheel in place of NICE
on 3-site maps; floor letters, painted borders, zone colours (`accent` A/B/C), HUD site markers and minimap are per site.

Measured by `server/test/bruma_map_test.mjs` (same method as KILN/LOTA: buy-zone edge to plant zone, server nav paths at
6.75 m/s). Targets for three sites (our estimate, grade C until playtested): attackers 12–18 s to every site and every
lane, the three shortest within 2 s; defenders 3–7 s and 5–9 s ahead; neighbouring rotations 7–11 s (shorter than the
10–16 s of 2-site maps) and within 1.5 s of each other; A ↔ C 12–17 s; a neighbour arrives before attackers can enter
and plant (defender lead + 4 s).

| Route | Distance | Time |
|---|---|---|
| Attackers → A (shortest / A Long / A Short) | 99.6 / 102.8 / 100.0 m | 14.8 / 15.2 / 14.8 s |
| Attackers → B (B Main) | 91.0 m | 13.5 s |
| Attackers → C (C Short / C Long through the Terraces) | 88.3 / 117.0 m | 13.1 / 17.3 s |
| Defenders → A / B / C | 41.4 / 32.6 / 42.3 m | 6.1 / 4.8 / 6.3 s |
| A ↔ B rotation (A Link) | 54.2 m | 8.0 s |
| B ↔ C rotation (C Link) | 55.8 m | 8.3 s |
| A ↔ C rotation (through the links and B stairs) | 105.2 m | 15.6 s |
| Attackers / defenders → Weigh Lane (contested mid) | 71.0 / 63.3 m | 10.5 / 9.4 s |

Hook measured with eye rays: across every hedge (57 points) a standing player sees the head of a standing player on the
other side and a crouched player is hidden from a crouched one; longest sightline in the Terraces 71.4 m standing,
21.8 m crouched. Walking into a hedge does not go through it. No sightline between the spawns (1.25 M rays).

Bots only, 5v5 (12 games, 256 rounds, unrated): attackers win 53% (A 55%, B 33%, C 71%); the same script gives 49% on
LOTA and 46% on KILN. The first version gave 70%: plants happened with 3 defenders alive and the retake through one door
into an open yard failed. Fixed with a second defender door into A and C, low sheds between the doors (cover to retake),
a 9 m C Gate instead of the 16 m mouth of the Terraces, hard cover on C (Tea Cart) and bot hold spots behind cover.
Tried and dropped: bots rotating on a teammate's call (no measurable change). These numbers were with the old bots;
see «Balance» below for the 10/12 changes (A Link, C Link, middle door on A) and the numbers with the new bots.

## Balance (bots only, 10/12)
Targets (Valorant-like): attackers win 45–55% of rounds on every map and on every site; similar plant rates per site;
defenders reach each site 5–9 s before attackers; neighbouring rotations similar; no spawn sightlines; no one-way angles;
cover to retake each site.

Method: `server/test/map_balance.mjs` plays bots-only 5v5 unrated matches with a seeded `Math.random` (same seed and same
map = same match, so before/after use the same seeds) and prints attack win % overall and per attacked site (the site
the attacking bots chose that round) with a 95% Wilson interval, plant rate and time, wins after planting, defuses,
players alive at the plant, where the first death of each round happens, and where retaking defenders and post-plant
attackers die (`--json` + `tools/balance_heat.py` draws those deaths on the map). `server/test/map_rules.mjs` checks that
sightlines between standing eyes are symmetric (no one-way angles: 40,000 random pairs per map, none) and prints, per
site, how many entrances the defenders' shortest retakes use and how much of the last 25 m is seen from the spike.

Bots are a proxy, not players: they do not fake, they rotate on fixed rules, they place utility simply, and they
choose sites at random. A 32-game run is about 640 rounds (about 320 per site on 2-site maps, 210 on BRUMA), so the
95% interval is about ±4 points per map and ±6–7 per site; differences smaller than that are noise (the same map gave
A 53% and 79% on two 8-game runs with the old bots). Grade C until there are numbers from players.

The new human-like bots (merged from fix/v27-pedidos, 10/12) changed the picture: with the old bots plants happened
in ~95% of rounds and retakes decided everything; with the new ones plant rates are 40–75% and fights before the plant
matter. All numbers below are with the new bots.

| Map | Before (seeds 1–32) | After (seeds 1–32) | After (seeds 101–132) | After, both (≈1,280 rounds) |
|---|---|---|---|---|
| LUMEN (old traced layout, replaced 11/12) | 54% (A 56, B 52) | — | 53% (A 55, B 51) | 53.5% (A 55.5, B 51.5) |
| KILN (unchanged) | 50% (A 51, B 49) | — | 54% (A 51, B 56) | 52% (A 51, B 52.5) |
| LOTA | 56% (A 56, B 56) | 48% (A 47, B 50) | 55% (A 52, B 58) | 51.5% (A 49.5, B 54) |
| BRUMA | 50% (A 64, B 34, C 54) | 50% (A 57, B 42, C 50) | 54% (A 58, B 50, C 56) | 52% (A 57.5, B 46, C 53) |

Plant rate per site after (both seed sets): LUMEN A 51–52% / B 55–56%; KILN A 45–50% / B 53–57%; LOTA A 40% / B 45–50%;
BRUMA A 73–74% / B 70–77% / C 66–70%. First kills: attackers get 46–56% on every map.

What changed and why (from the retake death maps):
- LOTA: every retake entered from the east side of each site (A Link into the NE corner of A, the Salt Store door; B
  Link into the NW corner of B, the Net Loft door), single file, and attackers holding the spike behind the boat (A) or
  the net racks (B) won the retake. The A Link now enters the middle of A's north side, behind the boat, and the B
  Link has a second door in the middle of B's north side. Defenders → A 5.0 → 6.3 s (lead still 5.8 s); rotation
  through spawn 13.6 → 15.0 s; all LOTA tests pass.
- BRUMA: A and C were retaken only through one door from the halls, in single file; B was retaken from both stairs at
  once. Added the A Link and C Link (elbow corridors from each outer site to the top of the B stairs: a second way in
  for A and C retakes, and neighbouring rotations 10.1–10.2 → 8.0–8.3 s, still in 7–11 s and within 1.5 s of each other);
  A's second hall door moved from the west wall to the middle of the north side (as on C), with the Dryer in front of
  it as cover; the Rollers lowered from 2.2 to 1.2 m (a 2.2 m wall next to the default plant was a safe post-plant spot
  against both doors); the A Main mouth narrowed from 10 to 6 m (A was the easiest site to take). All BRUMA tests pass.
- Tried and dropped (no effect beyond noise, or worse): a second attacker entrance into B (also made B too fast: 11.2 s);
  moving plant zones toward or away from the defender doors (A and C went to 76–81%); cover blocks in front of the
  defender doors; more cover in C; a third retake door into LOTA A that was not on the shortest path (bots never used it).
- KILN was already inside the targets with the new bots, so it was left as it is (LUMEN was later redrawn, see below).
- ADEGA and SALINA (merged later the same day from feat/maps-new) were balanced in their own branch; see their sections below.

Re-check after merging the 20-agent roster (seeds 201–216, ~320 rounds each, after the final merge): LOTA 52% (A 49, B 55),
BRUMA 57% (A 58, B 51, C 61; C on 95 rounds, interval 51–70), same picture within noise.

Still outside or at the edge: BRUMA A ≈ 57% (interval about 52–62). The old LUMEN (A ≈ 55%) was traced from another
game's minimap, which the project rules forbid; it was replaced on 11/12 by an original layout (see «LUMEN» below), so
the LUMEN rows in the table above are for the old layout.

## ADEGA (5.º mapa, tools/gen_map_adega.py)
Hook: open a new door? Each site has a wall of old boards (the Boards) facing a mid room: the Cooperage for A, Bottling for
B. They are shut at the start of every round, stop bodies, bullets and bot paths, have no switch (USE does nothing) and break
under fire, the knife or abilities (400 hp: 10 Vandal bullets in 0.9 s, ~4.5 s of knife). Broken, the wall is a third way
into the site that comes out at the back of it (next to the defenders' entrance), not at the corner door (A Link / B Link)
that mid normally uses; it stays open until the round ends. Breaking it is loud and costs half a magazine, so the
defenders hear it coming; defenders can break it too, to get from the back of the site to mid. Behind each wall there is a
short dead-end room (Cask Room, Crate Room) for as long as the wall stands. Theme: a Douro wine quinta on the river
(whitewashed lodges with a dark schist base, granite, oak casks and 4 m vats, green doors, vines, the far bank's schist
terraces and a rabelo boat on the river behind the attacker quay; the river has no floor, like LOTA's sea, behind a 1.5 m
quay wall). A (Lagar) is an open courtyard with the granite treading tank (1 m platform), the beam press and a pergola; B
(Vats) is the half-roofed vat hall with 4 m vats (close fights) and the tasting loft at 2.6 m. Outer lanes differ too: the
open Vines to A, the railway Tunnel and station Platform to B.

Code: `meta.doors` entries with `kind: "boards"` (server/doors.mjs: closed at every round reset, no switch, break on
damage; client src/game/doors_view.gd: 7 planks with battens and a brace that bend with the damage the snapshot sends and
fly apart when broken). Same dynamic slots as LUMEN's doors (2 per map).

Measured by `server/test/adega_map_test.mjs` (same method as KILN/LOTA/BRUMA), with the Boards shut / broken:
| Route | Boards shut | Boards broken |
|---|---|---|
| Attackers → A (shortest) / by the Vines / through the Cooperage | 13.2 / 14.1 / 15.2 s | 13.2 / 14.1 / 15.5 s |
| Attackers → B (shortest) / by the Tunnel / through Bottling | 12.6 / 12.8 / 14.9 s | same |
| Defenders → A / B | 5.1 / 5.7 s | same |
| A ↔ B through mid / through spawn | 12.3 / 15.1 s | same |
| Attackers / defenders → Courtyard (mid) | 6.4 / 7.9 s | same |
| Cooperage → back of A (Pump) / Bottling → back of B (Vats) | 5.9 / 5.6 s | 3.8 / 3.8 s |

Bots only, 5v5, with the new human-like bots (fix/v27-pedidos f8da90b, 20 agents), 24 games / 483 rounds, seeds 1000–1023:
attackers win 49% (95% CI 44–53); A 48% (252 rounds), B 50% (231 rounds). The bots never shoot the Boards on purpose,
so this is the map with the Boards shut. With the old bots B was defender-sided (28–40%: retakes from the vats and B
Link); fixed by moving the vats to the south half of B, defender hold spots facing the entrances, and cover at the exits
of A Main, the Tunnel and the Arch (40% -> 51% with the new bots). Still to check with players: the Boards' value and the
early mid fight at the Well/Arch (most first kills at 8 s).

## SALINA (6.º mapa, tools/gen_map_salina.py)
Hook: drop or walk around? The salt pans in the old crater lie 2.8 m below the rim. Attackers reach mid over the Overlook (the
crater's south rim) and can only go down by dropping (West Drop into the Brine, East Drop in front of B): no damage, quick,
and no way back up except through a site (the Salt Stairs climb from the Brine into A; the B Ramp climbs out of B). A 1.5 m
parapet (not jumpable, you see over it) closes the rest of the Overlook and the Cableway. B sits down in the pans among the
salt heaps; A is up on the rim at the salt works. Defenders reach B down the Cutting ramp (and the Tunnel along it into the
Brine) or drop into B from the old salt cableway station above it. Theme: Pedra de Lume on Sal island, Cape Verde (ochre
houses, a white salt crust, turquoise and pink brine pools, rusty cableway pylons, the brown volcanic cone to the north).

Code: the crater floor is at y = -2.8 (`meta.pan`) so nothing over the pans sits below 2 m and the bots' grid (which prefers
floors under 0.5 m) still works; `meta.drops` lets the bots' A* step off a ledge onto the floor two cells ahead (the landing
cell next to the cliff is not walkable for the body), only on maps that ask for it. Minimap: floors below -1 m are drawn
darker (low ground) and only maps with water skip what is below -0.5 m.

Measured by `server/test/salina_map_test.mjs`:
| Route | Distance | Time |
|---|---|---|
| Attackers → A (shortest) / by the Dunes / dropping at West Drop and up the Salt Stairs | 94.5 / 93.7 / 94.6 m | 14.0 / 13.9 / 14.0 s |
| Attackers → B (shortest) / dropping at West Drop / at East Drop / by the Salt Road (no drop) | 87.9 / 89.9 / 114.4 / 106.6 m | 13.0 / 13.3 / 16.9 / 15.8 s |
| Defenders → A / B | 34.3 / 44.1 m | 5.1 / 6.5 s |
| A ↔ B through the pans / through spawn | 86.6 / 102.7 m | 12.8 / 15.2 s |
| Attackers / defenders → Brine (mid) | 60.1 / 56.5 m | 8.9 / 8.4 s |
| West Drop → Brine / the way back | 23.6 / 193.5 m | 3.5 / 28.7 s |
Hook checks: 31 points along the drop edges, none climbable from below (jumping and crouching, feet top out at -1.55 m);
dropping works at 28 of 31 (the rest are corners); the bots drop and only climb back through a site; spike planted on B at
-2.8 m. No sightline between the spawns on either map (826 560 rays each).

Bots only, 5v5, new bots, 24 games / 519 rounds, seeds 1000–1023: attackers win 55% (95% CI 50–59); A 52% (254 rounds),
B 57% (265 rounds, CI 51–63, slightly attacker-sided). Most first kills are attackers dropping into the Brine and
catching defenders at the Tunnel exit (9 s). The new bots need `meta.siteY` (B at -2.8) to plant and defuse down there.

## LUMEN (redrawn 11/12 from scratch, tools/gen_map_lumen.py)
The first LUMEN was traced from another game's minimap (against the project rules). It was deleted with its generator
and extras and redrawn on a blank grid: same name, same theme (Mediterranean hill town at golden hour, `theme: "lumen"`
materials in level.gd), new plan, callouts, bot spots and map card.

Hook: shut the cinema? The old Cine Lumen in mid is the only room that leads straight into both sites, through a side
exit (A Exit, B Exit) that ends in a steel shutter (A Shutter, B Shutter; switch on the site side, 500 hp, the same door
code as before). Open, it is the shortest attack on each site and the defenders' fastest rotation and retake; shut, it
cuts both: attackers who took mid go round by the outer streets or shoot the shutter down (loud), and the defenders'
rotation falls back to the spawn route. The Square in front of the cinema also has cuts to both outer lanes (Arches to
the A lane, Tiles to the B lane), so taking mid is worth it even with the shutters shut.
Layout: defenders north (convent: Cloister to A, Lemon Grove to B, Backstage/Stage Door down into the cinema), attackers
south (station). A (Fountain square, open, terracotta) has the fountain in the middle, a tall kiosk, and the church steps
(1.2 m) along the north side with a second defender entrance through the church (Church Door); the outer A lane is the
long Laundry street (washing lines above head height) into the open Cistern square and A Main. B (lamp works, half
roofed, slate floor) has the lathe, crates and the loading Dock (1.2 m) along the east wall, reached only from the
defenders' Loading Bay (no stairs from the site; you cannot jump onto it); the outer B lane is the Ropewalk into the
covered Garage and B Main. Each site has two defender doors from a corridor behind it (no sightline from the site into
the defender halls), plus the shutter. Landmarks: the bell tower (A) and the factory chimney (B).

Measured by `server/test/lumen_map_test.mjs` (same method as KILN/LOTA/BRUMA/ADEGA):
| Route | Shutters open | Shutters shut |
|---|---|---|
| Attackers → A (shortest: Square, Arches, Cistern) | 12.4 s | 13.6 s |
| Attackers → B (shortest) | 13.6 s | 14.3 s |
| Attackers → A by Laundry and Cistern / through the Cinema | 14.6 / 13.4 s | 14.6 / 27.6 s |
| Attackers → B by Ropewalk and Garage / through the Cinema | 14.2 / 13.5 s | 14.2 / 25.9 s |
| Defenders → A / B | 5.6 / 5.7 s | same |
| A ↔ B through the Cinema / through spawn | 12.0 / 14.2 s | 14.2 / 14.2 s |
| Attackers / defenders → Cinema | 7.1 / 8.0 s | same |
No sightline between the spawns (584,640 rays); sightlines symmetric (map_rules: 40,000 pairs, none one-way); bots walk
between all 36 callouts and both spawns (1,406 paths); Steps and Dock: climbed on foot, on the bots' grid, no view of either spawn
(`server/test/lumen_heights_test.mjs`, which replaces the old rooftops test).

Balance, bots only, 5v5, new bots, `server/test/map_balance.mjs lumen 32 <seed>` (95% Wilson intervals):
| Seeds | Rounds | Attack | A | B |
|---|---|---|---|---|
| 1–32 | 680 | 51% (47–54) | 54% (48–59) | 48% (42–53) |
| 101–132 | 661 | 53% (49–56) | 53% (48–58) | 52% (47–58) |
Plant rate A 47–55%, B 56–61%; wins after planting 73–85%; first kills by attackers 43–44%.
How it got there (first version 69%): retakes came single file down one stair into a site corner, in full view from the
site (defenders died in the hall before entering) → the stair now ends in a corridor behind the site with two doors
(no sightline from the site into the hall), plus the church entrance on A and the Loading Bay on B; the Dock had stairs
from the site and attackers held it after planting → stairs from the site removed and a 1.4 m parapet at its south end
(standing you see over it, crouched you are hidden from B Main); bot hold spots moved off open ground. Still open: the
bots never use the shutters (they only press USE when stuck), so these numbers are with the cinema always open; most
first fights are the Box Office / Stage Door duel at 10 s; check with players.
