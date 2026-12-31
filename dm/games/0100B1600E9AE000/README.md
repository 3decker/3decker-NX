# CARRION (`0100B1600E9AE000`)

> **3decker-NX:** profile from [davdxpx/peanuts-kits's open pull request #642](https://github.com/davdxpx/peanuts-kits/pull/642) (e07037e5, by marcinsz89; GPL-3.0-only), not yet tested in 3decker-NX (sin probar). The runs below are its author's: AYN Thor Max (Adreno 740), Turnip, in a Devnuts 0.1-bringup build: about 10 minutes, 60 fps.
>
> - Only the update 1.0.12 (`v720896`) is accepted.

- **Engine:** MonoGame for Switch (XNB content) + FMOD Studio (`Content/Switch/*.bank`) on NVN, Nintendo SDK 11.4.3 (`main`, `sdk`)
- **Supported build:** `1.0.12` (`v720896`, `main=8c63dc11b503ff7984c660e5b91d7c55`, `sdk=2d369d9999e3e10e665106f840ffff9b`)
- **Shaders:** 109 shaders (110 modules, 53 variation pairs, 32 RomFS shader files)

## Profile Notes

- `sys_resource = 0x0`, `address_space = 39` (from NPDM).
- `depth_mode = gl` is set explicitly and confirmed on device (`prepared for depth mode near = -w (the profile's depth_mode gl)`).

## Device Run (Devnuts `0.1-bringup`)

- **Device / Driver:** AYN Thor Max (Adreno 740, Android 13 / SDK 33), Turnip `A6xx_A7xx_P1-Fix` (`Mesa 27.0.0-devel git-2648b2059f`, Vulkan `1.4.367`), Devnuts `0.1-bringup` (`3086b5186177`) with unsigned `0100B1600E9AE000-1.0.0.pnk` (`SHA-256: 47111bbdb63d21089a6c62462a516443eacc9191f79fa3bfc229d445b7295f00`)
- **Session:** `34,489` frames across `119` pace windows (`614.9 s` total; `111/119` windows `>= 15` draws = `567.6 s`; `109/119` windows `>= 50` draws = `555.0 s`), stopped cleanly by user (`log_digest` reports `cut_short` before teardown trailer)
- **FPS:** `4.9 / 59.8 / 60.1` fps across `41` `log_digest` readings (`0.3 / 59.8 / 59.8` fps across `119` pace windows, `present interval 1`; low min reading corresponds to initial/transition load stalls)
- **Frame times (115 windows of 300 frames):** median of window `p50` `16.73 ms` (`16.71–16.75 ms`), median of window `p95` `17.00 ms` (`16.91–18.90 ms`); worst overall `7548.71 ms` (frame `550`, `18.63 s`, startup load), worst post-30s `7462.6 ms` (frame `2306`, `56.05 s`, area load); `34,489` on-screen frames counted, `39` dropped, `41` long frames
- **GPU & Memory:** whole-run median GPU busy `p50` `0.9 ms` (max `2.0 ms`); footprint `335 / 1373 / 1409 MiB`; thermal `0 / 0 / 0`
- **Pipelines & Audio:** `57` graphics + `0` compute pipelines (`0` failed, `32` made this run, `32` prewarm keys written to `vk_pipelines.keys`); `2` startup-window underruns (`35.0 ms` zero-padded) during the first `2,000` callbacks on stream `#0`, followed by `0` underruns across the remaining `66,000` callbacks (`68,000` total); `0` `[RED]` lines

## Not Checked

- Qualcomm system driver and alternate Turnip versions
- External stopwatch game-speed verification
- `profile/smoke.tsv` automated startup route (preliminary `dev` PR; `dev` -> `main` promotion will require `smoke.tsv` or startup video + matching log)
