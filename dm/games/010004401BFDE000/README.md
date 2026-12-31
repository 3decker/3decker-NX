# Anomaly Agent (`010004401BFDE000`)

> **3decker-NX:** profile from [davdxpx/peanuts-kits's open pull request #641](https://github.com/davdxpx/peanuts-kits/pull/641) (dea404d3, by marcinsz89; GPL-3.0-only), not yet tested in 3decker-NX (sin probar). The runs below are its author's: AYN Thor Max (Adreno 740), Turnip, in a Devnuts 0.1-bringup build: about 11 minutes, 60 fps.
>
> - Only the update 1.1.0.04 (`v327680`) is accepted.

- **Title / Publisher:** Anomaly Agent / NAISU (NACP languages: 10, mask `0x0000E87D`)
- **Build:** `1.1.0.04` (`v327680`)
  - `main`: `b1f37758279523890000000000000000`
  - `subsdk0` (`NintendoSDK_movie`): `091bc184412bfb0ec5e395eafa4f7dd1`
  - `sdk` (`nnSdk` `16_2_4`): `12f161039300861f1054371f0e36b8c9`
- **Engine:** Unity `2022.3.3f1` (IL2CPP), FMOD, `NintendoSDK_movie`
- **Shaders:** 7,285 total (`72` compute, `1` geometry, `3,608` pixel, `3,604` vertex; `7,274` from 7 RomFS files + `11` from `main`); 8,191 SPIR-V modules validated with `spirv-val --target-env vulkan1.3`
- **Status:** `supported` (preliminary Devnuts `0.1-bringup` `3086b5186177` playable run on AYN Thor Max / Adreno 740 / Turnip `A6xx_A7xx_P1-Fix`)

## Device Verification (Preliminary Devnuts Run)

- **Run:** `40,488` frames (`19` dropped), `680.9 s` across `136` pace windows (`134/136` windows with `>=15` draws/frame = `670.9 s`, `132` with `>=50` draws/frame; `draws/frame` min/med/max `5/82/144`), stopped by user (`cut_short`).
- **Performance:** `59.8 fps` median (`59.6 / 59.8 / 63.2`), frame time `p50` `16.68 / 16.73 / 16.83 ms`, `p95` `17.14 / 18.17 / 21.81 ms`, worst frame `1,150.55 ms` overall (`frame 856`, `18.67 s` startup) / `341.8 ms` post-30s (`frame 9551`, `164.68 s`), GPU busy p50 median `1.8 ms` (max `3.3 ms`).
- **Memory & Thermal:** footprint `633 / 1,480 / 1,579 MiB`, GPU memory `397 / 1,260 / 1,511 MiB`, thermal `0 / 0 / 0`, `0` `[RED]` errors.
- **Graphics & Pipelines:** `30` graphics + `72` compute pipelines (`0` failed, `15` prewarm keys written, `87` pipelines cached), `depth_mode zero` (`near=0`) active.
- **Audio:** `2` startup underruns in the first `2,000` callbacks on stream `#0`, then `0` across the remaining `72,000` callbacks (`74,000` total).
