# BAKERU

> **3decker-NX:** profile from [davdxpx/peanuts-kits](https://github.com/davdxpx/peanuts-kits/tree/dev/kits/01007CD01FAE0000) (ff024346, by marcinsz89; GPL-3.0-only). **Players report it working in this app; we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). The runs below are its author's, on Peanuts Native: AYN Thor Max (Snapdragon 8 Gen 2), Turnip: about 10 minutes of play.
>
> - Only the update 1.0.2.1 (`v196608`) is accepted.

- **Title ID:** `01007CD01FAE0000`
- **Build tested:** `1.0.2.1` (`v196608`, `main` `a0a5b35fb696ae31e7397596b7015a48`, `subsdk0` `d0c48eef6dc2f1e7ac8b8dd5b5b03a60`, `sdk` `1ea0b9fe6cd6867b18e374a5d53d7950`)
- **Engine / SDK:** Unity `2021.3.35f1` (IL2CPP + NVN + FMOD), Nintendo SDK `17.5.4`, plus RomFS plugin `Plugins/KatsugekiNative.nro` (`nro0`)

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 1 report of 4 or 5 stars from 1 device model** (Adreno 740), app 2.1.1. The longest run is of 22 minutes. #6869.
- No report of a problem.

## Profile Notes

- `depth_mode	zero`: confirmed from runtime log (`[dm] [nvn] depth mode near=0 (as D3D / Metal)`), preparing shader parts for `near = 0` from frame 1.
- `modules	main subsdk0 sdk` (`subsdk0` is `NintendoSDK_movie`), with `/Plugins/=plugins` and `/.nrr/=nrr` in `shader_groups` and `.nro`/`.nrr` in `zip_store` for `Plugins/KatsugekiNative.nro`.
- Targeted shader split scans `37 / 2,254` RomFS files and matches full split byte-for-byte (`97,368` shaders, `130,344` SPIR-V modules, 100% valid under `spirv-val --target-env vulkan1.3`).

## Tested On

- **Device:** AYN Thor Max (Snapdragon 8 Gen 2, Adreno 740, 16 GB RAM, Android 13 / SDK 33)
- **App:** Devnuts `0.1-bringup` (`3086b5186177`, `peanuts-native-0.2.3-dev`), imported from unsigned `.pnk`
- **Driver:** `Turnip_A6xx_A7xx_P1-Fix` (Mesa `27.0.0-devel`, Vulkan `1.4.367`)
- **Session:** Cold-cache run, ~10.6 min active gameplay past startup/menus (`127` × `5.0 s` gameplay pace windows; `152` × `5.0 s` active foreground windows / ~12.7 min total foreground; `45,264` frames presented, `44` dropped; excludes 3 background-pause windows)
- **Performance:** `59.8 fps` median (`60.1 fps` pace-window max; `0 / 59.8 / 62.9 fps` across `log_digest` readings including background pauses). Medians of 300-frame window percentiles: `p50` `16.73 ms` (`16.58–33.47 ms`), `p95` `18.77 ms` (`17.93–35.83 ms`). Worst active cold-start/load frame time `8,296.3 ms` (frame 466 at `18.4 s`; worst gameplay stage-load spike `852.9 ms` at frame 1,007). Whole-run 5 s pace-window GPU busy `p50` median `5.9 ms` (`0.2–12.5 ms`), `p90` median `7.2 ms` (`max 13.7 ms`).
- **Memory & Thermals:** Peak footprint `2,645 MiB` (median `2,599 MiB`), peak GPU memory `887 MiB` (median `538 MiB`), thermal status `0 / 0 / 0`.
- **Pipelines, Audio & Saves:** `879` graphics + `52` compute pipelines (`0` failed), `0` `[RED]` lines, `48 kHz` stereo audio (`9` total underruns across 4 callback windows associated with startup and the 3 background/resume transitions; `0` underruns across all other 39 callback windows), transactional save mount succeeded.
- **Not checked:** Qualcomm system driver, alternative FPS caps, stopwatch game-speed check, `profile/smoke.tsv`, release-app build on pinned `core.lock` `3194b7cd` (tested on Devnuts `0.1-bringup` at `3086b5186177`).
