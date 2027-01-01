# Roguebook (`0100A4B012D72000`)

> **3decker-NX:** profile from [davdxpx/peanuts-kits's open pull request #638](https://github.com/davdxpx/peanuts-kits/pull/638) (9cf92abd, by marcinsz89; GPL-3.0-only). **Players report it working in this app; we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). The runs below are its author's: AYN Thor Max (Adreno 740), Turnip, in a Devnuts 0.1-bringup build: about 12 minutes, 60 fps.
>
> - Only the update 1.2.0 (`v131072`) is accepted.

- **Engine:** Unity 2020.3.17f1 (IL2CPP) + FMOD on NVN, Nintendo SDK 12.3.9 (`main`, `subsdk0` `NintendoSDK_movie`, `sdk`)
- **Supported build:** `1.2.0` (`v131072`, `main=936ac45ef07b7085b94af256171d0c22`, `subsdk0=be1ee79a9968a35a6b63fc8f1036a6d4`, `sdk=e8cdceb1e77a8465fe20f21928e8d296`)
- **Shaders:** 11,642 shaders (14,006 modules, 5,774 variation pairs, 82 RomFS shader files)

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 1 report of 4 or 5 stars from 1 device model** (Adreno 740), app 2.1.3. The longest run is of 3 minutes. #7619.
- No report of a problem.

## Profile Notes

- `depth_mode = zero` is set explicitly in `profile/game.tsv` (`[nvn] depth mode near=0 (as D3D / Metal)` confirmed on device).

## Device Run (Devnuts `0.1-bringup`)

- **Device / Driver:** AYN Thor Max (Adreno 740, Android 13 / SDK 33), Turnip `A6xx_A7xx_P1-Fix` (`Mesa 27.0.0-devel git-2648b2059f`, Vulkan `1.4.367`), Devnuts `0.1-bringup` (`3086b5186177`) with unsigned `0100A4B012D72000-1.0.0.pnk` (`SHA-256: af44eacdf39fed40eb4fb754349f25d4bc65959f044f4f9bdf40f86c0a377aaf`)
- **Session:** `41,986` frames across `144` pace windows (`720.6 s` total; `144/144` windows `>= 15` draws = `720.6 s`; `141/144` windows `>= 50` draws = `705.6 s`), stopped cleanly by user (`log_digest` reports `cut_short` before teardown trailer)
- **FPS:** `41.6 / 59.8 / 63.2` fps across `48` `log_digest` readings (`45.0 / 59.4 / 60.0` fps across `144` pace windows, `present interval 1`)
- **Frame times (140 windows of 300 frames):** median of window `p50` `16.73 ms` (`16.63–16.84 ms`), median of window `p95` `18.56 ms` (`17.79–23.94 ms`); worst frame `798.33 ms` (frame `3006`, `55.59 s`); `41,986` on-screen frames counted, `193` dropped, `386` long frames
- **GPU & Memory:** whole-run median GPU busy `p50` `4.8 ms` (max `11.2 ms`); footprint `1415 / 2467 / 2594 MiB`; GPU memory `282 / 459 / 494 MiB`; alias peak `2.50 GB` (`app_pool` `3.21 GB`); thermal `0 / 0 / 0`
- **Pipelines & Audio:** `162` graphics + `91` compute pipelines (`0` failed, `180` made this run, `89` prewarm keys written to `vk_pipelines.keys`); `2` startup-window underruns (`35.0 ms` zero-padded) each on streams `#1` and `#2` during the first `2,000` callbacks, followed by `0` underruns across the remaining `78,000` callbacks per stream (`160,000` total); `0` `[RED]` lines

## Not Checked

- Qualcomm system driver and alternate Turnip versions
- External stopwatch game-speed verification
- `profile/smoke.tsv` automated startup route (preliminary `dev` PR; `dev` -> `main` promotion will require `smoke.tsv` or startup video + matching log)
