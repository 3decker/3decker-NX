# Blanc (`010039501405E000`)

> **3decker-NX:** profile from [seedds/nxnative's open pull request #3677](https://github.com/seedds/nxnative/pull/3677) (d5a09890, by seedds; MIT), not yet tested in 3decker-NX (sin probar). **It has never run on Android, in any app:** the runs below are its author's, on a Mac: the opening.
>
> - Only the update 1.1.2 (`v131072`) is accepted.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.
> - The alias region is 5.375 GiB here instead of 4.375 (`game.tsv` says why). It is address space, not memory.

Switch update 1.1.2 (`v131072`), Nintendo SDK 13.3.5, Unity 2021.3.0f1 IL2CPP, FMOD and NVN. The profile loads `main`, `subsdk0` (NintendoSDK_movie) and `sdk`.

## What it needs

| Setting | Why |
| --- | --- |
| `mem_reserve 0x140000000`, `mem_alias 0x118000000`, `mem_stack 0x10000000`, `app_pool 0xCD500000`, `sys_resource 0x1000000` | The NPDM declares 16 MiB of system resource. The heap check reached alias +4.25 GiB of the 4.375 GiB alias region without a heap request. |
| `stdalloc_cap 0x40000000` | Limits StandardAllocator's reservation to 1 GiB, leaving alias space for the game's own reservations while keeping the reported hardware pool. The playtest logged the 1 GiB reservation. |
| `depth_mode zero` | The game selects near=0. Build the offline pipeline bases for that mode. |
| `shader_groups /Data/=data` | The Unity shader reader scans the player data and UnityFS bundles under `Data/`. |

## Shaders

The playtested package built all 65,435 Mac shader targets. The bundled Metal archive supplied all 16 probed pipeline bases. Runtime pipeline creation caused two startup hitches of about 973 and 868 ms. The host saved 367 new pipeline bases on exit.

## Mac playtest

Open the packaged app and play with a connected controller. The December 3, 2026 playtest ran for about 20 minutes on Apple M6 with macOS 27.0.1, with a DualSense as player 1. The app used these profile values in the provisional build from `584b153917ec` on shader chain `da51882ee408`.

The host reached 71,100 frames in the last complete timing window and exited with status 0 after quitting from the Home prompt. The log had zero `[RED]` lines and zero audio underruns across 119 reported callback windows. Across 237 windows of 300 frames, median window p50 and p95 were 16.67 and 17.04 ms. Two-controller co-op and iPhone gameplay are pending.
