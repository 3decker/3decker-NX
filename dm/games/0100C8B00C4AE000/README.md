# SpeedRunners (`0100C8B00C4AE000`)

> **3decker-NX:** profile from [davdxpx/peanuts-kits's open pull request #442](https://github.com/davdxpx/peanuts-kits/pull/442) (1829c883, by marcinsz89; GPL-3.0-only), not yet tested in 3decker-NX (sin probar). The runs below are its author's, on Peanuts Native: AYN Thor (Snapdragon 8 Gen 2), Turnip: 11 minutes, menus and races, 60 fps.
>
> - Only the base game 1.0.0 (`v0`) is accepted, with no update.

Base game 1.0.0 (NACP display version, CNMT v0). Unity 2018.3.10f1 (IL2CPP and NVN), SDK 7.3.2.

| Module | Build ID |
| --- | --- |
| `main` | `1ebcf5ac0966f544ad5b2ab4b45d8ee8` |
| `sdk` | `fcf93a41b08c5193a1410d262602dc62` |
| `subsdk0` (NintendoSDK_movie) | `95501e203c3f39918fcc7c25fee7cc84` |

## Tier B device run

On 2026-12-28, the unsigned kit 1.0.0 `.pnk` was imported and built on-device in Devnuts `0.1-bringup` (commit `3086b5186177`, kit `core.lock` pins `3194b7cd`). The AYN Thor (Adreno 740) ran `Turnip_A6xx_A7xx_P1-Fix` (Mesa 27.0.0-devel, `git-2648b2059f`) from a cold cache.

- The session covered 650.3 s (10.84 min) across 130 five-second pace windows, including startup and loading. The log recorded 38,439 frames, 38,386 counted on screen and 47 dropped. The run ended with a clean user exit and zero `[RED]` or `[ERR]` lines.
- FPS (min / median / max) was 59.0 / 59.8 / 63.2 from 44 log digest readings and 35.5 / 59.8 / 60.2 across the pace windows. The lower pace-window minimum occurred during startup or loading.
- Across 128 windows of 300 frames, the median window p50 was 16.72 ms (range 16.70–16.75 ms) and the median window p95 was 17.01 ms (range 16.89–33.20 ms). The slowest frame was 1,047.1 ms at cold-start frame 124 (5.68 s).
- Median window GPU busy time was 1.40 ms at p50 and 1.60 ms at p90. The highest window p50 and p90 were 1.70 and 1.80 ms. The GPU clock floor was 0% for every frame.
- Footprint (min / median / max) was 1,088 / 2,046 / 2,084 MiB. GPU memory was 331 / 961 / 1,625 MiB. Thermal status was 0 throughout.
- The on-device log confirmed `depth_mode=zero` (`near=0`). Four graphics and 15 compute pipelines compiled with zero failures. Three draws were skipped while waiting on cold-start pipelines. The run produced two prewarm keys (552 bytes).

## Shaders and memory

The split found 455 shaders (451 in `Data/` and four in `main`), comprising 15 compute, 219 pixel and 221 vertex shaders. All 473 SPIR-V modules passed `spirv-val --target-env vulkan1.3`.

NPDM declares 16 MiB of system resources and a 39-bit address space. The profile uses a 5 GiB guest layout (`mem_reserve 0x140000000`, `mem_alias 0x118000000`, `mem_stack 0x10000000`, `app_pool 0xCD500000`).

## Not checked

- Other GPU drivers, including the Qualcomm system driver.
- Stopwatch game-speed check.
- Automated smoke route (`profile/smoke.tsv`).
- Five optional DLC packs. The run used base v0 only.
- Active gameplay duration excluding startup, menus and loading.
