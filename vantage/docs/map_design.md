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

## Measured on LUMEN (server nav paths, 6.75 m/s run)
| Route | Distance | Time |
|---|---|---|
| Attackers → A | 84.5 m | 12.5 s |
| Attackers → B | 91.5 m | 13.6 s |
| Defenders → A | 33.3 m | 4.9 s |
| Defenders → B | 26.3 m | 3.9 s |
| A ↔ B rotation | 87.5 m | 13.0 s |

Target ranges for new maps (our estimate, grade C until playtested): defenders reach a site 3–7 s before attackers can; attackers 12–18 s to either site; a rotation 10–16 s; the two attacker routes within 2 s of each other.

## Checks before a map ships
- `server/test/*` route test: the timings above inside the ranges.
- Bots can walk between every callout (nav grid).
- No sightline from one spawn into the other.
- Screenshots from every callout (`--dev=mapview`).

## KILN (2.º mapa, tools/gen_map_kiln.py)
Hook: who holds the Gantry? A 2.8 m loading gantry links A and B over the defender edge of mid: the defenders' fast rotation, but it faces mid and has a stair in the middle, so taking mid lets attackers cut it or enter either site from above. A is the low site (kiln yard, chimney landmark), B the high site (loading dock at 1.2 m). No doors.

Measured by `server/test/kiln_map_test.mjs` from the buy-zone edge (barriers) to the plant zone, server nav paths at 6.75 m/s (LUMEN with the same method: attackers 14.1 / 12.0 s, defenders 5.0 / 5.6 s, rotation 13.5 s):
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
| Defenders → A | 34.0 m | 5.0 s |
| Defenders → B | 36.5 m | 5.4 s |
| A ↔ B through the Lota | 82.4 m | 12.2 s |
| A ↔ B through spawn | 91.7 m | 13.6 s |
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
| Defenders → A / B / C | 42.5 / 32.6 / 41.8 m | 6.3 / 4.8 / 6.2 s |
| A ↔ B rotation | 69.0 m | 10.2 s |
| B ↔ C rotation | 68.2 m | 10.1 s |
| A ↔ C rotation (through the halls behind spawn) | 111.5 m | 16.5 s |
| Attackers / defenders → Weigh Lane (contested mid) | 71.0 / 63.3 m | 10.5 / 9.4 s |

Hook measured with eye rays: across every hedge (57 points) a standing player sees the head of a standing player on the
other side and a crouched player is hidden from a crouched one; longest sightline in the Terraces 71.4 m standing,
21.8 m crouched. Walking into a hedge does not go through it. No sightline between the spawns (1.25 M rays).

Bots only, 5v5 (12 games, 256 rounds, unrated): attackers win 53% (A 55%, B 33%, C 71%); the same script gives 49% on
LOTA and 46% on KILN. The first version gave 70%: plants happened with 3 defenders alive and the retake through one door
into an open yard failed. Fixed with a second defender door into A and C, low sheds between the doors (cover to retake),
a 9 m C Gate instead of the 16 m mouth of the Terraces, hard cover on C (Tea Cart) and bot hold spots behind cover.
Tried and dropped: bots rotating on a teammate's call (no measurable change). For bots C is still attacker-sided and B
defender-sided; check with players.
