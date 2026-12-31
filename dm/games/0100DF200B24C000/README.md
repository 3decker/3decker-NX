# Assault Android Cactus+ (`0100DF200B24C000`)

> **3decker-NX:** profile from [davdxpx/peanuts-kits's open pull request #639](https://github.com/davdxpx/peanuts-kits/pull/639) (a79c2fb2, by marcinsz89; GPL-3.0-only), not yet tested in 3decker-NX (sin probar). The runs below are its author's: AYN Thor Max (Adreno 740), Turnip, in a Devnuts 0.1-bringup build: about 10 minutes, 60 fps.
>
> - Only the update 1.0.2 (`v131072`) is accepted.

- **Engine:** Unity 2017.4.11f1 (IL2CPP) on NVN, Nintendo SDK 5.5.0 (`main`, `subsdk0` `NintendoSDK_movie`, `sdk`)
- **Supported build:** `1.0.2` (`v131072`, `main=7ad47ba04885eb42b604c83614f53864`, `subsdk0=66ce9a2e7c75fc6d0a7fe1b5d6d5baee`, `sdk=5afd9bdf1a579f10081d2ba1c4f9c7ac`)
- **Shaders:** 8,100 shaders (13 compute, 67 domain, 1 geometry, 67 hull, 3,842 pixel, 4,110 vertex; 8,096 from `Data/`, 4 from `main`; 13 compute answers; 1 variation pair; 15 RomFS shader files)

## Profile Notes

- `sys_resource = 0x0`, `address_space = 39` (from NPDM), `mem_used = 0x5000000`.
- `depth_mode = zero` is set explicitly in `profile/game.tsv` (`[nvn] depth mode near=0 (as D3D / Metal)` confirmed on device).

## Device Run (Devnuts `0.1-bringup`)

- **Device / Driver:** AYN Thor Max (Adreno 740, Android 13 / SDK 33), Turnip `A6xx_A7xx_P1-Fix` (`Mesa 27.0.0-devel git-2648b2059f`, Vulkan `1.4.367`), Devnuts `0.1-bringup` (`3086b5186177`) with unsigned `0100DF200B24C000-1.0.0.pnk` (`SHA-256: 3afa59389d8df81e332434ddf5bdc2c5fd11af7774af5a8c0ddfac9ca23a89a4`)
- **Session:** `36,888` frames across `124` pace windows (`620.0 s` total; `123/124` windows `>= 15` draws = `615.0 s`; `119/124` windows `>= 50` draws = `595.0 s`), stopped cleanly by user (`log_digest` reports `cut_short` before teardown trailer)
- **FPS:** `59.6 / 59.8 / 62.6` fps across `42` `log_digest` readings (`36.4 / 59.8 / 60.1` fps across `124` pace windows, `present interval 1`)
- **Frame times (123 windows of 300 frames):** median of window `p50` `16.73 ms` (`13.95–16.79 ms`), median of window `p95` `17.70 ms` (`17.20–27.58 ms`); worst overall `1938.91 ms` (frame `608`, `14.10 s`, startup load), worst post-30s `358.5 ms` (frame `28373`, `479.95 s`); `36,888` on-screen frames counted, `21` dropped, `702` long frames
- **GPU & Memory:** whole-run median GPU busy `p50` `4.0 ms` (max `6.2 ms`); footprint `1161 / 1444 / 1591 MiB`; GPU memory `423 / 489 / 552 MiB`; thermal `0 / 0 / 0`
- **Pipelines & Audio:** `491` graphics + `13` compute pipelines (`0` failed, `290` made this run, `277` prewarm keys written to `vk_pipelines.keys`); `2` startup-window underruns (`35.0 ms` zero-padded) during the first `2,000` callbacks on stream `#0`, followed by `0` underruns across the remaining `66,000` callbacks (`68,000` total); `0` `[RED]` lines

## Not Checked

- Qualcomm system driver and alternate Turnip versions
- External stopwatch game-speed verification
- `profile/smoke.tsv` automated startup route (preliminary `dev` PR; `dev` -> `main` promotion will require `smoke.tsv` or startup video + matching log)
