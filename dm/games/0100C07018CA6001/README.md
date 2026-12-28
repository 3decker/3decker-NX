# Baten Kaitos: Eternal Wings and the Lost Ocean (`0100C07018CA6001`)

> **3decker-NX:** profile from [seedds/nxnative](https://github.com/seedds/nxnative/tree/main/dm/games/0100C07018CA6001) (a0775e1c, by seedds; MIT), not yet tested in 3decker-NX (sin probar). **It has never run on Android, in any app:** the runs below are its author's, on a Mac: what this page says below.
>
> - Only the update 1.0.3 (`v196608`) is accepted.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.
> - The alias region is 5.375 GiB here instead of 4.375 (`game.tsv` says why). It is address space, not memory.
> - `program_of 0100C07018CA6000` left out: how the Mac packs a collection in one app: here each program has its own profile and pack.
> - It is part of a collection: start it from the collection's first screen, or from its own card.

Program 1 of [Baten Kaitos I & II HD Remaster](../0100C07018CA6000/README.md), update 1.0.3. Its RomFS holds the Baten Kaitos I assets and its own Unity shader variants.

With the `1 GiB` `stdalloc_cap` and `0xCD500000` application pool under `DM_ALIAS_SIZE=0x118000000` (with Horizon pool enforcement active), the Mac run reached alias `+2.27 GiB` and `1.25 GiB` mapped at frame `1500` (the earlier `app_pool 0x40000000` failed under pool enforcement at `0.92 GiB`). Earlier Mac playthrough reached Kalas's conversation with Larikush in the first room after the intro and name entry. See the collection note for the shared settings and build command.
