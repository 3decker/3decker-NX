# Darkwood (`010033500B7B6000`)

> **3decker-NX:** profile from [davdxpx/peanuts-kits](https://github.com/davdxpx/peanuts-kits/tree/dev/kits/010033500B7B6000) (07f4acc4, by marcinsz89; GPL-3.0-only), not yet tested in 3decker-NX (sin probar). The runs below are its author's, on Peanuts Native: AYN Thor Max (Snapdragon 8 Gen 2), Turnip: about 10 minutes of play.
>
> - Only the update 1.0.5 (`v327680`) is accepted.

Build kit for **Darkwood** `1.0.5` (`v327680`), Unity `2017.4.17f1` IL2CPP with NVN and Nintendo SDK `6.4.0`.

## Build targets

| Module | Build ID |
|---|---|
| `main` | `f70bab0641292e4788e486919957f8b6` |
| `subsdk0` (`NintendoSDK_movie`) | `b2bfdeddd143de2d821031fe668d097b` |
| `sdk` | `e29be8ad6778527aa248310d0c71a8a5` |

## Profile notes

- `mem_used 0x5000000` reports the 80 MiB module arena so the game's one-shot `SetHeapSize` request fits within `app_pool`.
- `depth_mode zero` matches the game's NVN depth mode (`[nvn] depth mode near=0`).
- `pool_giveback async` moves Unity 2017.4 placed-memory give-backs onto the worker thread.

## Device run

- **Device** — AYN Thor Max (Snapdragon 8 Gen 2, Adreno 740, 16 GB RAM, Android 13).
- **App and driver** — Devnuts `0.1-bringup` (`3086b5186177`) built the imported unsigned `.pnk` on-device. `Turnip_A6xx_A7xx_P1-Fix` (Mesa 27.0.0-devel git-2648b2059f, Vulkan 1.4.367).
- **Session** — Cold cache, 638.5 s (10.64 min) total across 127 pace windows, including 5.2 s and 8.3 s loading windows; 580.0 s (9.67 min) of post-load gameplay past initial world generation. The last pace sample reached 36,052 presented frames. The log shows zero `[RED]` errors and records a user stop.
- **Frame rate** — Pace-window minimum, median, and maximum were 0.2 / 59.8 / 59.8 fps (23.2 / 59.8 / 59.8 fps after loading). The 43 readings taken every 15 s by the log were 6.0 / 59.7 / 59.9 fps.
- **Frame times** — Across the 300-frame windows, the median window p50 was 16.73 ms (16.66–28.37 ms) and the median window p95 was 17.79 ms (17.50–45.19 ms). The slowest frame was 8,144.8 ms (frame 2,426 at 60.26 s during initial world generation and saving).
- **GPU busy** — Across all 127 pace windows, the median window p50 was 4.8 ms (0.9–5.8 ms) and the median window p90 was 4.9 ms.
- **Memory and thermals** — Peak footprint 2,344 MiB, peak GPU memory 1,045 MiB, and thermal status 0 / 0 / 0.
- **Pipelines** — 58 graphics and 12 compute pipelines, zero failures, 96 skipped draws on a cold cache, and a maximum async wait of 30 ms.
- **Audio and saves** — 48 kHz stereo AAudio with zero post-startup underruns and two atomic save commits.

## Not checked

- Other GPU drivers, including the Qualcomm system driver.
- Stopwatch game-speed measurement.
- Automated startup smoke route (`profile/smoke.tsv`) and startup input video.
