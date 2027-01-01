# NINJA GAIDEN Σ (`0100E2F014F46000`)

> **3decker-NX:** profile from [seedds/nxnative](https://github.com/seedds/nxnative/tree/main/dm/games/0100E2F014F46000) (b9191435, by seedds; MIT). **Players' reports are mixed (1 that it works, 1 of problems); we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). **Its author never ran it on Android:** the runs below are its author's, on a Mac: the first chapter's mountain path, 60 fps.
>
> - Only the update 1.0.4 (`v262144`) is accepted.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.

Update 1.0.4 (`v262144`), Nintendo SDK 10.9.0, Team Ninja's KTGL on NVN and KTSL audio. The host loads `main`, `subsdk0` (NintendoSDK_movie) and `sdk`. The game requests a 3.14 GiB heap, sets upper-left window origin and selects zero for near depth. Its shipped present interval is 1.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 1 report of 4 or 5 stars from 1 device model** (Adreno 740), app 2.0.5. The longest run is of 12 minutes. #4867.
- **Problems: 1 report**: 1 of wrong graphics. 1 device model sent only problems.

## Mac verification

The development build compiled all 1,296 distinct shader stages. On the Apple M6 Mac mini with macOS 27.2.1 and Xcode 27.2, the intro played, the title and difficulty menus drew, and Normal mode reached the opening mountain path in Chapter 1. Both the game renderer and the movie opened CoreAudio outputs.

At the title screen, press J (A) to proceed. Use A to select New Game and confirm Normal. Chapter 1 starts after the opening movie.

## Frame rate

The Chapter 1 opening at 1280 × 720 averaged 60.0 presented fps over a 10-second window on the M6 Mac mini. The host recorded 600 displayed frames, with median and 95th-percentile on-screen intervals of 16.67 ms. The game used its own interval of one refresh per frame. No shader errors or crashes occurred during the run.

## Found on this game

- [Team Ninja's indexed databin archives](../../../peanuts-docs/reference/shaders.md#team-ninjas-indexed-databin-archives)
- [AudioOut played samples come from the host output](https://github.com/seedds/nxnative/blob/main/docs/reference/audio.md#audioout-played-samples-come-from-the-host-output)

## Open

- The base release alone, later chapters and extended play await validation.
- Final Mac and iOS builds and iPhone testing were skipped.
