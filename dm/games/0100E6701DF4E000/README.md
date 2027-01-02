# Ravenswatch

> **3decker-NX:** profile from [davdxpx/peanuts-kits's open pull request #422](https://github.com/davdxpx/peanuts-kits/pull/422) (e017de0b, by Dooode; GPL-3.0-only). **Players report it working in this app; we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). The runs below are its author's, on Peanuts Native: AYN Thor Max (Snapdragon 8 Gen 2), Turnip: 31 minutes, 30 fps.
>
> - Only the update 1.20.0 (`v1310720`) is accepted.
> - Offline only.

Update 1.20.0 (`v1310720`) of the Switch release. The studio's own engine, SDK 21.4.2, NVN, sound by FMOD. `subsdk0` is the movie module, `nro/` holds the Epic Online Services SDK.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 1 report of 4 or 5 stars from 1 device model** (Adreno 618), app 2.0.8. The longest run is of 26 minutes. #5925.
- No report of a problem.

## Status

Built on the device and played for 31 minutes in one go on an AYN Thor, at the game's own 30 fps. No fault was seen.

## Tested on

| Device | App | Driver | What was run |
|---|---|---|---|
| AYN Thor Max, Snapdragon 8 Gen 2, 16 GB, Android 13 | 0.2.3 | Turnip 27.0.0-R2 | Built in 33 s. 4 minutes of play at the game's own 30 fps (median 29.9), with the app's frame generation on |
| The same | 0.2.3 | Turnip 27.0.0-R2 | Built in 25 s, with DLC. 31 minutes in one go: 29.9 fps on average, the slowest 1 % at 26, 8 stutters, 5 saves, no crash. The app's frame generation was on |

## Builds

| Version | Display | `main` | `subsdk0` | `sdk` |
|---|---|---|---|---|
| `v1310720` | 1.20.0 | `eb9abecbd6a348b5cc73bd60f512ad3d` | `070207ee2e345e1d67a6dcb30aacd4d9` | `a54aeb48bc09ad696a3eca7e7da37105` |

The base game without the update was not tried and has no `build` row.

## DLC

The kit limits no DLC and names none. The app takes in every DLC the player has dumped and chosen on the game's page, and the game sees it as on the console. For a game that is a `.nup` already, that means **Import again** with the DLC. A build with Romeo and Juliet (`0100E6701DF4F005`) was made on a computer: the DLC is in it as add-on 5, and the kit needed no change. A build with ten DLC files was made on the device and used for the 31-minute run: the app gave all ten to the game, and the extra characters could be chosen.

## Shaders

119 GLSLC files with the ending `.zkz`, each with one shader: 107 pixel and 12 vertex. The game's own list, `UsedRscList.ot`, names the same 119 files.

## Memory

`sys_resource` and `address_space` are what the NPDM declares. `mem_used` is computed: `main` asks once for a heap of the application pool less the used memory and stops when it does not get it, and the rewritten modules take 70 MB, more than the default of 64 MB. With 74 MB the heap is 3210 MB, which the 3328 MB heap region of `mem_reserve` holds. `mem_alias` is the usual value. In the first run the heap was 3.13 GB as computed, and the app used up to 2,484 MiB. In the 31-minute run it rose slowly to 2,575 MiB.

## Open

- A run without frame generation, and a run on the device's own driver.
- The log has `[RED] NVN unimplemented function called: nvnBlendStateSetAdvancedNormalizedDst` in every frame, always with the value 1. No wrong picture was seen; effects were not compared with a console.
- The DLC was only seen in the choice of characters, not checked one by one. The shader tables come from the game with its update; a DLC that brings shaders of its own would need them added.
- `smoke.tsv` is not written yet.
- Online play is out of scope.
