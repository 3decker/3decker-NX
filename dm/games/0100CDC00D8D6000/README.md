# Turok 2: Seeds of Evil (`0100CDC00D8D6000`)

> **3decker-NX:** profile from [davdxpx/peanuts-kits's open pull request #608](https://github.com/davdxpx/peanuts-kits/pull/608) (177891b9, by marcinsz89; GPL-3.0-only), not yet tested in 3decker-NX (sin probar). The runs below are its author's: AYN Thor Max (Adreno 740), Turnip, in a Devnuts 0.1-bringup build: about 10 minutes, 60 fps.
>
> - Only the update 3.0.2 (`v524288`) is accepted.

## Build

The kit builds update 3.0.2 (`v524288`) with Nightdive Studios' KEX Engine and Nintendo SDK 20.5.17. The main NSO build ID is `15717e4b68117e7e3f568885183f0a58`.

The shader split found 150 unique NVN shaders in `switch.kpf` (187 SPIR-V modules, 0.6 MB). Targeted split scanned `switch.kpf` (1/53 RomFS files, 0.76 s) and matched the full split byte-for-byte across all generated TSVs. All SPIR-V modules passed `spirv-val --target-env vulkan1.3`. The run confirmed `depth_mode = zero` and matched shader parts from frame 1.

## Device run

On 2026-12-30, the game was built from an unsigned kit in Devnuts `0.1-bringup` (`3086b5186177`) and played on an AYN Thor Max (QCS8550, Adreno 740, Android 13 SDK 33). The driver was `Turnip_A6xx_A7xx_P1-Fix` (Mesa 27.0.0-devel, `git-2648b2059f`). The tested unsigned `.pnk` had SHA-256 `a3baf9f47d07b9ff85d20b61bfdeee2d87ba85492f164fab31a5596475e087b5`.

| Measurement | Result |
| --- | --- |
| Duration and frames | 625.5 s total across 125 pace windows (rendering-window estimate 560.5 s / 9.3 min across 112 windows averaging at least 15 draws/frame from 30.0 s through 590.5 s, followed by 35 s in the pause/exit menu). 36,884 presented frames, 32 dropped. |
| FPS (min / median / max) | 56.8 / 59.8 / 63.0 across 42 digest readings. Across all 125 pace windows, 40.1 / 59.8 / 60.2. |
| Frame time | Median window p50 16.72 ms (15.96–16.85 ms), median window p95 18.37 ms (16.9–24.45 ms), across 123 windows of 300 frames. Worst 1707.5 ms at frame 34236 (580.96 s, coinciding with `oe focus state -> 1` library applet close and `JobThread_01` condvar wait). |
| GPU busy | Median window p50 6.6 ms (0.1–12.0 ms) and median window p90 7.5 ms (0.1–13.1 ms) across 125 pace windows, GPU clock floor 0%. |
| Memory (min / median / max) | Footprint 1478 / 1935 / 1999 MiB, GPU memory 513 / 761 / 1010 MiB. Thermal status 0 / 0 / 0. |
| Pipelines | 83 graphics, 0 compute, 0 failures, 812 ms creating pipelines, 35 async compiles, and 262 cold-start draws skipped while waiting. Pipeline cache has 47 pipelines / 47 prewarm keys (`vk_pipelines.keys` 12,432 bytes). |
| Audio | 3 underruns (60.0 ms zero-padded) at startup callback window 2000; 0 underruns across the remaining 33 callback windows (4000–68000). |

The log contains six startup `nvnDeviceGetInteger unknown item 0x60` messages and 294 `movie: client audio output buffer is 0 bytes` messages during intro FMV playback. `CommitSaveData` succeeded multiple times. The session ended via `[nxlaunch] stopped by the user`.

### Not checked

Qualcomm's system driver, other drivers, iOS, alternate FPS caps, stopwatch game-speed measurement, and the `profile/smoke.tsv` route. The device run used the earlier unsigned package and the Devnuts bring-up build.
