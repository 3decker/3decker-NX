# The Mummy Demastered (`0100496004194000`)

> **3decker-NX:** profile from [davdxpx/peanuts-kits's open pull request #629](https://github.com/davdxpx/peanuts-kits/pull/629) (1601c07e, by marcinsz89; GPL-3.0-only), not yet tested in 3decker-NX (sin probar). The runs below are its author's: AYN Thor Max (Adreno 740), Turnip, in a Devnuts 0.1-bringup build: about 10 minutes, 60 fps.
>
> - Only the update 1.0.2 (`v131072`) is accepted.

## Build

The kit builds update 1.0.2 (`v131072`) with Unity 5.5.0p1 (IL2CPP), FMOD, and Nintendo SDK 1.4.0. The main NSO build ID is `fe343c581ba5b49f696c5433ca5edff4`.

The shader split found 289 unique NVN shaders (192 pixel, 97 vertex; 0 compute; 137 `pso_pairs.tsv` pairs) across 9 of 537 RomFS files (304 SPIR-V modules, 0.8 MB). Full split completed in 3.62 s; targeted split scanned those 9 RomFS files in 2.06 s and matched the full split byte-for-byte across all generated TSVs. All 304 SPIR-V modules passed `spirv-val --target-env vulkan1.3`. Zero `AddressRegionManager` cuts in `sdk.cuts.tsv` is expected for SDK 1.x with `sys_resource = 0x0`. The run confirmed `depth_mode = gl` (`near = -w`) and matched shader parts from frame 1.

## Device run

On 2026-12-31, the game was built from an unsigned kit in Devnuts `0.1-bringup` (`3086b5186177`) and played on an AYN Thor Max (QCS8550, Adreno 740, Android 13 SDK 33). The driver was `Turnip_A6xx_A7xx_P1-Fix` (Mesa 27.0.0-devel, `git-2648b2059f`). The tested unsigned `.pnk` had SHA-256 `0355c8bbc87c90e959dfd6e7ed9188b232ed2633bc5f1110ad993be2f3250c3a`.

| Measurement | Result |
| --- | --- |
| Duration and frames | 620.4 s total across 124 pace windows (5.0–5.4 s each; rendering-window estimate 560.0 s across 112 windows averaging at least 20 draws/frame). 36,888 presented frames counted (up to frame 36,878 in pace windows / 36,900 in timing), 12 dropped. |
| FPS (min / median / max) | 59.6 / 59.8 / 62.7 across 42 digest readings. Across all 124 pace windows, 37.4 / 59.8 / 60.4. |
| Frame time | Median window p50 16.73 ms (16.69–16.79 ms), median window p95 18.13 ms (17.17–20.80 ms), across 123 windows reported at 300-frame intervals. Worst 2030.4 ms at frame 11857 (202.12 s, during a 189.5 MB scene load transition); next worst 286.2 ms at frame 26100. |
| GPU busy | Median window p50 1.4 ms (0.2–2.0 ms) and median window p90 1.4 ms (0.2–2.3 ms) across 124 pace windows, GPU clock floor 0%. |
| Memory (min / median / max) | Footprint 555 / 834 / 910 MiB, GPU memory 355 / 355 / 355 MiB. Thermal status 0 / 0 / 0. |
| Pipelines | 33 graphics, 0 compute, 0 failures, 143 ms creating pipelines, 16 async compiles, and 62 cold-start draws skipped while waiting. Pipeline cache has 17 pipelines / 17 prewarm keys (`vk_pipelines.keys` 4,512 bytes). |
| Audio | Stream `#0` had 2 underruns (35.0 ms zero-padded) in startup callback window 2000 and 0 underruns across the remaining 33 callback windows (4000–68000). |

The log contains two expected SDK 1.x startup `[RED]` lines (`NVN address lookup of an unknown name: nvnDeviceWaitForError`). The session ended via `[nxlaunch] stopped by the user` (reported as `cut_short` by `log_digest.py`).

### Not checked

Qualcomm's system driver, other drivers, iOS, alternate FPS caps, stopwatch game-speed measurement, full 10+ minute post-load gameplay verification, and the `profile/smoke.tsv` route. The device run used the unsigned package and the Devnuts bring-up build.
