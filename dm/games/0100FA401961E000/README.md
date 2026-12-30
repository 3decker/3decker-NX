# Disney Illusion Island

> **3decker-NX:** profile from [davdxpx/peanuts-kits](https://github.com/davdxpx/peanuts-kits/tree/dev/kits/0100FA401961E000) (ff024346, by marcinsz89; GPL-3.0-only), not yet tested in 3decker-NX (sin probar). The runs below are its author's, on Peanuts Native: AYN Thor Max (Snapdragon 8 Gen 2), Turnip: 13 minutes, 60 fps.
>
> - Only the update 1.3.1 (`v524288`) is accepted.

## Status

Playable on the AYN Thor with the Turnip driver below. The profile uses `depth_mode = zero`. The runtime reported near = 0 for both the prepared shader parts and the game's NVN depth mode.

## Builds

- Nintendo Switch title `0100FA401961E000`, Unity, update 1.3.1 (`v524288`).
- Main build `be6e87d1d8e9d096e593232363f89f3b`. The launch log reports `BE6E87D1D8E9D096`.
- Kit 1.0.0 contains the runtime profile and shader metadata for this build.

## Tested on

2026-12-29 on AYN Thor (Snapdragon 8 Gen 2, Adreno 740, 16 GB RAM, Android 13), with Turnip_A6xx_A7xx_P1-Fix (Mesa 27.0.0-devel git-2648b2059f). The unsigned draft kit `0100FA401961E000-1.0.0.pnk` was imported into Devnuts `0.1-bringup` (`3086b5186177`) and built on the device. Both the Vulkan pipeline and shader-parts caches reported zero bytes read at launch.

Player control was reached. The log shows 34 atomic save commits covering profile, progression, map fog, slot and settings data. The capture ends with a user stop. The 157 × 5.0 s pacing windows cover 785.0 s (13.08 min) of wall-clock time at the 60 FPS cap. The startup movie decoder stops between approximately 155 and 160 s, leaving about 625–630 s of capture that also includes later movie decoder activity. The log does not time player control, menus, or visible cutscenes precisely enough to establish active gameplay duration.

| Measurement | Result |
| --- | --- |
| Frame time at 60 FPS cap | 16.73 ms p50 and 19.01 ms p95, each the median of 156 separate 300-frame window percentiles |
| Worst frame time | 473.58 ms at cold startup (frame 197, 5.72 s into the log) |
| FPS across 157 pace windows | 49.6 min / 59.8 median / 59.9 max |
| FPS from `log_digest`, 53 readings | 45.0 min / 59.8 median / 59.9 max for both game and presented FPS |
| GPU busy across all 157 pace windows | 2.6 ms median of window p50; 2.8 ms median of window p90 |
| On-screen frames | 46,786 counted, 26 dropped |
| Peak memory | 2,396 MiB footprint, 1,777 MiB GPU memory |
| Alias high-water mark | +5.75 GB into the 64.00 GB alias region; separate mapped app-pool reading peaked at 2.01 GB of 3.21 GB |
| Thermal status | 0 across the logged samples; one yellow overlay throttle indication |
| Pipeline activity | 1,083 cumulative draws skipped while waiting for pipelines; 88 pipeline prewarm keys at the last cache write |

## Not checked

- Qualcomm system driver and other driver builds.
- Stopwatch check for 1.0× game speed.
- Scripted startup route (`profile/smoke.tsv`).
- Local co-op and save reload after restart.
- Exact active-play duration and the result on the public Peanuts Native app.

The memory reservation and alias sizing settings are survey estimates. The logged high-water marks describe this run.
