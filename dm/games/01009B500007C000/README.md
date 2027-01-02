# ARMS (`01009B500007C000`)

> **3decker-NX:** profile from [davdxpx/peanuts-kits's open pull request #369](https://github.com/davdxpx/peanuts-kits/pull/369) (d286180c, by marcinsz89; GPL-3.0-only). **Players report it working in this app; we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). The runs below are its author's, on Peanuts Native: what this page says below.
>
> - Only the update 5.5.1 (`v1245184`) is accepted.

Update 5.5.1 (`v1245184`) over the base game, SDK 4.4.3. Nintendo EPD's `sead` / `agl` / `gsys` engine with NintendoWare (`G3d`, `Ui2d`, `Vfx`, `Atk`, `Font`) and `Pia` / `NEX` networking, on NVN. Modules: `main`, `subsdk0` (`NintendoSDK_movie`), and `sdk`.

- **Shaders:** 8,876 shaders (3,336 vertex, 5,536 pixel, 4 compute), 5,282 variation pairs, 3,220 PSO pairs across 32 of 3,449 RomFS files (`shader_files.tsv`). Full and targeted splits match byte-for-byte; all 10,106 SPIR-V modules pass `spirv-val --target-env vulkan1.3`.
- **Profile choices:** `depth_mode gl` is set because the game uses `near = -w` (GL clip depth), avoiding a launch-1 shader-parts depth mismatch. Default `pso_async=on` is kept; cold-cache async compiles cause brief (<1 s) pop-in on first-ever fighter select and first pause menu that self-heals once compiled.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 5 reports of 4 or 5 stars from 2 device models** (Adreno 810, Adreno 730), app 2.0.5 to 2.0.8. The longest run is of 6 minutes. #4958, #4970, #5151, #5612, #5831.
- No report of a problem.

## Tested on

| Device | Driver | Notes |
|---|---|---|
| AYN Thor Max (Snapdragon 8 Gen 2, Adreno 740, 16 GB, Android 13) | Turnip `Mesa 27.0.0-devel` (`git-2648b2059f`, `Turnip_A6xx_A7xx_P1-Fix`) | 2026-12-27, `3194b7cdfab9`, `60 fps`: 34,365 frames (~9.6 min), 59.8 fps median, frame time p50 16.73 ms / p95 17.39 ms, median GPU busy 5.60 ms (p90 6.10 ms), footprint 2,676 MiB median (3,545 MiB peak before OOM), GPU memory 1,790 / 2,357 MiB, thermal 0/0/0, 0 audio underruns. Ended at ~9.6 min with `oom-android` during in-game background shader-parts prefetch (`pf_main` at program #3,203). |
| AYN Thor Max (Snapdragon 8 Gen 2, Adreno 740, 16 GB, Android 13) | Turnip `PurpleVK 27.0.0-devel` (`git-4679de8e41`, `Turnip_Adreno_Driver_T31v2_Mr_Purple_666_`) | 2026-12-27, `3194b7cdfab9`, `60 fps`: 34,646 frames (~9.7 min), 59.8 fps median, frame time p50 16.74 ms / p95 17.73 ms, median GPU busy 7.90 ms (p90 8.50 ms), thermal 0/0/0. Ended at the same `3203 compiled in the background` point with `oom-android` (`footprint 7,308 MiB`). |

## Open

- **Cold-cache `oom-android` at ~9.6 min on Adreno 740 Turnip (core fix needed):** On a fresh cold-cache run, `pf_main()` (`vk-psopre` in `engine/gfx/vk_android/vka_pso.c`) compiles ARMS's 4,522 learned programs in-game without `DM_VK_PSO_PREP_GUARD` (`.inflight`/`.skip` and `MemAvailable` floor). At program index `3203` (`Pbr_Ply.Nin_NX_NVN.bfsha` `var323`/`var1396`, VS `640da47b484448c4` / PS `12223f647af6d32d`), Turnip's compiler spikes `+3.8–4.2 GiB` in `scudo:secondary` heap and triggers Android LMKD (`oom-android`). Tracked in [davdxpx/peanuts-kits#368](https://github.com/davdxpx/peanuts-kits/issues/368).
