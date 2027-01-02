# Look Outside (`01004C80299B6000`)

> **3decker-NX:** profile from [davdxpx/peanuts-kits's open pull request #450](https://github.com/davdxpx/peanuts-kits/pull/450) (0707da26, by burkier; GPL-3.0-only). **Players report it working in this app; we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). The runs below are its author's, on Peanuts Native: Galaxy Tab S9 (Snapdragon 8 Gen 2), Turnip: 8 and a half minutes, 60 fps, before the first fight.
>
> - Only the base game 1.0.0 (`v0`) is accepted, with no update.

Version 1.0.0 (`v0`), SDK **22.2.0** (`nnSdk-22_2_0`, `NintendoSDK_NVN-22_2_0`). An RPG Maker MZ game ported to Switch by MP2 Games on their native C++ / QuickJS / NVN runtime (`main` and `sdk` only; no `subsdk*`, no JIT).

The RomFS holds loose PNG/Ogg/JSON assets, QuickJS bytecode (`full.bin`, `atoms.dat`, `full.js`), and `Assets.dat`, which contains all 30 precompiled GLSLC NVN shaders (22 pixel, 8 vertex) uncompressed.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 1 report of 4 or 5 stars from 1 device model** (Adreno 618), app 2.1.4. The longest run is of 21 minutes. #7886.
- No report of a problem.

## What it needs

| Setting | Where | Why |
|---|---|---|
| `modules main sdk` | [`profile/game.tsv`](https://github.com/davdxpx/peanuts-kits/blob/0707da26/kits/01004C80299B6000/profile/game.tsv) | Only `main` and `sdk` are present |
| `sys_resource 0x0`; `mem_reserve 0x100000000`, `mem_alias 0x10000000`, `mem_stack 0x10000000`, `app_pool 0xCD500000`, `mem_used 0x6400000`, `address_space 39` | [`profile/game.tsv`](https://github.com/davdxpx/peanuts-kits/blob/0707da26/kits/01004C80299B6000/profile/game.tsv) | The NPDM declares a 39-bit address space and 0 MB system resource; `nninitStartup` sizes its heap as `app_pool - used_memory`. The rewritten modules take ~94 MB (`0x5e00000`), so `mem_used 0x6400000` (100 MB) prevents `SetHeapSize` from exceeding `app_pool` |

## Shaders

- **30 NVN shaders** (22 pixel, 8 vertex; 33 SPIR-V modules, all valid for `spirv-val --target-env vulkan1.3`), all located in `Assets.dat` (`shaders/base/shader_files.tsv`). Targeted split matches the full split byte for byte.

## Tested on Android

- **Samsung Galaxy Tab S9 (SM-X710, Snapdragon 8 Gen 2, Adreno 740, 8 GB, Android 17 / SDK 37)** with Peanuts Native 0.2.3 and **Turnip 27.0.0-T31v2**:
  - Played 8.5 minutes (30,300 frames) past the opening into exploration.
  - Steady **60.0 fps** (frame time p50 16.66 ms, p95 16.95-17.16 ms, GPU 2.1-4.7 ms at 220 MHz, ~40 C, peak footprint ~1,050 MiB).
  - Audio clean (134,000 callbacks, 0 underruns) and transactional saves work (8+ commits verified).
- **Not yet checked:** first combat encounter, Qualcomm system driver.

## Open

- `vk: DrawTexture (op 51) is not on Vulkan yet: skipped from now on` is logged once when `Bitmap.snap` runs; no visible defect was seen during title, menus, and early exploration.
