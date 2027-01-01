# WARRIORS OROCHI 4 Ultimate (`010016A00AEC0000`)

> **3decker-NX:** profile from [quinaaa/quinaport-android](https://github.com/quinaaa/quinaport-android/tree/main/dm/games/010016A00AEC0000) (ab8a0534, by Quina; GPL-3.0-or-later), not yet tested in 3decker-NX (sin probar). The runs below are its author's, on QuinaPort: Mali-G615 (Dimensity 7300) at a 360p picture: about 25 to 30 frames a second when the screen is full of enemies. The app is for Snapdragon phones too.
>
> - Only the update 1.0.13 (`v524288`) is accepted.
> - Added here (`option DM_VK_DENORM_CMP`): the same engine as DYNASTY WARRIORS 8, where drivers compile the long form of a compare wrongly (vka_denormcmp.h); QuinaPort has it on for both (README.md).
> - Added here (`recommend any`): on for every phone: the result is the same for every value (README.md).
> - It makes a few shaders when it starts: the app saves them the first time and then finishes preparing. Versions older than 1.0.13 are not accepted.

The profile came with no notes of its own. What its files and the code of its author's app say:

## Builds

| Version | main | sdk | subsdk0 (movies) |
|---|---|---|---|
| `v524288` (1.0.13) | `5c9ccd358be85fc9dc9d3cc637c1d71f` | `fcf93a41b08c5193a1410d262602dc62` | `93ff8252d975adf07230cb86c83301c5` |

The main is the one two public lists of build IDs give for this update. They give the same main for `v458752`, which is not accepted: nobody has said what its other files are.
Older versions are the game before its Ultimate update, with another main.

## Shaders

1,198 shaders: in `LINKDATA.BIN` (585), the `.g1s` files of `PATCH/` (504), the game's own code modules in `module/` (49), 6 that the engine compiles when it starts (the app saves
them on the phone), and 54 of the Ultimate add-on (index 725, `LINKDATA_U.BIN`, read through `LINKDATA_U.IDX`). Without that add-on its shaders are not asked for (`shader_optional.tsv`).

## Notes

- **Code modules:** most of the game's code is in NROs (`Gaia_NA`, `Naga_NA`).
- **Characters in one pose:** seen by QuinaPort in DYNASTY WARRIORS 8, the same engine. `DM_VK_DENORM_CMP` is on: [A compare of a flushed value that drivers get wrong](../../../peanuts-docs/reference/shaders.md#a-compare-of-a-flushed-value-that-drivers-get-wrong).
- **Mali:** QuinaPort saw dark, black ground on a Mali-G615 and mended it in its own graphics layer. That change is not here, so it may show in this app.
- **Not brought:** its own resolution, camera, filter, shadow and cheat code.
