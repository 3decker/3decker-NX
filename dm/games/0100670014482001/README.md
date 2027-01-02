# Assassin’s Creed Brotherhood (`0100670014482001`)

> **3decker-NX:** profile from [seedds/nxnative](https://github.com/seedds/nxnative/tree/main/dm/games/0100670014482001) (4a1d3756, by seedds; MIT), not yet tested in 3decker-NX (sin probar). **It has never run on Android, in any app:** the runs below are its author's, on a Mac: what this page says below.
>
> - Only the update 1.3 (`v196608`) is accepted.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.
> - `program_of 0100670014482000` left out: how the Mac packs a collection in one app: here each program has its own profile and pack.
> - It needs the game data the store delivers as an add-on (Brotherhood).
> - Its profile turns `DM_VK_TBUF_ALIGN` on: the game's culling pass writes what is in view into texel buffers that do not start on a 64-byte boundary, and left unbound the scene is culled. Found by ddagent on Assassin's Creed II 1.3 (peanuts-native 34e0d091b, where it then played for 30 minutes on an Adreno 740). A driver that allows no such offset (Qualcomm's own, and maybe Mali's) still needs that author's second change, which is not here (#2035): use Turnip.
>
> **2027-01-01:** the option above is not enough in [Assassin's Creed II](../0100670014482000/README.md) (report #8316). This program's `main` holds six compute shaders of the same kind (`shader_map.tsv` of Peanuts Native's pull request #2041), which our split left out too and now reads. A pack made before 2.1.9 must be prepared again to have them (`remake_before`); nobody has reported this program's picture.

Program 1 of [Assassin’s Creed The Ezio Collection](../0100670014482000/README.md), update 1.3. Its own RomFS has the update forge under `ACB_PATCH/`. The campaign assets are in add-on `0100670014483001`, which the supplied dump lacked. The executable was extracted, surveyed and rewritten. Gameplay and FPS remain unverified.

The profile keeps the original present interval pending a gameplay timing check with the Brotherhood add-on.
