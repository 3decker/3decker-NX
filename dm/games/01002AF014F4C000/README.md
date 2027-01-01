# NINJA GAIDEN 3: Razor's Edge (`01002AF014F4C000`)

> **3decker-NX:** profile and shader reader from [nxnative](https://github.com/seedds/nxnative) (242f11ee, by seedds, MIT). **Players report it working in this app; we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). **Its author never ran it on Android:** its author played the opening and the first tutorial on a Mac.
>
> - Only the update 1.0.1 (`v65536`) is accepted: give Prepare the base game and that update.
> - nxnative keeps no shader tables, so Prepare takes the ones of the player's own files. A complete split should find about 1,179 shaders, 873 in `main` and 306 in `databin/databin`; the reader of the second (`dm/gfx/tools/ssr_databin.py`) was written again for this app and tried on synthetic archives only.

Switch update 1.0.1 (`v65536`) uses Team Ninja's KTGL on NVN, KTSL audio and Nintendo SDK 10.4.1. The host loads `main`, `subsdk0` (NintendoSDK_movie) and `sdk`. The game requests a 3.06 GiB heap, sets the window origin to upper left and selects zero for near depth. Its shipped present interval is 1.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 11 reports of 4 or 5 stars from 8 device models** (Adreno 725, Adreno 740, Adreno 840, Mali-G720 MC7, Adreno 618, Adreno 735 and others), app 1.8.0 to 2.1.2. The longest run is of 83 minutes. The last 8: #3503, #3580, #4321, #4911, #6899, #7188, #7282, #7835.
- It runs, with 1 to 3 stars: 1 report.
- **Problems: 1 report**: 1 that it closed or got stuck. 1 device model sent only problems.

## Mac verification

The development host built all 1,179 shader stages with Xcode 27.2 and ran the opening movie, title menu and the Day 1 rooftop tutorial on an Apple M6 Mac mini running macOS 27.2.1. The run logged no crashes, shader errors or audio underruns.

Use Return (Plus) at the title screen, then choose **New Game** with J (A). Confirm Normal, a costume and the brightness setting. To skip the Hayabusa Village cutscene, press Return and choose **Skip Movie**.

## Frame rate

Standing on the Day 1 rooftop before the glide, the game submitted 598 frames in 10 seconds at 1280 × 720, or 59.8 fps. Game frame time was 16.76 ms at the median and 17.68 ms at the 95th percentile. The display link scheduled 597 presents in that window. macOS did not return actual on-screen timestamps for that sample.

## Found on this game

- [Team Ninja's indexed databin archives](../../../peanuts-docs/reference/shaders.md#team-ninjas-indexed-databin-archives). The splitter found 1,179 distinct shader stages, including 873 in `main` and 306 in `databin/databin`.
- AudioOut played samples come from the host output. Before the shared fix (here too: `GetAudioOutPlayedSampleCount` in `dm/host/hle_audio.c`), the opening movie crashed at `sdk+0x568f4` when `GetAudioOutPlayedSampleCount` dereferenced a missing service session.

## Open

- The base release, combat and later stages await validation.
- Final Mac and iOS builds and iPhone testing were skipped.
