# Deathsmiles I (`01009120119B4001`)

> **3decker-NX:** profile from [BalkrishanSingh's fork of seedds/nxnative](https://github.com/seedds/nxnative/tree/7c03533d/dm/games/01009120119B4001) (7c03533d, by BalkrishanSingh; MIT), not yet tested in 3decker-NX (sin probar). **It has never run on Android, in any app:** the runs below are its author's, on a Mac: what this page says below.
>
> - Only the update 1.0.5 (`v327680`) is accepted.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.
> - `program_of 01009120119B4000` left out: how the Mac packs a collection in one app: here each program has its own profile and pack.
> - It is part of a collection: start it from the collection's first screen, or from its own card.

Program 1 of [Deathsmiles I・II](../01009120119B4000/README.md), update 1.0.5 (`v327680`). Its RomFS holds the Deathsmiles I assets (1.84 GB, including 10 `.nro` modules).

Tested directly on an Apple M1 Mac with `DM_PRESENT_LINK=0`, `DM_FRAMEGEN=0`, `DM_PRESENT_SNAP=0`, and audio enabled. All 168/168 Mac shader libraries built with zero failures, and the game boots to the Deathsmiles title screen and system-data prompt cleanly with zero `[RED]` lines and `depth_mode gl` (`near=-w`). Frame pacing at the title screen was p50 16.67 ms (GPU p50 1.35 ms). Startup with screenshot capture active logged 40 transient audio underruns (100.2 ms zero-padded over 2,000 callbacks); normal play without PNG dumps is untested. See the collection note for shared settings.
