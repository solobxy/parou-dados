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

