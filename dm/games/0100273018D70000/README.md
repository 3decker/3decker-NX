# PAW Patrol World

> **3decker-NX:** profile from [davdxpx/peanuts-kits](https://github.com/davdxpx/peanuts-kits/tree/dev/kits/0100273018D70000) (be2d595f, by Filip722; GPL-3.0-only). **Players report it working in this app; we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). The runs below are its author's, on Peanuts Native: AYN Thor (Snapdragon 8 Gen 2), Turnip 27.0.0-R2: the first missions, 30 fps.
>
> - Only the update 1.0.2 (`v131072`) is accepted.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 1 report of 4 or 5 stars from 1 device model** (Adreno 650), app 1.8.3. The longest run is of 7 minutes. #2076.
- No report of a problem.

## Status

Android Prepare translated all 7,604 NVN shaders found by the desktop scanner. The full split took 8.189 s and the targeted split took 2.340 s. Both produced all five tables byte for byte with zero errors. The targeted pass used the Unreal shader archives and skipped the raw RomFS scan.

The update contains the Polish game text catalogue and the `Dialogues_POL.bank` dialogue bank. The local package includes the Aqua Pups, Halloween, The Mighty Movie, Rescue Knights, and Ultimate Rescue costume packs. Each has a RomFS payload. All five appeared in the wardrobe. Chase wore the Aqua Pups outfit in gameplay.

## Tested on

AYN Thor, Android 13, Turnip 27.0.0-R2. From a new save in Polish, Chase cleared the crowd and towed the truck, then Rubble cleared the bridge. Free roam continued through sunset. Ryder briefly appeared as a silhouette during the first cold intro.

The default is 30 fps. At 60 fps Unreal changes `rhi.SyncInterval` from two refreshes to one on the game and render threads. A ten-second walk reached the same first obstacle at either rate. The bridge can drop to the low 40s. Median GPU time there was about 24 ms docked at 30 fps. In handheld mode it was 22–23 ms at 30 and 17–18 ms at 60. Both runs presented at 1920x1080.

## Builds

- 1.0.2 (`v131072`), `main` `54c42c73890100f18b7b65fefd84d833`. This is the package build. Unreal Engine 4, FMOD, Nintendo SDK 15.3.0, 64-bit NVN. The NPDM declares a 39-bit guest address space and 32 MiB of system resource memory. On Thor, `main+0xa1cd28` requested 62 GiB starting 64 MiB into the 64 GiB alias region.

## Open

System driver, later missions and individual voice playback remain unchecked.
