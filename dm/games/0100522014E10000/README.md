# Islanders (`0100522014E10000`)

> **3decker-NX:** profile from [seedds/nxnative](https://github.com/seedds/nxnative/tree/main/dm/games/0100522014E10000) (b69bc8a6, by seedds; MIT), not yet tested in 3decker-NX (sin probar). **It has never run on Android, in any app:** the runs below are its author's, on a Mac: the first seconds of play.
>
> - Only the update 1.0.1 (`v65536`) is accepted.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.
> - The alias region is 5.375 GiB here instead of 4.375 (`game.tsv` says why). It is address space, not memory.

The [profile](game.tsv) registers update 1.0.1 (`v65536`) over the base game. It uses Unity 2019.4.21f1 IL2CPP, FMOD, Nintendo SDK 10.4.1 and NVN. The movie library is `subsdk0`.

## Memory and graphics

The shared SDK rewriter matched the address-region node area and alignment rules. Reservations reached 3.27 GiB of the 4.375 GiB alias region in the first 15 seconds of `nnMain`. NVN initialization sets near-zero depth, so the profile selects the same mode for pipeline prebuild. All 4,234 Mac shaders compiled. The prewarm list covers boot and the opening island with 29 render and 5 compute pipelines.

## Mac tutorial

With a fresh save, the game opens on the island. Move the left stick until the prompt changes, then rotate with ZL or ZR. The Mac test verified panning, the change to the rotation prompt and rotation with ZR. The run exited cleanly after 62 seconds with no `[RED]` lines or reported audio underruns.

On an Apple M4 Pro running macOS 27.2.1, the 1920 × 1080 tutorial averaged **58.8 displayed FPS** at the game's own pacing with audio and the Metal HUD on. The sample covers seconds 10–60, including camera movement, under heavy background load. The median game frame took 16.67 ms and the 95th percentile took 21.72 ms.

Building placement, later islands, save reload, the standalone base game and iOS remain unverified. Final Mac app and IPA builds were skipped.
