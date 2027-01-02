# Attack on Titan 2 (010034500641A000)

> **3decker-NX:** profile from [davdxpx/peanuts-kits's open pull request #681](https://github.com/davdxpx/peanuts-kits/pull/681) (e9a071cd, by marcinsz89; GPL-3.0-only), not yet tested in 3decker-NX (sin probar). The runs below are its author's, on Peanuts Native: AYN Thor Max (Adreno 740), Turnip: 10 minutes at the game's 30 fps.
>
> - The reader its author's note asks for (peanuts-native #4403) is not needed here: `dm/gfx/tools/ssr_ktlink.py`, made for A.O.T. 2: Final Battle, reads the same archives. Not checked with this game's files.
> - Only the update 1.0.14 (`v917504`) is accepted.
> - It has only been played with a Turnip driver. The Final Battle DLC has not been tried.

## Status

Playable on device with the Koei Tecmo `LINKDATA` `0x77DF9` shader reader fix ([igawa6/peanuts-native#4403](https://github.com/igawa6/peanuts-native/pull/4403)). Kept in Draft until `#4403` lands on `dev`, its feature ID is registered in `catalog/features.tsv`, and the kit is re-verified on the pinned core baseline targeting `0.3.0`.

## Tested on

- **Device:** AYN Thor Max (Adreno 740, Android 13 / SDK 33, `Turnip_A6xx_A7xx_P1-Fix`, Mesa `27.0.0-devel git-2648b2059f`)
- **App build:** `DevnutsAoT2` (`0.1-bringup`, `3086b5186177` + `igawa6/peanuts-native#4403`), cold shader/pipeline cache
- **Session:** `18,152` frames (`17,988` counted across 60 × 300-frame windows, `9` dropped), `617.8 s` across `122` pace windows (`61/122` `>=15`-draw windows = `312.8 s`, draws `1` / median `29` / max `1,949`), stopped by user (digest reports `cut_short`)
- **Performance:** Locked native 30 FPS (`29.9 fps` median, `min 16.7 / max 31.3`), `p50 33.47 ms`, `p95 34.63 ms`, GPU busy `0.8 ms` median (`p90 1.1 ms`). Worst frames: `7,755.9 ms` (frame `14633` at `505.18 s`) and `4,487.9 ms` (frame `14699` at `511.78 s`) during a brief overlay/touch pause; startup worst `661.2 ms` (frame `4`); worst active gameplay frame outside those pauses `163.2 ms` (frame `1235`).
- **Graphics & shaders:** `764` total shaders (`697` LINKDATA + `42` main + `25` runtime `/glslc_capture/`), `797` Vulkan 1.3 SPIR-V modules validated; `248` graphics + `31` compute pipelines (`0` failed); `0` `[RED]` errors.
- **Memory, audio, saves & thermals:** Footprint `999 / 1,573 / 1,719 MiB`, GPU `437 / 720 / 849 MiB`, thermal `0/0/0`. Primary audio stream `#0`: `4` startup underruns in the first `2,000` callbacks, then `0` across `68,000` callbacks. `2` atomic save commits succeeded.
- **Runtime tuning:** `mem_used 0x4400000` (prevents `nninitStartup` `SetHeapSize` overflow against the default `0x4000000` module budget) and `pool_giveback async` (offloads `12,544` memory-pool give-backs / `658.1 MiB` to a worker thread).

## Builds

Version `1.0.14` (`v917504`), SDK `3.5.1`, Koei Tecmo KTGL on NVN. Tested on the updated base game without the separate Final Battle DLC pack.

## Open

- Land [igawa6/peanuts-native#4403](https://github.com/igawa6/peanuts-native/pull/4403), add the registered feature ID to `[abi].needs`, recompute `min_app`, and re-test on the pinned release baseline.
- Test the Final Battle DLC pack separately.
