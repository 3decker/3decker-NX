# Pikmin 4 – Nintendo Switch 2 Edition (`0400B7C00933A000`)

> **3decker-NX:** imported from Cherry Native `cherry-v1.2.0-352` (skoghostz; GPL-3.0), which took it from nxnative (seedds; MIT) on 2026-12-13; not yet tested here. The profile, its notes below and the results they report are nxnative's (Mac runs) as Cherry Native carries them; nothing in them was run on 3decker-NX's Switch 2 side or on Android yet.

> **3decker-NX:** the profile ships no shader tables (nxnative makes them from each dump): Prepare scans the whole dump for its shaders and takes the split's tables as the profile's (`ShaderLibs.adoptSplitTables`), so the first Prepare is slower than for a game with tables. Not imported: `pso_manifest.tsv.gz` (the Mac's prewarm list; nothing on Android reads it). Links to `docs/` and to Switch 1 profiles below point into nxnative's tree, which this folder does not carry.

The Switch 2 program of [Pikmin 4](../0100B7C00933A000/README.md). Build 2.0.0 (v327680), SDK 21.4.1 built for the Switch 2 (`Ounce`), NVN2. Nintendo EPD / Eighting, Unreal Engine 4.26 (`Carrot4`), Wwise. Modules `main`, `subsdk0` (NintendoSDK_movie) and `sdk`. Unlike [Super Mario Bros. Wonder](../040015100B514001/README.md), the program has its own RomFS and mounts no Switch 1 program's.

## What it needs

| Setting | Where | Why |
|---|---|---|
| `mem_reserve 0x140000000`, `mem_alias 0x118000000`, `mem_stack 0x10000000` | [`game.tsv`](game.tsv) | the Switch 1 profile's layout; the address-region check (2026-12-12) found the game's regions at alias +62.06 GB in its first 15 s, Unreal's engine region |
| `app_pool 0x240000000` | `game.tsv` | the Switch 2's 9 GB pool |
| `sys_resource 0x5000000` | `game.tsv` | the NPDM declares 80 MB of system resource |
| `depth_mode zero` | `game.tsv` | the game sets near = 0 before the first pipelines are made |
| `fps_target 60`, `fps_max 120` | `game.tsv` | see [Frame rate](#frame-rate) |
| `pad_layout full` | `game.tsv` | 3D free camera on the right stick, as in the Switch 1 profile |
| `RawAudioIn` in the virtual input devices | the host (`hle_audio.c`) | the game aborts at start without the Switch 2's built-in microphone: [The Switch 2's built-in microphone, `RawAudioIn`](../../../docs/reference/audio.md#the-switch-2s-built-in-microphone-rawaudioin) |

## Frame rate

- 60 fps (30 on the Switch 2, as on the Switch); `fps_max 120` as in the Switch 1 profile, not yet tried at 120 on this build. As in the Switch 1 build, the engine steps a fixed frame time and asks for present interval 2; the host writes `rhi.SyncInterval` 1 and `GEngine->FixedFrameRate` (`main: Unreal fixed frame rate (GEngine->FixedFrameRate) 30 → 60 fps`): [Unreal's fixed frame rate, found by its reflection entry](../../../docs/reference/frame-rate.md#unreals-fixed-frame-rate-found-by-its-reflection-entry).
- `GEngine` is `main+0x8cedd38`, stored at `main+0x1549a6c`; `FixedFrameRate` at `+0x7a8` and the flag bit 0x40 of `+0x7a4`, as in 1.1.1. The register holding its page is set on another path (`main+0x1549484`), which the search reaches through the `adrp` that uses the same slot.
- Open: the Switch 1 build's cutscene-fade fix for the post-Porquillon narration ([#2471](https://github.com/seedds/nxnative/issues/2471)) has not been tested on 2.0.0 yet; `main+0x9815e0` loads `GEngine->FixedFrameRate` into `s0`, and porting the stub is deferred until register liveness around `0x9815e0` and the post-Porquillon cutscene are verified on 2.0.0.

## Files

- Packed from `Pikmin 4 [0100B7C00933A000].nup` (11.8 GB): this program and the add-on `0100B7C00933B001` (1.23 GB) as DLC.
- Shaders: 18,655 split from the decoded shader code archives (`ShaderArchive-Global-`, `ShaderArchive-`), 18,647 built. The ray-tracing library is skipped (`[RED] RT library skipped: unsupported native RT stack requirement`); nothing in the opening asks for it.

## Tested and open

- M4 Pro (Mac16,8, macOS 27.3, 2026-12-11 to 12): headless from a fresh save, 3,000 frames with the microphone off, the boot into the opening movie, no crash and no red line. The user played it in a window at 60 fps.
- Open: the cutscene fade (the narration after Porquillon) on 2.0.0; 120 fps; the microphone on; the RT library; the add-on's content; the prewarm list; an IPA.
