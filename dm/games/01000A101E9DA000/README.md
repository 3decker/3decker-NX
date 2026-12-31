# Peglin (`01000A101E9DA000`)

> **3decker-NX:** profile from [davdxpx/peanuts-kits's open pull request #624](https://github.com/davdxpx/peanuts-kits/pull/624) (9b598b85, by marcinsz89; GPL-3.0-only), not yet tested in 3decker-NX (sin probar). The runs below are its author's: AYN Thor Max (Adreno 740), Turnip, in a Devnuts 0.1-bringup build: about 20 minutes, 60 fps.
>
> - Only the update 2.0.12 (`v851968`) is accepted.

Update `2.0.12` (`v851968`, title ID `01000A101E9DA000`). Unity `2022.3.60f1` (IL2CPP) on NVN with Nintendo SDK `19.3.9`. Modules: `main`, `subsdk0` (`NintendoSDK_movie`), and `sdk`.

## Builds

| Version | Display | `main` build ID | `subsdk0` build ID | `sdk` build ID |
|---|---|---|---|---|
| `v851968` | `2.0.12` | `df6e27b7d33f7693b6aea0465a5ad89b` | `e2970aa61f198ea32fbb247932d90406` | `d83a56a5558798414c78ec722867a7da` |

## Files and shaders

- `shader_files.tsv`: 12 Unity asset files (`10/39` RomFS files scanned in targeted split, matching full split byte-for-byte).
- `6,351` shaders (`86` compute, `1` geometry, `3,134` pixel, `3,130` vertex; `6,340` `data` + `11` `main`), translating to `7,698` Vulkan SPIR-V modules (`100%` valid under `spirv-val --target-env vulkan1.3`).
- `depth_mode zero` confirmed at runtime (`[nvn] depth mode near=0`).

## Device run

- **Device:** AYN Thor Max (Snapdragon 8 Gen 2 / Adreno 740, 16 GB RAM, Android 13)
- **Driver:** `Turnip_A6xx_A7xx_P1-Fix` (`Mesa 27.0.0-devel git-2648b2059f`, Vulkan `1.4.367`)
- **App:** Devnuts `0.1-bringup` (`3086b5186177`, `peanuts-native-0.2.3-dev`) with unsigned `.pnk`
- **Duration:** `1,199.6 s` (`19.99 min`) across `236` pace windows (`69,582` frames counted, `90` dropped; `~1,170 s` foreground rendering window excluding the `5.0 s` startup window and a `24.2 s` background pause at `156 s`; session ended via `[nxlaunch] stopped by the user`, reported as `cut_short` by `log_digest.py`)
- **Performance (60 fps target):** `59.7 fps` digest median / `59.8 fps` pace median; 300-frame window medians `p50 = 16.74 ms`, `p95 = 18.39 ms`; worst mid-run frame `685.1 ms` (frame `40557` at `712.45 s`), startup spike `712.1 ms` (frame `84`), and `24,272.3 ms` background-pause outlier (frame `7512`); whole-run median GPU busy `1.20 ms` (`p50`) / `1.20 ms` (`p90`)
- **Memory & thermals:** Footprint `1,225 / 1,419 / 1,606 MiB`, GPU memory `437 / 560 / 621 MiB`, thermal status `0 / 0 / 0`, `0` `[RED]` lines, `4` total audio underruns (`70.0 ms` zero-padded: 2 at startup, 2 on resume from background), `111` pipelines built (`25` prewarm keys in `vk_pipelines.keys`)

## Not checked

- Other drivers (Qualcomm system driver), alternate FPS caps, stopwatch game-speed verification, clean in-game exit log, and `profile/smoke.tsv`.
