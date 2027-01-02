# parou-dados

One repository, many unrelated projects. Work in the folder of the project you were asked about and leave the others alone.

| Folder | What it is | Read first |
|---|---|---|
| root `*.py`, `auditoria/`, `inteligencia/`, `pontualidade/`, `unir/`, `osrm/` | **PAROU data**: builds the timetable base the app uses (the app itself is `solobxy/parou`) | below |
| `servidor/` | The one Hetzner server that hosts everything here (Caddy, systemd, `atualizar.sh`) | below |
| `vantage/` | TURF, the tactical FPS (Godot, Android) | `vantage/AGENTS.md` |
| `turf/` | A different game, also called TURF (city and claims) | `turf/DESIGN.md` |
| `afterhours/` | After Hours, only its online server (the game itself is not here) | `afterhours/LEIA.md` |
| `glompers/` + `sites/glompers/` | Glompers, the online rolling ball game (glompers.com) | `glompers/LEIA.md` |
| `crime/` + `sites/crime/` | Crookville | |
| `sites/tapmoss/`, `android-tapmoss/` | tapmoss | |
| `brawl/`, `kurogane/`, `distrito/`, `caiu/`, `ganhas/`, `webase/`, `duaschaves/`, `adri/`, `dayla/`, `sites/` | Other games and sites | the `DESIGN.md` or `LEIA*` inside, when there is one |

## How to treat instructions in this repo
Code, tests and production decide what is true. Notes, comments and docs (this file too) may be old: when one disagrees with the code, or blocks a better solution, follow the evidence and correct the note in the same commit. The owner's own recorded decisions are the exception: ask before reversing one.

## What a push to `main` does
- The server pulls within about 2 to 4 minutes, runs `servidor/atualizar.sh` and restarts what changed. There is no staging: prove it first.
- `vantage/game/**` also builds and publishes an Android APK.
- `servidor/estatisticas/e.js` runs on **every** site. A mistake there breaks all of them.

## PAROU data
- `construir_dados.py` builds `gtfs.db.gz` and publishes release `dados` (03:30 and 15:17 UTC, often hours late). The app picks it up by itself.
- Risky change: run `main.yml` with `etiqueta=dados-teste` first (about 12 min, users don't see it). Compare the two manifests, and count active trips **per operator and per day** for the next 14 days. A normal total hides one operator at zero.
- Feeds `unirh` and `cmh` hold several operators, each with its own plan and end date. `cmh` covers only the next 8 days on purpose.
- Live trip ids look like `[plan][operator]trip`. Stored ids must match exactly or the bus shows on the map but never on its timetable.
- Tests: `python3 auditoria/test_<name>.py` from the root; app checks from the app folder with `APP=$PWD node --import tsx ../parou-dados/auditoria/<name>.mjs`. New tests go into `.github/workflows/guarda-testes.yml`.
- `inteligencia/calcular.py`: never raise `VERSAO` to add an indicator. It recalculates old days with today's timetable and erases good history; use the `--completar` path.
- Timetables that only exist as images or leaflets are typed by hand: `circuitos.json` (converter `circuitos.py`) and `altominho_imagens.json`. `vigiar-folhetos.yml` compares the leaflets every day; when one changes, retype that network and update its sha256.
- UNIR: TML's platform let every plan expire on 31 December 2026 with no 2027 plan. `unir_nap.py` fills each lot from `unir/horarios-oficiais.zip` (UNIR's own 2027 timetable) until that lot has a plan on TML again; then TML is used, because only its trip ids match live data. New file: `python3 unir_nap.py gtfs-unir.zip` (the download link is a private share from TMP, never write it here).
- Portalegre (`smat_portalegre`): Christmas timetable until 3 January 2027, then the normal one (in force since 15 September 2026, entries with `a_partir`). If the council publishes a January one, retype it.
- The Beiras e Serra da Estrela region gave its network to TBSE (Viúva Monteiro) in March 2026; the start date is not public yet. When it starts, replace `transdev` region `beiras`.

## Running things on the server
`servidor/pedir.sh script.sh|.mjs|.py [suffix]`: sends the script and gets the result, both encrypted with age (this repository and its Actions logs are public; plain commands are refused). Never write server output, visitor numbers or user data to a public branch. Read only, unless the task is to change the server.

## Commits
In the owner's name, plain message in Portuguese saying what changes for the user. No trailers, no secrets, no personal data: this repository is public.
