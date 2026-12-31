# Turok (`010085500D5F6000`)

> **3decker-NX:** profile from [davdxpx/peanuts-kits's open pull request #607](https://github.com/davdxpx/peanuts-kits/pull/607) (a976949a, by marcinsz89; GPL-3.0-only), not yet tested in 3decker-NX (sin probar). The runs below are its author's: AYN Thor Max (Adreno 740), Turnip, in a Devnuts 0.1-bringup build: about 10 minutes, 60 fps.
>
> - Only the update 3.2.0 (`v393216`) is accepted.

## Build

The kit builds update 3.2.0 (`v393216`) with Nightdive Studios' KEX Engine and Nintendo SDK 20.5.17. The main NSO build ID is `f79f8a1b4fef006cf33a742c0716f5ca`.

The shader split found 86 unique NVN shaders in `switch.kpf` (101 SPIR-V modules, 0.4 MB). Targeted split scanned `switch.kpf` (1 RomFS file) and matched the full split byte-for-byte across all generated TSVs. All SPIR-V modules passed `spirv-val --target-env vulkan1.3`. The run confirmed `depth_mode = zero` and matched shader parts from frame 1.

## Device run

On 2026-12-30, the game was built from an unsigned kit in Devnuts `0.1-bringup` (`3086b5186177`) and played on an AYN Thor Max (QCS8550, Adreno 740, Android 13 SDK 33). The driver was `Turnip_A6xx_A7xx_P1-Fix` (Mesa 27.0.0-devel, `git-2648b2059f`). The tested unsigned `.pnk` had SHA-256 `e39d974e6855d54c77e9c757f6de9fe03c271c88ce53266d712c44f821afd743`.

| Measurement | Result |
| --- | --- |
| Duration and frames | 630.0 s total across 126 pace windows (600.1 s after the 29.90 s initial scene load; rendering-window estimate 605.0 s across 121 windows averaging at least 15 draws/frame from 25.0 s through 630.0 s). 37,488 presented frames, 9 dropped. |
| FPS (min / median / max) | 59.6 / 59.8 / 63.1 across 42 digest readings. Across all 126 pace windows, 55.5 / 59.8 / 60.3. |
| Frame time | Median window p50 16.73 ms (15.98–16.79 ms), median window p95 17.56 ms (17.1–22.87 ms), across 125 windows of 300 frames. Worst 316.7 ms at frame 1674 (29.90 s, during initial scene load; 0 skipped draws). |
| GPU busy | Median window p50 2.3 ms (0.1–5.5 ms) and median window p90 2.7 ms (0.1–5.7 ms) across 126 pace windows, GPU clock floor 0%. |
| Memory (min / median / max) | Footprint 947 / 1074 / 1089 MiB, GPU memory 513 / 513 / 513 MiB. Thermal status 0 / 0 / 0. |
| Pipelines | 56 graphics, 0 compute, 0 failures, 353 ms creating pipelines, 19 async compiles, and 84 cold-start draws skipped while waiting. Pipeline cache has 36 pipelines / 36 prewarm keys (`vk_pipelines.keys` 9,528 bytes). |
| Audio | 3 underruns (60.0 ms zero-padded) at startup callback window 2000; 0 underruns across the remaining 34 callback windows (4000–70000). |

The log contains six startup `nvnDeviceGetInteger unknown item 0x60` messages and 297 `movie: client audio output buffer is 0 bytes` messages during intro FMV playback. The session ended via `[nxlaunch] stopped by the user`.

### Not checked

Qualcomm's system driver, other drivers, iOS, alternate FPS caps, stopwatch game-speed measurement, and the `profile/smoke.tsv` route. The device run used the earlier unsigned package and the Devnuts bring-up build.
