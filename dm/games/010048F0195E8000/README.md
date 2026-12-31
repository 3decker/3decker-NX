# Quake II (`010048F0195E8000`)

> **3decker-NX:** profile from [davdxpx/peanuts-kits's open pull request #610](https://github.com/davdxpx/peanuts-kits/pull/610) (6ebbb4a4, by marcinsz89; GPL-3.0-only), not yet tested in 3decker-NX (sin probar). The runs below are its author's: AYN Thor Max (Adreno 740), Turnip, in a Devnuts 0.1-bringup build: about 10 minutes, 60 fps.
>
> - Only the update 1.1.1 (`v196608`) is accepted.

## Build

The kit builds update 1.1.1 (`v196608`) with Nightdive Studios' KEX Engine and Nintendo SDK 14.3.0. The main NSO build ID is `7c8300554b47a1ffe063da9fea2311b4`.

The shader split found 88 unique NVN shaders in `switch.kpf` (104 SPIR-V modules, 0.4 MB). Targeted split scanned `switch.kpf` (1/218 RomFS files) and matched the full split byte-for-byte across all generated TSVs. All SPIR-V modules passed `spirv-val --target-env vulkan1.3`. The run confirmed `depth_mode = zero` and matched shader parts from frame 1.

## Device run

On 2026-12-30, the game was built from an unsigned kit in Devnuts `0.1-bringup` (`3086b5186177`) and played on an AYN Thor Max (QCS8550, Adreno 740, Android 13 SDK 33). The driver was `Turnip_A6xx_A7xx_P1-Fix` (Mesa 27.0.0-devel, `git-2648b2059f`). The tested unsigned `.pnk` had SHA-256 `7a988b7dc63e8b3a3f8678f3e6d4f60a4ad47abcc56d8e9c1c2ec58776b17a63`.

| Measurement | Result |
| --- | --- |
| Duration and frames | 615.7 s total across 123 pace windows (565.2 s / 9.4 min after the 50.52 s initial level load; rendering-window estimate 610.2 s across 122 windows averaging at least 15 draws/frame from 5.5 s through 615.7 s). 36,590 presented frames, 24 dropped. |
| FPS (min / median / max) | 53.1 / 59.8 / 59.9 across 42 digest readings. Across all 123 pace windows, 43.7 / 59.8 / 60.4. |
| Frame time | Median window p50 16.73 ms (16.57–16.81 ms), median window p95 18.31 ms (17.29–20.85 ms), across 122 windows of 300 frames. Worst 1359.5 ms at frame 2714 (50.52 s, during initial level load: 40.5 MB file read and 192.0 MB pool placement). |
| GPU busy | Median window p50 3.6 ms (0.4–8.3 ms) and median window p90 4.9 ms (0.4–11.0 ms) across 123 pace windows, GPU clock floor 0%. |
| Memory (min / median / max) | Footprint 1621 / 2016 / 2103 MiB, GPU memory 512 / 1515 / 1900 MiB. Thermal status 0 / 0 / 0. |
| Pipelines | 42 graphics, 0 compute, 0 failures, 491 ms creating pipelines, 17 async compiles, and 606 cold-start draws skipped while waiting. Pipeline cache has 25 pipelines / 25 prewarm keys (`vk_pipelines.keys` 6,624 bytes). |
| Audio | 3 underruns (60.0 ms zero-padded) at startup callback window 2000; 0 underruns across the remaining 33 callback windows (4000–68000). |

The log contains six startup `nvnDeviceGetInteger unknown item 0x60` messages. `CommitSaveData` succeeded. The session ended via `[nxlaunch] stopped by the user`.

### Not checked

Qualcomm's system driver, other drivers, iOS, alternate FPS caps, stopwatch game-speed measurement, and the `profile/smoke.tsv` route. The device run used the earlier unsigned package and the Devnuts bring-up build.
