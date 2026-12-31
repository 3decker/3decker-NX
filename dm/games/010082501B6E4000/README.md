# Star Wars: Dark Forces Remaster (`010082501B6E4000`)

> **3decker-NX:** profile from [davdxpx/peanuts-kits's open pull request #628](https://github.com/davdxpx/peanuts-kits/pull/628) (5ffb4abc, by marcinsz89; GPL-3.0-only), not yet tested in 3decker-NX (sin probar). The runs below are its author's: AYN Thor Max (Adreno 740), Turnip, in a Devnuts 0.1-bringup build: about 10 minutes, 60 fps.
>
> - Only the update 1.0.4 (`v131072`) is accepted.

## Build

The kit builds update 1.0.4 (`v131072`) with Nightdive Studios' KEX Engine and Nintendo SDK 16.2.6. The main NSO build ID is `2540e3f2af08139b0cb159d990ab41c7`.

The shader split found 93 unique NVN shaders (76 pixel, 17 vertex; 17 variation pairs) in `switch.kpf` (160 SPIR-V modules, 0.6 MB). Full split completed in 10.01 s; targeted split scanned `switch.kpf` (1 of 1,121 RomFS files) in 1.06 s and matched the full split byte-for-byte across all generated TSVs. All SPIR-V modules passed `spirv-val --target-env vulkan1.3`. The run confirmed `depth_mode = zero` and matched shader parts from frame 1.

## Device run

On 2026-12-31, the game was built from an unsigned kit in Devnuts `0.1-bringup` (`3086b5186177`) and played on an AYN Thor Max (QCS8550, Adreno 740, Android 13 SDK 33). The driver was `Turnip_A6xx_A7xx_P1-Fix` (Mesa 27.0.0-devel, `git-2648b2059f`). The tested unsigned `.pnk` had SHA-256 `9f52a96b1655ccadbd4307d7d688b636b721cf53603f8185cb3237fb5b61aa2d`.

| Measurement | Result |
| --- | --- |
| Duration and frames | 620.0 s total across 124 pace windows (5.0 s each; ~485.8 s after the 134.2 s `SECBASE` level load following intro FMVs and menus). 36,880 presented frames counted (up to frame 36,915), 39 dropped. |
| FPS (min / median / max) | 59.2 / 59.8 / 62.0 across 42 digest readings. Across all 124 pace windows, 50.4 / 59.8 / 59.9. |
| Frame time | Median window p50 16.73 ms (16.60–16.85 ms), median window p95 17.29 ms (16.89–17.95 ms), across 123 windows reported at 300-frame intervals. Overall worst 708.5 ms at frame 1603 (30.19 s, during intro asset load). Across the 97 post-`SECBASE` gameplay windows (frames >7800): median p50 16.73 ms, median p95 17.28 ms, worst 22.4 ms (0 long frames after 134.22 s). |
| GPU busy | Median window p50 0.5 ms (0.1–0.9 ms) and median window p90 0.5 ms (0.1–0.9 ms) across 124 pace windows, GPU clock floor 0%. |
| Memory (min / median / max) | Footprint 867 / 1401 / 1583 MiB, GPU memory 521 / 660 / 800 MiB. Thermal status 0 / 0 / 0. |
| Pipelines | 27 graphics, 0 compute, 0 failures, 232 ms creating pipelines, 12 async compiles, and 39 cold-start draws skipped while waiting. Pipeline cache has 15 pipelines / 15 prewarm keys (`vk_pipelines.keys` 3,984 bytes). |
| Audio | 10 total underruns across both streams, all during startup/intro FMV playback: stream `#0` had 3 underruns (60.0 ms zero-padded) in callback window 2000 and 0 across windows 4000–68000; stream `#3` had 7 underruns (88.8 ms zero-padded) in callback window 2000 and 0 across windows 4000–10000. |

Intro H.264/AAC FMVs (`NightDive.mp4`, `Kex.mp4`, `logo.mp4`) decoded and played through `NintendoSDK_movie`, and transactional saves committed cleanly via `kexPlatformAppSDLNX::OnAsyncSave`. The log contains six startup `nvnDeviceGetInteger` unknown-item `[RED]` messages (`0x60`–`0x65`, returning 0). The session ended via `[nxlaunch] stopped by the user` (reported as `cut_short` by `log_digest.py`).

### Not checked

Qualcomm's system driver, other drivers, iOS, alternate FPS caps, stopwatch game-speed measurement, full 10+ minute post-load gameplay verification, and the `profile/smoke.tsv` route. The device run used the unsigned package and the Devnuts bring-up build.
