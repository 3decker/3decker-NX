# FATAL FRAME: Maiden of Black Water (`010082F015576000`)

> **3decker-NX:** profile from [081944's fork of igawa6/peanuts-native](https://github.com/igawa6/peanuts-native/tree/851656b6/games/010082F015576000) (851656b6, by 081944; GPL-3.0-or-later), not yet tested in 3decker-NX (sin probar). The runs below are its author's, on Peanuts Native: Adreno 740 (Snapdragon 8 Gen 2): the opening movie and the first scenes.
>
> - Only the update 1.0.5 (`v327680`) is accepted.
> - `costumes.inc` left out: costumes of a mod, added by its author's own app.
> - `runtime_android.c` left out: code of its author's own app: a mod's costumes and one switch for heavy scenes.
> - `patches.py` left out: its 60 fps code is not taken; the game keeps the console's frame rate.
> - `fps_target` left out: nothing is taken from the profile's 60 fps code, and without it the row has no use.
> - `fps_hold` left out: nothing is taken from the profile's 60 fps code, and without it the row has no use.

Update 1.0.5 (`v327680`, JP release), SDK 10.9.0 (`nnSdk-10_9_0-Release`). Koei Tecmo's KTGL engine on NVN. Modules `main`, `subsdk0` (`NintendoSDK_movie-10_9_0-Release`) and `sdk`.

## What it needs

| Setting | Where | Why |
|---|---|---|
| 4 GB layout: `mem_reserve 0x100000000`, `mem_alias 0x10000000`, `mem_stack 0x10000000`, `app_pool 0xCD500000`, `sys_resource 0x0` | [`game.tsv`](game.tsv) | the NPDM declares no system resource (META +0x14 = 0), so there is no virtual address memory |
| `pad_layout full` | `game.tsv` | 3D camera on the right stick |
| Frame step, `fps_target 60` | [`patches.py`](https://github.com/igawa6/peanuts-native/blob/851656b6/games/010082F015576000/patches.py) `FRAME_STEP` (`main` `8bfbf5b8…`), [`game.tsv`](game.tsv) | 60 fps in gameplay (`main+0x39abf8` `1/60.0f`, `main+0x39b2d8` divisor `60`), automatically dropping back to 30 fps via `dm_movie_playing()` during MP4 cutscenes so videos play at 1× speed |
| `fps_hold off` | `game.tsv` | prevents transient heavy-scene GPU spikes from dropping gameplay from 60 to 30/20 fps while `dm_movie_playing()` still holds MP4 cutscenes at 30 fps |
| Additive costumes (`costumes-expanded`), `DM_VK_CHUNK_PASS=0` | [`runtime_android.c`](https://github.com/igawa6/peanuts-native/blob/851656b6/games/010082F015576000/runtime_android.c), [`costumes.inc`](https://github.com/igawa6/peanuts-native/blob/851656b6/games/010082F015576000/costumes.inc) | appends 9 standalone mod costume/accessory options (reading `.gmpk` files from `<game>/mods/costumes-expanded/gmpk/` via `dm_game_fs_redirect`, keeping vanilla costumes and `GAMEDATA` untouched) and disables mid-pass chunking for 400+ draw 3D scenes |
| `shader_groups /shader/=shader /post_effect/=post_effect` | `game.tsv` | GLSLC outputs in `shader/*.gspk` and `post_effect/*/*.kps` |

## Files and shaders

- **Current:** 2,929 shaders (29 compute, 961 pixel, 1,939 vertex): 2,835 in `RomFS/shader/*/*.gspk` (`GSPK1.0`), 49 in `RomFS/post_effect/*/*.kps` (`_SPK4100`), and 45 in `main`.
- Movies are MP4 files in `RomFS/movie/` decoded through `subsdk0` (`NintendoSDK_movie`).
- Four add-on contents (`aoc/1`–`aoc/4`).

## Android dedicated APK

- **Configuration:** `android/games/010082F015576000/` builds `dev.nxnative.android.ffmobw` (`Fatal Frame: MOBW`), using the shared host, bundled Turnip, rounded-square control icon (`ic_ffmobw`), and game-local paths under `/sdcard/Games/FatalFrameMOBW` (`android-pack`, `save`, `RomFS`, `aoc/1`–`aoc/4`, seeded language `zh-Hans`).
- **Verification (2026-12-01):** `pack_android.py` rewrote `main` (with `FRAME_STEP` stubs at `0x39abf8` and `0x39b2d8`), `subsdk0`, and `sdk` and built all 2,929 shaders (29 compute, 961 pixel, 1,939 vertex; 3,014 SPIR-V modules, all valid for `spirv-val --target-env vulkan1.3`, Vulkan chain `c1eff1d2d8c1`, inputs `39ff17dde02e`). On an Adreno 740 with bundled Turnip (Mesa 26.0.0-devel R8, driver ID 18), the dedicated debug APK (`dev.nxnative.android.ffmobw`) prepared all 1,939 shader programs cleanly, mounted `RomFS` (NXZR) and all four add-on contents (`aoc1`–`aoc4`), ran non-movie scenes at **59.8–60.0 fps** (`interval 1 100%`, on-screen p99 16.67 ms, GPU busy p50 6.7 ms) at 1920×1080 with `DM_LANG=zh-Hans` and `DM_SAVE=/sdcard/Games/FatalFrameMOBW/save`, and automatically switched to **30.0 fps** (`frame step cap 60 → 30 fps at present 963 (movie playing)`, `interval 2 100%`, 0 dropped across 1,200+ movie frames, p99 33.33 ms) when hardware AVC decoding (`c2.qti.avc.decoder`, 1920×1080) began the title movie, with zero game `[RED]` lines. The existing save file (`GAMEDATA`) was untouched, and the app was force-stopped afterwards. The system driver and gameplay past the title intro were not tested.
