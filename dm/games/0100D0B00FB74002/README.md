# XCOM 2: War of the Chosen (`0100D0B00FB74002`)

> **3decker-NX:** profile from [seedds/nxnative](https://github.com/seedds/nxnative/tree/main/dm/games/0100D0B00FB74002) (db0c6fec, by seedds; MIT), not yet tested in 3decker-NX (sin probar). **It has never run on Android, in any app:** the runs below are its author's, on a Mac: what this page says below.
>
> - Only the update 1.0.1 (`v131072`) is accepted.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.
> - `program_of 0100D0B00FB74000` left out: how the Mac packs a collection in one app: here each program has its own profile and pack.
> - It is part of a collection: start it from the collection's first screen, or from its own card.

> **3DECKER-NX, 2026-12-28:** the switch to the other campaign inside the game asks for the user the program before it handed over, and this app gave none, so it did nothing. The option `DM_POP_OPEN_USERS` (on by default for the two campaigns only, `dm/host/hle_account.c`) gives the preselected user. If the player chose another user in the launcher's own selector, that choice is not what is handed over. Not run on a phone here yet.

Program 2 of [XCOM 2 Collection](../0100D0B00FB74000/README.md). It first ships in the collection's `v131072` update and reports display version 1.0.1. The update supplies all 5,317 files in its 9.8 GiB RomFS.

The offline shader reader matched all 137 keys requested by the initial Mac startup probe. With the compiled library, the Apple M6 rendered the main menu, the autosave notice and the difficulty selection. The collection note has the build, memory and play instructions.
