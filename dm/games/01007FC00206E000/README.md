# The LEGO NINJAGO Movie Video Game (`01007FC00206E000`)

> **3decker-NX:** profile from [seedds/nxnative](https://github.com/seedds/nxnative/tree/main/dm/games/01007FC00206E000) (69b12c21, by seedds; MIT). **Players' reports are mixed (1 that it works, 1 of problems); we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). **Its author never ran it on Android:** the runs below are its author's, on a Mac: the dojo tutorial, 60 fps.
>
> - Only the update 1.0.2 (`v131072`) is accepted.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.

Switch update 1.0.2 (`v131072`) uses Traveller's Tales' engine, Nintendo SDK 1.3.1 and NVN. The [profile](game.tsv) loads `main`, `sdk`, and the NVN, GLSLC, `nn::sf`, libcurl and movie modules. The 3.14 GiB boot heap fits in the 3.25 GiB region. The game selects NVN near depth zero.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 1 report of 4 or 5 stars from 1 device model** (Adreno 740), app 2.1.4. The longest run is of 2 minutes. #8023.
- **Problems: 1 report**: 1 that it closed or got stuck. 1 device model sent only problems.

## Mac verification

The Mac development build compiled all 7,716 stages with Xcode 27.2 (27B52), with zero unresolved binding slots. On an Apple M6 Mac mini running macOS 27.2.1 (26B131), the game booted, committed Slot 1, and reached the playable dojo tutorial, **The Art of the Striking Rabbit**. The run reported no missing shaders and shut down cleanly.

Press **Plus** at the title, confirm the safe zone, then choose **New Game**, an empty save slot, and **Yes**. Acknowledge the autosave notice to start the opening. On the Mac keyboard, Return is **Plus** and J is **A**.

SDK 1 asks for `nvnDeviceWaitForError` twice at boot and continues with the host's existing null response, as in [Rayman Legends](../01005FF002E2A000/README.md#rendering). Stereo audio runs with the existing service renderer, which leaves a requested voice biquad filter unapplied. See [AudioRenderer service rendering](https://github.com/seedds/nxnative/blob/main/docs/reference/audio.md#sdk-1-the-renderer-is-the-audrenu-service).

## Frame rate

The game requests two display ticks per frame. In both 1.0.0 and 1.0.2, `NuFrameEnd` measures elapsed time and `GameFramework::Process` uses it to advance the simulation. The [profile](game.tsv) selects the shared [display pacing mode](https://github.com/seedds/nxnative/blob/main/docs/reference/frame-rate.md#a-present-interval-that-is-the-games-only-limit-in-display-mode) at 60 fps. It applies across builds and the launcher can still select 30 fps.

On the M6 Mac mini at 1920 × 1080, both 20-second samples were taken standing in the dojo in 1.0.2. Host frame rate went from **29.9 fps** with stock pacing to **61.1 fps** with the 60 fps target. Median host frame time fell from 33.33 to 16.64 ms and the 95th percentile from 33.66 to 19.39 ms. Metal reported 61.0 displayed fps and a 16.67 ms median interval at the 60 fps target. The stock sample had no usable presentation timestamps.

At the 60 fps target, the unpaused framework clock advanced 20.86 seconds in 20.82 seconds of wall time. The test reached the same tutorial with the HUD and audio running.

## Found on this game

- [TT Games CC4 layout -12 shader archives](https://github.com/seedds/nxnative/blob/main/docs/reference/packing.md#tt-games-cc4-layout--12-shader-archives-are-unreadable).

## Open

- The base-only build, later gameplay, local co-op and iOS are untested. Final Mac and iOS builds were skipped.
