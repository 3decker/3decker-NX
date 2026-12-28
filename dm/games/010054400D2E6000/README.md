# SEGA AGES Virtua Racing (`010054400D2E6000`)

> **3decker-NX:** profile from [davdxpx/peanuts-kits's open pull request #464](https://github.com/davdxpx/peanuts-kits/pull/464) (c779468c, by marcinsz89; GPL-3.0-only), not yet tested in 3decker-NX (sin probar). The runs below are its author's, on Peanuts Native: AYN Thor Max (Snapdragon 8 Gen 2), Turnip: 10 and a half minutes, menus and races, 60 fps.
>
> - Only the update 1.1.0 (`v65536`) is accepted.

Initial Android build kit for version 1.1.0 (v65536), using M2's m2engage/m2lib engine and NintendoSDK 5.5.0.

| Module | Build ID |
| --- | --- |
| `main` | `9ffe032c6732fd46b384568cb8b70ad9` |
| `subsdk0` (GLSLC) | `7440b3aa6a8857b516f254b19b9ff184` |
| `subsdk1` (NintendoSDK_movie) | `3ea6dab83576bfbefbbe25941aab977f` |
| `sdk` (nnSdk-5_5_0-Release) | `0bce43d102a52d02033ca5e145d4be53` |

## Profile and shaders

- `mem_used 0x7000000` accounts for the loaded modules in the game's startup heap calculation and prevents the `SetHeapSize > app_pool` abort.
- `depth_mode gl` matches the game's NVN near plane at `-w` from the first frame.
- The kit describes 23 shaders (6 vertex, 2 geometry, 15 pixel). Fifteen come from four BNSH blocks in `main`. Eight GLSLC shaders compile automatically at startup. The `/glslc_capture/=runtime` group lets Devnuts collect them in its two-pass runtime shader build without input automation. Full and targeted splits matched. All 23 passed `spirv-val --target-env vulkan1.3`.

## Cold-cache device run, 2026-12-28

- AYN Thor Max (QTI QCS8550, Adreno 740, 14.9 GiB RAM, Android 13 / SDK 33). Devnuts `0.1-bringup` (`peanuts-native-0.2.3-dev`, `3086b5186177`) built the game on-device from unsigned `010054400D2E6000-1.0.0.pnk`.
- `Turnip_A6xx_A7xx_P1-Fix` (Mesa 27.0.0-devel, `git-2648b2059f`, Vulkan 1.4.367, driver ID 18).
- 630.0 s across 126 five-second pace windows. Of those, 112 windows (9.33 min) were in 3D racing and 14 (1.17 min) were in boot, menus, or between-race transitions. The run falls short of Tier B's 10 minutes of active play. The logs show 37,585 frames presented, 37,488 counted on screen, and 21 dropped.
- FPS min / median / max was 59.4 / 59.8 / 62.8 across 42 log digest readings, 44.4 / 59.8 / 60.1 across all pace windows, and 58.1 / 59.8 / 60.1 in the racing windows (at least 20 draws). The 44.4 FPS window included initial pool placement.
- Across 125 windows of 300 frames, the median window p50 was 16.73 ms (range 16.50–16.91 ms), and the median window p95 was 20.03 ms (17.02–22.17 ms). The slowest frame was 852.3 ms at frame 444, 9.46 s into boot, during initial placement of two pools totaling 1,200.0 MiB.
- GPU busy across all pace windows had median window p50 of 1.5 ms (0.0–2.7 ms) and median window p90 of 1.6 ms (0.2–2.8 ms). Footprint was 561 / 2167 / 2183 MiB and GPU memory was 775 / 1375 / 1599 MiB (min / median / peak). Thermal status stayed at 0.
- All 23 shaders loaded and depth mode matched. The log shows zero `[RED]` errors, 22 graphics pipelines with zero failures, 13 prewarm keys (3,456 bytes), four placed-memory give-backs, and ten atomic save commits. Audio, controls, gameplay, and saves worked. The log ends with the launcher recording a user stop.

## Not checked

- Other Vulkan drivers, including the Qualcomm system driver
- Stopwatch game-speed measurement and alternate FPS caps
- `profile/smoke.tsv` route
