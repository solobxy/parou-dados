# Menus: motion, sound and type (10/12/2026)

Branch `feat/menufx`. Everything here is measured or captured; nothing was tried on a real phone yet.

## Sound
One UI set, all from ElevenLabs Sound Effects v3 (prompts in `tools/sfx_menufx_prompts.json`, picking, trimming and
loudness matching in `tools/sfx_menufx.py`). Every UI file is matched on its loudest 50 ms so taps, tabs and
confirms sit at the same perceived level (tap −17, tick −23, count −25, confirm −15, tab −18, mode −14, found −9 dB).

| Event | Name in `Sfx` | File |
|---|---|---|
| Touch any button / chip / card (on finger down) | `tap` | uix_tap |
| Hover / wheel step | `hover` | uix_tick |
| Number rolling up (credits, XP, Prism) | `count` | uix_count (pitch rises with progress) |
| Confirm / equip | `confirm` | uix_confirm |
| Back / close / cancel queue | `back` | uix_back |
| Top-bar tab, settings tab | `tab` | uix_tab |
| Pick a game mode | `mode` | uix_mode |
| Start queue | `queue` | uix_queue |
| Match found (button and full-screen card) | `found` | uix_found |
| Purchase (store, accessories, buy menu) | `purchase` | uix_purchase |
| After Hours card flip | `flip` | uix_flip0 / uix_flip1 |
| Card revealed / rare reveal (Exclusive, Ultra) | `reveal` / `reveal_big` | uix_reveal / uix_reveal_big |
| Level up, pass tier, Escalation level | `tierup` | uix_tierup |
| Not allowed / disabled button | `deny` | uix_error |
| Screen/panel sweep | `whoosh` | uix_whoosh |
| Toast | `toast` | uix_toast |
| Scoreboard / panel open | `panel` | uix_panel |

Volume: Settings › Audio › Interface (`vol_ui`, 80 %). Generic taps are skipped if another UI sound played in the last
200 ms (no double clicks); the same sound never stacks within 35 ms.

Sounds that were synthesised in code and are now ElevenLabs takes: `hitmark_body0–3`, `hitmark_head0–1`,
`hitmark_abil`, `hurt_hit0–2` (was `tools/sfx_hits.py`), Faro and Saba abilities (`sfx_faro_saba.py`), Suzu and
Caju abilities (`sfx_suzu_caju.py`), `spray` (`sfx_spray.py`). Those four scripts are deleted. The remaining tools only
cut, filter, pitch-shift or add a convolution tail to recordings (`sfx_eleven.py`, `sfx_v16.py`, `shots_fix.py`,
`sfx_killbanner.py`), no generated tones.

## Press feedback everywhere
`Sfx` hooks `node_added`: every `BaseButton` and every hand-drawn control with a `pressed` signal gets `Motion.press_fx`
(tap sound on finger down, 96.5 % scale in 60 ms, spring back 200 ms). Disabled buttons give the deny sound. Cards that
have their own sound (After Hours, LOCK IN) set `press_silent`.

## Motion (`src/ui/motion.gd`)
Ease-out cubic entrances 150–300 ms, ease-in exits, every animation kills the previous one on the same node (interruptible),
stagger 40 ms. Settings › Video › Interface: **Reduce motion** (fades only, no slide/scale, ambient loops stop) and
**Battery saver** (menus at 30 FPS, ambient loops stop).

| Where | What |
|---|---|
| Kill feed | new row slides in from the right with fade (260 ms); older rows glide down (200 ms); exit slides right and fades (450 ms). Redraw only while moving |
| After Hours | panel fades in, title slides, cards dealt one by one (40 ms apart); flip = lift, perspective skew and shading, waits edge-on for the server, finishes on the front, then white flash + tier-colour outline opening outwards with reveal sound |
| PLAY modes | teal highlight slides from chip to chip (220 ms); chips enter staggered |
| Top bar | teal underline slides between tabs and stretches mid-way (280 ms) |
| Screen change | old page fades/slides out 120 ms, new one enters from the side of the tab you touched (240 ms); 3D stage fades in |
| FIND MATCH | pop on queue start, flash and pop on match found |
| Agent select | LOCK IN flash in the agent colour, button and agent pop |
| Buy menu | teal flash + opening outline over a bought card, purchase sound; credits count to the new value |
| Scoreboard | dim fades in, rows drop in 14 px with 12 ms stagger |
| Toasts | dark pill slides up 12 px, holds, slides down and fades (menus, store, accessories); in-match toast slides too |
| Top bar Prism / LV | count up with ticks and a pop; level up plays the tier-up sound |
| Settings | tab underline slides |

## Type and contrast
- `UI.TEXT3` #5d6877 → #8590a0 (small grey labels were 3.4:1, now 6.0:1 on the background, ≥ 5.0:1 on panels).
- Menu text never below 12 px; fixed 11–12 px labels raised to 13 px, small uppercase labels drawn with 1 px letter
  spacing (`UI.font("condsp")`), shrink-to-fit floors raised from 10–11 to 12.
- Volume sliders showed “1%” for 80 % (format bug), fixed.
- Copy: on-screen notes no longer name another game; shorter wording for the button-layout and ability-tap notes;
  After Hours subtitle “6 offers, only for you · flip to see the price”.

### Contrast (WCAG 2.2: 4.5:1 text, 3:1 large)
| Element | Text | Background | Ratio | AA |
|---|---|---|---|---|
| Small labels TEXT3 (old #5d6877) on INK | #5d6877 | #0b0e14 | 3.41:1 | FAIL |
| Small labels TEXT3 (new #8590a0) on INK | #8590a0 | #0b0e14 | 5.97:1 | pass |
| TEXT3 new on PANEL2 #182131 | #8590a0 | #182131 | 4.99:1 | pass |
| TEXT3 new on mode chip (white 5.5% over INK) | #8590a0 | #181b21 | 5.33:1 | pass |
| TEXT2 #9aa4b2 on INK | #9aa4b2 | #0b0e14 | 7.66:1 | pass |
| FIND MATCH sub line: INK 70% on red (old) | #54232d | #ff5468 | 4.06:1 | FAIL |
| FIND MATCH sub line: INK on red (new) | #0b0e14 | #ff5468 | 6.18:1 | pass |
| Settings tabs inactive: TEXT3 old -> TEXT2 new | #9aa4b2 | #0b0e14 | 7.66:1 | pass |
| After Hours "TAP TO FLIP" TEXT3 old on card back | #5d6877 | #170f24 | 3.28:1 | FAIL |
| After Hours "TAP TO FLIP" TEXT2 new on card back | #9aa4b2 | #170f24 | 7.37:1 | pass |
| After Hours subtitle TEXT3 old on panel bg | #5d6877 | #0a0812 | 3.51:1 | FAIL |
| After Hours subtitle TEXT2 new on panel bg | #9aa4b2 | #0a0812 | 7.88:1 | pass |
| After Hours discount pink ff5fa2 (old) on card front | #ff5fa2 | #131a24 | 6.17:1 | pass |
| After Hours discount pink ff7ab4 (new) on card front | #ff7ab4 | #131a24 | 7.24:1 | pass |
| Old price (strike) TEXT2 on card front | #9aa4b2 | #131a24 | 6.93:1 | pass |
| Toast text on toast panel | #ece8e1 | #0e0f16 | 15.65:1 | pass |
| Buy menu gold credits on slate | #f5c451 | #171d24 | 10.42:1 | pass |
| Mode chip subtitle on selected chip: TEXT3 (old) | #8590a0 | #113333 | 4.20:1 | FAIL |
| Mode chip subtitle on selected chip: TEXT2 (new) | #9aa4b2 | #113333 | 5.39:1 | pass |
| Kill feed name, ally half, bright sky behind (old: dark 62 %, tint 32 %) | #ece8e1 | #4f8c85 | 3.17:1 | FAIL (large only) |
| Kill feed name, ally half, bright sky behind (new: dark 80 %, tint 28 %) | #ece8e1 | blend | 5.06:1 | pass |
| Kill feed name, enemy half, bright sky behind (new) | #ece8e1 | blend | 6.83:1 | pass |

## Proof
Frame sheets (time in UI ms on each frame, captured with `--dev=uifx` at 8 % speed):
`/home/claude/shots/menufx/feed_in_sheet.jpg`, `feed_push_sheet.jpg`, `feed_out_sheet.jpg`, `market_deal_sheet.jpg`,
`market_flip_sheet.jpg`, `menu_mode_sheet.jpg`, `menu_tab_sheet.jpg`, `menu_toast_sheet.jpg`; live match
`live_hud.png`; sound spectrograms `sfx_ui_spectrograms.png`, `sfx_replaced_spectrograms.png`.
Live practice match: no SCRIPT ERROR; 2D draw calls 56–89 in the round, ~200 in the buy phase (was 356 before the
earlier batching work), so no regression.
`--dev=uifx` must be run with `--server=ws://127.0.0.1:<free port>/ws`: by default the client connects to the live server.
