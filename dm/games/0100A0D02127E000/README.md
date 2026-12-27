# Monument Valley (`0100A0D02127E000`)

> **3decker-NX:** profile from [seedds/nxnative](https://github.com/seedds/nxnative/tree/main/dm/games/0100A0D02127E000) (b69bc8a6, by seedds; MIT), not yet tested in 3decker-NX (sin probar). **It has never run on Android, in any app:** the runs below are its author's, on a Mac: the first puzzle, 60 fps.
>
> - Only the base game 1.0.643 (`v0`) is accepted, with no update.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.
> - The alias region is 5.375 GiB here instead of 4.375 (`game.tsv` says why). It is address space, not memory.

Switch base build 1.0.643 (`v0`), Nintendo SDK 18.3.2, Unity 2022.3.53f1 IL2CPP with FMOD, NVN.

## What it needs

- The [profile](game.tsv) loads `main`, `subsdk0` (NintendoSDK_movie) and `sdk`. The NPDM declares 16 MB of system resource. With the existing SDK address-region rules, the compact Mac check boot reserved 3.14 GB for `StandardAllocator` and reached alias +4.07 GB in 15 seconds, within the 4.375 GB alias region.
- The standard Unity shader split found 929 stages under `Data/` and 11 in `main`. All 940 built with Xcode 27.2. The game sets NVN depth to near = 0, which the profile also uses for pipeline prebuild.

## Mac validation

Run `scripts/build_ipa_from_nsp.py <NSP folder> -k <prod.keys> --platform mac`, then run the command it prints with `DM_METAL_HUD=1`. A fresh save opens on the first puzzle. The tutorial shows left stick to move the cursor and A to walk.

On an Apple M6 Mac mini running macOS 27.2.1, a 73-second development run reached the first puzzle and rendered it at 1920×1080 and about 60 fps. Host resident memory stayed near 1 GB. The log showed no `[RED]` lines or missing shaders, and the host exited cleanly.

The run with an empty pipeline archive built its bases during startup and logged 781 underruns in the first 2,000 audio callbacks, followed by zero in the next 12,000. The audio dump contained the game's PCM after the initial silence. A 19-second warm restart with the populated archive reached the same puzzle and logged zero underruns in its first 2,000 callbacks.

## Open

- Puzzle interactions and later chapters were outside the smoke test. The final Mac and iOS builds and iOS device testing were skipped.
