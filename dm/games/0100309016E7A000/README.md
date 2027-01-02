# Demon Slayer -Kimetsu no Yaiba- The Hinokami Chronicles (`0100309016E7A000`)

> **3decker-NX:** profile from [tapionallanaire/peanuts-native-fork](https://github.com/tapionallanaire/peanuts-native-fork/tree/pr/demon-slayer-profile) (835972606, by Allanaire Tapion; MIT). **Most reports are of problems (20 that it works, 69 of problems); we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). The runs below are its author's, on Peanuts Native.

The base title ID is `0100309016E7A000`. The Android profile targets update 1.53 (`v589824`), main build `14c878ecca9d7cb5b57e9b492b1bdb92`. The game uses Unreal Engine 4 (PAK v9 + IoStore TOC v2) with NVN and Nintendo SDK 10.4.0. It loads `main`, `subsdk0` (NintendoSDK movie), and `sdk`.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 20 reports of 4 or 5 stars from 12 device models** (Adreno 740, Adreno 735, Adreno 825, Mali-G77 MC9, Adreno 710, Adreno 810 and others), app 1.7.2 to 2.1.4. The longest run is of 88 minutes. The last 8: #6226, #6495, #6929, #6947, #6975, #7241, #7604, #8116.
- It runs, with 1 to 3 stars: 8 reports.
- **Problems: 69 reports**: 43 that it closed or got stuck, 11 of wrong graphics, 11 that it is slow, 4 that it could not be prepared. 41 device models sent only problems.

## Status

Verified playable on Android at both default 30 fps and selectable 60 fps (`1.00x` real-time pace), with on-device Direct NSP Prepare, save creation, live `60 -> 30 -> 60` switching, and active 3D combat tested with zero graphical glitches.

## Tested on

- **AYN Thor (Snapdragon 8 Gen 2, Adreno 740, Android 13) - Turnip 27.0.0-R2 (`0x6863063`):**
  - On-device Direct NSP Prepare (base `v0` + update `v589824`, zero `.nup` copy): targeted split matched byte-for-byte in `14 s` (`57,982` shaders), full Prepare completed cleanly.
  - First-boot shader prewarm: `12,863` shader parts compiled in `104.3 s` (`0` failed, cached on disk).
  - 54-minute session (`45,600+` logged frames, `> 10 min` active controllable combat against Sabito on Mt. Sagiri including Light Attack combos, Chase Dash, Quick Step, Guard, Water Breathing Eighth Form: Waterfall Basin, Second Form: Water Wheel, pause menu, and live `60 -> 30 -> 60` switching) with zero crashes and zero visual glitches.
  - SurfaceFlinger `--latency` at 30 fps (default): `29.77 fps` (`33.26 s`, `991` frames, `p50=33.58 ms`, `p99=33.59 ms`, `99.9%` 2x on `60.00 Hz` panel, `0` stalls > 100 ms).
  - SurfaceFlinger `--latency` at 60 fps (`fps_cap=60`, live switch): `59.56 fps` (`33.28 s`, `1,983` frames, `p50=16.79 ms`, `p99=16.79 ms`, `100.0%` 1x, `0` stalls > 100 ms); host pace log confirmed `1.00x` real-time game speed (`0.998` of real time).
  - Pipelines / audio / memory: `861` graphics + `8` compute pipelines (`0` failed), `134,000` audio device callbacks (`0` steady-state underruns), peak footprint `2,985 MiB`, GPU recording-to-end `p90=10.9 ms` at 60 fps.
- **AYN Odin 2 (Snapdragon 8 Gen 2, Adreno 740, Android 13) - Qualcomm system driver (`1a285a84ae`):**
  - On-device Direct NSP Prepare completed in `6 min 15 s`.
  - Booted cleanly through autosave and loading into the animated `Ver. 1.53` title screen at `29.9 fps` (`106` graphics + `8` compute pipelines, `0` failed, `1,815 MiB` footprint, `0` audio underruns).

## Builds

- Update `1.53` (`v589824`): `main=14c878ecca9d7cb5b57e9b492b1bdb92`, `subsdk0=2c35246689bc9c3d21b19cebedd74646`, `sdk=204eaef83fe5e5617d0787c8ef01a080`.
- Full shader split: `57,982` shaders (`635` compute, `142` geometry, `44,342` pixel, `12,863` vertex; `12,863` variation pairs; `55,780` game, `1,519` global, `683` engine).
- Targeted Fast Prepare (`DM_SPLIT_TARGETED=1`): matches full split byte-for-byte (`33.6 s` targeted vs `57.5 s` full on PC).
- `dm/gfx/tools/uepak.py` (`inline_shaders` for PAK v9): updated to recognize unencrypted v9 paks carrying `GlobalShaderCache-` alongside IoStore export bundles (`.utoc`/`.ucas`).
- Memory budget: `mem_reserve 0xF0000000`, `mem_alias 0xC8000000`, `mem_stack 0x10000000`, `app_pool 0xCD500000`, `sys_resource 0x1000000` (16 MiB matching `main.npdm`).
- Frame rate modes: default 30 fps with 60 fps selectable (`fps_modes 30,60`, `present_interval display`) via reviewed FPSLocker Warehouse 1.53 timing rows (`bUseFixedFrameRate` clear, `CustomTimeStep` disable, `t.MaxFPS`, `r.VSync` clear).

## Open

- Qualcomm system driver was verified through boot and the animated title screen (`0` failed pipelines); extended 3D combat soak and 60 fps testing were completed on Turnip 27.0.0-R2.
- Only update `1.53` (`v589824`) is profiled; earlier game versions are untested.
- **Closed by Android for memory on 8 GB while it loads (report #695, Mali-G610, 3decker-NX 1.7.4, RAM saver on): not fixed, only eased.** The last lines: images 1,576 MiB (limit 512 MiB), placed pools 715 MiB, scratch 80 MiB, 1.1 GB of the phone's memory left. The images grew from 338 MiB in about 25 frames of a level load.
  - The image cache had nothing it may drop: 652 MiB are images the GPU wrote (their content is nowhere else), and the rest was used in the last two frames or is held. The sweep of dead GPU-written images logged none, so turning `DM_VK_IMG_DEAD` on would free nothing in that log.
  - Since the version after 1.7.4, "Save memory" on a phone of 8 GB or less also keeps 32 MB of upload buffers in flight and 32 MB of unpacked files (`MemLevel.java`). That is at most some 300 MB, and only part of it was in use there.
  - **Why Mali phones need more (reports #695 #898 #1313 #1504 #1509 #1688 #2129 #2729 #2828 #3100 #3438, all 6 or 8 GB, all closed by Android for memory):** Arm's GPUs do not read BC textures, so the Mali engine unpacks them to 4 bytes a pixel, 4 times a BC3 or BC7 texture and 8 times a BC1 one (`vka_bc_emulate`). At their peak the Mali logs have 1,120 to 2,545 MiB of images; the same game on Adreno has 383 to 561 MiB (#1633 #2429 #3248).
  - Since the version after 2.0.1 the app packs those textures again as ASTC 4x4, 1 byte a pixel, on Mali phones of 8 GB or less (`MemLevel.maliTextures`, `DM_VK_MALI_TEX_OUTPUT=1`). Normal maps (BC4, BC5), HDR textures and images the GPU writes stay as they were, so the saving is not known: the engine's `memory:` line says "N textures as ASTC: X MiB instead of Y".
  - **Through 2.1.7 that packing never happened in this game.** The switch was on in the logs of #7577 #7593 #7387 (2.1.3), and no log of this game has that part of the `memory:` line (FC 27's have it). The engine refused every texture with the `SPARSE` flag, and Unreal Engine 4 puts it on all the textures it streams, in ordinary pools too (#5644: format 0x4e, flags 0x20). In those three the images went from 121-218 MiB to 1,916-2,694 MiB in the load after the menu.
  - Since 2.1.8 only a virtual (sparse) pool refuses it (`vka_astcpick.h`), the last mips (2 and 1 texels) are copied without unpacking the texture, and the line also counts the BC textures left unpacked and why. Nothing has to be prepared again. Stray and EA SPORTS FC 27 have the same switch on every Mali phone, so their streamed textures and small mips change too. **Not run yet on a phone.** To check, with those two as well: that line, whether the game gets through a fight, the picture of faces and clothes, and how long a load takes. `DM_VK_MALI_TEX_OUTPUT=0` in Extra environment turns it off.
  - To try on such a phone: "Save the most", a scale of 0.5x, `DM_VK_TEX_SOFT=1` (the app offers it after such an end: large textures without their finest level) and frame generation off. The log does not say what frame generation costs in memory; its images are 1200x675 there, so it is a small part. A Mali phone needs the Mali edition, whose engine has its own low-memory defaults.
- **Black scene with the menus and bars right (reports #7571 #7594 #7726 #6402, all a Mali-G57 with an installed driver): a likely cause and an option, neither run on a phone.** Other logs of this game (#4036 #8121) skip the draws of geometry shader `439bed623be839b2`, which fills Unreal's colour table, because the driver has no geometry shaders; the four reports' own logs are cut before that line. First try: the phone's own driver (System), which has them on those GPUs. Else `DM_VK_GS_LAYER=1` (Mali edition, off): [A driver without geometry shaders leaves Unreal's colour table empty](../../../peanuts-docs/reference/rendering.md#a-driver-without-geometry-shaders-leaves-unreals-colour-table-empty). The log then says `made 31 more times`.
