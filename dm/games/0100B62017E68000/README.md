# Shovel Knight Dig (`0100B62017E68000`)

> **3decker-NX, 2026-12-31:** the Switch's own 64 GB alias region (`address_space 39`) and no `stdalloc_cap`, from [peanuts-kits](https://github.com/davdxpx/peanuts-kits/tree/dev/kits/0100B62017E68000) 1.0.1 (Shimirus, GPL-3.0-only), not run by us. On an AYN Thor the 4.375 GiB region was filled up to +4.26 GB in 11 minutes, so a long session could run out of it. It is address space, not memory. What **Memory** below says about the cap is how the Mac runs were made.

> **3decker-NX:** profile from [seedds/nxnative](https://github.com/seedds/nxnative/tree/main/dm/games/0100B62017E68000) (b69bc8a6, by seedds; MIT). **Players report it working in this app; we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). **Its author never ran it on Android:** the runs below are its author's, on a Mac: the campfire introduction and the opening scene.
>
> - Only the update 2.0.3 (`v458752`) is accepted.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.
> - The alias region is 5.375 GiB here instead of 4.375 (`game.tsv` says why). It is address space, not memory.

The [game profile](game.tsv) registers Switch update 2.0.3 (`v458752`) over the base package. It uses Unity 2021.3.4f1 IL2CPP and FMOD on NVN 55.15 with Nintendo SDK 14.3.0. The shared host and rewriter load `main`, `subsdk0` (NintendoSDK_movie) and `sdk`.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 2 reports of 4 or 5 stars from 1 device model** (Adreno 740), app 2.1.0 to 2.1.1. The longest run is of 9 minutes. #6370, #6888.
- No report of a problem.

## Profile and shaders

- The NPDM declares 16 MiB of system resource memory. The startup check made no `SetHeapSize` call. The wide-address boot reached 3.82 GiB into the alias region in its first 15 seconds in `nnMain`.
- The game sets NVN near depth to zero. The profile selects that mode for prebuilt pipelines.
- The update supplied 3,335 shaders in `Data` and 11 in `main`. All 3,346 compiled for Mac on chain `cb83384d4e4b` with Metal `32023.922`. All binding slots decoded and the replay layer supported every driver-bank read. Pipeline prebuild made 1,603 bases, left 12 pairs to draw time and reported zero failures.

## Memory

With the iPhone-sized 4.375 GiB alias region, the uncapped SDK `StandardAllocator` reserved 3.14 GiB at startup. At the transition to the title screen, Unity's allocator called the SDK from `main+0x10e9d18` for a `0x243f000`-byte region. The SDK ran out of suitable space (`sdk+0x12db68`). That failure propagated into FMOD's output initialization on `Loading.PreloadManager`. Its cleanup loaded the null field at object offset `0x188` and faulted on the read at `main+0x1178364` (`NULL + 0x9d30`). The SDK's existing function-matched node-area and alignment rules were already applied.

The profile uses the [shared StandardAllocator cap](../../../peanuts-docs/reference/memory.md#standardallocators-over-12-to-62-gb-of-address-space) to give the startup allocator 1.5 GiB of alias space while preserving the Switch application pool. This works around the iPhone's smaller address space. With the same rewritten modules, shaders and alias limit, the failed reservation succeeded. The live regions in the opening gameplay scene ended at +3.77 GiB.

## On the Mac

The 105-second, HUD-enabled development run on an Apple M6 with macOS 27.2.1 (26B131) and Xcode 27.2 (27B52) reached the title, wrote a fresh save, played the campfire intro and reached standing gameplay by the opening pit. The host exited cleanly with no runtime `[RED]` lines or logged audio underruns. The 300-frame sample ending at frame 5,700 had a 16.66 ms median and 16.81 ms p95 frame time.

Press J (Switch A) at the title prompt and again on **Start**. The intro plays through to the opening pit without further input. `DM_METAL_HUD=1` shows the Mac performance HUD.

## Open

- The final Mac app and iOS IPA were skipped. The base package alone, save reload, later levels and iPhone gameplay remain untested.
