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
