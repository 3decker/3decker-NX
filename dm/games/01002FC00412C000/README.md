# Little Nightmares (`01002FC00412C000`)

> **3decker-NX:** profile from [seedds/nxnative](https://github.com/seedds/nxnative/tree/main/dm/games/01002FC00412C000) (603eeb0f, by seedds; MIT). **Players report it working in this app; we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). **Its author never ran it on Android:** the runs below are its author's, on a Mac: Six's opening room.
>
> - Only the update 1.0.4 (`v262144`) is accepted.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.

Switch update 1.0.4 (`v262144`) uses Unreal Engine 4 and NVN from Nintendo SDK 3.5.1. The [profile](game.tsv) loads `main`, the Nintendo movie module (`subsdk0`) and `sdk` through the standard rewriter.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 10 reports of 4 or 5 stars from 8 device models** (Adreno 720, Mali-G615 MC6, Adreno 644, Adreno 740, Adreno 830, Adreno 840 and others), app 1.8.3 to 2.1.0. The longest run is of 30 minutes. The last 8: #1718, #1719, #2072, #2196, #2749, #5229, #5661, #6235.
- It runs, with 1 to 3 stars: 2 reports.
- **Problems: 3 reports**: 1 that it closed or got stuck, 2 of wrong graphics. 2 device models sent only problems.

## Profile

- The NPDM declares zero system resource. The game requested a 3.14 GiB heap within the 3.25 GiB region.
- The renderer selects zero-to-one depth. The profile matches that mode for pipeline prebuild.
- The two add-on indexes in the tested NSP folder are license-only DLCs.
- The existing Unreal pak reader finds 12,286 unique inline NVN stages in the version 4 `Atlas/Content/Paks/Atlas-Switch.pak`. The pak contains zlib-compressed and stored entries.

## Found on this game

- [Audio startup abort when the game reuses the renderer event's storage](../../../peanuts-docs/reference/audio.md#the-renderer-event-belongs-to-the-renderer-not-the-game).
- [Lighter and lantern shadows when a clear reaches only one cube face](../../../peanuts-docs/reference/rendering.md#clears-of-layered-render-targets-in-a-pass-that-is-not-layered).

## Running on the Mac

Run the [NSP build script](https://github.com/seedds/nxnative/blob/main/scripts/build_ipa_from_nsp.py) with `--platform mac`, then run the command it prints. Press A through the title and first-run brightness screens, choose New Game, then start Six's story. On the Mac keyboard, press J for A and use W/A/S/D for the left stick. A toggles the lighter during play. Set `DM_METAL_HUD=1` to show the performance HUD.

## Mac verification

The development build compiled all 12,286 stages with Xcode 27.2 (27B52). On an Apple M6 Mac mini running macOS 27.2.1 (26B131), the game booted from a fresh save through the startup movie and into Six's opening room in The Prison. Six moved out of the suitcase and lit the lighter. The wall, pipes and floor picked up the light. The audio renderer produced non-silent output, and the host reported add-on indexes 1 and 2. The run showed no crashes, missing shaders or pipeline errors.

With Six standing beside the suitcase and the lighter lit, five seconds averaged **59.7 on-screen FPS** at the game's native present interval. The 1280×720 image was presented in a 2560×1440 drawable. Median and 95th-percentile display intervals were 16.67 ms and 25.00 ms, with zero discarded presents in the sample. Cold startup compiled pipelines on demand and included a 2.29 s frame. The logs, timings and screenshots are in `<NSP folder>/01002FC00412C000-work/run/boot-smoke/`.

The standalone base version, later chapters and the Kid's story remain untested. Final Mac and iOS packages were skipped.
