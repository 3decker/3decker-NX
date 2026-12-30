# Killing Time: Resurrected (`010065001E400000`)

> **3decker-NX:** profile from [davdxpx/peanuts-kits](https://github.com/davdxpx/peanuts-kits/tree/dev/kits/010065001E400000) (07f4acc4, by marcinsz89; GPL-3.0-only), not yet tested in 3decker-NX (sin probar). The runs below are its author's, on Peanuts Native: AYN Thor Max (Snapdragon 8 Gen 2), Turnip: a run on 2026-12-30, 60 fps.
>
> - Only the update 1.1.0 (`v65536`) is accepted.

## Build

The kit builds update 1.1.0 (`v65536`) with Nightdive Studios' KEX Engine and Nintendo SDK 17.5.8. The main NSO build ID is `491e6b3f484490fdef23d0cf6f3a24f80db7413c`.

The shader split found 51 unique NVN shaders in `switch.kpf` (43 pixel, 8 vertex). The targeted and full splits produced four byte-identical TSVs. All 60 SPIR-V modules passed `spirv-val --target-env vulkan1.3`. The SDK rewrite recorded five AddressRegionManager `MATCH_CUTS` entries. The run confirmed `depth_mode = zero` and matched shader parts from frame 1.

## Device run

On 2026-12-30, the game was built from an unsigned kit in Devnuts `0.1-bringup` (`3086b5186177`) and played on an AYN Thor Max (QCS8550, Adreno 740, Android 13 SDK 33). The driver was `Turnip_A6xx_A7xx_P1-Fix` (Mesa 27.0.0-devel, `git-2648b2059f`). The tested unsigned `.pnk` had SHA-256 `a90ca2e3d77dc069faaf5d59f1286f7b4a81f19a911679e5125766bba922aa2a`.

| Measurement | Result |
| --- | --- |
| Duration and frames | 625.2 s total across 125 pace windows (MAP01 load at 13:45:05 through final save at 13:55:04; diagnostic 605.0 s in windows averaging at least 10 draws/frame). 37,188 presented frames, 7 dropped. |
| FPS (min / median / max) | 59.6 / 59.8 / 62.8 across 42 digest readings. Across all pace windows, 45.6 / 59.8 / 60.1. |
| Frame time | Median window p50 16.72 ms (16.71–16.74 ms), median window p95 18.27 ms (16.9–21.29 ms), across 124 windows of 300 frames. Worst 1164.5 ms at frame 36973 (624.04 s, during the final recorded save with the save thread busy; the log ends without an exit marker / `cut_short`). |
| GPU busy | Median window p50 1.40 ms and median window p90 1.50 ms across 125 pace windows, GPU clock floor 0%. |
| Memory (min / median / max) | Footprint 865 / 1664 / 1687 MiB, GPU memory 513 / 817 / 1121 MiB. Thermal status 0 / 0 / 0. |
| Pipelines | 16 graphics, 0 compute, 0 failures, 67 ms creating pipelines, 6 async compiles, and 114 cold-start draws skipped while waiting. Pipeline cache has 7 entries (2664 bytes). |
| Audio | 6 underruns and 65.3 ms zero-padded. Four occurred at callback window 2000 (63.9 ms) and two at window 30000 (1.4 ms). No underruns in the other 34 callback windows. |

The log contains six `nvnDeviceGetInteger` unknown-item messages (`0x60`–`0x65`) at startup and 431 movie audio output-buffer messages during FMV playback.

### Not checked

Qualcomm's system driver, other drivers, iOS, alternate FPS caps, stopwatch game-speed measurement, and the `profile/smoke.tsv` route. The device run used the earlier unsigned package and the Devnuts bring-up build. The 605.0 s figure is based on draw activity in pace windows.
