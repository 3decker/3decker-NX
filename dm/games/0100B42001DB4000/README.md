# ACA NEOGEO THE KING OF FIGHTERS '98 (`0100B42001DB4000`)

> **3decker-NX:** profile from [seedds/nxnative](https://github.com/seedds/nxnative/tree/main/dm/games/0100B42001DB4000) (314d692b, by seedds; MIT). **Players report it working in this app; we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). **Its author never ran it on Android:** the runs below are its author's, on a Mac: what this page says below.
>
> - Only the update 1.0.2 (`v131072`) is accepted.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.
> - It makes shaders when it starts: Prepare opens it once by itself to finish.

Update 1.0.2 over the base game (`v131072`), Nintendo SDK 9.3.1. HAMSTER’s ACA NEOGEO emulator uses NVN on Switch.

The [profile](game.tsv) records the module build IDs and checks for `c1.bin` in RomFS. The packer captures one vertex shader and one pixel shader compiled through `subsdk0` and builds their Metal libraries. [Runtime shader capture](../../../peanuts-docs/reference/shaders.md#built-in-shaders-compiled-with-the-games-own-glslc)

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 1 report of 4 or 5 stars from 1 device model** (Adreno 650), app 2.0.8. The longest run is of 1 minute. #5985.
- No report of a problem.

## Mac gameplay

Kyo faced Kensou on the forest stage. The player scored 300 and the round clock reached 37. Tested in the Mac host’s windowless mode with a fresh save folder and the user selector dismissed.

Use the shared instructions to start a one-player game. [Arcade controls](../0100EBE002B3E000/README.md#arcade-controls)

## iOS and remaining validation

The unsigned `AcaNeogeoTheKingOfFighters98.ipa` contains the matching game modules, RomFS and iOS Metal shader library. Later opponents, two-player play, save reload and gameplay on an iPhone remain unverified.
