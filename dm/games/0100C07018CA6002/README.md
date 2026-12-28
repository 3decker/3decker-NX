# Baten Kaitos Origins (`0100C07018CA6002`)

> **3decker-NX:** profile from [seedds/nxnative](https://github.com/seedds/nxnative/tree/main/dm/games/0100C07018CA6002) (a0775e1c, by seedds; MIT), not yet tested in 3decker-NX (sin probar). **It has never run on Android, in any app:** the runs below are its author's, on a Mac: what this page says below.
>
> - Only the update 1.0.3 (`v196608`) is accepted.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.
> - The alias region is 5.375 GiB here instead of 4.375 (`game.tsv` says why). It is address space, not memory.
> - `program_of 0100C07018CA6000` left out: how the Mac packs a collection in one app: here each program has its own profile and pack.
> - It is part of a collection: start it from the collection's first screen, or from its own card.

Program 2 of [Baten Kaitos I & II HD Remaster](../0100C07018CA6000/README.md), update 1.0.3. Its RomFS holds the Baten Kaitos II assets and its own Unity shader variants.

With the 1 GiB application pool, the Mac address-region check reached alias +2.22 GiB in the first 15 seconds of `nnMain`. The Mac run reached the first room and moved Sagi after the intro and name entry. See the collection note for the shared settings and build command.
