# The Witcher 3: Wild Hunt — Complete Edition, Hong Kong / Asia (`010019C00E9CC000`)

> **3decker-NX:** profile from [davdxpx/peanuts-kits's open pull request #411](https://github.com/davdxpx/peanuts-kits/pull/411) (fbe499cd, by xzpeter; GPL-3.0-only), not yet tested in 3decker-NX (sin probar). The runs below are its author's, on Peanuts Native: AYN Thor, Turnip T31v2.
>
> - Only the update 4.04d (`v327680`) is accepted.

Update 4.04d (v327680), SDK 15.3.0, on NVN: the Hong Kong / Asia release of the EU Complete Edition ([`01003D100E9C6000`](../01003D100E9C6000/README.md)) under its own title ID, whose note covers the engine, the keys and the frame rate. Modules `main` and `sdk`. Hearts of Stone and Blood and Wine are in the base game's RomFS (`dlc/ep1`, `dlc/bob`), with no DLC to add. The text files are English, Korean, Simplified Chinese (`cn.w3strings`) and Traditional Chinese (`zh.w3strings`).

## Status

Runs on an AYN Thor (Snapdragon 8 Gen 2, Adreno 740, 12 GB, Android 13) on Turnip T31v2 (27.0.0-T31v2-1.4.368, driver ID 18), Peanuts Native 0.2.3, 2026-12-25, with no crash in four runs. Played: the logos and movies, the title, the menus in Simplified Chinese, a new game, the prologue in Kaer Morhen and into the open map after it, with a fight against ghouls, about 18 minutes with the scene drawn in the last run, with this kit as it is here; the player recalls nothing drawn wrong. The expansions were not started (the menu lists both as installed) and Traditional Chinese was not looked at.

- **Saves:** one save made, loaded once after a restart and three times in a row, without the EU note's crash in one of four loads.
- **Frame rate:** at the 60 cap 55 to 59 fps in the bedroom and on the balcony (GPU busy p50 13.4 to 17.1 ms); it renders at 1280x720. Set in the quick menu and measured in the bedroom, 30 ran at 29.6, 40 at 39.4 and 60 at 58.9 to 59.1 fps. With the quick menu open it ran at 26 to 29 fps.
- **Frame rate past the first scene:** 60 does not hold on the open map (40 to 49 fps, GPU busy p50 17 to 24 ms), least of all in the ghoul fight, so it was played at the 30 cap, which does not always hold either: median 29.8 fps, 80 of 94 five-second windows at 29 or more, the other 14 mostly at 23 to 28 and 13 in the slowest; GPU busy p50 24 ms, up to 38. At the 45 cap, before that, 45.0 fps in the median over 4 minutes.
- **Memory and heat:** footprint 3.1 GiB in the first room, 3.3 GiB at most in the last run; the app's panel showed 78 to 90 °C while charging, Android's thermal status stayed 0.

**Background pipelines off** (`recommend any pso_async=off` in `game.tsv`): on a first run with them on, the bedroom's daylit walls were black with white edges for the whole session (22,956 draws skipped while their pipelines were made). A loaded save and a new game with the pipelines cached drew it right, on the same driver. A first run with them off, the game's cache set aside, drew it right from the start; its first-run stalls were up to 0.4 s, beside 4.2 s in one frame of the level's load.

**Importing the dump:** the importer in 0.2.3 stops with `2216718 compression entries (not supported)`. The RomFS's compression table is larger than the 1.39 M entries it reads (3,251 entry sets need an L2 node). The `.nup` of these runs was made on the Thor by the same importer with that limit lifted. The change is in Peanuts Native's `dev` since 2026-12-27 ([igawa6/peanuts-native#4016](https://github.com/igawa6/peanuts-native/pull/4016)); an app without it cannot build from this dump's `.nsz`, and plays a `.nup` made with it.

## Builds

| Version | main | sdk |
|---|---|---|
| 4.04d (v327680) | `c0ad3cc6d786657878f193df387f3dd8` | `d5a1029a57d8cd4fdf4eacad87b0cfd0` |

The `sdk` module is the EU edition's build. The dump it was made from has the update merged into the application (one program NCA, application version v327680). The profile has no `patches.py`.

FPSLocker's Warehouse lists three builds for this title ID and the same three for the EU one: 4.04b (`4BC4A8A814FD46A4`, the EU kit's), 4.04c (`1FEE6F3F1D2A6A91`) and 4.04d (`C0AD3CC6D7866578`, this kit's). Its addresses are the same in all three. This kit has a row for 4.04d only, the one version there was a dump of.

## What it needs

The EU profile's memory, frame-rate and depth rows, unchanged ([its note](../01003D100E9C6000/README.md#what-it-needs)). The NPDM declares the same 4 MB of system resource.

## Files and shaders

840 files, 36.3 GB in the RomFS. `shader_split.py` finds 29,673 shaders (compute 46, domain 13, geometry 22, hull 7, pixel 4,964, vertex 24,621), with no `[RED]` line. Their keys are the EU edition's v458752 set exactly: none added, none missing. The EU kit's hand-written facts (`shader_facts_manual.tsv`) are therefore taken from it. There is no prewarm seed: the pipeline keys of the Turnip run go with the pull request. The runs under Status had the EU kit's seed (292 pipelines).

The split ran on a Mac over a decompressed image of the RomFS in which the `.w3speech` and `.snd` files (speech and sound, 8.4 GB) were left empty, so those were not searched.

Fast Prepare: `shader_files.tsv` names the 159 files that hold shaders. On an Apple silicon Mac the full split took 144 s and the targeted one (`159 of 840 RomFS files`) 6 s; their four tables and the package files are the same byte for byte.
