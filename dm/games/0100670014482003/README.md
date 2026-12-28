# Assassin’s Creed Revelations — The Lost Archive (`0100670014482003`)

> **3decker-NX:** profile from [seedds/nxnative](https://github.com/seedds/nxnative/tree/main/dm/games/0100670014482003) (da369ef9, by seedds; MIT), not yet tested in 3decker-NX (sin probar). **It has never run on Android, in any app:** the runs below are its author's, on a Mac: what this page says below.
>
> - Only the update 1.3 (`v196608`) is accepted.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.
> - `program_of 0100670014482000` left out: how the Mac packs a collection in one app: here each program has its own profile and pack.
> - It needs the game data the store delivers as an add-on (Revelations).

Program 3 of [Assassin’s Creed The Ezio Collection](../0100670014482000/README.md), update 1.3. Its own RomFS has a placeholder under `ACR/penrose/`. The Revelations add-on `0100670014483002` supplies the expansion’s assets. The shader split found 32,595 distinct keys with the supplied packages.

The combined Mac development host mounted the add-on at index 2. Creating a session reached the opening title card. All 224 shaders in the initial test library compiled, and the retest reported no shader misses or pipeline failures through that card.

## Frame rate

On Apple M6, the session menu presented at 29.8 fps at the original interval. With the 60 fps profile default, the menu and the rendered opening island both presented at 59.4 fps over 10-second samples. All 309 shaders in the expanded test library compiled. The island run reported no shader misses or pipeline failures. [Collection frame-rate settings](../0100670014482000/README.md#frame-rate)
