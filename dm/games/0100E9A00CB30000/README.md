# DYNASTY WARRIORS 8: Xtreme Legends Definitive Edition (`0100E9A00CB30000`)

> **3decker-NX:** profile from [quinaaa/quinaport-android](https://github.com/quinaaa/quinaport-android/tree/main/dm/games/0100E9A00CB30000) (d329ce75, by Quina; GPL-3.0-or-later), not yet tested in 3decker-NX (sin probar). The runs below are its author's, on QuinaPort: an app for this game, out since 2026-12-29, with settings for Snapdragon 6, 7 and 8 and Mali G615 to G720 phones. Its notes give no frame rate.
>
> - Only the base game 1.0.0 (`v0`) is accepted, with no update.
> - Added here (`option DM_VK_DENORM_CMP`): its characters stood in one pose on PanVK and Snapdragon drivers, which compile the long form of a compare wrongly (QuinaPort's notes; vka_denormcmp.h, README.md).
> - Added here (`recommend any`): on for every phone: the result is the same for every value (README.md).
> - It makes a few shaders when it starts: the app saves them the first time and then finishes preparing.

The profile came with no notes of its own. What its files and the code of its author's app say:

## Builds

| Version | main | sdk | subsdk0 (GLSLC) | subsdk1 (movies) |
|---|---|---|---|---|
| `v0` (1.0.0) | `0d63b368b4161cacae0addd6d9468fad` | `a3f254ab1550639946429123cb910126` | `be386e8fffc27ba034d83a72d29505a1` | `68bce9835251c108676398be07480f6d` |

The main is the one two public lists of build IDs give for the base game. They know no update.

## Shaders

890 shaders: 841 in 72 entries of `LINKDATA.BIN` (6.45 GB, 16,147 entries, read through `LINKDATA.IDX`), 42 GLSLC outputs in `main`, and 7 that Koei Tecmo's engine compiles when it
starts. Those 7 are in no file of the game: the app saves them on the phone, as for [DRAGON QUEST BUILDERS 2](../010042000A986000/README.md), the same engine and SDK generation.

## Characters in one pose

QuinaPort found every character standing in one pose on Mesa's PanVK (Mali-G615) and on Snapdragon drivers. `DM_VK_DENORM_CMP` is on: [A compare of a flushed value that drivers get wrong](../../../peanuts-docs/reference/shaders.md#a-compare-of-a-flushed-value-that-drivers-get-wrong).

## Not brought

QuinaPort's own resolution, camera, filter and cheat code is not here. Its author says that two players on one device are barely tested.
