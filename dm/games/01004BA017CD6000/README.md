# Biomutant

> **3decker-NX:** profile from [igawa6/peanuts-native's open pull request #1610](https://github.com/igawa6/peanuts-native/pull/1610) (92c02a2d, by stiben7; GPL-3.0-or-later). **Players' reports are mixed (14 that it works, 17 of problems); we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). The runs below are its author's, on Peanuts Native: AYN Odin 2 Portal (Snapdragon 8 Gen 2), Turnip T30: 60 fps; the one measured run ends at the first screen, the brightness setting.
>
> - Only the update 1.0.2 (`v131072`) is accepted.
> - Its author calls this build the base game, `v0`. Its `main` build ID is the update's in two public lists (switch-cheats-db: `v131072`; FPSLocker-Warehouse: v2, 1.0.2), and the author's RomFS
>   holds the update's pak, so the rows here say `v131072`. Nobody has checked it against a dump of the update.
> - The author's section on graphics mods is left out: this app has not that feature.
> - It has only been run with a Turnip driver, and the one measured run ends at the brightness screen.

Update 1.0.2 (`v131072`; the author wrote `v0`), SDK 15.3.0. **Unreal Engine 4.26** on **NVN**, with a movie player in `subsdk0` (`NintendoSDK_movie`). Modules `main`, `subsdk0` and `sdk`. The RomFS is 162 files, 5.6 GB: two paks (`Biomutant-Switch.pak` and the update's `Biomutant-Switch_0_P.pak`, pak version 11, the index not encrypted) and 151 `.mp4` movies.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 14 reports of 4 or 5 stars from 13 device models** (Adreno 650, Adreno 750, Adreno 642L, Adreno 710, Adreno 740, Adreno 825 and others), app 1.8.2 to 2.1.5. The longest run is of 64 minutes. The last 8: #3731, #5531, #5938, #5967, #6503, #6715, #7858, #8093.
- It runs, with 1 to 3 stars: 4 reports.
- **Problems: 17 reports**: 12 that it closed or got stuck, 4 that it is slow, 1 that it could not be prepared. 7 device models sent only problems.

## Status

- **Current:** boots and plays on an Odin 2 Portal (Snapdragon 8 Gen 2, 8 GB, Android 13) on the Mesa Turnip driver (T30, driver ID 18). The tester played it at 60 fps (2026-12-01). A fresh run on 2026-12-03 reached the game's first screen (the brightness setting) at a median of 60.1 fps (frame time p50 16.68 ms), about 1.8 GB of memory, no `CRASH` and no `[RED]` line. That run had two settings mods on, which change only the quality settings.
- **Not tested:** the system GPU driver, a Mac or iOS run, 30 fps and docked or handheld choices, DLC. Play past the first screen was not part of the last run.
- **Profile:** `game.tsv` started as the draft `scripts/build_ipa_from_nsp.py` writes. The memory, shader and module rows are the draft's and were not changed after the runs; nothing was needed.

## Builds

| Version | Display | `main` build ID |
|---|---|---|
| `v131072` | 1.0.2 | `5be02e1373bde2cc4a91a4430523f066` |

## Shaders

17,020 shaders from the paks' shader code archives (`ShaderArchive-Global-` and `ShaderArchive-`, `shader_groups`). The tables are the split's output over the paks; they were not rebuilt from a clean checkout for this note (marked open).

## Memory

An Unreal title: `nninitStartup` reserves a 62 GB address region and its allocator takes 37 GB of it, so the profile keeps a 64 GB alias region and the rewriter cuts the allocator, as for SpongeBob SquarePants: Titans of the Tide. The NPDM declares 16 MB of system resource (`sys_resource 0x1000000`).

## Open

- The shader tables were not rebuilt from a clean checkout for this note.
- One build, one driver, one phone.
- A time of day mod is not possible yet: the save's body is scrambled by the game's own code, and `DayLength` is not stored as a plain value in the asset.

## Saves

- A save copied by hand onto the phone gets the wrong owner: the game then reports "user not logged in" with `errno=13`. Copy as the app (`run-as` with `cat` on stdin) and check each file with `cmp`.

## Mali: large textures decoded whole (reports 2955, 2569)

On a Mali phone the CPU decodes the game's block-compressed textures. Its virtual texture atlas (5712x5712, tiles of 136 pixels a side) was decoded whole, about 10 s, for each batch of new tiles: a freeze of 21 s in one frame. The option **Faster large textures (Mali)** (`DM_VK_MALI_BC_RECTS`, on by default for this game) decodes only the tiles the game wrote. **Not run on a phone.** The log line `bc alias sync (Mali decode)` says how much was decoded, how long it took and what the game had written (rectangles, or a write that names none, which still decodes the whole texture).
