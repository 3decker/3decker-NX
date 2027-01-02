# There Is No Game: Wrong Dimension (`0100009013566000`)

> **3decker-NX:** profile from [seedds/nxnative](https://github.com/seedds/nxnative/tree/main/dm/games/0100009013566000) (b69bc8a6, by seedds; MIT). **Players report it working in this app; we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). **Its author never ran it on Android:** the runs below are its author's, on a Mac: the opening.
>
> - Only the update 1.0.4 (`v262144`) is accepted.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.
> - The alias region is 5.375 GiB here instead of 4.375 (`game.tsv` says why). It is address space, not memory.

Switch update 1.0.4 (`v262144`) over the base game. Unity 2019.4.17f1 IL2CPP, FMOD, Nintendo SDK 10.4.1 and NVN 53.313. The [profile](game.tsv) loads `main`, NintendoSDK_movie (`subsdk0`) and `sdk`. It uses the shared rewriter and the game's own frame limit.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 1 report of 4 or 5 stars from 1 device model** (Adreno 740), app 2.1.2. The longest run is of 13 minutes. #7243.
- No report of a problem.

## Profile

The language screen accepts a tap on the flag in handheld mode. In docked mode the stick moves a pointer and the same tap has no effect. The profile starts in handheld mode so Mac clicks reach the game directly. The iPhone layout defaults to Tap to keep the puzzles clear of virtual gamepad controls.

The NPDM requests 16 MiB of system resources. Unity reserved 3.14 GiB through the SDK's StandardAllocator. The address regions reached +3.27 GiB in the first 15 seconds of `nnMain`, within the 4.375 GiB alias budget.

All 3,612 Mac shaders compiled, 3,601 from `Data` and 11 from `main`. Unity sets the NVN near plane to zero, so `depth_mode zero` matches the offline pipelines to the game.

## Mac check

From a fresh save, click the US flag, **Do not touch to start**, **No Game Here** and the picture marked **1**. The equivalent input is `DM_KEYS="f430:T0.44x0.32~f9,f1560:T0.5x0.76~f8,f1890:T0.335x0.91~f7,f2220:T0.33x0.32~f8"`.

In Chapter 1, dragging the right-hand cord down opened the curtain to reveal the four screws in **Mise en abyme**. The game wrote `Global` and `Global_backup`. The 105-second run exited cleanly with no `[RED]` lines, unimplemented calls or reported audio underruns. Later puzzles and iOS remain untested.

On an Apple M4 Pro running macOS 27.3.1, the windowed development host used `DM_OPMODE=0` to select the profile's handheld mode, with audio on, `DM_WINDOW_TOP=spaces` and the Metal HUD off. At 1280×720 the seven 300-frame samples ending at frames 4200–6000 measured 59.8–60.0 fps at the curtain, including the pull. Median frame times were 16.66–16.67 ms. The display held 163 of those 2,100 frames longer than expected (25 ms at the 99th percentile) and discarded none.
