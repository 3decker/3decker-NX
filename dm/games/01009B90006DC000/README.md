# Super Mario Maker 2 (`01009B90006DC000`)

> **3decker-NX:** played in 3decker-NX at 60 fps on a Galaxy Z Fold 6 (Balemuni Apex v2, update 3.0.3): one run of 4 and a half minutes on 2026-12-23, no error. The shader tables come from [NX Pocket](https://github.com/zkkzkk/nx-pocket) (9c80cb793, by zkkzkk), the memory and version rows from [nxnative](https://github.com/seedds/nxnative) (0e1eb3e63, by seedds); both MIT, Copyright (c) 2026 seedds. Runs described below are from those apps on a Mac; players' reports from this app decide when this mark goes.

## Status

- Nintendo EPD's engine (sead / agl / gsys, NintendoWare), Nintendo SDK 7.3.2 (`sdk` build `fcf93a41b08c5193a1410d262602dc62`, as Super Mario Odyssey 1.4.1), NVN 53.311.
- **Tested on:** no device in 3decker-NX.
- **Builds:** 3.0.3 (`v458752`) over the base game. The base game alone is another build and is not registered.
- Not prepared from a dump here: the profile checks, the shader reader's tests on made-up archives and a build of the host passed.
- In nxnative on a Mac: title, Story Mode, its hub and the first job at 60 fps with no missing shader and saves written. Resident memory 2.2 GB (title), 2.6 GB (hub), 3.0 GB (course).

## Shaders

- 10,561 in the tables: 4,112 vertex, 6,439 pixel, 9 compute, 1 geometry (`Block_Proc`, the 2D styles' tiles); 6,375 pairs. BNSH and BAHS in Yaz0, zstd and SARC files.
- 3,920 of them are only in zstd members of seven `Pack/*_Model.pack`, SARCs of zstd files of SARCs with a `.bfsha`. The split reads those with `shader_nested_zstd on` (`shader_split.py` `nested_zstd`); without it the preparation would stop with these missing.
- 1,577 keys are also Captain Toad's and 2,505 Animal Crossing: New Horizons', so the tables' keys are made the way this tree makes them.
- nxnative counts 10,566 with its current reader (3 vertex and 2 pixel shaders and 3 pairs more, not named there). If a preparation says the dump has 5 shaders more than the profile, the tables are to be made again from that split.
- The pipeline list (`pso_manifest.tsv`) is NX Pocket's: title, editor, Super Mario World and 3D World course play. nxnative's longer one has another record size and does not fit this host.

## Threads

- The game's workers are pinned to cores 0, 1 and 2 and rely on one core's threads never running at the same moment.
- [SMM2 Recomp](https://github.com/smm2recomp/smm2recomp) (GPL-3.0; only its notes were read) lost its random crashes and hangs once each core ran one thread at a time. That is what `core_preempt lock_always` does here.
- NX Pocket crashed at nearly every scene change without a lock, in about half of its sessions with one lock per core, and in none of 6 with one guest thread at a time in all. This host has no such mode.
- nxnative's later host ran the same scenes without any lock, after its command lists moved to the game's control memory. This host's lists do not.
- So if it closes when a scene changes, the next step is a mode of `core_preempt` for one guest thread at a time in all (NX Pocket's `core_lock all`, `hle_thread.c`: the turn is kept through SVCs that do not block, and nothing preempts).

## Command memory

`cmd_reclaim write`: [Host-lent segments of small lists packed side by side](../../../peanuts-docs/reference/nvn-objects.md#host-lent-segments-of-small-lists-packed-side-by-side).

## Host functions

What those ports needed at start, against this host (read in the code, not run):

- Of the 49 `nn::` functions SMM2 Recomp names in its runtime, the built host answers 39; the other 10 (heaps, the tick, an event, the start routine) use no service and stay in the SDK's own module. The game's full import list has not been read here.
- Shared fonts: the game reads through a null glyph when U+E06B is missing. The stand-in font has every code from U+E000 to U+E1FF.
- Mii data archive (0100000000000802): the stand-in is there, hats with a texture. The other archives it asks for (word filter, time zones) answer not found, as in NX Pocket, which started.
- Conditional rendering, which the first clears of each frame need: on for every game.
- No network: the start does not need one in those ports. Course World, the Endless Challenge and online play need Nintendo's servers and stay closed.

## Open

- A preparation from a real dump, then a first run: start, title, L + R, Make, Story Mode, one course, a save, and the frame rate.
- Scene changes (Threads), and phones with little memory: the game alone took 3 GB in a course on the Mac.
- A 4x4 R32_FLOAT texture stands in for a missing shadow map on a comparing sampler; Vulkan promises that only for depth formats. If shadows or the ground are wrong in 3D World style, look there first.
