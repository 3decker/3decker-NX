# A Short Hike (`01004890117B2000`)

> **3decker-NX:** profile from [seedds/nxnative](https://github.com/seedds/nxnative/tree/main/dm/games/01004890117B2000) (b69bc8a6, by seedds; MIT). **Players report it working in this app; we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). **Its author never ran it on Android:** the runs below are its author's, on a Mac: a fresh game to the cabin.
>
> - Only the update 1.9.21.1 (`v524288`) is accepted.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.
> - The alias region is 5.375 GiB here instead of 4.375 (`game.tsv` says why). It is address space, not memory.

The [profile](game.tsv) registers Switch update 1.9.21.1 (`v524288`) over the base NSP. It uses Unity 2019.4.29f1 IL2CPP, FMOD, Nintendo SDK 12.3.9 and NVN 55.15. `subsdk0` is NintendoSDK_movie. The shared rewriter matches the SDK's address-region node area and large-region alignment rules. [The SDK's address-region node area](../../../peanuts-docs/reference/memory.md#the-sdks-address-region-node-area)

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 2 reports of 4 or 5 stars from 2 device models** (Adreno 619, Adreno 740), app 2.0.3 to 2.0.4. The longest run is of 77 minutes. #4283, #4472.
- No report of a problem.

## Memory and shaders

The NPDM declares 16 MiB of system resources. The first 15 seconds of the Mac address-region check reached alias +3.61 GiB. Live reservations at the cabin reached alias +3.69 GiB, within the profile's 4.375 GiB fallback region. The 3.14 GiB StandardAllocator reservation fit with the stock application pool.

The shader split found 3,894 stages under `Data/` and 11 GLSLC outputs in `main`. All 3,905 compiled for Mac with chain `b341aeaeeb85`. The game selects near-zero depth at NVN initialization. The development pipeline prebuild used that mode and finished all 525 entries, writing 378 render pipeline bases and five compute pipelines.

## Mac verification

The windowed development host reached the title screen, started a fresh game, advanced the opening dialogue and reached the cabin. To reproduce, press A (J on the default Mac keyboard map) at the title and on **new game**, then advance the car dialogue with A. The cabin run used the profile's fallback alias and stack sizes and exited cleanly.

Both cold runs with normal logging warned about a delayed thread suspension during pipeline preparation, which took 1.30–1.95 s. The first 2,000 audio callbacks reported 1.24–1.89 s of underrun padding. Later audio reporting windows had zero underruns. Both runs recovered and exited cleanly. A cold run with thread tracing stalled after its first frame. Its sample caught the guest main thread blocked in the host's clock-read wait during preparation while another guest thread was trying to suspend it. The host's cold-start behavior remains open. A normal boot with the prepared archive reached the title with zero `[RED]` lines, 0.06 s of pipeline preparation and 10 ms of startup audio padding.

The standalone base version, later gameplay, save reload and iOS runtime are unverified. Final Mac app and iOS IPA builds were skipped.

## Frame rate

Measured on an Apple M6 Mac mini (16 GB, macOS 27.2.1 build 26B131, Xcode 27.2 build 27B52) with a 1920 × 1080 game image, a 2560 × 1440 window drawable, audio and Metal HUD enabled. The game uses present interval 1. Each sample covers 10 seconds at the game's default frame pacing.

| Scene | Displayed frames | Displayed FPS | Game frame time p50 / p95 |
|---|---:|---:|---:|
| Title screen | 600 | 60.0 | 16.67 / 16.92 ms |
| Cabin, standing still | 597 | 59.8 | 16.67 / 16.89 ms |
