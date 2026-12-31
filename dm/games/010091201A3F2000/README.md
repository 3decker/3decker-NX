# BZZZT (`010091201A3F2000`)

> **3decker-NX:** profile from [davdxpx/peanuts-kits's open pull request #643](https://github.com/davdxpx/peanuts-kits/pull/643) (90129d98, by marcinsz89; GPL-3.0-only), not yet tested in 3decker-NX (sin probar). The runs below are its author's: AYN Thor Max (Adreno 740), Turnip, in a Devnuts 0.1-bringup build: about 10 minutes, 60 fps.
>
> - Only the base game 1.326 (`v0`) is accepted, with no update.

Base version `1.326` (`v0`), SDK `17.5.3`, on NVN. A Unity `2021.3.34f1` IL2CPP game with FMOD audio. Modules `main`, `subsdk0` (`NintendoSDK_movie`), and `sdk`.

- **Status:** `supported` (preliminary Devnuts `0.1-bringup` `3086b5186177` playable run on AYN Thor Max / Adreno 740 / Turnip `A6xx_A7xx_P1-Fix`)

## Builds

- `1.326` (`v0`): `main=0d0b32ef782e2b6851c43431a0520fd9`, `subsdk0=2f9e7f4ec017bb00e214af7c2fd70f4b`, `sdk=311deab1f062b504f3d646a49ddcd4e8`

## Shaders

- `1,263` shaders (`56` compute, `1` geometry, `605` pixel, `601` vertex); sources `data` `1,252` (4 RomFS files), `main` `11`; compute shader answers `56` rows; variation pairs `604`.

## Device Verification (Preliminary Devnuts Run)

- **Run:** `36,284` frames (`47` dropped), `615.1 s` across `123` pace windows (`123/123` windows with `>=15` draws/frame = `615.1 s`, `90` with `>=50` draws/frame; `draws/frame` min/med/max `39/59/67`), stopped by user (`cut_short`).
- **Performance:** `59.8 fps` median (`32.6 / 59.8 / 61.0`), frame time `p50` `16.67 / 16.74 / 16.81 ms`, `p95` `16.87 / 17.65 / 25.12 ms`, worst frame `540.98 ms` overall (`frame 1`, `2.27 s` startup) / `222.6 ms` post-30s (`frame 8523`, `146.23 s`), GPU busy p50 median `2.6 ms` (max `2.8 ms`).
- **Memory & Thermal:** footprint `779 / 865 / 895 MiB`, GPU memory `512 / 538 / 565 MiB`, thermal `0 / 0 / 0`, `0` `[RED]` errors.
- **Graphics & Pipelines:** `32` graphics + `56` compute pipelines (`0` failed, `18` prewarm keys written, `74` pipelines cached), `depth_mode zero` (`near=0`) active.
- **Audio:** `2` startup underruns in the first `2,000` callbacks on stream `#0`, then `0` across the remaining `66,000` callbacks (`68,000` total).
