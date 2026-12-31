# Shadow Labyrinth (`0100B4001E0E6000`)

> **3decker-NX:** profile from [davdxpx/peanuts-kits's open pull request #626](https://github.com/davdxpx/peanuts-kits/pull/626) (30ce1f7f, by marcinsz89; GPL-3.0-only), not yet tested in 3decker-NX (sin probar). The runs below are its author's: AYN Thor Max (Adreno 740), Turnip, in a Devnuts 0.1-bringup build: about 10 minutes, 60 fps.
>
> - Only the update 1.1.0 (`v327680`) is accepted.
> - It is the Japanese release, which includes English.

Update `1.1.0` (`v327680`, Japan release, title ID `0100B4001E0E6000`; NACP supports `AmericanEnglish` and `Japanese`). Unity `6000.0.28f1` (IL2CPP + Wwise + CRIWARE) on NVN with Nintendo SDK `18.3.5`. Modules: `main`, `subsdk0` (`NintendoSDK_movie`), and `sdk`.

## Builds

| Version | Display | `main` build ID | `subsdk0` build ID | `sdk` build ID |
|---|---|---|---|---|
| `v327680` | `1.1.0` | `a49d9df16d12b776ff642698fa7d30ad` | `6b29d0c7a23a7c0bf7fb98699cc8bcb7` | `6075151627016eef437c1312f2e3ed56` |

## Files and shaders

- `shader_files.tsv`: 34 Unity asset files (`34/252` RomFS files scanned in targeted split, matching full split byte-for-byte).
- `5,966` shaders (`68` compute, `2` geometry, `2,950` pixel, `2,946` vertex; `5,955` `data` + `11` `main`), translating to `6,907` Vulkan SPIR-V modules (`100%` valid under `spirv-val --target-env vulkan1.3`).
- `depth_mode zero` confirmed at runtime (`[nvn] depth mode near=0`).

## Device run

- **Device:** AYN Thor Max (Snapdragon 8 Gen 2 / Adreno 740, 16 GB RAM, Android 13)
- **Driver:** `Turnip_A6xx_A7xx_P1-Fix` (`Mesa 27.0.0-devel git-2648b2059f`, Vulkan `1.4.367`)
- **App:** Devnuts `0.1-bringup` (`3086b5186177`, `peanuts-native-0.2.3-dev`) with unsigned `.pnk`
- **Duration:** `630.0 s` (`10.50 min`) across `126` pace windows (`37,188` frames counted, `45` dropped; `~565 s` active gameplay excluding `10.0 s` startup and `55.0 s` end-menu idle windows)
- **Performance (60 fps target):** `59.7 fps` digest median / `59.8 fps` pace median (`51.3–60.3 fps` across all pace windows); 300-frame window medians `p50 = 16.76 ms`, `p95 = 18.88 ms`; worst frame `697.3 ms` (scene transition at `462.29 s`, frame `27320`); whole-run median GPU busy `1.80 ms` (`p50`) / `2.00 ms` (`p90`)
- **Memory & thermals:** Footprint `1,127 / 2,109 / 2,307 MiB`, GPU memory `354 / 513 / 565 MiB`, thermal status `0 / 0 / 0`, `0` `[RED]` lines, `4` total audio underruns (`70.0 ms` zero-padded during early init), `194` pipelines built (`126` prewarm keys in `vk_pipelines.keys`)

## Not checked

- Other drivers (Qualcomm system driver), alternate FPS caps, stopwatch game-speed verification, `10+` min strictly post-load active gameplay, DLC mounts, and `profile/smoke.tsv`.
