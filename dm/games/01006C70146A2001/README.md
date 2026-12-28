# Child of Light Ultimate Edition (`01006C70146A2001`)

> **3decker-NX:** profile from [seedds/nxnative](https://github.com/seedds/nxnative/tree/main/dm/games/01006C70146A2001) (10982ca0, by seedds; MIT), not yet tested in 3decker-NX (sin probar). **It has never run on Android, in any app:** the runs below are its author's, on a Mac: what this page says below.
>
> - Only the base game 1.0 (`v0`) is accepted, with no update.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.
> - `program_of 01006C70146A2000` left out: how the Mac packs a collection in one app: here each program has its own profile and pack.
> - It is part of a collection: start it from the collection's first screen, or from its own card.

Program 1 of the [collection](../01006C70146A2000/README.md), Switch 1.0 (`v0`), SDK 5.4.0. The opening uses Bink movies. No imports require NintendoSDK_movie, so the host loads only `main` and `sdk`.

The game requests a 3.14 GiB heap. A 1.25 GiB alias region leaves 3.25 GiB for the heap in the 5 GiB reservation. The [UbiArt reader](https://github.com/seedds/nxnative/blob/main/docs/reference/shaders.md#glslc-outputs-in-ubiart-ipk-archives) finds 6,305 shaders in `bundle_nn.ipk`. Seven more come from `main`.

## Mac check

Confirm the extra content notice, start a new game on Casual and let the opening movie play. Aurora reached the first forest with the health and magic HUD visible. The [collection test](../01006C70146A2000/README.md#mac-checks) measured 59.8 FPS there (frames 10,801–11,100, 16.78 ms p95). No audio underruns were logged.
