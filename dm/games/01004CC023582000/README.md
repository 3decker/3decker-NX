# SpeedRunners 2: King of Speed

> **3decker-NX:** profile from [davdxpx/peanuts-kits's open pull request #445](https://github.com/davdxpx/peanuts-kits/pull/445) (60e4cf05, by marcinsz89; GPL-3.0-only), not yet tested in 3decker-NX (sin probar). The runs below are its author's, on Peanuts Native: AYN Thor Max (Snapdragon 8 Gen 2), Turnip: 8 and a half minutes, 60 fps.
>
> - Only the update 1.2.0 (`v131072`) is accepted.

## Status

Ran 8.51 minutes (510.4 s) of active rendered runtime on AYN Thor Max
across 102 5-second pacing windows and 29,452 frames, excluding an initial
415.6-second background pause (this total includes menus and loading alongside
gameplay).

## Tested on

AYN Thor Max (Adreno 740, Android 13, 14.9 GiB RAM) with
Turnip_A6xx_A7xx_P1-Fix (Mesa 27.0.0-devel, git-2648b2059f).
The run used Devnuts 0.1-bringup (3086b5186177) and an unsigned .pnk.

| Metric | Measurement |
| --- | --- |
| FPS (min / median / max) | 8.4 / 59.8 / 60.0 in pacing windows, 7.7 / 59.8 / 60.1 in the log digest |
| Frame times | Across 98 windows of 300 frames, median window p50 was 16.73 ms (range 16.72–16.74 ms), and median window p95 was 16.8 ms (range 16.78–48.01 ms) |
| Worst cold-start frame | 3560.8 ms (frame 32) |
| GPU busy time | In 5-second windows, median window p50 was 5.80 ms (max 6.60 ms), and median window p90 was 6.00 ms (max 6.80 ms) |
| Process footprint (min / median / peak) | 2149 / 2599 / 2644 MiB |
| GPU memory (min / median / peak) | 442 / 907 / 979 MiB |
| Alias mappings and app pool | Alias mappings reached +5.02 GB and app pool usage reached 2.25 GB of 3.21 GB |
| Thermals and errors | Thermal status 0 throughout, zero `[RED]` errors |
| Audio | 48 kHz stereo AAudio, zero underruns in 56,000 callbacks |
| Pipelines | 261 graphics and 68 compute, zero failures, 36,456-byte pipeline key capture |
| Depth mode | `zero` active from frame 1 |

## Builds

Version 1.2.0 (v131072, main build CFA0027032208B81) uses Unity
6000.0.67f1 (IL2CPP), FMOD, and SDK 21.4.7. The kit includes tables for
15,665 shaders.

## Not checked

Other drivers (including Qualcomm's system driver), alternate FPS caps, and
game-speed verification at the default cap are untested. A scripted
`smoke.tsv` route is pending. The 8.51-minute active runtime (which includes
menus/loading) falls short of the 10-minute Tier B gameplay requirement.
