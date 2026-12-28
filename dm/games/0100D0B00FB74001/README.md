# XCOM 2 (`0100D0B00FB74001`)

> **3decker-NX:** profile from [seedds/nxnative](https://github.com/seedds/nxnative/tree/main/dm/games/0100D0B00FB74001) (db0c6fec, by seedds; MIT), not yet tested in 3decker-NX (sin probar). **It has never run on Android, in any app:** the runs below are its author's, on a Mac: what this page says below.
>
> - Only the update 1.0.3 (`v131072`) is accepted.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.
> - `program_of 0100D0B00FB74000` left out: how the Mac packs a collection in one app: here each program has its own profile and pack.
> - It is part of a collection: start it from the collection's first screen, or from its own card.

> **3DECKER-NX, 2026-12-28:** the switch to the other campaign inside the game asks for the user the program before it handed over, and this app gave none, so it did nothing. The option `DM_POP_OPEN_USERS` (on by default for the two campaigns only, `dm/host/hle_account.c`) gives the preselected user. If the player chose another user in the launcher's own selector, that choice is not what is handed over. Not run on a phone here yet.

Program 1 of [XCOM 2 Collection](../0100D0B00FB74000/README.md). The collection's `v131072` update gives it display version 1.0.3. The updated RomFS has 33,588 files and takes 13.3 GiB.

The initial Mac probe reached frame 300 and the offline shader reader matched all 10 keys captured during startup. With the compiled library, the Apple M6 rendered the opening sequence, the main menu and the campaign setup through the optional narrative content screen. The collection note has the build, memory and play instructions.
