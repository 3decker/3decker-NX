# Dragon's Dogma: Dark Arisen

> **3decker-NX:** profile from [igawa6/peanuts-native's open pull request #1235](https://github.com/igawa6/peanuts-native/pull/1235) (36640a9b, by stiben7; GPL-3.0-or-later). **Players' reports are mixed (8 that it works, 6 of problems); we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). The runs below are its author's, on Peanuts Native: AYN Odin 2 Portal (Snapdragon 8 Gen 2), Turnip T30: 1.0.0 past 16,000 frames and 1.0.1 past 18,000, 60 fps in 1.0.1; the 60 fps option as it ships here was not run.
>
> - Only the update 1.0.1 (`v65536`) is accepted.
> - Version 1.0.0 works too, at the game's own rate. It has only been run with a Turnip driver.

<!-- PEANUTS: a Peanuts Native profile and note (Banana Native has none for this title). -->

Base game `v0` (1.0.0) and update `v65536` (1.0.1), SDK 6.4.0. Capcom's MT Framework on NVN, with a movie player in `subsdk0`. Modules `main`, `subsdk0` and `sdk`; only `main` differs between the versions. The tables were made on 1.0.1.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 8 reports of 4 or 5 stars from 6 device models** (Adreno 650, Adreno 618, Adreno 740, Adreno 750, Adreno 810, Mali-G68), app 2.0.3 to 2.1.2. The longest run is of 68 minutes. #4265, #5456, #5551, #5552, #6030, #6660, #6969, #7201.
- It runs, with 1 to 3 stars: 1 report.
- **Problems: 6 reports**: 1 that it closed or got stuck, 1 that it is slow, 4 that it could not be prepared. 2 device models sent only problems.

## Status

- Plays: 1.0.0 ran past 16,000 frames and 1.0.1 past 6,000, with no `CRASH` and no missing shader (`[vk] pace`, 2026-11-29).
- 1.0.1 runs at 30 or 60 fps (Game > Frame rate, 60 by default): the pace stayed at 60.0 fps over more than 18,000 frames, and both rates work in my play. 1.0.0 keeps the game's own rate (30 in the world).

## Tested on

AYN Odin 2 Portal (Snapdragon 8 Gen 2, 8 GB, Android 13), Mesa Turnip T30 (`26.3.0-T30-1.4.359`, driver ID 18), a 0.1.9 test build. The frame rate runs were made with the same address as a host table row, before it became the profile's `fps_lock` row.

## Builds

| Version | Display | `main` build ID |
|---|---|---|
| `v0` | 1.0.0 | `deb6b520bb1e0352eaae90aac407fe08` |
| `v65536` | 1.0.1 | `2cdb9b9d70010e887bc8eab8ce61b025` |

## Shaders

31,902 shaders (15,951 vertex, 15,951 pixel), all valid for `spirv-val`: the SPK packages in the MT Framework archives (`mtarc_members`, `mtspk_shaders`). About 12 % of the archive entries are Oodle Kraken streams (models, textures, sound), which the reader reports as unreadable. A reader that skips them gives the same four tables.

## Frame rate

The game presents every frame at interval 1 and caps itself at 30 fps in the world. The cap is a float at `+0x504C` of the object behind the global `[main+0x24924D8]` in 1.0.1, a place taken from a community 60 FPS cheat for that build. The `fps_lock` row writes the target there only once the field holds a plausible rate (10 to 120). The cheat itself crashed the game at start (`CRASH sig=11 pc=main+0xeeddbc`): it stores from the first frame, while the global does not yet point at the object, and its float lands on the upper half of a pointer. The cheat file is not shipped.

## Open

- The `fps_lock` row as committed was not run on the phone yet.
- The game's speed at 60 against 30 was not timed.
- 1.0.1 was run on 1.0.0's RomFS; 1.0.1's own RomFS was not compared.
- The Qualcomm system driver and DLC are not tested.

## Found on this game

- The first `SetHeapSize` failure with modules above the default used memory: `mem_used` in [dm/games/README.md](https://github.com/igawa6/peanuts-native/blob/36640a9b/dm/games/README.md#keys), as for Hyrule Warriors: Age of Calamity.
